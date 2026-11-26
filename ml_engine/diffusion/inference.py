"""
GPU inference service for TrackVision AI. Runs in Google Colab (or any
machine with an NVIDIA GPU), NOT on the MacBook.

It loads a pretrained text-to-image diffusion pipeline with Hugging Face
Diffusers. No training happens here: we only run the pretrained model.

How a Stable Diffusion pipeline turns text into an image (simplified):
  1. The text encoder (CLIP) turns the prompt into embeddings.
  2. Generation starts from random noise in a small *latent* space
     (64x64x4 for a 512x512 image) - the seed decides that noise.
  3. The U-Net predicts the noise to remove at each step, conditioned on the
     text embeddings. Classifier-free guidance (guidance_scale) pushes the
     prediction towards the prompt and away from the negative prompt.
  4. After `inference_steps` denoising steps, the VAE decoder converts the
     latent into a full-size RGB image.

Two ways to use this file:
  * Service mode: create_service_app(...) exposes /health and /generate
    (contract in generation_client.py); expose it with a tunnel.
  * Batch mode: generate_batch(...) creates images from a manifest and
    writes PNG + metadata JSON for the manual import workflow.

Requirements: see requirements-ml.txt.
"""
import base64
import io
import json
import os
import time
from pathlib import Path


def load_pipeline(model_id, device="cuda"):
    """Load a pretrained pipeline in float16 and return (pipeline, revision)."""
    import torch
    from diffusers import AutoPipelineForText2Image

    dtype = torch.float16 if device == "cuda" else torch.float32
    pipeline = AutoPipelineForText2Image.from_pretrained(model_id, torch_dtype=dtype, use_safetensors=True)
    pipeline = pipeline.to(device)
    pipeline.set_progress_bar_config(disable=True)

    revision = None
    try:  # record exactly which version of the weights was used
        from huggingface_hub import model_info
        revision = model_info(model_id).sha
    except Exception:  # offline or private model: revision is simply unknown
        revision = None
    return pipeline, revision


def run_generation(pipeline, prompt, negative_prompt, seed, guidance_scale, inference_steps,
                   width, height, num_images):
    """Generate `num_images` images; image i uses seed + i so each is reproducible."""
    import torch

    device = pipeline.device
    images = []
    started = time.perf_counter()
    for index in range(num_images):
        image_seed = (int(seed) + index) % (2**32)
        generator = torch.Generator(device=device).manual_seed(image_seed)
        output = pipeline(
            prompt=prompt,
            negative_prompt=negative_prompt or None,
            guidance_scale=float(guidance_scale),
            num_inference_steps=int(inference_steps),
            width=int(width),
            height=int(height),
            generator=generator,
        )
        images.append((image_seed, output.images[0]))
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    return images, elapsed_ms


def _png_base64(pil_image):
    buffer = io.BytesIO()
    pil_image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def create_service_app(pipeline, model_id, model_version, access_token):
    """A tiny Flask app implementing the TrackVision generation API contract."""
    from flask import Flask, jsonify, request

    app = Flask("trackvision-inference")
    limits = {"inference_steps": (10, 60), "guidance_scale": (1.0, 15.0),
              "width": (256, 1024), "height": (256, 1024), "num_images": (1, 4)}

    def authorised():
        return request.headers.get("Authorization", "") == f"Bearer {access_token}"

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "model_id": model_id, "model_version": model_version,
                        "device": str(pipeline.device)})

    @app.post("/generate")
    def generate():
        if not authorised():
            return jsonify({"error": "unauthorised"}), 401
        body = request.get_json(silent=True) or {}
        try:
            prompt = str(body["prompt"])[:1000]
            settings = {key: body[key] for key in limits}
            seed = int(body.get("seed", 0))
        except (KeyError, TypeError, ValueError):
            return jsonify({"error": "missing or invalid fields"}), 400
        for key, (low, high) in limits.items():
            if not (low <= float(settings[key]) <= high):
                return jsonify({"error": f"{key} out of range"}), 400
        images, elapsed_ms = run_generation(
            pipeline, prompt, body.get("negative_prompt", ""), seed, settings["guidance_scale"],
            settings["inference_steps"], settings["width"], settings["height"], int(settings["num_images"]))
        return jsonify({
            "model_id": model_id,
            "model_version": model_version,
            "generation_time_ms": elapsed_ms,
            "images": [{"seed": s, "png_base64": _png_base64(img)} for s, img in images],
        })

    return app


def generate_batch(pipeline, model_id, model_version, manifest_path, output_dir):
    """
    Manual-import workflow. The manifest is a JSON list of objects with the
    same fields as POST /generate plus an "item_id". For every item this
    writes <item_id>_<seed>.png and appends metadata to results.json.
    """
    manifest = json.loads(Path(manifest_path).read_text())
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    results = []
    for item in manifest:
        images, elapsed_ms = run_generation(
            pipeline, item["prompt"], item.get("negative_prompt", ""), item["seed"], item["guidance_scale"],
            item["inference_steps"], item["width"], item["height"], item.get("num_images", 1))
        for seed, image in images:
            filename = f"{item['item_id']}_{seed}.png"
            image.save(output / filename)
            results.append({**item, "seed": seed, "file": filename, "model_id": model_id,
                            "model_version": model_version, "generation_time_ms": elapsed_ms // len(images)})
    (output / "results.json").write_text(json.dumps(results, indent=2))
    return results


if __name__ == "__main__":
    # Example: DIFFUSION_MODEL_ID=... SERVICE_TOKEN=... python inference.py
    model = os.environ["DIFFUSION_MODEL_ID"]
    token = os.environ["SERVICE_TOKEN"]
    pipe, revision = load_pipeline(model)
    create_service_app(pipe, model, revision, token).run(host="0.0.0.0", port=int(os.environ.get("PORT", 7860)))
