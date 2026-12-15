"""给图加白边，避免 PlantUML 自动裁切贴边。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

PAD = 40


def border_is_white(img: Image.Image, ring: int = PAD - 8) -> bool:
    w, h = img.size
    px = img.load()
    for x in range(w):
        for y in list(range(ring)) + list(range(h - ring, h)):
            if px[x, y][:3] != (255, 255, 255):
                return False
    for y in range(h):
        for x in list(range(ring)) + list(range(w - ring, w)):
            if px[x, y][:3] != (255, 255, 255):
                return False
    return True


def pad(path: Path) -> None:
    img = Image.open(path).convert("RGB")
    if border_is_white(img):
        print(f"跳过 {path.name}")
        return
    w, h = img.size
    canvas = Image.new("RGB", (w + 2 * PAD, h + 2 * PAD), "white")
    canvas.paste(img, (PAD, PAD))
    canvas.save(path)
    print(f"补白边 {path.name} → {canvas.size[0]}x{canvas.size[1]}")


def main() -> None:
    img_dir = Path(__file__).resolve().parents[1] / "docs" / "img"
    for path in sorted(img_dir.glob("*.png")):
        pad(path)


if __name__ == "__main__":
    main()