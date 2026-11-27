"""Turn the 16 white-background cutouts into 4 transparent 2048x2048 sheets.

Each sheet is a 2x2 grid: main dish in the top-left cell, three ingredients in the others.
Background is removed by flood-fill from the image borders, so soft grey/white gradients
around the subject are handled instead of relying on a fixed white threshold.
"""
from collections import deque
from pathlib import Path

from PIL import Image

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


def cutout(path: Path) -> Image.Image:
    img = Image.open(path).convert("RGBA")
    w, h = img.size
    # Free service stamps a small watermark in the bottom-right corner; drop that strip.
    img = img.crop((0, 0, w, int(h * 0.92)))
    w, h = img.size
    px = img.load()

    # Flood-fill from the border: any pixel close in colour to the border background
    # becomes transparent. Soft edges are kept with a small feather band.
    seen = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            i = y * w + x
            if not seen[i]:
                seen[i] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            i = y * w + x
            if not seen[i]:
                seen[i] = 1
                q.append((x, y))

    # Reference background colour = median-ish colour sampled from the top-left corner.
    br, bg, bb = px[0, 0][:3]
    TOL = 42  # colour distance allowed as background
    soft = []
    while q:
        x, y = q.popleft()
        r, g, b, _ = px[x, y]
        dist = max(abs(r - br), abs(g - bg), abs(b - bb))
        if dist > TOL:
            continue
        # soft edge: partial alpha near the tolerance boundary
        alpha = 0 if dist < TOL * 0.75 else int(255 * (dist - TOL * 0.75) / (TOL * 0.25))
        if alpha < 255:
            soft.append((x, y, alpha))
        px[x, y] = (r, g, b, 0)
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h:
                i = ny * w + nx
                if not seen[i]:
                    seen[i] = 1
                    q.append((nx, ny))
    # Feather: for soft-edge neighbours that survived, gently reduce alpha.
    for x, y, a in soft:
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h:
                r, g, b, old = px[nx, ny]
                if old > 0:
                    px[nx, ny] = (r, g, b, min(old, a + 60))

    # Global sweep: remove any remaining bright, near-neutral pixels even if
    # they were enclosed by a soft shadow (flood-fill cannot reach those).
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            mx, mn = max(r, g, b), min(r, g, b)
            if mn > 205 and (mx - mn) < 45:
                # bright neutral background (or soft shadow on white)
                px[x, y] = (r, g, b, 0)
            elif mn > 180 and (mx - mn) < 30:
                alpha = max(0, min(255, int(255 * (220 - mn) / 40)))
                px[x, y] = (r, g, b, min(a, alpha))

    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    return img


def fit_into(img: Image.Image, cell: int, pad: int = 70) -> Image.Image:
    maxw = maxh = cell - 2 * pad
    w, h = img.size
    scale = min(maxw / w, maxh / h)
    nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
    return img.resize((nw, nh), Image.LANCZOS)


def main():
    for name, keys in GROUPS.items():
        sheet = Image.new("RGBA", (SHEET, SHEET), (0, 0, 0, 0))
        missing = [k for k in keys if not (RAW / (k + ".jpg")).exists()]
        if missing:
            print("skip", name, "missing", missing, flush=True)
            continue
        for idx, key in enumerate(keys):
            cut = cutout(RAW / (key + ".jpg"))
            cut = fit_into(cut, CELL)
            cx = (idx % 2) * CELL + (CELL - cut.width) // 2
            cy = (idx // 2) * CELL + (CELL - cut.height) // 2
            sheet.alpha_composite(cut, (cx, cy))
        dest = OUT / (name + ".png")
        sheet.save(dest)
        # report alpha coverage
        alpha = sheet.getchannel("A")
        hist = alpha.histogram()
        opaque = sum(hist[200:]) / (SHEET * SHEET)
        print(f"saved {dest.name} {dest.stat().st_size} bytes opaque={opaque:.1%}", flush=True)


if __name__ == "__main__":
    main()
