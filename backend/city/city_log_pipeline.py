"""
Raw log ingestion for the (simulated) smart city.

Devices ship raw log lines (RFC 3164 syslog, the way rsyslog / Filebeat /
nginx syslog output send them). Nothing in a line says "this is an attack":
this module parses each line, keeps sliding-window state per source, and
only when a detection rule matches does it create a CityEvent and hand it
to the normal city engine (detection -> correlation -> impact -> response).

    raw line -> parse (syslog header + program parser) -> observation
             -> detection rules (stateful, time windows) -> CityEvent
             -> EnhancedCityEngine.process_event()

The asset inventory below maps hostnames and IP addresses of the simulated
city network to the asset ids in CityRegistry.
"""

import re
from collections import defaultdict, deque
from datetime import datetime, timezone
from threading import RLock
from time import perf_counter

from backend.city.city_event import CityEvent


# ----------------------------------------------------------------------
# Inventory of the simulated city network
# ----------------------------------------------------------------------

HOSTS = {
    "muni-core-01": "IT-001",
    "trf-center-01": "TRF-001",
    "jct-ctrl-12": "TRF-002",
    "cctv-vms-01": "CAM-001",
    "cam-jct-12": "CAM-002",
    "iot-gw-01": "IOT-001",
    "env-sensor-07": "IOT-002",
    "scada-wtr-01": "WTR-001",
    "sub-west-03": "PWR-001",
}

IPS = {
    "10.20.0.10": "IT-001",
    "10.30.0.10": "TRF-001",
    "10.30.1.12": "TRF-002",
    "10.40.0.10": "CAM-001",
    "10.40.1.12": "CAM-002",
    "10.50.0.10": "IOT-001",
    "10.50.1.7": "IOT-002",
    "10.60.0.10": "WTR-001",
    "10.70.0.10": "PWR-001",
}

# Field devices: cameras, sensors and signal controllers never start
# connections to servers or admin services.
FIELD_DEVICES = {"10.40.1.12", "10.50.1.7", "10.30.1.12"}

# Camera names used by the video management system
CAMERA_ASSETS = {"CAM-JCT-12": "CAM-002"}

# Hosts that are allowed to administer other systems
JUMP_HOSTS = {"10.20.0.5"}           # IT admin jump host
TRAFFIC_MANAGERS = {"10.30.0.10", "10.30.0.20"}  # ATMS servers (NTCIP SET)
VMS_OPERATORS = {"10.40.0.20"}       # CCTV operator console
MODBUS_MASTERS = {"10.60.0.20"}      # water HMI
POWER_MASTERS = {"10.70.0.20"}       # power SCADA master (IEC 60870-5-104)
BACKUP_SERVERS = {"10.20.0.30"}
# Vendor update / CDN hosts the city servers are allowed to reach
ALLOWED_EGRESS = {"151.101.2.132", "140.82.112.4", "13.107.4.50", "91.189.91.82"}

ADMIN_PORTS = {22, 23, 161, 445, 502, 554, 3389, 5900, 8080}

SYSLOG_RE = re.compile(
    r"^(?:<(?P<pri>\d{1,3})>)?"
    r"(?P<ts>[A-Z][a-z]{2}\s+\d{1,2}\s\d{2}:\d{2}:\d{2})\s"
    r"(?P<host>[\w.\-]+)\s"
    r"(?P<prog>[\w.\-/]+)(?:\[(?P<pid>\d+)\])?:\s"
    r"(?P<msg>.*)$"
)

IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")

KV_RE = re.compile(r"(\w+)=(\"[^\"]*\"|\S+)")

NGINX_RE = re.compile(
    r'^(?P<ip>[\d.]+) - (?P<user>\S+) \[(?P<time>[^\]]+)\] '
    r'"(?P<method>[A-Z]+) (?P<path>\S+) [^"]*" (?P<status>\d{3}) (?P<size>\d+|-)'
    r'(?: "(?P<ref>[^"]*)" "(?P<ua>[^"]*)")?'
)

SSH_FAIL_RE = re.compile(
    r"Failed (?:password|publickey) for (?:invalid user )?(?P<user>\S+) from (?P<ip>[\d.]+)"
)
SSH_OK_RE = re.compile(
    r"Accepted (?:password|publickey) for (?P<user>\S+) from (?P<ip>[\d.]+)"
)


def kv(msg):
    return {k: v.strip('"') for k, v in KV_RE.findall(msg)}


def now():
    return datetime.now(timezone.utc)


class CityLogPipeline:

    def __init__(self, engine, max_lines=400):

        self.engine = engine
        self.lock = RLock()
        self.max_lines = max_lines
        self.reset()

    # ------------------------------------------------------------------
    # state
    # ------------------------------------------------------------------

    def reset(self):

        with self.lock:
            self._engine_marker = id(self.engine.correlator)
            self.recent = deque(maxlen=self.max_lines)
            self.detections = deque(maxlen=200)
            self.stats = {
                "lines_received": 0,
                "lines_parsed": 0,
                "lines_unparsed": 0,
                "detections": 0,
                "by_host": defaultdict(int),
                "processing_seconds": 0.0,
            }
            # (time, lines) per ingested batch, for lines/second
            self.batches = deque(maxlen=5000)
            # sliding windows: key -> deque[timestamps or tuples]
            self.windows = defaultdict(deque)
            # rule cooldowns: (rule, asset, src) -> last fire time
            self.fired = {}
            # remembered facts (e.g. "this IP brute forced before")
            self.facts = defaultdict(dict)
            # first time each IP address appeared in any log line
            # (used to measure time to detect from the first malicious line)
            self.first_seen_ip = {}

    def _check_engine_reset(self):
        # /integration/simulation/reset re-initialises the engine in place
        if id(self.engine.correlator) != self._engine_marker:
            self.reset()

    def _window(self, key, seconds, value=None, t=None):
        t = t or now()
        dq = self.windows[key]
        dq.append((t, value))
        while dq and (t - dq[0][0]).total_seconds() > seconds:
            dq.popleft()
        return dq

    def _cooldown(self, rule, asset_id, src, seconds):
        key = (rule, asset_id, src)
        last = self.fired.get(key)
        t = now()
        if last and (t - last).total_seconds() < seconds:
            return False
        self.fired[key] = t
        return True

    # ------------------------------------------------------------------
    # ingest
    # ------------------------------------------------------------------

    def ingest(self, lines):

        with self.lock:

            self._check_engine_reset()

            started = perf_counter()
            triggered = []

            for raw in lines:

                raw = (raw or "").rstrip("\r\n")
                if not raw:
                    continue

                self.stats["lines_received"] += 1

                seen_at = now().isoformat()
                for ip in IP_RE.findall(raw):
                    self.first_seen_ip.setdefault(ip, seen_at)

                record = self.parse(raw)

                entry = {
                    "received_at": now().isoformat(),
                    "raw": raw[:600],
                    "host": record["host"] if record else None,
                    "asset_id": record["asset_id"] if record else None,
                    "program": record["prog"] if record else None,
                    "detections": [],
                }

                if record is None:
                    self.stats["lines_unparsed"] += 1
                    self.recent.append(entry)
                    continue

                self.stats["lines_parsed"] += 1
                self.stats["by_host"][record["host"]] += 1

                for hit in self.detect(record):

                    result = self._raise_event(hit, raw)

                    if result is None:
                        continue

                    entry["detections"].append(result["rule"])
                    triggered.append(result)

                self.recent.append(entry)

            self.stats["processing_seconds"] += perf_counter() - started
            self.batches.append((now(), len(lines)))

            return {
                "accepted": len(lines),
                "detections": triggered,
                "stats": self.summary()["stats"],
            }

    def parse(self, raw):

        m = SYSLOG_RE.match(raw)
        if not m:
            return None

        host = m.group("host").lower()
        record = {
            "host": host,
            "asset_id": HOSTS.get(host),
            "prog": m.group("prog").lower(),
            "msg": m.group("msg"),
        }
        record["kv"] = kv(record["msg"])
        return record

    def _raise_event(self, hit, raw):

        asset_id = hit["asset_id"]

        if asset_id is None or self.engine.registry.get_asset(asset_id) is None:
            return None

        details = (
            f"[{hit['rule']}] {hit['title']}"
            + (f" | MITRE {hit['mitre']}" if hit.get("mitre") else "")
            + f" | evidence: {hit.get('evidence') or raw[:300]}"
        )

        event = CityEvent(
            asset_id=asset_id,
            event_type=hit["event_type"],
            source_ip=hit.get("src"),
            destination_ip=hit.get("dst"),
            details=details,
            telemetry=hit.get("telemetry") or {},
        )

        try:
            result = self.engine.process_event(event)
        except ValueError:
            return None

        ev = result["event"]

        detection = {
            "rule": hit["rule"],
            "title": hit["title"],
            "mitre": hit.get("mitre"),
            "asset_id": asset_id,
            "event_type": ev["event_type"],
            "source_ip": ev["source_ip"],
            "risk_score": ev["risk_score"],
            "risk_level": ev["risk_level"],
            "incident_id": ev["incident_id"],
            "recommendation": result.get("recommendation"),
            "evidence": hit.get("evidence") or raw[:300],
            "timestamp": ev["timestamp"],
        }

        self.stats["detections"] += 1
        self.detections.append(detection)
        return detection

    # ------------------------------------------------------------------
    # detection rules
    # ------------------------------------------------------------------

    def detect(self, r):

        prog = r["prog"]
        hits = []

        if prog == "sshd":
            hits += self._rule_ssh(r)
        elif prog == "nginx":
            hits += self._rule_web(r)
        elif prog in ("kernel", "fw"):
            hits += self._rule_firewall(r)
        elif prog in ("audit", "auditd", "bash"):
            hits += self._rule_audit(r)
        elif prog in ("tscd", "ntcip"):
            hits += self._rule_traffic(r)
        elif prog in ("vmsd", "onvif"):
            hits += self._rule_vms(r)
        elif prog in ("modbusd", "scada-hmi", "plc"):
            hits += self._rule_scada(r)
        elif prog in ("mosquitto", "sensord"):
            hits += self._rule_iot(r)
        elif prog in ("iec104", "rtu"):
            hits += self._rule_power(r)
        elif prog in ("httpd", "boa", "lighttpd"):
            hits += self._rule_camera_web(r)

        hits += self._rule_mains_loss(r)

        return hits

    # --- authentication ------------------------------------------------

    def _bruteforce(self, asset_id, ip, user, evidence, kind):

        dq = self._window(("authfail", asset_id, ip), 60, user)
        total = self._window(("authfail_any", ip), 300)
        self.facts["bruteforcer"][ip] = len(total)

        if len(dq) >= 8 and self._cooldown("SF-AUTH-001", asset_id, ip, 90):
            users = sorted({v for _, v in dq if v})
            return [{
                "rule": "SF-AUTH-001",
                "title": f"{kind} brute force: {len(dq)} failed logins in 60s from {ip}"
                         + (f" (users: {', '.join(users[:5])})" if users else ""),
                "mitre": "T1110 Brute Force",
                "asset_id": asset_id,
                "event_type": "UNUSUAL_CONNECTION",
                "src": ip,
                "telemetry": {"failed_connections": float(len(dq))},
                "evidence": evidence,
            }]
        return []

    def _login_success(self, asset_id, ip, user, evidence, kind):

        hits = []

        if self.facts["bruteforcer"].get(ip, 0) >= 5:
            if self._cooldown("SF-AUTH-002", asset_id, ip, 300):
                hits.append({
                    "rule": "SF-AUTH-002",
                    "title": f"{kind} login as '{user}' succeeded from {ip} "
                             f"right after {self.facts['bruteforcer'][ip]} failures "
                             f"(valid account compromised)",
                    "mitre": "T1078 Valid Accounts",
                    "asset_id": asset_id,
                    "event_type": "UNAUTHORIZED_ACCESS",
                    "src": ip,
                    "evidence": evidence,
                })

        src_asset = IPS.get(ip)

        if (
            src_asset and src_asset != asset_id
            and ip not in JUMP_HOSTS
            and self._cooldown("SF-LAT-002", asset_id, ip, 300)
        ):
            hits.append({
                "rule": "SF-LAT-002",
                "title": f"Lateral movement: '{user}' logged into {asset_id} from "
                         f"{src_asset} ({ip}), not an authorised admin jump host",
                "mitre": "T1021.004 Remote Services: SSH",
                "asset_id": asset_id,
                "event_type": "UNAUTHORIZED_ACCESS",
                "src": ip,
                "evidence": evidence,
            })

        return hits

    def _rule_ssh(self, r):

        msg = r["msg"]
        m = SSH_FAIL_RE.search(msg)
        if m:
            return self._bruteforce(r["asset_id"], m["ip"], m["user"], msg, "SSH")
        m = SSH_OK_RE.search(msg)
        if m:
            return self._login_success(r["asset_id"], m["ip"], m["user"], msg, "SSH")
        return []

    # --- web portal ----------------------------------------------------

    def _rule_web(self, r):

        m = NGINX_RE.match(r["msg"])
        if not m:
            return []

        ip, method, path, status = m["ip"], m["method"], m["path"], int(m["status"])
        asset_id = r["asset_id"]
        msg = r["msg"]
        ua = (m["ua"] or "").lower()
        hits = []

        if status == 404:
            dq = self._window(("web404", asset_id, ip), 30)
            if len(dq) >= 15 and self._cooldown("SF-WEB-001", asset_id, ip, 120):
                hits.append({
                    "rule": "SF-WEB-001",
                    "title": f"Web content discovery: {len(dq)} x 404 in 30s from {ip}"
                             + (f" ({ua.split('/')[0]})" if ua else ""),
                    "mitre": "T1595.003 Wordlist Scanning",
                    "asset_id": asset_id,
                    "event_type": "UNUSUAL_CONNECTION",
                    "src": ip,
                    "telemetry": {"packet_rate": 1200.0},
                    "evidence": msg,
                })

        if path.startswith("/login") and method == "POST":
            if status in (401, 403):
                hits += self._bruteforce(asset_id, ip, None, msg, "Portal")
            elif status in (200, 302):
                hits += self._login_success(asset_id, ip, "portal-user", msg, "Portal")

        low = path.lower()

        if method in ("POST", "PUT") and "upload" in low and status in (200, 201):
            self.facts["uploader"][ip] = True

        if (
            re.search(r"\.(php|jsp|aspx)\?(cmd|exec|c)=", low)
            or ("/uploads/" in low and re.search(r"\.(php|jsp|aspx)", low))
        ) and status == 200:
            if self._cooldown("SF-WEB-002", asset_id, ip, 120):
                hits.append({
                    "rule": "SF-WEB-002",
                    "title": f"Web shell executed on portal: {method} {path[:80]} from {ip}",
                    "mitre": "T1505.003 Web Shell",
                    "asset_id": asset_id,
                    "event_type": "MALICIOUS_ACTIVITY",
                    "src": ip,
                    "evidence": msg,
                })

        return hits

    # --- firewall ------------------------------------------------------

    def _rule_firewall(self, r):

        f = r["kv"]
        src, dst = f.get("SRC"), f.get("DST")
        if not src or not dst:
            return []

        try:
            dpt = int(f.get("DPT", "0"))
        except ValueError:
            dpt = 0

        action = (f.get("ACTION") or "").upper()
        hits = []
        src_asset = IPS.get(src)

        # internal host sweeping admin ports of many systems
        if src_asset and dpt in ADMIN_PORTS and src not in JUMP_HOSTS:
            dq = self._window(("sweep", src), 60, (dst, dpt))
            targets = {v for _, v in dq}
            ports = {p for _, p in targets}
            hosts_hit = {d for d, _ in targets}
            if len(targets) >= 8 and len(ports) >= 3 and len(hosts_hit) >= 3 and self._cooldown("SF-LAT-001", src_asset, src, 120):
                hosts = sorted({d for d, _ in targets})
                hits.append({
                    "rule": "SF-LAT-001",
                    "title": f"Internal network scan from {src_asset} ({src}): "
                             f"{len(targets)} admin services on {len(hosts)} hosts in 60s",
                    "mitre": "T1046 Network Service Discovery",
                    "asset_id": src_asset,
                    "event_type": "UNUSUAL_CONNECTION",
                    "src": src,
                    "telemetry": {"failed_connections": float(
                        sum(1 for _, v in dq if v)), "packet_rate": 1500.0},
                    "evidence": r["msg"],
                })

        # field device (camera, sensor, controller) opening an admin
        # session to another system: breaks network segmentation
        if src in FIELD_DEVICES and dpt in ADMIN_PORTS and dst in IPS and action == "ACCEPT":
            if self._cooldown("SF-LAT-003", src_asset, src, 120):
                hits.append({
                    "rule": "SF-LAT-003",
                    "title": f"Field device {src_asset} ({src}) opened a connection to "
                             f"{IPS[dst]} ({dst}) port {dpt}: cameras never do this",
                    "mitre": "T1021 Remote Services",
                    "asset_id": src_asset,
                    "event_type": "UNUSUAL_CONNECTION",
                    "src": src,
                    "dst": dst,
                    "evidence": r["msg"],
                })

        # regular outbound connections to one external host (C2 beacon)
        if (
            src_asset and action == "ACCEPT"
            and not dst.startswith(("10.", "192.168.", "172.16."))
            and src not in BACKUP_SERVERS
            and dst not in ALLOWED_EGRESS
        ):
            dq = self._window(("beacon", src, dst), 240)
            times = [t for t, _ in dq]
            if len(times) >= 4:
                gaps = [(b - a).total_seconds() for a, b in zip(times, times[1:])]
                avg = sum(gaps) / len(gaps)
                jitter = max(abs(g - avg) for g in gaps)
                if avg > 0 and jitter <= max(1.5, avg * 0.35):
                    if self._cooldown("SF-C2-001", src_asset, src, 45):
                        hits.append({
                            "rule": "SF-C2-001",
                            "title": f"C2 beaconing: {src_asset} ({src}) -> {dst}:{dpt} "
                                     f"every ~{avg:.0f}s ({len(times)} connections)",
                            "mitre": "T1071 Application Layer Protocol",
                            "asset_id": src_asset,
                            "event_type": "MALICIOUS_ACTIVITY",
                            "src": src,
                            "dst": dst,
                            "evidence": r["msg"],
                        })

        return hits

    # --- host audit ----------------------------------------------------

    def _rule_audit(self, r):

        f = r["kv"]
        msg = r["msg"]
        exe = (f.get("exe") or f.get("comm") or "").lower()
        user = f.get("uid") or f.get("user") or ""
        cmd = f.get("cmd") or f.get("proctitle") or ""

        suspicious_parent = user in ("www-data", "nginx", "33")
        suspicious_cmd = re.search(
            r"(wget|curl)\s+http|/dev/tcp/|nc\s+-e|base64\s+-d|chmod\s+\+x\s+/tmp|useradd|crontab",
            cmd + " " + exe,
        )

        ot_tool = re.search(r"\b(snmpset|mbpoll|modbus-cli|iec104-client|dnp3cmd)\b", cmd + " " + exe)
        if ot_tool and r["asset_id"] and r["asset_id"].startswith("IT-"):
            host_ip = next((ip for ip, a in IPS.items() if a == r["asset_id"]), None)
            if self._cooldown("SF-HOST-002", r["asset_id"], ot_tool.group(1), 60):
                return [{
                    "rule": "SF-HOST-002",
                    "title": f"Industrial control tool '{ot_tool.group(1)}' run on the municipal "
                             f"server by '{user}' (servers never control city equipment)",
                    "mitre": "ICS T0807 Command-Line Interface",
                    "asset_id": r["asset_id"],
                    "event_type": "MALICIOUS_ACTIVITY",
                    "src": host_ip,
                    "evidence": msg,
                }]

        if suspicious_parent and suspicious_cmd:
            if self._cooldown("SF-HOST-001", r["asset_id"], user, 60):
                return [{
                    "rule": "SF-HOST-001",
                    "title": f"Web server user '{user}' ran a dropper/persistence command",
                    "mitre": "T1059.004 Unix Shell",
                    "asset_id": r["asset_id"],
                    "event_type": "MALICIOUS_ACTIVITY",
                    "src": f.get("addr"),
                    "evidence": msg,
                }]
        return []

    # --- traffic signals (NTCIP 1202) ----------------------------------

    def _rule_traffic(self, r):

        f = r["kv"]
        msg = r["msg"]
        hits = []

        if re.search(r"\bSET\b", msg) and f.get("src"):
            src = f["src"]
            if src not in TRAFFIC_MANAGERS or f.get("community") in ("public", "private"):
                if self._cooldown("SF-TRF-001", r["asset_id"], src, 120):
                    hits.append({
                        "rule": "SF-TRF-001",
                        "title": f"Unauthorised NTCIP SET on signal controller from {src} "
                                 f"(oid {f.get('oid', '?')}, community '{f.get('community', '?')}')",
                        "mitre": "ICS T0855 Unauthorized Command Message",
                        "asset_id": r["asset_id"],
                        "event_type": "UNAUTHORIZED_ACCESS",
                        "src": src,
                        "evidence": msg,
                    })

        if "conflict" in msg.lower() and ("flash" in msg.lower() or "fault" in msg.lower()):
            if self._cooldown("SF-TRF-002", r["asset_id"], None, 120):
                hits.append({
                    "rule": "SF-TRF-002",
                    "title": "Conflict monitor tripped: conflicting greens, junction in flash mode",
                    "mitre": "ICS T0831 Manipulation of Control",
                    "asset_id": r["asset_id"],
                    "event_type": "INVALID_SIGNAL_STATE",
                    "evidence": msg,
                })

        return hits

    # --- CCTV video management -----------------------------------------

    def _rule_vms(self, r):

        f = r["kv"]
        msg = r["msg"]
        low = msg.lower()
        hits = []

        src = f.get("from") or f.get("src")

        if (
            ("setrecording" in low or "deleterecording" in low or "setvideoencoder" in low)
            and src and src not in VMS_OPERATORS
        ):
            if self._cooldown("SF-CAM-001", r["asset_id"], src, 120):
                hits.append({
                    "rule": "SF-CAM-001",
                    "title": f"CCTV configuration changed from non-operator host {src}: "
                             f"{f.get('action', 'config change')}",
                    "mitre": "ICS T0878 Alarm Suppression",
                    "asset_id": r["asset_id"],
                    "event_type": "MALICIOUS_ACTIVITY",
                    "src": src,
                    "evidence": msg,
                })

        if (
            "login" in low and "success" in low
            and src and src not in VMS_OPERATORS
        ):
            if self._cooldown("SF-CAM-003", r["asset_id"], src, 300):
                hits.append({
                    "rule": "SF-CAM-003",
                    "title": f"VMS admin login from {src}, which is not a CCTV operator console",
                    "mitre": "T1078 Valid Accounts",
                    "asset_id": r["asset_id"],
                    "event_type": "UNAUTHORIZED_ACCESS",
                    "src": src,
                    "evidence": msg,
                })

        cam_asset = CAMERA_ASSETS.get(f.get("camera", ""))
        if cam_asset and ("stream lost" in low or "no video" in low):
            if self._cooldown("SF-CAM-005", cam_asset, None, 120):
                hits.append({
                    "rule": "SF-CAM-005",
                    "title": f"Camera {f.get('camera')} went dark ({f.get('reason', 'no video')})",
                    "mitre": "ICS T0815 Denial of View",
                    "asset_id": cam_asset,
                    "event_type": "VIDEO_STREAM_LOST",
                    "evidence": msg,
                })

        if "stream lost" in low or "rtsp session closed" in low:
            dq = self._window(("streamlost", r["asset_id"]), 30, f.get("camera"))
            cams = {v for _, v in dq if v}
            if len(cams) >= 3 and self._cooldown("SF-CAM-002", r["asset_id"], None, 120):
                hits.append({
                    "rule": "SF-CAM-002",
                    "title": f"{len(cams)} camera streams dropped within 30s "
                             f"({', '.join(sorted(cams)[:6])})",
                    "mitre": "ICS T0815 Denial of View",
                    "asset_id": r["asset_id"],
                    "event_type": "VIDEO_STREAM_LOST",
                    "evidence": msg,
                })

        return hits

    # --- water SCADA (Modbus/TCP) --------------------------------------

    def _rule_scada(self, r):

        f = r["kv"]
        msg = r["msg"]
        hits = []
        src = f.get("src")

        if f.get("fc") in ("05", "06", "15", "16") and src and src not in MODBUS_MASTERS:
            if self._cooldown("SF-ICS-001", r["asset_id"], src, 120):
                hits.append({
                    "rule": "SF-ICS-001",
                    "title": f"Modbus write (FC {f['fc']}) to PLC from unauthorised master {src} "
                             f"(register {f.get('addr', '?')} = {f.get('value', '?')})",
                    "mitre": "ICS T0836 Modify Parameter",
                    "asset_id": r["asset_id"],
                    "event_type": "MALICIOUS_ACTIVITY",
                    "src": src,
                    "evidence": msg,
                })

        if "setpoint" in msg.lower() and f.get("new") and f.get("max"):
            try:
                new, limit = float(f["new"]), float(f["max"])
            except ValueError:
                new, limit = 0, 1
            if new > limit and self._cooldown("SF-ICS-002", r["asset_id"], None, 120):
                hits.append({
                    "rule": "SF-ICS-002",
                    "title": f"Process value out of safe range: {f.get('tag', 'setpoint')} "
                             f"= {new} (safe max {limit})",
                    "mitre": "ICS T0832 Manipulation of View",
                    "asset_id": r["asset_id"],
                    "event_type": "TELEMETRY_ANOMALY",
                    "telemetry": {"sensor_deviation": round((new - limit) / limit * 100, 1)},
                    "evidence": msg,
                })

        if "watchdog" in msg.lower() and "unreachable" in msg.lower():
            if self._cooldown("SF-ICS-003", r["asset_id"], None, 120):
                hits.append({
                    "rule": "SF-ICS-003",
                    "title": "HMI lost connection to PLC (watchdog), water control unavailable",
                    "asset_id": r["asset_id"],
                    "event_type": "SERVICE_TIMEOUT",
                    "evidence": msg,
                })

        return hits

    # --- IoT (MQTT broker and sensors) ---------------------------------

    def _rule_iot(self, r):

        msg = r["msg"]
        low = msg.lower()
        hits = []

        # sensor stops reporting: broker keepalive timeouts or local read errors
        m = re.search(r"client (\S+) has exceeded timeout", low)
        device = None
        if m:
            device = m.group(1).rstrip(",")
        elif r["prog"] == "sensord" and ("read timeout" in low or "i2c" in low):
            device = r["host"]

        if device:
            asset_id = HOSTS.get(device, r["asset_id"])
            dq = self._window(("iotdown", asset_id), 120)
            if len(dq) >= 2 and self._cooldown("SF-IOT-001", asset_id, None, 180):
                hits.append({
                    "rule": "SF-IOT-001",
                    "title": f"Sensor {device} stopped reporting ({len(dq)} timeouts in 2 min)",
                    "asset_id": asset_id,
                    "event_type": "SERVICE_TIMEOUT",
                    "evidence": msg,
                })

        m = re.search(r"client (\S+) .*not authori[sz]ed", low)
        if m and r["asset_id"]:
            ip = (re.search(r"from ([\d.]+)", low) or [None, None])[1]
            if self._cooldown("SF-IOT-002", r["asset_id"], ip, 120):
                hits.append({
                    "rule": "SF-IOT-002",
                    "title": f"MQTT client {m.group(1)} denied publishing to a control topic",
                    "mitre": "T1557",
                    "asset_id": r["asset_id"],
                    "event_type": "UNAUTHORIZED_ACCESS",
                    "src": ip,
                    "evidence": msg,
                })

        return hits

    # --- power substation (IEC 60870-5-104 RTU) ------------------------

    def _rule_power(self, r):

        f = r["kv"]
        msg = r["msg"]
        low = msg.lower()
        hits = []
        src = f.get("src")

        if f.get("type", "").startswith(("C_SC", "C_DC")) and src and src not in POWER_MASTERS:
            if self._cooldown("SF-PWR-001", r["asset_id"], src, 120):
                hits.append({
                    "rule": "SF-PWR-001",
                    "title": f"Breaker command {f.get('type')} '{f.get('value', '?')}' to "
                             f"{f.get('object', 'breaker')} from {src}, not the power SCADA master",
                    "mitre": "ICS T0855 Unauthorized Command Message",
                    "asset_id": r["asset_id"],
                    "event_type": "MALICIOUS_ACTIVITY",
                    "src": src,
                    "evidence": msg,
                })

        if "de-energized" in low or "de-energised" in low:
            if self._cooldown("SF-PWR-002", r["asset_id"], None, 120):
                hits.append({
                    "rule": "SF-PWR-002",
                    "title": f"Substation feeder {f.get('feeder', '')} de-energized: "
                             f"neighbourhood without power",
                    "mitre": "ICS T0813 Denial of Control",
                    "asset_id": r["asset_id"],
                    "event_type": "SERVICE_TIMEOUT",
                    "telemetry": {"service_available": 0.0},
                    "evidence": msg,
                })

        return hits

    # --- field camera web interface ------------------------------------

    def _rule_camera_web(self, r):

        f = r["kv"]
        msg = r["msg"]
        src = f.get("src")
        if not src or not r["asset_id"]:
            return []

        result = f.get("result", "")
        if result == "fail":
            self._window(("camfail", r["asset_id"], src), 120)
            return []

        if result == "ok" and src not in IPS and not src.startswith("10."):
            fails = len(self.windows.get(("camfail", r["asset_id"], src), ()))
            if self._cooldown("SF-CAM-004", r["asset_id"], src, 300):
                return [{
                    "rule": "SF-CAM-004",
                    "title": f"Admin login as '{f.get('user', '?')}' to field camera from internet "
                             f"address {src}" + (f" after {fails} failed tries" if fails else ""),
                    "mitre": "T1078.001 Default Accounts",
                    "asset_id": r["asset_id"],
                    "event_type": "UNAUTHORIZED_ACCESS",
                    "src": src,
                    "evidence": msg,
                }]
        return []

    # --- any device: mains power lost ----------------------------------

    def _rule_mains_loss(self, r):

        low = r["msg"].lower()
        if r["asset_id"] and ("mains power lost" in low or "ups battery exhausted" in low):
            if self._cooldown("SF-PWR-003", r["asset_id"], None, 120):
                return [{
                    "rule": "SF-PWR-003",
                    "title": f"{r['host']} lost mains power and shut down",
                    "asset_id": r["asset_id"],
                    "event_type": "SERVICE_TIMEOUT",
                    "evidence": r["msg"],
                }]
        return []

    # ------------------------------------------------------------------
    # read side
    # ------------------------------------------------------------------

    def throughput(self):
        """Volume and speed of the log pipeline (for the macro view)."""
        with self.lock:
            self._check_engine_reset()
            t = now()
            last_minute = sum(n for at, n in self.batches if (t - at).total_seconds() <= 60)
            busy = self.stats["processing_seconds"]
            return {
                "lines_received": self.stats["lines_received"],
                "detections": self.stats["detections"],
                "lines_per_second_now": round(last_minute / 60, 1),
                "capacity_lines_per_second": round(self.stats["lines_received"] / busy) if busy > 0 else None,
                "hosts": len(self.stats["by_host"]),
            }

    def summary(self, limit=150):

        with self.lock:
            self._check_engine_reset()
            stats = dict(self.stats)
            stats["by_host"] = dict(self.stats["by_host"])
            return {
                "stats": stats,
                "recent_lines": list(self.recent)[-limit:],
                "detections": list(self.detections),
                "inventory": {"hosts": HOSTS, "ips": IPS},
            }
