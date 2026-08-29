import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import main


class IconForgeTests(unittest.TestCase):
    def test_fit_preserves_ratio_and_transparency(self):
        source = Image.new('RGBA', (20, 10), (255, 0, 0, 255))
        result = main.make_square(source, 16, 'fit')
        self.assertEqual(result.size, (16, 16))
        self.assertEqual(result.getpixel((0, 0))[3], 0)
        self.assertEqual(result.getpixel((8, 8)), (255, 0, 0, 255))

    def test_crop_uses_center(self):
        source = Image.new('RGBA', (30, 10), (255, 0, 0, 255))
        for x in range(10, 20):
            for y in range(10):
                source.putpixel((x, y), (0, 255, 0, 255))
        result = main.make_square(source, 16, 'crop')
        self.assertEqual(result.getpixel((8, 8))[1], 255)

    def test_ico_formats_and_directory(self):
        images = [(32, Image.new('RGBA', (32, 32), 'red')),
                  (16, Image.new('RGBA', (16, 16), 'blue'))]
        for mode, signature in [('bmp', b'\x28\x00\x00\x00'),
                                ('png', b'\x89PNG')]:
            data = main.build_ico(images, mode)
            self.assertEqual(struct.unpack_from('<HHH', data), (0, 1, 2))
            first_offset = struct.unpack_from('<I', data, 18)[0]
            self.assertEqual(data[first_offset:first_offset + 4], signature)

    def test_mixed_uses_bmp_for_small_and_png_for_large(self):
        images = [(256, Image.new('RGBA', (256, 256), 'red')),
                  (48, Image.new('RGBA', (48, 48), 'blue'))]
        data = main.build_ico(images, 'mixed')
        first_offset = struct.unpack_from('<I', data, 18)[0]
        second_offset = struct.unpack_from('<I', data, 34)[0]
        self.assertEqual(data[first_offset:first_offset + 4], b'\x89PNG')
        self.assertEqual(data[second_offset:second_offset + 4], b'\x28\x00\x00\x00')

    def test_conversion_never_overwrites(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            source = folder / 'sample.png'
            Image.new('RGBA', (20, 10), 'purple').save(source)
            existing = folder / 'sample.ico'
            existing.write_bytes(b'keep me')
            output = main.convert_image(source, [32, 16], 'fit', 'bmp')
            self.assertEqual(output.name, 'sample (1).ico')
            self.assertEqual(existing.read_bytes(), b'keep me')
            with Image.open(output) as icon:
                self.assertEqual(icon.format, 'ICO')
                self.assertEqual(icon.ico.sizes(), {(16, 16), (32, 32)})

    def test_ico_input_cannot_overwrite_itself(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'source.ico'
            source.write_bytes(b'existing source')
            self.assertEqual(main.available_output_path(source).name, 'source (1).ico')

    def test_config_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            config_path = Path(temp) / 'config.json'
            config_path.write_text(json.dumps({'sizes': [999], 'resize_mode': 'bad',
                                               'frame_format': 'bad'}), encoding='utf-8')
            with patch.object(main, 'CONFIG_FILE', config_path):
                config = main.load_config()
            self.assertEqual(config['sizes'], [256])
            self.assertEqual(config['resize_mode'], 'fit')
            self.assertEqual(config['frame_format'], 'bmp')


if __name__ == '__main__':
    unittest.main()
