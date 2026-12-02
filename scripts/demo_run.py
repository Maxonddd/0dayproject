"""
One command for the presentation: the domino attack, then (after a safe wait)
the false alarm, without the two ever merging into one incident.

    python scripts/demo_run.py                 # domino, wait 150 s, false alarm (ML pick 54)
    python scripts/demo_run.py --wait 180      # longer gap if you talk slowly
    python scripts/demo_run.py --no-false-alarm
    python scripts/demo_run.py --quick         # ~35 s: false alarm first, then a fast domino

Quick mode is for a 30-40 second walk through the whole system: the false
alarm runs first (on the environmental sensor IOT-002, which no domino system
depends on, so the two stay separate incidents with no waiting), then the
domino attack at 4x speed without resetting the city.

Why the wait: the correlation engine groups events that are less than 120 s
apart into one incident. The false alarm must start at least that long after
the last domino event, or it joins the attack's incident.

The false alarm runs with --no-reset so the domino incident (and its
contain / recover results) stays on screen for the Results step.

Needs the backend running with SIMULATION_ENABLED=true and SIMULATION_API_KEY
in this terminal or in .env (same as city_log_attack.py), and unified_log.csv
in the repo root for the false-alarm step.
"""

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORRELATION_WINDOW = 120


def say(text, color="36"):
    print(f"\033[{color}m{text}\033[0m", flush=True)


def load_env():
    env = dict(os.environ)
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            k, sep, v = line.partition("=")
            if sep and k.strip() and not line.lstrip().startswith("#"):
                env.setdefault(k.strip(), v.strip())
    if not env.get("SIMULATION_API_KEY"):
        say("Missing SIMULATION_API_KEY (set it in this terminal or in .env).", "31")
        sys.exit(1)
    return env


def run(args, env):
    say("$ " + " ".join(args[1:]), "90")
    code = subprocess.call(args, cwd=ROOT, env=env)
    if code != 0:
        say(f"Step failed (exit code {code}). Stopping.", "31")
        sys.exit(code)


def countdown(seconds):
    for left in range(int(seconds), 0, -1):
        print(f"\r  False alarm starts in {left:3d} s  (contain & recover the attack meanwhile)", end="", flush=True)
        time.sleep(1)
    print()


def main():
    p = argparse.ArgumentParser(description="Domino attack + false alarm for the demo")
    p.add_argument("--wait", type=int, default=150,
                   help=f"seconds between the attack and the false alarm (min {CORRELATION_WINDOW})")
    p.add_argument("--speed", type=float, default=1.0, help="domino speed (passed to city_log_attack.py)")
    p.add_argument("--pick", type=int, default=54, help="ML incident to replay as the false alarm")
    p.add_argument("--no-false-alarm", action="store_true")
    p.add_argument("--quick", action="store_true",
                   help="~35 s: false alarm first (on IOT-002), then the domino at 4x speed, no wait")
    p.add_argument("--quick-asset", default="IOT-002",
                   help="system the quick false alarm lands on (must not be linked to the domino systems)")
    p.add_argument("--api", default="http://127.0.0.1:8000")
    a = p.parse_args()
    if a.wait < CORRELATION_WINDOW:
        say(f"--wait raised to {CORRELATION_WINDOW} s so the false alarm stays a separate incident.", "33")
        a.wait = CORRELATION_WINDOW

    env = load_env()
    env["SENTINEL_API"] = a.api
    py = sys.executable

    if a.quick:
        quick(a, env, py)
        return

    say("\n== 1/2  Domino attack: camera -> server -> traffic -> power -> water ==")
    run([py, "simulator/city_log_attack.py", "--scenario", "domino", "--speed", str(a.speed), "--api", a.api], env)
    say("Domino finished. Show: Detect > Live logs, Verify & Assess > Incident story, then isolate and recover.", "32")

    if a.no_false_alarm:
        return
    if not (ROOT / "unified_log.csv").exists():
        say("unified_log.csv is not in the repo root, so the false-alarm step is skipped.", "33")
        return

    countdown(a.wait)
    say("\n== 2/2  False alarm: a vendor firmware update that looks suspicious ==")
    run([py, "simulator/ml_replay.py", "--pick", str(a.pick), "--no-reset", "--api", a.api], env)
    say("Done. Show the new incident marked 'Likely false alarm' (isolation blocked), then Results.", "32")


def quick(a, env, py):
    start = time.time()
    if (ROOT / "unified_log.csv").exists() and not a.no_false_alarm:
        say("\n== 1/2  False alarm: a vendor firmware update (flagged, isolation blocked) ==")
        run([py, "simulator/ml_replay.py", "--pick", str(a.pick), "--delay", "0.15",
             "--asset", a.quick_asset, "--api", a.api], env)   # resets the city first
    else:
        say("unified_log.csv is not in the repo root, so the quick run skips the false alarm.", "33")
    say("\n== 2/2  Domino attack at 4x speed: camera -> server -> traffic -> power -> water ==")
    run([py, "simulator/city_log_attack.py", "--scenario", "domino", "--speed", str(max(a.speed, 4.0)),
         "--no-reset", "--quiet", "--api", a.api], env)
    say(f"Done in {time.time() - start:.0f} s. Two incidents: the false alarm (blocked) and the attack (confirmed).", "32")


if __name__ == "__main__":
    main()
