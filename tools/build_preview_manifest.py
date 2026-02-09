"""Build a JSON manifest for preview UI."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def build_manifest(preview_dir: Path, output_path: Path) -> None:
    if not preview_dir.exists():
        raise FileNotFoundError(f"Preview directory not found: {preview_dir}")

    items = []
    for image in sorted(preview_dir.glob("view_*.jpg")):
        azimuth = image.stem.replace("view_", "")
        items.append({"azimuth": azimuth, "file": image.name})

    payload = {"items": items}
    output_path.write_text(json.dumps(payload, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Build preview manifest.")
    parser.add_argument("--preview-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    build_manifest(args.preview_dir, args.output)


if __name__ == "__main__":
    main()
