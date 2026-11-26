"""
Colour-space utilities built on OpenCV and NumPy.

Why several colour spaces?
  * RGB  - how images are stored; easy to display as hex.
  * HSV  - separates hue (which colour) from saturation/brightness, which
           makes "ignore greys" or "name this colour" rules simple.
  * Lab  - (CIE L*a*b*) is approximately perceptually uniform, so the
           Euclidean distance (Delta E 76) roughly matches how different two
           colours look to a person. We use it for colour similarity.
"""
import cv2
import numpy as np


def hex_to_rgb(hex_colour):
    value = hex_colour.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"Invalid hex colour: {hex_colour}")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    r, g, b = (int(max(0, min(255, round(c)))) for c in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def rgb_array_to_lab(rgb_pixels):
    """(N,3) uint8 RGB -> (N,3) float32 Lab with L in 0..100, a/b in about -128..127."""
    pixels = np.asarray(rgb_pixels, dtype=np.uint8).reshape(-1, 1, 3)
    # Convert to float in 0..1 first so OpenCV returns real Lab units.
    lab = cv2.cvtColor(pixels.astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)
    return lab.reshape(-1, 3)


def rgb_to_lab(rgb):
    return rgb_array_to_lab(np.array([rgb]))[0]


def rgb_to_hsv(rgb):
    """Return (hue 0-360, saturation 0-1, value 0-1)."""
    pixel = np.uint8([[list(rgb)]])
    h, s, v = cv2.cvtColor(pixel, cv2.COLOR_RGB2HSV)[0][0]
    # OpenCV stores hue as 0..179 for 8-bit images.
    return float(h) * 2.0, float(s) / 255.0, float(v) / 255.0


def delta_e(lab_a, lab_b):
    """CIE76 colour difference. ~2 is barely visible, >40 is clearly different."""
    return float(np.linalg.norm(np.asarray(lab_a, dtype=np.float32) - np.asarray(lab_b, dtype=np.float32)))


_HUE_NAMES = [
    (15, "red"), (40, "orange"), (65, "yellow"), (90, "lime green"), (160, "green"),
    (190, "teal"), (215, "sky blue"), (250, "blue"), (285, "purple"), (330, "pink"), (360, "red"),
]


def describe_colour(hex_colour):
    """
    Turn a hex code into plain words such as "dark muted green".

    Text-to-image models are trained on captions, not hex codes, so the
    prompt builder uses these words (with the hex kept for the record).
    This is a simple rule-based description, not colour science.
    """
    hue, saturation, value = rgb_to_hsv(hex_to_rgb(hex_colour))
    if value < 0.15:
        return "near-black"
    if saturation < 0.12:
        if value > 0.9:
            return "white"
        if value > 0.75:
            return "off-white"
        return "dark grey" if value < 0.45 else "grey"
    if saturation < 0.3 and value > 0.75:
        return "cream" if 20 <= hue <= 70 else "pale " + _hue_name(hue)

    name = _hue_name(hue)
    if name in ("orange",) and value < 0.6:
        name = "brown"
    if name == "yellow" and value < 0.6:
        name = "olive"

    if value < 0.35:
        prefix = "deep "
    elif value < 0.6:
        prefix = "dark "
    elif value > 0.85 and saturation < 0.5:
        prefix = "light "
    else:
        prefix = ""
    muted = "muted " if saturation < 0.45 else ""
    return f"{prefix}{muted}{name}".strip()


def _hue_name(hue):
    for upper, name in _HUE_NAMES:
        if hue < upper:
            return name
    return "red"


def hue_histogram(rgb_image, bins=18, min_saturation=0.15, min_value=0.15):
    """
    Normalised hue histogram (sums to 1) ignoring greys/near-black pixels.
    Used to visualise which hues dominate an image.
    """
    hsv = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2HSV)
    mask = ((hsv[:, :, 1] >= min_saturation * 255) & (hsv[:, :, 2] >= min_value * 255)).astype(np.uint8)
    hist = cv2.calcHist([hsv], [0], mask, [bins], [0, 180]).flatten()
    total = hist.sum()
    if total == 0:
        return [0.0] * bins
    return [round(float(x / total), 4) for x in hist]
