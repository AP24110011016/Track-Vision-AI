"""
Basic image-quality checks with OpenCV, Pillow and NumPy.

Metric          Why we measure it
--------------  -----------------------------------------------------------
File validity   A corrupted file must never reach review or a tracking page.
Resolution      Tracking pages need at least ~512 px to look crisp on phones.
Aspect ratio    Layout slots expect square (1:1) or landscape (4:3, 16:9) art.
Sharpness       Variance of the Laplacian: the Laplacian responds to edges,
                so a blurry image has low variance. It is a rough proxy and
                is affected by content (flat art has fewer edges).
"""
import io
import math

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

TARGET_MIN_SIDE = 512
ACCEPTED_ASPECT_RATIOS = {"1:1": 1.0, "4:3": 4 / 3, "3:4": 3 / 4, "16:9": 16 / 9}
SHARPNESS_FULL_SCORE_VARIANCE = 300.0  # Laplacian variance mapped to a score of 100


def check_file_validity(source):
    """Return (True, rgb_array, None) or (False, None, reason)."""
    try:
        if isinstance(source, (bytes, bytearray)):
            image = Image.open(io.BytesIO(source))
        else:
            image = Image.open(source)
        image.load()
        return True, np.array(image.convert("RGB")), None
    except FileNotFoundError:
        return False, None, "File does not exist."
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        return False, None, "File is corrupted or not a supported image."


def resolution_score(width, height):
    """100 when the shorter side is >= 512 px, falling linearly to 0 at 128 px."""
    shorter = min(width, height)
    if shorter >= TARGET_MIN_SIDE:
        return 100.0
    return max(0.0, (shorter - 128) / (TARGET_MIN_SIDE - 128) * 100.0)


def aspect_ratio_info(width, height):
    ratio = width / height
    name, target = min(ACCEPTED_ASPECT_RATIOS.items(), key=lambda item: abs(item[1] - ratio))
    relative_error = abs(ratio - target) / target
    # within 2% -> full score; 25% off or more -> 0
    score = 100.0 if relative_error <= 0.02 else max(0.0, 100.0 * (1 - (relative_error - 0.02) / 0.23))
    return {"aspect_ratio": round(ratio, 4), "closest_standard": name, "score": round(score, 2)}


def sharpness(rgb_image):
    """Variance of the Laplacian on a grey image resized to 512 px width (scale-independent)."""
    grey = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2GRAY)
    if grey.shape[1] != 512:
        new_height = max(1, int(grey.shape[0] * 512 / grey.shape[1]))
        grey = cv2.resize(grey, (512, new_height), interpolation=cv2.INTER_AREA)
    variance = float(cv2.Laplacian(grey, cv2.CV_64F).var())
    # log scale: going from 10 -> 100 matters more than 1000 -> 1090
    score = 100.0 * min(1.0, math.log1p(variance) / math.log1p(SHARPNESS_FULL_SCORE_VARIANCE))
    return {"laplacian_variance": round(variance, 2), "score": round(score, 2)}


def quality_report(source):
    """Combine the checks into Q (0-100): 40% sharpness, 35% resolution, 25% aspect ratio."""
    valid, rgb, reason = check_file_validity(source)
    if not valid:
        return {"file_valid": False, "reason": reason, "quality_score": 0.0}
    height, width = rgb.shape[:2]
    res = resolution_score(width, height)
    aspect = aspect_ratio_info(width, height)
    sharp = sharpness(rgb)
    quality = 0.40 * sharp["score"] + 0.35 * res + 0.25 * aspect["score"]
    return {
        "file_valid": True,
        "width": width,
        "height": height,
        "resolution_score": round(res, 2),
        "aspect": aspect,
        "sharpness": sharp,
        "quality_score": round(quality, 2),
        "rgb": rgb,
    }
