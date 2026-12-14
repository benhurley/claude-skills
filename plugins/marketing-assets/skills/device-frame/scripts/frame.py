#!/usr/bin/env python3
"""Put a generic iPhone or Android frame around screenshots. Requires Pillow.

The frame is drawn to fit each screenshot, so the screenshot is never cropped to a fixed aspect
ratio or stretched. Every dimension is a fraction of the screenshot's short side.
"""
import argparse
import io
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageCms, ImageColor, ImageDraw, ImageFilter, ImageOps
except ImportError:
    sys.exit("Pillow is not installed for this Python. See Setup in SKILL.md.")


@dataclass(frozen=True)
class Device:
    bezel: float  # black border between the screen and the metal rail
    rail: float
    radius: float  # screen corner radius
    cutout: tuple  # width, height, distance from the top of the screen
    status_bar: float  # height of the strip added by --status-bar
    left_buttons: tuple  # (start, end) down the side
    right_buttons: tuple


DEVICES = {
    "iphone": Device(0.034, 0.013, 0.14, (0.31, 0.092, 0.03), 0.152,
                     ((0.34, 0.42), (0.51, 0.66), (0.70, 0.85)), ((0.56, 0.81),)),
    "android": Device(0.030, 0.010, 0.08, (0.056, 0.056, 0.032), 0.12,
                      (), ((0.50, 0.63), (0.72, 0.98))),
}
COLORS = {"black": "#3a3b3f", "silver": "#c9cbd0", "gold": "#d8c3a5", "blue": "#47566b"}
BUTTON_DEPTH = 0.007
# Shadow, as fractions of the framed device's short side.
SHADOW_BLUR, SHADOW_DROP, SHADOW_OPACITY = 0.05, 0.035, 0.38
SHADOW_ROOM = SHADOW_BLUR * 2.5 + SHADOW_DROP


def warn(message):
    print(f"warning: {message}", file=sys.stderr)


def rounded_mask(size, radius):
    """Antialiased rounded rectangle; only the corner is supersampled, so it stays fast."""
    w, h = size
    r = min(round(radius), w // 2, h // 2)
    mask = Image.new("L", size, 255)
    if r < 1:
        return mask
    corner = Image.new("L", (r * 8, r * 8), 0)
    ImageDraw.Draw(corner).ellipse((0, 0, r * 16 - 1, r * 16 - 1), fill=255)
    corner = corner.resize((r, r), Image.Resampling.LANCZOS)
    mask.paste(corner, (0, 0))
    mask.paste(ImageOps.mirror(corner), (w - r, 0))
    mask.paste(ImageOps.flip(corner), (0, h - r))
    mask.paste(ImageOps.flip(ImageOps.mirror(corner)), (w - r, h - r))
    return mask


def shade(rgb, factor):
    return tuple(min(255, round(c * factor)) for c in rgb)


def load(path):
    """Open as upright sRGB. Phone screenshots are often Display P3, which browsers and the
    frame colors would otherwise disagree about."""
    image = Image.open(path)
    icc = image.info.get("icc_profile")
    image = ImageOps.exif_transpose(image).convert("RGBA")
    flat = Image.new("RGBA", image.size, "white")
    flat.alpha_composite(image)
    flat = flat.convert("RGB")
    if icc:
        try:
            flat = ImageCms.profileToProfile(
                flat, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile("sRGB"))
        except ImageCms.PyCMSError:
            warn(f"{path}: unreadable color profile, treating it as sRGB")
    return flat


def add_status_bar(screen, height):
    """Blank strip above the screenshot, in the most common color of its top row."""
    w, h = screen.size
    top = screen.crop((0, 0, w, 1))
    color = max(top.getcolors(w))[1]
    out = Image.new("RGB", (w, h + height), color)
    out.paste(screen, (0, height))
    return out


def frame(screen, device, color, cutout=True, status_bar=False):
    landscape = screen.width > screen.height
    if landscape:  # work in portrait, with the top of the phone on the left
        screen = screen.transpose(Image.Transpose.ROTATE_270)
    unit = screen.width
    if status_bar:
        screen = add_status_bar(screen, round(device.status_bar * unit))
    w, h = screen.size

    def px(fraction):
        return max(1, round(fraction * unit))

    rail, bezel, depth = px(device.rail), px(device.bezel), px(BUTTON_DEPTH)
    edge = rail + bezel
    radius = device.radius * unit
    body = (w + 2 * edge, h + 2 * edge)
    out = Image.new("RGBA", (body[0] + 2 * depth, body[1]), (0, 0, 0, 0))

    # Buttons go first so the body covers their inner half.
    for x, buttons in ((0, device.left_buttons), (body[0] - depth, device.right_buttons)):
        for start, end in buttons:
            size = (depth * 3, px(end - start))
            if edge + px(end) < body[1] - edge - radius:
                out.paste(shade(color, 0.82), (x, edge + px(start)), rounded_mask(size, depth * 0.7))

    # Nested rounded rectangles: dark outer edge, bright rail, rail, black bezel, screen.
    for inset, fill in ((0, shade(color, 0.7)), (max(1, rail // 5), shade(color, 1.25)),
                        (max(1, rail // 2), color), (rail, (8, 8, 10)), (edge, screen)):
        size = (body[0] - 2 * inset, body[1] - 2 * inset)
        mask = rounded_mask(size, radius + edge - inset)
        layer = fill if isinstance(fill, Image.Image) else Image.new("RGB", size, fill)
        at = (depth + inset, inset)
        # Composite, not paste: pasting would thin the alpha where a layer's corner is antialiased.
        layer = layer.convert("RGBA")
        layer.putalpha(mask)
        out.alpha_composite(layer, at)

    if cutout:
        cw, ch, top = (px(v) for v in device.cutout)
        out.paste((0, 0, 0, 255), (depth + edge + (w - cw) // 2, edge + top),
                  rounded_mask((cw, ch), ch / 2))
    return out.transpose(Image.Transpose.ROTATE_90) if landscape else out


def parse_color(value):
    try:
        return ImageColor.getrgb(value)[:3]
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a color: {value}")


def parse_background(value):
    if value == "transparent":
        return None
    colors = [parse_color(part.strip()) for part in value.split(",")]
    if len(colors) > 2:
        raise argparse.ArgumentTypeError("use one color, or two for a gradient")
    return colors


def parse_canvas(value):
    try:
        w, h = (int(part) for part in value.lower().split("x"))
        if w > 0 and h > 0:
            return w, h
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected WIDTHxHEIGHT, e.g. 1200x630")


def make_background(size, colors):
    if colors is None:
        return Image.new("RGBA", size, (0, 0, 0, 0))
    if len(colors) == 1:
        return Image.new("RGBA", size, colors[0] + (255,))
    ramp = Image.linear_gradient("L").resize(size, Image.Resampling.BICUBIC)
    return Image.composite(Image.new("RGB", size, colors[1]),
                           Image.new("RGB", size, colors[0]), ramp).convert("RGBA")


def lay_out(phone, background, padding, shadow, width, canvas):
    """Scale the framed phone, then place it on the background."""
    short = min(phone.size)
    if canvas:
        margin = min(canvas) * (0.08 if padding is None else padding)
        scale = min((canvas[0] - 2 * margin) / phone.width, (canvas[1] - 2 * margin) / phone.height)
    else:
        fraction = max(padding or 0, SHADOW_ROOM if shadow else 0)
        scale = width / (phone.width + 2 * fraction * short) if width else 1
    if scale > 1.01:
        warn(f"upscaling {scale:.1f}x, which will look soft; use a larger screenshot")
    if scale != 1:
        size = (max(1, round(phone.width * scale)), max(1, round(phone.height * scale)))
        phone = phone.resize(size, Image.Resampling.LANCZOS)
    short = min(phone.size)
    if not canvas:
        pad = round(fraction * short)
        canvas = (width or phone.width + 2 * pad, phone.height + 2 * pad)

    out = make_background(canvas, background)
    at = ((canvas[0] - phone.width) // 2, (canvas[1] - phone.height) // 2)
    if shadow:
        alpha = Image.new("L", canvas, 0)
        alpha.paste(phone.getchannel("A"), (at[0], at[1] + round(SHADOW_DROP * short)))
        alpha = alpha.filter(ImageFilter.GaussianBlur(SHADOW_BLUR * short))
        alpha = ImageChops.multiply(alpha, Image.new("L", canvas, round(255 * SHADOW_OPACITY)))
        layer = Image.new("RGBA", canvas, (0, 0, 0, 0))
        layer.putalpha(alpha)
        out.alpha_composite(layer)
    layer = Image.new("RGBA", canvas, (0, 0, 0, 0))
    layer.paste(phone, at)
    out.alpha_composite(layer)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("screenshots", nargs="+", type=Path)
    parser.add_argument("--device", choices=DEVICES, required=True)
    parser.add_argument("-o", "--output", type=Path,
                        help="output file (one screenshot) or directory; default: beside the input")
    parser.add_argument("--format", choices=("png", "webp", "jpg"), default="png",
                        help="used when --output doesn't name a file (default png)")
    parser.add_argument("--color", default="black",
                        help=f"{', '.join(COLORS)}, or any CSS color (default black)")
    parser.add_argument("--background", type=parse_background, default=None,
                        help="transparent (default), a color, or 'top,bottom' for a gradient")
    parser.add_argument("--shadow", action="store_true", help="soft drop shadow")
    parser.add_argument("--padding", type=float, help="space around the phone, as a percentage of its "
                        "short side (of the canvas's short side with --canvas, default 8)")
    size = parser.add_mutually_exclusive_group()
    size.add_argument("--width", type=int, help="final image width in pixels")
    size.add_argument("--canvas", type=parse_canvas, help="exact final size, e.g. 1200x630")
    parser.add_argument("--status-bar", action="store_true",
                        help="add a blank strip at the top, for browser screenshots without one")
    parser.add_argument("--no-cutout", action="store_true", help="leave out the camera cutout")
    args = parser.parse_args()

    try:
        color = parse_color(COLORS.get(args.color, args.color))
    except argparse.ArgumentTypeError as error:
        parser.error(str(error))
    if args.padding is not None and not 0 <= args.padding < (50 if args.canvas else 500):
        parser.error("--padding is out of range")
    if args.width is not None and args.width < 1:
        parser.error("--width must be positive")
    to_file = args.output and args.output.suffix.lower() in (".png", ".webp", ".jpg", ".jpeg")
    if to_file and len(args.screenshots) > 1:
        parser.error("--output must be a directory when framing several screenshots")
    if args.output and args.output.suffix and not to_file and not args.output.is_dir():
        parser.error("--output must end in .png, .webp or .jpg, or be a directory")

    jobs = []
    for source in args.screenshots:
        if not source.is_file():
            parser.error(f"no such file: {source}")
        name = f"{source.stem}-{args.device}.{args.format}"
        target = args.output if to_file else (args.output or source.parent) / name
        if target.suffix.lower() in (".jpg", ".jpeg") and args.background is None:
            parser.error("JPEG has no transparency; add --background or use png/webp")
        if target.resolve() in {s.resolve() for s in args.screenshots}:
            parser.error(f"refusing to overwrite the original screenshot: {target}")
        if target in [t for _, t in jobs]:
            parser.error(f"two screenshots would both be written to {target}")
        jobs.append((source, target))

    for source, target in jobs:
        screen = load(source)
        ratio = max(screen.size) / min(screen.size)
        if not 1.7 <= ratio <= 2.4:
            warn(f"{source}: {screen.width}x{screen.height} isn't phone-shaped; the frame will look odd")
        phone = frame(screen, DEVICES[args.device], color, not args.no_cutout, args.status_bar)
        padding = None if args.padding is None else args.padding / 100
        out = lay_out(phone, args.background, padding, args.shadow, args.width, args.canvas)
        if args.background is not None:
            out = out.convert("RGB")
        target.parent.mkdir(parents=True, exist_ok=True)
        options = {"optimize": True} if target.suffix.lower() == ".png" else {"quality": 90}
        out.save(target, **options)
        print(f"{target}  {out.width}x{out.height}  {target.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
