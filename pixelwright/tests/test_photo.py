"""Independent checks of cell sampling, palette membership and exported photos."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pixel_photo
import pixelwright


class PhotoPixelationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.photo = self.root / "photo.png"
        self.palette = self.root / "palette.json"
        self.out = self.root / "result"

    def library(self, *colors):
        self.palette.write_text(json.dumps({"schema_version": 1,
                                           "colors": {f"ink{i}": c for i, c in enumerate(colors)}}))

    def run_cli(self, *extra):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return pixelwright.run_cli(["pixelate", str(self.photo), "--palette", str(self.palette),
                                        "--out-dir", str(self.out), *extra])

    def test_cell_mean_uses_all_samples_and_partial_edges_only(self):
        self.library("#F0F0F0", "#101010", "#808080")
        gray = np.array([[0, 255, 16], [255, 0, 16], [235, 245, 130]], dtype=np.uint8)
        Image.fromarray(gray).save(self.photo)
        self.assertEqual(self.run_cli("--cell-size", "2"), 0)
        expected = np.array([[128, 16], [240, 128]], dtype=np.uint8)
        with Image.open(self.out / "native.png") as native, Image.open(self.out / "rendered.png") as rendered:
            self.assertEqual(native.size, (2, 2))
            self.assertEqual(rendered.size, (4, 4))
            np.testing.assert_array_equal(np.array(native)[:, :, 0], expected)
            np.testing.assert_array_equal(np.array(rendered), np.array(native).repeat(2, 0).repeat(2, 1))
        report = json.loads((self.out / "audit/report.json").read_text())
        self.assertEqual(report["metrics"]["outside_palette_source_pixels"], 0)
        self.assertEqual(report["status"], "pass")
        self.assertNotEqual(self.run_cli("--cell-size", "2"), 0)

    def test_random_cells_match_brute_force_weighted_squared_error(self):
        rng = np.random.default_rng(41)
        target = rng.integers(0, 256, (23, 4), dtype=np.uint8)
        source = rng.integers(0, 256, (11, 17, 4), dtype=np.uint8)
        for side in (1, 2, 5, 18):
            actual = pixel_photo._cell_colors(Image.fromarray(source), side, target)
            for y in range(actual.height):
                for x in range(actual.width):
                    cell = source[y*side:(y+1)*side, x*side:(x+1)*side].astype(np.int64).reshape(-1, 4)
                    def cost(entry):
                        error = cell[:, :3] - entry[:3]
                        return (abs(len(cell)*int(entry[3]) - cell[:, 3].sum()),
                                (cell[:, 3, None] * error**2).sum())
                    oracle = min(target, key=cost)
                    self.assertEqual(actual.getpixel((x, y)), tuple(oracle))

    def test_rgba_palette_ties_and_invisible_rgb(self):
        self.library("#FF000080", "#0000FF80", "#AABBCC00")
        rgba = np.array([[(0, 255, 0, 0), (255, 0, 0, 255), (255, 0, 255, 0), (0, 255, 0, 0)]], dtype=np.uint8)
        Image.fromarray(rgba).save(self.photo)
        self.assertEqual(self.run_cli("--cell-size", "2", "--scale", "3"), 0)
        with Image.open(self.out / "native.png") as im:
            self.assertEqual(im.getpixel((0, 0)), (255, 0, 0, 128))
            self.assertEqual(im.getpixel((1, 0)), (170, 187, 204, 0))
        colors = np.array([[200, 200, 200, 255], [0, 0, 0, 255]], dtype=np.uint8)
        solid = Image.new("RGBA", (1, 1), (100, 100, 100, 255))
        self.assertEqual(pixel_photo._cell_colors(solid, 1, colors).getpixel((0, 0)), tuple(colors[0]))

    def test_oriented_jpeg_and_lossless_webp(self):
        self.library("#000000", "#FFFFFF")
        for kind in ("JPEG", "WEBP"):
            with self.subTest(kind=kind):
                self.photo = self.root / f"image.{kind.lower()}"
                self.out = self.root / f"out-{kind}"
                image = Image.new("RGB", (4, 2), "black")
                image.paste("white", (2, 0, 4, 2))
                exif = Image.Exif()
                exif[274] = 6
                image.save(self.photo, format=kind, exif=exif, **({"lossless": True} if kind == "WEBP" else {}))
                self.assertEqual(self.run_cli("--cell-size", "2"), 0)
                with Image.open(self.out / "native.png") as native:
                    self.assertEqual(native.size, (1, 2))
                    self.assertEqual(native.getpixel((0, 0)), (0, 0, 0, 255))
                    self.assertEqual(native.getpixel((0, 1)), (255, 255, 255, 255))

    def test_16bit_grayscale_uses_full_range_and_respects_transparency_key(self):
        self.library("#000000", "#808080", "#FFFFFF", "#01020300")
        samples = np.array([[0, 32767, 32768, 65535]], dtype=np.uint16)
        Image.fromarray(samples).save(self.photo, transparency=32767)
        self.assertEqual(self.run_cli("--cell-size", "1"), 0)
        with Image.open(self.out / "native.png") as native:
            expected = [(0, 0, 0, 255), (1, 2, 3, 0), (128, 128, 128, 255), (255, 255, 255, 255)]
            self.assertEqual([native.getpixel((x, 0)) for x in range(4)], expected)

    def test_auto_scale_retains_cell_size_under_a_small_output_budget(self):
        self.library("#FFFFFF")
        Image.new("RGB", (18, 9), "white").save(self.photo)
        with patch.object(pixel_photo.qa, "MAX_PIXELS", 72):
            self.assertEqual(self.run_cli("--cell-size", "9", "--scale", "7"), 1)
            self.assertEqual(self.run_cli("--cell-size", "9"), 0)
        with Image.open(self.out / "native.png") as native, Image.open(self.out / "rendered.png") as rendered:
            self.assertEqual(native.size, (2, 1))
            self.assertEqual(rendered.size, (12, 6))

    def test_rejects_animation_bad_grid_and_audit_failure_without_publishing(self):
        self.library("#000000")
        still = Image.new("RGBA", (4, 4), "white")
        still.save(self.photo, save_all=True, append_images=[Image.new("RGBA", (4, 4), "red")])
        self.assertEqual(self.run_cli("--cell-size", "2"), 1)
        still.save(self.photo)
        for args in (("--cell-size", "0"), ("--cell-size", "2", "--scale", "9999")):
            self.assertEqual(self.run_cli(*args), 1)
        with patch.object(pixelwright, "audit_one", return_value={"status": "fail"}):
            self.assertNotEqual(self.run_cli("--cell-size", "2"), 0)
        self.assertEqual(list(self.out.iterdir()), [])
        self.assertEqual(self.run_cli("--cell-size", "2"), 0)


if __name__ == "__main__":
    unittest.main()
