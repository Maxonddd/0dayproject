"""
One command for the presentation: the domino attack, then (after a safe wait)
the false alarm, without the two ever merging into one incident.

    python scripts/demo_run.py                 # domino, wait 150 s, false alarm (ML pick 54)
    python scripts/demo_run.py --wait 180      # longer gap if you talk slowly
    python scripts/demo_run.py --no-false-alarm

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
    p.add_argument("--api", default="http://127.0.0.1:8000")
    a = p.parse_args()
    if a.wait < CORRELATION_WINDOW:
        say(f"--wait raised to {CORRELATION_WINDOW} s so the false alarm stays a separate incident.", "33")
        a.wait = CORRELATION_WINDOW

    env = load_env()
    env["SENTINEL_API"] = a.api
    py = sys.executable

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


if __name__ == "__main__":
    main()
