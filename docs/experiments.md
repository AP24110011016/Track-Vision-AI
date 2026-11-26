# Experiments and evaluation

**Status: all experiments pending.** The framework below is implemented and was executed once in placeholder
mode to confirm the pipeline runs end-to-end; placeholder numbers are not results and are not reported.

## Research question
Can brand information incorporated into text-conditioned diffusion prompts improve visual consistency of
generated logistics tracking illustrations compared with generic shipment prompts?

**Hypothesis H1.** Brand-aware prompts give higher brand colour scores (B) and higher within-set colour
consistency across the ten stages than generic prompts, at equal seeds and settings.

## Experiments
| # | Config | Variable | Fixed | Main measures |
|---|---|---|---|---|
| 1 + 6 | `baseline/exp1_generic_vs_brand.json` | generic vs brand-aware prompt | brand, 10 events, seeds 1001-1003, guidance 7.5, 30 steps, 512² | B, within-variant consistency across the 10 stages, Q |
| 2 | `prompt_variations/exp2_colour_descriptions.json` | colour words vs hex codes | 3 events, seeds | B |
| 3 | `prompt_variations/exp3_composition.json` | art direction | 3 events | Q, event rules, human event rating |
| 4 | `prompt_variations/exp4_guidance_settings.json` | guidance 5 / 7.5 / 10 | 2 events, seeds | B, Q, generation time |
| 5 | Visual Lab → "Automatic ranking vs human preference" | – | human-rated assets | Spearman ρ between automatic score (B, Q, rules) and human score |

## Procedure
1. Start the Colab service (or use manual import) and set `GENERATION_MODE=remote`.
2. `flask --app run seed` (fictional brands) — or create your own brand with permissioned references.
3. Run, e.g. `python experiments/run_experiment.py --config experiments/baseline/exp1_generic_vs_brand.json`.
   Each image becomes a normal job + asset (visible in the UI) and an `experiment_runs` row storing experiment key,
   variant, brand, event, prompt version, prompt, model id, seed, settings, asset id and metrics.
4. Output: `experiments/results/<key>_<timestamp>/runs.csv` and `summary.json`.
5. Human evaluation: at least two raters per image, blind to variant (export images with random names or use
   the Visual Lab without looking at the prompt). Rate 1-5 brand consistency and event suitability in the
   Visual Lab, or fill `dataset/annotations/human_ratings_template.csv`.
6. Summarise with human ratings joined in:
   `python experiments/summarize_experiment.py --experiment EXP1-generic-vs-brand [--annotations ratings.csv]`
   → `results/<key>_summary_<timestamp>/{annotated_runs.csv, summary.json}` with n, mean, std, min, max per
   metric and variant, mean human ratings, within-variant consistency and Spearman ρ (automatic vs human).
   With a CSV, several raters per image are averaged and their spread is reported.
7. Report means **and** spread (std/min/max) per variant, n, model id + revision, and the exact config file.

## Metrics and why
| Metric | Computation | Why | Limitation |
|---|---|---|---|
| Brand colour similarity (B) | 70 % palette closeness (nearest k-means colour per brand colour, `1 − ΔE/50`) + 30 % coverage (pixels within ΔE 25, full at 60 %) | measures whether and how much brand colours are used | colour only, no semantics |
| Histogram similarity | 2-D Hue-Saturation histogram, `1 − Bhattacharyya` | distribution-level colour match to references | ignores shapes/layout |
| Colour consistency | mean pairwise histogram similarity within a set | the research question is about consistency across stages | a set of identical images scores 100 |
| Resolution / aspect | shorter side ≥ 512; closeness to 1:1, 4:3, 3:4, 16:9 | layout suitability | – |
| Sharpness | variance of Laplacian on a 512-px-wide grey image, log-scaled | detects blur | flat art has fewer edges |
| Event rules | not blank, not too dark, calm problem states (<20 % saturated red), bright delivered state | catch obviously unsuitable images | cannot confirm the scene is right |
| Human ratings | 1-5 → `(r−1)/4·100` | only humans judge brand feel and scene correctness | subjective, small n |
| Generation time | reported by service | practicality | depends on GPU |

## TrackVision Score (hypothesis)
`TVS = 0.35 B + 0.25 Q + 0.20 E + 0.20 H` (0-100). `E = 0.3·rules + 0.7·human event rating` once rated.
Without human ratings the weights are re-normalised over available parts and the score is flagged
*provisional*. Weights are initial guesses; experiment 5 can be used to check whether TVS ordering agrees with
human preference and, with enough data, to fit better weights.

## Threats to validity
* Small sample (3 brands × 10 events × few seeds); report it as a pilot study.
* Fictional brands drawn from simple shapes are not representative of real brand systems.
* B rewards brand-aware prompts partly by construction (they mention the colours) — this is why human
  ratings and consistency are also reported.
* Raters who know the hypothesis may be biased → blind the variant.
* Single model and sampler; results may not transfer to other models.
* Placeholder outputs must never be mixed with diffusion outputs (`is_placeholder` flag, `PIPELINE-CHECK_` folders).
