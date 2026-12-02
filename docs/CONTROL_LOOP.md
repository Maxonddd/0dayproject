# Command & control loop, false alarms, roles and field tasks

What the mentors asked for, and where it is in the system.

## 1. Verify before acting (false alarms)

A city cannot isolate its water plant because one sensor hiccupped. Every
incident is now verified before anything is isolated
(`backend/city/city_verification.py`):

| State | Meaning | Isolation |
|---|---|---|
| Confirmed real | enough independent evidence, a field report, or a person confirmed it | allowed |
| Needs verification | not enough evidence yet: a field check is sent automatically | blocked |
| Likely false alarm | planned maintenance, routine work the ML model recognises, the technician found nothing, or one weak signal | blocked |
| False alarm (closed) | closed as a false positive | nothing to do |

The evidence score (0-100, confirmed from 60) adds up independent checks:
different detectors fired (+20), several systems involved (+15), external
address (+20), attacker techniques (+20), sustained activity (+10), ML model
says attack (+15), service really down (+10), field technician found a
problem (+40). Against: planned maintenance window (-40), routine work
recognised by the ML model such as a firmware update or backup job (-40),
technician found nothing (-60).

Isolation (`/city/simulation/assets/{id}/contain`, and Execute plan) returns
409 for an incident that is not confirmed. The SOC commander can override with
a written reason (`override_reason`), which is recorded in the action history.

Demo: `python simulator/ml_replay.py --pick 54` (a vendor firmware update) is
flagged as a likely false alarm; the domino attack is confirmed at once.
In the dashboard: Verify & Assess > Incident story, "Is it real?" card.

One command for the presentation: `python scripts/demo_run.py` runs the domino
attack, waits 150 s (longer than the 120 s correlation window, so the two never
merge) and then replays the false alarm with `--no-reset`, so the attack's
results stay on screen. Results > Service downtime and Detection accuracy show
how long each service was down or ran on backup, resident-minutes without
service, the model's holdout accuracy and the false alarms stopped before any
isolation (`GET /integration/results`).

Short version (about 35 s, the whole system at a glance):
`python scripts/demo_run.py --quick`. The false alarm runs first, on the
environmental sensor IOT-002 (`ml_replay.py --asset IOT-002`), which shares no
asset, address or dependency with the domino systems, so it stays its own
incident with no waiting; then the domino attack runs at 4x speed without
resetting the city.

## 2. Roles: each user has an account and permitted actions

`backend/auth/permissions.py` (enforced on every endpoint):

| Account (seed_users) | Role | Can |
|---|---|---|
| soc_admin | SOC commander (ANALYST) | everything: verify, isolate, recover, close, override the gate |
| soc_operator | SOC operator | watch the city, investigate, confirm / flag false alarms, send field checks, declare maintenance |
| field_tech_01 | Field technician | only the field task app: accept tasks, report what was found |
| city_manager | City manager | read-only city-wide view, incidents, field work, results |
| employee_01 | Municipal employee | employee workspace (unchanged) |

Create them: `python -m backend.auth.seed_users` (asks a password per account),
or `SEED_PASSWORD=... python -m backend.auth.seed_users` to give all new
accounts one password. Existing accounts are kept; old databases are migrated.

## 3. Field tasks: tell the technician what to do

`backend/city/city_tasks.py` turns incidents into tasks with step-by-step
instructions per system type (camera, traffic controller, water PLC,
substation, sensor, server):

* **Check on site** when an incident is not verified: the report (real
  problem / all clear) feeds straight back into the verification.
* **Repair on site** when a confirmed incident took a system down.
* **Confirm restored** after the SOC restored a system: is it really working?

The technician signs in as `field_tech_01` and gets a phone-sized app with an
alert (sound, vibration, banner) for each new task. The SOC sees all tasks
under Contain & Recover > Field tasks.

## 4. The loop

Every incident shows where it is in the loop (Overview and Incident story):

    Sense -> Verify -> Decide -> Act -> Confirm in field -> Monitor & close -> (sense again)
    sensors   operator   commander  commander  technician        SOC
    logs, ML  + field

A false alarm leaves the loop at Decide ("do not isolate") and is closed
without touching any system.
