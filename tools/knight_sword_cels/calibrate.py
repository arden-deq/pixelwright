"""Estimate whole-cel registration from RGBA paintings of the silver knight."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image


def _pair(points, name):
    points = np.asarray(points, dtype=float)
    if points.shape != (2, 2) or not np.isfinite(points).all():
        raise ValueError(f"{name} needs two finite (x, y) pixel centers")
    return points


def _boots(mask, size_hint):
    """Locate separate low silhouette runs, then measure their actual outsole bands."""
    ys = np.flatnonzero(mask.sum(axis=1) >= max(2, int(size_hint * .003)))
    if not len(ys):
        raise ValueError("No visible foreground runs for the boots")
    floor = int(ys[-1])
    # Near the floor the legs usually separate into two bands. A wider search
    # catches a raised toe. A narrower search separates boots from a long coat.
    for depth in (.13, .09, .18, .24, .055, .32):
        top = max(0, floor - int(size_hint * depth))
        band = mask[top:floor + 1]
        projection = band.sum(axis=0)
        active = projection >= max(2, int(size_hint * .008))
        starts = np.flatnonzero(np.diff(np.r_[False, active, False]).astype(int)).reshape(-1, 2)
        groups = []
        for left, right in starts:
            if right - left < max(3, size_hint * .025):
                continue
            ink = band[:, left:right]
            rows = np.flatnonzero(ink.sum(axis=1) >= max(2, (right - left) * .05))
            if not len(rows):
                continue
            lowest = int(rows[-1])
            sole = ink[max(0, lowest - max(1, int(size_hint * .005))):lowest + 1]
            xx = np.nonzero(sole)[1]
            groups.append((int(ink.sum()), [float(np.median(xx)) + int(left), float(top + lowest)]))
        if len(groups) >= 2:
            strongest = sorted(groups, key=lambda g: g[0], reverse=True)[:2]
            return sorted((g[1] for g in strongest), key=lambda point: point[0])
    raise ValueError("Could not separate two boots. Supply measured source_soles")


def _observe(path, override):
    with Image.open(path) as source:
        rgba = np.asarray(source.convert("RGBA"))
    mask = rgba[:, :, 3] >= 128
    ys, xs = np.nonzero(mask)
    if not len(ys):
        raise ValueError(f"{path.name}: empty visible silhouette")
    r, g, b = np.moveaxis(rgba[:, :, :3].astype(np.int16), -1, 0)
    # Broad steel and its outline are more stable in projected area than the
    # full silhouette's box, which can double when the blade points sideways.
    warm = (r > g + 22) & (r > b + 15)
    teal = (g * 10 > r * 13 + 40) & (b * 10 > r * 14) & (10 * g > 8 * b)
    armor = mask & ~warm & ~teal
    armor_area = int(armor.sum())
    if not armor_area:
        raise ValueError(f"{path.name}: no steel-colored foreground")
    boot_mask = mask & ~teal
    source_soles = override.get("source_soles")
    if source_soles is None:
        try:
            source_soles = _boots(boot_mask, math.sqrt(armor_area / .25))
        except ValueError as exc:
            raise ValueError(f"{path.name}: {exc}") from exc
    soles = _pair(source_soles, "source_soles")
    if soles[0, 0] >= soles[1, 0]:
        raise ValueError(f"{path.name}: order source_soles left to right")
    top = float(np.percentile(np.nonzero(armor)[0], .35))
    ruler = override.get("ruler")
    ruler_length = None
    if ruler is not None:
        points = _pair(ruler, "ruler")
        ruler_length = float(np.linalg.norm(points[1] - points[0]))
        if ruler_length <= 0:
            raise ValueError(f"{path.name}: ruler endpoints must be distinct")
    return {"source_soles": soles.tolist(), "source_ruler": points.tolist() if ruler is not None else None,
            "armor_area": armor_area, "armor_top_y": top,
            "body_span": float(soles[:, 1].max() - top), "ruler_length": ruler_length,
            "visible_bbox": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]}


def calibrate(paths, *, overrides=None, reference=None, rear_x=95, floor=126, body_height=95,
              size=(256, 144)):
    """Return proposals keyed by basename, in original pixel-center coordinates.

    Defaults align the rear (left) outsole horizontally and the lowest boot to
    the floor. The first source sets the standing armor height. A per-frame
    override accepts source_soles, rear_x or lead_x, floor, scale or ruler. Give the same
    rigid feature's two endpoints in the reference and a cel to use that ruler
    in place of the projected armor-area ratio. Blade/feather excursions are
    reported without moving or shrinking individual frames to fit the stage.

    Feed source_landmarks and target_landmarks into boxing_redraw.project.project
    as the landmarks and targets mappings. Unrounded targets preserve the pose.
    """
    paths = [Path(p) for p in paths]
    if not paths or len({p.name for p in paths}) != len(paths):
        raise ValueError("Supply source files with unique basenames")
    overrides = overrides or {}
    measures = {p.name: _observe(p, overrides.get(p.name, {})) for p in paths}
    ref_name = Path(reference).name if reference is not None else paths[0].name
    ref = measures[ref_name]
    if body_height <= 0 or ref["body_span"] <= 0:
        raise ValueError("Reference needs a positive standing body height")
    ref_scale = float(overrides.get(ref_name, {}).get("scale", body_height / ref["body_span"]))
    proposals = {}
    for name, obs in measures.items():
        manual = overrides.get(name, {})
        if "scale" in manual:
            scale, method = float(manual["scale"]), "manual"
        elif obs["ruler_length"] is not None:
            if ref["ruler_length"] is None:
                raise ValueError("Supply the same rigid ruler in the reference frame")
            scale, method = ref_scale * ref["ruler_length"] / obs["ruler_length"], "rigid_ruler"
        else:
            scale = ref_scale * math.sqrt(ref["armor_area"] / obs["armor_area"])
            method = "projected_armor_area"
        if not math.isfinite(scale) or scale <= 0:
            raise ValueError(f"{name}: invalid scale")
        soles = np.asarray(obs["source_soles"])
        if "rear_x" in manual and "lead_x" in manual:
            raise ValueError(f"{name}: choose one horizontal plant")
        dx = (manual["lead_x"] - scale * soles[1, 0] if "lead_x" in manual
              else manual.get("rear_x", rear_x) - scale * soles[0, 0])
        offset = np.array([dx, manual.get("floor", floor) - scale * soles[:, 1].max()])
        target = soles * scale + offset
        box = np.asarray(obs["visible_bbox"]).reshape(2, 2)
        # Source pixel edges sit half a pixel before integer pixel centers.
        edges = (box - .5) * scale + offset + .5
        stage_bbox = [*np.floor(edges[0]).astype(int).tolist(), *np.ceil(edges[1]).astype(int).tolist()]
        bleed = max(0, -stage_bbox[0], -stage_bbox[1], stage_bbox[2] - size[0], stage_bbox[3] - size[1])
        proposals[name] = {**obs, "source_landmarks": obs["source_soles"], "target_landmarks": target.tolist(),
                           "scale": scale, "scale_method": method, "translation": offset.tolist(),
                           "stage_ruler_length": scale * obs["ruler_length"] if obs["ruler_length"] else None,
                           "stage_bbox": stage_bbox, "bleed_cells": bleed}
    return proposals
