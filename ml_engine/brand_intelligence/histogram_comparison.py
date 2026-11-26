"""
Colour histogram comparison with OpenCV.

We build a 2-D Hue-Saturation histogram (brightness is left out so the
comparison is less sensitive to lighting) and compare histograms with:

  * Bhattacharyya distance (0 = identical distributions, 1 = no overlap)
  * Correlation (1 = identical, 0 = unrelated, negative = opposite)

A high score means "the two images use similar colours in similar amounts".
It does NOT mean the images show similar objects or the same brand.
"""
import cv2
import numpy as np

H_BINS = 30
S_BINS = 32


def hs_histogram(rgb_image, mask=None):
    hsv = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2HSV)
    mask_u8 = mask.astype(np.uint8) if mask is not None else None
    hist = cv2.calcHist([hsv], [0, 1], mask_u8, [H_BINS, S_BINS], [0, 180, 0, 256])
    cv2.normalize(hist, hist, alpha=1.0, beta=0.0, norm_type=cv2.NORM_L1)
    return hist


def compare_histograms(hist_a, hist_b):
    """Return both raw distances and a 0-100 similarity score."""
    bhattacharyya = float(cv2.compareHist(hist_a, hist_b, cv2.HISTCMP_BHATTACHARYYA))
    correlation = float(cv2.compareHist(hist_a, hist_b, cv2.HISTCMP_CORREL))
    similarity = max(0.0, min(1.0, 1.0 - bhattacharyya)) * 100.0
    return {
        "bhattacharyya_distance": round(bhattacharyya, 4),
        "correlation": round(correlation, 4),
        "similarity": round(similarity, 2),
    }


def mean_similarity_to_set(target_rgb, other_rgb_images):
    """Average histogram similarity (0-100) between one image and a set of images."""
    if not other_rgb_images:
        return None
    target_hist = hs_histogram(target_rgb)
    scores = [compare_histograms(target_hist, hs_histogram(other))["similarity"] for other in other_rgb_images]
    return round(float(np.mean(scores)), 2)
