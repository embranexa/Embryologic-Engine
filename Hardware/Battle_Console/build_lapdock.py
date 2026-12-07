"""Build, check, export and view the lapdock skeleton.

    python build_lapdock.py                  # desk mode, checks, show in OCP viewer
    python build_lapdock.py --mode closed
    python build_lapdock.py --mode all --export   # STEP per mode into out/
"""
import argparse
from pathlib import Path

from build123d import export_step

from lapdock import MODES, build
from lapdock.checks import report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="desk", choices=[*MODES, "all"])
    ap.add_argument("--export", action="store_true", help="write out/lapdock_<mode>.step")
    ap.add_argument("--no-show", action="store_true", help="skip the OCP CAD Viewer")
    args = ap.parse_args()

    modes = MODES if args.mode == "all" else (args.mode,)
    builds = [build(m) for m in modes]

    print("checks:")
    ok = report(builds)

    if args.export:
        out = Path(__file__).parent / "out"
        out.mkdir(exist_ok=True)
        for b in builds:
            path = out / f"lapdock_{b.mode}.step"
            export_step(b.compound(), str(path))
            print(f"wrote {path.relative_to(Path(__file__).parent)}")

    if not args.no_show:
        try:
            from ocp_vscode import show
            show(*builds[-1].parts.values(), names=list(builds[-1].parts))
        except Exception as e:  # viewer not running
            print(f"viewer skipped: {e}")

    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
