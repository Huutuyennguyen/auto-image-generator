import os
import time
import httpx
import config

BASE_URL = "https://openart.ai/api/v1"


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {config.OPENART_API_KEY}",
        "Content-Type": "application/json",
    }


def _submit_job(row: dict) -> str | None:
    """Submit an image generation job to OpenArt. Returns job/creation ID."""
    style = row.get("style", "").strip()
    prompt = row["prompt"].strip()
    if style:
        prompt = f"{style}. {prompt}"

    payload = {
        "prompt": prompt,
        "negative_prompt": row.get("negative_prompt", "").strip(),
        "num_images": config.IMAGES_PER_PROMPT,
        "width": int(config.IMAGE_SIZE.split("x")[0]),
        "height": int(config.IMAGE_SIZE.split("x")[1]),
    }

    resp = httpx.post(
        f"{BASE_URL}/generations", headers=_headers(), json=payload, timeout=60
    )
    resp.raise_for_status()
    data = resp.json()
    return data.get("id") or data.get("job_id") or data.get("creation_id")


def _poll_result(job_id: str, max_wait: int = 300) -> list[str]:
    """Poll until images are ready. Returns list of image URLs."""
    elapsed = 0
    interval = 5
    while elapsed < max_wait:
        resp = httpx.get(
            f"{BASE_URL}/generations/{job_id}", headers=_headers(), timeout=30
        )
        resp.raise_for_status()
        data = resp.json()

        status = data.get("status", "")
        if status in ("completed", "succeeded", "done"):
            images = data.get("images") or data.get("outputs") or []
            return [img if isinstance(img, str) else img.get("url", "") for img in images]
        if status in ("failed", "error"):
            print(f"  [OpenArt] Job {job_id} failed: {data}")
            return []

        time.sleep(interval)
        elapsed += interval

    print(f"  [OpenArt] Job {job_id} timed out after {max_wait}s")
    return []


def generate_image(row: dict, output_dir: str, index: int) -> list[str]:
    """Generate image(s) via OpenArt API.

    Returns list of saved file paths.
    """
    collection = row.get("collection", "default").strip()
    collection_dir = os.path.join(output_dir, "openart", collection)
    os.makedirs(collection_dir, exist_ok=True)

    saved_files = []
    print(f"  [OpenArt] Generating for: {row['prompt'][:80]}...")

    try:
        job_id = _submit_job(row)
        if not job_id:
            print("  [OpenArt] No job ID returned.")
            return []

        print(f"  [OpenArt] Job submitted: {job_id}, polling...")
        image_urls = _poll_result(job_id)

        for i, url in enumerate(image_urls):
            if not url:
                continue
            filename = f"{index:04d}_{i}.png"
            filepath = os.path.join(collection_dir, filename)

            img_resp = httpx.get(url, timeout=120)
            img_resp.raise_for_status()

            with open(filepath, "wb") as f:
                f.write(img_resp.content)

            saved_files.append(filepath)
            print(f"  [OpenArt] Saved: {filepath}")

    except Exception as e:
        print(f"  [OpenArt] Error: {e}")

    return saved_files
