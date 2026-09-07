# IconForge

![Status](https://img.shields.io/badge/status-100%25-brightgreen)
![Platform](https://img.shields.io/badge/platform-Windows-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Drag an image, get an ICO. That's it.

## Features

- **Drag and drop** - Drop images onto the window
- **Batch convert** - Drop multiple files at once
- **Multi-size ICO** - Creates icons with all standard sizes (256, 128, 64, 48, 32, 16)
- **Explorer-compatible frames** - Choose BMP (default), compact PNG, or mixed frames
- **Size selection** - Choose which sizes to include
- **Resize modes** - Fit (pad transparent), Crop (center cut), or Squish (stretch)
- **Format support** - PNG, JPG, BMP, GIF, WebP, TIFF, TGA, and more
- **Output folder** - Save to source folder or custom location
- **Always on top** - Optional pin to keep visible
- **Safe output names** - Existing files are never silently overwritten

## Install

```bash
pip install -r requirements.txt
```

## Run

```bash
python portal.py
```

## Usage

### Folder icons

Drop a single image onto the app to hold it, then drop one or more folders to
apply that icon. Drop another image to replace the held image immediately.
The held image stays available for the session, even if its source is moved.
Only the dropped folders change; their subfolders are not processed.

The animated portal is the default packaged interface. It shows the held
image and provides a folder picker and **Save ICO** button. Its animation is
bundled locally and works offline. Windows requires Microsoft Edge WebView2 Runtime.
Multiple images dropped
together still batch-convert to ICO; in the standard app, clicking to browse
also retains the normal image conversion workflow (`python main.py`).

Folder customization uses a hidden ICO inside each target folder and updates
only the icon entries in `desktop.ini`. Existing folder metadata is retained.
Older generated icons are retained so no existing icon file is overwritten.

### Convert images

1. Drop an image (or click to browse)
2. Pick resize mode (fit/crop/squish)
3. Select sizes to include
4. Choose BMP, mixed, or PNG frames
5. ICO appears next to original (or in custom folder)

In the portal, drop one image and choose **Save ICO** to select its destination.
Drop multiple images together for automatic batch conversion.

### Frame Formats

| Format | Behavior |
|--------|----------|
| **BMP** | Maximum Windows Explorer compatibility (default) |
| **Mixed** | BMP at 16/32/48 and PNG above 48 pixels |
| **PNG** | Smaller files on modern Windows |

If the intended output name already exists, IconForge adds `(1)`, `(2)`, and so on.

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
- ICO frame format

## Build

```bash
pyinstaller --noconfirm IconForge.spec
```

## License

MIT
