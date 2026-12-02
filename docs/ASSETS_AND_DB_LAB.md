# Asset owners, system admin and the database-recovery lab (PR #14)

Brought in from Matan's PR #14 on top of the roles from PR #18. The
existing roles, the domino demo, the ML replay and the simulation
contain/recover flow work exactly as before.

## New roles

| Role | Account (seed_users) | What it can do |
|---|---|---|
| `SYSTEM_ADMIN` | `sys_admin` | Everything the SOC commander can, plus create users and assign city systems to asset owners/operators |
| `ASSET_OPERATOR` | `asset_operator_01` | Sees only the systems assigned to them; reports a problem, comments on an incident, recommends a response |
| `ASSET_OWNER` | `asset_owner_01` | Read-only view of their own systems and of the response progress on them |

`python -m backend.auth.seed_users` creates the accounts and assigns
CAM-001, CAM-002 and IOT-002 to both demo asset accounts. Existing
databases are migrated automatically (a database made by the first version
of PR #14 with `SOC_ANALYST` is mapped to `ANALYST`).

Restricted accounts (auto-restricted after repeated failed logins, asset
roles only) cannot sign in. The SOC roles are never locked out.

## Where it is in the site

* Asset owner / operator sign in to their own workspace (`/employee`):
  their systems, events, incidents (real or simulated city), response-plan
  progress, and a form to report / comment / recommend.
* SOC commander, SOC operator and system admin: **More > Users & operator
  reports** shows the reports sent by asset operators. The system admin also
  creates users and assigns systems there.
* Every city event now carries `classification` (CYBER / OPERATIONAL /
  UNCERTAIN / NORMAL), `risk_breakdown` and a rule-based `decision`.
* The classic Response Plan Center handles IT-001, CAM-001, CAM-002 and
  IOT-002. A plan is generated only for confirmed cyber evidence (risk 65+,
  backup available). A REAL plan stops after verified containment: recovery
  needs independent remediation.

## API

| Endpoint | Who |
|---|---|
| `GET/POST /auth/admin/users` | system admin |
| `POST /auth/admin/assignments`, `DELETE /auth/admin/assignments/{user}/{asset}` | system admin |
| `GET /city/my-assets`, `GET /city/my-assets/{asset}?source=REAL\|SIMULATION` | asset roles (own systems), SOC commander, admin |
| `GET/POST /city/my-assets/{asset}/assistance` | read: asset roles; write: asset operator, SOC commander |
| `GET /city/my-assets/{asset}/response-progress` | asset roles, SOC commander, admin |
| `GET /city/assistance-inbox` | SOC commander, SOC operator, admin |

## Database-recovery lab (Linux)

The lab agent now runs a PRIMARY and BACKUP service for IT-001, CAM-001,
CAM-002 and IOT-002 (ports in `lab/service_catalog.json`). The camera and
sensor services serve data from SQLite databases:

```
python -m lab.seed_databases          # demo databases in lab/databases/ (git-ignored)
python -m lab.database_sync &         # keeps backup.db in sync with primary.db
python -m agent.run_executor --initialize-lab
```

Containment pauses the sync, switches to the backup, verifies the backup
database and freezes it as a signed snapshot. Recovery restores the primary
database from that snapshot (the old one is kept in `quarantine/`), checks
it, switches back and resumes the sync. The lab uses `fcntl` file locks, so
it runs on Linux (Kali), not on Windows.
