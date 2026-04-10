import pytest
import sqlite3
import os
from unittest.mock import MagicMock, patch
from slate.slate_memory import SlateMemory, Memory

@pytest.fixture
def mock_chromadb():
    # Use patch to replace the actual SlateChromaDB instantiation with a mock
    with patch('slate.slate_memory.SlateChromaDB') as mock_db_class:
        mock_db_instance = MagicMock()
        mock_db_class.return_value = mock_db_instance
        
        # Mock the embed_batch to return a dummy embedding
        mock_db_instance._embed_batch.return_value = [[0.1] * 768]
        
        # Mock the get_or_create_collection
        mock_collection = MagicMock()
        mock_db_instance.get_or_create_collection.return_value = mock_collection
        mock_collection.count.return_value = 1
        
        yield mock_db_instance

def test_store_memory(mock_chromadb):
    memory = SlateMemory()
    memory_id = memory.store("Always use Pytest", "testing")
    
    assert memory_id is not None
    mock_chromadb._embed_batch.assert_called_once_with(["Always use Pytest"])
    memory.collection.add.assert_called_once()
    args, kwargs = memory.collection.add.call_args
    
    assert kwargs['documents'] == ["Always use Pytest"]
    assert kwargs['metadatas'][0]['category'] == "testing"

def test_recall_memory(mock_chromadb):
    memory = SlateMemory()
    
    # Mock search results
    mock_chromadb.search.return_value = [{
        "id": "123",
        "document": "Always use Pytest",
        "metadata": {"category": "testing", "timestamp": "2026-03-25T14:00:00Z"},
        "score": 0.95
    }]
    
    results = memory.recall("testing framework", category="testing")
    
    assert len(results) == 1
    assert isinstance(results[0], Memory)
    assert results[0].content == "Always use Pytest"
    assert results[0].category == "testing"
    
def test_forget_memory(mock_chromadb):
    memory = SlateMemory()
    result = memory.forget("123")
    assert result is True
    memory.collection.delete.assert_called_once_with(ids=["123"])
