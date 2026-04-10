import pytest
import shutil
from pathlib import Path
from slate.slate_spec_workflow import SpecWorkflow, SpecState, SPECS_DIR

@pytest.fixture
def workflow():
    wf = SpecWorkflow()
    # Ensure clean state for tests
    test_spec_dir = SPECS_DIR / "test-feature"
    if test_spec_dir.exists():
        shutil.rmtree(test_spec_dir)
    yield wf
    if test_spec_dir.exists():
        shutil.rmtree(test_spec_dir)

def test_create_spec(workflow):
    state = workflow.create_spec("test-feature", "initial idea")
    
    assert state.feature_name == "test-feature"
    assert state.phase == "requirements"
    assert state.requires_approval is True
    
    req_file = SPECS_DIR / "test-feature" / "requirements.md"
    assert req_file.exists()
    assert "initial idea" in req_file.read_text()

def test_state_transitions(workflow):
    workflow.create_spec("test-feature", "initial idea")
    
    # Try to advance without approval (should fail)
    with pytest.raises(PermissionError):
        workflow.advance_phase("test-feature")
        
    # Approve and advance
    assert workflow.approve_phase("test-feature") is True
    
    # State should update to design phase, which requires approval
    state = workflow.advance_phase("test-feature")
    assert state.phase == "design"
    assert state.requires_approval is True
    
    # Verify design file created
    design_file = SPECS_DIR / "test-feature" / "design.md"
    assert design_file.exists()

def test_getting_current_phase(workflow):
    assert workflow.get_current_phase("non-existent") == "unknown"
    workflow.create_spec("test-feature", "idea")
    assert workflow.get_current_phase("test-feature") == "requirements"
