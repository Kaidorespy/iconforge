"""IconForge - Drag & drop image to ICO converter."""

import os
import json
import subprocess
from pathlib import Path
import tkinter as tk
from tkinter import filedialog
import customtkinter as ctk
from PIL import Image
import tkinterdnd2 as tkdnd

# Config
CONFIG_DIR = Path.home() / ".iconforge"
CONFIG_FILE = CONFIG_DIR / "config.json"
CONFIG_DIR.mkdir(parents=True, exist_ok=True)

# Available icon sizes
ALL_SIZES = [
    (256, "256x256"),
    (128, "128x128"),
    (64, "64x64"),
    (48, "48x48"),
    (32, "32x32"),
    (16, "16x16"),
]

def load_config():
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    return {
        'output_dir': None,  # None = same as source
        'always_on_top': False,
        'sizes': [256, 128, 64, 48, 32, 16],  # All by default
        'resize_mode': 'fit'  # 'squish', 'crop', or 'fit'
    }

def save_config(config):
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=2)


class IconForge(tkdnd.Tk):
    def __init__(self):
        super().__init__()

        self.settings = load_config()
        self.last_output_dir = None  # Track for "reveal" button

        self.title("IconForge")
        self.geometry("420x400")
        self.minsize(380, 380)
        self.configure(bg='#1a1a2e')

        # Apply always on top from config
        self.attributes('-topmost', self.settings.get('always_on_top', False))

        ctk.set_appearance_mode("dark")

        self._build_ui()

    def _build_ui(self):
        # Title row with always-on-top toggle
        title_row = ctk.CTkFrame(self, fg_color='transparent')
        title_row.pack(fill='x', padx=20, pady=(15, 0))

        title = ctk.CTkLabel(title_row, text="IconForge", font=('Segoe UI', 22, 'bold'),
                            text_color='#00d9ff')
        title.pack(side='left')

        # Always on top toggle
        self.aot_var = ctk.BooleanVar(value=self.settings.get('always_on_top', False))
        aot_cb = ctk.CTkCheckBox(title_row, text="📌", variable=self.aot_var,
                                  command=self._toggle_aot, width=40,
                                  checkbox_width=18, checkbox_height=18)
        aot_cb.pack(side='right')

        subtitle = ctk.CTkLabel(self, text="Drop image → Get .ico",
                               font=('Segoe UI', 11), text_color='#888')
        subtitle.pack(pady=(0, 10))

        # Drop zone
        self.drop_frame = ctk.CTkFrame(self, fg_color='#16213e', corner_radius=15,
                                        border_width=2, border_color='#333')
        self.drop_frame.pack(fill='both', expand=True, padx=20, pady=(0, 10))

        self.drop_label = ctk.CTkLabel(self.drop_frame,
                                        text="🖼️\n\nDrop images here\n(PNG, JPG, BMP, GIF, WEBP, TIFF, TGA, + more)\n\nor click to browse",
                                        font=('Segoe UI', 13), text_color='#666',
                                        justify='center')
        self.drop_label.pack(expand=True)

        self.drop_frame.bind('<Button-1>', lambda e: self._browse())
        self.drop_label.bind('<Button-1>', lambda e: self._browse())

        self.drop_target_register(tkdnd.DND_FILES)
        self.dnd_bind('<<Drop>>', self._on_drop)

        # Options row
        opts_frame = ctk.CTkFrame(self, fg_color='transparent')
        opts_frame.pack(fill='x', padx=20, pady=(0, 5))

        # Output destination
        dest_label = ctk.CTkLabel(opts_frame, text="Output:", font=('Segoe UI', 11), text_color='#888')
        dest_label.pack(side='left')

        self.dest_var = ctk.StringVar(value=self._get_dest_display())
        self.dest_btn = ctk.CTkButton(opts_frame, textvariable=self.dest_var, width=140,
                                       height=26, font=('Segoe UI', 10),
                                       fg_color='#333', hover_color='#444',
                                       command=self._set_output_dir)
        self.dest_btn.pack(side='left', padx=(5, 10))

        # Reset to default
        reset_btn = ctk.CTkButton(opts_frame, text="Reset", width=50, height=26,
                                   font=('Segoe UI', 10), fg_color='#333',
                                   hover_color='#444', command=self._reset_output_dir)
        reset_btn.pack(side='left')

        # Resize mode row
        mode_frame = ctk.CTkFrame(self, fg_color='transparent')
        mode_frame.pack(fill='x', padx=20, pady=(5, 5))

        mode_label = ctk.CTkLabel(mode_frame, text="Resize:", font=('Segoe UI', 11), text_color='#888')
        mode_label.pack(side='left')

        self.mode_var = ctk.StringVar(value=self.settings.get('resize_mode', 'fit'))
        mode_options = ctk.CTkSegmentedButton(
            mode_frame,
            values=['fit', 'crop', 'squish'],
            variable=self.mode_var,
            command=self._save_resize_mode,
            font=('Segoe UI', 10),
            height=26
        )
        mode_options.pack(side='left', padx=(10, 0))

        # Sizes row
        sizes_frame = ctk.CTkFrame(self, fg_color='transparent')
        sizes_frame.pack(fill='x', padx=20, pady=(5, 5))

        sizes_label = ctk.CTkLabel(sizes_frame, text="Sizes:", font=('Segoe UI', 11), text_color='#888')
        sizes_label.pack(side='left')

        self.size_vars = {}
        enabled_sizes = self.settings.get('sizes', [256, 128, 64, 48, 32, 16])
        for size, label in ALL_SIZES:
            var = ctk.BooleanVar(value=size in enabled_sizes)
            self.size_vars[size] = var
            cb = ctk.CTkCheckBox(sizes_frame, text=str(size), variable=var,
                                  command=self._save_sizes, width=50,
                                  checkbox_width=16, checkbox_height=16,
                                  font=('Segoe UI', 10))
            cb.pack(side='left', padx=2)

        # Status row with reveal button
        status_frame = ctk.CTkFrame(self, fg_color='transparent')
        status_frame.pack(fill='x', padx=20, pady=(5, 15))

        self.status = ctk.CTkLabel(status_frame, text="", font=('Segoe UI', 11), text_color='#4ade80')
        self.status.pack(side='left')

        self.reveal_btn = ctk.CTkButton(status_frame, text="📂 Reveal", width=70, height=26,
                                         font=('Segoe UI', 10), fg_color='#333',
                                         hover_color='#444', command=self._reveal_output)
        self.reveal_btn.pack(side='right')
        self.reveal_btn.pack_forget()  # Hidden until first conversion

    def _get_dest_display(self):
        d = self.settings.get('output_dir')
        if d:
            p = Path(d)
            return f".../{p.name}" if len(str(p)) > 20 else str(p)
        return "Same as source"

    def _set_output_dir(self):
        d = filedialog.askdirectory(title="Select Output Folder")
        if d:
            self.settings['output_dir'] = d
            save_config(self.settings)
            self.dest_var.set(self._get_dest_display())

    def _reset_output_dir(self):
        self.settings['output_dir'] = None
        save_config(self.settings)
        self.dest_var.set(self._get_dest_display())

    def _toggle_aot(self):
        val = self.aot_var.get()
        self.attributes('-topmost', val)
        self.settings['always_on_top'] = val
        save_config(self.settings)

    def _save_sizes(self):
        sizes = [s for s, var in self.size_vars.items() if var.get()]
        if not sizes:
            # Must have at least one
            sizes = [256]
            self.size_vars[256].set(True)
        self.settings['sizes'] = sizes
        save_config(self.settings)

    def _save_resize_mode(self, value):
        self.settings['resize_mode'] = value
        save_config(self.settings)

    def _make_square(self, img, size):
        """Resize image to square using current mode setting."""
        mode = self.settings.get('resize_mode', 'fit')
        w, h = img.size

        if mode == 'squish':
            # Just stretch to fit
            return img.resize((size, size), Image.Resampling.LANCZOS)

        elif mode == 'crop':
            # Center crop to square, then resize
            if w > h:
                left = (w - h) // 2
                img = img.crop((left, 0, left + h, h))
            elif h > w:
                top = (h - w) // 2
                img = img.crop((0, top, w, top + w))
            return img.resize((size, size), Image.Resampling.LANCZOS)

        else:  # 'fit' - maintain aspect ratio with transparent padding
            # Calculate new size maintaining aspect ratio
            ratio = min(size / w, size / h)
            new_w = int(w * ratio)
            new_h = int(h * ratio)
            resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

            # Create transparent square and paste centered
            square = Image.new('RGBA', (size, size), (0, 0, 0, 0))
            offset = ((size - new_w) // 2, (size - new_h) // 2)
            square.paste(resized, offset)
            return square

    def _get_selected_sizes(self):
        sizes = [s for s, var in self.size_vars.items() if var.get()]
        return sorted(sizes, reverse=True)

    def _reveal_output(self):
        if self.last_output_dir and Path(self.last_output_dir).exists():
            subprocess.run(['explorer', str(self.last_output_dir)])

    def _browse(self):
        filepaths = filedialog.askopenfilenames(
            title="Select Images",
            filetypes=[
                ("All Images", "*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tiff *.tif *.tga *.ico *.pcx *.ppm *.pgm *.pbm *.dds *.icns *.cur *.sgi *.rgb *.xbm *.xpm"),
                ("Common", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),
                ("All files", "*.*")
            ]
        )
        if filepaths:
            self._convert_batch(list(filepaths))

    def _on_drop(self, event):
        data = event.data
        files = []
        i = 0
        while i < len(data):
            if data[i] == '{':
                end = data.index('}', i)
                files.append(data[i+1:end])
                i = end + 2
            elif data[i] == ' ':
                i += 1
            else:
                end = data.find(' ', i)
                if end == -1:
                    end = len(data)
                files.append(data[i:end])
                i = end + 1

        files = [f.strip() for f in files if f.strip()]
        if files:
            self._convert_batch(files)

    def _convert_batch(self, filepaths):
        success = 0
        failed = []
        output_dir = None

        for filepath in filepaths:
            result = self._convert_single(filepath)
            if result:
                success += 1
                output_dir = result.parent
            else:
                failed.append(Path(filepath).name)

        # Track for reveal button
        if output_dir:
            self.last_output_dir = output_dir
            self.reveal_btn.pack(side='right')

        if not failed:
            self.status.configure(
                text=f"✓ Converted {success} file{'s' if success != 1 else ''}",
                text_color='#4ade80'
            )
            self.drop_frame.configure(border_color='#4ade80')
        else:
            self.status.configure(
                text=f"✓ {success} ok, ✗ {len(failed)} failed: {', '.join(failed[:3])}{'...' if len(failed) > 3 else ''}",
                text_color='#fbbf24'
            )
            self.drop_frame.configure(border_color='#fbbf24')

        self.after(2000, lambda: self.drop_frame.configure(border_color='#333'))

    def _convert_single(self, filepath):
        """Convert single image to ICO. Returns output Path on success, None on failure."""
        filepath = Path(filepath)

        if not filepath.exists():
            return None

        valid_exts = {
            '.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp',  # Common
            '.tiff', '.tif',  # Print/professional
            '.tga',  # Targa (games)
            '.ico',  # Reverse convert!
            '.pcx',  # Old school
            '.ppm', '.pgm', '.pbm',  # Portable pixmap
            '.dds',  # DirectDraw (games)
            '.icns',  # macOS icons
            '.cur',  # Windows cursors
            '.sgi', '.rgb',  # Silicon Graphics
            '.xbm', '.xpm',  # X Window
        }
        if filepath.suffix.lower() not in valid_exts:
            return None

        try:
            img = Image.open(filepath)
            img = img.convert('RGBA')

            # Get selected sizes
            selected = self._get_selected_sizes()
            sizes = [(s, s) for s in selected]
            icons = [self._make_square(img, s) for s in selected]

            # Output path
            out_dir = self.settings.get('output_dir')
            if out_dir:
                output_path = Path(out_dir) / (filepath.stem + '.ico')
            else:
                output_path = filepath.with_suffix('.ico')

            # Save
            icons[0].save(
                output_path,
                format='ICO',
                sizes=sizes,
                append_images=icons[1:]
            )

            return output_path

        except Exception:
            return None


if __name__ == "__main__":
    app = IconForge()
    app.mainloop()
