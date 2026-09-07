"""Session-held images and Windows folder icon customization."""

import ctypes
import hashlib
import io
import os
import re
from pathlib import Path

from PIL import Image

from main import ALL_SIZES, build_ico, make_square


def _attributes(path, add=0, remove=0):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetFileAttributesW.argtypes = [ctypes.c_wchar_p]
    kernel.GetFileAttributesW.restype = ctypes.c_uint32
    kernel.SetFileAttributesW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32]
    current = kernel.GetFileAttributesW(str(path))
    if current == 0xFFFFFFFF or not kernel.SetFileAttributesW(str(path), (current | add) & ~remove):
        raise ctypes.WinError(ctypes.get_last_error())


def update_ini(text, icon_name):
    """Replace only icon keys, retaining other customization and comments."""
    lines = text.splitlines()
    result = []
    in_shell = False
    found = False
    for line in lines:
        if line.strip().startswith('['):
            in_shell = line.strip().lower() == '[.shellclassinfo]'
            result.append(line)
            if in_shell:
                found = True
                result.extend([f'IconResource={icon_name},0', f'IconFile={icon_name}', 'IconIndex=0'])
        elif not (in_shell and re.match(r'\s*(IconResource|IconFile|IconIndex)\s*=', line, re.I)):
            result.append(line)
    if not found:
        result.extend(['[.ShellClassInfo]', f'IconResource={icon_name},0', f'IconFile={icon_name}', 'IconIndex=0'])
    return '\r\n'.join(result) + '\r\n'


def apply_folder_icon(folder, icon):
    if os.name != 'nt':
        raise OSError('Folder icons require Windows')
    folder = Path(folder).resolve(strict=True)
    if not folder.is_dir():
        raise ValueError('Drop a folder to apply the held icon')
    # Content-addressed names avoid overwriting unrelated files and stale icon caches.
    name = '.iconforge-' + hashlib.sha256(icon).hexdigest()[:16] + '.ico'
    target = folder / name
    ini = folder / 'desktop.ini'
    if ini.is_symlink() or target.is_symlink():
        raise ValueError('Folder icon files cannot be symbolic links')
    original = ini.read_bytes() if ini.exists() else b''
    text = original.decode('utf-16') if original.startswith((b'\xff\xfe', b'\xfe\xff')) else original.decode('utf-8-sig' if original.startswith(b'\xef\xbb\xbf') else 'mbcs')
    updated = update_ini(text, name).encode('utf-16')
    if not target.exists():
        with target.open('xb') as output:
            output.write(icon)
    elif target.read_bytes() != icon:
        raise FileExistsError(f'Icon file already exists: {target}')
    _attributes(target, add=2)
    if ini.exists():
        _attributes(ini, remove=1)
    with ini.open('r+b' if ini.exists() else 'xb') as output:
        output.write(updated)
        output.truncate()
    _attributes(ini, add=2 | 4)
    _attributes(folder, add=1)
    shell = ctypes.WinDLL('shell32')
    shell.SHChangeNotify.argtypes = [ctypes.c_long, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
    shell.SHChangeNotify(0x2000, 0x0005, ctypes.cast(ctypes.c_wchar_p(str(folder)), ctypes.c_void_p), None)
    return str(folder)


class HeldIcon:
    def __init__(self):
        self.icon = None
        self.preview = None
        self.name = None
        self.image = None

    def hold(self, source, name=None, mode='fit'):
        with Image.open(source) as opened:
            image = opened.convert('RGBA')
        icon = build_ico([(size, make_square(image, size, mode)) for size, _ in ALL_SIZES], 'bmp')
        preview = io.BytesIO()
        make_square(image, 128, mode).save(preview, format='PNG')
        self.icon, self.preview = icon, preview.getvalue()
        self.image = image
        self.name = name or Path(source).name

    def apply(self, folder):
        if self.icon is None:
            raise ValueError('Drop an image first, then drop a folder')
        return apply_folder_icon(folder, self.icon)
