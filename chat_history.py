"""
chat_history.py
Manages the in-memory chat message log displayed in the BlendPal panel.
Each message: {"role": "user"|"assistant"|"system", "text": str, "timestamp": str}
"""

import bpy
import json
import time


def _get_store(context) -> list:
    """Deserialize the JSON chat log from the scene property."""
    raw = context.scene.blendpal.chat_log
    try:
        return json.loads(raw) if raw else []
    except Exception:
        return []


def _save_store(context, messages: list):
    """Serialize the chat log back to the scene property."""
    # Keep last 50 messages to avoid bloating the .blend file
    context.scene.blendpal.chat_log = json.dumps(messages[-50:])


def add_message(context, role: str, text: str):
    """Append a message to the chat log."""
    messages = _get_store(context)
    messages.append({
        "role": role,
        "text": text,
        "timestamp": time.strftime("%H:%M"),
    })
    _save_store(context, messages)


def get_messages(context) -> list:
    """Return all chat messages."""
    return _get_store(context)


def clear(context):
    """Wipe the chat log and conversation context."""
    context.scene.blendpal.chat_log = "[]"
    context.scene.blendpal.conversation_history = "[]"


def get_ollama_history(context) -> list:
    """Return the Ollama API message history (user/assistant turns only)."""
    raw = context.scene.blendpal.conversation_history
    try:
        return json.loads(raw) if raw else []
    except Exception:
        return []


def push_ollama_turn(context, role: str, content: str):
    """Add a turn to the Ollama API conversation history."""
    history = get_ollama_history(context)
    history.append({"role": role, "content": content})
    # Keep last 12 turns (6 exchanges)
    context.scene.blendpal.conversation_history = json.dumps(history[-12:])
