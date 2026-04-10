import pytest
import shutil
import json
from pathlib import Path
from slate.slate_event_stream import SlateEventStream

@pytest.fixture
def stream():
    # Ensure clean state for tests
    test_stream_file = Path(__file__).parent / ".test_events.jsonl"
    st = SlateEventStream(stream_file=test_stream_file)
    
    yield st
    
    if test_stream_file.exists():
        test_stream_file.unlink()

def test_emit_and_query(stream):
    # Emit an event
    stream.emit(agent="ALPHA", action="commit_code", details={"files": ["test.py"]})
    
    # Query all
    results = stream.query()
    assert len(results) == 1
    
    event = results[0]
    assert event['agent'] == "ALPHA"
    assert event['action'] == "commit_code"
    assert event['details'] == {"files": ["test.py"]}
    assert "timestamp" in event

def test_query_filters(stream):
    # Emit multiple events
    stream.emit(agent="ALPHA", action="commit_code")
    stream.emit(agent="BETA", action="run_tests")
    stream.emit(agent="BETA", action="report_coverage")
    
    # Filter by agent
    alpha_events = stream.query(agent="ALPHA")
    assert len(alpha_events) == 1
    
    beta_events = stream.query(agent="BETA")
    assert len(beta_events) == 2
    
    # Filter by action
    test_events = stream.query(action="run_tests")
    assert len(test_events) == 1
    
    # Filter by agent and action
    specific_events = stream.query(agent="BETA", action="report_coverage")
    assert len(specific_events) == 1

def test_query_limit_and_order(stream):
    for i in range(5):
        stream.emit(agent="ALPHA", action=f"step_{i}")
        
    results = stream.query(limit=2)
    assert len(results) == 2
    
    # Newest first
    assert results[0]['action'] == "step_4"
    assert results[1]['action'] == "step_3"
