bl_info = {
    "name": "BlendPal — Local AI Scene Builder",
    "author": "BlendPal",
    "version": (2, 0, 0),
    "blender": (3, 6, 0),
    "location": "View3D > Sidebar > BlendPal",
    "description": "Local AI assistant (Ollama) that builds Blender scenes from natural language. Chat UI, scene awareness, and instant code execution.",
    "doc_url": "",
    "category": "3D View",
}

import bpy

from . import (
    properties,
    operators,
    panels,
    # ai_bridge and scene_inspector are imported by operators/panels
)


def register():
    properties.register()
    operators.register()
    panels.register()


def unregister():
    panels.unregister()
    operators.unregister()
    properties.unregister()


if __name__ == "__main__":
    register()
