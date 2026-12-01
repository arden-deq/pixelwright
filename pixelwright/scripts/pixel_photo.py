# SPDX-License-Identifier: Apache-2.0
"""Pixelate a photograph using exact entries from a Pixelwright palette."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageOps

import pixel_palette as palettes
import pixel_qa as qa
import pixelwright as pw


def add_arguments(parser):
    parser.add_argument("image", type=Path, help="Static JPEG, PNG or WebP photograph")
    parser.add_argument("--palette", required=True, type=Path, help="Named Pixelwright palette JSON")
    parser.add_argument("--cell-size", required=True, type=int, help="Source pixels per square cell side")
    parser.add_argument("--scale", type=int, help="Output cell side (default: source cell size, adjusted to fit the audit)")
    parser.add_argument("--out-dir", required=True, type=Path)


def _cell_colors(image, cell_size, target):
    """Choose one palette entry per actual source rectangle, including partial edges."""
    pixels = np.asarray(image)
    starts = np.arange(0, image.width, cell_size)
    widths = np.diff(np.append(starts, image.width))
    rgb = target[:, :3].astype(np.int64)
    alpha = target[:, 3].astype(np.int64)
    rgb_norm = (rgb * rgb).sum(axis=1)
    native = np.empty(((image.height + cell_size - 1) // cell_size, len(starts), 4), dtype=np.uint8)
    # Accumulate vertical bands so a single large cell needs no full-image int64 array.
    band_height = max(1, 262144 // image.width)
    for row, top in enumerate(range(0, image.height, cell_size)):
        end = min(top + cell_size, image.height)
        sums = np.zeros((len(starts), 4), dtype=np.int64)
        for y in range(top, end, band_height):
            band = pixels[y:min(y + band_height, end)].astype(np.int32)
            band[:, :, :3] *= band[:, :, 3:4]
            sums += np.add.reduceat(band.sum(axis=0, dtype=np.int64), starts, axis=0)

        weights = sums[:, 3:4]
        counts = (widths * (end - top))[:, None]
        alpha_error = np.abs(counts * alpha - weights)
        # Compare squared distances to the alpha-weighted mean without rounding it.
        # Its squared norm is constant across palette candidates and cancels.
        rgb_error = weights * rgb_norm - 2 * (sums[:, :3] @ rgb.T)
        rgb_error[alpha_error != alpha_error.min(axis=1, keepdims=True)] = np.iinfo(np.int64).max
        native[row] = target[np.argmin(rgb_error, axis=1)]
    return Image.fromarray(native)


def pixelate(image_path: Path, palette_path: Path, out_dir: Path, *, cell_size: int, scale: int | None = None):
    if type(cell_size) is not int or cell_size < 1:
        raise ValueError("--cell-size must be a positive integer")
    if scale is not None and (type(scale) is not int or not 2 <= scale <= 4096):
        raise ValueError("--scale must be an integer in 2..4096")
    source = Path(image_path).expanduser().resolve(strict=True)
    palette, palette_bytes, palette_source = palettes._palette_snapshot(palette_path)
    _, target = palettes._target_colors(palette, None)
    with palettes._fresh_output(out_dir, [source, palette_source]) as output:
        source_hash = qa.sha256_file(source)
        try:
            photo = Image.open(source, formats=("JPEG", "PNG", "WEBP"))
        except Image.DecompressionBombError as exc:
            raise ValueError(f"Photograph exceeds the decoder's size limit: {exc}") from exc
        with photo:
            if getattr(photo, "n_frames", 1) != 1 or photo.get_format_mimetype() == "image/apng":
                raise ValueError("Pixelation expects a single still photograph")
            # Rotation can swap axes, but does not change the number of cells or either size limit.
            grid = tuple((side + cell_size - 1) // cell_size for side in photo.size)
            qa.validate_size(grid, name="output grid", logical=True)
            max_scale = math.isqrt(qa.MAX_PIXELS // math.prod(grid))
            if max_scale < 2:
                raise ValueError("Too many cells for the minimum audit scale of 2. Increase --cell-size.")
            if scale is None:
                scale = min(max(2, cell_size), max_scale, 4096)
            if scale > max_scale:
                raise ValueError(f"This grid supports --scale up to {max_scale} within the audit limit")
            ImageOps.exif_transpose(photo, in_place=True)
            width, height = photo.size
            if photo.mode.startswith("I;16"):
                # Pillow's direct RGBA conversion clips grayscale values above 255 to white.
                samples = np.asarray(photo)
                rgba = Image.fromarray((samples >> 8).astype(np.uint8)).convert("RGBA")
                if "transparency" in photo.info:
                    opaque = samples != photo.info["transparency"]
                    rgba.putalpha(Image.fromarray(opaque.astype(np.uint8) * 255))
            else:
                rgba = photo.convert("RGBA")
            native = _cell_colors(rgba, min(cell_size, max(width, height)), target)
        logical = native.size
        alpha_values = set(target[:, 3].tolist())
        alpha_policy = "opaque" if alpha_values == {255} else "binary"
        if alpha_values - {0, 255}:
            alpha_policy = "any"
        profile = {
            "schema_version": 1, "name": "Photo pixelation", "logical_size": f"{logical[0]}x{logical[1]}",
            "scale": scale, "max_colors": len(target), "allowed_palette": list(palette["colors"].values()),
            "alpha": alpha_policy, "transparent_rgb": "exact",
        }
        with TemporaryDirectory(dir=output) as staging:
            stage = Path(staging)
            profile_path = stage / "profile.json"
            profile_path.write_bytes(palettes._json_bytes(profile))
            native.save(stage / "native.png")
            rendered_path = stage / "rendered.png"
            native.resize((logical[0] * scale, logical[1] * scale), Image.Resampling.NEAREST).save(rendered_path)
            result = pw.audit_one(rendered_path, pw.load_profile(profile_path), profile_path, stage / "audit")
            if result["status"] != "pass":
                raise ValueError(f"Saved pixelated image failed the declared palette/grid audit: {result['status']}")
            report_path = stage / "audit/report.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            report["provenance"].update(source_path="../rendered.png", profile_path="../profile.json")
            palette_hash = hashlib.sha256(palette_bytes).hexdigest()
            report["pixelation"] = {
                "source_sha256": source_hash, "palette_sha256": palette_hash,
                "oriented_source_size": [width, height], "source_cell_size": cell_size,
                "edge_policy": "average available samples, then render a full cell",
            }
            report_path.write_bytes(palettes._json_bytes(report))
            palettes._check_inputs([{"path": source, "sha256": source_hash},
                                   {"path": palette_source, "sha256": palette_hash}])
            # Publish only after checking the decoded PNG. Roll back a partial move on a failed retry.
            published = []
            try:
                for artifact in list(stage.iterdir()):
                    destination = output / artifact.name
                    artifact.rename(destination)
                    published.append(destination)
            except OSError:
                for path in reversed(published):
                    path.rename(stage / path.name)
                raise
    return {"status": "pass", "grid": list(logical), "scale": scale,
            "used_colors": len(native.getcolors(len(target))), "rendered": str(output / "rendered.png"),
            "report": str(output / "audit/report.json")}
