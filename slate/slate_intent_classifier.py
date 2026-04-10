import json
import logging
from typing import Dict, Any, List

# In a real environment, this might be imported if unified_ai_backend handles the classification directly
# from slate.unified_ai_backend import UnifiedAIBackend

logger = logging.getLogger(__name__)

class IntentClassifier:
    """
    LLM-powered intent classifier for agent routing.
    
    Replaces keyword matching with confidence-based routing, inspired by Kiro's
    Mode Classifier. Determines which SLATE agent should handle a user request.
    """
    
    AGENT_ROLES = {
        "ALPHA": "Coding agent - implements features, fixes bugs, builds components.",
        "BETA": "Testing agent - validates, verifies, runs coverage analysis.",
        "GAMMA": "Planning agent - analyzes codebases, creates plans, researches.",
        "DELTA": "Integration agent - manages SDK integrations, MCP server configurations.",
        "COPILOT": "Full orchestration - complex multi-step tasks, ambiguous requests.",
    }

    def __init__(self):
        # We simulate the backend for the purpose of the architecture
        # self.backend = UnifiedAIBackend()
        pass
        
    def classify(self, user_message: str, conversation_history: List[Dict[str, str]] = None) -> Dict[str, float]:
        """
        Returns confidence scores for each agent role based on the user_message.
        
        Uses vLLM (e.g. Qwen2.5-Coder-32B) for fast, zero-cost local classification.
        For the purpose of this implementation, we simulate the LLM response with basic
        heuristics, but in production, this calls `backend.generate(task_type="classification", ...)`.
        """
        logger.info(f"Classifying intent for message: {user_message[:50]}...")
        
        # Simulate LLM classification logic based on keywords for demonstration
        # In a real SLATE system, this would be:
        # result = self.backend.generate(task_type="classification", prompt=...)
        # return json.loads(result)
        
        msg_lower = user_message.lower()
        scores = {
            "ALPHA": 0.0,
            "BETA": 0.0,
            "GAMMA": 0.0,
            "DELTA": 0.0,
            "COPILOT": 0.0
        }
        
        if any(word in msg_lower for word in ["implement", "code", "build", "fix"]):
            scores["ALPHA"] += 0.6
        if any(word in msg_lower for word in ["test", "validate", "verify", "coverage"]):
            scores["BETA"] += 0.6
        if any(word in msg_lower for word in ["analyze", "plan", "research", "document", "spec"]):
            scores["GAMMA"] += 0.6
        if any(word in msg_lower for word in ["claude", "mcp", "sdk", "integration"]):
            scores["DELTA"] += 0.6
            
        # Add some base probability for copilot on long/complex messages
        if len(user_message.split()) > 20:
            scores["COPILOT"] += 0.4
            
        # Normalize (simplified)
        total = sum(scores.values()) or 1.0
        if total > 0:
            scores = {k: v / total for k, v in scores.items()}
            
        return scores

    def route(self, scores: Dict[str, float], threshold: float = 0.5) -> str:
        """
        Route to agent based on confidence scores.
        Falls back to COPILOT for ambiguous requests (no score > threshold).
        """
        if not scores:
            return "COPILOT"
            
        best_agent = max(scores.items(), key=lambda x: x[1])
        
        if best_agent[1] >= threshold:
            logger.info(f"Routing to {best_agent[0]} with confidence {best_agent[1]}")
            return best_agent[0]
            
        logger.info(f"Ambiguous request (max confidence {best_agent[1]} < {threshold}). Falling back to COPILOT.")
        return "COPILOT"

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--classify", type=str, required=True, help="Message to classify")
    args = parser.parse_args()
    
    classifier = IntentClassifier()
    scores = classifier.classify(args.classify)
    agent = classifier.route(scores)
    
    print(json.dumps({
        "scores": scores,
        "routed_agent": agent
    }, indent=2))
