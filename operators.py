"""
operators.py  —  BlendPal v4
All bpy.types.Operator classes.
"""

import bpy
import json
import threading
import math
from . import ai_bridge, chat_history
from .scene_inspector import scene_summary_as_text
from . import animation_presets as anim
from . import camera_animation as cam_anim
from . import character_animation as char_anim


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
#  ANIMATE WITH AI  (async, modal — animation-aware system prompt)
# ══════════════════════════════════════════════════════════════

class BLENDPAL_OT_AnimateWithAI(bpy.types.Operator):
    """Send animation prompt to AI and execute the returned keyframe code."""
    bl_idname = "blendpal.animate_with_ai"
    bl_label = "Animate with AI"
    bl_description = "Describe an animation and let the AI write the keyframe code"

    _timer = None
    _thread = None
    _result = None
    _error = None
    _done = False
    _prompt_snapshot = ""

    def _run_ai(self, url, model, prompt, temperature, scene_ctx):
        try:
            messages = [
                {"role": "system", "content": anim.ANIMATION_SYSTEM_PROMPT +
                 (f"\n\n{scene_ctx}" if scene_ctx else "")},
                {"role": "user", "content": prompt},
            ]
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
                _redraw(context)
                return {"CANCELLED"}

            if self._result:
                props.last_response = self._result
                line_count = len(self._result.splitlines())
                chat_history.add_message(context, "assistant",
                    f"Animation code ready ({line_count} lines). Executing...")
                try:
                    exec(compile(self._result, "<BlendPal_Anim>", "exec"),
                         {"__name__": "__main__"})
                    props.status_message = "✓ Animation applied!"
                    chat_history.add_message(context, "system",
                        f"✅ Animation applied! Frame range: "
                        f"{context.scene.frame_start}–{context.scene.frame_end}")
                except Exception as e:
                    msg = f"Code error: {e}"
                    props.status_message = msg
                    chat_history.add_message(context, "system", f"⚠️ {msg}")

            props.is_loading = False
            _redraw(context)
            return {"FINISHED"}
        return {"PASS_THROUGH"}

    def execute(self, context):
        props = context.scene.blendpal
        anim_prompt = props.anim_prompt.strip()
        if not anim_prompt:
            self.report({"WARNING"}, "Enter an animation description first.")
            return {"CANCELLED"}
        if props.is_loading:
            self.report({"WARNING"}, "Already generating — please wait.")
            return {"CANCELLED"}

        self._prompt_snapshot = anim_prompt
        chat_history.add_message(context, "user", f"[Animate] {anim_prompt}")

        scene_ctx = scene_summary_as_text() if props.send_scene_context else None

        self._result = None
        self._error = None
        self._done = False
        props.is_loading = True
        props.status_message = "🎬 AI writing animation..."

        self._thread = threading.Thread(
            target=self._run_ai,
            args=(props.ollama_url, props.ollama_model,
                  anim_prompt, props.temperature, scene_ctx),
            daemon=True,
        )
        self._thread.start()
        self._timer = context.window_manager.event_timer_add(0.3, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}


# ══════════════════════════════════════════════════════════════
#  APPLY PRESET ANIMATION
# ══════════════════════════════════════════════════════════════

class BLENDPAL_OT_ApplyAnimPreset(bpy.types.Operator):
    """Apply a built-in animation preset to selected objects."""
    bl_idname = "blendpal.apply_anim_preset"
    bl_label = "Apply Preset"
    bl_description = "Apply a ready-made animation preset to selected objects"

    preset_id: bpy.props.StringProperty(default="")

    def execute(self, context):
        if not self.preset_id or self.preset_id not in anim.ALL_PRESETS:
            self.report({"ERROR"}, f"Unknown preset: {self.preset_id}")
            return {"CANCELLED"}

        fn = anim.ALL_PRESETS[self.preset_id]
        try:
            msg = fn()
            context.scene.blendpal.status_message = msg
            chat_history.add_message(context, "system", f"🎬 Preset '{self.preset_id}': {msg}")
            self.report({"INFO"}, msg)
        except Exception as e:
            err = f"Preset error: {e}"
            self.report({"ERROR"}, err)
            context.scene.blendpal.status_message = err
        return {"FINISHED"}


# ══════════════════════════════════════════════════════════════
#  PLAYBACK CONTROLS
# ══════════════════════════════════════════════════════════════

class BLENDPAL_OT_PlayAnimation(bpy.types.Operator):
    """Toggle animation playback."""
    bl_idname = "blendpal.play_animation"
    bl_label = "Play / Pause"

    def execute(self, context):
        bpy.ops.screen.animation_play()
        return {"FINISHED"}


class BLENDPAL_OT_GoToFrame(bpy.types.Operator):
    """Jump to a specific frame."""
    bl_idname = "blendpal.go_to_frame"
    bl_label = "Go To Frame"

    frame: bpy.props.IntProperty(default=1)

    def execute(self, context):
        context.scene.frame_set(self.frame)
        return {"FINISHED"}


class BLENDPAL_OT_ClearAllKeyframes(bpy.types.Operator):
    """Remove all animation data from selected objects."""
    bl_idname = "blendpal.clear_keyframes"
    bl_label = "Clear All Keyframes"
    bl_description = "Delete all animation data from selected objects"

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        objs = list(bpy.context.selected_objects)
        if not objs and bpy.context.active_object:
            objs = [bpy.context.active_object]
        count = 0
        for obj in objs:
            if obj.animation_data:
                obj.animation_data_clear()
                count += 1
        msg = f"Cleared keyframes from {count} object(s)."
        context.scene.blendpal.status_message = msg
        chat_history.add_message(context, "system", f"🗑️ {msg}")
        self.report({"INFO"}, msg)
        return {"FINISHED"}


# ══════════════════════════════════════════════════════════════
#  CAMERA ANIMATION OPERATORS
# ══════════════════════════════════════════════════════════════

class BLENDPAL_OT_CameraAIAnimate(bpy.types.Operator):
    """Send a camera animation prompt to AI."""
    bl_idname = "blendpal.camera_ai_animate"
    bl_label = "Animate Camera with AI"
    bl_description = "Describe a cinematic camera move and AI will write the code"

    _timer = None
    _thread = None
    _result = None
    _error = None
    _done = False

    def _run_ai(self, url, model, prompt, temperature, scene_ctx):
        try:
            messages = [
                {"role": "system", "content": cam_anim.CAMERA_AI_PROMPT +
                 (f"\n\n{scene_ctx}" if scene_ctx else "")},
                {"role": "user", "content": prompt},
            ]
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
                props.status_message = f"Camera AI error: {self._error}"
                props.is_loading = False
                chat_history.add_message(context, "system", f"⚠️ {props.status_message}")
                _redraw(context)
                return {"CANCELLED"}
            if self._result:
                props.last_response = self._result
                chat_history.add_message(context, "assistant",
                    f"Camera code ready ({len(self._result.splitlines())} lines). Running...")
                try:
                    exec(compile(self._result, "<BlendPal_CamAnim>", "exec"),
                         {"__name__": "__main__"})
                    props.status_message = "✓ Camera animation applied!"
                    chat_history.add_message(context, "system", "✅ Camera animation applied!")
                except Exception as e:
                    props.status_message = f"Code error: {e}"
                    chat_history.add_message(context, "system", f"⚠️ {props.status_message}")
            props.is_loading = False
            _redraw(context)
            return {"FINISHED"}
        return {"PASS_THROUGH"}

    def execute(self, context):
        props = context.scene.blendpal
        prompt = props.cam_anim_prompt.strip()
        if not prompt:
            self.report({"WARNING"}, "Enter a camera animation description.")
            return {"CANCELLED"}
        if props.is_loading:
            return {"CANCELLED"}
        chat_history.add_message(context, "user", f"[Camera] {prompt}")
        scene_ctx = scene_summary_as_text() if props.send_scene_context else None
        self._result = self._error = None
        self._done = False
        props.is_loading = True
        props.status_message = "🎥 AI writing camera animation..."
        self._thread = threading.Thread(
            target=self._run_ai,
            args=(props.ollama_url, props.ollama_model, prompt, props.temperature, scene_ctx),
            daemon=True,
        )
        self._thread.start()
        self._timer = context.window_manager.event_timer_add(0.3, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}


class BLENDPAL_OT_ApplyCameraPreset(bpy.types.Operator):
    """Apply a built-in cinematic camera preset."""
    bl_idname = "blendpal.apply_camera_preset"
    bl_label = "Apply Camera Preset"

    preset_id: bpy.props.StringProperty(default="")

    def execute(self, context):
        props = context.scene.blendpal
        if self.preset_id not in cam_anim.ALL_CAMERA_PRESETS:
            self.report({"ERROR"}, f"Unknown camera preset: {self.preset_id}")
            return {"CANCELLED"}
        fn = cam_anim.ALL_CAMERA_PRESETS[self.preset_id]
        try:
            fps      = props.anim_fps
            duration = props.anim_duration
            msg = fn(fps=fps, duration_sec=duration)
            props.status_message = msg
            chat_history.add_message(context, "system", f"🎥 {msg}")
            self.report({"INFO"}, msg)
        except Exception as e:
            self.report({"ERROR"}, str(e))
        return {"FINISHED"}


# ══════════════════════════════════════════════════════════════
#  CHARACTER ANIMATION OPERATORS
# ══════════════════════════════════════════════════════════════

class BLENDPAL_OT_CharacterAIAnimate(bpy.types.Operator):
    """Send a character animation prompt to AI."""
    bl_idname = "blendpal.character_ai_animate"
    bl_label = "Animate Character with AI"

    _timer = None
    _thread = None
    _result = None
    _error = None
    _done = False

    def _run_ai(self, url, model, prompt, temperature, scene_ctx):
        try:
            messages = [
                {"role": "system", "content": char_anim.CHARACTER_AI_PROMPT +
                 (f"\n\n{scene_ctx}" if scene_ctx else "")},
                {"role": "user", "content": prompt},
            ]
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
                props.status_message = f"Character AI error: {self._error}"
                props.is_loading = False
                chat_history.add_message(context, "system", f"⚠️ {props.status_message}")
                _redraw(context)
                return {"CANCELLED"}
            if self._result:
                props.last_response = self._result
                chat_history.add_message(context, "assistant",
                    f"Character code ready ({len(self._result.splitlines())} lines). Running...")
                try:
                    exec(compile(self._result, "<BlendPal_CharAnim>", "exec"),
                         {"__name__": "__main__"})
                    props.status_message = "✓ Character animation applied!"
                    chat_history.add_message(context, "system", "✅ Character animation applied!")
                except Exception as e:
                    props.status_message = f"Code error: {e}"
                    chat_history.add_message(context, "system", f"⚠️ {props.status_message}")
            props.is_loading = False
            _redraw(context)
            return {"FINISHED"}
        return {"PASS_THROUGH"}

    def execute(self, context):
        props = context.scene.blendpal
        prompt = props.char_anim_prompt.strip()
        if not prompt:
            self.report({"WARNING"}, "Enter a character animation description.")
            return {"CANCELLED"}
        if props.is_loading:
            return {"CANCELLED"}
        chat_history.add_message(context, "user", f"[Character] {prompt}")
        scene_ctx = scene_summary_as_text() if props.send_scene_context else None
        self._result = self._error = None
        self._done = False
        props.is_loading = True
        props.status_message = "🧍 AI writing character animation..."
        self._thread = threading.Thread(
            target=self._run_ai,
            args=(props.ollama_url, props.ollama_model, prompt, props.temperature, scene_ctx),
            daemon=True,
        )
        self._thread.start()
        self._timer = context.window_manager.event_timer_add(0.3, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}


class BLENDPAL_OT_ApplyPosePreset(bpy.types.Operator):
    """Apply a pose preset to the active armature at the current frame."""
    bl_idname = "blendpal.apply_pose_preset"
    bl_label = "Apply Pose"

    pose_id: bpy.props.StringProperty(default="")

    def execute(self, context):
        msg = char_anim.apply_pose_preset(
            self.pose_id,
            frame=context.scene.frame_current
        )
        context.scene.blendpal.status_message = msg
        chat_history.add_message(context, "system", f"🧍 {msg}")
        self.report({"INFO"}, msg)
        return {"FINISHED"}


class BLENDPAL_OT_ApplyCharacterAnimPreset(bpy.types.Operator):
    """Apply a built-in character animation preset."""
    bl_idname = "blendpal.apply_char_anim_preset"
    bl_label = "Apply Character Preset"

    preset_id: bpy.props.StringProperty(default="")

    def execute(self, context):
        props = context.scene.blendpal
        if self.preset_id not in char_anim.ALL_CHARACTER_PRESETS:
            self.report({"ERROR"}, f"Unknown preset: {self.preset_id}")
            return {"CANCELLED"}
        fn = char_anim.ALL_CHARACTER_PRESETS[self.preset_id]
        try:
            msg = fn(fps=props.anim_fps, duration_sec=props.anim_duration)
            props.status_message = msg
            chat_history.add_message(context, "system", f"🧍 {msg}")
            self.report({"INFO"}, msg)
        except Exception as e:
            self.report({"ERROR"}, str(e))
        return {"FINISHED"}


class BLENDPAL_OT_BuildCharacterRig(bpy.types.Operator):
    """Build a simple procedural biped rig and mesh."""
    bl_idname = "blendpal.build_character_rig"
    bl_label = "Build Biped Rig"
    bl_description = "Generate a simple rigged character from scratch using bpy"

    def execute(self, context):
        try:
            arm_obj = char_anim.build_simple_biped_rig(name="BlendPal_Character")
            mesh_obj = char_anim.build_character_mesh(arm_obj)
            msg = f"✓ Character built: '{arm_obj.name}' + '{mesh_obj.name}'"
            context.scene.blendpal.status_message = msg
            chat_history.add_message(context, "system", f"🧍 {msg}")
            self.report({"INFO"}, msg)
        except Exception as e:
            self.report({"ERROR"}, str(e))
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
    # General animation
    BLENDPAL_OT_AnimateWithAI,
    BLENDPAL_OT_ApplyAnimPreset,
    BLENDPAL_OT_PlayAnimation,
    BLENDPAL_OT_GoToFrame,
    BLENDPAL_OT_ClearAllKeyframes,
    # Camera animation
    BLENDPAL_OT_CameraAIAnimate,
    BLENDPAL_OT_ApplyCameraPreset,
    # Character animation
    BLENDPAL_OT_CharacterAIAnimate,
    BLENDPAL_OT_ApplyPosePreset,
    BLENDPAL_OT_ApplyCharacterAnimPreset,
    BLENDPAL_OT_BuildCharacterRig,
]


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
