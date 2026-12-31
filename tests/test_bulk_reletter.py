import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "harness" / "scripts"))
HAS_RELETTER_DEPS = all(
    importlib.util.find_spec(package) is not None
    for package in ("PIL", "numpy", "scipy", "fontTools")
)

if HAS_RELETTER_DEPS:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    import bulk_reletter as bulk


@unittest.skipUnless(HAS_RELETTER_DEPS, "Optional relettering dependencies not installed")
class ReletterTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.src = self.root / "선택"
        self.src.mkdir()
        self.out = self.root / "결과"
        self.manifest = self.root / "report.json"
        self.config = self.root / "balloons.json"
        self.file = self.src / "01_테스트.png"
        image = Image.new("RGB", (400, 260), (180, 200, 220))
        draw = ImageDraw.Draw(image)
        draw.ellipse((35, 30, 365, 230), fill="white", outline="black", width=5)
        draw.rectangle((115, 110, 285, 149), fill="black")
        draw.rectangle((175, 63, 195, 76), fill="red")
        draw.rectangle((5, 115, 20, 155), fill="black")
        image.save(self.file)
        self.raw = np.asarray(image)
        for path in (os.getenv("NOTO_SANS_KR"), "C:/Windows/Fonts/NotoSansKR-VF.ttf"):
            if path and Path(path).is_file():
                self.font, self.weight, text = Path(path), 800, "다시"
                break
        else:
            for filename in ("DejaVuSans.ttf", "Arial.ttf", "LiberationSans-Regular.ttf"):
                try:
                    self.font = Path(ImageFont.truetype(filename, 24).path)
                except OSError:
                    continue
                self.weight, text = 400, "NEW"
                break
            else:
                self.skipTest("Set NOTO_SANS_KR or install a regular TrueType test font")
        self.bubble = dict(id="a", text=text, lines=[text], roi=[105, 100, 296, 160])
        self.page = dict(file=self.file.name, source_sha256=bulk.sha(self.file),
                         protected=[[160, 50, 210, 80], [0, 100, 30, 160]], bubbles=[self.bubble])
        self.data = dict(pages=[self.page])

    def process(self):
        self.config.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
        bulk.run(self.src, self.config, self.out, self.manifest, self.font, self.weight)
        return json.loads(self.manifest.read_text(encoding="utf-8"))["pages"][0]

    def mask(self, kind):
        with Image.open(self.root / "masks" / f"{self.file.stem}_{kind}.png") as im:
            return np.array(im)

    def test_interior_and_pixel_protection(self):
        report = self.process()
        safe, work = self.mask("safe"), self.mask("work")
        with Image.open(self.out / self.file.name) as im:
            diff = np.any(np.asarray(im) != self.raw, axis=2)
        self.assertTrue(safe[130, 200])
        self.assertFalse(safe[130, 42])  # erosion inside the ellipse
        self.assertFalse(safe[130, 32])  # exterior
        self.assertFalse(np.any(diff & (~safe | ~work)))
        self.assertFalse(np.any(diff[50:80, 160:210]))
        self.assertFalse(np.any(diff[100:160, :30]))
        self.assertEqual(report["outside_mask_changed_px"], 0)
        self.assertEqual(report["outside_work_changed_px"], 0)
        self.assertEqual(report["protected_changed_px"], 0)
        self.assertEqual(bulk.sha(self.file), self.page["source_sha256"])

    def test_wipe_and_render(self):
        dialogue = self.process()["dialogues"][0]
        blank = self.mask("blank")
        self.assertTrue(np.all(blank[110:150, 115:286] == 255))
        self.assertEqual(dialogue["old_remaining_dark_px"], 0)
        with Image.open(self.out / self.file.name) as im:
            ink = np.any(blank != np.asarray(im), axis=2)
        self.assertTrue(ink[100:160, 105:296].any())
        self.assertGreater(dialogue["new_ink_px"], 0)
        self.assertGreaterEqual(dialogue["typesetting"]["min_padding_px"], 13)

    def test_schema_errors(self):
        for bad in ({"pages": []}, {"pages": [{}]}, {"pages": [dict(self.page, file="../bad.png")]},
                    {"pages": [dict(self.page, protected=[[-1, 0, 10, 20]])]},
                    {"pages": [dict(self.page, bubbles=[dict(self.bubble, lines=["X"])])]},
                    {"pages": [dict(self.page, bubbles=[dict(self.bubble, roi=[1, 5, 1, 8])])]}):
            with self.subTest(data=bad), self.assertRaises(ValueError):
                self.data = bad
                self.process()
            self.assertFalse(self.out.exists())
            self.assertFalse(self.manifest.exists())

    def test_overlap_blocked(self):
        self.page["protected"].append([100, 108, 120, 130])
        with self.assertRaisesRegex(ValueError, "protected"):
            self.process()
        self.assertFalse(self.out.exists())

    def test_source_hash_mismatch(self):
        self.page["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "source_sha256"):
            self.process()

    def test_open_balloon(self):
        image = Image.fromarray(self.raw)
        ImageDraw.Draw(image).rectangle((300, 110, 399, 140), fill="white")
        image.save(self.file)
        self.page["source_sha256"] = bulk.sha(self.file)
        with self.assertRaisesRegex(ValueError, "leaks"):
            self.process()
        self.assertFalse(self.out.exists())

    def test_reject_overwrite(self):
        self.process()
        before = bulk.sha(self.out / self.file.name)
        with self.assertRaisesRegex(ValueError, "fresh destination"):
            self.process()
        self.assertEqual(bulk.sha(self.out / self.file.name), before)
