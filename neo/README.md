# NEO Prototype (Runnable)

This repo now contains a runnable **user-mode prototype** for the NEO resident OS AI architecture.

## What runs
- `neo.apps.brain`: async brain host (separate process) with timeout-bounded analysis.
- `neo.apps.sensor_service`: lightweight sensor simulator writing structured events to SQLite.
- `neo.apps.watchdog`: supervisor that starts/restarts sensor + brain.
- `neo.apps.tray_cli`: minimal tray-control stub for viewing logs.

## Run demo
```bash
python -m neo.apps.watchdog --runtime 15 --mode guardian
python -m neo.apps.tray_cli --view
```

## Safety behavior
- No system modification actions are implemented.
- Analysis is read-only and suggestion-focused.
- Brain and service are isolated processes.
