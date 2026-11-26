"""
Brand colour similarity.

B (brand colour similarity, 0-100) combines two parts:

  1. Palette closeness (70%): extract the image's 6 dominant colours with
     k-means; for each brand colour find the nearest dominant colour in Lab
     space. closeness = max(0, 1 - DeltaE / 50). A DeltaE of 0 is a perfect
     match, 50 or more counts as "not present".
  2. Coverage (30%): share of pixels within DeltaE <= 25 of ANY brand colour.
     60% coverage or more gets full marks.

The palette tells us WHETHER the brand colours appear; coverage tells us
HOW MUCH of the picture uses them. This measures colour usage only - it
cannot tell whether the image "feels" like the brand.
"""
import numpy as np

from ml_engine.brand_intelligence.colour_analyser import delta_e, hex_to_rgb, rgb_array_to_lab
from ml_engine.brand_intelligence.histogram_comparison import mean_similarity_to_set
from ml_engine.brand_intelligence.palette_extractor import extract_dominant_colours, resize_for_analysis

CLOSENESS_ZERO_AT = 50.0
COVERAGE_DELTA_E = 25.0
COVERAGE_FULL_AT = 0.60


def brand_colour_similarity(rgb_image, brand_hexes):
    if not brand_hexes:
        return None
    from PIL import Image
    dominant = extract_dominant_colours(Image.fromarray(rgb_image), k=6)
    dominant_lab = rgb_array_to_lab(np.array([c["rgb"] for c in dominant], dtype=np.uint8))
    brand_lab = rgb_array_to_lab(np.array([hex_to_rgb(h) for h in brand_hexes], dtype=np.uint8))

    per_colour = []
    for hex_value, lab in zip(brand_hexes, brand_lab):
        distances = [delta_e(lab, d) for d in dominant_lab]
        nearest = int(np.argmin(distances))
        closeness = max(0.0, 1.0 - distances[nearest] / CLOSENESS_ZERO_AT)
        per_colour.append({
            "brand_hex": hex_value,
            "nearest_image_hex": dominant[nearest]["hex"],
            "delta_e": round(distances[nearest], 2),
            "closeness": round(closeness * 100, 2),
        })
    palette_score = float(np.mean([c["closeness"] for c in per_colour]))

    small, _ = resize_for_analysis(rgb_image, max_side=160)
    pixel_lab = rgb_array_to_lab(small.reshape(-1, 3))
    # distance of every pixel to every brand colour -> nearest brand colour
    distances = np.linalg.norm(pixel_lab[:, None, :] - brand_lab[None, :, :], axis=2).min(axis=1)
    coverage = float((distances <= COVERAGE_DELTA_E).mean())
    coverage_score = min(1.0, coverage / COVERAGE_FULL_AT) * 100.0

    score = 0.7 * palette_score + 0.3 * coverage_score
    return {
        "score": round(score, 2),
        "palette_closeness": round(palette_score, 2),
        "coverage_fraction": round(coverage, 4),
        "coverage_score": round(coverage_score, 2),
        "per_colour": per_colour,
        "image_palette": [{"hex": c["hex"], "percentage": c["percentage"]} for c in dominant],
    }


def reference_similarity(rgb_image, reference_rgb_images):
    """Mean Hue-Saturation histogram similarity to the brand's reference illustrations."""
    return mean_similarity_to_set(rgb_image, reference_rgb_images)


def colour_consistency(rgb_image, sibling_rgb_images):
    """
    Mean histogram similarity to other assets of the same brand. A high value
    means this image's colour distribution matches the rest of the set,
    which is what "visual consistency across the ten stages" needs.
    """
    return mean_similarity_to_set(rgb_image, sibling_rgb_images)
