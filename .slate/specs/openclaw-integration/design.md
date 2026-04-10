# Design: openclaw-integration

## Architecture Overview
The integration pairs the interactive voice capabilities of **Aphrodite** (`agents/jarvis_server.py`) with the autonomous execution engine of **OpenClaw**. 
Aphrodite will act as the frontend/trigger, maintaining the conversational state, while OpenClaw operates as a headless background agent executing complex workflows.

Since SLATE enforces `LOCAL ONLY (127.0.0.1)` networking, both services will communicate securely via purely local HTTP REST calls.

## Components
1. **Aphrodite `AphroditeLiveEngine`**:
   - Needs a new Tool or Intent Handler (e.g., `dispatch_openclaw_task`) registered in its function calling manifest.
   - When the user issues a complex command (e.g., "OpenClaw, find all security vulnerabilities in the repo"), Aphrodite traps the intent and invokes the tool.
2. **OpenClaw API Client**:
   - A lightweight HTTP client added to SLATE (`slate/openclaw_client.py`) to interface with the local OpenClaw Gateway.
3. **Status Polling / Callbacks**:
   - Aphrodite will periodically query the OpenClaw `/api/tasks/{task_id}` endpoint to provide verbal progress updates to the user (e.g., "Sir, OpenClaw has finished scanning the repository.").

## Data Models
**OpenClaw Task Dispatch Request (from Aphrodite)**:
```json
{
  "goal": "string",
  "context": "string (combined user facts and conversation history)"
}
```

**OpenClaw Task Response**:
```json
{
  "task_id": "uuid",
  "status": "pending|running|completed|failed",
  "result": "string (optional)"
}
```
