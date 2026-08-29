# Future

## Output classic BMP/DIB frames (not just PNG-compressed)

**Why:** Windows Explorer's icon rendering paths (Properties dialog, some list views, taskbar in certain contexts) don't reliably render PNG-compressed frames stored inside an `.ico`. Even when every field in the icon resource is byte-perfect, Explorer falls back to the smallest frame and upscales it, producing a blurry/pixelated render. Classic 32-bit BMP (DIB) frames render correctly at every size in every Explorer context. This is a Windows quirk, not an ICO spec issue — the format supports both.

**Discovered:** 2026-07-05, during Hearthline packaging. The Bun-compiled `.exe`'s embedded icon rendered as a pixelated upscale of the 16×16 despite the full six-size table being present and structurally valid. Fix was regenerating the source `.ico` with 32-bit BMP frames instead of PNG frames. Rendering became sharp immediately, no other changes required.

**Suggested implementation:**

- Add a resize-mode-adjacent toggle: **Frame format** → `BMP (compatible)` / `PNG (compact)` / `Both`.
- Default should probably be `BMP` — the small file-size savings from PNG compression aren't worth the rendering unreliability for the primary use case (making an icon for a Windows exe).
- When `Both` is selected, write the small sizes (16/32/48) as BMP and the large sizes (128/256) as PNG. This matches how many well-authored `.ico` files in the wild are structured — small sizes for Explorer's low-DPI paths, PNG for large sizes to save space.
- BMP frames need the correct on-disk layout: `BITMAPINFOHEADER` with height = `2 × actual_height` (to accommodate the AND mask row), followed by XOR (color) bitmap data bottom-up, followed by AND mask data. For 32-bit RGBA with alpha channel, the AND mask can be a zero-filled row (transparency comes from the alpha channel, mask exists purely for legacy compatibility).
- Pillow's `IcoImagePlugin` saves PNG by default for sizes ≥ 256 and BMP for smaller. Overriding this requires assembling the frames manually — write each frame's `BITMAPINFOHEADER` + pixel data, then wrap the frames in the ICO directory header. Straightforward but not one-line.

**Diagnostic asset:** the Hearthline repo has `scripts/deep-inspect-exe-icons.mjs` and `scripts/extract-ico-images.mjs` which walk a PE's `.rsrc` section (or a standalone `.ico`) and dump each frame with its declared vs. actual size, format, and byte length. Useful for verifying IconForge's output at the resource level.
