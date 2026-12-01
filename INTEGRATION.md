# SentinelFlow: Integration Guide / מדריך אינטגרציה

> One system, five groups. Every group plugs its work into a **fixed slot** with a **fixed data format**,
> so merging is "drop the file in, set one variable, run one check".
>
> מערכת אחת, חמש קבוצות. כל קבוצה מחברת את העבודה שלה ל**נקודת חיבור קבועה** ב**פורמט נתונים קבוע**,
> כך שהמיזוג הוא: מוסיפים קובץ, מגדירים משתנה אחד, מריצים בדיקה אחת.

```
 Smart city data ──► /integration/simulation/events/batch ─┐
 (or AssetSource plug-in for the asset list)               │
                                                           ▼
                                Detection (CityDetectionEngine)
                                           │
                           Risk assessment │ RiskScorer plug-in
                                           ▼
                           Correlation ─► Impact ─► Containment recommendation
                                           │
                    Recovery, role 1       │ RecoveryPrioritizer plug-in ─► /integration/recovery-queue
                    Recovery, role 2       │ HealthChecker plug-in        ─► /integration/health
                                           ▼
                           Recovery Center dashboard (frontend, role 3)
```

---

## 1. Check that everything works together (one command) / בדיקה בפקודה אחת

```powershell
python scripts/integration_check.py
```

The script starts its own backend with a temporary database, plays the attack scenario from
`scenarios/coordinated_attack.json`, then contains, recovers and checks that the city is back to 100%.
It prints PASS or FAIL for each step and exits with code 1 if anything failed.

הסקריפט מרים backend זמני עם מסד נתונים זמני, מריץ את תרחיש המתקפה, מכיל, משחזר ובודק שהעיר חזרה ל־100%.
אם משהו נשבר, רואים בדיוק באיזה שלב.

To test a group's plug-in before merging it / לבדוק plug-in של קבוצה לפני מיזוג:

```powershell
$env:SENTINEL_RISK_SCORER="backend.risk_group.scorer:MyRiskScorer"
python scripts/integration_check.py
```

A plug-in that fails to load is reported as FAIL, and the system falls back to the built-in default so the demo keeps running.

Plug-in שלא נטען מסומן FAIL, והמערכת חוזרת לברירת המחדל כדי שהדמו לא ייפול.

---

## 2. Plug-in slots / נקודות החיבור

| Group / קבוצה | Slot | Env variable | Implement | Template |
|---|---|---|---|---|
| Smart city data / מאגר נתונים | Asset list | `SENTINEL_ASSET_SOURCE` | `load_assets() -> list[AssetDefinition]` | `backend/integration/examples/example_asset_source.py` |
| Smart city data / מאגר נתונים | Events (no code needed) | – | POST to `/integration/simulation/events/batch` | `scenarios/coordinated_attack.json` |
| Risk assessment / הערכת סיכונים | Risk score per event | `SENTINEL_RISK_SCORER` | `score(event, asset) -> RiskAssessment` | `backend/integration/examples/example_risk_scorer.py` |
| Recovery, role 1 / תפקיד 1 | Recovery order | `SENTINEL_RECOVERY_PRIORITIZER` | `prioritize(engine) -> list[RecoveryQueueItem]` | `backend/integration/examples/example_recovery_prioritizer.py` (on by default: `backend/recovery_group/recovery_prioritizer.py`, set `builtin` to disable) |
| Recovery, role 2 / תפקיד 2 | Health checks | `SENTINEL_HEALTH_CHECKER` | `check(engine) -> list[AssetHealth]` | `backend/integration/examples/example_health_checker.py` |
| Recovery, role 3 / תפקיד 3 | Dashboard | – | pages in `frontend/src/pages/`, shared data in `frontend/src/app/` | – |

### ML classifier / מסווג ML

The model is trained on the city's labelled log dataset (`unified_log_labeled.csv`, 372k lines, labels
normal / attack / anomaly + scenario) and **ships with the repo**: `backend/ml/sentinel_model.joblib`.
Held-out test on the last two days: 97% accuracy, attack precision 0.90 / recall 0.93.
The CSV files themselves are private data (git-ignored): put `unified_log.csv` and `unified_log_labeled.csv`
in the repo root.

```powershell
pip install -r requirements-ml.txt                       # pandas, scikit-learn, joblib
python simulator/ml_replay.py --list                     # classify unified_log.csv, list what the model found
python simulator/ml_replay.py                            # demo: replay the clearest attack + fault into the city
python simulator/ml_replay.py --pick 13 11               # replay chosen incidents from --list
python sentinel_learning.py train unified_log_labeled.csv  # retrain (about 3 min), overwrites the shipped model
```

Replayed incidents show in Incident Story with the ML verdict ("ML model: attack (traffic light tamper)").
Optional: `$env:SENTINEL_RISK_SCORER="backend.ml.ml_risk_scorer:MLRiskScorer"` also runs the model on every
live event (it never lowers a score). Without the ML packages the backend runs as usual.

The value of each variable is `package.module:ClassName`. If a variable is not set, the current behaviour is used.
Interfaces and defaults: `backend/integration/plugins.py`.

הערך של כל משתנה הוא `package.module:ClassName`. כשמשתנה לא מוגדר, המערכת עובדת כמו היום.

**Rule for every group:** put your code in **your own folder** (e.g. `backend/risk_group/`, `backend/data_group/`,
`backend/recovery_group/`) and don't edit other groups' files. Then the merge has no conflicts.

**כלל לכל הקבוצות:** כל קבוצה כותבת **בתיקייה משלה** (למשל `backend/risk_group/`) ולא משנה קבצים של קבוצות אחרות.
ככה אין קונפליקטים במיזוג.

---

## 3. Data formats / פורמטי נתונים

The full JSON Schema is served live at `GET /integration/contracts` and lives in `backend/integration/contracts.py`.
The short version:

הסכמה המלאה זמינה ב־`GET /integration/contracts`. בקצרה:

**AssetDefinition** (data group)
```json
{ "asset_id": "TRF-003", "name": "Ben Gurion Junction Controller", "asset_type": "TRAFFIC",
  "criticality": 5, "dependencies": ["TRF-001"], "backup_available": true }
```
`asset_type`: `MUNICIPAL_IT | TRAFFIC | CCTV | IOT | WATER | POWER | COMMS` · `criticality`: 1 to 5 ·
every id in `dependencies` must exist. The current city is in `scenarios/city_assets.json`.

**IntegrationEvent** (data group, simulators)
```json
{ "asset_id": "IT-001", "telemetry": { "packet_rate": 1500, "failed_connections": 12 },
  "source_ip": "192.0.2.50", "source_group": "data" }
```
Send either `event_type` (`NORMAL_ACTIVITY, SERVICE_TIMEOUT, VIDEO_STREAM_LOST, TELEMETRY_ANOMALY,
INVALID_SIGNAL_STATE, UNUSUAL_CONNECTION, UNAUTHORIZED_ACCESS, MALICIOUS_ACTIVITY`) **or** only
`telemetry`, which the backend classifies. Telemetry keys it understands: `packet_rate`, `failed_connections`, `stream_fps`,
`service_available`, `sensor_deviation`, `signal_conflicts`, `unauthorized_access`, `malware_detected`, `network_anomaly`.

**RiskAssessment** (risk group)
```json
{ "risk_score": 78, "risk_level": "HIGH", "reasons": ["+10 life-critical service (WATER)"] }
```
`risk_level` is optional; it is derived from the score: ≥85 CRITICAL, ≥65 HIGH, ≥30 MEDIUM.
A score of 65 or more makes the asset `HIGH_RISK`, which enables automatic containment recommendations.
Returning `None` keeps the default score.

**RecoveryQueueItem** (role 1) and **AssetHealth** (role 2): see `contracts.py`. The dashboard's
"Recovery priority queue" follows the backend order automatically.

---

## 4. Endpoints for integration / נקודות קצה

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/integration/contracts` | none | JSON Schema of all formats |
| GET | `/integration/status` | analyst | which plug-in is active in each slot, and any load errors |
| POST | `/integration/simulation/events/batch` | `X-Simulation-Key` | send up to 500 events at once |
| POST | `/city/simulation/telemetry` | `X-Simulation-Key` | one telemetry reading (used by `city_telemetry_simulator.py`) |
| GET | `/integration/recovery-queue?mode=simulation` | analyst | ordered recovery plan |
| GET | `/integration/health?mode=simulation` | analyst | per-asset health |
| POST | `/city/simulation/assets/{id}/contain` / `recover` | analyst | containment and recovery in the simulation only |
| POST | `/integration/simulation/reset` | analyst | reset the simulated city (also the "Reset demo" button) |

Send a scenario file from PowerShell / שליחת תרחיש מ־PowerShell:
```powershell
$body = @{ events = (Get-Content scenarios\coordinated_attack.json -Raw | ConvertFrom-Json).events } | ConvertTo-Json -Depth 5
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/integration/simulation/events/batch `
  -Headers @{ "X-Simulation-Key" = $env:SIMULATION_API_KEY } -ContentType "application/json" -Body $body
```

---

## 5. Merge checklist for the integrator / צ'קליסט מיזוג

1. **Get everyone's code / משיכת הקוד:**
   ```powershell
   git remote add upstream https://github.com/matan62000/0dayproject.git   # once
   git fetch upstream
   git checkout -b integration upstream/main
   git merge claude/project-thread-600s78        # this integration layer + dashboard
   git merge <each group's branch>               # one at a time
   ```
2. **After each merge, run** `python scripts/integration_check.py`. If it fails, you know which group's merge broke it.
   **אחרי כל מיזוג** מריצים את הבדיקה, וכך ברור איזו קבוצה שברה.
3. **Turn on each group's plug-in** by setting its `SENTINEL_*` variable and re-running the check.
4. Confirm `GET /integration/status` shows `"custom": true` for every group that delivered, with no `error`.
5. Run the dashboard, click **Reset demo**, run `python simulator\city_telemetry_simulator.py` (option 2),
   and walk through Contain and Recover until the banner shows *ALL CITY SERVICES OPERATIONAL*.
6. Open one PR from `integration` to the shared repo.

### What to ask each group for / מה לבקש מכל קבוצה
- **Smart city data:** an `assets.json` in the AssetDefinition format (or an AssetSource class), plus one or more
  scenario files in the `scenarios/` format.
- **Risk assessment:** one class implementing `RiskScorer.score`, in `backend/risk_group/`.
- **Recovery role 1:** one class implementing `RecoveryPrioritizer.prioritize`, in `backend/recovery_group/`.
- **Recovery role 2:** one class implementing `HealthChecker.check`, plus the metrics they want on screen.

### Known gaps / פערים ידועים
- Response plans (`/response-plans`, executor agent) do not update the city engine's asset state yet. The dashboard
  shows containment and recovery done through the simulation endpoints.
- The real city routes `/city/assets/{id}/contain|recover` intentionally return 409 (they require an approved plan).
  All demo actions run on the simulated city only.
