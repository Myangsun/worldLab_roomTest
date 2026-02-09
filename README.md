# WorldLab Marble MVP (2 views)

Goal: accept 2 empty-room images and generate a furnished 3D world with
World Lab Marble, then render two 2D views from the same world for consistency.

## Pipeline overview

1. Validate exactly 2 input images.
2. Upload images to Marble and generate a world (with `WORLDLAB_TEXT_PROMPT`).
3. Download world assets (splats, mesh, pano).
4. Render 2D views from the world panorama using selected azimuths.

## Consistency notes

- Both outputs come from the same 3D world, so cross-view consistency is high.
- The world is _generative_, so it may not match the input perfectly.
- Two images are minimal; results are “style + layout consistent,” not exact.

## Quick start

1. Create a virtual environment.
2. Install requirements: `pip install -r requirements.txt`.
3. Copy `config/.env.example` to `.env` and set your API key.
4. Run:

```
python -m src.pipeline.run --input-dir ./data/room1 --output-dir ./out/room1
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

### Three.js View Selector (no preview images)

This viewer loads the Marble mesh and lets you orbit, then capture two views.

1. Start a local server:

```
python -m http.server 8000
```

2. Open the viewer:

`http://localhost:8000/ui/viewer/index.html`

3. Click "Load Mesh" (defaults to `out/room1/assets/collider_mesh.glb`).
4. Use "Set View A/B" to capture angles, then copy the command shown:

```
python -m src.pipeline.run --input-dir ./data/room1 --output-dir ./out/room1 --azimuths 20 190 --pitch 0
```

Render-only (skip World Lab generation):

```
python -m src.pipeline.run --input-dir ./data/room1 --output-dir ./out/room1 --render-only --azimuths 20 190 --pitch 0
```

Notes:

- Uses the Marble collider mesh (not splats). Visual fidelity is lower but
  adequate for selecting view angles.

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
5. Use "Set View A/B" and copy the command shown:

```
python -m src.pipeline.run --input-dir ./data/room1 --output-dir ./out/room1 --azimuths 20,190 --pitch 0
```

### Optional preview frames (legacy)

```
python -m src.pipeline.run --input-dir ./data/room1 --output-dir ./out/room1 --preview-step 30
python tools/build_preview_manifest.py --preview-dir ./out/room1/views_preview --output ./out/room1/views_preview/manifest.json
```
