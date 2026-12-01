#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""A periodic bare 3D two-leg walk. No mesh, textures or observed artwork.

Coordinates are world (forward, lateral, up); the orthographic camera looks
slightly down and across. A planted ball moves at the inverse root speed in
sprite space. Swing is a C1 Hermite return with clearance. Both limbs retain
fixed 3D lengths via analytic IK. Consumers draw their own 2D artwork.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Walk:
    stride: float = 32.0
    stance: float = 0.60
    clearance: float = 10.0
    upper: float = 22.0
    lower: float = 22.0
    pelvis_height: float = 44.5
    load_drop: float = 2.0
    lateral: float = 5.0
    yaw: float = 0.40
    elevation: float = 0.30
    origin: tuple[float, float] = (64.0, 109.5)

    def __post_init__(self):
        values = (self.stride, self.clearance, self.upper, self.lower, self.pelvis_height, self.load_drop,
                  self.lateral, self.yaw, self.elevation, *self.origin)
        if not all(math.isfinite(v) for v in values) or not 0.5 < self.stance < 0.8:
            raise ValueError("Use finite walk dimensions and stance in (0.5, 0.8)")
        if min(self.stride, self.upper, self.lower, self.clearance, self.lateral) <= 0 or self.load_drop < 0:
            raise ValueError("Walk lengths must be positive and load_drop nonnegative")
        if abs(math.cos(self.yaw)) < 0.1:
            raise ValueError("Camera must expose forward motion")

    def project(self, p):
        x, y, z = p
        return (self.origin[0] + x * math.cos(self.yaw) + y * math.sin(self.yaw),
                self.origin[1] - z - y * self.elevation)

    def unproject(self, p, depth):
        return ((p[0] - self.origin[0] - depth * math.sin(self.yaw)) / math.cos(self.yaw),
                depth, self.origin[1] - p[1] - depth * self.elevation)


def rotate(p, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def knee(hip, ankle, upper, lower):
    """Forward-bending knee in the limb's world XZ plane; never stretches."""
    if abs(hip[1] - ankle[1]) > 1e-9:
        raise ValueError("IK endpoints must share a lateral plane")
    dx, dz = ankle[0] - hip[0], ankle[2] - hip[2]
    length = math.hypot(dx, dz)
    if length <= abs(upper - lower) + 1e-9 or length >= upper + lower - 1e-9:
        raise ValueError("Unreachable walk pose; change the motion, never stretch the limb")
    a = (upper ** 2 - lower ** 2 + length ** 2) / (2 * length)
    h = math.sqrt(max(0, upper ** 2 - a ** 2))
    return (hip[0] + dx * a / length + dz * h / length, hip[1],
            hip[2] + dz * a / length - dx * h / length)


def sample(t, config=None):
    c = config or Walk()
    t %= 1.0
    sway = 0.65 * math.sin(2 * math.pi * t)
    pelvis = (0.0, sway, c.pelvis_height - c.load_drop * math.sin(4 * math.pi * t))
    result = {"phase": t, "pelvis": pelvis, "root_offset": (-c.stride * t, 0.0), "legs": {}}
    for name, depth, offset in (("near", -c.lateral, 0.0), ("far", c.lateral, 0.5)):
        phase = (t + offset) % 1.0
        lift = 0.0
        if phase <= c.stance:
            x = c.stride * phase
        else:
            u = (phase - c.stance) / (1 - c.stance)
            # Equal endpoint velocity: no horizontal pop on landing/takeoff.
            p0, m = c.stride * c.stance, c.stride * (1 - c.stance)
            x = (2*u**3-3*u**2+1)*p0 + (u**3-2*u**2+u)*m + (u**3-u**2)*m
            lift = c.clearance * math.sin(math.pi * u) ** 2
        if phase < 0.125:
            u = phase / 0.125
            angle = 12.0 * (1 - u*u*(3-2*u))
        elif phase <= 0.425:
            angle = 0.0
        elif phase <= c.stance:
            u = (phase - 0.425) / (c.stance - 0.425)
            angle = -22.0 * (u*u*(3-2*u))
        else:
            u = (phase - c.stance) / (1 - c.stance)
            angle = -22.0 + 34.0 * (u*u*(3-2*u))
        floor = c.origin[1] - depth * c.elevation
        ball = [c.origin[0] + depth * math.sin(c.yaw) - 14 + x, floor - lift]
        if phase < 0.125:
            # Heel rolls to ball; the heel, not the rising toe, is planted.
            ball[0] += 10 * (1 - math.cos(math.radians(angle)))
            ball[1] -= 10 * math.sin(math.radians(angle))
        ankle_offset = rotate((6, -6), angle)
        ankle_screen = (ball[0] + ankle_offset[0], ball[1] + ankle_offset[1])
        ankle = c.unproject(ankle_screen, depth)
        hip = (pelvis[0], depth, pelvis[2])
        result["legs"][name] = {"phase": phase, "hip": hip, "knee": knee(hip, ankle, c.upper, c.lower),
            "ankle": ankle, "ball": tuple(ball), "angle": angle,
            "floor_y": floor, "stance": phase <= c.stance}
    return result
