# 🤖 BlendPal v2 — Local AI Scene Builder for Blender

BlendPal is a **Blender add-on** that gives you a full **chat-style AI assistant** inside the 3D Viewport sidebar. Powered by a local **Ollama** model, it understands your scene, generates Python code, and executes it — all without any cloud API or subscriptions.

---

## ✨ What's New in v2

| Feature | v1 | v2 |
|---------|----|----|
| Chat-style message log | ✗ | ✅ |
| Scene context awareness | ✗ | ✅ AI sees your objects |
| Tabbed UI (Chat / Scene / Settings) | ✗ | ✅ |
| Scene inspector panel | ✗ | ✅ Live stats + object list |
| Quick scene tools | Basic | ✅ Lighting, camera, clear |
| Undo last build button | ✗ | ✅ |
| Auto-frame camera after build | ✗ | ✅ |
| Code viewer inline | Basic | ✅ Scrollable preview |

---

## 🛠️ Requirements

- **Blender 3.6+** (tested on 4.x)
- **Ollama** — [https://ollama.com](https://ollama.com)
- A pulled model (see recommendations below)

---

## 📦 Installation

### 1 — Set up Ollama

```bash
# Download from https://ollama.com, then:
ollama serve           # Start the local AI server

# In a new terminal — pull your model of choice:
ollama pull llama3          # Recommended: balanced
ollama pull codellama       # Best for precise bpy code
ollama pull deepseek-coder  # Fast + accurate
```

### 2 — Install in Blender

1. Zip the `BlendPal/` folder → `BlendPal.zip`
2. Blender → **Edit > Preferences > Add-ons > Install...**
3. Select `BlendPal.zip` → ✅ enable the checkbox
4. In 3D Viewport, press `N` → click the **BlendPal** tab

---

## 🚀 How to Use

### Chat Tab (💬)
- Type your scene description in the prompt field
- Toggle options:
  - **Clear Scene** — delete existing meshes before building
  - **Scene Context** — let AI see what already exists (recommended!)
  - **Vary Output** — random seed for scene variation
- Hit **✨ Build Scene**
- Refine with follow-up messages like:
  - *"Add snow to the roof"*
  - *"Make the lighting warmer"*
  - *"Put the camera further back"*

### Scene Tab (🔍)
- Live stats: mesh count, vertex count, material count
- Object list with dimensions
- Quick tools: Add lighting, add camera, frame all, clear meshes

### Settings Tab (⚙️)
- Set Ollama URL and model name
- Adjust temperature (lower = more precise code)
- Test your connection

---

## 💡 Example Prompts

```
Build a Japanese zen garden with raked sand, stepping stones,
a small bamboo fence, a stone lantern, and cherry blossom trees.

A futuristic cyberpunk alley at night: tall buildings on both sides,
neon signs, rain puddles, fire escape ladders, steam vents.

Add a wooden dock extending over the water, with a rowboat tied to it.
```

---

## 🧠 Model Recommendations

| Model | Pull Command | Best For |
|-------|-------------|----------|
| `codellama` | `ollama pull codellama` | Most accurate bpy code |
| `llama3` | `ollama pull llama3` | Great overall, descriptive scenes |
| `deepseek-coder` | `ollama pull deepseek-coder` | Fast + consistent code |
| `mistral` | `ollama pull mistral` | Quick responses, lighter hardware |

**Tip:** Set Temperature to `0.3–0.5` for more consistent code output.

---

## 📁 Project Structure

```
BlendPal/
├── __init__.py          # Registration & bl_info
├── properties.py        # All scene properties & settings
├── operators.py         # All Blender operators
├── panels.py            # Tabbed sidebar UI
├── ai_bridge.py         # Ollama API communication
├── scene_inspector.py   # Scene → structured data for AI
├── chat_history.py      # Chat log management
└── README.md
```

---

## 🐛 Troubleshooting

| Problem | Solution |
|---------|---------|
| "Cannot connect" | Run `ollama serve` in terminal |
| "Code error" | Switch to `codellama`, lower temperature to 0.3 |
| Blender freezes | Shouldn't happen — generation is threaded |
| Scene looks wrong | Enable "Scene Context" so AI knows what exists |
| Too repetitive | Toggle "Vary Output" to use a random seed |

---

## 📄 License

MIT — free to use, modify, and distribute.

---

*Built for the Blender community with ❤️*
