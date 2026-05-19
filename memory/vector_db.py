import os
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
import chromadb
from fastembed import TextEmbedding

class VectorDB:
    def __init__(self):
        self.base_dir = Path(__file__).resolve().parent.parent
        self.db_path = self.base_dir / "memory" / "chroma_db"
        
        # Initialize ChromaDB
        self.client = chromadb.PersistentClient(path=str(self.db_path))
        
        # Initialize FastEmbed (lightweight CPU embeddings)
        # Model: all-MiniLM-L6-v2 (~80MB, very fast)
        self.embed_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
        
        # Collections
        self.semantic = self.client.get_or_create_collection(
            name="semantic_memory",
            metadata={"hnsw:space": "cosine"}
        )
        self.episodic = self.client.get_or_create_collection(
            name="episodic_memory",
            metadata={"hnsw:space": "cosine"}
        )

    def _get_embeddings(self, texts: List[str]) -> List[List[float]]:
        # fastembed returns a generator of numpy arrays
        return [list(e) for e in self.embed_model.embed(texts)]

    def add_semantic(self, text: str, metadata: Dict[str, Any]):
        embedding = self._get_embeddings([text])[0]
        node_id = f"sem_{int(time.time() * 1000)}"
        self.semantic.add(
            ids=[node_id],
            embeddings=[embedding],
            metadatas=[metadata],
            documents=[text]
        )
        return node_id

    def add_episodic(self, event: str, importance: int):
        embedding = self._get_embeddings([event])[0]
        event_id = f"epi_{int(time.time() * 1000)}"
        metadata = {
            "timestamp": time.time(),
            "importance": importance,
            "last_accessed": time.time(),
            "access_count": 1
        }
        self.episodic.add(
            ids=[event_id],
            embeddings=[embedding],
            metadatas=[metadata],
            documents=[event]
        )
        return event_id

    def search(self, query: str, limit: int = 5, episodic_weight: float = 1.0) -> List[Dict[str, Any]]:
        query_embedding = self._get_embeddings([query])[0]
        
        # Search semantic
        sem_results = self.semantic.query(
            query_embeddings=[query_embedding],
            n_results=limit
        )
        
        # Search episodic
        epi_results = self.episodic.query(
            query_embeddings=[query_embedding],
            n_results=limit
        )
        
        results = []
        
        # Process Semantic
        if sem_results["ids"][0]:
            for i in range(len(sem_results["ids"][0])):
                results.append({
                    "type": "semantic",
                    "content": sem_results["documents"][0][i],
                    "metadata": sem_results["metadatas"][0][i],
                    "score": 1.0 - sem_results["distances"][0][i] # Convert distance to similarity
                })
        
        # Process Episodic with Decay & Importance
        now = time.time()
        if epi_results["ids"][0]:
            for i in range(len(epi_results["ids"][0])):
                meta = epi_results["metadatas"][0][i]
                similarity = 1.0 - epi_results["distances"][0][i]
                
                # Decay formula: score = similarity * importance * e^(-lambda * days)
                days_passed = (now - meta["timestamp"]) / (24 * 3600)
                importance = meta.get("importance", 5)
                decay = 0.5 ** (days_passed / 30) # Half-life of 30 days
                
                final_score = similarity * (importance / 10.0) * decay * episodic_weight
                
                results.append({
                    "type": "episodic",
                    "content": epi_results["documents"][0][i],
                    "metadata": meta,
                    "score": final_score
                })
                
                # Update last accessed (simulating reinforcement)
                self.episodic.update(
                    ids=[epi_results["ids"][0][i]],
                    metadatas=[{
                        **meta,
                        "last_accessed": now,
                        "access_count": meta["access_count"] + 1
                    }]
                )

        # Sort by final score
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]

vector_db = VectorDB()
