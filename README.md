# NOC Dashboard

A student project that brings network status, performance, and alarms into one dashboard.
It uses a simulated network with **64 devices across four sites**, so it can run locally without real networking equipment.

## Features

- Overview of device health, CPU, memory, latency, and packet loss
- Device inventory, site health, and network topology
- Alarms with severity filters, acknowledgment, and resolution
- Demo scenarios such as WAN outages, high CPU, packet loss, and site outages
- A management report covering the last 24 hours

## Screenshots

### Network overview
The dashboard during normal operation.

![Network overview during normal operation](docs/screenshots/overview.webp)

### Demo controls
Built-in scenarios let you trigger an incident and see its effect on the network.

![Demo incident controls](docs/screenshots/demo-controls.webp)

### During a WAN outage
The overview updates to show the affected devices, alarms, and site health.

![Network overview during a WAN outage](docs/screenshots/wan-outage.webp)

### Alarm console
Active alarms can be filtered, acknowledged, and resolved.

![Alarm console showing active alarms](docs/screenshots/alarms.webp)

## Technologies

- **Frontend:** Next.js, TypeScript, Tailwind CSS, and Recharts
- **Backend:** Python, FastAPI, SQLAlchemy, and Alembic
- **Database and cache:** PostgreSQL with pgvector, and Redis
- **Local setup:** Docker Compose

## Run locally

Install Docker Desktop and make sure its engine is running with Linux containers.

```sh
git clone https://github.com/malik-baz/noc-dashboard.git
cd noc-dashboard
docker compose up --build -d
```

The first build downloads the required images and packages. Allow about **4 GB of available RAM** and several GB of disk space.

Open [localhost:3000](http://localhost:3000) when the services are ready.
The backend API documentation is at [localhost:8000/docs](http://localhost:8000/docs).

| Role | Username | Password |
| --- | --- | --- |
| Admin | `demo-admin` | `Admin-Demo-2026!` |
| Viewer | `demo-viewer` | `Viewer-Demo-2026!` |

These are local demo accounts. Keep the application on localhost and never reuse these passwords elsewhere.
You can customize the settings using `.env.example`; keep your actual `.env` private.

To stop the project while keeping its saved data:

```sh
docker compose down
```

## Limitations and next steps

All devices, measurements, and incidents are simulated. This project does not monitor a real network and is intended for local demonstrations.

The assistant uses rule-based responses and bundled troubleshooting notes by default. Optional OpenAI support is included, but model-generated responses have not been verified in this setup.

Possible next steps are connecting a real telemetry source and improving the assistant.
More implementation notes are available in [docs](docs/).
