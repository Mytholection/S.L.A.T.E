import pytest
import json
from slate.slate_think_gate import ThinkGate, ThinkResult

def test_think_gate_require_think():
    gate = ThinkGate()
    assert gate.require_think_before('git') is True
    assert gate.require_think_before('multi_file_edit') is True
    assert gate.require_think_before('completion') is True
    assert gate.require_think_before('error_recovery') is True
    assert gate.require_think_before('random_action') is False

def test_think_gate_checkpoint():
    gate = ThinkGate()
    result = gate.checkpoint("git", "Commit fixing 5 files")
    
    assert isinstance(result, ThinkResult)
    assert result.decision_type == "git"
    assert result.confidence_score == 0.0
    assert result.decision == "Pending Execution (requires LLM completion)"
    assert result.reasoning_log == "Thinking initiated..."
    assert hasattr(result, 'timestamp')

def test_think_result_serialization():
    result = ThinkResult(
        decision_type="completion",
        decision="All tests passed, ending task",
        confidence_score=0.99,
        reasoning_log="I checked the unit tests and ran the integration tests."
    )
    
    # Must be JSON serializable
    json_str = json.dumps(result.__dict__)
    assert "completion" in json_str
    assert "0.99" in json_str
