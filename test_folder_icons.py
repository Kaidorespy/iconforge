import tempfile
import unittest
from pathlib import Path

from PIL import Image

from folder_icons import HeldIcon, update_ini


class FolderIconTests(unittest.TestCase):
    def test_preserves_other_folder_customization(self):
        old = '; comment\n[.ShellClassInfo]\nInfoTip=Keep me\nIconResource=old.ico,0\nIconIndex=3\n[ViewState]\nMode=4\n'
        updated = update_ini(old, 'new.ico')
        self.assertIn('InfoTip=Keep me', updated)
        self.assertIn('[ViewState]\r\nMode=4', updated)
        self.assertIn('; comment', updated)
        self.assertNotIn('old.ico', updated)
        self.assertEqual(updated.count('IconIndex='), 1)

    def test_empty_hold_does_not_change_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, 'image first'):
                HeldIcon().apply(temp)
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_hold_replace_apply_and_source_independence(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / 'target'
            folder.mkdir()
            (folder / 'keep.txt').write_text('untouched')
            (folder / 'desktop.ini').write_text('[.ShellClassInfo]\nInfoTip=Keep me\n', encoding='utf-16')
            source = root / 'pink.png'
            held = HeldIcon()
            Image.new('RGBA', (40, 20), 'pink').save(source)
            held.hold(source)
            first = held.icon
            source.unlink()
            held.apply(folder)
            with Image.open(next(folder.glob('*.ico'))) as icon:
                self.assertEqual(len(icon.ico.sizes()), 6)
            Image.new('RGBA', (20, 20), 'blue').save(source)
            held.hold(source)
            self.assertNotEqual(first, held.icon)
            held.apply(folder)
            held.apply(folder)
            ini = (folder / 'desktop.ini').read_text(encoding='utf-16')
            self.assertIn('InfoTip=Keep me', ini)
            self.assertEqual(ini.count('IconResource='), 1)
            self.assertEqual((folder / 'keep.txt').read_text(), 'untouched')
            self.assertEqual(len(list(folder.glob('*.ico'))), 2)
            self.assertTrue((folder.stat().st_file_attributes & 1))

    def test_invalid_replacement_keeps_previous_icon(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'image.png'
            Image.new('RGBA', (20, 20), 'pink').save(source)
            held = HeldIcon()
            held.hold(source)
            previous = held.icon
            source.write_bytes(b'broken')
            with self.assertRaises(OSError):
                held.hold(source)
            self.assertEqual(held.icon, previous)
