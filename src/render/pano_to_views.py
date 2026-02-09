"""Render perspective views from an equirectangular panorama."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable, List

import numpy as np
from PIL import Image


def render_views_from_pano(
    pano_path: Path,
    output_dir: Path,
    azimuths: Iterable[float],
    fov_deg: float = 90.0,
    width: int = 1024,
    height: int = 768,
    pitch_deg: float = 0.0,
) -> List[Path]:
    """Render multiple perspective views from a panorama."""
    pano = Image.open(pano_path).convert("RGB")
    pano_np = np.asarray(pano)
    pano_h, pano_w = pano_np.shape[:2]

    output_dir.mkdir(parents=True, exist_ok=True)
    results: List[Path] = []

    azimuth_list = list(azimuths)
    fov = math.radians(fov_deg)
    tan_fov = math.tan(fov / 2.0)
    aspect = width / height

    xs = (np.linspace(0, width - 1, width) + 0.5) / width
    ys = (np.linspace(0, height - 1, height) + 0.5) / height
    grid_x, grid_y = np.meshgrid(xs, ys)

    cam_x = (2.0 * grid_x - 1.0) * tan_fov * aspect
    cam_y = (1.0 - 2.0 * grid_y) * tan_fov
    cam_z = np.ones_like(cam_x)
    norm = np.sqrt(cam_x**2 + cam_y**2 + cam_z**2)
    cam_x /= norm
    cam_y /= norm
    cam_z /= norm

    pitch = math.radians(float(pitch_deg))
    cos_pitch = math.cos(pitch)
    sin_pitch = math.sin(pitch)
    has_pitch = abs(pitch_deg) > 1e-6

    for azimuth in azimuth_list:
        yaw = math.radians(float(azimuth))
        cos_yaw = math.cos(yaw)
        sin_yaw = math.sin(yaw)

        dir_x = cam_x * cos_yaw + cam_z * sin_yaw
        dir_y = cam_y
        dir_z = -cam_x * sin_yaw + cam_z * cos_yaw

        if has_pitch:
            pitch_y = dir_y * cos_pitch - dir_z * sin_pitch
            pitch_z = dir_y * sin_pitch + dir_z * cos_pitch
            dir_y = pitch_y
            dir_z = pitch_z

        lon = np.arctan2(dir_x, dir_z)
        lat = np.arcsin(np.clip(dir_y, -1.0, 1.0))

        u = (lon / (2.0 * math.pi) + 0.5) * pano_w
        v = (0.5 - lat / math.pi) * pano_h

        u_idx = np.clip(np.floor(u).astype(int), 0, pano_w - 1)
        v_idx = np.clip(np.floor(v).astype(int), 0, pano_h - 1)

        view = pano_np[v_idx, u_idx]
        view_img = Image.fromarray(view)
        azimuth_label = _format_angle(azimuth)
        out_path = output_dir / f"view_{azimuth_label}.jpg"
        view_img.save(out_path, quality=95)
        results.append(out_path)

    return results


def _format_angle(angle: float) -> str:
    rounded = f"{float(angle):.1f}"
    if rounded.endswith(".0"):
        rounded = rounded[:-2]
    return rounded.replace(".", "p").replace("-", "neg")
