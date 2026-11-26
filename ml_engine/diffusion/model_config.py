"""
Generation settings, limits and model notes.

The model identifier is NOT hard-coded into the application. The GPU
service (Colab notebook) loads whatever DIFFUSION_MODEL_ID you configure,
and reports back the model id and the exact Hugging Face revision it
loaded. Those reported values are what we store on each job.

The table below documents models we considered. Licence information was
checked on the Hugging Face model cards at the time of writing; re-check
the card before you use a model, because licences and hosting change
(runwayml/stable-diffusion-v1-5 was removed from Hugging Face in 2024 and
now lives on in community mirrors).
"""

DEFAULT_SETTINGS = {
    "guidance_scale": 7.5,
    "inference_steps": 30,
    "width": 512,
    "height": 512,
    "num_candidates": 2,
}

LIMITS = {
    "guidance_scale": (1.0, 15.0),
    "inference_steps": (10, 60),
    "width": (256, 1024),
    "height": (256, 1024),
    "num_candidates": (1, 4),
    "seed": (0, 2**32 - 1),
}

# Image sides must be divisible by 8 for the VAE (we use 64 to be safe).
DIMENSION_MULTIPLE = 64

MODEL_NOTES = [
    {
        "model_id": "stable-diffusion-v1-5/stable-diffusion-v1-5",
        "pipeline": "StableDiffusionPipeline",
        "native_resolution": "512x512",
        "licence": "CreativeML OpenRAIL-M (use-based restrictions; commercial use allowed if the "
                   "restrictions are passed on). Community mirror of the original RunwayML release.",
        "colab_gpu": "Runs on a free Colab T4 in float16 (about 4 GB VRAM).",
        "recommended_for": "Default for this project: fast, well documented, fits a free T4.",
    },
    {
        "model_id": "stabilityai/stable-diffusion-xl-base-1.0",
        "pipeline": "StableDiffusionXLPipeline",
        "native_resolution": "1024x1024",
        "licence": "CreativeML Open RAIL++-M.",
        "colab_gpu": "Works on a T4 in float16 but is slow and close to memory limits.",
        "recommended_for": "Higher quality when a bigger GPU is available.",
    },
]


def validate_settings(settings):
    """Return a dict of field -> error for invalid generation settings."""
    errors = {}
    for field in ("guidance_scale", "inference_steps", "width", "height", "num_candidates", "seed"):
        value = settings.get(field)
        low, high = LIMITS[field]
        if value is None:
            errors[field] = "This field is required."
        elif not (low <= value <= high):
            errors[field] = f"Must be between {low} and {high}."
    for field in ("width", "height"):
        value = settings.get(field)
        if isinstance(value, int) and field not in errors and value % DIMENSION_MULTIPLE != 0:
            errors[field] = f"Must be a multiple of {DIMENSION_MULTIPLE}."
    return errors
