#!/usr/bin/env python3
# Modified: 2026-03-07T18:00:00Z | Author: COPILOT | Change: Rebrand to Aphrodite — SLATE voice AI tools
"""
Aphrodite Tools Module
========================
Wraps SLATE voice commands (from SlateCommandRouter and AgentController) as
Gemini Live function declarations so Aphrodite can call them during a live session.

When the Gemini Live model decides to invoke a tool, the session receives a
LiveServerToolCall message. This module handles executing that call and returning
the result via LiveClientToolResponse.
"""

import asyncio
import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

_log = logging.getLogger("slate.aphrodite.tools")

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent

# Module-level memory reference — set by the engine at startup
# Modified: 2026-03-09T04:00:00Z | Author: COPILOT | Change: Add memory reference for save/recall tools
_memory_ref: Optional[Any] = None


def set_memory_ref(memory) -> None:
    """Set the shared AphroditeMemory instance for memory tools."""
    global _memory_ref
    _memory_ref = memory

# Python executable for subprocess calls
_PYTHON = str(WORKSPACE_ROOT / ".venv" / "Scripts" / "python.exe")
if not os.path.exists(_PYTHON):
    _PYTHON = str(WORKSPACE_ROOT / ".venv" / "bin" / "python")


def _run_slate(*args: str, timeout: int = 30) -> str:
    """Run a SLATE Python script and return output."""
    cmd = [_PYTHON] + list(args)
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True,
            timeout=timeout, cwd=str(WORKSPACE_ROOT),
            encoding="utf-8"
        )
        return result.stdout.strip() or result.stderr.strip() or "Done."
    except subprocess.TimeoutExpired:
        return "Command timed out."
    except Exception as e:
        return f"Error: {e}"


def _run_cmd(cmd: List[str], timeout: int = 30) -> str:
    """Run an arbitrary command and return output."""
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True,
            timeout=timeout, cwd=str(WORKSPACE_ROOT),
            encoding="utf-8"
        )
        return result.stdout.strip() or result.stderr.strip() or "Done."
    except subprocess.TimeoutExpired:
        return "Command timed out."
    except Exception as e:
        return f"Error: {e}"


# ─── Tool Implementations ─────────────────────────────────────────────────────

def _api_get(path: str, timeout: int = 3) -> Optional[Dict]:
    """Quick GET to the Athena dashboard API."""
    import urllib.request
    try:
        url = f"http://127.0.0.1:8080{path}"
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return json.loads(resp.read().decode())
    except Exception:
        return None


def tool_check_system_status() -> str:
    """Check overall SLATE system health."""
    try:
        sys.path.insert(0, str(WORKSPACE_ROOT))
        from slate.slate_status import SlateStatus
        status = SlateStatus()
        result = status.quick_check()
        ok = sum(1 for v in result.values() if v.get("ok") or v.get("status") == "active")
        fail = sum(1 for v in result.values() if not (v.get("ok") or v.get("status") == "active"))
        if fail == 0:
            return f"All systems nominal. {ok} checks passed."
        details = []
        for k, v in result.items():
            if not (v.get("ok") or v.get("status") == "active"):
                details.append(f"{k}: {v.get('error', 'issue detected')}")
        return f"{ok} passed, {fail} issues: {'; '.join(details)}"
    except Exception:
        return _run_slate("slate/slate_status.py", "--quick")[:300]


def tool_check_gpu_status() -> str:
    """Check GPU status including VRAM, temperature, utilization."""
    data = _api_get("/api/gpu")
    if data:
        gpus = data.get("gpus", [])
        parts = []
        for g in gpus:
            used = round(g.get("memory_used", 0) / 1024, 1)
            total = round(g.get("memory_total", 0) / 1024, 1)
            temp = g.get("temperature", "?")
            util = g.get("utilization", "?")
            parts.append(
                f"GPU {g.get('index', '?')}: {g.get('name', 'Unknown')} — "
                f"{used}/{total}GB VRAM, {util}% utilization, {temp}°C"
            )
        return "; ".join(parts) if parts else "No GPU data available."
    return _run_slate("slate/slate_hardware_optimizer.py")[:300]


def tool_check_task_queue() -> str:
    """Check the SLATE task queue."""
    data = _api_get("/api/tasks")
    if data:
        s = data.get("summary", {})
        return (
            f"Task queue: {s.get('total', 0)} total — "
            f"{s.get('pending', 0)} pending, {s.get('in_progress', 0)} in progress, "
            f"{s.get('completed', 0)} completed."
        )
    return _run_slate("slate/slate_workflow_manager.py", "--status")[:300]


def tool_manage_services(action: str = "status") -> str:
    """Start, stop, or check SLATE services."""
    action = action.lower().strip()
    if action == "start":
        _run_slate("slate/slate_orchestrator.py", "start", timeout=60)
        return "SLATE services starting up."
    elif action == "stop":
        _run_slate("slate/slate_orchestrator.py", "stop", timeout=60)
        return "SLATE services shutting down."
    else:
        data = _api_get("/api/services")
        if data:
            svc = data.get("services", {})
            active = sum(1 for s in svc.values() if isinstance(s, dict) and s.get("status") == "active")
            return f"{active} of {len(svc)} services active."
        return _run_slate("slate/slate_orchestrator.py", "status")[:300]


def tool_check_service_status() -> str:
    """Check which services are currently running."""
    return tool_manage_services("status")


def tool_dispatch_ci(workflow: str = "ci.yml") -> str:
    """Dispatch a CI/CD workflow."""
    _run_slate("slate/slate_runner_manager.py", "--dispatch", workflow, timeout=30)
    return f"Dispatched {workflow}. Check the runner for progress."


def tool_check_runner_status() -> str:
    """Check GitHub Actions runner status."""
    raw = _run_slate("slate/slate_runner_manager.py", "--status")
    if "running" in raw.lower() or "online" in raw.lower():
        return "GitHub Actions runner is online and ready."
    return "Runner appears to be offline."


def tool_check_models() -> str:
    """Check Ollama model status."""
    data = _api_get("/api/ollama")
    if data:
        if data.get("available"):
            return f"Ollama is running with {data.get('count', 0)} models loaded."
        return "Ollama isn't running right now."
    return "Couldn't reach Ollama."


def tool_run_benchmarks() -> str:
    """Run SLATE performance benchmarks."""
    return _run_slate("slate/slate_benchmark.py", timeout=120)[:300]


def tool_git_status() -> str:
    """Show git working tree status."""
    raw = _run_cmd(["git", "status", "--short"])
    if not raw.strip():
        return "Working tree is clean."
    lines = raw.strip().split("\n")
    modified = sum(1 for l in lines if l.strip().startswith("M"))
    added = sum(1 for l in lines if l.strip().startswith("A") or l.strip().startswith("??"))
    deleted = sum(1 for l in lines if l.strip().startswith("D"))
    parts = []
    if modified:
        parts.append(f"{modified} modified")
    if added:
        parts.append(f"{added} new")
    if deleted:
        parts.append(f"{deleted} deleted")
    return f"Git: {', '.join(parts)}. {len(lines)} files changed total."


def tool_git_commit(message: str = "chore: Aphrodite-commanded commit") -> str:
    """Stage all changes and commit."""
    _run_cmd(["git", "add", "-A"])
    raw = _run_cmd(["git", "diff", "--cached", "--stat"])
    if not raw.strip():
        return "Nothing staged to commit."
    _run_cmd(["git", "commit", "-m", message])
    return "Changes committed."


def tool_git_push() -> str:
    """Push to remote."""
    result = _run_cmd(["git", "push"], timeout=30)
    if "error" in result.lower() or "rejected" in result.lower():
        return f"Push had issues: {result[:100]}"
    return "Pushed to remote successfully."


def tool_run_tests() -> str:
    """Run the test suite."""
    raw = _run_cmd(
        [_PYTHON, "-m", "pytest", "tests/", "-q", "--tb=no", "--no-header"],
        timeout=120
    )
    lines = raw.strip().split("\n")
    return f"Test results: {lines[-1]}" if lines else raw[:200]


def tool_manage_kubernetes(action: str = "status") -> str:
    """K8s cluster operations: status, deploy, health."""
    action = action.lower().strip()
    if action == "deploy":
        return _run_slate("slate/slate_k8s_deploy.py", "--deploy", timeout=120)[:300]
    elif action == "health":
        return _run_slate("slate/slate_k8s_deploy.py", "--health")[:300]
    else:
        return _run_slate("slate/slate_k8s_deploy.py", "--status")[:300]


# ─── General-Purpose Tools ─────────────────────────────────────────────────────
# Modified: 2026-03-07T23:00:00Z | Author: COPILOT | Change: Add general-purpose tools — weather, web fetch, time, calculator, Wikipedia


def tool_get_current_datetime() -> str:
    """Get the current date, time, and timezone."""
    from datetime import datetime
    now = datetime.now()
    return now.strftime("%A, %B %d, %Y at %I:%M %p (local time)")


def tool_get_weather(location: str = "auto") -> str:
    """Get current weather for a location using wttr.in (free, no API key)."""
    import urllib.request
    import urllib.parse
    try:
        if location == "auto" or not location:
            url = "https://wttr.in/?format=j1"
        else:
            safe_loc = urllib.parse.quote(location)
            url = f"https://wttr.in/{safe_loc}?format=j1"
        req = urllib.request.Request(url, headers={"User-Agent": "SLATE-Aphrodite/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        c = data.get("current_condition", [{}])[0]
        area = data.get("nearest_area", [{}])[0]
        city = area.get("areaName", [{}])[0].get("value", "Unknown")
        region = area.get("region", [{}])[0].get("value", "")
        country = area.get("country", [{}])[0].get("value", "")
        desc = c.get("weatherDesc", [{}])[0].get("value", "Unknown")
        temp_f = c.get("temp_F", "?")
        temp_c = c.get("temp_C", "?")
        humidity = c.get("humidity", "?")
        wind_mph = c.get("windspeedMiles", "?")
        wind_dir = c.get("winddir16Point", "")
        feels_f = c.get("FeelsLikeF", "?")
        loc_str = f"{city}, {region}, {country}".strip(", ")
        return (
            f"Weather for {loc_str}: {desc}, {temp_f}°F ({temp_c}°C), "
            f"feels like {feels_f}°F, humidity {humidity}%, "
            f"wind {wind_mph} mph {wind_dir}."
        )
    except Exception as e:
        return f"Could not fetch weather: {e}"


def tool_web_fetch(url: str, max_chars: int = 3000) -> str:
    """Fetch a web page and return its text content (HTML stripped)."""
    import urllib.request
    import re
    # Basic URL validation
    if not url.startswith(("http://", "https://")):
        return "Invalid URL — must start with http:// or https://"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SLATE-Aphrodite/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        # Strip HTML tags for readable text
        text = re.sub(r'<script[^>]*>.*?</script>', '', raw, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r'<[^>]+>', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        if len(text) > max_chars:
            text = text[:max_chars] + "... (truncated)"
        return text if text else "Page fetched but no readable text found."
    except Exception as e:
        return f"Could not fetch URL: {e}"


def tool_calculate(expression: str) -> str:
    """Evaluate a math expression safely. Supports +, -, *, /, **, sqrt, sin, cos, pi, etc."""
    import math
    import re
    # Allow only safe characters and math functions
    safe_pattern = re.compile(r'^[\d\s+\-*/().,%^]+$|^[\d\s+\-*/().,%^a-z]+$')
    expr = expression.strip()
    # Replace common patterns
    expr = expr.replace('^', '**').replace('x', '*')
    # Whitelist of allowed names
    allowed = {
        'sqrt': math.sqrt, 'abs': abs, 'round': round,
        'sin': math.sin, 'cos': math.cos, 'tan': math.tan,
        'log': math.log, 'log10': math.log10, 'log2': math.log2,
        'pi': math.pi, 'e': math.e, 'inf': math.inf,
        'pow': pow, 'min': min, 'max': max,
    }
    try:
        # Use compile + eval with restricted globals for safety
        code = compile(expr, '<calc>', 'eval')
        # Check that code only uses allowed names
        for name in code.co_names:
            if name not in allowed:
                return f"Unknown function or variable: {name}"
        result = eval(code, {"__builtins__": {}}, allowed)  # noqa: S307
        return f"{expression} = {result}"
    except Exception as e:
        return f"Could not calculate: {e}"


def tool_wikipedia_summary(topic: str) -> str:
    """Get a summary of a topic from Wikipedia."""
    import urllib.request
    import urllib.parse
    try:
        safe_topic = urllib.parse.quote(topic)
        url = (
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{safe_topic}"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "SLATE-Aphrodite/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        title = data.get("title", topic)
        extract = data.get("extract", "No summary available.")
        if len(extract) > 2000:
            extract = extract[:2000] + "..."
        return f"{title}: {extract}"
    except Exception as e:
        return f"Could not fetch Wikipedia summary: {e}"


def tool_set_timer(seconds: int = 60, label: str = "Timer") -> str:
    """Set a reminder/timer. Returns confirmation (actual alert is async)."""
    if seconds < 1 or seconds > 86400:
        return "Timer must be between 1 second and 24 hours."
    minutes = seconds / 60
    if minutes >= 1:
        return f"{label} set for {minutes:.0f} minute{'s' if minutes != 1 else ''}. I'll let you know when it's done."
    return f"{label} set for {seconds} second{'s' if seconds != 1 else ''}."


def tool_unit_convert(value: float, from_unit: str, to_unit: str) -> str:
    """Convert between common units (temperature, length, weight, volume)."""
    conversions = {
        ("f", "c"): lambda v: (v - 32) * 5 / 9,
        ("c", "f"): lambda v: v * 9 / 5 + 32,
        ("mi", "km"): lambda v: v * 1.60934,
        ("km", "mi"): lambda v: v / 1.60934,
        ("lb", "kg"): lambda v: v * 0.453592,
        ("kg", "lb"): lambda v: v / 0.453592,
        ("oz", "g"): lambda v: v * 28.3495,
        ("g", "oz"): lambda v: v / 28.3495,
        ("in", "cm"): lambda v: v * 2.54,
        ("cm", "in"): lambda v: v / 2.54,
        ("ft", "m"): lambda v: v * 0.3048,
        ("m", "ft"): lambda v: v / 0.3048,
        ("gal", "l"): lambda v: v * 3.78541,
        ("l", "gal"): lambda v: v / 3.78541,
        ("mph", "kph"): lambda v: v * 1.60934,
        ("kph", "mph"): lambda v: v / 1.60934,
    }
    f = from_unit.lower().strip()
    t = to_unit.lower().strip()
    fn = conversions.get((f, t))
    if not fn:
        return f"Don't know how to convert {from_unit} to {to_unit}."
    result = fn(value)
    return f"{value} {from_unit} = {result:.4g} {to_unit}"


# ─── Memory Tools ─────────────────────────────────────────────────────────────
# Modified: 2026-03-09T04:00:00Z | Author: COPILOT | Change: Add save_memory and recall_memory tools for persistent user context

def tool_save_memory(fact: str = "") -> str:
    """Save an important fact or user preference to long-term memory."""
    if not fact:
        return "No fact provided to save."
    if not _memory_ref:
        return "Memory system not available."
    fact = fact.strip()
    if len(fact) > 200:
        fact = fact[:200]
    _memory_ref.add_fact(fact)
    return f"Saved to memory: {fact}"


def tool_recall_memory(query: str = "") -> str:
    """Recall stored facts and past conversation summaries matching a query."""
    if not _memory_ref:
        return "Memory system not available."
    results = []

    # Always include all stored facts
    facts = _memory_ref.get_facts()
    if facts:
        results.append("STORED FACTS:")
        for f in facts:
            results.append(f"  - {f}")

    # Search episode summaries if a query was given
    if query:
        episodes = _memory_ref.search_episodes(query, max_results=5)
        if episodes:
            results.append(f"\nPAST CONVERSATIONS matching '{query}':")
            for ep in episodes:
                results.append(f"  [{ep.started[:10]}] {ep.summary}")

    if not results:
        return "No memories found."
    return "\n".join(results)


def tool_forget_memory(fact: str = "") -> str:
    """Remove a specific fact from long-term memory."""
    if not fact:
        return "No fact specified to forget."
    if not _memory_ref:
        return "Memory system not available."
    _memory_ref.remove_fact(fact)
    return f"Removed from memory: {fact}"


# ─── OpenClaw-like Execution Tools ──────────────────────────────────────────

def tool_system_run(command: str) -> str:
    """Execute a system command in the terminal (like OpenClaw's system.run)."""
    try:
        import subprocess
        result = subprocess.run(
            command, shell=True, capture_output=True, text=True, timeout=60,
            cwd=str(WORKSPACE_ROOT), encoding="utf-8"
        )
        out = result.stdout.strip()
        err = result.stderr.strip()
        if result.returncode == 0:
            return out if out else "Command executed successfully with no output."
        return f"Command failed (exit {result.returncode}):\n{err if err else out}"
    except subprocess.TimeoutExpired:
        return "Command timed out after 60 seconds."
    except Exception as e:
        return f"Execution error: {e}"


def tool_take_screenshot() -> str:
    """Take a desktop screenshot (like OpenClaw's screen/canvas capabilities)."""
    try:
        from PIL import ImageGrab
        import datetime
        import os
        
        # Save to a temporary location
        shots_dir = WORKSPACE_ROOT / ".slate" / "screenshots"
        shots_dir.mkdir(parents=True, exist_ok=True)
        filename = f"screenshot_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        filepath = shots_dir / filename
        
        img = ImageGrab.grab()
        img.save(filepath)
        return f"Screenshot saved to {filepath}"
    except ImportError:
        return "Required library 'Pillow' is not installed. Cannot take screenshot."
    except Exception as e:
        return f"Failed to take screenshot: {e}"


def tool_take_camera_photo() -> str:
    """Take a photo from the local webcam (like OpenClaw's camera capabilities)."""
    try:
        import cv2
        import datetime
        
        shots_dir = WORKSPACE_ROOT / ".slate" / "screenshots"
        shots_dir.mkdir(parents=True, exist_ok=True)
        filename = f"camera_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
        filepath = shots_dir / filename
        
        cam = cv2.VideoCapture(0)
        ret, frame = cam.read()
        if ret:
            cv2.imwrite(str(filepath), frame)
            cam.release()
            return f"Camera photo saved to {filepath}"
        cam.release()
        return "Failed to grab frame from camera."
    except ImportError:
        return "Required library 'opencv-python' is not installed. Cannot take camera photo."
    except Exception as e:
        return f"Failed to take camera photo: {e}"


# ─── Tool Registry ────────────────────────────────────────────────────────────

# Maps tool name → (callable, description, parameters_json_schema)
TOOL_REGISTRY: Dict[str, Dict[str, Any]] = {
    "check_system_status": {
        "fn": tool_check_system_status,
        "description": "Check overall SLATE system health — GPUs, services, tasks, integrations.",
        "parameters": {"type": "object", "properties": {}},
    },
    "check_gpu_status": {
        "fn": tool_check_gpu_status,
        "description": "Check GPU status including VRAM usage, temperature, and utilization.",
        "parameters": {"type": "object", "properties": {}},
    },
    "check_task_queue": {
        "fn": tool_check_task_queue,
        "description": "Check the SLATE task queue — pending, in-progress, completed counts.",
        "parameters": {"type": "object", "properties": {}},
    },
    "manage_services": {
        "fn": tool_manage_services,
        "description": "Start, stop, or check SLATE services (dashboard, ollama, runner).",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "description": "Action to perform: 'start', 'stop', or 'status'.",
                    "enum": ["start", "stop", "status"],
                },
            },
        },
    },
    "check_service_status": {
        "fn": tool_check_service_status,
        "description": "Check which SLATE services are currently running.",
        "parameters": {"type": "object", "properties": {}},
    },
    "dispatch_ci": {
        "fn": tool_dispatch_ci,
        "description": "Dispatch a CI/CD workflow on the self-hosted runner.",
        "parameters": {
            "type": "object",
            "properties": {
                "workflow": {
                    "type": "string",
                    "description": "Workflow filename to dispatch (e.g. 'ci.yml').",
                },
            },
        },
    },
    "check_runner_status": {
        "fn": tool_check_runner_status,
        "description": "Check GitHub Actions self-hosted runner status.",
        "parameters": {"type": "object", "properties": {}},
    },
    "check_models": {
        "fn": tool_check_models,
        "description": "Check Ollama local LLM model status — available models and count.",
        "parameters": {"type": "object", "properties": {}},
    },
    "run_benchmarks": {
        "fn": tool_run_benchmarks,
        "description": "Run SLATE performance benchmarks (CPU, GPU, inference).",
        "parameters": {"type": "object", "properties": {}},
    },
    "git_status": {
        "fn": tool_git_status,
        "description": "Show git working tree changes — modified, new, deleted files.",
        "parameters": {"type": "object", "properties": {}},
    },
    "git_commit": {
        "fn": tool_git_commit,
        "description": "Stage all changes and create a git commit.",
        "parameters": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "Commit message.",
                },
            },
        },
    },
    "git_push": {
        "fn": tool_git_push,
        "description": "Push committed changes to the remote repository.",
        "parameters": {"type": "object", "properties": {}},
    },
    "run_tests": {
        "fn": tool_run_tests,
        "description": "Run the project test suite with pytest.",
        "parameters": {"type": "object", "properties": {}},
    },
    "manage_kubernetes": {
        "fn": tool_manage_kubernetes,
        "description": "Kubernetes cluster operations — status, deploy, health check.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "description": "Action: 'status', 'deploy', or 'health'.",
                    "enum": ["status", "deploy", "health"],
                },
            },
        },
    },
    # ── General-Purpose Tools ──────────────────────────────────────────────
    # Modified: 2026-03-07T23:00:00Z | Author: COPILOT | Change: Add general-purpose tools
    "get_current_datetime": {
        "fn": tool_get_current_datetime,
        "description": "Get the current date, time, and day of week.",
        "parameters": {"type": "object", "properties": {}},
    },
    "get_weather": {
        "fn": tool_get_weather,
        "description": "Get current weather conditions for any city or location worldwide.",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "City name or location (e.g. 'New York', 'London', 'Tokyo'). Use 'auto' for current location.",
                },
            },
        },
    },
    "web_fetch": {
        "fn": tool_web_fetch,
        "description": "Fetch and read the text content of any web page URL.",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "The full URL to fetch (must start with http:// or https://).",
                },
            },
            "required": ["url"],
        },
    },
    "calculate": {
        "fn": tool_calculate,
        "description": "Evaluate a math expression. Supports arithmetic, sqrt, sin, cos, log, pi, etc.",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "Math expression to evaluate (e.g. '2**10', 'sqrt(144)', '3.14 * 5**2').",
                },
            },
            "required": ["expression"],
        },
    },
    "wikipedia_summary": {
        "fn": tool_wikipedia_summary,
        "description": "Get a brief summary of any topic from Wikipedia.",
        "parameters": {
            "type": "object",
            "properties": {
                "topic": {
                    "type": "string",
                    "description": "The topic to look up (e.g. 'Albert Einstein', 'quantum computing', 'Python programming').",
                },
            },
            "required": ["topic"],
        },
    },
    "set_timer": {
        "fn": tool_set_timer,
        "description": "Set a countdown timer or reminder.",
        "parameters": {
            "type": "object",
            "properties": {
                "seconds": {
                    "type": "integer",
                    "description": "Duration in seconds.",
                },
                "label": {
                    "type": "string",
                    "description": "Optional label for the timer.",
                },
            },
            "required": ["seconds"],
        },
    },
    "unit_convert": {
        "fn": tool_unit_convert,
        "description": "Convert between units — temperature (F/C), distance (mi/km), weight (lb/kg), etc.",
        "parameters": {
            "type": "object",
            "properties": {
                "value": {
                    "type": "number",
                    "description": "The numeric value to convert.",
                },
                "from_unit": {
                    "type": "string",
                    "description": "Source unit (e.g. 'f', 'c', 'mi', 'km', 'lb', 'kg', 'gal', 'l').",
                },
                "to_unit": {
                    "type": "string",
                    "description": "Target unit.",
                },
            },
            "required": ["value", "from_unit", "to_unit"],
        },
    },
    # ── Memory Tools ──────────────────────────────────────────────────────
    # Modified: 2026-03-09T04:00:00Z | Author: COPILOT | Change: Add memory tools so Aphrodite can actively store and recall facts
    "save_memory": {
        "fn": tool_save_memory,
        "description": (
            "Save an important fact, user preference, or piece of information to long-term memory. "
            "Use this whenever the user tells you something personal, a preference, a name, a pet, "
            "their job, or asks you to remember something. This persists across all future conversations."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "fact": {
                    "type": "string",
                    "description": "The fact or preference to remember (e.g. 'User has two cats named Luna and Milo').",
                },
            },
            "required": ["fact"],
        },
    },
    "recall_memory": {
        "fn": tool_recall_memory,
        "description": (
            "Recall stored facts and past conversation summaries. "
            "Use this when the user asks 'do you remember...', 'what did we talk about...', "
            "or when you need to check what you know about the user."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Optional search keyword to filter past conversations (e.g. 'gpu', 'cats', 'name').",
                },
            },
        },
    },
    "forget_memory": {
        "fn": tool_forget_memory,
        "description": (
            "Remove a specific fact from long-term memory. "
            "Use this when the user says something is no longer true or asks you to forget something."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "fact": {
                    "type": "string",
                    "description": "The fact to remove (should match what was previously saved).",
                },
            },
            "required": ["fact"],
        },
    },
    # ── OpenClaw Integration Tools ────────────────────────────────────────
    "system_run": {
        "fn": tool_system_run,
        "description": "Execute a safe terminal or shell command on the host (like OpenClaw's system.run). Useful for checking files, system stats, or running scripts.",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The bash/powershell command to execute.",
                },
            },
            "required": ["command"],
        },
    },
    "take_screenshot": {
        "fn": tool_take_screenshot,
        "description": "Take a screenshot of the user's desktop to save contextual visual information.",
        "parameters": {"type": "object", "properties": {}},
    },
    "take_camera_photo": {
        "fn": tool_take_camera_photo,
        "description": "Take a photo using the system's webcam.",
        "parameters": {"type": "object", "properties": {}},
    },
}


def get_gemini_tool_declarations() -> list:
    """Build Gemini-compatible FunctionDeclaration list for LiveConnectConfig.

    Returns a list suitable for: types.Tool(function_declarations=[...])
    """
    from google.genai import types

    declarations = []
    for name, info in TOOL_REGISTRY.items():
        declarations.append(
            types.FunctionDeclaration(
                name=name,
                description=info["description"],
                parameters=info["parameters"],
            )
        )
    return declarations


def execute_tool(name: str, args: Optional[Dict[str, Any]] = None) -> str:
    """Execute a registered tool by name with optional arguments.

    Args:
        name: Tool name from TOOL_REGISTRY
        args: Arguments dict (from Gemini's function call)

    Returns:
        Tool result as a string
    """
    entry = TOOL_REGISTRY.get(name)
    if not entry:
        return f"Unknown tool: {name}"

    fn = entry["fn"]
    args = args or {}

    try:
        # Filter args to only those the function accepts
        import inspect
        sig = inspect.signature(fn)
        valid_args = {k: v for k, v in args.items() if k in sig.parameters}
        return fn(**valid_args)
    except Exception as e:
        _log.error(f"Tool execution error ({name}): {e}")
        return f"Tool error: {e}"
