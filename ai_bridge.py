"""
ai_bridge.py  —  BlendPal v2
Handles all communication with the local Ollama server.
Now includes scene-context injection so the AI knows what already exists.
"""

import json
import urllib.request
import urllib.error
import textwrap


# ─────────────────────────────────────────────────────────────────
#  System prompt
# ─────────────────────────────────────────────────────────────────

SYSTEM_PROMPT_BASE = textwrap.dedent("""
You are BlendPal, an expert Blender Python (bpy) scripting AI embedded inside Blender.
Your SOLE output must be valid, executable Python code. No markdown fences, no explanations.

STRICT RULES:
1. Output ONLY raw Python. No ```python, no ``` wrappers, no prose.
2. Always import what you need: bpy, math, random, etc.
3. Use bpy.ops and bpy.data for all scene operations.
4. Name objects descriptively: obj.name = "Mountain_01"
5. Place objects logically: floor/ground at Z=0, objects above it.
6. Add materials with color when it makes the scene better.
7. Add at least one light and one camera when building a complete scene.
8. Write clean, well-commented code.
9. If scene context is provided below, BUILD ON IT — don't recreate what exists.

MATERIAL PATTERN:
  mat = bpy.data.materials.new(name="Mat_Name")
  mat.use_nodes = True
  bsdf = mat.node_tree.nodes["Principled BSDF"]
  bsdf.inputs["Base Color"].default_value = (R, G, B, 1)
  bsdf.inputs["Roughness"].default_value = 0.5
  obj.data.materials.append(mat)

LIGHTING PATTERN:
  bpy.ops.object.light_add(type='SUN', location=(5, -5, 10))
  sun = bpy.context.active_object
  sun.name = "Sun_Main"
  sun.data.energy = 3.0

CAMERA PATTERN:
  bpy.ops.object.camera_add(location=(7, -7, 5))
  cam = bpy.context.active_object
  cam.name = "Camera_Main"
  cam.rotation_euler = (math.radians(60), 0, math.radians(45))
  bpy.context.scene.camera = cam

Produce complete, runnable code every time.
""").strip()


# ─────────────────────────────────────────────────────────────────
#  Message building
# ─────────────────────────────────────────────────────────────────

def build_messages(
    prompt: str,
    history: list,
    scene_summary: str | None,
    clear_scene: bool,
    use_seed: bool,
) -> list:
    system = SYSTEM_PROMPT_BASE

    if scene_summary:
        system += f"\n\n{scene_summary}"

    messages = [{"role": "system", "content": system}]

    # Add recent conversation history (last 8 turns)
    for entry in history[-8:]:
        messages.append(entry)

    # Build the user message
    extras = []
    if clear_scene:
        extras.append(
            "IMPORTANT: Start by clearing all existing mesh objects:\n"
            "  bpy.ops.object.select_all(action='SELECT')\n"
            "  bpy.ops.object.delete(use_global=False, confirm=False)"
        )
    if use_seed:
        import random
        seed = random.randint(0, 99999)
        extras.append(f"Use random.seed({seed}) for any randomization to add variation.")

    full_prompt = prompt.strip()
    if extras:
        full_prompt += "\n\n" + "\n".join(extras)

    messages.append({"role": "user", "content": full_prompt})
    return messages


# ─────────────────────────────────────────────────────────────────
#  Ollama API call
# ─────────────────────────────────────────────────────────────────

def call_ollama(url: str, model: str, messages: list, temperature: float = 0.4) -> str:
    endpoint = url.rstrip("/") + "/api/chat"
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_predict": 4096,
            "stop": ["```"],
        },
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        endpoint, data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            raw = resp.read().decode("utf-8")
            result = json.loads(raw)
            return result["message"]["content"]
    except urllib.error.URLError as e:
        raise ConnectionError(
            f"Cannot reach Ollama at {url}.\n"
            f"Run 'ollama serve' in your terminal.\nDetail: {e.reason}"
        )
    except KeyError:
        raise ValueError(f"Unexpected Ollama response: {raw[:300]}")


# ─────────────────────────────────────────────────────────────────
#  Connection check
# ─────────────────────────────────────────────────────────────────

def check_ollama_connection(url: str) -> tuple:
    """Returns (success: bool, message: str)."""
    try:
        endpoint = url.rstrip("/") + "/api/tags"
        req = urllib.request.Request(endpoint, method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = [m["name"] for m in data.get("models", [])]
            if models:
                return True, f"✓ Connected! Models: {', '.join(models[:5])}"
            return True, "✓ Connected — but no models pulled yet. Run: ollama pull llama3"
    except Exception as e:
        return False, f"✗ Cannot connect: {e}"


# ─────────────────────────────────────────────────────────────────
#  Code cleaning
# ─────────────────────────────────────────────────────────────────

def clean_code(raw: str) -> str:
    """Strip any accidental markdown fences and whitespace."""
    lines = raw.strip().splitlines()
    if lines and lines[0].strip().startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip().startswith("```"):
        lines = lines[:-1]
    # Strip a leading "python" if the model hallucinated it
    if lines and lines[0].strip() == "python":
        lines = lines[1:]
    return "\n".join(lines).strip()
