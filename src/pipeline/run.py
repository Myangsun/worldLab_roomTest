"""Pipeline entrypoint."""

from __future__ import annotations

import argparse
import json
import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from src.integrations.worldlab import WorldLabClient
from src.io.ingest import collect_images, validate_images
from src.render.pano_to_views import render_views_from_pano
from src.utils.logging import ContextAdapter, LogContext, get_logger

DEFAULT_AZIMUTHS = "0,180"


@dataclass(frozen=True)
class PipelineConfig:
    worldlab_api_url: str
    worldlab_api_key: str
    worldlab_model: str = "Marble 0.1-plus"
    worldlab_text_prompt: str = (
        "A furnished room with cohesive modern furniture, neutral tones, "
        "natural lighting, and realistic proportions."
    )
    log_level: str = "INFO"
    expected_images: int = 2
    worldlab_timeout_seconds: int = 60
    worldlab_poll_seconds: int = 5
    worldlab_poll_timeout_seconds: int = 600
    render_fov_deg: float = 90.0
    render_width: int = 1024
    render_height: int = 768
    render_pitch_deg: float = 0.0
    render_azimuths: str = DEFAULT_AZIMUTHS
    render_preview_step: int = 0
    render_source: str = "pano"
    render_camera_positions: str = ""
    render_camera_target: str = ""
    render_camera_distance: float = 0.0
    worldlab_input_azimuths: str = DEFAULT_AZIMUTHS


def _load_dotenv(path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def load_config(env_path: Optional[Path] = None) -> PipelineConfig:
    env = {}
    if env_path is not None:
        env = _load_dotenv(env_path)

    def get_value(key: str, default: str = "") -> str:
        return os.getenv(key, env.get(key, default))

    return PipelineConfig(
        worldlab_api_url=get_value(
            "WORLDLAB_API_URL", "https://api.worldlabs.ai"),
        worldlab_api_key=get_value("WORLDLAB_API_KEY"),
        worldlab_model=get_value("WORLDLAB_MODEL", "Marble 0.1-plus"),
        worldlab_text_prompt=get_value(
            "WORLDLAB_TEXT_PROMPT",
            "A furnished room with cohesive modern furniture, neutral tones, "
            "natural lighting, and realistic proportions.",
        ),
        log_level=get_value("LOG_LEVEL", "INFO"),
        expected_images=int(get_value("EXPECTED_IMAGES", "2")),
        worldlab_timeout_seconds=int(
            get_value("WORLDLAB_TIMEOUT_SECONDS", "60")),
        worldlab_poll_seconds=int(get_value("WORLDLAB_POLL_SECONDS", "5")),
        worldlab_poll_timeout_seconds=int(
            get_value("WORLDLAB_POLL_TIMEOUT_SECONDS", "600")),
        render_fov_deg=float(get_value("RENDER_FOV_DEG", "90")),
        render_width=int(get_value("RENDER_WIDTH", "1024")),
        render_height=int(get_value("RENDER_HEIGHT", "768")),
        render_pitch_deg=float(get_value("RENDER_PITCH_DEG", "0")),
        render_azimuths=get_value("RENDER_AZIMUTHS", DEFAULT_AZIMUTHS),
        render_preview_step=int(get_value("RENDER_PREVIEW_STEP", "0")),
        render_source=get_value("RENDER_SOURCE", "pano"),
        render_camera_positions=get_value("RENDER_CAMERA_POSITIONS", ""),
        render_camera_target=get_value("RENDER_CAMERA_TARGET", ""),
        render_camera_distance=float(get_value("RENDER_CAMERA_DISTANCE", "0")),
        worldlab_input_azimuths=get_value(
            "WORLDLAB_INPUT_AZIMUTHS", DEFAULT_AZIMUTHS),
    )


def _download(url: str, target: Path) -> None:
    request = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(request, timeout=120) as resp:
        target.write_bytes(resp.read())


def _save_assets(output_dir: Path, world: dict) -> None:
    assets_dir = output_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    splats = world.get("assets", {}).get(
        "splats", {}).get("spz_urls", {}) or {}
    mesh_url = world.get("assets", {}).get("mesh", {}).get("collider_mesh_url")
    pano_url = world.get("assets", {}).get("imagery", {}).get("pano_url")
    thumbnail_url = world.get("assets", {}).get("thumbnail_url")

    for name, url in splats.items():
        if url:
            _download(url, assets_dir / f"splat_{name}.spz")
    if mesh_url:
        _download(mesh_url, assets_dir / "collider_mesh.glb")
    if pano_url:
        _download(pano_url, assets_dir / "pano.jpg")
    if thumbnail_url:
        _download(thumbnail_url, assets_dir / "thumbnail.jpg")


def _write_viewer_config(
    output_dir: Path,
    input_azimuths: list[int],
    render_pitch_deg: float,
) -> None:
    config_path = output_dir / "viewer_config.json"
    payload = {
        "initial_azimuth": input_azimuths[0] if input_azimuths else 0,
        "initial_pitch": render_pitch_deg,
    }
    config_path.write_text(json.dumps(payload, indent=2))


def run_pipeline(
    input_dir: Path,
    output_dir: Path,
    env_path: Optional[Path],
    render_only: bool,
) -> None:
    config = load_config(env_path)
    base_logger = get_logger("pipeline", level=config.log_level)
    logger = ContextAdapter(
        base_logger, LogContext(image_set_id=input_dir.name))

    images = _maybe_collect_images(
        input_dir, render_only, config.expected_images
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    input_azimuths = _parse_input_azimuths(
        config.worldlab_input_azimuths, config.expected_images, logger
    )

    world_result = None
    if not render_only:
        world_result = _generate_world(
            images,
            input_dir,
            config,
            input_azimuths,
            output_dir,
            logger,
        )
    else:
        logger.info("render-only mode; skipping World Lab generation")

    _write_viewer_config(output_dir, input_azimuths, config.render_pitch_deg)

    azimuths = [
        float(value.strip())
        for value in config.render_azimuths.split(",")
        if value.strip()
    ]
    if len(azimuths) != config.expected_images:
        logger.warning(
            "render azimuth count %d does not match expected images %d",
            len(azimuths),
            config.expected_images,
        )
    views_dir = output_dir / "views"
    if config.render_source.lower() == "mesh":
        mesh_path = output_dir / "assets" / "collider_mesh.glb"
        if not mesh_path.exists():
            logger.warning("mesh not found; skipping mesh render (%s)", mesh_path)
        else:
            from src.render.mesh_to_views import render_views_from_mesh

            camera_positions = _parse_camera_positions(
                config.render_camera_positions
            )
            camera_target = _parse_vector3(config.render_camera_target)
            camera_distance = (
                config.render_camera_distance
                if config.render_camera_distance > 0
                else None
            )
            render_views_from_mesh(
                mesh_path,
                views_dir,
                azimuths=azimuths,
                fov_deg=config.render_fov_deg,
                width=config.render_width,
                height=config.render_height,
                pitch_deg=config.render_pitch_deg,
                camera_positions=camera_positions,
                camera_target=camera_target,
                camera_distance=camera_distance,
            )
            logger.info("rendered views from mesh: %s", views_dir)
    else:
        pano_path = output_dir / "assets" / "pano.jpg"
        if pano_path.exists():
            render_views_from_pano(
                pano_path,
                views_dir,
                azimuths=azimuths,
                fov_deg=config.render_fov_deg,
                width=config.render_width,
                height=config.render_height,
                pitch_deg=config.render_pitch_deg,
            )
            logger.info("rendered views from pano: %s", views_dir)
            if config.render_preview_step > 0:
                preview_dir = output_dir / "views_preview"
                preview_azimuths = list(range(0, 360, config.render_preview_step))
                render_views_from_pano(
                    pano_path,
                    preview_dir,
                    azimuths=preview_azimuths,
                    fov_deg=config.render_fov_deg,
                    width=config.render_width,
                    height=config.render_height,
                    pitch_deg=config.render_pitch_deg,
                )
                logger.info("rendered preview views: %s", preview_dir)
        else:
            logger.warning("pano not found; skipping 2D render")

    if world_result and world_result.world_url:
        logger.info("world generated: %s", world_result.world_url)


def _maybe_collect_images(
    input_dir: Path,
    render_only: bool,
    expected_images: int,
) -> list[Path]:
    if render_only:
        return []
    images = collect_images(input_dir)
    validation = validate_images(images, expected_images=expected_images)
    if not validation.is_valid:
        raise ValueError(validation.reason or "Invalid input images")
    return images


def _parse_input_azimuths(
    raw: str,
    expected_images: int,
    logger: ContextAdapter,
) -> list[int]:
    azimuths = [int(value.strip())
                for value in raw.split(",") if value.strip()]
    if len(azimuths) != expected_images:
        logger.warning(
            "input azimuth count %d does not match expected images %d",
            len(azimuths),
            expected_images,
        )
    return azimuths


def _generate_world(
    images: list[Path],
    input_dir: Path,
    config: PipelineConfig,
    input_azimuths: list[int],
    output_dir: Path,
    logger: ContextAdapter,
):
    worldlab = WorldLabClient(
        api_url=config.worldlab_api_url,
        api_key=config.worldlab_api_key,
        model=config.worldlab_model,
        timeout_seconds=config.worldlab_timeout_seconds,
        poll_seconds=config.worldlab_poll_seconds,
        poll_timeout_seconds=config.worldlab_poll_timeout_seconds,
    )

    logger.info("generating world from %d images", len(images))
    world_result = worldlab.generate_world_from_images(
        images=images,
        display_name=input_dir.name,
        azimuths=input_azimuths,
        text_prompt=config.worldlab_text_prompt,
    )

    world_path = output_dir / "world.json"
    world_path.write_text(json.dumps(world_result.raw, indent=2))
    _save_assets(output_dir, world_result.raw)

    if not world_result.world_url:
        logger.warning("world url missing for world_id=%s",
                       world_result.world_id)
    logger.info("world id: %s", world_result.world_id)
    return world_result


def _format_azimuths(values: list[str]) -> str:
    if not values:
        raise ValueError("No azimuths provided")
    if len(values) == 1:
        raw = values[0]
        if "," in raw:
            parts = [part.strip() for part in raw.split(",") if part.strip()]
        else:
            parts = [raw.strip()]
    else:
        parts = [value.strip() for value in values if value.strip()]
    if len(parts) != 2:
        raise ValueError(f"Expected 2 azimuths, got {parts}")
    return f"{parts[0]},{parts[1]}"


def _parse_camera_positions(raw: str) -> Optional[list[tuple[float, float, float]]]:
    if not raw:
        return None
    positions: list[tuple[float, float, float]] = []
    for group in raw.split(";"):
        cleaned = group.strip()
        if not cleaned:
            continue
        parts = [value.strip() for value in cleaned.split(",") if value.strip()]
        if len(parts) != 3:
            raise ValueError(
                f"Invalid camera position '{group}'. Expected x,y,z."
            )
        positions.append((float(parts[0]), float(parts[1]), float(parts[2])))
    return positions if positions else None


def _parse_vector3(raw: str) -> Optional[tuple[float, float, float]]:
    if not raw:
        return None
    parts = [value.strip() for value in raw.split(",") if value.strip()]
    if len(parts) != 3:
        raise ValueError(f"Invalid vector '{raw}'. Expected x,y,z.")
    return float(parts[0]), float(parts[1]), float(parts[2])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the Marble pipeline.")
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    parser.add_argument(
        "--input-azimuths",
        type=str,
        default=None,
        help="Comma-separated input azimuths for Marble, e.g. 0,180",
    )
    parser.add_argument(
        "--azimuths",
        nargs="+",
        type=str,
        default=None,
        help="Two azimuths for manual alignment, e.g. -2.2 -169.4",
    )
    parser.add_argument(
        "--pitch",
        type=float,
        default=None,
        help="Pitch in degrees for render views.",
    )
    parser.add_argument(
        "--preview-step",
        type=int,
        default=None,
        help="Render preview views every N degrees (e.g. 30).",
    )
    parser.add_argument(
        "--render-source",
        type=str,
        default=None,
        help="Render source: pano (default) or mesh.",
    )
    parser.add_argument(
        "--camera-positions",
        type=str,
        default=None,
        help="Semicolon-separated camera positions: x,y,z;x,y,z",
    )
    parser.add_argument(
        "--camera-target",
        type=str,
        default=None,
        help="Camera target (look-at) as x,y,z.",
    )
    parser.add_argument(
        "--camera-distance",
        type=float,
        default=None,
        help="Override orbit camera distance from target.",
    )
    parser.add_argument(
        "--render-only",
        action="store_true",
        help="Skip World Lab generation and only render views.",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if args.input_azimuths is not None:
        os.environ["WORLDLAB_INPUT_AZIMUTHS"] = args.input_azimuths
    if args.azimuths is not None:
        os.environ["RENDER_AZIMUTHS"] = _format_azimuths(args.azimuths)
    if args.pitch is not None:
        os.environ["RENDER_PITCH_DEG"] = str(args.pitch)
    if args.preview_step is not None:
        os.environ["RENDER_PREVIEW_STEP"] = str(args.preview_step)
    if args.render_source is not None:
        os.environ["RENDER_SOURCE"] = args.render_source
    if args.camera_positions is not None:
        os.environ["RENDER_CAMERA_POSITIONS"] = args.camera_positions
    if args.camera_target is not None:
        os.environ["RENDER_CAMERA_TARGET"] = args.camera_target
    if args.camera_distance is not None:
        os.environ["RENDER_CAMERA_DISTANCE"] = str(args.camera_distance)
    run_pipeline(args.input_dir, args.output_dir,
                 args.env_file, args.render_only)


if __name__ == "__main__":
    main()
