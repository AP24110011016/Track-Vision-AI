"""
Dominant colour extraction with OpenCV k-means.

Pipeline:
  1. Load image (Pillow) -> NumPy RGB array; transparent pixels are removed.
  2. Resize so the longest side is <= 200 px (k-means on every pixel of a
     large image is slow and adds no useful information).
  3. Convert pixels to Lab so clustering groups colours that LOOK similar.
  4. cv2.kmeans groups pixels into k clusters; each centre is a dominant
     colour and the cluster size is its share of the image.

Important limitation: this finds frequent colours. It does not understand
which colour is "the brand colour"; suggest_brand_roles() is a heuristic and
the user can always edit the result in Brand Studio.
"""
import io

import cv2
import numpy as np
from PIL import Image

from ml_engine.brand_intelligence.colour_analyser import (
    describe_colour,
    rgb_array_to_lab,
    rgb_to_hex,
    rgb_to_hsv,
)

MAX_SIDE_FOR_CLUSTERING = 200


def load_rgb_array(source):
    """
    Accepts a file path, raw bytes or a PIL image and returns
    (rgb_array HxWx3 uint8, alpha_mask HxW bool or None).
    """
    if isinstance(source, Image.Image):
        image = source
    elif isinstance(source, (bytes, bytearray)):
        image = Image.open(io.BytesIO(source))
    else:
        image = Image.open(source)
    image.load()
    if image.mode in ("RGBA", "LA", "P"):
        rgba = np.array(image.convert("RGBA"))
        return rgba[:, :, :3].copy(), rgba[:, :, 3] > 32
    return np.array(image.convert("RGB")), None


def resize_for_analysis(rgb, max_side=MAX_SIDE_FOR_CLUSTERING, mask=None):
    height, width = rgb.shape[:2]
    scale = max_side / max(height, width)
    if scale >= 1:
        return rgb, mask
    new_size = (max(1, int(width * scale)), max(1, int(height * scale)))
    # INTER_AREA is the recommended interpolation for shrinking images.
    small = cv2.resize(rgb, new_size, interpolation=cv2.INTER_AREA)
    small_mask = None
    if mask is not None:
        small_mask = cv2.resize(mask.astype(np.uint8), new_size, interpolation=cv2.INTER_NEAREST).astype(bool)
    return small, small_mask


def extract_dominant_colours(source, k=5, random_seed=42):
    """Return a list of dominant colours sorted by share of the image."""
    rgb, mask = load_rgb_array(source)
    rgb, mask = resize_for_analysis(rgb, mask=mask)
    pixels = rgb.reshape(-1, 3)
    if mask is not None:
        pixels = pixels[mask.reshape(-1)]
    if len(pixels) == 0:
        raise ValueError("The image has no visible pixels to analyse.")

    unique_count = len(np.unique(pixels, axis=0))
    k = max(1, min(k, unique_count))

    lab_pixels = rgb_array_to_lab(pixels).astype(np.float32)
    cv2.setRNGSeed(random_seed)  # makes k-means++ initialisation reproducible
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5)
    _compactness, labels, _centres = cv2.kmeans(lab_pixels, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS)

    labels = labels.flatten()
    colours = []
    for cluster in range(k):
        members = pixels[labels == cluster]
        if len(members) == 0:
            continue
        # Use the mean RGB of the members (exact, avoids Lab->RGB rounding).
        mean_rgb = members.mean(axis=0)
        hue, sat, val = rgb_to_hsv(mean_rgb)
        hex_value = rgb_to_hex(mean_rgb)
        colours.append({
            "hex": hex_value,
            "rgb": [int(round(c)) for c in mean_rgb],
            "hsv": [round(hue, 1), round(sat, 3), round(val, 3)],
            "percentage": round(100.0 * len(members) / len(pixels), 2),
            "name": describe_colour(hex_value),
        })
    colours.sort(key=lambda c: c["percentage"], reverse=True)
    return colours


def _is_background_like(colour):
    _hue, saturation, value = colour["hsv"]
    return (saturation < 0.12 and value > 0.85) or value < 0.08


def suggest_brand_roles(colours):
    """
    Heuristic suggestion for primary / secondary / accent colours:
      * skip white-ish or black-ish colours (usually logo background)
      * primary   = most frequent remaining colour
      * secondary = next most frequent
      * accent    = most saturated remaining colour
    Returns hex strings (or None). The user is expected to review these.
    """
    candidates = [c for c in colours if not _is_background_like(c)] or list(colours)
    primary = candidates[0]["hex"] if candidates else None
    secondary = candidates[1]["hex"] if len(candidates) > 1 else None
    remaining = candidates[2:] if len(candidates) > 2 else []
    accent = max(remaining, key=lambda c: c["hsv"][1])["hex"] if remaining else None
    return {"primary": primary, "secondary": secondary, "accent": accent}
