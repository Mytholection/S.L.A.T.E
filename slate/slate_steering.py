import os
import glob
from pathlib import Path
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

WORKSPACE_ROOT = Path(__file__).parent.parent
STEERING_DIR = WORKSPACE_ROOT / ".slate" / "steering"

class ProjectSteering:
    """
    Manages custom steering instructions for the SLATE workspace.
    
    Inspired by Cursor's .cursorrules and Windsurf's .windsurfrules, 
    but generalized to support multiple modular `.slate` rule files for 
    different agents and components within the `.slate/steering` directory.
    """
    
    def __init__(self, steering_dir: Path = STEERING_DIR):
        self.steering_dir = steering_dir
        
    def _ensure_dir(self):
        self.steering_dir.mkdir(parents=True, exist_ok=True)
        
    def read_global_rules(self) -> str:
        """Read the global project steering file (.slate/steering/global.md)."""
        global_file = self.steering_dir / "global.md"
        if not global_file.exists():
            return ""
        try:
            return global_file.read_text(encoding="utf-8").strip()
        except Exception as e:
            logger.error(f"Failed to read global steering rules: {e}")
            return ""

    def read_agent_rules(self, agent_name: str) -> str:
        """Read agent-specific steering rules (e.g., .slate/steering/ALPHA.md)."""
        agent_file = self.steering_dir / f"{agent_name.upper()}.md"
        if not agent_file.exists():
            return ""
        try:
            return agent_file.read_text(encoding="utf-8").strip()
        except Exception as e:
            logger.error(f"Failed to read agent steering rules for {agent_name}: {e}")
            return ""
            
    def get_context_for_agent(self, agent_name: str) -> str:
        """
        Synthesize all relevant steering context for an agent.
        Returns the combined rules in a prompt-friendly format.
        """
        parts = []
        
        global_rules = self.read_global_rules()
        if global_rules:
            parts.append(f"--- GLOBAL PROJECT RULES ---\n{global_rules}\n")
            
        agent_rules = self.read_agent_rules(agent_name)
        if agent_rules:
            parts.append(f"--- AGENT SPECIFIC RULES ({agent_name}) ---\n{agent_rules}\n")
            
        return "\n".join(parts) if parts else ""

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="SLATE Project Steering")
    parser.add_argument("--agent", type=str, help="Agent name to fetch rules for")
    args = parser.parse_args()
    
    steering = ProjectSteering()
    
    if args.agent:
        context = steering.get_context_for_agent(args.agent)
        if context:
            print(f"Context for {args.agent}:\n{context}")
        else:
            print(f"No steering context found for {args.agent}.")
    else:
        print("Steering directory:", steering.steering_dir)
