---
name: mobile-web3d-gamedev
description: >-
  Build, optimise, and debug 3D mobile browser games (Three.js, WebGL2,
  Vite/TypeScript) targeting mid-range Android GPUs (e.g. Mali-G57) with Android
  Chrome and Firefox (GeckoView) parity. Use this skill whenever creating or
  polishing a mobile web 3D game, tuning frame rate or adaptive DPR, writing
  procedural Canvas2D PBR textures, wiring drop-in .glb assets, adding touch,
  gyroscope, or camera/AR controls, or setting up a live ?debug=1 HUD—even when
  WebGL2 or Three.js are not explicitly named.
---

# Mobile Web3D Game Development

Build smooth, resilient 3D browser games that run identically on Android Chrome
and Firefox (GeckoView) within mid-range mobile tile-GPU budgets (for example,
ARM Mali-G57 MC2 on 1080p 120 Hz phones).

## 1. Target Envelope & Hard Mobile GPU Budgets

Mid-range mobile GPUs are fill-rate and bandwidth bound. Keep each frame lean
so thermal throttling does not kick in after a minute of play:

* **WebGL2 Only (`THREE.WebGLRenderer`):** Avoid `WebGPURenderer` and WebGPU-only
  TSL shaders, because Firefox Android does not enable WebGPU by default.
* **No Multi-Pass Post-Processing:** Skip `EffectComposer` (bloom, SSAO, full-screen
  vignette passes), which burn mobile fill rate across multiple offscreen render
  targets. Use `ACESFilmicToneMapping`, a startup `PMREMGenerator` sky/environment
  map for crisp reflections, and lightweight CSS/DOM overlays for scanlines,
  vignettes, or hit flashes.
* **Draw Calls & Triangles:** Aim for `<= 80` draw calls per frame and
  `<= 90,000` visible triangles. Batch repeated props, foliage, particles, and
  road furniture via `THREE.InstancedMesh` or `BufferGeometryUtils.mergeGeometries`.
* **Lighting & Shadows:** Use a single `DirectionalLight` shadow map (`512×512`
  in Fast mode, `1024×1024` in High mode, `PCFShadowMap`) tracking a tight
  `~20 m × 20 m` frustum around the player. Disable `castShadow` on debris and
  distant scenery, and prefer cheaper `MeshLambertMaterial` for non-hero distant
  meshes.
* **60 FPS Frame Gate on 120 Hz Displays:** Throttle rendering with a `13.5 ms`
  minimum interval (`30.0 ms` in 30 FPS mode). A strict `16.67 ms` threshold
  causes 60 Hz vsync jitter to occasionally skip frames and snap down to 30 FPS.
* **Zero Per-Frame GC Allocations:** Pre-allocate scratch `THREE.Vector3`,
  `Quaternion`, `Matrix4`, and `Euler` objects at module scope. Constructing
  them inside `update()` or `render()` triggers garbage-collection pauses on
  mobile JS engines.

## 2. Adaptive DPR Without Layout Thrash

* **Initial Cap:** Start at `Math.min(window.devicePixelRatio, 1.25)`. Full
  3× mobile resolution destroys fill rate on mid-range GPUs while offering
  negligible visual gain on a small screen.
* **Rolling Frame-Time Governor:** Clamp each frame's `deltaMs` (for example,
  `Math.min(deltaMs, 60)`) so tab switches or load hitches do not poison the
  average. After a ~30-frame warmup, step DPR down in `0.1` increments toward a
  `0.85` floor via `renderer.setPixelRatio(...)` whenever the rolling 15-frame
  average exceeds `18.5 ms`.
* **Avoid Layout Thrash:** Cache `viewWidth` and `viewHeight` inside a resize
  handler instead of reading `clientWidth` or `getBoundingClientRect()` inside
  the animation loop.
* **Throttle Debug DOM Updates:** Update debug overlay text at ~`4 Hz`
  (`250 ms` interval), not on every frame, so diagnostic text does not distort
  the frame times you are measuring.

## 3. World-Space & Recycled Mesh Culling Invariants

* **Disable Frustum Culling on World-Space / Recycled Meshes:** When an
  `InstancedMesh` (endless treadmill segments, traffic, particles) or a
  `SkinnedMesh` leaves its `.position` at `(0, 0, 0)` while instance matrices or
  skeleton bones move far away from the origin, Three.js evaluates the bounding
  sphere at `(0, 0, 0)` and hides the entire mesh mid-run. Set
  `frustumCulled = false` on recycled and world-space-driven meshes so roads,
  obstacles, and characters never blink out to bare sky.
* **Keep Horizon Planes Below Sloped Tracks:** Position distant background water
  or ground planes safely below the lowest visible point of any descending road
  or slope so flat horizon geometry never slices through the foreground track.

## 4. Android Chrome & Firefox (GeckoView) Parity

1. **Guarded Haptics:** Firefox Android does not implement the Vibration API.
   Always invoke `navigator.vibrate?.(pattern)` with optional chaining so calls
   never throw.
2. **Codec-Probed Video Recording:** When exporting canvas replays, probe
   `MediaRecorder.isTypeSupported(...)` in order:
   1. `'video/webm;codecs=vp8'`
   2. `'video/webm;codecs=vp9'`
   3. `'video/webm'`
   4. `undefined` (browser default)
   Never hardcode H.264 WebM.
3. **Opaque Renderer & AR `<video>` Parity:** Keep `WebGLRenderer` opaque
   (`alpha: false, antialias: false`) for tile-GPU performance. Never stack a
   rear-camera AR `<video>` behind a transparent canvas or call `video.play()`
   while it has `display: none` (GeckoView stalls hidden decoders). Instead,
   mount the AR `<video>` at `1×1 px` with `opacity: 0.01`, bind a
   `THREE.VideoTexture` to `scene.background`, and set `scene.fog = null` while
   AR is active. Always reveal PiP facecam containers before calling `play()`.
4. **Orientation-Relative Gyroscope:** Wrap `DeviceOrientationEvent.alpha`
   using shortest-arc delta and map `beta`/`gamma` relative to
   `screen.orientation.angle` so tilt steering and camera panning behave
   identically in portrait and landscape.
5. **Touch, Audio & Responsive Layout:** Enforce `touch-action: none`,
   `user-select: none`, `-webkit-user-select: none`, and
   `-webkit-touch-callout: none` on the canvas and HUD buttons. Unlock
   `AudioContext` inside the first user pointer/touch gesture. Support both
   portrait and landscape framing with stacked HUD layouts and translucent
   live-3D menus where the game remains visible behind the UI.

## 5. Zero-Fragility Procedural PBR & Drop-In `.glb` Overrides

* **Procedural Baseline:** Generate starter materials via offscreen Canvas2D
  (albedo, roughness, and Sobel normal maps, enabling maximum supported texture
  anisotropy on ground and road surfaces) and synthesise sound effects via Web
  Audio. The game boots and plays cleanly even with zero external binary assets.
* **Zero-Regen Character Customisation:** For procedural outfit or vehicle
  swaps, paint neutral grayscale fabric weave or surface textures and tint them
  via `material.color`. Swapping colours becomes instantaneous and avoids
  regenerating Canvas2D textures at runtime.
* **Optional `.glb` Upgrades:** When upgrading procedural placeholders with
  artist-made or downloaded `.glb` files, read
  [references/glb-pipeline.md](./references/glb-pipeline.md) for the cached
  `HEAD` preflight (defeating Vite SPA `text/html` fallbacks), `Box3`
  auto-normalisation, `<= 4` primitive instanced swapper, and monotonic
  `loadToken` async race guard. Use
  [scripts/import_glb.sh](./scripts/import_glb.sh) to copy and optionally
  downscale textures before placing assets under `public/models/`.

## 6. `?debug=1` Diagnostics & Verification Gate

Gate Eruda (mobile console) and any `DebugOverlay` strictly behind `?debug=1`
in `location.search`. Display live **FPS**, **frame ms**, **DPR**, **draw calls**
(`renderer.info.render.calls`), **triangles** (`renderer.info.render.triangles`),
active physics bodies, and sensor state (`OFF` / `WAIT` / live angles).

Before completing a milestone, run type-checking, production bundling, and
static hygiene scans:

```bash
npx tsc --noEmit
npm run build
rg -n "EffectComposer|WebGPURenderer" src/ && exit 1 || true
rg -n "navigator\.vibrate\(" src/ && exit 1 || true
```
