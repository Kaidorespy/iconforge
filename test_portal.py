import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image
import portal


class PortalTests(unittest.TestCase):
    def test_portal_bundles_animation(self):
        html = portal.portal_html()
        self.assertNotIn('<script src=', html)
        self.assertIn('THREE', html)

    def test_hold_stamp_replace_and_export(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(portal, 'load_config', return_value={'sizes': [32, 16], 'resize_mode': 'fit', 'frame_format': 'bmp'}):
                api = portal.IconForgeAPI()
            api._window = Mock()
            image = root / 'image.png'
            Image.new('RGBA', (20, 10), 'pink').save(image)
            target = root / 'folder'
            target.mkdir()
            api.handle_drop([str(image)])
            first = api._held.icon
            api.handle_drop([str(target)])
            self.assertTrue((target / 'desktop.ini').exists())
            Image.new('RGBA', (20, 10), 'blue').save(image)
            api.handle_drop([str(image)])
            self.assertNotEqual(first, api._held.icon)
            image.unlink()
            output = root / 'saved.ico'
            api._window.create_file_dialog.return_value = (str(output),)
            api.export_held()
            with Image.open(output) as icon:
                self.assertEqual(icon.ico.sizes(), {(16, 16), (32, 32)})

    def test_folder_without_image_reports_error(self):
        with tempfile.TemporaryDirectory() as temp:
            api = portal.IconForgeAPI()
            api._window = Mock()
            api.handle_drop([temp])
            self.assertIn('image first', api._window.evaluate_js.call_args.args[0])
            self.assertEqual(list(Path(temp).iterdir()), [])
