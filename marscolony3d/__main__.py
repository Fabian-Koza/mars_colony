"""CLI:  python -m marscolony3d --trace run.trace.jsonl [--sol N]
              [--speed SECONDS_PER_SOL] [--static] [--smoke OUTDIR]
              [--video OUT.mp4]
"""
import argparse
import os
import sys


def _size(s):
    w, h = s.lower().split("x")
    return int(w), int(h)


def main():
    ap = argparse.ArgumentParser(prog="marscolony3d")
    ap.add_argument("--trace", required=True, help="engine trace .jsonl")
    ap.add_argument("--sol", type=int, default=0)
    ap.add_argument("--speed", type=float, default=2.0,
                    help="real seconds per sol in play mode")
    ap.add_argument("--sol-duration", type=float, default=12.0,
                    help="real seconds of a full day/night cycle")
    ap.add_argument("--roofs", action="store_true", help="start with roofs on (R toggles)")
    ap.add_argument("--smoke", metavar="OUTDIR", default=None,
                    help="capture demo screenshots headless and exit")
    ap.add_argument("--video", metavar="OUT.mp4", default=None,
                    help="record the ENTIRE trace to an mp4 (headless-friendly) and exit")
    ap.add_argument("--video-fps", type=int, default=20, help="mp4 frame rate")
    ap.add_argument("--video-day-sols", type=float, default=6.0,
                    help="sols per full day/night sweep in the video")
    ap.add_argument("--video-fps-sol", type=int, default=8,
                    help="rendered frames per sol (higher = smoother/longer encode)")
    ap.add_argument("--video-size", type=_size, default=None, metavar="WxH",
                    help="render resolution (default 1280x720)")
    ap.add_argument("--video-mode", choices=["orbit", "follow", "director", "iso"],
                    default="orbit",
                    help="orbit: wide context sweep; follow: one mp4 per agent "
                         "with close chase cam; director: single mp4 cutting "
                         "each sol to the most active agent")
    ap.add_argument("--video-agent", default="all",
                    help="with --video-mode follow: 'all' or agent number 1-4")
    ap.add_argument("--video-sols", type=int, default=0,
                    help="record only the first N sols (0 = whole trace; "
                         "for quick previews)")
    ap.add_argument("--video-cam-dist", type=float, default=12.0,
                    help="chase-cam distance (follow/director modes; "
                         "8 = near, 22 = wide)")
    ap.add_argument("--video-agent-scale", type=float, default=None,
                    help="override crew figure scale (bean default 0.85)")
    ap.add_argument("--no-hud", action="store_true",
                    help="hide all in-engine HUD (resource text, camera tag, key "
                         "legend, engine minimap) — for dashboard-composited films "
                         "where an external overlay owns the frame (Fabian 2026-12-06)")
    ap.add_argument("--no-taskbar", action="store_true",
                    help="disable the TASKS right rail in follow/director "
                         "video modes")
    ap.add_argument("--no-crew-markers", action="store_true",
                    help="disable the on-screen dot+ID crew tags that video "
                         "modes enable by default (2026-12-06: at iso-50m "
                         "walls ate the 3px crew figures)")
    ap.add_argument("--ffmpeg", default="ffmpeg", help="ffmpeg binary for encoding")
    args = ap.parse_args()

    from .app import MarsColonyApp
    win = args.video_size or (1280, 720) if (args.video or args.smoke) else (1280, 720)
    app = MarsColonyApp(args.trace, start_sol=args.sol, speed=args.speed,
                        roofs=args.roofs, window_size=win)
    app.env.sol_duration = args.sol_duration
    if args.smoke:                      # freeze the sun for stable captures
        app.env.sol_duration = 1e9
        app.env.t = 0.30

    if args.video:
        run_video(app, args)
    elif args.smoke:
        run_smoke(app, args.smoke)
    sys.exit(app.engine.run())


def _trace_ticks(path):
    import json
    ticks = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r.get("kind") == "tick":
                ticks.append(r)
    return ticks


def _director_map(ticks, n):
    """sol -> which agent is worth watching that sol (repair > build > mine
    ok). Carries the previous pick when nothing notable; starts with agent 1."""
    score = {"repair": 3, "build": 2, "mine": 1}
    out, prev = [], 0
    ids = [a["id"] for a in ticks[0]["state"]["agents"]] if ticks else []
    for r in ticks[:n]:
        best, bs = None, 0
        for a in r.get("actions") or []:
            if a.get("status") != "ok":
                continue
            s = score.get((a.get("action") or {}).get("type"), 0)
            if s > bs:
                best, bs = a.get("agent"), s
        if best in ids:
            prev = ids.index(best)
        out.append(prev)
    while len(out) < n:
        out.append(prev)
    return out


def _ang_lerp(cur, tgt, k):
    d = (tgt - cur + 180.0) % 360.0 - 180.0
    return cur + d * k


def _make_taskbar(ids, colors):
    """Lockdown-style right rail (Fabian ref, 2026-12-05): one row per
    agent — what they did this sol, running totals, energy. Text rows on a
    translucent quad; built once, updated per sol."""
    from ursina import camera, Entity, Text, color
    from .c3 import C
    ui = camera.ui
    panel = Entity(parent=ui, model="quad", position=(0.72, 0.16),
                   scale=(0.52, 0.62), color=C(0, 0, 0, 0.6))
    header = Text(text="TASKS", parent=ui, position=(0.48, 0.42),
                  scale=0.95, color=color.white, origin=(0, 0))
    rows, rowc = [], []
    for i in range(len(ids)):
        t = Text(text="", parent=ui, position=(0.48, 0.34 - i * 0.075),
                 scale=0.8, origin=(0, 0))
        rows.append(t)
        rowc.append(colors[i % len(colors)])
    return {"panel": panel, "header": header, "rows": rows,
            "colors": rowc, "sol": -1}


def _update_taskbar(bars, ticks, sol, ids, cam_target):
    if bars is None or bars["sol"] == sol:
        return
    bars["sol"] = sol
    ok = {aid: {"mine": 0, "build": 0, "repair": 0, "rest": 0} for aid in ids}
    rej = {aid: 0 for aid in ids}
    for r in ticks[:sol + 1]:
        for a in r.get("actions") or []:
            aid = a.get("agent")
            if aid not in ok:
                continue
            if a.get("status") == "ok":
                t = (a.get("action") or {}).get("type")
                if t in ok[aid]:
                    ok[aid][t] += 1
            else:
                rej[aid] += 1
    tick = ticks[min(sol, len(ticks) - 1)]
    this = {}
    for a in tick.get("actions") or []:
        aid = a.get("agent")
        if aid and aid not in this:
            this[aid] = a
    alive = {a["id"]: a.get("alive", True)
             for a in tick["state"]["agents"]}
    energy = {a["id"]: int(a.get("energy", 0))
              for a in tick["state"]["agents"]}
    tot = {t: sum(ok[a][t] for a in ids) for t in ("mine", "build", "repair")}
    bars["header"].text = (f"TASKS  SOL {sol}   mn {tot['mine']} "
                           f"bd {tot['build']} rp {tot['repair']} "
                           f"rj {sum(rej.values())}")
    from .c3 import C
    for i, aid in enumerate(ids):
        a = this.get(aid) or {}
        act = a.get("action") or {}
        st = a.get("status")
        if not alive.get(aid, False):
            verb, col = "DEAD", C(0.45, 0.45, 0.45)
        elif st == "ok":
            verb = act.get("type", "wait")
            if verb == "build":
                verb = "build " + str(act.get("structure", ""))[:4]
            elif verb == "repair":
                verb = "repair " + str((a.get("produced") or {}).get(
                    "structure", ""))
            col = bars["colors"][i]
        else:
            verb, col = ("REJ " + str(a.get("reason", "?"))[:13],
                         C(0.95, 0.30, 0.25))
        s = ok[aid]
        mark = "> " if i == cam_target else "  "
        bars["rows"][i].text = (f"{mark}{aid}  {verb:<16}"
                                f"{s['mine']:>3}m {s['build']:>2}b "
                                f"{s['repair']:>2}r  {energy.get(aid, 0):>3}e")
        bars["rows"][i].color = col


def run_video(app, args):
    """Record the trace to mp4. Three camera styles (--video-mode):
    orbit    — wide 300° sweep, colony context (the classic)
    follow   — close chase cam, ONE mp4 per agent: who did what, up close
    director — one mp4 that cuts each sol to the most active agent
    Agents interpolate between sols; the sun sweeps a day per --video-day-sols.
    """
    import shutil
    import time as _t
    import math
    from ursina import camera as ucam, Vec3, Text, color as ucolor
    from . import agents3d
    agents3d.INSTANT = True
    app.rig.video_lock = True   # scripted video cam owns the camera
    if args.no_hud:
        for e in (app.hud, app.hud2, app.help, app.minimap.panel, app.minimap.cap):
            e.enabled = False
    if args.video_mode in ("follow", "director", "iso"):
        app.village.video_dollhouse = True   # chase cams need see-through huts:
                                             # roofs off colony-wide + camera
                                             # -axis walls retract (Fabian
                                             # 2026-12-06: "we dont need them
                                             # closed" — iso films roofs-off too)
    if not args.no_crew_markers:
        app.enable_crew_markers()            # dot+ID tags nothing can eat
    if args.video_agent_scale:
        for ag in app.agents:
            ag.root.scale = args.video_agent_scale
    app.env.sol_duration = 1e9            # we set env.t by hand
    app.playing = False
    app.rig.mode = "cam"                  # unknown mode -> rig.update() no-op

    out0 = os.path.abspath(args.video)
    total_all = len(app.source)
    start = max(0, min(args.sol, total_all - 1))     # --sol = video start
    total = min(total_all - start, args.video_sols) if args.video_sols \
        else total_all - start
    per_sol = max(1, args.video_fps_sol)
    ticks = _trace_ticks(args.trace)
    ids = [a["id"] for a in ticks[0]["state"]["agents"]] if ticks else []
    bars = None
    if args.video_mode != "orbit" and not args.no_taskbar and ids:
        bars = _make_taskbar(ids, agents3d.AGENT_COLORS)

    stem, ext = os.path.splitext(out0)
    if args.video_mode == "follow":
        if args.video_agent == "all":
            idxs = list(range(len(app.agents)))
        else:
            try:
                k = int(args.video_agent) - 1
            except ValueError:
                print(f"[video] bad --video-agent {args.video_agent!r}", flush=True)
                sys.exit(2)
            idxs = [max(0, min(len(app.agents) - 1, k))]
        passes = [(k, f"{stem}_a{k + 1}{ext}", f"{stem}_a{k + 1}_frames")
                  for k in idxs]
    else:
        passes = [(-1, out0, out0 + "_frames")]
    dmap = _director_map(ticks, total_all) if args.video_mode in (
        "director", "iso") else None

    st = {"n": 0, "phase": 0, "t0": _t.time(), "pass": 0, "yaw": None}
    dist_lab = None
    if args.video_mode == "iso":
        app.rig.hud_follow = False   # fixed cam: "following a01" would lie
    if args.video_mode == "iso" and os.environ.get("MARS3D_ISO_DIST_LABEL"):
        # side readout of camera distance in meters so the viewer can pick
        # a zoom number to keep (Fabian 2026-12-06)
        dist_lab = Text(text="", position=(0.90, 0), origin=(1, 0),
                        scale=1.8, color=ucolor.white)  # bare tuple crashes
                                                        # ursina 8.3 textnode

    def _encode(frames, out, label):
        import subprocess
        ff = args.ffmpeg
        if shutil.which(ff) is None and os.path.isfile(
                "/home/operations/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg"):
            ff = "/home/operations/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg"
        cmd = [ff, "-y", "-loglevel", "error", "-framerate",
               str(args.video_fps), "-i", os.path.join(frames, "f%05d.png"),
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
               "-pix_fmt", "yuv420p", out]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0 and os.path.isfile(out):
            print(f"[video] wrote {os.path.basename(out)} "
                  f"({os.path.getsize(out) / 1e6:.1f} MB) [{label}]", flush=True)
            shutil.rmtree(frames, ignore_errors=True)
        else:
            print(f"[video] ffmpeg FAILED for {out}, frames kept\n"
                  f"{r.stderr[-400:]}", flush=True)

    def vid_task(task=None):
        st["phase"] += 1
        if st["phase"] < 2:               # let the previous frame render out
            return task.cont
        st["phase"] = 0
        t_idx, out, frames = passes[st["pass"]]
        os.makedirs(frames, exist_ok=True)
        n = st["n"]
        if n >= total * per_sol:
            _encode(frames, out, args.video_mode)
            st["pass"] += 1
            if st["pass"] >= len(passes):
                print(f"[video] all {len(passes)} clip(s) done in "
                      f"{_t.time() - st['t0']:.0f}s", flush=True)
                sys.exit(0)
            st["n"], st["yaw"] = 0, None
            app.update_snapshot(start)
            return task.cont
        sol, j = divmod(n, per_sol)
        sol += start                        # trace-absolute sol index
        f = (j + 0.5) / per_sol
        if sol != app.sol:
            app.update_snapshot(sol)
        # smooth agent motion: interpolate engine grid positions in-sol
        p0, p1 = app.agent_positions(sol), app.agent_positions(sol + 1)
        for ag, a0, a1 in zip(app.agents, p0, p1):
            if a0 is None:
                ag.root.enabled = False
                continue
            if a1 is None:
                a1 = a0
            dx, dz = a1[0] - a0[0], a1[1] - a0[1]
            facing = (math.degrees(math.atan2(dx, dz))
                      if abs(dx) + abs(dz) > 0.05 else None)
            ag.set_engine_pose(a0[0] + dx * f, a0[1] + dz * f,
                               a0[2] + (a1[2] - a0[2]) * f,
                               facing_deg=facing, alive=a1[3])
            ag.set_status(a1[4].get("energy", 0), a1[4].get("health", 0))
        # day/night sweep period (--video-day-sols)
        app.env.t = (0.02 + 0.96 * ((sol + f) / max(0.5, args.video_day_sols)) % 1.0) % 1.0
        app.env.update(0.4)               # push sky/fog/sun for this t
        _update_taskbar(bars, ticks, sol, ids,
                        (t_idx if dmap is None else dmap[sol])
                        if args.video_mode != "orbit" else -1)
        if args.video_mode == "follow":
            app.rig.follow = t_idx      # keep the HUD label honest
        # ---- camera ----
        if args.video_mode == "orbit":
            yaw = math.radians(15.0 + 300.0 * (sol - start + f) / max(1, total - 1))
            dist = 150.0
            ctr = app.colony_center
            ucam.position = (ctr[0] + math.sin(yaw) * dist * 0.9,
                             dist * 0.32,
                             ctr[1] + math.cos(yaw) * dist * 0.9)
            ucam.look_at(Vec3(ctr[0], 2, ctr[1]))
            ucam.rotation_z = 0
            label = "orbit"
        elif args.video_mode == "iso":
            # Fixed 45deg isometric showcase cam (Fabian 2026-12-06: "show
            # us the world — not top-down, not agent-focused"): classic iso
            # yaw, ~33deg pitch via height=dist*0.66, no sweep. Slow
            # 95->75 m push-in so the landscape reads first and the growing
            # base becomes the subject. MARS3D_ISO_YAW/DIST0/DIST1 override.
            p = (sol - start + f) / max(1.0, total - 1)
            yaw = math.radians(float(os.environ.get("MARS3D_ISO_YAW", "45")))
            dist = (float(os.environ.get("MARS3D_ISO_DIST0", "95"))
                    + (float(os.environ.get("MARS3D_ISO_DIST1", "75")) -
                       float(os.environ.get("MARS3D_ISO_DIST0", "95"))) * min(1.0, p * 1.15))
            ctr = app.colony_center
            cx, cz = (ctr[0] + math.sin(yaw) * dist * 0.72,
                      ctr[1] + math.cos(yaw) * dist * 0.72)
            cy = dist * 0.66
            try:
                cy = max(cy, app.terrain.height(cx, cz) + 6.0)
            except Exception:
                pass
            ucam.position = (cx, cy, cz)
            ucam.look_at(Vec3(ctr[0], 2.0, ctr[1]))
            ucam.rotation_z = 0
            if dist_lab is not None:
                dist_lab.text = f"CAMERA DISTANCE\n{dist:.0f} m"
            label = "iso"
        else:
            tgt = t_idx if dmap is None else dmap[sol]
            aid = ids[tgt] if tgt < len(ids) else f"agent{tgt + 1}"
            label = f"{args.video_mode} -> {aid}"
            a0, a1 = p0[tgt], p1[tgt]
            if a0 is not None:
                if a1 is None:
                    a1 = a0
                ax = a0[0] + (a1[0] - a0[0]) * f
                az = a0[1] + (a1[1] - a0[1]) * f
                ay = a0[2] + (a1[2] - a0[2]) * f
                dx, dz = a1[0] - a0[0], a1[1] - a0[1]
                if abs(dx) + abs(dz) > 0.05:
                    yaw_t = math.degrees(math.atan2(dx, dz))
                    st["yaw"] = (yaw_t if st["yaw"] is None
                                 else _ang_lerp(st["yaw"], yaw_t, 0.18))
                if st["yaw"] is None:
                    st["yaw"] = 0.0
                yr = math.radians(st["yaw"])
                _dmin = float(os.environ.get("MARS3D_DIST", "0"))
                d = max(6.0, args.video_cam_dist, _dmin)
                cx = ax - math.sin(yr) * d
                cz = az - math.cos(yr) * d
                # single chase profile (d=12 -> boom 6.6): clears hut trim/
                # kits between cam and agent at ~29deg, bean lands ~12-18%
                # of frame height both inside and outside the colony
                # (pv9 config, picked from the pv2..pv12 test ladder,
                # Fabian 2026-12-06). MARS3D_BOOM/MARS3D_DIST override for
                # preview ladders (defaults = byte-identical behaviour).
                _bmult = float(os.environ.get("MARS3D_BOOM", "0.55"))
                _bmin = float(os.environ.get("MARS3D_BOOM_MIN", "5.5"))
                cy = ay + max(_bmin, d * _bmult)
                try:  # clamp against the CAMERA's tile, not the agent's —
                    # a boom over a rock buries the cam inside the hillfill
                    cy = max(cy, app.terrain.height(cx, cz) + 2.2,
                             app.terrain.height(ax, az) + 2.2)
                except Exception:
                    pass
                ucam.position = (cx, cy, cz)
                ucam.look_at(Vec3(ax, ay + 1.0, az))   # chest of 0.68-scale
                                                        # bean: room volume
                                                        # stays in frame
                ucam.rotation_z = 0
                if os.environ.get("MARS3D_DEBUG") and n < 3:
                    rp = app.agents[tgt].root
                    print(f"[dbg] tgt=({ax:.1f},{ay:.1f},{az:.1f}) "
                          f"cam={tuple(round(v,1) for v in ucam.position)} "
                          f"rot={tuple(round(v,1) for v in ucam.rotation)} "
                          f"rootpos={tuple(round(v,1) for v in rp.position)} "
                          f"enabled={rp.enabled} alpha={rp.alpha} "
                          f"scale={tuple(round(v,2) for v in rp.scale)}",
                          flush=True)
        # HUD label: app.update() rewrites hud2 every tick from rig.mode +
        # rig.follow, so drive those fields — writing hud2 here loses the
        # race against the async screenshot buffer.
        app.rig.mode = "orbit" if args.video_mode == "orbit" else (
            "iso" if args.video_mode == "iso" else
            "chase" if args.video_mode == "follow" else "director")
        if args.video_mode == "director" and dmap is not None:
            app.rig.follow = dmap[sol]
        app.engine.screenshot(os.path.join(frames, f"f{n:05d}.png"),
                              defaultFilename=False)
        st["n"] += 1
        if sol % 10 == 0 and j == 0:
            el = _t.time() - st["t0"]
            done = st["pass"] * total * per_sol + n
            allf = len(passes) * total * per_sol
            eta = el / max(1, done) * (allf - done)
            print(f"[video] [{label}] sol {sol}/{total} frame {n}/"
                  f"{total * per_sol} elapsed {el:.0f}s eta {eta:.0f}s",
                  flush=True)
        return task.cont

    app.engine.taskMgr.add(vid_task, "mars3d_video")


def _dbg(app):
    from ursina import camera, scene
    eng = app.engine
    print(f"[dbg] cam pos={tuple(round(v,1) for v in camera.position)} rot={tuple(round(v,1) for v in camera.rotation)} mode={app.rig.mode}", flush=True)
    print(f"[dbg] fog col={tuple(scene.fog_color)} dens={scene.fog_density}", flush=True)
    try:
        print(f"[dbg] bg={tuple(eng.get_background_color())}", flush=True)
    except Exception as e:
        print("[dbg] bg err", e, flush=True)
    print(f"[dbg] env t={round(app.env.t,3)} storm={round(app.env.storm,2)} sun_dir={tuple(int(v) for v in app.env.sun.direction)} sun_col={tuple(app.env.sun.color)} amb={tuple(app.env.ambient.color)}", flush=True)
    vis = [e for e in __import__('ursina').scene.entities if getattr(e, 'model', None) and e.enabled]
    print(f"[dbg] entities with model={len(vis)}", flush=True)
    for ag in app.agents:
        p = ag.root.position
        print(f"[dbg] agent{ag.id}: pos={tuple(round(v,1) for v in p)} en={ag.root.enabled} alive={ag.alive} label={ag.name_label.text!r}", flush=True)
    print(f"[dbg] time_str={int(app.env.t*24):02d}:{int(app.env.t*24%1*60):02d}", flush=True)


def run_smoke(app, outdir):
    import os
    os.makedirs(outdir, exist_ok=True)

    def cap(name):
        p = os.path.join(outdir, name + ".png")
        app.engine.screenshot(p, defaultFilename=False)

    # (label, action, frames_to_wait_before_next_step)
    steps = [
        ("warm", lambda: (setattr(app.env, "sol_duration", 100000.0),
                          setattr(app.env, "t", 0.30)), 2),
        ("dbg", lambda: _dbg(app), 1),
        ("01_iso", lambda: cap("01_iso"), 2),
        ("top", lambda: app.rig.set_mode("top"), 3),
        ("late", lambda: app.update_snapshot(len(app.source) - 1), 2),
        ("02_top_late", lambda: cap("02_top_late"), 2),
        ("sol10_third", lambda: (app.update_snapshot(min(10, len(app.source) - 1)),
                                 app.rig.set_mode("third")), 4),
        ("03_third_agent", lambda: cap("03_third_agent"), 2),
        ("first", lambda: app.rig.set_mode("first"), 4),
        ("04_first_person", lambda: cap("04_first_person"), 2),
        ("storm", lambda: (app.rig.set_mode("iso"),
                           setattr(app.env, "storm", 1.0),
                           app.env.set_storm(True)), 4),
        ("05_storm_iso", lambda: cap("05_storm_iso"), 2),
        ("roofs_on", lambda: (setattr(app.env, "storm", 0.0), app.env.set_storm(False), app.input("r")), 3),
        ("06_roofs_iso", lambda: cap("06_roofs_iso"), 2),
        ("quit", lambda: sys.exit(0), 0),
    ]
    state = {"i": 0, "f": 0}

    def smoke_task(task=None):
        st = state
        if st["f"] <= 0:
            label, fn, wait = steps[st["i"]]
            fn()
            st["i"] += 1
            st["f"] = max(1, wait)
            print(f"[smoke] step {st['i']}/{len(steps)}: {label}", flush=True)
        st["f"] -= 1
        return task.cont

    app.engine.taskMgr.add(smoke_task, "mars3d_smoke")


if __name__ == "__main__":
    main()
