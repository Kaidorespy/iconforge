# IconForge

![Status](https://img.shields.io/badge/status-100%25-brightgreen)
![Platform](https://img.shields.io/badge/platform-Windows-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Drag an image, get an ICO. That's it.

## Features

- **Drag and drop** - Drop images onto the window
- **Batch convert** - Drop multiple files at once
- **Multi-size ICO** - Creates icons with all standard sizes (256, 128, 64, 48, 32, 16)
- **Size selection** - Choose which sizes to include
- **Resize modes** - Fit (pad transparent), Crop (center cut), or Squish (stretch)
- **Format support** - PNG, JPG, BMP, GIF, WebP, TIFF, TGA, and more
- **Output folder** - Save to source folder or custom location
- **Always on top** - Optional pin to keep visible

## Install

```bash
pip install pillow customtkinter tkinterdnd2
```

## Run

```bash
python main.py
```

## Usage

1. Drop an image (or click to browse)
2. Pick resize mode (fit/crop/squish)
3. Select sizes to include
4. ICO appears next to original (or in custom folder)

### Resize Modes

| Mode | Behavior |
|------|----------|
| **Fit** | Maintains aspect ratio, pads with transparency |
| **Crop** | Center-crops to square, then resizes |
| **Squish** | Stretches to fit (may distort) |

## Config

Settings saved to `~/.iconforge/config.json`:
- Output directory
- Selected sizes
- Resize mode
- Always on top

## Build

```bash
pyinstaller --onefile --noconsole --name IconForge main.py
```

## License

MIT
