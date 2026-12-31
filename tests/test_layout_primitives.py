import importlib.util
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "harness" / "scripts"))
HAS_PIL = importlib.util.find_spec("PIL") is not None

if HAS_PIL:
    from PIL import Image, ImageDraw

    import layout_primitives as layout


@unittest.skipUnless(HAS_PIL, "Pillow is required for optional layout_primitives tests")
class LayoutTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.canvas = layout.new_canvas()
        self.draw = ImageDraw.Draw(self.canvas)

    def test_closed_panel(self):
        self.assertEqual(self.canvas.size, (2048, 3072))
        layout.draw_closed_polygon(self.draw, [(100, 120), (800, 90), (800, 600), (100, 600)])
        with Image.open(layout.save_canvas(self.canvas, self.root / "칸.png")) as page:
            self.assertEqual((page.format, page.mode, page.size), ("PNG", "RGB", (1024, 1536)))
            self.assertEqual(page.getpixel((10, 10)), (255, 255, 255))
            self.assertEqual(page.getpixel((400, 400)), (246, 247, 249))
            self.assertLess(max(page.getpixel((100, 300))), 40)
            self.assertEqual(self.canvas.getpixel((200, 600)), (26, 26, 26))

    def test_open_corner(self):
        layout.draw_open_upper_right_rect(self.draw, 100, 600, 900, 1400)
        with Image.open(layout.save_canvas(self.canvas, self.root / "open.png")) as page:
            for xy in [(850, 600), (900, 650)]:
                self.assertGreater(min(page.getpixel(xy)), 230)
            for xy in [(600, 600), (900, 920), (100, 940), (800, 1400)]:
                self.assertLess(max(page.getpixel(xy)), 40)

    def test_grid_is_separate(self):
        page = layout.save_canvas(self.canvas, self.root / "page.png")
        before = page.read_bytes()
        preview = layout.make_preview_grid([page, page], self.root, columns=1)
        self.assertEqual(preview.name, "_preview_grid.png")
        with Image.open(preview) as grid:
            self.assertEqual(grid.size, (360, 1020))
        self.assertEqual(page.read_bytes(), before)
        with self.assertRaises(ValueError):
            layout.make_preview_grid([preview], self.root)
        with self.assertRaises(ValueError):
            layout.save_canvas(self.canvas, preview)
