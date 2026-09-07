"""IconForge - Drag & drop image to ICO converter."""

import io
import json
import os
import queue
import struct
import subprocess
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image
import tkinterdnd2 as tkdnd


CONFIG_DIR = Path.home() / ".iconforge"
CONFIG_FILE = CONFIG_DIR / "config.json"
ALL_SIZES = [(256, "256x256"), (128, "128x128"), (64, "64x64"),
             (48, "48x48"), (32, "32x32"), (16, "16x16")]
VALID_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp', '.tiff',
                    '.tif', '.tga', '.ico', '.pcx', '.ppm', '.pgm', '.pbm',
                    '.dds', '.icns', '.cur', '.sgi', '.rgb', '.xbm', '.xpm'}
DEFAULT_CONFIG = {
    'output_dir': None,
    'always_on_top': False,
    'sizes': [256, 128, 64, 48, 32, 16],
    'resize_mode': 'fit',
    'frame_format': 'bmp',
}


def load_config():
    config = DEFAULT_CONFIG.copy()
    try:
        loaded = json.loads(CONFIG_FILE.read_text(encoding='utf-8'))
        if isinstance(loaded, dict):
            config.update(loaded)
    except (OSError, json.JSONDecodeError):
        pass

    allowed_sizes = {size for size, _ in ALL_SIZES}
    sizes = config.get('sizes')
    config['sizes'] = ([size for size in sizes if size in allowed_sizes]
                       if isinstance(sizes, list) else DEFAULT_CONFIG['sizes'][:])
    if not config['sizes']:
        config['sizes'] = [256]
    if config.get('resize_mode') not in {'fit', 'crop', 'squish'}:
        config['resize_mode'] = 'fit'
    if config.get('frame_format') not in {'bmp', 'png', 'mixed'}:
        config['frame_format'] = 'bmp'
    if config.get('output_dir') is not None and not isinstance(config['output_dir'], str):
        config['output_dir'] = None
    config['always_on_top'] = bool(config.get('always_on_top', False))
    return config


def save_config(config):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    temp_path = CONFIG_FILE.with_suffix('.tmp')
    temp_path.write_text(json.dumps(config, indent=2), encoding='utf-8')
    os.replace(temp_path, CONFIG_FILE)


def make_square(img, size, mode='fit'):
    """Return an RGBA square using the requested resize behavior."""
    img = img.convert('RGBA')
    width, height = img.size
    if width < 1 or height < 1:
        raise ValueError("Image has no usable pixels")
    if mode == 'squish':
        return img.resize((size, size), Image.Resampling.LANCZOS)
    if mode == 'crop':
        if width > height:
            left = (width - height) // 2
            img = img.crop((left, 0, left + height, height))
        elif height > width:
            top = (height - width) // 2
            img = img.crop((0, top, width, top + width))
        return img.resize((size, size), Image.Resampling.LANCZOS)

    ratio = min(size / width, size / height)
    new_size = (max(1, round(width * ratio)), max(1, round(height * ratio)))
    resized = img.resize(new_size, Image.Resampling.LANCZOS)
    square = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    square.alpha_composite(resized, ((size - new_size[0]) // 2,
                                     (size - new_size[1]) // 2))
    return square


def _png_frame(image):
    buffer = io.BytesIO()
    image.save(buffer, format='PNG', optimize=True)
    return buffer.getvalue()


def _bmp_frame(image):
    """Encode a 32-bit BMP/DIB ICO frame with its required AND mask."""
    image = image.convert('RGBA')
    width, height = image.size
    pixels = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes('raw', 'BGRA')
    mask_stride = ((width + 31) // 32) * 4
    mask = bytes(mask_stride * height)
    header = struct.pack('<IiiHHIIiiII', 40, width, height * 2, 1, 32, 0,
                         len(pixels), 0, 0, 0, 0)
    return header + pixels + mask


def build_ico(images, frame_format='bmp'):
    """Build ICO bytes from ``(size, RGBA image)`` pairs."""
    if not images:
        raise ValueError("At least one icon size is required")
    frames = []
    for size, image in images:
        use_png = frame_format == 'png' or (frame_format == 'mixed' and size > 48)
        frames.append((size, _png_frame(image) if use_png else _bmp_frame(image)))

    offset = 6 + 16 * len(frames)
    entries = []
    payload = []
    for size, frame in frames:
        dimension = 0 if size == 256 else size
        entries.append(struct.pack('<BBBBHHII', dimension, dimension, 0, 0,
                                   1, 32, len(frame), offset))
        payload.append(frame)
        offset += len(frame)
    return struct.pack('<HHH', 0, 1, len(frames)) + b''.join(entries) + b''.join(payload)


def available_output_path(source, output_dir=None):
    """Choose a non-destructive output name, adding a number when needed."""
    source = Path(source)
    folder = Path(output_dir) if output_dir else source.parent
    candidate = folder / f'{source.stem}.ico'
    number = 1
    while candidate.exists() or candidate.resolve() == source.resolve():
        candidate = folder / f'{source.stem} ({number}).ico'
        number += 1
    return candidate


def convert_image(filepath, sizes, resize_mode, frame_format, output_dir=None):
    source = Path(filepath)
    if not source.is_file():
        raise FileNotFoundError(f"File not found: {source}")
    if source.suffix.lower() not in VALID_EXTENSIONS:
        raise ValueError(f"Unsupported image format: {source.suffix or '(none)'}")
    destination_dir = Path(output_dir) if output_dir else source.parent
    destination_dir.mkdir(parents=True, exist_ok=True)
    output_path = available_output_path(source, destination_dir)
    with Image.open(source) as opened:
        image = opened.convert('RGBA')
        frames = [(size, make_square(image, size, resize_mode)) for size in sizes]
    data = build_ico(frames, frame_format)
    temporary = output_path.with_suffix('.ico.tmp')
    try:
        temporary.write_bytes(data)
        os.replace(temporary, output_path)
    finally:
        temporary.unlink(missing_ok=True)
    return output_path


class IconForge(tkdnd.Tk):
    def __init__(self):
        super().__init__()
        self.settings = load_config()
        self.last_output_dir = None
        self.converting = False
        self.conversion_results = queue.Queue()
        from folder_icons import HeldIcon
        self.held_icon = HeldIcon()
        self.title("IconForge")
        self.iconbitmap(default=str(Path(__file__).resolve().with_name('iconforge.ico')))
        self.geometry("440x475")
        self.minsize(420, 450)
        self.configure(bg='#1a1a2e')
        self.attributes('-topmost', self.settings['always_on_top'])
        ctk.set_appearance_mode("dark")
        self._build_ui()

    def _build_ui(self):
        title_row = ctk.CTkFrame(self, fg_color='transparent')
        title_row.pack(fill='x', padx=20, pady=(15, 0))
        ctk.CTkLabel(title_row, text="IconForge", font=('Segoe UI', 22, 'bold'),
                     text_color='#00d9ff').pack(side='left')
        self.aot_var = ctk.BooleanVar(value=self.settings['always_on_top'])
        ctk.CTkCheckBox(title_row, text="Pin", variable=self.aot_var,
                        command=self._toggle_aot, width=52, checkbox_width=18,
                        checkbox_height=18).pack(side='right')
        ctk.CTkLabel(self, text="Drop image  →  Get .ico", font=('Segoe UI', 11),
                     text_color='#888').pack(pady=(0, 10))

        self.drop_frame = ctk.CTkFrame(self, fg_color='#16213e', corner_radius=15,
                                       border_width=2, border_color='#333')
        self.drop_frame.pack(fill='both', expand=True, padx=20, pady=(0, 10))
        self.drop_label = ctk.CTkLabel(
            self.drop_frame,
            text="Drop images here\n\nPNG, JPG, BMP, GIF, WEBP, TIFF, TGA + more\n\nor click to browse",
            font=('Segoe UI', 13), text_color='#777', justify='center')
        self.drop_label.pack(expand=True)
        self.drop_frame.bind('<Button-1>', lambda _event: self._browse())
        self.drop_label.bind('<Button-1>', lambda _event: self._browse())
        self.drop_target_register(tkdnd.DND_FILES)
        self.dnd_bind('<<Drop>>', self._on_drop)

        opts = ctk.CTkFrame(self, fg_color='transparent')
        opts.pack(fill='x', padx=20, pady=(0, 5))
        ctk.CTkLabel(opts, text="Output:", font=('Segoe UI', 11), text_color='#888').pack(side='left')
        self.dest_var = ctk.StringVar(value=self._get_dest_display())
        ctk.CTkButton(opts, textvariable=self.dest_var, width=150, height=26,
                      font=('Segoe UI', 10), fg_color='#333', hover_color='#444',
                      command=self._set_output_dir).pack(side='left', padx=(5, 10))
        ctk.CTkButton(opts, text="Reset", width=50, height=26, font=('Segoe UI', 10),
                      fg_color='#333', hover_color='#444',
                      command=self._reset_output_dir).pack(side='left')

        mode_frame = ctk.CTkFrame(self, fg_color='transparent')
        mode_frame.pack(fill='x', padx=20, pady=5)
        ctk.CTkLabel(mode_frame, text="Resize:", font=('Segoe UI', 11), text_color='#888').pack(side='left')
        self.mode_var = ctk.StringVar(value=self.settings['resize_mode'])
        ctk.CTkSegmentedButton(mode_frame, values=['fit', 'crop', 'squish'],
                               variable=self.mode_var, command=self._save_resize_mode,
                               font=('Segoe UI', 10), height=26).pack(side='left', padx=(10, 0))

        format_frame = ctk.CTkFrame(self, fg_color='transparent')
        format_frame.pack(fill='x', padx=20, pady=5)
        ctk.CTkLabel(format_frame, text="Frames:", font=('Segoe UI', 11), text_color='#888').pack(side='left')
        self.format_var = ctk.StringVar(value=self.settings['frame_format'])
        ctk.CTkSegmentedButton(format_frame, values=['bmp', 'mixed', 'png'],
                               variable=self.format_var, command=self._save_frame_format,
                               font=('Segoe UI', 10), height=26).pack(side='left', padx=(7, 0))

        sizes_frame = ctk.CTkFrame(self, fg_color='transparent')
        sizes_frame.pack(fill='x', padx=20, pady=5)
        ctk.CTkLabel(sizes_frame, text="Sizes:", font=('Segoe UI', 11), text_color='#888').pack(side='left')
        self.size_vars = {}
        for size, _label in ALL_SIZES:
            var = ctk.BooleanVar(value=size in self.settings['sizes'])
            self.size_vars[size] = var
            ctk.CTkCheckBox(sizes_frame, text=str(size), variable=var,
                            command=self._save_sizes, width=50, checkbox_width=16,
                            checkbox_height=16, font=('Segoe UI', 10)).pack(side='left', padx=2)

        status_frame = ctk.CTkFrame(self, fg_color='transparent')
        status_frame.pack(fill='x', padx=20, pady=(5, 15))
        self.status = ctk.CTkLabel(status_frame, text="", font=('Segoe UI', 11), text_color='#4ade80')
        self.status.pack(side='left')
        self.reveal_btn = ctk.CTkButton(status_frame, text="Reveal", width=70, height=26,
                                        font=('Segoe UI', 10), fg_color='#333', hover_color='#444',
                                        command=self._reveal_output)
        self.reveal_btn.pack(side='right')
        self.reveal_btn.pack_forget()

    def _get_dest_display(self):
        destination = self.settings.get('output_dir')
        if destination:
            path = Path(destination)
            return f".../{path.name}" if len(str(path)) > 20 else str(path)
        return "Same as source"

    def _set_output_dir(self):
        destination = filedialog.askdirectory(title="Select Output Folder")
        if destination:
            self.settings['output_dir'] = destination
            save_config(self.settings)
            self.dest_var.set(self._get_dest_display())

    def _reset_output_dir(self):
        self.settings['output_dir'] = None
        save_config(self.settings)
        self.dest_var.set(self._get_dest_display())

    def _toggle_aot(self):
        self.settings['always_on_top'] = self.aot_var.get()
        self.attributes('-topmost', self.settings['always_on_top'])
        save_config(self.settings)

    def _save_sizes(self):
        sizes = [size for size, var in self.size_vars.items() if var.get()]
        if not sizes:
            sizes = [256]
            self.size_vars[256].set(True)
        self.settings['sizes'] = sizes
        save_config(self.settings)

    def _save_resize_mode(self, value):
        self.settings['resize_mode'] = value
        save_config(self.settings)

    def _save_frame_format(self, value):
        self.settings['frame_format'] = value
        save_config(self.settings)

    def _get_selected_sizes(self):
        return sorted((size for size, var in self.size_vars.items() if var.get()), reverse=True)

    def _reveal_output(self):
        if self.last_output_dir and Path(self.last_output_dir).exists():
            subprocess.Popen(['explorer', str(self.last_output_dir)])

    def _browse(self):
        if self.converting:
            return
        filepaths = filedialog.askopenfilenames(
            title="Select Images",
            filetypes=[("All Images", "*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tiff *.tif *.tga *.ico *.pcx *.ppm *.pgm *.pbm *.dds *.icns *.cur *.sgi *.rgb *.xbm *.xpm"),
                       ("Common", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"), ("All files", "*.*")])
        if filepaths:
            self._convert_batch(list(filepaths))

    def _on_drop(self, event):
        files = [path for path in self.tk.splitlist(event.data) if path.strip()]
        if files:
            folders = [path for path in files if Path(path).is_dir()]
            images = [path for path in files if Path(path).is_file() and Path(path).suffix.lower() in VALID_EXTENSIONS]
            try:
                if len(images) == 1:
                    self.held_icon.hold(images[0], mode=self.mode_var.get())
                    self.drop_label.configure(text=f'Holding: {Path(images[0]).name}\nDrop folders to apply this icon\nDrop another image to replace it')
                elif folders and len(images) > 1:
                    raise ValueError('Drop one image to choose the folder icon')
                if folders:
                    successes, errors = [], []
                    for folder in folders:
                        try:
                            successes.append(self.held_icon.apply(folder))
                        except Exception as error:
                            errors.append(f'{Path(folder).name}: {error}')
                    self.status.configure(text=f'Updated {len(successes)} folder(s)' + ('; ' + '; '.join(errors) if errors else ''), text_color='#fbbf24' if errors else '#4ade80')
                elif len(images) == 1:
                    self.status.configure(text='Icon held — drop a folder', text_color='#00d9ff')
                else:
                    self._convert_batch(files)
            except Exception as error:
                self.status.configure(text=str(error), text_color='#fbbf24')

    def _convert_batch(self, filepaths):
        if self.converting:
            self.status.configure(text="A conversion is already running", text_color='#fbbf24')
            return
        self.converting = True
        self.status.configure(text=f"Converting {len(filepaths)} file{'s' if len(filepaths) != 1 else ''}…",
                              text_color='#00d9ff')
        settings = (self._get_selected_sizes(), self.mode_var.get(),
                    self.format_var.get(), self.settings.get('output_dir'))
        threading.Thread(target=self._conversion_worker,
                         args=(list(filepaths), settings), daemon=True).start()
        self.after(75, self._poll_conversion)

    def _conversion_worker(self, filepaths, settings):
        successes, failures = [], []
        for filepath in filepaths:
            try:
                successes.append(convert_image(filepath, *settings))
            except Exception as error:
                failures.append((Path(filepath).name, str(error)))
        self.conversion_results.put((successes, failures))

    def _poll_conversion(self):
        try:
            successes, failures = self.conversion_results.get_nowait()
        except queue.Empty:
            if self.converting:
                self.after(75, self._poll_conversion)
            return
        self._conversion_finished(successes, failures)

    def _conversion_finished(self, successes, failures):
        self.converting = False
        if successes:
            self.last_output_dir = successes[-1].parent
            self.reveal_btn.pack(side='right')
        if failures:
            self.status.configure(text=f"{len(successes)} ok, {len(failures)} failed", text_color='#fbbf24')
            self.drop_frame.configure(border_color='#fbbf24')
            details = '\n'.join(f"{name}: {reason}" for name, reason in failures[:8])
            if len(failures) > 8:
                details += f"\n…and {len(failures) - 8} more"
            messagebox.showwarning("IconForge conversion issues", details)
        else:
            self.status.configure(text=f"✓ Converted {len(successes)} file{'s' if len(successes) != 1 else ''}",
                                  text_color='#4ade80')
            self.drop_frame.configure(border_color='#4ade80')
        self.after(2000, lambda: self.drop_frame.configure(border_color='#333'))


if __name__ == "__main__":
    IconForge().mainloop()
