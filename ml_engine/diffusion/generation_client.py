"""
Generation adapters used by the Flask backend.

Two implementations share the same `generate(request)` interface:

* PlaceholderGenerator - development mode. Draws simple, clearly labelled
  sample images with Pillow so the whole workflow can be tested on a laptop
  without a GPU. These images are NOT AI-generated, are labelled as such
  inside the picture, and are flagged `is_placeholder=True` in the database.

* RemoteDiffusionClient - real inference mode. Sends the request over HTTP
  to the GPU service in notebooks/diffusion_inference_colab.ipynb (which
  runs ml_engine/diffusion/inference.py) and receives PNG images.

Service API contract (see docs/generation-setup.md):

    GET  /health    -> {"status": "ok", "model_id": str, "model_version": str|null, "device": str}
    POST /generate  (Authorization: Bearer <token>)
         request : {"prompt", "negative_prompt", "seed", "guidance_scale",
                    "inference_steps", "width", "height", "num_images"}
         response: {"model_id", "model_version", "generation_time_ms",
                    "images": [{"seed": int, "png_base64": str}, ...]}
"""
import base64
import io
import json
import random
import time
import urllib.error
import urllib.request

from PIL import Image, ImageDraw, ImageFont

from ml_engine.brand_intelligence.colour_analyser import hex_to_rgb

PLACEHOLDER_MODEL_ID = "trackvision-placeholder (not a diffusion model)"


class GenerationError(Exception):
    """Raised with a message that is safe to show to users."""


class GenerationRequest:
    def __init__(self, prompt, negative_prompt, seed, guidance_scale, inference_steps,
                 width, height, num_images, event_label="", brand_colours=None):
        self.prompt = prompt
        self.negative_prompt = negative_prompt
        self.seed = seed
        self.guidance_scale = guidance_scale
        self.inference_steps = inference_steps
        self.width = width
        self.height = height
        self.num_images = num_images
        self.event_label = event_label
        self.brand_colours = brand_colours or []

    def to_payload(self):
        return {
            "prompt": self.prompt,
            "negative_prompt": self.negative_prompt,
            "seed": self.seed,
            "guidance_scale": self.guidance_scale,
            "inference_steps": self.inference_steps,
            "width": self.width,
            "height": self.height,
            "num_images": self.num_images,
        }


class GenerationResult:
    def __init__(self, model_id, model_version, generation_time_ms, images):
        self.model_id = model_id
        self.model_version = model_version
        self.generation_time_ms = generation_time_ms
        self.images = images  # list of (seed, png_bytes)


def _font(size):
    for name in ("DejaVuSans-Bold.ttf", "Arial Bold.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


class PlaceholderGenerator:
    """Deterministic, clearly-labelled sample images for development mode."""

    mode = "placeholder"

    def generate(self, request):
        started = time.perf_counter()
        colours = [hex_to_rgb(h) for h in request.brand_colours] or [(101, 126, 108), (179, 196, 180), (229, 221, 240)]
        while len(colours) < 3:
            colours.append(colours[-1])
        images = []
        for index in range(request.num_images):
            seed = (request.seed + index) % (2**32)
            images.append((seed, self._draw(request, seed, colours)))
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return GenerationResult(PLACEHOLDER_MODEL_ID, None, elapsed_ms, images)

    def _draw(self, request, seed, colours):
        rng = random.Random(seed)
        width, height = request.width, request.height
        image = Image.new("RGB", (width, height), (250, 247, 239))
        draw = ImageDraw.Draw(image)
        primary, secondary, accent = colours[0], colours[1], colours[2]

        # Simple abstract "parcel on a road" composition varied by seed.
        ground_y = int(height * rng.uniform(0.62, 0.72))
        draw.rectangle([0, ground_y, width, height], fill=secondary)
        for _ in range(3):
            radius = rng.randint(width // 14, width // 7)
            cx, cy = rng.randint(0, width), rng.randint(height // 8, ground_y - radius)
            draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=accent)
        box_w = int(width * rng.uniform(0.28, 0.36))
        box_h = int(box_w * 0.75)
        box_x = (width - box_w) // 2 + rng.randint(-width // 10, width // 10)
        box_y = ground_y - box_h
        draw.rectangle([box_x, box_y, box_x + box_w, box_y + box_h], fill=primary, outline=(52, 58, 64), width=3)
        draw.rectangle([box_x + box_w // 2 - 6, box_y, box_x + box_w // 2 + 6, box_y + box_h], fill=accent)

        # Unmissable label: this image is a placeholder, not AI output.
        banner_h = max(40, height // 9)
        draw.rectangle([0, 0, width, banner_h], fill=(52, 58, 64))
        draw.text((12, banner_h // 2), "DEVELOPMENT PLACEHOLDER - NOT AI-GENERATED",
                  fill=(250, 247, 239), font=_font(max(11, width // 34)), anchor="lm")
        draw.text((12, height - 14), f"{request.event_label} | seed {seed}",
                  fill=(250, 247, 239), font=_font(max(10, width // 40)), anchor="ls")

        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()


class RemoteDiffusionClient:
    """HTTP client for the GPU diffusion service (e.g. the Colab notebook)."""

    mode = "remote"

    def __init__(self, base_url, token="", timeout_seconds=300):
        if not base_url:
            raise GenerationError("Real inference mode is selected but GENERATION_SERVICE_URL is not set.")
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout_seconds = timeout_seconds

    def _request(self, method, path, payload=None, timeout=None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise GenerationError("The generation service rejected the access token.")
            raise GenerationError(f"The generation service returned HTTP {exc.code}.")
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            raise GenerationError("Could not reach the generation service. Is the Colab notebook running?")
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise GenerationError("The generation service sent an invalid response.")

    def health(self):
        return self._request("GET", "/health", timeout=10)

    def generate(self, request):
        body = self._request("POST", "/generate", request.to_payload())
        images_field = body.get("images")
        if not isinstance(images_field, list) or not images_field:
            raise GenerationError("The generation service returned no images.")
        images = []
        for item in images_field:
            try:
                png_bytes = base64.b64decode(item["png_base64"], validate=True)
                seed = int(item.get("seed", request.seed))
            except (KeyError, TypeError, ValueError):
                raise GenerationError("The generation service returned an image in an unexpected format.")
            images.append((seed, png_bytes))
        return GenerationResult(
            model_id=str(body.get("model_id") or "unknown"),
            model_version=(str(body["model_version"]) if body.get("model_version") else None),
            generation_time_ms=int(body.get("generation_time_ms") or 0),
            images=images,
        )


def get_generator(mode, service_url="", token="", timeout_seconds=300):
    if mode == "placeholder":
        return PlaceholderGenerator()
    if mode == "remote":
        return RemoteDiffusionClient(service_url, token, timeout_seconds)
    raise GenerationError(f"Unknown generation mode: {mode}")
