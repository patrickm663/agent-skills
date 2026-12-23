# Drop-In `.glb` Asset Pipeline Reference

Use this pattern to layer optional external `.glb` models on top of a procedural
Three.js game without breaking startup when assets are missing, oversized, or
served behind a Vite Single-Page App (SPA) fallback.

## 1. Cached `HEAD` Preflight (Defeat SPA Fallbacks)

Static dev servers and SPAs often respond with `200 OK` and `index.html` for
missing asset URLs. Passing HTML into `GLTFLoader` throws noisy JSON/binary
parse errors. Preflight every optional URL once with `HEAD` and cache the
result:

```ts
const preflightCache = new Map<string, boolean>();

export async function preflightModelUrl(url: string): Promise<boolean> {
  const cached = preflightCache.get(url);
  if (cached !== undefined) return cached;
  try {
    const resp = await fetch(url, { method: 'HEAD' });
    const ct = resp.headers.get('content-type') ?? '';
    const ok = resp.ok && !ct.includes('text/html');
    preflightCache.set(url, ok);
    return ok;
  } catch {
    preflightCache.set(url, false);
    return false;
  }
}
```

## 2. `Box3` Auto-Normalisation

Downloaded `.glb` files arrive in arbitrary units, origins, and forward axes.
Normalise them immediately after loading so physics colliders and spawn
positions never have to change:

1. Apply any `rotateY` alignment fix and call `model.updateMatrixWorld(true)`.
2. Compute `box.setFromObject(model)` and scale uniformly by
   `targetDim / Math.max(0.01, rawAxisSize)`.
3. Recompute `box` after scaling, centre `X` and `Z` on the wrapper origin, and
   align either `bottom` (`yOffset - box.min.y`) or `center` (`yOffset - center.y`).
4. Traverse meshes to apply intended `castShadow` / `receiveShadow` flags and
   set `frustumCulled = false` when instances or bones travel far from the origin.
5. Wrap the normalised scene in a parent `THREE.Group` so gameplay code moves
   the wrapper without clobbering the normalisation offset.

## 3. Instanced `.glb` Overrides (`<= 4` Primitives)

For repeated world props (vehicles, buildings, trees, obstacles), keep a hard
cap on extracted sub-meshes so a complex downloaded asset cannot blow the mobile
draw-call budget:

1. Load and normalise the `.glb` asynchronously in the background while the game
   immediately renders its procedural `InstancedMesh` fallback.
2. Traverse the normalised group and collect at most **4** `THREE.Mesh`
   primitives. (If a model has more materials/parts, merge or simplify it
   offline before importing.)
3. Clone each primitive's geometry, bake `src.matrixWorld` into the clone, clone
   its material, and build a `THREE.InstancedMesh` matching the pool count with
   `frustumCulled = false`.
4. Copy the initial instance matrices from the fallback mesh, flush
   `instanceMatrix.needsUpdate = true`, add the override meshes to the scene,
   hide the procedural fallbacks, and dispose the temporary loader wrapper.
5. On unmount/disposal, guard async completion with a `disposed` flag so late
   loads clean up instead of leaking GPU memory.

## 4. Rigged Character `.glb` Hook & Race Guard

When swapping skinned characters onto a physics ragdoll or procedural rig:

1. **Scale Before Recording Bind Pose:** Run `Box3` height normalisation (for
   example, `1.75 m` tall) *before* capturing bind-pose rest-offset quaternions
   for bones (`Hips`, `Spine`/`Spine1`, `Neck`, `Head`, `LeftArm`/`RightArm`,
   `LeftForeArm`/`RightForeArm`, `LeftUpLeg`/`RightUpLeg`, `LeftLeg`/`RightLeg`).
2. **Parent-to-Child Updates:** Update bones strictly in parent-to-child order
   using pre-allocated scratch `Matrix4` and `Quaternion` objects (zero per-frame
   allocations), and set `frustumCulled = false` on every `SkinnedMesh`.
3. **Cache & Monotonic `loadToken`:** Cache loaded character models by ID to
   make repeat menu selections instant. Increment a monotonic `loadToken` each
   time the user switches characters, and ignore any resolving async load whose
   captured token no longer matches the current value—otherwise a slow download
   can overwrite a newer selection.
4. **Silent Fallback:** If the preflight returns `false` or loading fails, keep
   the procedural character visible with zero user-facing errors.

## 5. Offline Texture Downscaling

Mobile VRAM and download size balloon quickly with 2K–4K embedded PNGs. Before
dropping a model into `public/models/`, run
[../scripts/import_glb.sh](../scripts/import_glb.sh) with `--max-tex 512` for
props/vehicles or `--max-tex 1024` for hero characters.
