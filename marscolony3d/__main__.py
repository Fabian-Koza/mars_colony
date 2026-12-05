"""CLI:  python -m marscolony3d --trace run.trace.jsonl [--sol N]
              [--speed SECONDS_PER_SOL] [--static] [--smoke OUTDIR]
"""
import argparse
import os
import sys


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
    args = ap.parse_args()

    from .app import MarsColonyApp
    app = MarsColonyApp(args.trace, start_sol=args.sol, speed=args.speed,
                        roofs=args.roofs)
    app.env.sol_duration = args.sol_duration
    if args.smoke:                      # freeze the sun for stable captures
        app.env.sol_duration = 1e9
        app.env.t = 0.30

    if args.smoke:
        run_smoke(app, args.smoke)
    sys.exit(app.engine.run())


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
