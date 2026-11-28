"""Replace each sheet's main dish with the user's photo, keeping the entire bowl/tray.

The provided JPEGs use a grey/white checkerboard as a fake transparency layer.
Only exactly-neutral grey pixels (R==G==B, bright) are removed, via flood-fill from
the borders. The bowl rim (slightly warm / textured white) is therefore preserved.
"""
from collections import deque
from pathlib import Path

from PIL import Image

SRC = Path(r"C:\Users\ACER\Pictures\Nitro")
SHEETS = Path(__file__).parent.parent / "sheets"

JOBS = [
    ("pho_bo.jpg", "pho.png", 6),
    ("bun_cha.jpg", "buncha.png", 6),
    ("banh_xeo.jpg", "banhxeo.png", 22),   # pale blue-white studio background
    ("com_tam.jpg", "bunrieu.png", 6),
]
CELL = 1024
MAX_SIDE = 1400  # work at this size for speed


def checkerboard_cutout(path: Path, tol: int) -> Image.Image:
    img = Image.open(path).convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    w, h = img.size
    px = img.load()
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    op = out.load()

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

    def is_checker(r, g, b):
        # Near-neutral bright background; the dish (green/brown/food colours)
        # never matches, so the tray and bowl rim are preserved.
        return max(r, g, b) - min(r, g, b) <= tol and min(r, g, b) >= 170

    while q:
        x, y = q.popleft()
        r, g, b = px[x, y]
        if not is_checker(r, g, b):
            continue
        op[x, y] = (0, 0, 0, 0)
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h:
                i = ny * w + nx
                if not seen[i]:
                    seen[i] = 1
                    q.append((nx, ny))

    # Everything not reached by the flood-fill is the dish (including the bowl).
    for y in range(h):
        for x in range(w):
            i = y * w + x
            if not seen[i]:
                r, g, b = px[x, y]
                op[x, y] = (r, g, b, 255)

    bbox = out.getbbox()
    return out.crop(bbox) if bbox else out


def fit(img: Image.Image, cell: int = CELL, pad: int = 40) -> Image.Image:
    w, h = img.size
    s = min((cell - 2 * pad) / w, (cell - 2 * pad) / h)
    return img.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)


def main():
    for src, sheet_name, tol in JOBS:
        cut = fit(checkerboard_cutout(SRC / src, tol))
        path = SHEETS / sheet_name
        sheet = Image.open(path).convert("RGBA")
        for y in range(CELL):
            for x in range(CELL):
                sheet.putpixel((x, y), (0, 0, 0, 0))
        cx = (CELL - cut.width) // 2
        cy = (CELL - cut.height) // 2
        sheet.alpha_composite(cut, (cx, cy))
        sheet.save(path)
        print(f"updated {sheet_name}: dish {cut.size} at ({cx},{cy})", flush=True)


if __name__ == "__main__":
    main()
