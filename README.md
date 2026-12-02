# SentinelFlow

## Smart City Cyber Defense & Response Platform

SentinelFlow is a cybersecurity proof of concept designed
to detect, assess, contain and recover from suspected
coordinated cyber incidents affecting smart city infrastructure.

Its primary objective is preserving operational continuity
while reducing cybersecurity risk.

## Core Capabilities

- Rule-based telemetry classification
- Real-time security monitoring
- Risk scoring and severity classification
- Cross-infrastructure event correlation
- Infrastructure dependency mapping
- Potential blast radius analysis
- Containment recommendations
- Analyst-approved simulated isolation
- Simulated backup activation
- Recovery verification workflow
- Operational continuity measurement
- Continuity history visualization
- Response action history
- Incident response progress
- JWT authentication
- Role-based access control
- Agent API key authentication

## Verify before acting, roles, field tasks, scale

- **False-alarm gate:** every incident is verified (confirmed / needs verification /
  likely false alarm) from independent evidence before anything is isolated.
- **Roles:** SOC commander, SOC operator, field technician, city manager, each with
  its own account and permitted actions (`python -m backend.auth.seed_users`).
- **Field tasks:** step-by-step tasks with alerts for the technician; the report
  flows back into the incident.
- **Command & control loop** per incident, and a **city-wide (macro) view**.
- **Scale:** `python scripts/scale_benchmark.py` (~100,000 log lines/s per pipeline).

See [docs/CONTROL_LOOP.md](docs/CONTROL_LOOP.md) and [docs/SCALE.md](docs/SCALE.md).

## Architecture

Telemetry Simulator / Log Agent
              |
              v
       FastAPI Backend
              |
              v
       Detection Engine
              |
              v
       Correlation Engine
              |
              v
       Impact Assessment
              |
              v
       Containment Engine
              |
              v
       Recovery Engine
              |
              v
       Continuity Engine
              |
              v
       React Command Center

## Monitored Infrastructure

| Domain | Assets |
|---|---|
| Municipal IT | Core Server |
| Traffic | Control Center, Junction Controller |
| CCTV | Control Center, Junction Camera |
| IoT | Gateway, Environmental Sensor |
| Water | Water Control Center |

## Technology Stack

- Python
- FastAPI
- React
- TypeScript
- Tailwind CSS
- Recharts
- SQLite
- Docker Compose
- JWT
- Argon2
- Git

## Start Backend

    sudo docker compose up -d --build backend

## Start Frontend

    cd frontend
    npm run dev

## Run City Telemetry Simulator

    source .venv/bin/activate
    python simulator/city_telemetry_simulator.py

## Demo Scenarios

1. Normal city activity
2. Suspected coordinated cyber incident
3. Isolated infrastructure fault

## Expected Coordinated Incident Results

| Stage | Operational Continuity |
|---|---:|
| Initial state | 100% |
| Incident impact | 48.48% |
| Traffic backup activation | 63.64% |
| CCTV recovery | 84.85% |
| Water recovery | 100% |

These values represent expected results in the configured
simulation model, not measurements of real infrastructure.

## Security

- Authenticated analyst endpoints
- Employee and analyst role separation
- Password hashing with Argon2
- JWT expiration
- Agent authentication
- Authenticated dashboard polling
- Unauthenticated WebSocket endpoint disabled

## Limitations

- Proof of concept, not a production deployment.
- City telemetry is synthetic.
- Detection uses predefined rules and thresholds.
- Correlation does not prove common attacker attribution.
- Containment and backup activation are simulated.
- Recovery checks require analyst confirmation.
- City incident history is stored in memory.
- Incident status is derived from current asset state.
- Production deployment requires additional security,
  scalability, persistence and infrastructure integration.

## Mission

Detect. Assess. Contain. Recover.

Protect the city without stopping the city.

## Integration between groups

See [INTEGRATION.md](INTEGRATION.md) for plug-in slots, data formats and the one-command check `python scripts/integration_check.py`.
