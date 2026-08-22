# NEO Resident OS AI (Windows User-Mode) — Architecture & Implementation Blueprint

## 1) Mission & Non-Negotiables

**NEO** is a Windows-resident AI assistant that continuously observes system behavior, explains events, predicts meaningful issues, and provides calm recommendations.

### Hard constraints
- User-mode only (**Ring 3**).
- No kernel drivers, no code injection, no API hooking.
- No autonomous system modification.
- Observe → analyze → explain → suggest only.
- Service and AI brain must be separate processes.
- All AI calls must be cancellable and timeout-bounded.
- Must remain lightweight and stable at idle.

---

## 2) High-Level System Topology

```text
+--------------------------------------------------------------+
|                        Windows OS                            |
|  Event Logs | Process Events | Perf Counters | Services      |
+---------------------------+----------------------------------+
                            |
                            v
+--------------------------------------------------------------+
| NEO Sensor Service (Windows Service, Ring 3)                 |
| - Event-driven collectors + low-frequency polling            |
| - Normalization + anomaly pre-checks                         |
| - Writes structured events to SQLite                         |
| - Publishes lightweight IPC notifications                    |
+---------------------------+----------------------------------+
                            |
                    Named Pipe / gRPC (localhost)
                            |
                            v
+--------------------------------------------------------------+
| NEO Brain Host (separate process)                            |
| - Context builder + memory manager                           |
| - Statistical analyzer + predictive model                    |
| - RAG orchestrator (event-triggered only)                    |
| - Local LLM runtime adapter (offline)                        |
| - Response formatter with behavior modes                      |
+---------------------------+----------------------------------+
                            |
                            v
+--------------------------------------------------------------+
| User Surface                                                  |
| - System tray app (pause, voice toggle, exit, view logs)     |
| - Optional voice I/O (offline STT + TTS + wake/hotkey)       |
| - Notification center / conversation UI                       |
+--------------------------------------------------------------+
```

---

## 3) Component Separation Strategy

## 3.1 Sensor Layer (Windows Service)
**Purpose:** collect data safely and cheaply.

### Responsibilities
- CPU/RAM/Disk/GPU snapshots at adaptive intervals.
- Process start/stop events.
- Windows Event Log ingest (error/warn focused).
- Crash/fault signals (Application/Error Reporting channels).
- Service state changes/failures.
- Network throughput and connection anomaly metrics.
- Security posture checks (service disablement, startup changes).

### Implementation notes
- Primary approach: **event-driven** via WMI/EventLog subscriptions.
- Secondary polling for counters: low-frequency (e.g., 5–15s, adaptive).
- Batch writes to SQLite to reduce I/O overhead.
- Keep parsing and transformations deterministic and bounded.
- Never call LLM from service process.

## 3.2 Intelligence Layer (Brain Host)
**Purpose:** reason over structured history and answer/alert.

### Responsibilities
- Read normalized events.
- Build short-term context windows.
- Run anomaly scoring and trend analysis.
- Trigger RAG only on allowed triggers.
- Invoke local/offline LLM through adapter.
- Return structured explanation payload.
- Apply behavior mode to final user-facing output.

### Hardening
- Async job queue with bounded concurrency.
- Per-task cancellation tokens.
- Timeout policy for retrieval, embedding, and generation.
- Circuit breaker when model repeatedly fails.

## 3.3 Watchdog + Lifecycle Supervisor
- Lightweight watchdog process monitors service + brain heartbeat.
- Auto-restarts failed component with exponential backoff.
- Avoid restart storms (max restart budget/time window).

## 3.4 Tray Controller (User Control Plane)
- Pause monitoring.
- Disable voice listening.
- Exit NEO stack safely.
- Open logs/diagnostics.
- Switch intelligence mode.

---

## 4) Communication Protocol (Service ↔ Brain)

Use one of:
- **Named Pipes** (simple, native), or
- localhost **gRPC** with mutual process authentication token.

### Message contract principles
- Strongly typed envelope.
- Correlation IDs for all requests/replies.
- Priority levels (critical/high/normal/low).
- Backpressure-safe queues.
- Versioned schema (`schema_version`).

See `specs/ipc-message-schema.json` for a concrete baseline.

---

## 5) Logging & Data Design (SQLite)

### Storage classes
1. **Raw Events** (normalized).
2. **Derived Signals** (metrics, deltas, anomaly scores).
3. **Incidents** (grouped event episodes).
4. **Conversations** (user/NEO dialogue).
5. **Embeddings Index Metadata** (vector IDs, source event refs).

### Tables
- `events`
- `system_snapshots`
- `anomalies`
- `incidents`
- `conversations`
- `startup_entries`
- `security_state`
- `model_runs`

See `specs/sqlite-schema.sql`.

### Logging policy
- JSON payload column for extensibility + indexed hot columns.
- WAL mode for better concurrent read/write behavior.
- Retention policy with compaction (e.g., raw event roll-up after 30–90 days).

---

## 6) RAG Strategy (Strict Event Trigger)

RAG must **only** execute when:
1. system error detected,
2. user asks a question,
3. anomaly score crosses threshold.

### Retrieval layers
1. **Local history retrieval**: similar incidents/events from SQLite + vector store.
2. **Neighborhood log retrieval**: ± time-window around triggering event.
3. **Knowledge retrieval**: local/offline Windows docs corpus.
4. **Behavioral history retrieval**: recurring patterns by app/service.

### Vector approach
- Use FAISS/Chroma local index.
- Embed only high-value events (`ERROR`, `CRITICAL`, selected anomalies, incident summaries).
- Batch embeddings on schedule or queue threshold (not per-event realtime).
- Maintain compact context blocks: event summary + cause hints + confidence.

---

## 7) Predictive System Analyst Design

### Statistical methods (first iteration)
- Exponential moving averages for CPU, memory pressure, disk queue.
- Rolling z-score deviation detection.
- Change-point hints for gradual degradation.
- Trend slope over configurable windows.

### Triggering predictive alerts
Only emit alert when all are true:
- Deviation persists beyond minimum duration.
- Confidence > threshold.
- Severity + impact model indicates user-relevant risk.

This prevents alarm fatigue.

---

## 8) Security Awareness Layer

### Signals
- New process execution (with parent process lineage).
- Suspicious parent-child patterns (rule-based baseline).
- Unusual outbound network spikes by process.
- Security service disabled/stopped unexpectedly.
- Startup entry additions/modifications.

### Response style
- Explain what happened.
- Explain why it may be risky.
- Show confidence and uncertainty.
- Suggest safe next steps (verify signature, isolate app, run scan).
- Never auto-kill, auto-delete, or auto-quarantine.

---

## 9) Voice Interface (Offline, Low Overhead)

### Requirements implementation
- Offline STT engine (e.g., Vosk/Whisper.cpp small model).
- Offline TTS engine (e.g., Piper/SAPI voice).
- Wake word **or** push-to-talk hotkey (user configurable).
- Mic listener can be disabled instantly from tray.
- Voice response policy: speak only for high-value outputs.

### CPU hygiene
- Use VAD (voice activity detection) gate.
- Use low-rate wake listening; full STT only after activation.
- Auto-suspend voice module during high system load.

---

## 10) Memory System

### Short-term memory
- Last N minutes of critical system state and active incidents.

### Long-term memory
- SQLite history and summarized incident timelines.

### Conversation memory
- Session context + bounded historical recall.
- Include relevant historical references when confidence is meaningful.

---

## 11) Performance & Reliability Guardrails

### Budgets
- Idle target: <3% CPU.
- Minimal resident memory footprint.
- No GPU usage except active LLM inference.

### Reliability controls
- Timeouts on all external/AI calls.
- Job cancellation support.
- Queue depth caps.
- Graceful degradation: if LLM unavailable, still provide deterministic diagnostics.
- Crash-safe persistence and restart logic.

---

## 12) Personality & Behavior Modes

Single intelligence core; multiple output styles:
- **Guardian Mode**: brief, calm, actionable.
- **Technical Mode**: deep root-cause style output.
- **Silent Watcher**: log silently unless asked.
- **Companion Mode**: friendly and conversational.

Behavior mode affects tone and response structure, not core findings.

---

## 13) Phase-Wise Development Plan

## Phase 0 — Foundations
- Repo scaffolding, config system, structured logging.
- SQLite schema + migrations.
- IPC scaffolding and heartbeat.

## Phase 1 — Sensor MVP
- EventLog ingest, process events, service health, perf snapshots.
- Structured event normalization.
- Lightweight anomaly pre-checks.

## Phase 2 — Brain MVP
- Context builder + deterministic rule explanations.
- Initial anomaly scoring.
- User query path (text).

## Phase 3 — RAG + Local LLM
- Event-triggered retrieval pipeline.
- Local vector DB + embedding batch worker.
- LLM timeout/cancellation wrappers.

## Phase 4 — Predictive Analyst
- Baseline profiler + trend models.
- Confidence-scored predictive alerts.

## Phase 5 — Voice + UX Hardening
- Offline STT/TTS integration.
- Tray controls and behavior mode switching.
- Final reliability/perf tuning.

## Phase 6 — Security Awareness Expansion
- Parent-child process heuristics.
- Startup and security-service watch.
- Improved risk explanation templates.

---

## 14) Suggested Modular Folder Structure

```text
neo/
  apps/
    neo-service/                # Windows service (sensor layer)
    neo-brain/                  # AI orchestration host
    neo-tray/                   # system tray + UX controls
    neo-watchdog/               # lifecycle supervisor
  libs/
    core-contracts/             # shared message/event schemas
    event-collectors/           # event log, process, network, services
    metrics-engine/             # baselines, moving averages, deviation logic
    anomaly-engine/             # scoring + threshold policy
    rag-engine/                 # retrieval orchestration
    llm-adapter/                # local model abstraction + timeout wrappers
    voice-engine/               # STT/TTS/wake/hotkey
    storage/                    # sqlite dao, migrations, retention
    security-heuristics/        # suspicious behavior rules
    behavior-layer/             # tone/personality rendering
  data/
    sqlite/
    vectors/
    docs-corpus/
  configs/
    default.yaml
    modes.yaml
    thresholds.yaml
  scripts/
    install-service.ps1
    perf-smoke.ps1
  docs/
    architecture/
    operations/
```

---

## 15) Error Recovery Strategy

- Every component emits heartbeat with build/version info.
- Watchdog tracks liveness; restart with backoff.
- Persistent failure enters safe mode:
  - sensors continue,
  - AI generation disabled,
  - deterministic diagnostics remain available.
- Faults are captured in `model_runs` and `incidents` for postmortem.

---

## 16) Initial “Help Implement” Task Backlog

1. Build shared schema package (`core-contracts`).
2. Implement service collectors for:
   - Event Log subscription,
   - Process lifecycle,
   - service state changes,
   - periodic perf snapshots.
3. Add SQLite writer with bounded batch flush.
4. Implement brain ingestion pipeline + rule-based explanations.
5. Add anomaly engine with EMA + z-score modules.
6. Add RAG worker with trigger gatekeeper.
7. Add LLM adapter with timeout + cancellation.
8. Implement tray controls and mode toggles.
9. Add watchdog with restart budget.
10. Add offline voice module with hotkey fallback.

This sequence delivers stability-first evolution toward full NEO capability.
