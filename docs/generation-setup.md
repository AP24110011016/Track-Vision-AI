# Diffusion / Colab setup

## Model choice and licence
The application does not hard-code a model. The GPU service loads `MODEL_ID` (set in the notebook) and reports
the model id and the Hugging Face revision (commit hash) it actually loaded; those values are stored on every job.

| Model | Licence (check the model card before use) | Colab T4 |
|---|---|---|
| `stable-diffusion-v1-5/stable-diffusion-v1-5` (project default) | CreativeML OpenRAIL-M — use-based restrictions; commercial use allowed if the restrictions are passed on. Community mirror of the original RunwayML release, which was removed from Hugging Face in 2024. | yes, float16, 512×512 |
| `stabilityai/stable-diffusion-xl-base-1.0` | CreativeML Open RAIL++-M | slow, near memory limit |

Do not assume every pretrained model allows commercial use. Record the licence in your report.

## How text conditioning works here (for the viva)
1. The CLIP text encoder turns the prompt into embeddings (max **77 tokens** — longer prompts are cut, which is
   why the prompt builder warns and keeps sections short).
2. The seed fixes the initial random noise in the 64×64×4 latent space (for 512×512 output).
3. The U-Net predicts the noise to remove at each of `inference_steps`; classifier-free guidance
   (`guidance_scale`) pushes predictions towards the prompt and away from the negative prompt.
4. The VAE decodes the final latent into the RGB image.
The "Generative Reveal" animation in the UI is decorative; it does not show these real steps.

## Option A — service mode
1. Open `notebooks/diffusion_inference_colab.ipynb` in Colab, Runtime → T4 GPU.
2. Run cells 1-5 (GPU check, pinned installs, load `inference.py` from your GitHub repo or upload it, load model, test).
3. Run the "Service mode" cell. It prints:
   ```
   GENERATION_SERVICE_URL = https://<random>.trycloudflare.com
   GENERATION_SERVICE_TOKEN = <random>
   ```
4. On the Mac, in `.env`: `GENERATION_MODE=remote`, paste URL and token, restart `python run.py`.
5. Settings → Generation service → **Check now** should show *connected* with the model id and device.

## Option B — manual export / import (when no tunnel is possible)
1. Generation Studio → tick **Manual Colab import** → Generate. The job stays `queued` (waiting for import).
2. **Download manifest** (JSON with prompt, negative prompt, seed, guidance, steps, size, count).
3. Notebook → "Manual batch mode" cell → upload the manifest → download `trackvision_output.zip`.
4. Back in the studio: upload the PNGs, enter the printed `model_id`, revision and generation time → **Import**.
   Images are validated, stored, evaluated and the job becomes `completed`.

## Colab limitations
* Sessions disconnect when idle (~90 min) and have a maximum lifetime; free GPUs are not guaranteed.
* The quick-tunnel URL changes every session and has no uptime guarantee — update `.env` each time.
* Model weights (~4 GB) download on every new session.
* This is **not** a permanent production server. For production use a hosted GPU endpoint behind the same API.

## Service API contract
```
GET  /health
  200 {"status": "ok", "model_id": str, "model_version": str|null, "device": str}

POST /generate        Authorization: Bearer <GENERATION_SERVICE_TOKEN>
  request  {"prompt": str, "negative_prompt": str, "seed": int, "guidance_scale": float (1-15),
            "inference_steps": int (10-60), "width": int (256-1024), "height": int (256-1024),
            "num_images": int (1-4)}
  200      {"model_id": str, "model_version": str|null, "generation_time_ms": int,
            "images": [{"seed": int, "png_base64": str}, ...]}     image i uses seed + i
  400      {"error": "..."}   invalid fields        401  wrong token
```
The backend (`ml_engine/diffusion/generation_client.py`) treats timeouts, connection errors, HTTP errors, missing
images and undecodable images as a **failed job** with a user-safe message. `backend/tests/test_inference_contract.py`
runs the real service code against the real client using a fake pipeline.

## Development placeholder mode
`GENERATION_MODE=placeholder` draws deterministic shapes in the brand colours with a dark banner reading
"DEVELOPMENT PLACEHOLDER - NOT AI-GENERATED". Model id is `trackvision-placeholder (not a diffusion model)`,
`is_placeholder = true`, and the UI shows a "Placeholder · not AI" badge everywhere, including on the public
tracking page if a placeholder is approved for a demo.
