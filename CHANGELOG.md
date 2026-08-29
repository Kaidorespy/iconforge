# Changelog

## Version 2 — 2026-07-20

- Added BMP/DIB, PNG, and mixed ICO frame formats; BMP is the compatibility-first default.
- Added a native multi-frame ICO writer so each selected size uses its requested resize result.
- Prevented silent overwrites with numbered output filenames, including safe `.ico` inputs.
- Moved batch conversion off the UI thread so the window stays responsive.
- Replaced fragile drag-and-drop path parsing with Tcl's native path-list parser.
- Added actionable conversion-error details instead of silently discarding failures.
- Made config loading defensive and config saving atomic with UTF-8 encoding.
- Fixed corrupted UI glyphs and clarified the frame-format controls.
- Added automated coverage for resizing, ICO frame encoding, config recovery, and output safety.
