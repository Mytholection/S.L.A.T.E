import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

WORKSPACE_ROOT = Path(__file__).parent.parent
EVENT_STREAM_FILE = WORKSPACE_ROOT / ".slate" / "events.jsonl"

class SlateEventStream:
    """
    Event Stream Architecture for SLATE agents.
    
    Replaces the flat, human-readable FORGE.md with a structured, queryable 
    JSONL event stream. Allows agents to reconstruct state, track history, 
    and parse previous actions programmatically.
    
    Inspired by Devin's and Cursor's structured logging.
    """
    
    def __init__(self, stream_file: Path = EVENT_STREAM_FILE):
        self.stream_file = stream_file
        self._ensure_file()
        
    def _ensure_file(self):
        self.stream_file.parent.mkdir(parents=True, exist_ok=True)
        if not self.stream_file.exists():
            self.stream_file.touch()
            
    def emit(self, agent: str, action: str, details: Dict[str, Any] = None) -> None:
        """
        Emit a structured event to the log.
        """
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "agent": agent,
            "action": action,
            "details": details or {}
        }
        
        try:
            with open(self.stream_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(event) + '\n')
        except Exception as e:
            logger.error(f"Failed to emit event: {e}")
            
    def query(self, agent: Optional[str] = None, action: Optional[str] = None, limit: int = 100) -> list[Dict[str, Any]]:
        """
        Query the event stream. Returns events matching the filters (most recent first).
        """
        if not self.stream_file.exists():
            return []
            
        events = []
        try:
            # Read all lines (could be optimized for very large files)
            with open(self.stream_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                
            # Process in reverse order to get newest first
            for line in reversed(lines):
                if not line.strip():
                    continue
                    
                try:
                    event = json.loads(line)
                    
                    # Apply filters
                    if agent and event.get("agent") != agent:
                        continue
                    if action and event.get("action") != action:
                        continue
                        
                    events.append(event)
                    
                    if len(events) >= limit:
                        break
                except json.JSONDecodeError:
                    continue
                    
            return events
        except Exception as e:
            logger.error(f"Failed to query event stream: {e}")
            return []

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="SLATE Event Stream")
    parser.add_argument("--emit", action="store_true", help="Emit a test event")
    parser.add_argument("--query", action="store_true", help="Query recent events")
    parser.add_argument("--agent", type=str, default="CLI", help="Agent name")
    parser.add_argument("--action", type=str, default="test_action", help="Action name")
    args = parser.parse_args()
    
    stream = SlateEventStream()
    
    if args.emit:
        stream.emit(args.agent, args.action, {"status": "success", "info": "CLI test"})
        print("Emitted event.")
    elif args.query:
        # Use None if it equals the default to show all unless specified
        q_agent = args.agent if args.agent != "CLI" else None
        q_action = args.action if args.action != "test_action" else None
        
        results = stream.query(agent=q_agent, action=q_action, limit=5)
        print(json.dumps(results, indent=2))
