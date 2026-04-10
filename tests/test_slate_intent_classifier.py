import pytest
from slate.slate_intent_classifier import IntentClassifier

def test_intent_classification():
    classifier = IntentClassifier()

    # Test ALPHA routing
    scores = classifier.classify("Please implement a new code feature to fix the bug.")
    assert "ALPHA" in scores
    assert classifier.route(scores) == "ALPHA"

    # Test BETA routing
    scores = classifier.classify("Run the test suite and check test coverage.")
    assert "BETA" in scores
    assert classifier.route(scores) == "BETA"
    
    # Test GAMMA routing
    scores = classifier.classify("Research and analyze the system to plan the next spec.")
    assert "GAMMA" in scores
    assert classifier.route(scores) == "GAMMA"

    # Test DELTA routing
    scores = classifier.classify("Integrate the new Claude MCP SDK.")
    assert "DELTA" in scores
    assert classifier.route(scores) == "DELTA"
    
    # Test COPILOT fallback (low confidence / long string)
    long_ambiguous_msg = "Hello could you help me figure out what is wrong with the thing that is not working? " * 10
    scores = classifier.classify(long_ambiguous_msg)
    assert classifier.route(scores) == "COPILOT"

    # Test empty routing
    assert classifier.route({}) == "COPILOT"
