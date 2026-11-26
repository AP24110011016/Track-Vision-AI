"""
Create the controlled starter dataset for TrackVision AI.

  * 3 FICTIONAL brands (none of them is a real company)
  * a simple logo and 5 reference illustrations per brand, drawn here with
    Pillow from basic shapes - so the images are self-created and free to use
  * the ten shipment stage definitions as JSON
  * an empty human-annotation template (filled in during experiments)

Run from the project root:  python scripts/create_dataset.py
"""
import csv
import json
import random
import sys
import zlib
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ml_engine.prompt_engine.event_templates import SHIPMENT_EVENTS  # noqa: E402

LICENCE = "CC0-1.0 (self-created by scripts/create_dataset.py for TrackVision AI)"

BRANDS = [
    {
        "slug": "evergreen-express",
        "name": "Evergreen Express (Sample)",
        "description": "Fictional regional courier focused on calm, dependable, eco-friendly delivery.",
        "tone": "calm, dependable, friendly",
        "illustration_style": "flat vector illustration, rounded shapes, soft paper texture",
        "composition_notes": "subject on the left third, gentle hills",
        "colours": {"primary": "#2F5D46", "secondary": "#F2EBDD", "accent": "#C8893E"},
        "sky": "#DCE8DF",
    },
    {
        "slug": "harbor-line",
        "name": "Harbor Line Logistics (Sample)",
        "description": "Fictional international freight forwarder with a precise, maritime identity.",
        "tone": "precise, trustworthy, professional",
        "illustration_style": "clean geometric flat illustration, thin outlines, minimal detail",
        "composition_notes": "wide horizon line, lots of sky",
        "colours": {"primary": "#1F3A5F", "secondary": "#E4ECF2", "accent": "#3FA7A3"},
        "sky": "#CFDDE8",
    },
    {
        "slug": "saffron-swift",
        "name": "Saffron Swift Couriers (Sample)",
        "description": "Fictional same-day city courier with an energetic, warm personality.",
        "tone": "energetic, warm, optimistic",
        "illustration_style": "bold flat illustration, chunky shapes, playful proportions",
        "composition_notes": "dynamic diagonal composition",
        "colours": {"primary": "#E39B2D", "secondary": "#2E2A28", "accent": "#F6E7C8"},
        "sky": "#FBEFD9",
    },
]

SCENES = ["truck_road", "parcel_stack", "house_doorstep", "warehouse", "van_city"]


def hex_rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def draw_logo(brand, path):
    size = 512
    image = Image.new("RGBA", (size, size), (255, 255, 255, 255))
    draw = ImageDraw.Draw(image)
    primary, secondary, accent = (hex_rgb(brand["colours"][k]) for k in ("primary", "secondary", "accent"))
    draw.rounded_rectangle([56, 56, 456, 456], radius=96, fill=primary)
    # an abstract parcel mark
    draw.polygon([(256, 130), (380, 195), (256, 260), (132, 195)], fill=accent)
    draw.polygon([(132, 195), (256, 260), (256, 395), (132, 330)], fill=secondary)
    draw.polygon([(380, 195), (256, 260), (256, 395), (380, 330)], fill=accent)
    draw.line([(194, 162), (318, 228)], fill=primary, width=10)
    image.save(path)


def draw_scene(brand, scene, seed, path):
    rng = random.Random(seed)
    width = height = 512
    primary, secondary, accent = (hex_rgb(brand["colours"][k]) for k in ("primary", "secondary", "accent"))
    sky = hex_rgb(brand["sky"])
    image = Image.new("RGB", (width, height), sky)
    draw = ImageDraw.Draw(image)
    horizon = rng.randint(300, 350)
    draw.rectangle([0, horizon, width, height], fill=secondary)
    draw.ellipse([rng.randint(320, 400), 50, rng.randint(420, 480), 130], fill=accent)  # sun

    if scene in ("truck_road", "van_city"):
        draw.rectangle([0, horizon + 60, width, horizon + 110], fill=(90, 90, 90))
        for x in range(0, width, 70):
            draw.rectangle([x, horizon + 82, x + 35, horizon + 88], fill=(240, 240, 240))
        if scene == "van_city":
            for i in range(4):
                bx = 20 + i * 125
                draw.rectangle([bx, horizon - rng.randint(90, 170), bx + 95, horizon], fill=primary)
        body_w = 210 if scene == "truck_road" else 170
        x0, y0 = 140, horizon + 10
        draw.rounded_rectangle([x0, y0 - 80, x0 + body_w, y0 + 50], radius=12, fill=primary)
        draw.rounded_rectangle([x0 + body_w, y0 - 40, x0 + body_w + 70, y0 + 50], radius=10, fill=accent)
        for wx in (x0 + 40, x0 + body_w + 20):
            draw.ellipse([wx - 22, y0 + 32, wx + 22, y0 + 76], fill=(40, 40, 40))
    elif scene == "parcel_stack":
        for i, (bw, bh) in enumerate([(170, 120), (130, 100), (100, 80)]):
            bx = 170 + rng.randint(-20, 20)
            by = horizon + 60 - sum(h for _, h in [(170, 120), (130, 100), (100, 80)][:i + 1])
            draw.rectangle([bx, by, bx + bw, by + bh], fill=accent if i % 2 == 0 else primary,
                           outline=(60, 50, 40), width=3)
            draw.rectangle([bx + bw // 2 - 8, by, bx + bw // 2 + 8, by + bh], fill=secondary)
    elif scene == "house_doorstep":
        draw.rectangle([120, horizon - 170, 400, horizon + 40], fill=primary)
        draw.polygon([(100, horizon - 170), (260, horizon - 280), (420, horizon - 170)], fill=accent)
        draw.rectangle([230, horizon - 70, 300, horizon + 40], fill=secondary)
        draw.rectangle([310, horizon + 10, 370, horizon + 55], fill=accent, outline=(60, 50, 40), width=3)
    elif scene == "warehouse":
        draw.rectangle([60, horizon - 160, 452, horizon + 40], fill=primary)
        draw.polygon([(40, horizon - 160), (256, horizon - 230), (472, horizon - 160)], fill=accent)
        for i in range(3):
            draw.rectangle([100 + i * 120, horizon - 60, 180 + i * 120, horizon + 40], fill=secondary)
        draw.rectangle([0, horizon + 70, width, horizon + 90], fill=(70, 70, 70))
        for i in range(4):
            draw.rectangle([40 + i * 120, horizon + 40, 100 + i * 120, horizon + 70], fill=accent)
    image.save(path)


def main():
    brands_dir = ROOT / "dataset" / "brands"
    for brand in BRANDS:
        folder = brands_dir / brand["slug"]
        (folder / "references").mkdir(parents=True, exist_ok=True)
        draw_logo(brand, folder / "logo.png")
        references = []
        for index, scene in enumerate(SCENES):
            filename = f"{index + 1:02d}_{scene}.png"
            draw_scene(brand, scene, seed=zlib.crc32(f"{brand['slug']}-{scene}".encode()) % 10_000 + index, path=folder / "references" / filename)
            references.append({"file": f"references/{filename}", "scene": scene, "source": "scripts/create_dataset.py",
                               "licence": LICENCE})
        metadata = {k: v for k, v in brand.items() if k not in ("slug", "sky")}
        metadata.update({"is_fictional": True, "logo": {"file": "logo.png", "licence": LICENCE},
                         "references": references})
        (folder / "brand.json").write_text(json.dumps(metadata, indent=2))

    stages_dir = ROOT / "dataset" / "shipment_stages"
    stages_dir.mkdir(parents=True, exist_ok=True)
    (stages_dir / "events.json").write_text(json.dumps(SHIPMENT_EVENTS, indent=2))

    annotations = ROOT / "dataset" / "annotations" / "human_ratings_template.csv"
    annotations.parent.mkdir(parents=True, exist_ok=True)
    with annotations.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["experiment_id", "asset_id", "brand_slug", "event_code", "variant", "rater_id",
                         "brand_consistency_1_to_5", "event_suitability_1_to_5", "preferred_in_pair", "comment"])
    print("Dataset created in", ROOT / "dataset")


if __name__ == "__main__":
    main()
