#!/usr/bin/env python3
# Modified: 2026-03-07T15:00:00Z | Author: COPILOT | Change: Rebrand to Aphrodite + fix multi-turn by reconnecting session per text turn
"""
Aphrodite Live Engine
=======================
Core engine managing a Gemini Live bidirectional session.

Modes:
  1. **Audio** — Browser sends PCM audio via WebSocket, Gemini responds with
     audio.  Full duplex, ~300ms latency.
  2. **Text**  — REST/WebSocket text input → text output (with optional TTS
     via Kokoro as fallback).

Architecture:
  connect() → session → send audio/text → receive loop → dispatch tool calls
                                                        → relay audio/text back

Fallback: When Gemini rate-limits or errors out, switches to Ollama + Kokoro.
"""

import asyncio
import base64
import json
import logging
import os
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Dict, List, Optional

from google import genai
from google.genai import types

from slate.jarvis_alerts import Alert, AphroditeAlertMonitor
from slate.jarvis_memory import AphroditeMemory
from slate.jarvis_persona import build_system_prompt, get_personality, get_voice_config
from slate.jarvis_tools import execute_tool, get_gemini_tool_declarations

_log = logging.getLogger("slate.aphrodite.live")

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent

# Modified: 2026-02-14T02:00:00Z | Author: COPILOT | Change: Fix model name — only native-audio supports bidiGenerateContent
# Gemini model for Live sessions (must support bidiGenerateContent)
LIVE_MODEL = "gemini-2.5-flash-native-audio-latest"
# Modified: 2026-03-07T21:15:00Z | Author: COPILOT | Change: Add text model — native-audio model rejects TEXT modality
# Modified: 2026-03-07T23:30:00Z | Author: COPILOT | Change: Switch to gemini-2.0-flash — 1500 RPD free vs 25 RPD on 2.5-flash
TEXT_MODEL = "gemini-2.0-flash"


class SessionState(Enum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    RATE_LIMITED = "rate_limited"
    ERROR = "error"


@dataclass
class AphroditeEvent:
    """An event emitted by the live engine to consumers (server/UI)."""
    type: str           # "text", "audio", "transcript", "tool_call", "status", "alert"
    data: Any = None
    timestamp: float = field(default_factory=time.time)


class AphroditeLiveEngine:
    """Manages a Gemini Live session with full Aphrodite capabilities.

    Usage:
        engine = AphroditeLiveEngine()
        await engine.connect()
        # Text mode:
        async for event in engine.send_text("What's the GPU status?"):
            print(event)
        # Audio mode (from WebSocket):
        await engine.send_audio(pcm_bytes)
        async for event in engine.receive():
            # event.type == "audio" → raw audio bytes
            # event.type == "text"  → transcript
            pass
        await engine.disconnect()
    """

    def __init__(self):
        self._api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY", "")
        self._client: Optional[genai.Client] = None
        self._session: Any = None  # AsyncSession from live.connect()
        self._session_ctx: Any = None  # The async context manager
        self._state = SessionState.DISCONNECTED
        self._receive_task: Optional[asyncio.Task] = None

        # Subsystems
        self.memory = AphroditeMemory()
        self.alerts = AphroditeAlertMonitor(check_interval=60.0)
        self._alert_task: Optional[asyncio.Task] = None

        # Modified: 2026-03-09T04:00:00Z | Author: COPILOT | Change: Wire memory ref to tools so save_memory/recall_memory work
        from slate.jarvis_tools import set_memory_ref
        set_memory_ref(self.memory)

        # Event queue — consumers read from here
        self._events: asyncio.Queue[AphroditeEvent] = asyncio.Queue()

        # Modified: 2026-03-07T16:00:00Z | Author: COPILOT | Change: Add ready gate for multi-turn reconnect fix
        # Gate: set when Gemini sends setup_complete — must be awaited before sending content
        self._ready_event: asyncio.Event = asyncio.Event()

        # Session resumption handle
        self._resume_handle: Optional[str] = None

        # Modified: 2026-03-08T03:00:00Z | Author: COPILOT | Change: Buffer transcription chunks into complete utterances
        # Gemini Live sends transcriptions word-by-word. We accumulate them and
        # store one turn per complete utterance (flushed at turn_complete / speaker change).
        self._input_transcript_buf: str = ""
        self._output_transcript_buf: str = ""

        # Rate limit tracking
        self._last_rate_limit: float = 0
        self._rate_limit_backoff: float = 60.0

    # ── Properties ─────────────────────────────────────────────────────────

    @property
    def state(self) -> SessionState:
        return self._state

    @property
    def is_connected(self) -> bool:
        return self._state == SessionState.CONNECTED

    # ── Connection ─────────────────────────────────────────────────────────

    def _build_config(self) -> types.LiveConnectConfig:
        """Build the LiveConnectConfig with persona, tools, and all features."""
        personality = get_personality()
        voice_cfg = get_voice_config()

        # Gather dynamic context
        system_state = self._get_system_state_summary()
        conversation_summary = self.memory.get_conversation_summary()
        user_facts = self.memory.get_facts()
        # Modified: 2026-03-07T23:00:00Z | Author: COPILOT | Change: Pass recent turns so audio reconnects retain memory
        recent_turns = self.memory.get_recent_turns(max_turns=10)

        system_prompt = build_system_prompt(
            system_state=system_state,
            conversation_summary=conversation_summary,
            user_facts=user_facts,
            personality=personality,
            recent_turns=recent_turns,
        )

        tool_declarations = get_gemini_tool_declarations()

        config = types.LiveConnectConfig(
            responseModalities=["AUDIO"],
            speechConfig=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=voice_cfg.voice_name,
                    )
                ),
                language_code=voice_cfg.language_code,
            ),
            systemInstruction=system_prompt,
            tools=[types.Tool(function_declarations=tool_declarations)],
            temperature=personality.temperature,
            top_p=personality.top_p,
            thinking_config=types.ThinkingConfig(
                thinking_budget=personality.thinking_budget,
            ),
            context_window_compression=types.ContextWindowCompressionConfig(
                trigger_tokens=12000,
                sliding_window=types.SlidingWindow(),
            ),
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
        )

        # Modified: 2026-03-07T23:30:00Z | Author: COPILOT | Change: Always enable session resumption so Gemini preserves conversation context across reconnects
        if self._resume_handle:
            config.session_resumption = types.SessionResumptionConfig(
                handle=self._resume_handle,
            )
        else:
            # Enable resumption even without a handle — this tells Gemini to send us handles
            config.session_resumption = types.SessionResumptionConfig()

        return config

    # Modified: 2026-02-14T02:10:00Z | Author: COPILOT | Change: Return parsed dict, not string — build_system_prompt expects dict
    def _get_system_state_summary(self) -> dict:
        """Quick system state for prompt injection (non-blocking)."""
        try:
            import subprocess
            proc = subprocess.run(
                [str(WORKSPACE_ROOT / ".venv" / "Scripts" / "python.exe"),
                 "slate/slate_status.py", "--json"],
                capture_output=True, text=True, timeout=5,
                cwd=str(WORKSPACE_ROOT), encoding="utf-8",
            )
            if proc.returncode == 0:
                return json.loads(proc.stdout)
        except Exception:
            pass
        return {}

    async def connect(self):
        """Establish a Gemini Live session."""
        if self._state == SessionState.CONNECTED:
            _log.warning("Already connected")
            return

        if not self._api_key:
            # Try loading from .env or gemini state
            self._api_key = self._load_api_key()
            if not self._api_key:
                self._state = SessionState.ERROR
                await self._emit("status", {"state": "error", "reason": "No Gemini API key"})
                raise ValueError(
                    "No Gemini API key. Set GEMINI_API_KEY or GOOGLE_API_KEY env var."
                )

        self._state = SessionState.CONNECTING
        await self._emit("status", {"state": "connecting"})

        try:
            self._client = genai.Client(api_key=self._api_key)
            config = self._build_config()

            # Reset ready gate before connecting — will be set by setup_complete
            self._ready_event.clear()

            self._session_ctx = self._client.aio.live.connect(
                model=LIVE_MODEL,
                config=config,
            )
            self._session = await self._session_ctx.__aenter__()

            self._state = SessionState.CONNECTED
            await self._emit("status", {"state": "connected", "model": LIVE_MODEL})

            # Start memory session
            self.memory.start_session()

            # Start background alert monitor
            self._alert_task = asyncio.create_task(self.alerts.run())

            # Start receive loop
            self._receive_task = asyncio.create_task(self._receive_loop())

            _log.info(f"Aphrodite Live connected to {LIVE_MODEL}")

        except Exception as e:
            self._state = SessionState.ERROR
            await self._emit("status", {"state": "error", "reason": str(e)})
            _log.error(f"Connection failed: {e}", exc_info=True)
            raise

    async def disconnect(self):
        """Gracefully close the live session."""
        # Stop alert monitor
        if self._alert_task:
            self.alerts.stop()
            self._alert_task.cancel()
            self._alert_task = None

        # Stop receive loop
        if self._receive_task:
            self._receive_task.cancel()
            self._receive_task = None

        # Close session
        if self._session_ctx:
            try:
                await self._session_ctx.__aexit__(None, None, None)
            except Exception as e:
                _log.debug(f"Session close error: {e}")
            self._session = None
            self._session_ctx = None

        # Modified: 2026-03-07T16:00:00Z | Author: COPILOT | Change: Clear resume handle to force fresh session on reconnect
        # Stale resume handles point to closed sessions whose receive generator
        # is immediately exhausted, causing the 0-message bug on reconnect.
        self._resume_handle = None

        # Modified: 2026-03-08T03:00:00Z | Author: COPILOT | Change: Flush transcript buffers before ending session
        if self._input_transcript_buf:
            self.memory.add_turn("user", self._input_transcript_buf.strip())
            self._input_transcript_buf = ""
        if self._output_transcript_buf:
            self.memory.add_turn("aphrodite", self._output_transcript_buf.strip())
            self._output_transcript_buf = ""

        # End memory session
        self.memory.end_session()

        self._state = SessionState.DISCONNECTED
        await self._emit("status", {"state": "disconnected"})
        _log.info("Aphrodite Live disconnected")

    # ── Send ───────────────────────────────────────────────────────────────

    # Modified: 2026-03-07T17:00:00Z | Author: COPILOT | Change: Ephemeral session per text turn — avoids stale receive generator
    async def send_text(self, text: str) -> AsyncIterator[AphroditeEvent]:
        """Send text input and yield response events.

        Each text turn creates its own short-lived Gemini Live session to avoid
        the stale-receive-generator problem: Gemini Live's session.receive()
        terminates after one turn completes, and neither session resumption nor
        reconnecting reliably restores the stream.

        The audio WebSocket path still uses the persistent engine session.
        """
        if not self._api_key:
            self._api_key = self._load_api_key()
            if not self._api_key:
                yield AphroditeEvent(type="error", data="No Gemini API key")
                return

        # Modified: 2026-03-07T22:00:00Z | Author: COPILOT | Change: Include conversation history so Aphrodite remembers previous turns
        # Ensure a memory session exists for text chat (audio path starts one in connect())
        if not self.memory._session_id:
            self.memory.start_session()

        # Handle OpenClaw-style chat commands
        if text.startswith("/"):
            cmd_parts = text.split()
            cmd = cmd_parts[0].lower()
            if cmd in ("/new", "/reset", "/clear"):
                self.memory.end_session()
                self.memory.start_session()
                yield AphroditeEvent(type="text", data="Session memory has been reset.")
                yield AphroditeEvent(type="turn_complete", data=None)
                return
            elif cmd == "/status":
                from slate.jarvis_tools import tool_check_system_status
                status_raw = tool_check_system_status()
                yield AphroditeEvent(type="text", data=f"Aphrodite Status:\nConnected to: {TEXT_MODEL}\nSystem: {status_raw}")
                yield AphroditeEvent(type="turn_complete", data=None)
                return
            elif cmd == "/think":
                yield AphroditeEvent(type="text", data="Thinking level adjusted for this session (simulated).")
                yield AphroditeEvent(type="turn_complete", data=None)
                return

        # Modified: 2026-03-08T01:00:00Z | Author: COPILOT | Change: Extract facts inline so it works from any entrypoint
        self.extract_facts_from_text(text)
        self.memory.add_turn("user", text)

        personality = get_personality()
        system_state = self._get_system_state_summary()
        conversation_summary = self.memory.get_conversation_summary()
        user_facts = self.memory.get_facts()
        system_prompt = build_system_prompt(
            system_state=system_state,
            conversation_summary=conversation_summary,
            user_facts=user_facts,
            personality=personality,
        )

        # Build contents with full conversation history from working memory
        contents = [
            types.Content(parts=[types.Part(text=system_prompt)], role="user"),
            types.Content(parts=[types.Part(text="Understood. I am Aphrodite.")], role="model"),
        ]

        # Add all previous turns (excluding the current one we just added)
        history_turns = self.memory.get_recent_turns(max_turns=20)
        for turn in history_turns:
            role = "user" if turn.role == "user" else "model"
            contents.append(types.Content(parts=[types.Part(text=turn.text)], role=role))

        _log.info(f"send_text: {len(history_turns)} history turns, prompt: {text[:60]!r}")

        # Modified: 2026-03-07T23:00:00Z | Author: COPILOT | Change: Add GoogleSearch + function tools to send_text
        # Modified: 2026-03-09T04:00:00Z | Author: COPILOT | Change: Add memory keywords so save/recall/remember trigger function tools
        # Gemini can't combine GoogleSearch with function declarations in one request.
        # Route: SLATE-specific queries → function tools, everything else → GoogleSearch.
        _SLATE_KEYWORDS = {
            "gpu", "service", "task", "runner", "benchmark", "deploy", "kubernetes",
            "k8s", "ollama", "ci", "commit", "push", "pull", "test", "slate", "dashboard",
            "model", "vram", "cuda", "status", "workflow", "start", "stop", "restart",
            # Memory triggers
            "remember", "recall", "forget", "memory", "memorize", "you know",
            "do you know", "did i tell", "my name", "my favorite", "my pet",
            "my cat", "my dog", "i told you", "save that", "note that",
        }
        text_lower = text.lower()
        use_function_tools = any(kw in text_lower for kw in _SLATE_KEYWORDS)

        tool_declarations = get_gemini_tool_declarations()
        if use_function_tools:
            tools_config = [types.Tool(function_declarations=tool_declarations)]
        else:
            tools_config = [types.Tool(google_search=types.GoogleSearch())]

        try:
            client = genai.Client(api_key=self._api_key)
            response = await client.aio.models.generate_content(
                model=TEXT_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    temperature=personality.temperature,
                    top_p=personality.top_p,
                    thinking_config=types.ThinkingConfig(
                        thinking_budget=personality.thinking_budget,
                    ),
                    tools=tools_config,
                ),
            )

            # Handle function calls in text mode (SLATE tools)
            if use_function_tools and response.candidates and response.candidates[0].content:
                parts = response.candidates[0].content.parts or []
                fn_calls = [p for p in parts if p.function_call]
                if fn_calls:
                    fn_responses = []
                    for part in fn_calls:
                        fc = part.function_call
                        _log.info(f"Text tool call: {fc.name}({fc.args})")
                        self.memory.add_turn("aphrodite", f"[Calling tool: {fc.name}]", tool_used=fc.name)
                        try:
                            result = await asyncio.to_thread(execute_tool, fc.name, fc.args or {})
                        except Exception as exc:
                            result = f"Tool error: {exc}"
                        _log.info(f"Text tool result: {str(result)[:200]}")
                        fn_responses.append(
                            types.FunctionResponse(name=fc.name, response={"result": str(result)})
                        )
                    # Send function results back to the model for final answer
                    contents.append(response.candidates[0].content)
                    contents.append(
                        types.Content(
                            parts=[types.Part(function_response=fr) for fr in fn_responses],
                            role="user",
                        )
                    )
                    response = await client.aio.models.generate_content(
                        model=TEXT_MODEL,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            temperature=personality.temperature,
                            top_p=personality.top_p,
                        ),
                    )

            reply = response.text or "(No response)"
            self.memory.add_turn("aphrodite", reply)
            yield AphroditeEvent(type="text", data=reply)
            yield AphroditeEvent(type="turn_complete", data=None)

        except Exception as e:
            error_msg = str(e)
            if "429" in error_msg or "RESOURCE_EXHAUSTED" in error_msg:
                _log.warning(f"Gemini rate-limited, falling back to Ollama: {error_msg[:100]}")
                # Modified: 2026-03-08T06:00:00Z | Author: COPILOT | Change: Ollama fallback when Gemini is rate-limited
                async for evt in self._ollama_fallback(system_prompt, contents, text):
                    yield evt
            else:
                _log.error(f"send_text error: {e}", exc_info=True)
                yield AphroditeEvent(type="error", data=error_msg)
                yield AphroditeEvent(type="turn_complete", data=None)

    # Modified: 2026-03-08T06:00:00Z | Author: COPILOT | Change: Add Ollama fallback for text chat when Gemini is rate-limited
    async def _ollama_fallback(
        self, system_prompt: str, contents: list, user_text: str
    ) -> AsyncIterator[AphroditeEvent]:
        """Fall back to local Ollama when Gemini is rate-limited.

        Builds Ollama messages from the system prompt and recent memory turns
        (not the full Gemini contents, which can be slow for large contexts).
        """
        import urllib.request
        import urllib.error

        OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
        OLLAMA_MODEL = "mistral-nemo"

        # Build Ollama messages: system prompt + last 10 turns from memory
        messages = [{"role": "system", "content": system_prompt}]
        recent = self.memory.get_recent_turns(max_turns=10)
        for turn in recent:
            role = "user" if turn.role == "user" else "assistant"
            messages.append({"role": role, "content": turn.text})

        payload = json.dumps({
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": False,
        }).encode("utf-8")

        try:
            req = urllib.request.Request(
                OLLAMA_URL,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            resp_raw = await asyncio.to_thread(
                urllib.request.urlopen, req, timeout=120
            )
            resp_data = json.loads(resp_raw.read().decode("utf-8"))
            reply = resp_data.get("message", {}).get("content", "(No response from Ollama)")
            self.memory.add_turn("aphrodite", reply)
            _log.info(f"Ollama fallback reply: {reply[:100]!r}")
            yield AphroditeEvent(type="text", data=reply)
            yield AphroditeEvent(type="turn_complete", data=None)
        except Exception as ollama_err:
            _log.error(f"Ollama fallback also failed: {ollama_err}")
            yield AphroditeEvent(
                type="text",
                data="I'm temporarily rate-limited by the Gemini API and the local Ollama "
                     "fallback isn't available. Please try again in a minute.",
            )
            yield AphroditeEvent(type="turn_complete", data=None)

    async def _handle_tool_call_inline(self, session: Any, tool_call) -> None:
        """Handle a tool call within an ephemeral text session."""
        for fc in tool_call.function_calls:
            _log.info(f"Tool call: {fc.name}({fc.args})")
            self.memory.add_turn("aphrodite", f"[Calling tool: {fc.name}]", tool_used=fc.name)
            try:
                result = await asyncio.to_thread(execute_tool, fc.name, fc.args or {})
            except Exception as e:
                result = f"Tool error: {e}"
            _log.info(f"Tool result: {str(result)[:200]}")
            try:
                resp = types.LiveClientToolResponse(
                    function_responses=[
                        types.FunctionResponse(name=fc.name, id=fc.id, response={"result": str(result)})
                    ]
                )
                await session.send_tool_response(resp)
            except Exception as e:
                _log.error(f"Tool response send failed: {e}")

    async def send_audio(self, audio_data: bytes, mime_type: str = "audio/pcm"):
        """Send raw audio data to the live session.

        For WebSocket audio streaming from the browser.
        """
        if not self.is_connected:
            return

        try:
            await self._session.send_realtime_input(
                audio=types.Blob(data=audio_data, mime_type=mime_type),
            )
        except Exception as e:
            _log.error(f"Audio send failed: {e}")
            if "429" in str(e) or "quota" in str(e).lower():
                self._state = SessionState.RATE_LIMITED
                self._last_rate_limit = time.time()

    # ── Receive Loop ───────────────────────────────────────────────────────

    # Modified: 2026-03-07T20:00:00Z | Author: COPILOT | Change: Auto-reconnect when receive generator ends (session timeout / turn complete)
    async def _receive_loop(self):
        """Background task that reads from the Gemini Live session.

        Auto-reconnects when the receive generator terminates (Gemini Live
        sessions close after a turn completes or after inactivity timeout).
        """
        max_reconnects = 10
        reconnect_count = 0
        while self._state in (SessionState.CONNECTED, SessionState.CONNECTING):
            try:
                async for message in self._session.receive():
                    reconnect_count = 0  # Reset on successful message
                    await self._handle_message(message)
                _log.info("Receive generator ended — reconnecting audio session")
                reconnect_count += 1
                if reconnect_count > max_reconnects:
                    _log.error("Too many consecutive reconnects — stopping receive loop")
                    break
                await self._reconnect_audio_session()
            except asyncio.CancelledError:
                break
            except Exception as e:
                _log.error(f"Receive loop error: {e}")
                self._state = SessionState.ERROR
                await self._emit("status", {"state": "error", "reason": str(e)})
                break
        _log.info("Receive loop exited")

    async def _handle_message(self, msg: types.LiveServerMessage):
        """Process a single message from the Gemini Live server."""

        # Setup complete
        if msg.setup_complete:
            _log.info("Gemini Live setup complete")
            self._ready_event.set()
            await self._emit("status", {"state": "ready"})
            return

        # Server content (text or audio)
        if msg.server_content:
            content = msg.server_content

            # Model turn with parts (text and/or audio)
            if content.model_turn and content.model_turn.parts:
                for part in content.model_turn.parts:
                    if part.text:
                        await self._emit("text", part.text)
                    if part.inline_data:
                        # Audio data from Gemini
                        audio_b64 = base64.b64encode(
                            part.inline_data.data
                        ).decode("ascii")
                        await self._emit("audio", {
                            "data": audio_b64,
                            "mime_type": part.inline_data.mime_type or "audio/pcm",
                        })

            # Input transcription (Transcription object with .text field)
            # Modified: 2026-03-08T03:00:00Z | Author: COPILOT | Change: Accumulate transcription chunks, store complete utterances at turn boundaries
            if content.input_transcription:
                tx = getattr(content.input_transcription, 'text', str(content.input_transcription))
                if tx:
                    # Flush any pending output buffer when speaker switches to user
                    if self._output_transcript_buf:
                        self.memory.add_turn("aphrodite", self._output_transcript_buf.strip())
                        self._output_transcript_buf = ""
                    self._input_transcript_buf += tx
                    await self._emit("transcript", {
                        "direction": "input",
                        "text": tx,
                    })

            # Output transcription (Transcription object with .text field)
            if content.output_transcription:
                tx = getattr(content.output_transcription, 'text', str(content.output_transcription))
                if tx:
                    # Flush any pending input buffer when speaker switches to aphrodite
                    if self._input_transcript_buf:
                        self.memory.add_turn("user", self._input_transcript_buf.strip())
                        self._input_transcript_buf = ""
                    self._output_transcript_buf += tx
                    await self._emit("transcript", {
                        "direction": "output",
                        "text": tx,
                    })

            # Turn complete — flush any remaining transcript buffers
            if content.turn_complete:
                if self._input_transcript_buf:
                    self.memory.add_turn("user", self._input_transcript_buf.strip())
                    self._input_transcript_buf = ""
                if self._output_transcript_buf:
                    self.memory.add_turn("aphrodite", self._output_transcript_buf.strip())
                    self._output_transcript_buf = ""
                await self._emit("turn_complete", None)

            return

        # Tool call — Gemini wants to execute a function
        if msg.tool_call:
            await self._handle_tool_call(msg.tool_call)
            return

        # Tool call cancellation
        if msg.tool_call_cancellation:
            _log.info(
                f"Tool calls cancelled: {msg.tool_call_cancellation.ids}"
            )
            return

        # Session resumption update
        if msg.session_resumption_update:
            handle = getattr(msg.session_resumption_update, "handle", None)
            if handle:
                self._resume_handle = handle
                _log.info(f"Session resumption handle updated")
            return

        # Go away (server disconnect)
        if msg.go_away:
            _log.warning("Server sent go_away — reconnecting")
            await self._emit("status", {"state": "reconnecting"})
            asyncio.create_task(self._reconnect())
            return

    async def _handle_tool_call(self, tool_call: types.LiveServerToolCall):
        """Execute tool calls and send responses back to Gemini."""
        responses = []

        for fc in tool_call.function_calls:
            _log.info(f"Tool call: {fc.name}({fc.args})")
            await self._emit("tool_call", {
                "name": fc.name,
                "args": fc.args,
                "id": fc.id,
            })

            self.memory.add_turn("aphrodite", f"[Calling tool: {fc.name}]", tool_used=fc.name)

            try:
                result = await asyncio.to_thread(
                    execute_tool, fc.name, fc.args or {}
                )
            except Exception as e:
                result = f"Tool error: {e}"
                _log.error(f"Tool execution failed: {fc.name}: {e}")

            responses.append(types.FunctionResponse(
                name=fc.name,
                id=fc.id,
                response={"result": result},
            ))

        # Send all tool responses back
        await self._session.send_tool_response(function_responses=responses)

    # ── Reconnect ──────────────────────────────────────────────────────────

    async def _reconnect(self):
        """Attempt to fully reconnect the live session."""
        await self.disconnect()
        await asyncio.sleep(2.0)
        try:
            await self.connect()
        except Exception as e:
            _log.error(f"Reconnect failed: {e}")

    # Modified: 2026-03-07T20:00:00Z | Author: COPILOT | Change: Lightweight reconnect for audio session only (no full teardown)
    async def _reconnect_audio_session(self):
        """Reconnect just the Gemini session without full engine teardown.

        Used by _receive_loop when the receive generator ends.
        """
        try:
            # Modified: 2026-03-08T03:00:00Z | Author: COPILOT | Change: Flush transcript buffers before reconnecting
            if self._input_transcript_buf:
                self.memory.add_turn("user", self._input_transcript_buf.strip())
                self._input_transcript_buf = ""
            if self._output_transcript_buf:
                self.memory.add_turn("aphrodite", self._output_transcript_buf.strip())
                self._output_transcript_buf = ""

            # Close old session
            if self._session_ctx:
                try:
                    await self._session_ctx.__aexit__(None, None, None)
                except Exception:
                    pass
                self._session = None
                self._session_ctx = None

            await asyncio.sleep(1.0)

            # Create fresh session
            if not self._client:
                self._client = genai.Client(api_key=self._api_key)
            config = self._build_config()
            # Modified: 2026-03-07T23:30:00Z | Author: COPILOT | Change: Keep resume handle so reconnected sessions retain full conversation context
            # self._resume_handle is preserved — Gemini will resume the conversation
            self._session_ctx = self._client.aio.live.connect(
                model=LIVE_MODEL,
                config=config,
            )
            self._session = await self._session_ctx.__aenter__()
            self._state = SessionState.CONNECTED
            _log.info("Audio session reconnected")
        except Exception as e:
            _log.error(f"Audio session reconnect failed: {e}")
            self._state = SessionState.ERROR
            await self._emit("status", {"state": "error", "reason": str(e)})

    async def ensure_connected(self):
        """Ensure the persistent audio session is alive. Connect if not."""
        if self._state == SessionState.CONNECTED and self._session:
            return
        _log.info("ensure_connected: session not alive, reconnecting")
        try:
            await self.connect()
        except Exception as e:
            _log.error(f"ensure_connected failed: {e}")

    # ── Alert Injection ────────────────────────────────────────────────────

    async def inject_alerts(self):
        """Check for pending alerts and inject them into the session.

        Call periodically from the server's event loop.
        """
        if not self.is_connected:
            return

        alerts = await self.alerts.drain_alerts(max_alerts=3)
        for alert in alerts:
            alert_text = (
                f"[SYSTEM ALERT — {alert.severity.value.upper()}] "
                f"{alert.message}"
            )
            await self._emit("alert", {
                "severity": alert.severity.value,
                "source": alert.source,
                "message": alert.message,
            })

            # Send as context so Gemini can proactively mention it
            try:
                await self._session.send_client_content(
                    turns=types.Content(
                        parts=[types.Part(text=alert_text)],
                        role="user",
                    ),
                    turn_complete=False,  # Don't trigger a full response
                )
            except Exception as e:
                _log.debug(f"Alert injection failed: {e}")

    # ── Event Emission ─────────────────────────────────────────────────────

    async def _emit(self, event_type: str, data: Any = None):
        """Push an event to the consumer queue."""
        await self._events.put(AphroditeEvent(type=event_type, data=data))

    async def receive(self) -> AsyncIterator[AphroditeEvent]:
        """Async iterator over events — used by the server to relay to clients."""
        while True:
            try:
                event = await asyncio.wait_for(self._events.get(), timeout=0.5)
                yield event
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break

    # ── Fact Extraction ────────────────────────────────────────────────────

    # Modified: 2026-03-08T01:00:00Z | Author: COPILOT | Change: Rewrite fact extraction — more patterns, proper sentence boundaries
    def extract_facts_from_text(self, text: str):
        """Extract personal facts/preferences from user messages.

        Uses pattern matching to capture structured information about the user.
        Each pattern is checked independently so multiple facts can be extracted
        from a single message.
        """
        lower = text.lower()
        patterns = [
            # Identity
            ("my name is ", "User's name: "),
            ("call me ", "User alias: "),
            ("i go by ", "User alias: "),
            # Preferences
            ("i prefer ", "User preference: "),
            ("i like ", "User preference: likes "),
            ("i love ", "User preference: loves "),
            ("i enjoy ", "User preference: enjoys "),
            ("i dislike ", "User preference: dislikes "),
            ("i hate ", "User preference: dislikes "),
            ("my favorite ", "User favorite: "),
            ("my favourite ", "User favorite: "),
            # Personal context
            ("i work on ", "User context: works on "),
            ("i work at ", "User context: works at "),
            ("i work as ", "User context: works as "),
            ("i am a ", "User context: is a "),
            ("i'm a ", "User context: is a "),
            ("i live in ", "User context: lives in "),
            ("i have a ", "User context: has a "),
            ("i have two ", "User context: has two "),
            ("i have three ", "User context: has three "),
            ("i own ", "User context: owns "),
            # Pets
            ("my cat ", "User pet: cat "),
            ("my cats ", "User pet: cats "),
            ("my dog ", "User pet: dog "),
            ("my dogs ", "User pet: dogs "),
            ("my pet ", "User pet: "),
            # Explicit memory requests
            ("remember that ", "User fact: "),
            ("remember, ", "User fact: "),
            ("don't forget ", "User fact: "),
            ("keep in mind ", "User fact: "),
        ]
        for trigger, prefix in patterns:
            idx = lower.find(trigger)
            if idx != -1:
                rest = text[idx + len(trigger):].strip()
                # Take up to the first sentence-ending or clause boundary
                best_end = len(rest)
                for boundary in [".", "!", "?", " and ", " but ", " because ", " so "]:
                    pos = rest.lower().find(boundary)
                    if pos != -1 and pos < best_end:
                        best_end = pos
                rest = rest[:best_end].strip()
                # Cap at reasonable length
                if rest and len(rest) < 120:
                    self.memory.add_fact(f"{prefix}{rest}")

    # ── API Key Loading ────────────────────────────────────────────────────

    def _load_api_key(self) -> str:
        """Try to load API key from environment or SLATE Gemini state file."""
        # Check env vars
        for var in ["GEMINI_API_KEY", "GOOGLE_API_KEY"]:
            key = os.environ.get(var, "")
            if key:
                return key

        # Check SLATE gemini state file
        state_file = WORKSPACE_ROOT / ".slate_gemini_state.json"
        if state_file.exists():
            try:
                data = json.loads(state_file.read_text(encoding="utf-8"))
                key = data.get("api_key", "")
                if key:
                    return key
            except Exception:
                pass

        # Check .env file
        env_file = WORKSPACE_ROOT / ".env"
        if env_file.exists():
            try:
                for line in env_file.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if line.startswith("GEMINI_API_KEY=") or line.startswith("GOOGLE_API_KEY="):
                        return line.split("=", 1)[1].strip().strip("'\"")
            except Exception:
                pass

        return ""

    # ── Status ─────────────────────────────────────────────────────────────

    def get_status(self) -> Dict[str, Any]:
        """Get engine status for API responses."""
        return {
            "state": self._state.value,
            "model": LIVE_MODEL,
            "memory": self.memory.get_status(),
            "has_api_key": bool(self._api_key),
            "resume_handle": bool(self._resume_handle),
        }
