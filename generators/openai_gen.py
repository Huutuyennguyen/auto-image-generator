import os
import httpx
from openai import OpenAI
import config


client = OpenAI(api_key=config.OPENAI_API_KEY)


def build_prompt(row: dict) -> str:
    """Combine prompt + style + negative_prompt into a single generation prompt."""
    parts = []

    style = row.get("style", "").strip()
    if style:
        parts.append(f"Style: {style}.")

    parts.append(row["prompt"].strip())

    negative = row.get("negative_prompt", "").strip()
    if negative:
        parts.append(f"Avoid: {negative}.")

    return " ".join(parts)


def generate_image(row: dict, output_dir: str, index: int) -> list[str]:
    """Generate image(s) via OpenAI DALL-E 3 API.

    Returns list of saved file paths.
    """
    collection = row.get("collection", "default").strip()
    prompt = build_prompt(row)

    collection_dir = os.path.join(output_dir, "openai", collection)
    os.makedirs(collection_dir, exist_ok=True)

    saved_files = []
    print(f"  [OpenAI] Generating for: {prompt[:80]}...")

    try:
        response = client.images.generate(
            model="dall-e-3",
            prompt=prompt,
            size=config.IMAGE_SIZE,
            quality="hd",
            n=config.IMAGES_PER_PROMPT,
        )

        for i, image_data in enumerate(response.data):
            filename = f"{index:04d}_{i}.png"
            filepath = os.path.join(collection_dir, filename)

            img_response = httpx.get(image_data.url, timeout=120)
            img_response.raise_for_status()

            with open(filepath, "wb") as f:
                f.write(img_response.content)

            saved_files.append(filepath)
            print(f"  [OpenAI] Saved: {filepath}")

    except Exception as e:
        print(f"  [OpenAI] Error: {e}")

    return saved_files
