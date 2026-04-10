#!/usr/bin/env python3
import json
import logging
import uuid
import sys
from datetime import datetime, timezone
from dataclasses import dataclass, field
from pathlib import Path

# Add workspace to path
WORKSPACE_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(WORKSPACE_ROOT))

from slate.slate_chromadb import SlateChromaDB

logger = logging.getLogger(__name__)

@dataclass
class Memory:
    id: str
    content: str
    category: str
    timestamp: str
    metadata: dict = field(default_factory=dict)

class SlateMemory:
    """Persistent memory system backed by ChromaDB.
    
    Inspired by Windsurf's proactive queryable memory, this allows agents to store
    and recall learnings, project conventions, and user preferences across sessions.
    """
    
    COLLECTION_NAME = "slate_agent_memory"
    
    def __init__(self):
        self.db = SlateChromaDB()
        self.collection = self.db.get_or_create_collection(self.COLLECTION_NAME)

    def store(self, content: str, category: str, metadata: dict = None) -> str:
        """Store a memory with semantic embedding."""
        memory_id = str(uuid.uuid4())
        timestamp = datetime.now(timezone.utc).isoformat()
        
        meta = metadata or {}
        meta.update({
            "category": category,
            "timestamp": timestamp,
            "type": "agent_memory"
        })
        
        try:
            embedding = self.db._embed_batch([content])[0]
            
            self.collection.add(
                ids=[memory_id],
                documents=[content],
                embeddings=[embedding],
                metadatas=[meta]
            )
            logger.info(f"Stored memory {memory_id} in category {category}")
            return memory_id
        except Exception as e:
            logger.error(f"Failed to store memory: {e}")
            raise

    def recall(self, query: str, k: int = 5, category: str = None) -> list[Memory]:
        """Retrieve relevant memories using semantic search."""
        if self.collection.count() == 0:
            return []
            
        where = {"category": category} if category else None
        
        try:
            # Reusing the underlying `search` method to ensure consistent embeddings
            results = self.db.search(
                query, 
                collection_name=self.COLLECTION_NAME, 
                n_results=k, 
                where=where
            )
            
            memories = []
            for r in results:
                memories.append(Memory(
                    id=r["id"],
                    content=r["document"],
                    category=r["metadata"].get("category", "unknown"),
                    timestamp=r["metadata"].get("timestamp", ""),
                    metadata=r["metadata"]
                ))
            return memories
        except Exception as e:
            logger.error(f"Failed to recall memories: {e}")
            return []

    def forget(self, memory_id: str) -> bool:
        """Remove a specific memory by ID."""
        try:
            self.collection.delete(ids=[memory_id])
            logger.info(f"Forgot memory {memory_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to forget memory {memory_id}: {e}")
            return False

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="SLATE Agent Memory System")
    parser.add_argument("--store", type=str, help="Store a memory")
    parser.add_argument("--category", type=str, default="general", help="Category for memory")
    parser.add_argument("--recall", type=str, help="Recall memories matching query")
    parser.add_argument("--forget", type=str, help="Forget a memory by ID")
    args = parser.parse_args()
    
    mem = SlateMemory()
    
    if args.store:
        mid = mem.store(args.store, args.category)
        print(f"Stored memory: {mid}")
    elif args.recall:
        results = mem.recall(args.recall, category=args.category if args.category != "general" else None)
        print(json.dumps([r.__dict__ for r in results], indent=2))
    elif args.forget:
        mem.forget(args.forget)
        print(f"Forgot memory: {args.forget}")
    else:
        print(f"Memory collection contains {mem.collection.count()} memories.")
