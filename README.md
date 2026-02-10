# WorldLab Marble MVP (2 views)

Goal: accept 2 empty-room images and generate a furnished 3D world with
World Lab Marble, then render two 2D views from the same world for consistency.

## Pipeline overview

1. Validate exactly 2 input images.
2. Upload images to Marble and generate a world (with `WORLDLAB_TEXT_PROMPT`).
3. Download world assets (splats, mesh, pano).
4. Render 2D views from pano or mesh, depending on `RENDER_SOURCE`.

## Quick start

1. Create a virtual environment.
2. Install requirements: `pip install -r requirements.txt`.
3. Copy `config/.env.example` to `.env` and set your API key.
4. Run:

```
python -m src.pipeline.run --input-dir ./data/room1 --output-dir ./out/room1
```

Render-only (skip World Lab generation, just re-render views from existing pano):

```
python -m src.pipeline.run --input-dir ./data/room1 --output-dir ./out/room1 --render-only --azimuths 0 180 --pitch 0
```

Render-only from mesh (camera positions supported):

```
python -m src.pipeline.run --input-dir ./data/room1 --output-dir ./out/room1 --render-only --render-source mesh --azimuths 0 180 --pitch 0
```

Custom camera positions (two views):

```
python -m src.pipeline.run --input-dir ./data/room1 --output-dir ./out/room1 --render-only --render-source mesh --camera-positions "1.2,1.6,2.5;-1.1,1.4,2.2" --camera-target "0,1.0,0"
```

## Outputs

- `world.json`: world metadata
- `assets/`: Marble assets (splats, mesh, pano)
- `views/`: rendered 2D views

## Configuration

Key `.env` options:

- `WORLDLAB_TEXT_PROMPT`: furnished style prompt
- `WORLDLAB_INPUT_AZIMUTHS`: azimuths for the two input images (default `0,180`)
- `RENDER_AZIMUTHS`: output view azimuths (default `0,180`)
- `RENDER_PITCH_DEG`: output pitch (default `0`)
- `RENDER_FOV_DEG`, `RENDER_WIDTH`, `RENDER_HEIGHT`
- `RENDER_SOURCE`: `pano` (default) or `mesh`
- `RENDER_CAMERA_POSITIONS`: semicolon-separated `x,y,z` list for each view
- `RENDER_CAMERA_TARGET`: look-at target `x,y,z` (optional)
- `RENDER_CAMERA_DISTANCE`: orbit radius when no positions are given

## Troubleshooting

- `Failed to prepare upload`: verify your `WORLDLAB_API_KEY` is valid and has
  credits. Also confirm the image extension is one of `jpg`, `jpeg`, `png`, `webp`.
- `World Lab API error 500`: this is typically transient. The client now retries
  world generation up to 3 times with backoff. If it persists, wait a few minutes
  and retry.
- `World Lab API request failed: timed out`: increase `WORLDLAB_TIMEOUT_SECONDS`
  (default now 180) and retry. This can happen during `prepare_upload`.
- `World Lab operation timed out`: increase `WORLDLAB_POLL_TIMEOUT_SECONDS`
  (default now 600). This controls how long we wait for generation to finish.
- `pano not found`: Marble may return a world without imagery. You can still
  use splats/mesh, but the pano-based 2D render step will be skipped.
- If Marble returns `error` in its response, rerun with `LOG_LEVEL=DEBUG` and
  check the printed error payload.

## Manual alignment (推荐)

### Three.js Mesh Viewer (GLB)

Use this viewer when a collider mesh is available:

1. Start a local server:

```
python -m http.server 8000
```

2. Open the viewer:

`http://localhost:8000/ui/viewer/index.html`

3. Click "Load Mesh" (defaults to `/out/room2/assets/collider_mesh.glb`).
4. Use "Set View A/B" and copy the full command shown.
5. The viewer flips the collider mesh upright; the CLI mesh renderer applies the same flip.

Example (render-only screenshots from an existing pano):

```
python -m src.pipeline.run --input-dir ./data/room1 --output-dir ./out/room1 --render-only --azimuths 20 190 --pitch 0
```

### Splat Viewer (SPZ)

If Marble only returns splats (no mesh/pano), use the SPZ viewer:

1. Start a local server:

```
python -m http.server 8000
```

2. Open the viewer:

`http://localhost:8000/ui/splat_viewer/index.html`

3. Use the Room selector to switch between outputs (e.g., `room1`, `room2`).
   The viewer auto-loads initial angles from `out/<room>/viewer_config.json`.

4. Load `splat_100k.spz` (fast) or `splat_500k.spz` (higher quality).
5. Use "Set View A/B" and click "Save View A/B Images" to download PNGs from the web viewer.
