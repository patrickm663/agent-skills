---
name: rapier3d-game-physics
description: >-
  Build, debug, and tune real-time 3D browser game physics with
  @dimforge/rapier3d-compat (WASM). Use this skill whenever wiring a
  fixed-timestep physics loop, tuning vehicles on slopes and crests, building
  grounded multi-bone ragdolls, implementing breakable pass-through props or
  pooled kinematic traffic/hazards, enforcing fair procedural obstacle layouts,
  or adding sub-0.5s in-place retries—even if the user simply says "the physics
  feel floaty/cartoonish" or "cars stop dead on props".
---

# Rapier3D Browser Game Physics

Keep browser WASM physics deterministic, responsive, and grounded in weight on
mobile devices without sacrificing instant retry speed.

## 1. Fixed-Timestep Accumulator & Instant `resetInPlace()`

* **Decouple Physics from Frame Rate:** Run `world.step()` inside a fixed
  `1 / 60 s` accumulator with `maxSubSteps = 4`, clamped independently of
  `requestAnimationFrame` delta time. Without a substep cap, a single mobile GC
  hitch triggers a spiral of death that freezes the tab.
* **Sub-0.5s In-Place Retries:** Implement `resetInPlace()` by resetting every
  rigid body's translation, rotation, linear/angular velocity, sleep state, and
  prop break state directly. Never reload the page, destroy the `RAPIER.World`
  or `WebGLRenderer`, or regenerate textures on retry.
* **Leak Check:** Confirm rigid-body count, memory usage, and draw calls remain
  flat across 10 consecutive retries.

## 2. Vehicles, Analytical Drag & Slopes (Three.js Right-Handed Space)

* **Right-Handed Pitch Sign:** Along a `-Z` downhill track in Three.js, tilt
  road and vehicle pitch by `-slopeRad` (`+rampAngleDeg` for upward launch
  ramps). Getting the sign backwards launches vehicles into the sky or jams
  their noses straight into the pavement.
* **Isolate Analytical Drag from Surface Friction:** When analytical rolling,
  aero drag, or Pacejka-lite tire slip governs vehicle speed, set the vehicle
  collider to `friction: 0.0` paired with
  `setFrictionCombineRule(R.CoefficientCombineRule.Min)`. That lets the road
  collider retain realistic high asphalt friction (`0.88–0.95`) so ragdolls and
  loose debris skid and stop naturally instead of sliding forever on ice.
* **Smooth Concave Slope-to-Flat Transitions:** Sharp intersections between a
  steep downhill collider and a flat cross-street snag box edges and launch the
  vehicle. Use a `roundCuboid` collider on the vehicle and bridge the seam with
  a short tangent half-angle fillet collider pitched at `-slopeRad * 0.5`.
* **Cache Pre-Step Velocity for Impacts:** Contact resolution during
  `world.step()` often zeros out forward speed before JS event handlers fire.
  Store the vehicle's pre-step linear velocity immediately before stepping so
  auto-bail, crash vaults, and damage thresholds read the true closing speed.

## 3. Grounded Multi-Bone Ragdolls

* **Stable Spawn Pose:** Spawn and reset ragdolls with bodies set to
  `KinematicPositionBased` in their standing or riding pose, switching to
  `Dynamic` only on bail, launch, or impact. Spawning dynamic bodies under
  gravity causes characters to collapse into a heap on the start screen.
* **Disable Self-Collision:** Exclude internal contacts using both Rapier
  collision groups and `joint.setContactsEnabled(false)` so limbs never fight
  their own sockets.
* **Grace Windows & Hitstop Cooldowns:** Apply a short post-reset damage grace
  window (`~220 ms`) to ignore spawn settling impulses, and a hitstop cooldown
  (`~260 ms`) so simultaneous multi-bone impacts do not stutter the renderer.
* **Stop Cartoonish Bouncing & Flopping:** Set ragdoll restitution low (`~0.04`
  with `CoefficientCombineRule.Min`) and keep asphalt friction high (`~0.95`).
  Add exponential post-bail muscle-tone bracing decay so the body resists for a
  beat before going limp, plus zero-allocation quaternion cone stops on spine
  and neck joints to prevent unnatural hyper-extension.

## 4. Breakable Pass-Through Props & Pooled Kinematic Hazards

* **Never Dead-Stop on Breakables:** Do not attach solid
  `RigidBodyDesc.fixed()` colliders to breakable pass-through props (roadwork
  barricades, traffic cones, wooden signs, cardboard crates). Rapier halts the
  vehicle inside the WASM step before JavaScript contact callbacks can remove
  the collider. Instead, use lightweight spatial overlap or sensor checks that:
  1. Mark the prop broken and hide/animate its visual.
  2. Multiply speed by a momentum-conserving keep factor (e.g. `0.83` for a
     barricade, `0.97` for a cone).
  3. Inject a lateral wobble/roll kick to sell the weight of the hit.
  4. Spawn velocity-inherited splinter or debris bursts.
* **Wrap Kinematic Hazards With `setTranslation`:** When recycling pooled
  `KinematicPositionBased` obstacles (cross-traffic, moving gates, platforms)
  back to their spawn edge, call `body.setTranslation(pos, true)`—never
  `setNextKinematicTranslation(...)`. The latter tells Rapier the body moved
  hundreds of metres in one tick, creating an extreme swept velocity that can
  flick the player into orbit.

## 5. Fair Procedural Variety

When randomising obstacles, parked cars, or traffic layouts per run:

* Reseed a deterministic PRNG (such as `mulberry32`) inside `resetInPlace()` so
  every retry feels fresh yet remains reproducible during debugging.
* Enforce a guaranteed passable weave corridor (`>= 2.5×` vehicle width, e.g.
  `>= 4.0 m`) across every block or wave so random placement never produces an
  unavoidable wall.

## 6. Verification Checklist

1. Run `npx tsc --noEmit` and `npm run build`.
2. Verify 10 consecutive retries hold constant active rigid-body count and zero
   console errors.
3. Test downhill-to-flat transitions at top speed for smooth contact without
   edge snags or airborne pops.
4. Strike breakable props at cruising speed and confirm momentum scrubs with a
   wobble rather than a dead stop.
5. Trigger a high-speed bail and confirm the ragdoll skids, braces briefly, and
   settles without jitter or rubbery bouncing.
