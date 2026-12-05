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


def run_video(app, args):
    """Record the whole trace: per sol N frames, orbiting iso camera,
    sun sweeping a full day each sol (time-lapse). Encode with ffmpeg."""
    import subprocess
    import shutil
    import time as _t
    from . import agents3d
    agents3d.INSTANT = True
    app.env.sol_duration = 1e9            # we set env.t by hand
    app.playing = False

    out = os.path.abspath(args.video)
    frames = out + "_frames"
    shutil.rmtree(frames, ignore_errors=True)
    os.makedirs(frames, exist_ok=True)
    total = len(app.source)
    per_sol = max(1, args.video_fps_sol)
    n_frames = total * per_sol
    st = {"n": 0, "phase": 0, "t0": _t.time()}

    def vid_task(task=None):
        st["phase"] += 1
        if st["phase"] < 2:               # let the previous frame render out
            return task.cont
        st["phase"] = 0
        n = st["n"]
        if n >= n_frames:
            return _finish_video(app, args, frames, out, n_frames, st)
        sol, j = divmod(n, per_sol)
        f = (j + 0.5) / per_sol
        app.rig.set_mode("iso")
        app.rig.iso_yaw = 15.0 + 300.0 * (sol + f) / max(1, total - 1)
        app.rig.iso_dist = 150.0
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
            ag.set_engine_pose(a0[0] + (a1[0] - a0[0]) * f,
                               a0[1] + (a1[1] - a0[1]) * f,
                               a0[2] + (a1[2] - a0[2]) * f,
                               alive=a1[3])
            ag.set_status(a1[4].get("energy", 0), a1[4].get("health", 0))
        # day/night sweep period (--video-day-sols)
        app.env.t = (0.02 + 0.96 * ((sol + f) / max(0.5, args.video_day_sols)) % 1.0) % 1.0
        app.env.update(0.4)               # push sky/fog/sun for this t
        app.engine.screenshot(os.path.join(frames, f"f{n:05d}.png"),
                              defaultFilename=False)
        st["n"] += 1
        if sol % 10 == 0 and j == 0:
            el = _t.time() - st["t0"]
            eta = el / max(1, sol) * (total - sol)
            print(f"[video] sol {sol}/{total} frame {n}/{n_frames} "
                  f"elapsed {el:.0f}s eta {eta:.0f}s", flush=True)
        return task.cont

    app.engine.taskMgr.add(vid_task, "mars3d_video")


def _finish_video(app, args, frames, out, n_frames, st):
    import subprocess
    import shutil
    import time as _t
    print(f"[video] rendered {n_frames} frames in "
          f"{_t.time() - st['t0']:.0f}s; encoding...", flush=True)
    ff = args.ffmpeg
    if shutil.which(ff) is None and os.path.isfile("/home/operations/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg"):
        ff = "/home/operations/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg"
    cmd = [ff, "-y", "-loglevel", "error", "-framerate", str(args.video_fps),
           "-i", os.path.join(frames, "f%05d.png"),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
           "-pix_fmt", "yuv420p", out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode == 0 and os.path.isfile(out):
        print(f"[video] wrote {out} ({os.path.getsize(out)/1e6:.1f} MB)", flush=True)
        shutil.rmtree(frames, ignore_errors=True)
    else:
        print(f"[video] ffmpeg FAILED, frames kept in {frames}\n{r.stderr[-500:]}",
              flush=True)
    sys.exit(0)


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
