import importlib.util
import unittest
from pathlib import Path


def _load():
    path = Path(__file__).resolve().parents[1] / "packaging" / "bundle_python.py"
    spec = importlib.util.spec_from_file_location("bundle_python", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class PthTests(unittest.TestCase):
    def test_render_keeps_the_zip_and_enables_site(self):
        existing = "python311.zip\n.\n\n# Uncomment to run site.main() automatically\n#import site\n"
        rendered = _load().render_pth(existing)
        self.assertIn("python311.zip\n", rendered)
        self.assertIn("\n.\n", rendered)
        self.assertIn("../runner\n", rendered)
        self.assertIn("Lib\\site-packages\n", rendered)
        self.assertTrue(rendered.strip().endswith("import site"))
        self.assertNotIn("#import site", rendered)
