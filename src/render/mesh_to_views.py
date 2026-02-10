"""Render perspective views from a mesh using a movable camera."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image

try:
    import pyrender
    import trimesh
except ImportError as exc:  # pragma: no cover - runtime guard
    raise ImportError(
        "Mesh rendering requires pyrender and trimesh. "
        "Install dependencies with: pip install pyrender trimesh"
    ) from exc

Vec3 = Tuple[float, float, float]


def render_views_from_mesh(
    mesh_path: Path,
    output_dir: Path,
    azimuths: Iterable[float],
    fov_deg: float = 90.0,
    width: int = 1024,
    height: int = 768,
    pitch_deg: float = 0.0,
    camera_positions: Optional[Sequence[Vec3]] = None,
    camera_target: Optional[Vec3] = None,
    camera_targets: Optional[Sequence[Vec3]] = None,
    camera_distance: Optional[float] = None,
    flip_x: bool = True,
) -> List[Path]:
    """Render multiple views from a mesh with movable camera positions."""
    output_dir.mkdir(parents=True, exist_ok=True)
    azimuth_list = list(azimuths)

    scene = pyrender.Scene(bg_color=[0, 0, 0, 255], ambient_light=[0.4, 0.4, 0.4])

    mesh = _load_mesh(mesh_path, flip_x=flip_x)
    scene.add(mesh)

    bounds = mesh.bounds
    center = bounds.mean(axis=0)
    extents = bounds[1] - bounds[0]
    max_dim = float(np.max(extents))
    default_target = np.array(
        camera_target if camera_target else tuple(center), dtype=float
    )

    fov = math.radians(fov_deg)
    if camera_distance is None:
        camera_distance = max_dim / (2 * math.tan(fov / 2)) * 1.2

    renderer = pyrender.OffscreenRenderer(viewport_width=width, viewport_height=height)
    results: List[Path] = []

    try:
        for idx, azimuth in enumerate(azimuth_list):
            if camera_targets and idx < len(camera_targets):
                target = np.array(camera_targets[idx], dtype=float)
            else:
                target = default_target
            if camera_positions and idx < len(camera_positions):
                position = np.array(camera_positions[idx], dtype=float)
            else:
                position = _orbit_position(
                    target=target,
                    radius=camera_distance,
                    azimuth_deg=float(azimuth),
                    pitch_deg=float(pitch_deg),
                )
            cam_pose = _look_at(position, target)
            camera = pyrender.PerspectiveCamera(yfov=fov)
            cam_node = scene.add(camera, pose=cam_pose)
            color, _ = renderer.render(scene)
            scene.remove_node(cam_node)
            view_img = Image.fromarray(color)
            azimuth_label = _format_angle(azimuth)
            out_path = output_dir / f"view_{azimuth_label}.jpg"
            view_img.save(out_path, quality=95)
            results.append(out_path)
    finally:
        renderer.delete()

    return results


def _load_mesh(mesh_path: Path, flip_x: bool = True) -> pyrender.Mesh:
    loaded = trimesh.load(mesh_path, force="scene")
    if isinstance(loaded, trimesh.Scene):
        if not loaded.geometry:
            raise ValueError(f"Mesh scene has no geometry: {mesh_path}")
        mesh = trimesh.util.concatenate(tuple(loaded.geometry.values()))
    else:
        mesh = loaded
    if flip_x:
        mesh.apply_transform(
            trimesh.transformations.rotation_matrix(math.pi, [1.0, 0.0, 0.0])
        )
    return pyrender.Mesh.from_trimesh(mesh, smooth=True)


def _orbit_position(
    target: np.ndarray,
    radius: float,
    azimuth_deg: float,
    pitch_deg: float,
) -> np.ndarray:
    theta = math.radians(azimuth_deg)
    phi = math.radians(90.0 - pitch_deg)
    x = radius * math.sin(phi) * math.sin(theta)
    y = radius * math.cos(phi)
    z = radius * math.sin(phi) * math.cos(theta)
    return target + np.array([x, y, z], dtype=float)


def _look_at(eye: np.ndarray, target: np.ndarray) -> np.ndarray:
    forward = target - eye
    forward /= np.linalg.norm(forward)
    up = np.array([0.0, 1.0, 0.0], dtype=float)
    right = np.cross(forward, up)
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    pose = np.eye(4, dtype=float)
    pose[:3, 0] = right
    pose[:3, 1] = up
    pose[:3, 2] = -forward
    pose[:3, 3] = eye
    return pose


def _format_angle(angle: float) -> str:
    rounded = f"{float(angle):.1f}"
    if rounded.endswith(".0"):
        rounded = rounded[:-2]
    return rounded.replace(".", "p").replace("-", "neg")
