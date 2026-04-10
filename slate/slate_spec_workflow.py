import os
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

WORKSPACE_ROOT = Path(__file__).parent.parent
SPECS_DIR = WORKSPACE_ROOT / ".slate" / "specs"

@dataclass
class SpecState:
    feature_name: str
    phase: str
    created_at: str
    updated_at: str
    requires_approval: bool = False
    approved_phases: List[str] = field(default_factory=list)

class SpecWorkflow:
    """State machine for feature development.
    
    Inspired by Kiro's 3-phase spec workflow with mandatory user approval gates.
    The phases are: requirements -> design -> tasks -> execute
    """
    
    PHASES = ['requirements', 'design', 'tasks', 'execute']
    
    def __init__(self):
        SPECS_DIR.mkdir(parents=True, exist_ok=True)
        
    def _get_spec_dir(self, feature_name: str) -> Path:
        """Get the directory for a specific feature spec."""
        # Sanitize feature name
        safe_name = "".join([c if c.isalnum() else "-" for c in feature_name]).lower()
        safe_name = "-".join([part for part in safe_name.split("-") if part])
        return SPECS_DIR / safe_name
        
    def _get_state_file(self, feature_name: str) -> Path:
        return self._get_spec_dir(feature_name) / "state.json"
        
    def _save_state(self, state: SpecState) -> None:
        state_file = self._get_state_file(state.feature_name)
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state.updated_at = datetime.now(timezone.utc).isoformat()
        state_file.write_text(json.dumps(state.__dict__, indent=2))
        
    def _load_state(self, feature_name: str) -> Optional[SpecState]:
        state_file = self._get_state_file(feature_name)
        if not state_file.exists():
            return None
        data = json.loads(state_file.read_text())
        return SpecState(**data)

    def create_spec(self, feature_name: str, initial_idea: str) -> SpecState:
        """Initialize a new feature spec."""
        spec_dir = self._get_spec_dir(feature_name)
        
        if spec_dir.exists():
            logger.warning(f"Spec '{feature_name}' already exists.")
            return self._load_state(feature_name)
            
        spec_dir.mkdir(parents=True)
        
        # Create initial requirements.md placeholder
        req_file = spec_dir / "requirements.md"
        req_file.write_text(f"# Requirements: {feature_name}\n\n**Initial Idea:** {initial_idea}\n")
        
        state = SpecState(
            feature_name=feature_name,
            phase='requirements',
            created_at=datetime.now(timezone.utc).isoformat(),
            updated_at=datetime.now(timezone.utc).isoformat(),
            requires_approval=True
        )
        self._save_state(state)
        return state

    def request_approval(self, feature_name: str) -> bool:
        """Mark the current phase as awaiting approval."""
        state = self._load_state(feature_name)
        if not state:
            raise ValueError(f"Spec '{feature_name}' not found.")
            
        if state.phase == 'execute':
            logger.info("Nothing to approve in execute phase.")
            return False
            
        state.requires_approval = True
        self._save_state(state)
        return True

    def approve_phase(self, feature_name: str) -> bool:
        """Approve the current phase."""
        state = self._load_state(feature_name)
        if not state:
            raise ValueError(f"Spec '{feature_name}' not found.")
            
        if not state.requires_approval:
            logger.info(f"Phase {state.phase} doesn't require approval currently.")
            return False
            
        if state.phase not in state.approved_phases:
            state.approved_phases.append(state.phase)
            
        state.requires_approval = False
        self._save_state(state)
        return True

    def advance_phase(self, feature_name: str) -> SpecState:
        """Move to the next phase, if the current one is approved."""
        state = self._load_state(feature_name)
        if not state:
            raise ValueError(f"Spec '{feature_name}' not found.")
            
        if state.requires_approval:
            raise PermissionError(f"Cannot advance phase. {state.phase} phase requires approval.")
            
        current_idx = self.PHASES.index(state.phase)
        if current_idx < len(self.PHASES) - 1:
            next_phase = self.PHASES[current_idx + 1]
            state.phase = next_phase
            
            # Setup templates for new phase
            spec_dir = self._get_spec_dir(feature_name)
            if next_phase == 'design':
                (spec_dir / "design.md").write_text(f"# Design: {feature_name}\n\nArchitecture, data models, API contract.\n")
            elif next_phase == 'tasks':
                (spec_dir / "tasks.md").write_text(f"# Tasks: {feature_name}\n\n- [ ] Task 1 (ref: req-1)\n")
                
            state.requires_approval = next_phase != 'execute'
            self._save_state(state)
            
        return state

    def get_current_phase(self, feature_name: str) -> str:
        state = self._load_state(feature_name)
        return state.phase if state else "unknown"

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--create", type=str, help="Create a spec")
    parser.add_argument("--approve", type=str, help="Approve current phase")
    parser.add_argument("--advance", type=str, help="Advance to next phase")
    parser.add_argument("--idea", type=str, default="A new awesome feature", help="Initial idea")
    
    args = parser.parse_args()
    workflow = SpecWorkflow()
    
    if args.create:
        state = workflow.create_spec(args.create, args.idea)
        print(f"Created: {state}")
    elif args.approve:
        success = workflow.approve_phase(args.approve)
        print(f"Approved: {success}")
    elif args.advance:
        try:
            state = workflow.advance_phase(args.advance)
            print(f"Advanced to: {state.phase}")
        except Exception as e:
            print(f"Error: {e}")
