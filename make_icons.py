"""Generate Rail Baron: Train Empire PWA icons (icon.png, icon-192.png, icon-512.png)."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent


def draw_icon(size: int) -> Image.Image:
    # Draw at 4x supersample for crisp anti-aliased edges
    S = max(512, size * 2)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Rounded square navy-amber background
    pad = int(S * 0.04)
    r = int(S * 0.22)
    d.rounded_rectangle([pad, pad, S - pad, S - pad], radius=r, fill=(18, 30, 56, 255))

    # Sunset horizon glow arc
    d.ellipse([int(S * 0.14), int(S * 0.16), int(S * 0.86), int(S * 0.88)], fill=(234, 88, 12, 255))
    d.ellipse([int(S * 0.22), int(S * 0.24), int(S * 0.78), int(S * 0.80)], fill=(251, 191, 36, 255))

    # Foreground dark ground band
    d.rounded_rectangle([pad, int(S * 0.67), S - pad, S - pad], radius=r // 2, fill=(15, 23, 42, 255))
    d.rectangle([pad, int(S * 0.67), S - pad, int(S * 0.78)], fill=(15, 23, 42, 255))

    # Perspective steel rails & sleepers
    d.polygon([
        (int(S * 0.44), int(S * 0.67)),
        (int(S * 0.56), int(S * 0.67)),
        (int(S * 0.84), int(S * 0.95)),
        (int(S * 0.16), int(S * 0.95)),
    ], fill=(51, 65, 85, 255))
    for t in (0.71, 0.76, 0.82, 0.89):
        half_w = 0.07 + (t - 0.67) * 0.88
        y = int(S * t)
        h = max(3, int(S * 0.02))
        d.rectangle([int(S * (0.5 - half_w)), y, int(S * (0.5 + half_w)), y + h], fill=(120, 53, 15, 255))
    d.line([(int(S * 0.45), int(S * 0.67)), (int(S * 0.23), int(S * 0.95))], fill=(226, 232, 240, 255), width=int(S * 0.022))
    d.line([(int(S * 0.55), int(S * 0.67)), (int(S * 0.77), int(S * 0.95))], fill=(226, 232, 240, 255), width=int(S * 0.022))

    # Steam puffs rising from stack
    for cx, cy, rad in ((0.50, 0.26, 0.055), (0.57, 0.20, 0.068), (0.66, 0.16, 0.05)):
        d.ellipse([
            int(S * (cx - rad)), int(S * (cy - rad)),
            int(S * (cx + rad)), int(S * (cy + rad)),
        ], fill=(248, 250, 252, 235))

    # Front-view stylized locomotive
    # Smokestack
    d.rectangle([int(S * 0.46), int(S * 0.28), int(S * 0.54), int(S * 0.40)], fill=(30, 41, 59, 255))
    d.rectangle([int(S * 0.43), int(S * 0.27), int(S * 0.57), int(S * 0.31)], fill=(15, 23, 42, 255))

    # Cab silhouette behind boiler
    d.rounded_rectangle([int(S * 0.29), int(S * 0.34), int(S * 0.71), int(S * 0.62)], radius=int(S * 0.03), fill=(185, 28, 28, 255))
    d.rounded_rectangle([int(S * 0.25), int(S * 0.32), int(S * 0.75), int(S * 0.37)], radius=int(S * 0.02), fill=(251, 191, 36, 255))
    # Cab windows
    d.rounded_rectangle([int(S * 0.33), int(S * 0.40), int(S * 0.44), int(S * 0.49)], radius=int(S * 0.015), fill=(186, 230, 253, 255))
    d.rounded_rectangle([int(S * 0.56), int(S * 0.40), int(S * 0.67), int(S * 0.49)], radius=int(S * 0.015), fill=(186, 230, 253, 255))

    # Boiler barrel
    d.ellipse([int(S * 0.34), int(S * 0.39), int(S * 0.66), int(S * 0.69)], fill=(30, 41, 59, 255))
    d.ellipse([int(S * 0.37), int(S * 0.42), int(S * 0.63), int(S * 0.66)], fill=(51, 65, 85, 255))
    # Warm headlight
    d.ellipse([int(S * 0.45), int(S * 0.46), int(S * 0.55), int(S * 0.56)], fill=(254, 240, 138, 255))
    d.ellipse([int(S * 0.47), int(S * 0.48), int(S * 0.53), int(S * 0.54)], fill=(255, 255, 255, 255))

    # Buffer beam & cowcatcher
    d.rounded_rectangle([int(S * 0.27), int(S * 0.63), int(S * 0.73), int(S * 0.70)], radius=int(S * 0.02), fill=(220, 38, 38, 255))
    d.polygon([
        (int(S * 0.34), int(S * 0.70)),
        (int(S * 0.66), int(S * 0.70)),
        (int(S * 0.72), int(S * 0.78)),
        (int(S * 0.28), int(S * 0.78)),
    ], fill=(245, 158, 11, 255))
    # Gold border ring
    d.rounded_rectangle([pad, pad, S - pad, S - pad], radius=r, outline=(251, 191, 36, 220), width=max(4, int(S * 0.022)))

    return img.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    targets = {
        "icon.png": 512,
        "icon-192.png": 192,
        "icon-512.png": 512,
    }
    for name, sz in targets.items():
        out = ROOT / name
        draw_icon(sz).save(out, "PNG")
        print(f"Wrote {out.name} ({sz}x{sz})")


if __name__ == "__main__":
    main()
