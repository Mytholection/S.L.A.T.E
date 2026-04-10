import pytest
import tempfile
from pathlib import Path
from slate.slate_workflow_manager import SlateWorkflowManager

@pytest.fixture
def workflow_manager():
    return SlateWorkflowManager()

def test_verify_todos_complete_success(workflow_manager):
    # Create a temporary clean file
    with tempfile.NamedTemporaryFile(mode='w+', delete=False, suffix='.py') as f:
        f.write("def my_func():\n    pass\n")
        temp_path = f.name
        
    try:
        result = workflow_manager.verify_todos_complete([temp_path])
        assert result["passed"] is True
        assert len(result["unresolved_todos"]) == 0
    finally:
        Path(temp_path).unlink()

def test_verify_todos_complete_failure(workflow_manager):
    # Create temporary file with unresolved TODO and FIXME
    with tempfile.NamedTemporaryFile(mode='w+', delete=False, suffix='.py') as f:
        f.write("def my_func():\n    # TODO: implement this\n    # FIXME: broken\n    pass\n")
        temp_path = f.name
        
    try:
        result = workflow_manager.verify_todos_complete([temp_path])
        assert result["passed"] is False
        assert len(result["unresolved_todos"]) == 2
        
        todos = result["unresolved_todos"]
        assert todos[0]["line"] == 2
        assert "TODO: implement this" in todos[0]["content"]
        
        assert todos[1]["line"] == 3
        assert "FIXME: broken" in todos[1]["content"]
    finally:
        Path(temp_path).unlink()

def test_verify_todos_complete_missing_file(workflow_manager):
    # Should ignore missing files and pass
    result = workflow_manager.verify_todos_complete(["/path/does/not/exist.py"])
    assert result["passed"] is True
