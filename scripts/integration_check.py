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
    # one account per role, for the role / permission checks
    for extra, role in (("it_operator", "OPERATOR"), ("it_field", "FIELD_TECH"), ("it_manager", "MANAGER"),
                        ("it_admin", "SYSTEM_ADMIN")):
        create_user += f"db.create_user({extra!r}, AuthManager().hash_password({password!r}), {role!r})\n"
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


def run(url, user, password, sim_key, role_password=None):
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

    r = s.get(url + "/integration/results", timeout=10)
    res = r.json() if r.ok else {}
    dt = res.get("downtime", {})
    step("results: service downtime measured", r.ok and dt.get("systems") and dt.get("resident_minutes", 0) > 0,
         f"{len(dt.get('systems', []))} systems, {dt.get('resident_minutes')} resident-minutes, lowest continuity {dt.get('lowest_continuity')}%"
         if r.ok else r.text)
    model = (res.get("accuracy") or {}).get("model") or {}
    step("results: model accuracy shown", bool(model.get("accuracy")), f"accuracy {model.get('accuracy')}")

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

    if role_password:
        run_roles_and_gate(url, s, role_password, sim_key)


def login_as(url, user, password):
    session = requests.Session()
    r = session.post(url + "/auth/login", json={"user_id": user, "password": password}, timeout=5)
    if r.ok:
        session.headers["Authorization"] = "Bearer " + r.json()["access_token"]
    return session, r


def run_roles_and_gate(url, s, password, sim_key):
    sim = {"X-Simulation-Key": sim_key}

    print("\n10. Roles: each user type has its own account and permissions")
    op, r = login_as(url, "it_operator", password)
    step("operator login", r.ok and r.json().get("role") == "OPERATOR", r.json().get("role_label", r.text) if r.ok else r.text)
    field, r = login_as(url, "it_field", password)
    step("field technician login", r.ok and r.json().get("role") == "FIELD_TECH", r.json().get("role_label", "") if r.ok else r.text)
    mgr, r = login_as(url, "it_manager", password)
    step("city manager login", r.ok and r.json().get("role") == "MANAGER", r.json().get("role_label", "") if r.ok else r.text)
    step("operator sees the city", op.get(url + "/city/simulation/status", timeout=5).ok)
    r = op.post(url + "/city/simulation/assets/IT-001/contain", json={"approved": True}, timeout=5)
    step("operator cannot isolate (403)", r.status_code == 403, f"HTTP {r.status_code}")
    r = field.get(url + "/city/simulation/status", timeout=5)
    step("field technician cannot open the SOC dashboard (403)", r.status_code == 403, f"HTTP {r.status_code}")
    step("field technician sees field tasks", field.get(url + "/integration/tasks", timeout=5).ok)
    step("city manager sees the macro view", mgr.get(url + "/integration/city-overview", timeout=5).ok)
    r = mgr.post(url + "/integration/maintenance", json={"asset_id": "CAM-002", "minutes": 5}, timeout=5)
    step("city manager is read-only (403)", r.status_code == 403, f"HTTP {r.status_code}")

    print("\n11. False-alarm gate: verify before acting")

    def incident_on(asset_id):
        city = s.get(url + "/city/simulation/status", timeout=5).json()
        inc = next((i for i in city["incidents"] if asset_id in i["impact"]["observed_assets"]), None)
        ver = next((v for v in city["verifications"] if inc and v["incident_id"] == inc["incident_id"]), None)
        return inc, ver, city

    # a) camera goes dark during planned maintenance -> likely false alarm
    s.post(url + "/integration/simulation/reset", timeout=5)
    r = op.post(url + "/integration/maintenance", json={"asset_id": "CAM-002", "minutes": 60,
                                                         "note": "firmware upgrade by contractor"}, timeout=5)
    step("operator declares maintenance on CAM-002", r.ok, r.text[:80] if not r.ok else "")
    requests.post(url + "/integration/simulation/events/batch", headers=sim, json={"events": [
        {"asset_id": "CAM-002", "event_type": "VIDEO_STREAM_LOST", "details": "stream dropped"}]}, timeout=5)
    inc, ver, _ = incident_on("CAM-002")
    step("alarm during maintenance is a likely false alarm", ver and ver["status"] == "LIKELY_FALSE_POSITIVE",
         ver and f"{ver['status']}: {ver['why']}")
    r = s.post(url + "/city/simulation/assets/CAM-002/contain", json={"approved": True}, timeout=5)
    step("isolation blocked until verified (409)", r.status_code == 409, r.json().get("detail", "")[:90])
    tasks = field.get(url + "/integration/tasks", timeout=5).json()["tasks"]
    task = next((t for t in tasks if t["asset_id"] == "CAM-002" and t["kind"] == "VERIFY_ON_SITE"), None)
    step("field check task created for the technician", task is not None, task and task["title"])
    if task:
        step("technician acknowledges", field.post(f"{url}/integration/tasks/{task['task_id']}/ack", timeout=5).ok)
        r = field.post(f"{url}/integration/tasks/{task['task_id']}/complete",
                       json={"result": "ALL_CLEAR", "note": "camera rebooting for the upgrade"}, timeout=5)
        status = r.json()["verification"]["status"] if r.ok else r.text
        step("technician reports all clear -> still a false alarm", status == "LIKELY_FALSE_POSITIVE", status)
    r = s.post(f"{url}/city/simulation/incidents/{inc['incident_id']}/close",
               json={"reason": "FALSE_POSITIVE", "note": "maintenance"}, timeout=5)
    step("closed as false alarm without isolating anything", r.ok)

    # b) water plant anomaly with no other evidence -> field check confirms it -> act
    s.post(url + "/integration/simulation/reset", timeout=5)
    requests.post(url + "/integration/simulation/events/batch", headers=sim, json={"events": [
        {"asset_id": "WTR-001", "event_type": "INVALID_SIGNAL_STATE", "details": "chlorine setpoint out of range"},
        {"asset_id": "WTR-001", "event_type": "TELEMETRY_ANOMALY", "details": "pressure jump"}]}, timeout=5)
    inc, ver, _ = incident_on("WTR-001")
    step("weak evidence needs verification", ver and ver["status"] == "NEEDS_VERIFICATION",
         ver and f"{ver['status']} score {ver['score']}")
    tasks = field.get(url + "/integration/tasks", timeout=5).json()["tasks"]
    task = next((t for t in tasks if t["asset_id"] == "WTR-001" and t["kind"] == "VERIFY_ON_SITE"), None)
    step("technician gets step-by-step instructions", task is not None and len(task["steps"]) >= 2,
         task and task["steps"][0][:60])
    if task:
        r = field.post(f"{url}/integration/tasks/{task['task_id']}/complete",
                       json={"result": "ISSUE_FOUND", "note": "manual sample: chlorine 4.8 mg/l"}, timeout=5)
        status = r.json()["verification"]["status"] if r.ok else r.text
        step("field report confirms the incident", status == "CONFIRMED", status)
    r = s.post(url + "/city/simulation/assets/WTR-001/contain", json={"approved": True}, timeout=5)
    step("isolation allowed once confirmed", r.ok and r.json().get("executed"), r.json().get("action", r.text)[:60])

    # c) the commander can override the gate, with a recorded reason
    s.post(url + "/integration/simulation/reset", timeout=5)
    requests.post(url + "/integration/simulation/events/batch", headers=sim, json={"events": [
        {"asset_id": "IOT-001", "event_type": "INVALID_SIGNAL_STATE", "details": "odd config"}]}, timeout=5)
    r = op.post(url + "/integration/incidents/" + incident_on("IOT-001")[0]["incident_id"] + "/verify",
                json={"status": "CONFIRMED", "note": "matches threat intel"}, timeout=5)
    step("operator confirms an incident by hand", r.ok and r.json()["status"] == "CONFIRMED", r.text[:80] if not r.ok else "")
    s.post(url + "/integration/simulation/reset", timeout=5)
    requests.post(url + "/integration/simulation/events/batch", headers=sim, json={"events": [
        {"asset_id": "IOT-001", "event_type": "UNAUTHORIZED_ACCESS", "details": "admin login"}]}, timeout=5)
    r = s.post(url + "/city/simulation/assets/IOT-001/contain",
               json={"approved": True, "override_reason": "active ransomware campaign in the region"}, timeout=5)
    step("commander override is allowed and recorded", r.ok and r.json().get("gate_override"), r.text[:80] if not r.ok else "")

    print("\n12. Macro view")
    r = mgr.get(url + "/integration/city-overview", timeout=5)
    view = r.json() if r.ok else {}
    step("districts and sectors rolled up", len(view.get("districts", [])) >= 4 and len(view.get("sectors", [])) >= 5,
         f"{len(view.get('districts', []))} districts, {len(view.get('sectors', []))} sectors")
    step("residents affected estimated", "residents_affected" in view, f"{view.get('residents_affected')} of {view.get('residents_total')}")
    s.post(url + "/integration/simulation/reset", timeout=5)

    print("\n13. System admin and asset owners (PR #14)")
    admin, r = login_as(url, "it_admin", password)
    step("system admin login", r.ok and r.json().get("role") == "SYSTEM_ADMIN", r.json().get("role_label", "") if r.ok else r.text)
    step("system admin sees the city", admin.get(url + "/city/simulation/status", timeout=5).ok)
    step("SOC commander cannot manage users (403)", s.get(url + "/auth/admin/users", timeout=5).status_code == 403)
    for user_id, role in (("it_asset_op", "ASSET_OPERATOR"), ("it_asset_owner", "ASSET_OWNER")):
        r = admin.post(url + "/auth/admin/users", json={"user_id": user_id, "password": password, "role": role}, timeout=5)
        step(f"admin creates {role}", r.status_code == 201, r.text[:80] if r.status_code != 201 else "")
        r = admin.post(url + "/auth/admin/assignments", json={"user_id": user_id, "asset_id": "CAM-002"}, timeout=5)
        step(f"admin assigns CAM-002 to {role}", r.ok, r.text[:80] if not r.ok else "")
    asset_op, _ = login_as(url, "it_asset_op", password)
    owner, _ = login_as(url, "it_asset_owner", password)
    r = asset_op.get(url + "/city/my-assets", timeout=5)
    mine = [a["asset_id"] for a in r.json().get("assets", [])] if r.ok else []
    step("asset operator sees only their own system", mine == ["CAM-002"], ", ".join(mine))
    step("asset operator cannot open another system (403)", asset_op.get(url + "/city/my-assets/WTR-001", timeout=5).status_code == 403)
    step("asset operator cannot open the SOC dashboard (403)", asset_op.get(url + "/city/simulation/status", timeout=5).status_code == 403)
    requests.post(url + "/integration/simulation/events/batch", headers=sim, json={"events": [
        {"asset_id": "CAM-002", "event_type": "UNAUTHORIZED_ACCESS", "details": "admin login from unknown address"}]}, timeout=5)
    r = asset_op.get(url + "/city/my-assets/CAM-002?source=SIMULATION", timeout=5)
    detail = r.json() if r.ok else {}
    events = detail.get("events", [])
    step("events carry a cyber / operational classification", bool(events) and events[-1].get("classification") == "CYBER",
         events[-1].get("classification", "") if events else r.text[:80])
    incident_id = detail["incidents"][0]["incident_id"] if detail.get("incidents") else None
    r = asset_op.post(url + "/city/my-assets/CAM-002/assistance", json={
        "action_type": "COMMENT", "source": "SIMULATION", "incident_id": incident_id,
        "content": "Cabinet on pole 3 was found open"}, timeout=5)
    step("asset operator comments on the incident", r.ok, r.text[:80] if not r.ok else "")
    r = owner.post(url + "/city/my-assets/CAM-002/assistance", json={
        "action_type": "REPORT", "source": "SIMULATION", "content": "x"}, timeout=5)
    step("asset owner is read-only (403)", r.status_code == 403, f"HTTP {r.status_code}")
    r = op.get(url + "/city/assistance-inbox", timeout=5)
    step("SOC sees the operator's comment in the inbox", r.ok and any(x["asset_id"] == "CAM-002" for x in r.json()))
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
                run(url, user, password, sim_key, role_password=password)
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
