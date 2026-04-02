"""
Auto Image Generator Tool
=========================
Web-based tool to generate images from Google Sheets data
using OpenAI (DALL-E 3) and OpenArt APIs.

Usage:
    python main.py              # Start web server on port 5000
    python main.py --port 8080  # Custom port
"""

import argparse
import os
import config


def main():
    parser = argparse.ArgumentParser(description="Auto Image Generator - Web UI")
    parser.add_argument("--port", type=int, default=5000, help="Port (default: 5000)")
    parser.add_argument("--host", default="0.0.0.0", help="Host (default: 0.0.0.0)")
    args = parser.parse_args()

    os.makedirs(config.OUTPUT_DIR, exist_ok=True)

    from app import app
    print(f"\n  Auto Image Generator")
    print(f"  Open http://localhost:{args.port} in your browser\n")
    app.run(debug=True, host=args.host, port=args.port, threaded=True)


if __name__ == "__main__":
    main()
