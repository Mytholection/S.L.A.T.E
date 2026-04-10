import pytest
import shutil
from pathlib import Path
from slate.slate_steering import ProjectSteering, STEERING_DIR

@pytest.fixture
def steering():
    # Ensure clean state for tests
    test_steering_dir = STEERING_DIR / "test_rules"
    st = ProjectSteering(steering_dir=test_steering_dir)
    st._ensure_dir()
    
    yield st
    
    if test_steering_dir.exists():
        shutil.rmtree(test_steering_dir)

def test_read_global_rules(steering):
    assert steering.read_global_rules() == ""
    
    global_file = steering.steering_dir / "global.md"
    global_file.write_text("Always use absolute paths.")
    
    assert steering.read_global_rules() == "Always use absolute paths."

def test_read_agent_rules(steering):
    assert steering.read_agent_rules("ALPHA") == ""
    
    agent_file = steering.steering_dir / "ALPHA.md"
    agent_file.write_text("Write pythonic code.")
    
    assert steering.read_agent_rules("ALPHA") == "Write pythonic code."
    
def test_get_context_for_agent(steering):
    assert steering.get_context_for_agent("ALPHA") == ""
    
    # Setup global
    (steering.steering_dir / "global.md").write_text("Global Rule.")
    # Setup agent
    (steering.steering_dir / "ALPHA.md").write_text("Alpha Rule.")
    
    context = steering.get_context_for_agent("ALPHA")
    assert "Global Rule." in context
    assert "Alpha Rule." in context
    
    # Test beta missing agent rule but has global
    context_beta = steering.get_context_for_agent("BETA")
    assert "Global Rule." in context_beta
    assert "Alpha Rule." not in context_beta
