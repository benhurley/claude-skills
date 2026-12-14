---
name: device-frame
description: Put a generic iPhone or Android phone frame (border, bezel, mockup) around app or mobile-web screenshots, for landing pages, marketing, social images, decks and READMEs. Outputs transparent PNG or WebP, or places the phone on a color or gradient at an exact size. Use whenever someone wants a screenshot "in a phone", framed, mocked up or given a device border, even if they don't say "device frame".
argument-hint: "<screenshot ...> [iphone|android] [what it's for]"
---

# Device frame

Frame screenshots with the bundled script. It draws the phone to fit each screenshot, so nothing
is stretched, and the result is the same every time. Don't hand-draw frames or generate them with
an image model: those alter the product UI.

**Arguments:** `$ARGUMENTS`

## Setup

The script needs Python 3.9+ and Pillow. Create its environment once, outside any project:

```bash
VENV="$HOME/.cache/device-frame/venv"
[ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
"$VENV/bin/python" -c 'import PIL' 2>/dev/null || "$VENV/bin/pip" install -q pillow
```

## Steps

1. **Look at each screenshot** with Read. You need to know:
   - **Which platform it shows.** Use the device the user named. Otherwise go by the status bar
     and navigation style; ask only if the image and the request both leave it open.
   - **Whether it has a status bar.** Browser and Playwright captures usually start straight at
     the page header, and the camera cutout would cover it. Pass `--status-bar` for those. Use
     `--no-cutout` if the cutout would still cover something.
   - **Whether it's already framed, or not phone-shaped.** Say so instead of framing it.
   - **Whether it shows private data**, such as real names, emails or tokens. These images get
     published, so point it out.
2. **Pick options for where the image will be used** (below).
3. **Run the script:**

   ```bash
   "$HOME/.cache/device-frame/venv/bin/python" "${CLAUDE_SKILL_DIR}/scripts/frame.py" \
     home.png --device iphone
   ```

   This writes `home-iphone.png` beside the original, which is never modified.
4. **Look at the result.** Check that the cutout and rounded corners don't hide content. Fix and
   rerun if they do, then report the output paths and sizes.

## Choosing options

| Use | Options |
|---|---|
| Web page, any background | `--format webp --width <2x the displayed CSS width>` |
| Design tool or deck | defaults: transparent PNG at full resolution |
| Social or Open Graph card | `--canvas 1200x630 --background "#eef2ff,#c7d2fe" --shadow` |
| README or light page | `--shadow --width 800` |

- `--background` takes a color, or `top,bottom` for a gradient. Use the project's brand colors
  when you can find them.
- `--color` sets the metal: `black` (default), `silver`, `gold`, `blue`, or any CSS color.
- `--padding` is the space around the phone, as a percentage.
- `-o` names an output file, or a directory for several screenshots. Use identical options across
  a set so the images match.
- Landscape screenshots are handled automatically, with the camera on the left.
- Run with `--help` for everything else.

If the image goes into a web page, add it with `width`, `height` and useful `alt` text. Skip any
CSS `border-radius` or `box-shadow` on it, since those follow the rectangle and not the phone.

The frames are deliberately generic, with no logos or exact model replicas. If the user needs a
specific model or App Store artwork, point them to Apple's or Google's official assets and
current guidelines.
