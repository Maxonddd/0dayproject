"""
One-command end-to-end integration check for SentinelFlow.

    python scripts/integration_check.py

Starts its own backend on a free port with a throw-away database and demo
keys, then runs the whole Detect -> Assess -> Contain -> Recover cycle
through the public API and prints PASS / FAIL per step.

Plug-ins: any SENTINEL_* plug-in variables set in your shell are passed to
the backend, so you can check a group's code before merging it, e.g.

    $env:SENTINEL_RISK_SCORER="backend.integration.examples.example_risk_scorer:ExampleRiskScorer"
    python scripts/integration_check.py

Against an already running backend instead:

    python scripts/integration_check.py --url http://127.0.0.1:8000 --user soc_admin --password ...
    (needs SIMULATION_API_KEY in the environment, and resets the simulated city)
"""

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests


ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "scenarios" / "coordinated_attack.json"

results = []


def step(name, ok, detail=""):
    results.append((name, ok, detail))
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f"  - {detail}" if detail else ""))
    return ok


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_backend(tmp):
    port = free_port()
    env = dict(os.environ)
    env.update({
        "SENTINEL_DB_PATH": str(Path(tmp) / "integration.db"),
        "JWT_SECRET_KEY": secrets.token_hex(32),
        "EXECUTOR_API_KEY": secrets.token_hex(16),
        "AGENT_API_KEY": secrets.token_hex(16),
        "SIMULATION_API_KEY": secrets.token_hex(16),
        "SIMULATION_ENABLED": "true",
        "PYTHONPATH": str(ROOT),
    })
    user, password = "integration_analyst", secrets.token_urlsafe(18)

    create_user = (
        "from backend.auth.auth_manager import AuthManager\n"
        "from backend.database.db_manager import DatabaseManager\n"
        "db = DatabaseManager(); db.initialize()\n"
        f"db.create_user({user!r}, AuthManager().hash_password({password!r}), 'ANALYST')\n"
    )
    subprocess.run([sys.executable, "-c", create_user], cwd=ROOT, env=env, check=True)

    log = open(Path(tmp) / "backend.log", "w")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.api:app", "--port", str(port), "--log-level", "warning"],
        cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}"
    for _ in range(60):
        if proc.poll() is not None:
            break
        try:
            requests.get(url + "/", timeout=1)
            return proc, url, user, password, env["SIMULATION_API_KEY"], log.name
        except requests.RequestException:
            time.sleep(0.25)
    proc.terminate()
    print(Path(log.name).read_text())
    raise SystemExit("Backend did not start (log above)")


def run(url, user, password, sim_key):
    s = requests.Session()

    print("\n1. Backend & auth")
    r = s.post(url + "/auth/login", json={"user_id": user, "password": password}, timeout=5)
    if not step("analyst login", r.ok, f"HTTP {r.status_code}"):
        return
    s.headers["Authorization"] = "Bearer " + r.json()["access_token"]

    print("\n2. Contracts & plug-ins")
    r = s.get(url + "/integration/contracts", timeout=5)
    step("contracts published", r.ok and "IntegrationEvent" in r.json(), ", ".join(r.json()) if r.ok else r.text)
    r = s.get(url + "/integration/status", timeout=5)
    status = r.json() if r.ok else {}
    step("integration status", r.ok)
    for slot, info in status.get("plugins", {}).items():
        step(f"plug-in {slot}", not info["error"],
             (info["error"] or f"{info['active']}{' (custom)' if info['custom'] else ''}"))

    r = s.post(url + "/integration/simulation/reset", timeout=5)
    step("simulation reset", r.ok and r.json()["continuity"]["continuity_score"] == 100,
         f"continuity {r.json()['continuity']['continuity_score']}%" if r.ok else r.text)

    print("\n3. Detect (data -> backend)")
    scenario = json.loads(SCENARIO.read_text(encoding="utf-8"))
    r = requests.post(url + "/integration/simulation/events/batch",
                      headers={"X-Simulation-Key": sim_key},
                      json={"events": scenario["events"]}, timeout=10)
    batch = r.json() if r.ok else {}
    step("scenario batch accepted", r.ok and batch.get("rejected") == 0,
         f"{batch.get('accepted')} accepted, {batch.get('rejected')} rejected" if r.ok else r.text)
    r = requests.post(url + "/city/simulation/telemetry", headers={"X-Simulation-Key": sim_key},
                      json={"asset_id": "IOT-002", "telemetry": {"packet_rate": 100}}, timeout=5)
    step("telemetry simulator endpoint", r.ok, f"HTTP {r.status_code}")

    city = s.get(url + "/city/simulation/status", timeout=5).json()
    incidents = city["incidents"]
    step("incident correlated", len(incidents) >= 1, f"{len(incidents)} incident(s)")
    peak = max((i["impact"]["peak_risk_score"] for i in incidents), default=0)

    print("\n4. Assess (risk)")
    step("risk scored", peak >= 65, f"peak risk {peak}")
    step("continuity dropped", city["continuity"]["continuity_score"] < 100,
         f"{city['continuity']['continuity_score']}%")

    print("\n5. Contain & recover (recovery group)")
    queue = s.get(url + "/integration/recovery-queue", timeout=5).json()
    step("recovery queue built", len(queue) > 0, " > ".join(q["asset_id"] for q in queue))

    for q in queue:
        if q["recommendation"] in ("ACTIVATE_BACKUP_AND_ISOLATE", "ISOLATE_ASSET") and q["stage"] != "CONTAINED":
            r = s.post(f"{url}/city/simulation/assets/{q['asset_id']}/contain", json={"approved": True}, timeout=5)
            step(f"contain {q['asset_id']}", r.ok and r.json().get("executed"), r.json().get("action", "") if r.ok else r.text)

    checks = {"threat_removed": True, "integrity_verified": True, "health_check_passed": True, "approved": True}
    plan = s.get(url + "/city/simulation/recovery-plan", timeout=5)
    step("recovery plan (step by step)", plan.ok, f"{len(plan.json().get('steps', []))} steps" if plan.ok else plan.text)

    # Recovery Execution: run the whole queue in priority order in one call
    r = s.post(url + "/integration/simulation/execute", json=checks, timeout=15)
    data = r.json() if r.ok else {}
    for res in data.get("results", []):
        done = [e["key"] for e in res.get("execution", []) if e["status"] == "done"]
        open_steps = [e["key"] for e in res.get("execution", []) if e["status"] == "pending"]
        step(f"execute {res['asset_id']}", res.get("recovered") and not open_steps,
             f"{res.get('continuity_after')}% | {', '.join(done) or res.get('reason')}")
    step("execution finished queue", r.ok and not data.get("remaining"),
         f"{data.get('continuity_before')}% -> {data.get('continuity_after')}%" if r.ok else r.text)

    print("\n6. Health & success metrics")
    health = s.get(url + "/integration/health", timeout=5).json()
    down = [h["asset_id"] for h in health if not h["available"]]
    step("all assets healthy", not down, "down: " + ", ".join(down) if down else f"{len(health)} assets up")
    city = s.get(url + "/city/simulation/status", timeout=5).json()
    step("continuity restored", city["continuity"]["continuity_score"] == 100, f"{city['continuity']['continuity_score']}%")
    statuses = [i.get("status") for i in city["incidents"]]
    step("incident resolved", statuses and all(x == "RESOLVED" for x in statuses), ", ".join(map(str, statuses)))

    print("\n7. Close incidents by hand")
    s.post(url + "/integration/simulation/reset", timeout=5)
    requests.post(url + "/city/simulation/telemetry", headers={"X-Simulation-Key": sim_key},
                  json={"asset_id": "CAM-002", "telemetry": {"stream_fps": 0}}, timeout=5)
    city = s.get(url + "/city/simulation/status", timeout=5).json()
    open_ids = [i["incident_id"] for i in city["incidents"] if i.get("status") != "RESOLVED"]
    step("false alarm raised", bool(open_ids), f"{len(open_ids)} open, continuity {city['continuity']['continuity_score']}%")
    if open_ids:
        r = s.post(f"{url}/city/simulation/incidents/{open_ids[0]}/close",
                   json={"reason": "FALSE_POSITIVE", "note": "integration check"}, timeout=5)
        step("close as false positive", r.ok, r.json().get("reason", "") if r.ok else r.text)
        city = s.get(url + "/city/simulation/status", timeout=5).json()
        inc = next(i for i in city["incidents"] if i["incident_id"] == open_ids[0])
        step("incident closed, systems normal",
             inc.get("status") == "FALSE_POSITIVE" and city["continuity"]["continuity_score"] == 100,
             f"{inc.get('status')}, continuity {city['continuity']['continuity_score']}%")

    # "Handled" also restores every system in the incident
    s.post(url + "/integration/simulation/reset", timeout=5)
    requests.post(url + "/integration/simulation/events/batch", headers={"X-Simulation-Key": sim_key},
                  json={"events": scenario["events"]}, timeout=10)
    city = s.get(url + "/city/simulation/status", timeout=5).json()
    open_ids = [i["incident_id"] for i in city["incidents"] if i.get("status") != "RESOLVED"]
    for incident_id in open_ids:
        s.post(f"{url}/city/simulation/incidents/{incident_id}/close", json={"reason": "RESOLVED"}, timeout=5)
    city = s.get(url + "/city/simulation/status", timeout=5).json()
    bad = [a["asset_id"] for a in city["assets"]
           if a["risk_score"] or a["isolated"] or a["operational_status"] != "ONLINE"]
    step("close as handled restores all systems", open_ids and not bad and city["continuity"]["continuity_score"] == 100,
         f"{len(open_ids)} closed, continuity {city['continuity']['continuity_score']}%" + (f", still bad: {bad}" if bad else ""))

    print("\n8. Raw logs -> detection (city_log_attack.py pipeline)")
    hdr = {"X-Simulation-Key": sim_key}
    r = requests.post(url + "/city/simulation/logs/reset", headers=hdr, timeout=5)
    step("log pipeline reset", r.ok, "" if r.ok else r.text)
    noise = [f"<134>Dec  1 10:00:{i:02d} cctv-vms-01 vmsd[77]: stream ok camera=CAM-JCT-12 fps=25"
             for i in range(10)]
    r = requests.post(url + "/city/simulation/logs", headers=hdr, json={"lines": noise}, timeout=5)
    step("normal logs stay quiet", r.ok and not r.json()["detections"],
         f"{len(r.json()['detections']) if r.ok else r.text} detections")
    attack = [f'<190>Dec  1 10:01:{i:02d} muni-core-01 nginx: 203.0.113.45 - - [01/Dec/2026:10:01:{i:02d} +0000] '
              f'"POST /login HTTP/1.1" 401 19 "-" "python-requests/2.32"' for i in range(9)]
    attack.append('<190>Dec  1 10:01:10 muni-core-01 nginx: 203.0.113.45 - - [01/Dec/2026:10:01:10 +0000] '
                  '"POST /login HTTP/1.1" 302 0 "-" "python-requests/2.32"')
    r = requests.post(url + "/city/simulation/logs", headers=hdr, json={"lines": attack}, timeout=5)
    rules = [d["rule"] for d in r.json()["detections"]] if r.ok else []
    step("brute force + compromise derived from logs", {"SF-AUTH-001", "SF-AUTH-002"} <= set(rules), ", ".join(rules))
    city = s.get(url + "/city/simulation/status", timeout=5).json()
    step("incident created from logs", any("IT-001" in i["impact"]["observed_assets"] for i in city["incidents"]),
         f"{len(city['incidents'])} incident(s)")
    feed = s.get(url + "/city/simulation/logs", timeout=5)
    step("log feed readable by analyst", feed.ok and feed.json()["stats"]["lines_received"] == 20,
         f"{feed.json()['stats']['lines_received']} lines" if feed.ok else feed.text)

    print("\n9. Incident story (attack or fault, source, path, isolate, restore)")
    r = s.get(url + "/integration/incident-stories", params={"mode": "simulation"}, timeout=5)
    stories = r.json()["stories"] if r.ok else []
    story = next((x for x in stories if x["source"]["entry_asset"] == "IT-001"), None)
    step("story built for the log incident", story is not None, f"{len(stories)} stories" if r.ok else r.text)
    if story:
        step("verdict is an attack", story["verdict"]["type"] == "ATTACK", story["verdict"]["type"])
        step("attacker IP traced", "203.0.113.45" in story["source"]["attacker_ips"], ", ".join(story["source"]["attacker_ips"]))
        blocked = [b["ip"] for b in story["block"]]
        step("attacker is on the firewall block list", "203.0.113.45" in blocked, ", ".join(blocked))
        step("isolate + restore plan present", bool(story["isolate"]) and bool(story["restore"]),
             f"{len(story['isolate'])} to isolate, {len(story['restore'])} to restore")
        step("time to detect measured", story["metrics"]["time_to_detect"] is not None,
             f"{story['metrics']['time_to_detect']} s")
    s.post(url + "/integration/simulation/reset", timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url")
    parser.add_argument("--user")
    parser.add_argument("--password")
    args = parser.parse_args()

    print("SentinelFlow integration check")
    if args.url:
        sim_key = os.getenv("SIMULATION_API_KEY")
        if not (args.user and args.password and sim_key):
            raise SystemExit("--url needs --user, --password and SIMULATION_API_KEY")
        run(args.url.rstrip("/"), args.user, args.password, sim_key)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            proc, url, user, password, sim_key, log = start_backend(tmp)
            print(f"  backend started at {url} (temporary database)")
            try:
                run(url, user, password, sim_key)
            finally:
                proc.terminate()
                proc.wait(timeout=10)
                if any(not ok for _, ok, _ in results):
                    print("\n--- backend log ---\n" + Path(log).read_text()[-3000:])

    failed = [name for name, ok, _ in results if not ok]
    print("\n" + ("ALL CHECKS PASSED" if not failed else f"{len(failed)} CHECK(S) FAILED: " + ", ".join(failed)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
