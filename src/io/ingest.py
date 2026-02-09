"""Input ingestion and validation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


@dataclass(frozen=True)
class ImageSet:
    images: List[Path]


@dataclass(frozen=True)
class ValidationResult:
    is_valid: bool
    reason: str | None = None


def collect_images(input_dir: Path) -> List[Path]:
    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory not found: {input_dir}")
    if not input_dir.is_dir():
        raise NotADirectoryError(f"Input path is not a directory: {input_dir}")

    images = [
        path
        for path in input_dir.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    ]
    return sorted(images)


def validate_images(
    images: Iterable[Path],
    expected_images: int | None = None,
) -> ValidationResult:
    image_list = list(images)
    if expected_images is not None and len(image_list) != expected_images:
        return ValidationResult(
            False, f"Expected {expected_images} images, got {len(image_list)}"
        )

    for path in image_list:
        if not path.exists():
            return ValidationResult(False, f"Missing file: {path}")
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            return ValidationResult(False, f"Unsupported extension: {path}")

    return ValidationResult(True)


def build_image_set(images: List[Path]) -> ImageSet:
    return ImageSet(images=images)
