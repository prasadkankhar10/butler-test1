# Butler OS (39) / BUTLER - Project Instructions

This document provides foundational mandates, architectural patterns, and development workflows for the Butler OS project.

## 🚀 Overview

Butler OS is a real-time voice and vision AI assistant inspired by BUTLER. It is designed for total autonomy, supporting real-time conversation, system control, and multi-step task execution.

### Tech Stack
- **Language:** Python 3.11/3.12
- **Core AI:** Google Gemini 2.5 Flash (Native Audio & Tool Calling)
- **Fallback/Vision:** OpenRouter API (Accessing various free-tier models)
- **UI:** Tkinter (Custom `ButlerUI`)
- **Audio:** `sounddevice` (PCM 16k/24k)
- **Browser Control:** Playwright
- **Memory:** JSON-based persistent storage

---

## 🏗️ Architecture

The codebase is organized into several key modules:

### 1. Entry Point (`main.py`)
- Orchestrates the real-time audio loop.
- Manages the `ButlerLive` session with Gemini 2.5 Flash.
- Handles tool execution and connects the UI with the AI core.

### 2. Agent Module (`agent/`)
- **Planner (`planner.py`):** Breaks down complex user goals into discrete steps using a lite model.
- **Executor (`executor.py`):** Runs the plan iteratively, injecting context between steps and handling error recovery/replanning.
- **Task Queue (`task_queue.py`):** Manages background task execution.

### 3. Actions (`actions/`)
- Individual, focused tool implementations (e.g., `browser_control.py`, `file_controller.py`, `computer_settings.py`).
- Tools should be designed to be stateless and return clear success/failure indicators.

### 4. Memory (`memory/`)
- **Memory Manager (`memory_manager.py`):** Orchestrates a hybrid Advanced Memory system.
- **Vector Database (`vector_db.py`):** Uses ChromaDB and FastEmbed for semantic and episodic retrieval.
- **Knowledge Graph (`graph_db.py`):** Uses SQLite to store triplets for multi-hop reasoning.
- Automatically extracts facts with importance scoring and temporal decay.
- Formats retrieved context based on user intent for inclusion in system prompts.

### 5. OpenRouter Client (`or_client.py`)
- Provides a robust interface for text and vision tasks using various models.
- Includes fallback logic and rate-limit handling across a pool of free models.

---

## 📏 Engineering Standards & Conventions

### 1. Tool Implementation
- **Surgical Updates:** When modifying tool definitions in `main.py` or `agent/planner.py`, ensure they match the implementation in `actions/`.
- **Return Values:** Tools must return a string result (e.g., "Done.", "File created.", or error details) to be fed back into the LLM context.
- **Non-Interactive:** Prefer non-interactive commands. If a command requires interaction, use `cmd_control` or specific `computer_control` actions.

### 2. Prompting Guidelines
- **System Prompt (`core/prompt.txt`):** Defines BUTLER's personality and core rules.
- **Tone:** Professional, direct, and concise. Avoid conversational filler.
- **Language:** BUTLER responds in the user's language but extracts tool parameters in English.

### 3. Error Handling
- Use `agent/error_handler.py` for structured error analysis.
- The executor supports retries, skipping steps, and full replanning if a critical step fails.

### 4. Code Quality
- **Idiomatic Python:** Follow PEP 8 where possible, but prioritize local project consistency (e.g., block-style assignments in some files).
- **Type Safety:** Use type hints for all new functions and classes.
- **Documentation:** Use concise docstrings for complex logic.

---

## 🛠️ Development Workflows

### 1. Adding a New Tool
1.  Implement the logic in a new file in `actions/`.
2.  Import and add the tool function to `TOOL_DECLARATIONS` in `main.py`.
3.  Add the tool execution logic to `ButlerLive._execute_tool` in `main.py`.
4.  Update the `PLANNER_PROMPT` in `agent/planner.py` with the new tool definition.
5.  Add the tool call to `agent/executor.py`'s `_call_tool` function.

### 2. Modifying BUTLER Personality
- Edit `core/prompt.txt` to adjust BUTLER's behavior, tone, or specific interaction rules.

### 3. Testing
- **Manual Verification:** Use the UI to trigger voice or text commands.
- **Sub-Agent Testing:** Use the `agent_task` tool to test complex multi-step workflows.
- **Unit Testing:** Add tests for individual actions in an appropriate test folder (if applicable).

---

## 🔒 Security & Safety
- **API Keys:** Never hardcode API keys. Use `config/api_keys.json` (ensure it is ignored by git).
- **System Access:** Be cautious when using tools that modify the file system or run terminal commands. Always prefer specific tools over generic `cmd_control` when possible.
