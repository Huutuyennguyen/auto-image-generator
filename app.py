import json
import os
import queue
import threading
import time
import uuid

from flask import Flask, render_template, request, jsonify, Response, send_from_directory

import config
from sheet_reader import get_sheet_data
from generators import openai_gen, openart_gen

app = Flask(__name__)

# Store active generation jobs: job_id -> {queue, status, results}
jobs: dict[str, dict] = {}


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/gallery")
def gallery():
    return render_template("gallery.html")


@app.route("/settings")
def settings_page():
    return render_template("settings.html")


# ---------------------------------------------------------------------------
# API: Sheet Data
# ---------------------------------------------------------------------------

@app.route("/api/sheet-data")
def api_sheet_data():
    try:
        rows = get_sheet_data()
        return jsonify({"ok": True, "rows": rows})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ---------------------------------------------------------------------------
# API: Settings
# ---------------------------------------------------------------------------

@app.route("/api/settings", methods=["GET"])
def api_get_settings():
    cfg = config.get_all()
    # Mask API keys for display
    masked = {}
    for k, v in cfg.items():
        if "KEY" in k and v:
            masked[k] = v[:8] + "..." + v[-4:] if len(v) > 12 else "***"
        else:
            masked[k] = v
    return jsonify({"ok": True, "settings": cfg, "masked": masked})


@app.route("/api/settings", methods=["POST"])
def api_save_settings():
    data = request.get_json()
    if not data:
        return jsonify({"ok": False, "error": "No data"}), 400
    # Only save non-empty values
    clean = {k: v for k, v in data.items() if v is not None}
    config.save_settings(clean)
    return jsonify({"ok": True, "message": "Settings saved."})


# ---------------------------------------------------------------------------
# API: Image Generation
# ---------------------------------------------------------------------------

def _run_generation(job_id: str, rows: list[dict], generators: list[str],
                    row_start: int, row_end: int):
    """Background worker for image generation."""
    q = jobs[job_id]["queue"]
    output_dir = config.OUTPUT_DIR
    selected = rows[row_start:row_end]
    total = len(selected)
    results = []

    q.put({"type": "start", "total": total, "generators": generators})

    for idx, row in enumerate(selected, start=1):
        collection = row.get("collection", "default")
        prompt_short = row["prompt"][:80]

        q.put({
            "type": "progress",
            "current": idx,
            "total": total,
            "collection": collection,
            "prompt": prompt_short,
        })

        if "openai" in generators:
            try:
                files = openai_gen.generate_image(row, output_dir, row_start + idx)
                for f in files:
                    rel = os.path.relpath(f, output_dir).replace("\\", "/")
                    results.append({"file": rel, "generator": "openai",
                                    "collection": collection})
                    q.put({"type": "image", "file": rel, "generator": "openai",
                           "collection": collection, "current": idx, "total": total})
            except Exception as e:
                q.put({"type": "error", "generator": "openai",
                       "message": str(e), "current": idx, "total": total})

        if "openart" in generators:
            try:
                files = openart_gen.generate_image(row, output_dir, row_start + idx)
                for f in files:
                    rel = os.path.relpath(f, output_dir).replace("\\", "/")
                    results.append({"file": rel, "generator": "openart",
                                    "collection": collection})
                    q.put({"type": "image", "file": rel, "generator": "openart",
                           "collection": collection, "current": idx, "total": total})
            except Exception as e:
                q.put({"type": "error", "generator": "openart",
                       "message": str(e), "current": idx, "total": total})

    jobs[job_id]["results"] = results
    jobs[job_id]["status"] = "done"
    q.put({"type": "done", "total_images": len(results)})


@app.route("/api/generate", methods=["POST"])
def api_generate():
    data = request.get_json() or {}
    generator = data.get("generator", config.GENERATOR)
    row_start = int(data.get("row_start", 0))
    row_end = int(data.get("row_end", 0))

    generators = []
    if generator in ("openai", "both"):
        if not config.OPENAI_API_KEY:
            return jsonify({"ok": False, "error": "OPENAI_API_KEY not configured"}), 400
        generators.append("openai")
    if generator in ("openart", "both"):
        if not config.OPENART_API_KEY:
            return jsonify({"ok": False, "error": "OPENART_API_KEY not configured"}), 400
        generators.append("openart")

    try:
        rows = get_sheet_data()
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400

    if not rows:
        return jsonify({"ok": False, "error": "No data in sheet"}), 400

    if row_end <= 0:
        row_end = len(rows)
    row_start = max(0, row_start)
    row_end = min(len(rows), row_end)

    job_id = str(uuid.uuid4())[:8]
    jobs[job_id] = {"queue": queue.Queue(), "status": "running", "results": []}

    thread = threading.Thread(
        target=_run_generation,
        args=(job_id, rows, generators, row_start, row_end),
        daemon=True,
    )
    thread.start()

    return jsonify({"ok": True, "job_id": job_id})


@app.route("/api/progress/<job_id>")
def api_progress(job_id):
    """SSE endpoint for real-time generation progress."""
    if job_id not in jobs:
        return jsonify({"ok": False, "error": "Job not found"}), 404

    def stream():
        q = jobs[job_id]["queue"]
        while True:
            try:
                msg = q.get(timeout=120)
                yield f"data: {json.dumps(msg)}\n\n"
                if msg.get("type") == "done":
                    break
            except queue.Empty:
                yield f"data: {json.dumps({'type': 'heartbeat'})}\n\n"

    return Response(stream(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------------------------------------------------------------------
# API: Gallery
# ---------------------------------------------------------------------------

@app.route("/api/images")
def api_images():
    output_dir = config.OUTPUT_DIR
    images = []
    if not os.path.exists(output_dir):
        return jsonify({"ok": True, "images": []})

    for root, _dirs, files in os.walk(output_dir):
        for fname in sorted(files):
            if fname.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                full = os.path.join(root, fname)
                rel = os.path.relpath(full, output_dir).replace("\\", "/")
                parts = rel.split("/")
                generator = parts[0] if len(parts) >= 2 else "unknown"
                collection = parts[1] if len(parts) >= 3 else "default"
                images.append({
                    "file": rel,
                    "generator": generator,
                    "collection": collection,
                    "name": fname,
                    "size": os.path.getsize(full),
                    "mtime": os.path.getmtime(full),
                })

    images.sort(key=lambda x: x["mtime"], reverse=True)
    return jsonify({"ok": True, "images": images})


@app.route("/output/<path:filepath>")
def serve_output(filepath):
    return send_from_directory(config.OUTPUT_DIR, filepath)


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    app.run(debug=True, host="0.0.0.0", port=5000, threaded=True)
