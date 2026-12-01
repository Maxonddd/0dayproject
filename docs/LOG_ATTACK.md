# Log-driven city attack (real logs, not ready-made alerts)

`simulator/city_log_attack.py` attacks the simulated city by producing **raw
logs** only. The backend is never told "this is an attack": it parses every
line and its own detection rules decide what is suspicious, then the city
correlation engine groups the detections into incidents.

```
city systems (raw syslog)  ->  forwarder  ->  POST /city/simulation/logs
   -> parser -> detection rules (time windows) -> CityEvent
   -> detection / correlation / impact / response (existing engines)
   -> dashboard (Recovery > Live Logs, Alerts, Open Incidents ...)
```

## What is real

* **Municipal Citizen Portal**: a small web server the script starts on
  `127.0.0.1:8090`. Citizens and the attacker send it real HTTP requests
  (wordlist scan, credential stuffing, web shell upload). The portal writes
  nginx-format access logs from the requests it actually received. It sits
  behind the city reverse proxy, so it logs the client from
  `X-Forwarded-For` (like nginx `real_ip`). The web shell is emulated:
  nothing is executed on your computer.
* **SOC console**: the attacker also tries to log in to SentinelFlow itself
  with wrong passwords (real requests to `/auth/login`), so the SOC Dashboard
  shows genuine `LOGIN_FAILED` events. Use `--no-soc-login` to skip.
* Traffic lights, cameras, the water PLC and IoT sensors cannot run on a
  laptop, so their logs are generated in their real formats (NTCIP, ONVIF/VMS,
  Modbus, MQTT, iptables, sshd, auditd).

Everything stays on `127.0.0.1`. Attacker addresses are documentation ranges
(203.0.113.x) and the city uses private 10.x addresses.

## Run it (Windows PowerShell)

1. Start the backend as usual (same 5 `$env:` variables, with
   `SIMULATION_ENABLED=true`) and the frontend.
2. In a second terminal:

```powershell
cd $HOME\dev\0dayproject
$env:SIMULATION_API_KEY="<same value as the backend>"
python simulator/city_log_attack.py
```

Menu:

| Option | What happens |
|---|---|
| 1 | Full attack, about 3.5 min at speed 1 (with normal city noise and one real fault) |
| 2 | **Domino**: the city falls in 5 steps, about 1.5 min (best for the presentation) |
| 3 | 60 s of normal city activity only: should produce **zero** detections |
| 4 | A genuine fault only (sensor battery dies), not an attack |

Without the menu:

```powershell
python simulator/city_log_attack.py --scenario full --speed 2
python simulator/city_log_attack.py --scenario full --quiet   # only detections, no raw lines
```

The script resets the simulated city at the start (`--no-reset` to keep it).
Raw log files are written to `simulator/lab_logs/<host>.log`; you can watch one
live with `Get-Content simulator\lab_logs\muni-core-01.log -Wait`.

In the dashboard open **Recovery > Live Logs** to see the raw stream and every
rule that fired, with the log line that triggered it.

## Domino scenario: "the city falls in five minutes"

`python simulator/city_log_attack.py --scenario domino`

| Step | Story | Raw logs | Rule |
|---|---|---|---|
| 1 | The camera (front door): admin/admin on the Main St junction camera | real HTTP logins to a camera web UI the script runs on 127.0.0.1 (2 failures, then admin/admin) | SF-CAM-004 |
| 2 | The network (corridor): camera to the municipal core server | firewall: camera 10.40.1.12 -> 10.20.0.10:22, sshd login from the camera | SF-LAT-003, SF-LAT-002 |
| 3 | Traffic lights (chaos): green in every direction | auditd snmpset on the server, NTCIP SET x4, conflict monitor flash | SF-HOST-002, SF-TRF-001, SF-TRF-002 |
| 4 | Power (darkness): substation breaker opened | IEC-104 breaker OPEN from the server, feeder de-energized, junction controller and camera lose power | SF-PWR-001/002/003, SF-CAM-005 |
| 5 | Water (danger): chlorine level changed | Modbus write from the server, chlorine setpoint 9.8 mg/L | SF-ICS-001, SF-ICS-002 |

Result: one incident (CAM-002, IT-001, TRF-002, PWR-001, WTR-001). Incident Story
shows the entry point (the camera), the path 203.0.113.45 -> camera -> server ->
traffic / power / water, what to isolate and the restore order. The signal
controller and junction camera depend on the new **PWR-001 West District
Substation**, so they are blocked until power is back.

## Attack timeline (speed 1)

| Time | Stage | Logs produced | Rule that should fire |
|---|---|---|---|
| 0:00 | Normal city | portal, VMS, NTCIP, Modbus, MQTT, firewall, ssh | none |
| 0:15 | Recon | nginx: 28 requests from gobuster, mostly 404 | SF-WEB-001 |
| 0:25 | Initial access | nginx: 11 x POST /login 401, then 302 | SF-AUTH-001, SF-AUTH-002 |
| 0:35 | SOC console probe | real `/auth/login` 401s | SOC Dashboard brute force |
| 0:40 | Web shell | nginx GET /uploads/invoice_2026.php?cmd=..., auditd www-data wget/crontab | SF-WEB-002, SF-HOST-001 |
| 0:45 | **Real fault** | env-sensor-07 battery dies, broker timeout | SF-IOT-001 (separate incident) |
| 0:50 | C2 | firewall: muni-core-01 -> 203.0.113.77:443 every ~10 s | SF-C2-001 |
| 1:00 | Discovery | firewall: internal scan of 6 hosts / 6 admin ports | SF-LAT-001 |
| 1:10 | Lateral movement | sshd on trf-center-01, ONVIF login on VMS from 10.20.0.10 | SF-LAT-002, SF-CAM-003 |
| 1:20 | Impact (parallel) | NTCIP SET + conflict monitor flash; VMS recording disabled + streams lost; Modbus write + chlorine setpoint 9.8 + HMI watchdog | SF-TRF-001/002, SF-CAM-001/002, SF-ICS-001/002/003 |

Expected result: **one** attack incident spanning IT-001, TRF-001, TRF-002,
CAM-001 and WTR-001, plus a **separate** incident for IOT-002 (the sensor
fault), which the analyst can close as handled / false positive.

## Detection rules

Rules live in `backend/city/city_log_pipeline.py`:

| Rule | Logic |
|---|---|
| SF-WEB-001 | 15+ HTTP 404 from one IP in 30 s |
| SF-AUTH-001 | 8+ failed logins (SSH or portal) from one IP in 60 s |
| SF-AUTH-002 | Successful login from an IP with 5+ recent failures |
| SF-WEB-002 | Request to a script in /uploads/ or `?cmd=` returning 200 |
| SF-HOST-001 | Web server user runs wget/curl/crontab/useradd... |
| SF-C2-001 | 4+ regular outbound connections to one external IP (low jitter), allow-listed update servers ignored |
| SF-LAT-001 | Internal host hits 8+ admin services on 3+ hosts and 3+ ports in 60 s (jump host excluded) |
| SF-LAT-002 | Login on one city system from another city system that is not the admin jump host |
| SF-TRF-001 | NTCIP SET from a non-ATMS host or with a default community |
| SF-TRF-002 | Signal conflict monitor fault / flash |
| SF-CAM-001/003 | VMS config change or admin login from a non-operator console |
| SF-CAM-002 | 3+ camera streams lost in 30 s |
| SF-ICS-001 | Modbus write from a host that is not the water HMI |
| SF-ICS-002 | Process setpoint above its safe maximum |
| SF-ICS-003 | HMI watchdog lost the PLC |
| SF-IOT-001 | Sensor read timeouts / broker keepalive timeouts |
| SF-CAM-004 | Admin login to a field camera from an internet address |
| SF-LAT-003 | Field device (camera, sensor, controller) opens an admin session to another system |
| SF-HOST-002 | Industrial control tool (snmpset, mbpoll, iec104-client...) run on a municipal server |
| SF-PWR-001 | Breaker command from a host that is not the power SCADA master |
| SF-PWR-002 | Substation feeder de-energized |
| SF-PWR-003 | Device lost mains power / UPS exhausted |
| SF-CAM-005 | A known camera went dark |

## API

* `POST /city/simulation/logs` (header `X-Simulation-Key`) body `{"lines": ["<raw syslog line>", ...]}`
* `GET /city/simulation/logs` (analyst token): recent lines, detections, counters
* `POST /city/simulation/logs/reset` (header `X-Simulation-Key`): healthy city again

Any group can send its own logs to the same endpoint, e.g. from a real
device or a Filebeat/rsyslog HTTP output, as long as the hostnames are in the
inventory at the top of `city_log_pipeline.py`.
