# marscolony3d — Ursina 3D renderer for the Mars Colony engine

Phase 1 of the 3D spec (see `docs/notes/3d-spec.md` if present; source: Fabian's
"3D Mars Colony — Environment Design Specification", 2026-12).

## Architecture (spec §9 respected)

```
marscolony (engine)      single source of truth. NEVER mutated from here.
marscolony3d             renderer only: reads engine trace snapshots -> Ursina scene
```

| module        | spec section | what it does |
|---------------|--------------|--------------|
| `sim_bridge`  | 9            | replays an engine `.trace.jsonl` tick-by-tick |
| `terrain`     | 2            | deterministic heightfield, craters, rocks, mountains |
| `colony`      | 3, 4         | octagonal command center + 8 facilities per layout, pressurized corridors, interiors, cutaway roofs |
| `agents3d`    | 5            | 4 astronaut avatars (blue/orange/green/purple), walk anim, name+status labels |
| `camera_rig`  | 7            | keys 1-5: iso / free / top / third / first |
| `env`         | 2            | day/night cycle, dust-storm fog+tint (driven by engine weather) |
| `app`         | 10           | HUD (sol, clock, storage, streak, storm), play/pause/step |

## Run

```
# one-time venv (server):  python3.12 -m venv ~/.venvs/ursina3d
#                          ~/.venvs/ursina3d/bin/pip install ursina
~/.venvs/ursina3d/bin/python -m marscolony3d --trace run.trace.jsonl [--sol N]
```

Keys: `1-5` cameras, `Q` next agent, `[`/`]` step sol, `SPACE` play/pause
(1 sol per `--speed` s), `R` toggle roofs (cutaway, OFF by default),
`V` toggle storm preview. `--roofs` starts with roofs on.

Headless CI smoke (six camera captures, exit 0 = render pipeline healthy):

```
xvfb-run -a ~/.venvs/ursina3d/bin/python -m marscolony3d --trace T --smoke OUTDIR
```

Full-run video (one entire trace -> mp4; needs ffmpeg on PATH):

```
python -m marscolony3d --trace run.trace.jsonl --video run.mp4
# tuning: --video-fps-sol 4 (frames per sol) --video-fps 24 --video-size 1280x720
# headless: wrap in xvfb-run; expect ~1-3 s/frame on software GL
```

Camera modes for watching AGENTS (not the panorama):

```
# chase cam, one mp4 per agent:  run_follow_a1.mp4 ... _a4.mp4
python -m marscolony3d --trace run.trace.jsonl --video run_follow.mp4 \
    --video-mode follow --video-agent all          # or: 2 (just a2)
# single "director" mp4: cuts to the most active agent each sol
# (repair > build > mine) — per-agent feeds woven together
python -m marscolony3d --trace run.trace.jsonl --video run_dir.mp4 \
    --video-mode director
# quick previews: --video-sols 10 (first 10 sols) --video-cam-dist 12
```

Live equivalent while exploring: keys `4` third-person / `5` first-person,
`Q` cycles which agent the camera follows.

## Engine quirks found (ursina 8.3.0, keep in mind)

* `Ursina` is a singleton — cannot subclass; compose it inside an `Entity`.
* `ursina.color` has no `color()/lerp()` factories — use `c3.C()` / `c3.lerp()`
  (Color alpha is 0..1).
* String models are only `cube/sphere/quad/plane/...`; cones & cylinders need
  `ursina.models.procedural.cone.Cone(...)` / `cylinder.Cylinder(...)`.
* `Entity` tweens are `animate_position/animate_rotation_y`, not `lerp_*`.
* `scene.fog_density` accepts a `(start, end)` tuple for LINEAR fog — scalar
  exp-fog washes the whole scene; we use linear ranges tied to storm strength.
* Screenshots: `app.screenshot(path, defaultFilename=False)`; no
  `ursina.saveScreenshot` / `scripts.screenshot`.
* Time-based `invoke(delay=)` is useless under software GL (2 fps): CI smoke
  uses a frame-counted task instead.
* `world_position_to_screen_position` returns GARBAGE before scene-graph
  traversal (temp Entity, uncommitted net transform). Project manually:
  `e.getNetTransform().getMat().xformPoint(...)` → camera inverse via
  `getNetTransform().getInverse().getMat()` → `camera.lens.
  getProjectionMat().xform(Vec4)`, then NDC → UI units (x*aspect/2, y/2).
  Also: ursina 8 exports no `ui`/`render` — root UI is `camera.ui`, and an
  `Entity` IS a panda `NodePath` (`TransformState.getMat()`, no `invert()`).
* Crew markers (`CrewMarker`, on by default in video modes, `--no-crew-
  markers` to opt out): dot + `A0x` tag in UI space so walls can't eat the
  3px beans at iso-50m; fixed corner fan keeps huddled crew readable;
  dead crew render grey + "x".

## Phase 2+ (not built yet)

§6 interactions (doors, transport, repair...), §8 extended resources/events
(materials, spare parts, leaks, per-agent hunger/thirst), SQLite event log,
LangChain + LM Studio agent drivers, observer dashboard (plotly), rovers.
