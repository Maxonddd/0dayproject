"""
SentinelFlow - ML replay of the city's real log dataset.

The trained model (backend/ml/sentinel_model.joblib, made by sentinel_learning.py
from unified_log_labeled.csv) reads the UNLABELLED log file unified_log.csv,
classifies every line as normal / attack / anomaly (technical fault) and
groups the flagged lines into detected incidents. The detected incidents are
then replayed into the simulated city through POST
/integration/simulation/events/batch, so they show up live in the dashboard
(Open Incidents, Incident Story, Recovery Queue...).

The dataset's devices are mapped onto the simulated city's assets:
    Water -> WTR-001, Electricity -> PWR-001, Traffic -> TRF-001,
    IoT camera -> CAM-001, other IoT -> IOT-002, Municipal IT -> IT-001

Run (backend running with SIMULATION_ENABLED=true; pip install -r requirements-ml.txt):

    python simulator/ml_replay.py --list            # what the model found in unified_log.csv
    python simulator/ml_replay.py                   # demo: replay one attack and one fault
    python simulator/ml_replay.py --pick 4          # replay detected incident #4 from --list
    python simulator/ml_replay.py --csv path\\to\\unified_log.csv --model path\\to\\model.joblib
"""

import argparse
import os
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DEFAULT_CSV = next((p for p in (ROOT / "unified_log.csv", ROOT / "data" / "unified_log.csv") if p.exists()),
                   ROOT / "unified_log.csv")
DEFAULT_MODEL = ROOT / "backend" / "ml" / "sentinel_model.joblib"
CONFIDENT = 0.70
GAP_MINUTES = 30          # flagged lines further apart than this start a new incident
MAX_EVENTS = 18           # lines replayed per incident (key lines first, then a sample)

C2_SCENARIOS = {"iot_botnet", "server_c2_exfil", "low_and_slow_exfil"}

COLORS = {"red": "\033[91m", "green": "\033[92m", "yellow": "\033[93m", "cyan": "\033[96m", "end": "\033[0m"}


def out(text, color=None):
    print(f"{COLORS[color]}{text}{COLORS['end']}" if color else text, flush=True)


# ---------------------------------------------------------------- classify

def classify(csv_path, model_path):
    import joblib
    import pandas as pd
    import sentinel_learning as sl

    out(f"Reading {csv_path} ...", "cyan")
    df = sl.read_csv(csv_path, labeled=False)
    hasher, model, version = joblib.load(model_path)
    out(f"Classifying {len(df):,} log lines with the ML model ...", "cyan")
    probs = model.predict_proba(hasher.transform(sl.features(df)))
    best = probs.argmax(axis=1)
    classes = [str(c).split("|", 1) for c in model.classes_]
    df = df.copy()
    df["label"] = [classes[i][0] for i in best]
    df["scenario"] = [classes[i][1] or None for i in best]
    df["score"] = probs.max(axis=1)
    df["Time"] = pd.to_datetime(df["Time"])
    return df


def detect_incidents(df):
    """Group confident non-normal lines into incidents (scenario + time gap)."""
    import pandas as pd

    flagged = df[(df["label"] != "normal") & (df["score"] >= CONFIDENT)].sort_values("Time")
    incidents = []
    for scenario, rows in flagged.groupby("scenario"):
        new_group = rows["Time"].diff() > pd.Timedelta(minutes=GAP_MINUTES)
        for _, group in rows.groupby(new_group.cumsum()):
            if len(group) < 5:   # a few stray lines are noise, not an incident
                continue
            incidents.append({
                "scenario": scenario,
                "label": group["label"].mode()[0],
                "start": group["Time"].min(),
                "end": group["Time"].max(),
                "lines": len(group),
                "confidence": float(group["score"].mean()),
                "systems": sorted(group["System"].unique()),
                "external": sorted(group.loc[group["IP Type"] == "External", "IP"].unique())[:3],
                "rows": group,
            })
    incidents.sort(key=lambda i: i["start"])
    for n, inc in enumerate(incidents, 1):
        inc["n"] = n
    return incidents


def show(incidents, total):
    attacks = [i for i in incidents if i["label"] == "attack"]
    out(f"\nThe model found {len(incidents)} incidents in {total:,} log lines: "
        f"{len(attacks)} attacks, {len(incidents) - len(attacks)} technical faults / anomalies\n", "green")
    for i in incidents:
        color = "red" if i["label"] == "attack" else "yellow"
        out(f"  #{i['n']:<3} {i['label']:<8} {i['scenario']:<26} {i['start']:%a %H:%M}-{i['end']:%H:%M}  "
            f"{i['lines']:>5} lines  {i['confidence']:.0%}  {', '.join(i['systems'])}"
            + (f"  from {', '.join(i['external'])}" if i["external"] else ""), color)


# ---------------------------------------------------------------- replay

ASSET_OVERRIDE = None   # --asset: put every replayed line on one city system


def asset_for(row):
    if ASSET_OVERRIDE:
        return ASSET_OVERRIDE
    system, sub = row["System"], row["Sub System"]
    if system == "Water":
        return "WTR-001"
    if system == "Electricity":
        return "PWR-001"
    if system == "Traffic":
        return "TRF-001"
    if system == "IoT":
        return "CAM-001" if sub == "Camera" else "IOT-002"
    return "IT-001"


def event_type_for(row, attack):
    kind, status = row["Info Type"], row["Status"]
    if attack:
        if kind == "Command":
            return "MALICIOUS_ACTIVITY"
        if kind == "Auth":
            return "UNAUTHORIZED_ACCESS"
        if kind in ("Network Flow", "DNS"):
            return "UNUSUAL_CONNECTION"
        if row["System"] == "Traffic":
            return "INVALID_SIGNAL_STATE"
        return "TELEMETRY_ANOMALY"
    if kind in ("Poll", "Comm Status") or status == "Offline":
        return "VIDEO_STREAM_LOST" if row["Sub System"] == "Camera" else "SERVICE_TIMEOUT"
    return "TELEMETRY_ANOMALY"


def pick_rows(rows):
    """Key lines first (commands, logins, alarms, outside addresses), then an even sample."""
    key = rows[rows["Info Type"].isin(["Command", "Auth", "Alarm", "Comm Status"]) | (rows["IP Type"] == "External")]
    key = key.iloc[:: max(1, len(key) // (MAX_EVENTS // 2))].head(MAX_EVENTS // 2)
    rest = rows.drop(key.index)
    rest = rest.iloc[:: max(1, len(rest) // max(1, MAX_EVENTS - len(key)))].head(MAX_EVENTS - len(key))
    return rows.loc[sorted(set(key.index) | set(rest.index), key=lambda i: rows.at[i, "Time"])]


def summary(info, kind=""):
    """Short, readable part of a dataset Info field."""
    fields = dict(part.strip().split("=", 1) for part in str(info).split(";") if "=" in part)
    fields.pop("asset", None)
    if fields.get("event", "").lower() == str(kind).lower():
        fields.pop("event")
        fields["event"] = ""
    if "event" in fields:
        return " ".join(v for v in (fields.get("event"), fields.get("detail"), fields.get("user") not in (None, "-") and f"user {fields['user']}" or None) if v)
    return ", ".join(f"{k}={v}" for k, v in list(fields.items())[:3])


def to_event(row):
    attack = row["label"] == "attack"
    scenario = row["scenario"] or "unknown"
    rule = ("MLA-" if attack else "MLF-") + scenario.upper().replace("_", "-")
    title = (f"ML {'attack' if attack else 'fault'}: {scenario.replace('_', ' ')} - "
             f"{row['Sub System']} {row['Info Type'].lower()} {summary(row['Info'], row['Info Type'])} ({row['score']:.0%})")
    ip = row["IP"] if isinstance(row["IP"], str) else None
    external = row["IP Type"] == "External"
    src = dst = None
    if attack and external:   # internal addresses are the device itself: not shown as a hop
        if scenario in C2_SCENARIOS:
            dst = ip          # the device calls out to the attacker's server
        else:
            src = ip          # the attacker reaches in
    return {
        "asset_id": asset_for(row),
        "event_type": event_type_for(row, attack),
        "source_ip": src,
        "destination_ip": dst,
        "details": f"[{rule}] {title} | evidence: {row['Time']:%Y-%m-%d %H:%M} {row['Sub System']}: {row['Info']}",
        "source_group": "ml_replay",
    }


def replay(api, key, incident, delay):
    rows = pick_rows(incident["rows"])
    color = "red" if incident["label"] == "attack" else "yellow"
    out(f"\n>> Replaying #{incident['n']} {incident['label']} '{incident['scenario']}' "
        f"({len(rows)} of {incident['lines']} lines, model confidence {incident['confidence']:.0%})", color)
    for _, row in rows.iterrows():
        ev = to_event(row)
        r = requests.post(api + "/integration/simulation/events/batch", json={"events": [ev]},
                          headers={"X-Simulation-Key": key}, timeout=10)
        if not r.ok:
            out(f"   backend refused the event ({r.status_code}): {r.text[:200]}", "red")
            sys.exit(1)
        res = r.json()["results"][0]
        out(f"   {ev['asset_id']:<8} {ev['event_type']:<20} risk {res.get('risk_score', '?'):>3}  "
            f"{row['Info'][:70]}")
        time.sleep(delay)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--csv", default=str(DEFAULT_CSV), help="unlabelled log file (default: unified_log.csv in the repo root)")
    parser.add_argument("--model", default=str(DEFAULT_MODEL))
    parser.add_argument("--api", default=os.getenv("SENTINEL_API", "http://127.0.0.1:8000"))
    parser.add_argument("--list", action="store_true", help="only list what the model found")
    parser.add_argument("--pick", type=int, nargs="*", help="incident numbers from --list to replay")
    parser.add_argument("--delay", type=float, default=0.6, help="seconds between replayed lines")
    parser.add_argument("--no-reset", action="store_true", help="keep the current city state")
    parser.add_argument("--asset", help="replay every line onto this city system (e.g. IOT-002), "
                                        "so it stays separate from an attack on other systems")
    args = parser.parse_args()
    global ASSET_OVERRIDE
    ASSET_OVERRIDE = args.asset

    for path, what in ((args.csv, "log file"), (args.model, "model")):
        if not Path(path).exists():
            out(f"Missing {what}: {path}", "red")
            if what == "model":
                out("Train it: python sentinel_learning.py train unified_log_labeled.csv "
                    "--model backend/ml/sentinel_model.joblib", "yellow")
            sys.exit(1)

    df = classify(args.csv, args.model)
    incidents = detect_incidents(df)
    show(incidents, len(df))
    if args.list:
        return

    if args.pick:
        chosen = [i for i in incidents if i["n"] in args.pick]
    else:  # demo: the clearest attack and the clearest fault
        rank = lambda i: (i["confidence"], i["lines"])
        attacks = [i for i in incidents if i["label"] == "attack"]
        attack = max(attacks, key=rank, default=None)
        attack_assets = {asset_for(r) for _, r in attack["rows"].iterrows()} if attack else set()
        faults = [i for i in incidents if i["label"] != "attack"
                  and not ({asset_for(r) for _, r in i["rows"].head(50).iterrows()} & attack_assets)]
        fault = max(faults, key=rank, default=None)
        chosen = [i for i in (attack, fault) if i]
    if not chosen:
        out("Nothing to replay.", "yellow")
        return

    key = os.getenv("SIMULATION_API_KEY")
    if not key:
        out("Set SIMULATION_API_KEY (same value as the backend).", "red")
        sys.exit(1)
    try:
        requests.get(args.api + "/", timeout=3).raise_for_status()
    except requests.RequestException:
        out(f"Backend not reachable at {args.api}. Start uvicorn first.", "red")
        sys.exit(1)
    if not args.no_reset:
        requests.post(args.api + "/integration/simulation/reset", timeout=5)
        requests.post(args.api + "/city/simulation/logs/reset", headers={"X-Simulation-Key": key}, timeout=5)
        out("Simulated city reset to a healthy state.", "green")

    for incident in chosen:
        replay(args.api, key, incident, args.delay)

    out("\nDONE. Open Recovery > Incident Story to see what the ML model detected, "
        "where it came from and how to recover.", "green")


if __name__ == "__main__":
    main()
