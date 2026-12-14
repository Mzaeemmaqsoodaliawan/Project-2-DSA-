

import math
import os

from PIL import Image, ImageDraw

W, H = 500, 700
S = 3                                   # draw 3x bigger, then shrink for smooth edges
GOLD = (232, 194, 106)
GOLD_DARK = (176, 130, 48)
CREAM = (250, 240, 214)


def blend(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def petal(cx, cy, length, width, angle):
    """Polygon of a rotated, pointed petal (a stretched diamond with curved sides)."""
    pts = []
    steps = 24
    for i in range(steps + 1):                       # one side, tip -> base
        t = i / steps
        r = length * t
        w = width * math.sin(math.pi * t)
        pts.append((r, w))
    for i in range(steps, -1, -1):                   # other side, base -> tip
        t = i / steps
        r = length * t
        w = width * math.sin(math.pi * t)
        pts.append((r, -w))
    ca, sa = math.cos(angle), math.sin(angle)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]


def main():
    img = Image.new("RGB", (W * S, H * S))
    d = ImageDraw.Draw(img)

    # --- deep red background with a soft vertical gradient ----------------------
    top, bottom = (150, 28, 48), (74, 10, 26)
    for y in range(H * S):
        d.line([(0, y), (W * S, y)], fill=blend(top, bottom, y / (H * S)))

    # --- diamond lattice ----------------------------------------------------------
    step = 56 * S
    lattice = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lattice)
    for k in range(-H * S, W * S + H * S, step):
        ld.line([(k, 0), (k + H * S, H * S)], fill=GOLD + (70,), width=2 * S)
        ld.line([(k, H * S), (k + H * S, 0)], fill=GOLD + (70,), width=2 * S)
    img.paste(lattice, (0, 0), lattice)
    d = ImageDraw.Draw(img)

    # --- frames ---------------------------------------------------------------------
    for inset, width, color in ((22, 5, CREAM), (36, 3, GOLD), (46, 2, GOLD_DARK)):
        d.rounded_rectangle([inset * S, inset * S, (W - inset) * S, (H - inset) * S],
                            radius=26 * S, outline=color, width=width * S)

    # corner diamonds
    for cx, cy in ((64, 64), (W - 64, 64), (64, H - 64), (W - 64, H - 64)):
        r = 13 * S
        d.polygon([(cx * S, cy * S - r), (cx * S + r, cy * S), (cx * S, cy * S + r),
                   (cx * S - r, cy * S)], fill=GOLD)
        r2 = 6 * S
        d.polygon([(cx * S, cy * S - r2), (cx * S + r2, cy * S), (cx * S, cy * S + r2),
                   (cx * S - r2, cy * S)], fill=(110, 16, 34))

    # --- central medallion ------------------------------------------------------------
    cx, cy = W * S // 2, H * S // 2
    for radius, fill, outline in ((196, (14, 30, 66), GOLD), (176, (22, 44, 92), GOLD_DARK)):
        d.ellipse([cx - radius * S, cy - radius * S, cx + radius * S, cy + radius * S],
                  fill=fill, outline=outline, width=5 * S)

    # big petals (gold) and small petals (cream) forming a rosette
    for i in range(12):
        a = 2 * math.pi * i / 12
        d.polygon(petal(cx, cy, 150 * S, 30 * S, a), fill=GOLD, outline=GOLD_DARK)
    for i in range(12):
        a = 2 * math.pi * (i + 0.5) / 12
        d.polygon(petal(cx, cy, 104 * S, 20 * S, a), fill=CREAM, outline=GOLD_DARK)
    for i in range(8):
        a = 2 * math.pi * i / 8
        d.polygon(petal(cx, cy, 70 * S, 15 * S, a), fill=(150, 28, 48), outline=GOLD_DARK)

    # hub
    for radius, fill in ((30, GOLD), (22, (14, 30, 66)), (12, GOLD)):
        d.ellipse([cx - radius * S, cy - radius * S, cx + radius * S, cy + radius * S], fill=fill)

    # small dots around the medallion edge
    for i in range(48):
        a = 2 * math.pi * i / 48
        x = cx + math.cos(a) * 186 * S
        y = cy + math.sin(a) * 186 * S
        r = 3 * S
        d.ellipse([x - r, y - r, x + r, y + r], fill=GOLD)

    img = img.resize((W, H), Image.LANCZOS)
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "images")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "card_back.png")
    img.save(path, optimize=True)
    print("Saved", path, img.size)


if __name__ == "__main__":
    main()
