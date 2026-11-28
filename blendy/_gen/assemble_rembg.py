"""Assemble 4 transparent 2048x2048 food sheets using rembg AI background removal."""
from pathlib import Path
from io import BytesIO

from PIL import Image
from rembg import remove, new_session

ROOT = Path(__file__).parent
RAW = ROOT / "raw"
OUT = ROOT.parent / "sheets"
OUT.mkdir(exist_ok=True)

GROUPS = {
    "pho": ["pho_main", "pho_cilantro", "pho_lime", "pho_sprouts"],
    "buncha": ["buncha_main", "buncha_pork", "buncha_papaya", "buncha_herbs"],
    "banhxeo": ["banhxeo_main", "banhxeo_shrimp", "banhxeo_sprouts", "banhxeo_herbs"],
    "bunrieu": ["bunrieu_main", "bunrieu_crab", "bunrieu_tomato", "bunrieu_herbs"],
}

CELL = 1024
SHEET = CELL * 2


def cutout(session, path: Path) -> Image.Image:
    img = Image.open(path).convert("RGB")
    w, h = img.size
    img = img.crop((0, 0, w, int(h * 0.92)))  # drop stamped watermark strip
    result = remove(img, session=session, alpha_matting=True,
                    alpha_matting_foreground_threshold=240,
                    alpha_matting_background_threshold=15,
                    alpha_matting_erode_size=8)
    return result.convert("RGBA")


def fit_into(img: Image.Image, cell: int, pad: int = 80) -> Image.Image:
    maxw = maxh = cell - 2 * pad
    w, h = img.size
    scale = min(maxw / w, maxh / h)
    nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
    return img.resize((nw, nh), Image.LANCZOS)


def main():
    session = new_session("u2net")
    for name, keys in GROUPS.items():
        sheet = Image.new("RGBA", (SHEET, SHEET), (0, 0, 0, 0))
        missing = [k for k in keys if not (RAW / (k + ".jpg")).exists()]
        if missing:
            print("skip", name, "missing", missing, flush=True)
            continue
        for idx, key in enumerate(keys):
            cut = cutout(session, RAW / (key + ".jpg"))
            cut = fit_into(cut, CELL)
            cx = (idx % 2) * CELL + (CELL - cut.width) // 2
            cy = (idx // 2) * CELL + (CELL - cut.height) // 2
            sheet.alpha_composite(cut, (cx, cy))
        dest = OUT / (name + ".png")
        sheet.save(dest)
        print(f"saved {dest.name} {dest.stat().st_size} bytes", flush=True)


if __name__ == "__main__":
    main()
