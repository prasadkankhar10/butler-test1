import json
import re
import time
from datetime import datetime
from threading import Lock
from pathlib import Path
import sys

from memory.vector_db import vector_db
from memory.graph_db  import graph_db

def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent

BASE_DIR         = get_base_dir()
_lock            = Lock()

# --- Legacy Compatibility (Optional Migration) ---
MEMORY_PATH      = BASE_DIR / "memory" / "long_term.json"

def should_extract_memory(user_text: str, butler_text: str) -> bool:
    try:
        from groq_client import client as groq_client
        combined = f"User: {user_text[:300]}\nButler: {butler_text[:1000]}"
        result = groq_client.chat(
            f"Does this conversation contain ANY of the following?\n"
            f"- Personal facts (name, age, city, job, birthday, nationality)\n"
            f"- Preferences or favorites (food, color, music, sport, game, film, book, etc.)\n"
            f"- Active projects or goals the user is working on\n"
            f"- People in the user's life (friends, family, partner, colleagues)\n"
            f"- Things the user wants to do or buy in the future\n"
            f"- Significant events or interactions that happened\n"
            f"Reply only YES or NO.\n\nConversation:\n{combined}",
            system="You are a memory relevance checker. Reply only YES or NO.",
            max_tokens=5,
            temperature=0.0,
        )
        return "YES" in result.upper()
    except Exception as e:
        print(f"[Memory] ⚠️ Relevance check failed: {e}")
        return False

def extract_memory(user_text: str, butler_text: str) -> dict:
    try:
        from groq_client import client as groq_client
        combined = f"User: {user_text[:600]}\nButler: {butler_text[:300]}"

        prompt = f"""Extract ALL memorable personal facts and events from this conversation.
Return ONLY valid JSON. 

CATEGORIES:
1. semantic_triplets: Permanent facts as (subject, predicate, object)
   - e.g. ["User", "is_named", "Ali"], ["Ali", "favorite_color", "Blue"]
2. episodic_events: Significant things that happened or were discussed
   - e.g. "User requested a UI overhaul to a Butler theme.", "User felt excited about the new memory system."

Assign an importance_score (1-10) to each item.

FORMAT:
{{
  "semantic_triplets": [
    {{"s": "User", "p": "is_named", "o": "Ali", "importance": 10}}
  ],
  "episodic_events": [
    {{"event": "User mentioned visiting Tokyo next summer.", "importance": 7}}
  ]
}}

Conversation:
{combined}
"""
        return groq_client.chat_json(
            prompt,
            system="You are an advanced memory extraction engine. Return ONLY valid JSON."
        )
    except Exception as e:
        if "429" not in str(e):
            print(f"[Memory] ⚠️ Extraction failed: {e}")
        return {}

def update_memory(data: dict) -> None:
    """Ingests extracted memory into Vector and Graph databases."""
    if not data: return

    # Ingest Semantic Triplets
    triplets = data.get("semantic_triplets", [])
    for t in triplets:
        s, p, o = t.get("s"), t.get("p"), t.get("o")
        importance = t.get("importance", 5)
        if s and p and o:
            # 1. Add to Knowledge Graph
            graph_db.add_triplet(s, p, o, importance)
            # 2. Add to Semantic Vector DB for fuzzy search
            fact_text = f"{s} {p.replace('_', ' ')} {o}"
            vector_db.add_semantic(fact_text, {"subject": s, "predicate": p, "object": o, "importance": importance})

    # Ingest Episodic Events
    events = data.get("episodic_events", [])
    for e in events:
        event_text = e.get("event")
        importance = e.get("importance", 5)
        if event_text:
            vector_db.add_episodic(event_text, importance)

def format_memory_for_prompt(user_query: str = "") -> str:
    """Retrieves and formats relevant context from both DBs."""
    
    if not user_query:
        # Get general high-importance semantic facts if no query
        relevant = vector_db.semantic.query(
            query_embeddings=[[0.0] * 384], # Dummy embedding for general retrieval
            n_results=10
        )
        # Process results into a list similar to vector_db.search output
        processed = []
        if relevant["ids"][0]:
            for i in range(len(relevant["ids"][0])):
                processed.append({
                    "type": "semantic",
                    "content": relevant["documents"][0][i],
                    "metadata": relevant["metadatas"][0][i],
                    "score": 1.0
                })
        relevant = processed
    else:
        # Search Vector DB (Semantics + Episodic with Decay)
        relevant = vector_db.search(user_query, limit=8)
    
    semantic_lines = []
    episodic_lines = []
    entities_to_expand = set()

    for item in relevant:
        if item["type"] == "semantic":
            semantic_lines.append(f"  - {item['content']}")
            meta = item["metadata"]
            entities_to_expand.add(meta["subject"])
            entities_to_expand.add(meta["object"])
        else:
            # Format timestamp for episodic
            dt = datetime.fromtimestamp(item["metadata"]["timestamp"])
            time_ago = dt.strftime("%Y-%m-%d %H:%M")
            episodic_lines.append(f"  - [{time_ago}] {item['content']}")

    # 2. Expand Graph (1-hop relationships for found entities)
    graph_context = []
    for entity in entities_to_expand:
        rels = graph_db.query_relationships(entity, limit=3)
        for s, p, o in rels:
            line = f"{s} {p.replace('_', ' ')} {o}"
            if f"  - {line}" not in semantic_lines:
                graph_context.append(f"  - {line}")

    if not semantic_lines and not episodic_lines and not graph_context:
        return ""

    output = ["[WHAT YOU KNOW ABOUT THIS PERSON]\n"]
    
    if semantic_lines or graph_context:
        output.append("Facts & Preferences:")
        output.extend(semantic_lines)
        output.extend(graph_context[:5]) # Limit expansion
        output.append("")

    if episodic_lines:
        output.append("Recent Interactions & Experiences:")
        output.extend(episodic_lines)
        output.append("")

    return "\n".join(output)

# --- Legacy Hooks ---
def load_memory(): return {}
def save_memory(m): pass
def remember(k, v, c="notes"):
    update_memory({"semantic_triplets": [{"s": "User", "p": k, "o": v, "importance": 7}]})
    return f"Remembered: {k} = {v}"
