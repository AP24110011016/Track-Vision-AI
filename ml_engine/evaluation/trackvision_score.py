"""
TrackVision Score (TVS) - an initial research hypothesis, NOT a proven metric.

    TVS = 0.35 B + 0.25 Q + 0.20 E + 0.20 H        (all components 0-100)

B = brand colour similarity     (automatic, OpenCV)
Q = image quality               (automatic, OpenCV)
E = event suitability           (explicit rules + human event rating)
H = human brand-consistency rating

Normalisation: every component is already on 0-100. Human ratings on a 1-5
scale are mapped with (rating - 1) / 4 * 100, so 1 -> 0 and 5 -> 100.

Missing components: before a human has rated an image, H (and the human
part of E) are unknown. We then re-normalise the weights over the available
components and mark the score as *provisional*. Provisional scores are only
for ordering candidates; they should not be reported as final results.
"""
import cv2
import numpy as np

WEIGHTS = {"B": 0.35, "Q": 0.25, "E": 0.20, "H": 0.20}
HUMAN_EVENT_WEIGHT_IN_E = 0.7  # once a human rated event suitability, it dominates E


def rating_to_score(rating):
    if rating is None:
        return None
    return (int(rating) - 1) / 4 * 100.0


def compute_tvs(brand_score, quality_score, event_score, human_score):
    components = {"B": brand_score, "Q": quality_score, "E": event_score, "H": human_score}
    available = {k: v for k, v in components.items() if v is not None}
    if not available:
        return None, True
    weight_total = sum(WEIGHTS[k] for k in available)
    score = sum(WEIGHTS[k] * v for k, v in available.items()) / weight_total
    provisional = len(available) < len(components)
    return round(score, 2), provisional


def event_rule_checks(rgb_image, event):
    """
    Explicit, explainable rules for event suitability. They catch obviously
    unsuitable images; they cannot confirm the image shows the right scene
    (that needs a human reviewer).
    """
    hsv = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2HSV)
    grey = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2GRAY)
    brightness = float(hsv[:, :, 2].mean() / 255.0)
    contrast = float(grey.std())
    hue, sat, val = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    # float(...) turns NumPy numbers into plain Python ones. Without it, `strong_red < 0.20` is a NumPy
    # bool, which the JSON column cannot store (it crashed every Delayed/Exception job).
    strong_red = float((((hue < 8) | (hue > 172)) & (sat > 150) & (val > 90)).mean())

    rules = [
        {
            "rule": "has_visible_content",
            "description": "Image is not blank (grey-level standard deviation above 12).",
            "passed": bool(contrast > 12),
            "value": round(contrast, 2),
        },
        {
            "rule": "not_too_dark",
            "description": "Average brightness above 0.30 so the illustration reads clearly.",
            "passed": bool(brightness > 0.30),
            "value": round(brightness, 3),
        },
    ]
    if event["is_problem"]:
        rules.append({
            "rule": "calm_problem_state",
            "description": "Delay/exception art should stay calm: under 20% saturated red pixels.",
            "passed": bool(strong_red < 0.20),
            "value": round(strong_red, 4),
        })
    if event["code"] == "delivered":
        rules.append({
            "rule": "positive_delivered_state",
            "description": "Delivered art should feel warm and bright: brightness above 0.45.",
            "passed": bool(brightness > 0.45),
            "value": round(brightness, 3),
        })
    passed = sum(1 for r in rules if r["passed"])
    score = 100.0 * passed / len(rules)
    return round(score, 2), rules


def combine_event_score(rule_score, human_event_rating):
    human = rating_to_score(human_event_rating)
    if human is None:
        return rule_score
    return round((1 - HUMAN_EVENT_WEIGHT_IN_E) * rule_score + HUMAN_EVENT_WEIGHT_IN_E * human, 2)


def mean_or_none(values):
    values = [v for v in values if v is not None]
    return float(np.mean(values)) if values else None
