"""World Lab Marble API integration."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

SUPPORTED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}


@dataclass(frozen=True)
class WorldAssets:
    splat_urls: Dict[str, str]
    collider_mesh_url: Optional[str]
    pano_url: Optional[str]
    thumbnail_url: Optional[str]


@dataclass(frozen=True)
class WorldResult:
    world_id: str
    world_url: str
    assets: WorldAssets
    raw: dict


class WorldLabClient:
    """Client wrapper for World Lab Marble API."""

    def __init__(
        self,
        api_url: str,
        api_key: str,
        model: str = "Marble 0.1-mini",
        timeout_seconds: int = 60,
        poll_seconds: int = 5,
        poll_timeout_seconds: Optional[int] = None,
    ) -> None:
        self.api_url = api_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.poll_seconds = poll_seconds
        self.poll_timeout_seconds = poll_timeout_seconds or timeout_seconds

    def generate_world_from_images(
        self,
        images: List[Path],
        display_name: str,
        azimuths: Optional[List[int]] = None,
        text_prompt: Optional[str] = None,
    ) -> WorldResult:
        if not self.api_key:
            raise ValueError("WORLDLAB_API_KEY is required")
        if not images:
            raise ValueError("No images provided")

        media_asset_ids = [self._upload_image(image) for image in images]
        world_payload = self._build_world_payload(
            display_name=display_name,
            media_asset_ids=media_asset_ids,
            azimuths=azimuths,
            text_prompt=text_prompt,
        )
        operation = self._post_json(
            "/marble/v1/worlds:generate", world_payload, retry_on_500=True
        )
        operation_id = operation.get("operation_id")
        if not operation_id:
            raise RuntimeError("Missing operation_id from World Lab response")

        operation_result = self._poll_operation(operation_id)
        world_id = self._extract_world_id(operation_result)
        if not world_id:
            raise RuntimeError(
                "Missing world id in operation response. "
                f"Operation: {json.dumps(operation_result, ensure_ascii=True)}"
            )

        world = self._get_world_with_retry(world_id)
        if not world or not world.get("id"):
            world = operation_result.get("response") or {}
        if not world:
            world = operation_result
        return self._parse_world(world, world_id)

    def _build_world_payload(
        self,
        display_name: str,
        media_asset_ids: List[str],
        azimuths: Optional[List[int]],
        text_prompt: Optional[str],
    ) -> dict:
        prompts = []
        for idx, media_asset_id in enumerate(media_asset_ids):
            azimuth = None
            if azimuths and idx < len(azimuths):
                azimuth = azimuths[idx]
            if azimuth is None:
                azimuth = int(360 * idx / max(1, len(media_asset_ids)))
            prompts.append(
                {
                    "azimuth": azimuth,
                    "content": {
                        "source": "media_asset",
                        "media_asset_id": media_asset_id,
                    },
                }
            )

        world_prompt = {
            "type": "multi-image",
            "multi_image_prompt": prompts,
        }
        if text_prompt:
            world_prompt["text_prompt"] = text_prompt

        return {
            "display_name": display_name,
            "world_prompt": world_prompt,
            "model": self.model,
        }

    def _upload_image(self, image: Path) -> str:
        extension = image.suffix.lower().lstrip(".")
        if extension not in SUPPORTED_IMAGE_EXTENSIONS:
            raise ValueError(
                f"Unsupported image extension: {extension}. "
                f"Supported: {sorted(SUPPORTED_IMAGE_EXTENSIONS)}"
            )
        prepare_payload = {
            "file_name": image.name,
            "kind": "image",
            "extension": extension,
        }
        prepare = self._post_json(
            "/marble/v1/media-assets:prepare_upload",
            prepare_payload,
            retry_on_500=True,
        )
        if "error" in prepare:
            raise RuntimeError(f"Prepare upload error: {prepare['error']}")
        media_asset = prepare.get("media_asset", {})
        upload_info = prepare.get("upload_info", {})

        media_asset_id = media_asset.get(
            "id") or media_asset.get("media_asset_id")
        upload_url = upload_info.get("upload_url")
        required_headers = upload_info.get("required_headers", {})
        if not media_asset_id or not upload_url:
            raise RuntimeError(
                "Failed to prepare upload. "
                f"Response: {json.dumps(prepare, ensure_ascii=True)}"
            )

        self._put_binary(upload_url, image.read_bytes(), required_headers)
        return media_asset_id

    def _poll_operation(self, operation_id: str) -> dict:
        start = time.time()
        while True:
            operation = self._get_json(f"/marble/v1/operations/{operation_id}")
            if operation.get("done"):
                if operation.get("error"):
                    raise RuntimeError(
                        f"World Lab operation failed: {operation['error']}"
                    )
                return operation
            if time.time() - start > self.poll_timeout_seconds:
                raise TimeoutError(
                    f"World Lab operation timed out (operation_id={operation_id})"
                )
            time.sleep(self.poll_seconds)

    def _extract_world_id(self, operation: dict) -> Optional[str]:
        metadata = operation.get("metadata") or {}
        world_id = metadata.get("world_id")
        if world_id:
            return world_id
        response = operation.get("response") or {}
        return response.get("id")

    def _get_world_with_retry(self, world_id: str) -> dict:
        start = time.time()
        last_world: dict = {}
        while True:
            world = self._get_json(
                f"/marble/v1/worlds/{world_id}"
            ).get("world", {})
            last_world = world or last_world
            if world and world.get("assets"):
                return world
            if time.time() - start > self.timeout_seconds:
                return last_world
            time.sleep(self.poll_seconds)

    def _parse_world(self, world: dict, world_id_fallback: Optional[str] = None) -> WorldResult:
        assets = world.get("assets", {})
        splats = assets.get("splats", {}).get("spz_urls", {}) or {}
        mesh_url = assets.get("mesh", {}).get("collider_mesh_url")
        pano_url = assets.get("imagery", {}).get("pano_url")
        thumbnail_url = assets.get("thumbnail_url")
        world_id = world.get("id", "") or (world_id_fallback or "")
        world_url = world.get("world_marble_url", "")
        if not world_url and world_id:
            world_url = f"https://marble.worldlabs.ai/world/{world_id}"
        return WorldResult(
            world_id=world_id,
            world_url=world_url,
            assets=WorldAssets(
                splat_urls=splats,
                collider_mesh_url=mesh_url,
                pano_url=pano_url,
                thumbnail_url=thumbnail_url,
            ),
            raw=world,
        )

    def _post_json(self, path: str, payload: dict, retry_on_500: bool = False) -> dict:
        url = f"{self.api_url}{path}"
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "WLT-Api-Key": self.api_key,
            },
            method="POST",
        )
        return self._read_json(request, retry_on_500=retry_on_500)

    def _get_json(self, path: str) -> dict:
        url = f"{self.api_url}{path}"
        request = urllib.request.Request(
            url,
            headers={"WLT-Api-Key": self.api_key},
            method="GET",
        )
        return self._read_json(request)

    def _put_binary(self, url: str, data: bytes, headers: Dict[str, str]) -> None:
        request = urllib.request.Request(url, data=data, method="PUT")
        for key, value in headers.items():
            request.add_header(key, value)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as resp:
                resp.read()
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"Upload failed {exc.code}: {exc.read().decode('utf-8')}"
            ) from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Upload failed: {exc.reason}") from exc

    def _read_json(
        self, request: urllib.request.Request, retry_on_500: bool = False
    ) -> dict:
        retries = 3 if retry_on_500 else 1
        backoff = 2
        for attempt in range(retries):
            try:
                return self._read_json_once(request)
            except (urllib.error.URLError, json.JSONDecodeError) as exc:
                if retry_on_500 and self._should_retry(exc, attempt, retries):
                    time.sleep(backoff * (attempt + 1))
                    continue
                raise self._format_read_error(exc) from exc
        raise RuntimeError("World Lab API request failed after retries")

    def _read_json_once(self, request: urllib.request.Request) -> dict:
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _should_retry(self, exc: Exception, attempt: int, retries: int) -> bool:
        if attempt >= retries - 1:
            return False
        if isinstance(exc, urllib.error.HTTPError):
            return exc.code >= 500
        if isinstance(exc, urllib.error.URLError):
            return True
        if isinstance(exc, json.JSONDecodeError):
            return False
        return False

    def _format_read_error(self, exc: Exception) -> RuntimeError:
        if isinstance(exc, urllib.error.HTTPError):
            return RuntimeError(
                f"World Lab API error {exc.code}: {exc.read().decode('utf-8')}"
            )
        if isinstance(exc, urllib.error.URLError):
            return RuntimeError(f"World Lab API request failed: {exc.reason}")
        if isinstance(exc, json.JSONDecodeError):
            return RuntimeError("Failed to decode World Lab response")
        return RuntimeError("World Lab API request failed")
