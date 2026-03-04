"""
operators.py  —  BlendPal v2
All bpy.types.Operator classes.
"""

import bpy
import json
import threading
import math
from . import ai_bridge, chat_history
from .scene_inspector import scene_summary_as_text


# ══════════════════════════════════════════════════════════════
#  GENERATE SCENE  (async, modal)
# ══════════════════════════════════════════════════════════════

class BLENDPAL_OT_GenerateScene(bpy.types.Operator):
    """Generate and execute AI-produced bpy code from the current prompt."""
    bl_idname = "blendpal.generate_scene"
    bl_label = "Send"
    bl_description = "Send prompt to local AI and execute the result in Blender"

    _timer = None
    _thread = None
    _result = None
    _error = None
    _done = False
    _prompt_snapshot = ""

    def _run_ai(self, url, model, messages, temperature):
        try:
            raw = ai_bridge.call_ollama(url, model, messages, temperature)
            self._result = ai_bridge.clean_code(raw)
        except Exception as e:
            self._error = str(e)
        finally:
            self._done = True

    def modal(self, context, event):
        props = context.scene.blendpal

        if event.type == "TIMER":
            if not self._done:
                return {"PASS_THROUGH"}

            context.window_manager.event_timer_remove(self._timer)
            self._timer = None

            if self._error:
                msg = f"AI error: {self._error}"
                props.status_message = msg
                props.is_loading = False
                chat_history.add_message(context, "system", f"⚠️ {msg}")
                self.report({"ERROR"}, msg)
                _redraw(context)
                return {"CANCELLED"}

            if self._result:
                props.last_response = self._result

                # Push to Ollama history
                chat_history.push_ollama_turn(context, "user", self._prompt_snapshot)
                chat_history.push_ollama_turn(context, "assistant", self._result)

                # Show code summary in chat
                line_count = len(self._result.splitlines())
                chat_history.add_message(
                    context, "assistant",
                    f"Generated {line_count} lines of code. Executing now..."
                )

                # Execute the code
                props.status_message = "Running generated code..."
                try:
                    exec(
                        compile(self._result, "<BlendPal>", "exec"),
                        {"__name__": "__main__"}
                    )
                    props.status_message = "✓ Scene built!"
                    chat_history.add_message(context, "system", "✅ Scene built successfully!")

                    # Auto-frame
                    if props.auto_frame_camera:
                        try:
                            for area in context.screen.areas:
                                if area.type == "VIEW_3D":
                                    with context.temp_override(area=area):
                                        bpy.ops.view3d.view_all()
                                    break
                        except Exception:
                            pass
                except Exception as exec_err:
                    err_msg = f"Code error: {exec_err}"
                    props.status_message = err_msg
                    chat_history.add_message(context, "system", f"⚠️ {err_msg}")
                    self.report({"WARNING"}, err_msg)

            props.is_loading = False
            _redraw(context)
            return {"FINISHED"}

        return {"PASS_THROUGH"}

    def execute(self, context):
        props = context.scene.blendpal

        if not props.prompt.strip():
            self.report({"WARNING"}, "Enter a scene description first.")
            return {"CANCELLED"}

        if props.is_loading:
            self.report({"WARNING"}, "Already generating — please wait.")
            return {"CANCELLED"}

        # Snapshot prompt
        self._prompt_snapshot = props.prompt.strip()

        # Add user message to chat
        chat_history.add_message(context, "user", self._prompt_snapshot)

        # Gather scene context
        scene_ctx = scene_summary_as_text() if props.send_scene_context else None

        # Build Ollama messages
        history = chat_history.get_ollama_history(context)
        messages = ai_bridge.build_messages(
            self._prompt_snapshot,
            history,
            scene_ctx,
            props.clear_scene_before_build,
            props.use_random_seed,
        )

        # Optionally clear prompt field
        # props.prompt = ""

        # Reset thread state
        self._result = None
        self._error = None
        self._done = False
        props.is_loading = True
        props.status_message = "🤖 Thinking..."

        self._thread = threading.Thread(
            target=self._run_ai,
            args=(props.ollama_url, props.ollama_model, messages, props.temperature),
            daemon=True,
        )
        self._thread.start()

        self._timer = context.window_manager.event_timer_add(0.3, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}


# ══════════════════════════════════════════════════════════════
#  TEST CONNECTION
# ══════════════════════════════════════════════════════════════

class BLENDPAL_OT_TestConnection(bpy.types.Operator):
    """Test the Ollama server connection."""
    bl_idname = "blendpal.test_connection"
    bl_label = "Test Connection"

    def execute(self, context):
        props = context.scene.blendpal
        success, msg = ai_bridge.check_ollama_connection(props.ollama_url)
        props.status_message = msg
        level = "INFO" if success else "WARNING"
        self.report({level}, msg)
        chat_history.add_message(context, "system", msg)
        return {"FINISHED"}


# ══════════════════════════════════════════════════════════════
#  CLEAR CHAT
# ══════════════════════════════════════════════════════════════

class BLENDPAL_OT_ClearChat(bpy.types.Operator):
    """Clear the chat log and conversation memory."""
    bl_idname = "blendpal.clear_chat"
    bl_label = "Clear Chat"

    def execute(self, context):
        chat_history.clear(context)
        context.scene.blendpal.last_response = ""
        context.scene.blendpal.status_message = "Chat cleared."
        self.report({"INFO"}, "Chat cleared.")
        return {"FINISHED"}


# ══════════════════════════════════════════════════════════════
#  COPY CODE
# ══════════════════════════════════════════════════════════════

class BLENDPAL_OT_CopyCode(bpy.types.Operator):
    """Copy the last generated code to clipboard."""
    bl_idname = "blendpal.copy_code"
    bl_label = "Copy Code"

    def execute(self, context):
        code = context.scene.blendpal.last_response
        if code:
            context.window_manager.clipboard = code
            self.report({"INFO"}, "Code copied!")
        else:
            self.report({"WARNING"}, "No code generated yet.")
        return {"FINISHED"}


# ══════════════════════════════════════════════════════════════
#  UNDO LAST BUILD
# ══════════════════════════════════════════════════════════════

class BLENDPAL_OT_UndoBuild(bpy.types.Operator):
    """Undo the last scene build (Ctrl+Z)."""
    bl_idname = "blendpal.undo_build"
    bl_label = "Undo Last Build"

    def execute(self, context):
        bpy.ops.ed.undo()
        context.scene.blendpal.status_message = "Undone."
        chat_history.add_message(context, "system", "↩️ Last build undone.")
        return {"FINISHED"}


# ══════════════════════════════════════════════════════════════
#  QUICK PROMPT PRESETS
# ══════════════════════════════════════════════════════════════

class BLENDPAL_OT_QuickPrompt(bpy.types.Operator):
    """Load a preset prompt into the input field."""
    bl_idname = "blendpal.quick_prompt"
    bl_label = "Load Preset"

    preset: bpy.props.StringProperty(default="")

    def execute(self, context):
        if self.preset:
            context.scene.blendpal.prompt = self.preset
            context.scene.blendpal.active_tab = "CHAT"
        return {"FINISHED"}


# ══════════════════════════════════════════════════════════════
#  FOCUS OBJECT
# ══════════════════════════════════════════════════════════════

class BLENDPAL_OT_FocusAll(bpy.types.Operator):
    """Frame all objects in viewport."""
    bl_idname = "blendpal.focus_all"
    bl_label = "Frame All"

    def execute(self, context):
        for area in context.screen.areas:
            if area.type == "VIEW_3D":
                with context.temp_override(area=area):
                    bpy.ops.view3d.view_all()
                break
        return {"FINISHED"}


# ══════════════════════════════════════════════════════════════
#  QUICK SCENE TOOLS
# ══════════════════════════════════════════════════════════════

class BLENDPAL_OT_ClearMeshes(bpy.types.Operator):
    """Delete all mesh objects from the scene."""
    bl_idname = "blendpal.clear_meshes"
    bl_label = "Clear All Meshes"

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        bpy.ops.object.select_all(action="DESELECT")
        for obj in bpy.context.scene.objects:
            if obj.type == "MESH":
                obj.select_set(True)
        bpy.ops.object.delete()
        chat_history.add_message(context, "system", "🗑️ All mesh objects deleted.")
        context.scene.blendpal.status_message = "Scene cleared."
        return {"FINISHED"}


class BLENDPAL_OT_AddDefaultLighting(bpy.types.Operator):
    """Add a standard 3-point lighting setup."""
    bl_idname = "blendpal.add_default_lighting"
    bl_label = "Add 3-Point Lighting"

    def execute(self, context):
        code = """
import bpy, math
# Key light
bpy.ops.object.light_add(type='AREA', location=(4, -4, 6))
key = bpy.context.active_object
key.name = "Light_Key"
key.data.energy = 500
key.data.size = 3
key.rotation_euler = (math.radians(45), 0, math.radians(45))
# Fill light
bpy.ops.object.light_add(type='AREA', location=(-4, -2, 4))
fill = bpy.context.active_object
fill.name = "Light_Fill"
fill.data.energy = 200
fill.data.size = 4
# Rim light
bpy.ops.object.light_add(type='SPOT', location=(0, 4, 5))
rim = bpy.context.active_object
rim.name = "Light_Rim"
rim.data.energy = 300
rim.rotation_euler = (math.radians(-45), 0, 0)
"""
        exec(compile(code.strip(), "<BlendPal_Lighting>", "exec"), {"__name__": "__main__"})
        chat_history.add_message(context, "system", "💡 3-point lighting added.")
        context.scene.blendpal.status_message = "3-point lighting added."
        return {"FINISHED"}


class BLENDPAL_OT_AddCamera(bpy.types.Operator):
    """Add a well-positioned camera looking at origin."""
    bl_idname = "blendpal.add_camera"
    bl_label = "Add Camera"

    def execute(self, context):
        code = """
import bpy, math
bpy.ops.object.camera_add(location=(7, -7, 5))
cam = bpy.context.active_object
cam.name = "Camera_BlendPal"
cam.rotation_euler = (math.radians(60), 0, math.radians(45))
bpy.context.scene.camera = cam
"""
        exec(compile(code.strip(), "<BlendPal_Camera>", "exec"), {"__name__": "__main__"})
        chat_history.add_message(context, "system", "📷 Camera added and set as active.")
        context.scene.blendpal.status_message = "Camera added."
        return {"FINISHED"}


# ══════════════════════════════════════════════════════════════
#  REGISTRATION
# ══════════════════════════════════════════════════════════════

def _redraw(context):
    for area in context.screen.areas:
        area.tag_redraw()


classes = [
    BLENDPAL_OT_GenerateScene,
    BLENDPAL_OT_TestConnection,
    BLENDPAL_OT_ClearChat,
    BLENDPAL_OT_CopyCode,
    BLENDPAL_OT_UndoBuild,
    BLENDPAL_OT_QuickPrompt,
    BLENDPAL_OT_FocusAll,
    BLENDPAL_OT_ClearMeshes,
    BLENDPAL_OT_AddDefaultLighting,
    BLENDPAL_OT_AddCamera,
]


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
