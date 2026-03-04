"""
panels.py  —  BlendPal v4
Tabbed sidebar UI: Chat | 🎥 Camera | 🧍 Character | Scene | Settings
"""

import bpy
import json
from .scene_inspector import get_scene_summary
from . import chat_history
from . import animation_presets as anim
from . import camera_animation as cam_anim
from . import character_animation as char_anim


QUICK_PROMPTS = [
    ("🏠 Cozy Cabin",        "A cozy wooden cabin in a snowy winter forest at night. Warm orange light glows from the windows. Add pine trees, snow on the ground, and a full moon."),
    ("🚀 Space Station",     "A sci-fi space station interior with metallic grated floors, glowing blue control panels, holographic screens floating in the air, and ambient neon lighting."),
    ("🏰 Medieval Village",  "A small medieval village with 3 stone buildings, a central well, cobblestone paths, a market stall with awning, and warm torch lighting."),
    ("🌴 Tropical Beach",    "A tropical beach scene with palm trees, white sand plane, ocean water (flat blue plane), a beach umbrella, wooden deck chair, and a golden sunset lighting."),
    ("🍄 Enchanted Forest",  "A magical enchanted forest with twisted glowing trees, giant luminescent mushrooms, floating particles of light, and thick atmospheric fog."),
    ("🛋️ Modern Living Room","A modern minimalist living room with a low grey sofa, glass coffee table, tall bookshelf, floor lamp, and a large window with soft daylight."),
    ("👽 Alien Planet",      "A dramatic alien planet surface with towering crystalline rock formations, purple ground, two large moons visible in the sky, and eerie green atmospheric lighting."),
    ("🏭 Abandoned Factory", "A dark abandoned industrial warehouse interior with rusted metal beams, broken concrete floor, shattered windows letting in shafts of light, and scattered debris."),
]


# ══════════════════════════════════════════════════════════════
#  ROOT PANEL
# ══════════════════════════════════════════════════════════════

class BLENDPAL_PT_Root(bpy.types.Panel):
    bl_label = "BlendPal  🤖  AI Scene Builder"
    bl_idname = "BLENDPAL_PT_Root"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "BlendPal"

    def draw(self, context):
        layout = self.layout
        props = context.scene.blendpal

        # ── Status bar ──────────────────────────────────────
        status_box = layout.box()
        row = status_box.row()
        if props.is_loading:
            row.label(text=props.status_message, icon="SORTTIME")
        elif "✓" in props.status_message or "✅" in props.status_message:
            row.label(text=props.status_message, icon="CHECKMARK")
        elif "⚠" in props.status_message or "✗" in props.status_message or "error" in props.status_message.lower():
            row.label(text=props.status_message, icon="ERROR")
        else:
            row.label(text=props.status_message, icon="INFO")

        # ── Tab bar ─────────────────────────────────────────
        layout.separator(factor=0.5)
        row = layout.row(align=True)
        row.prop_enum(props, "active_tab", "CHAT")
        row.prop_enum(props, "active_tab", "ANIMATE")
        row.prop_enum(props, "active_tab", "SCENE")
        row.prop_enum(props, "active_tab", "SETTINGS")

# ══════════════════════════════════════════════════════════════
#  CHAT TAB
# ══════════════════════════════════════════════════════════════

class BLENDPAL_PT_Chat(bpy.types.Panel):
    bl_label = ""
    bl_idname = "BLENDPAL_PT_Chat"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "BlendPal"
    bl_parent_id = "BLENDPAL_PT_Root"

    @classmethod
    def poll(cls, context):
        return context.scene.blendpal.active_tab == "CHAT"
        messages = chat_history.get_messages(context)
        if messages:
            chat_box = layout.box()
            # Show last 12 messages
            for msg in messages[-12:]:
                role = msg.get("role", "system")
                text = msg.get("text", "")
                ts   = msg.get("timestamp", "")

                row = chat_box.row()
                if role == "user":
                    row.label(text="", icon="COMMUNITY")
                    col = row.column()
                    col.scale_y = 0.75
                    # Wrap long text into ≤48-char lines
                    for chunk in _wrap(f"[{ts}] {text}", 46):
                        col.label(text=chunk)
                elif role == "assistant":
                    row.label(text="", icon="BLENDER")
                    col = row.column()
                    col.scale_y = 0.75
                    for chunk in _wrap(text, 46):
                        col.label(text=chunk)
                else:  # system
                    row.scale_y = 0.7
                    row.label(text=text, icon="DOT")

            # Scroll hint
            if len(messages) > 12:
                chat_box.label(text=f"↑ {len(messages)-12} older messages hidden", icon="TRIA_UP")
        else:
            box = layout.box()
            box.scale_y = 0.8
            box.label(text="No messages yet. Describe a scene below!", icon="OUTLINER_OB_SPEAKER")

        layout.separator(factor=0.5)

        # ── Prompt input ────────────────────────────────────
        layout.label(text="Your prompt:", icon="EDITMODE_HLT")
        layout.prop(props, "prompt", text="")

        # ── Options row ─────────────────────────────────────
        opt = layout.row(align=True)
        opt.prop(props, "clear_scene_before_build", toggle=True, icon="TRASH")
        opt.prop(props, "send_scene_context",        toggle=True, icon="VIEWZOOM")
        opt.prop(props, "use_random_seed",           toggle=True, icon="FILE_REFRESH")

        layout.separator(factor=0.3)

        # ── Send button ─────────────────────────────────────
        send_row = layout.row()
        send_row.scale_y = 1.6
        if props.is_loading:
            send_row.enabled = False
            send_row.operator("blendpal.generate_scene", text="  Generating...", icon="SORTTIME")
        else:
            send_row.operator("blendpal.generate_scene", text="  ✨  Build Scene", icon="PLAY")

        # ── Secondary actions ────────────────────────────────
        layout.separator(factor=0.3)
        act = layout.row(align=True)
        act.operator("blendpal.undo_build",  text="Undo", icon="LOOP_BACK")
        act.operator("blendpal.focus_all",   text="Frame", icon="ZOOM_ALL")
        act.operator("blendpal.copy_code",   text="Copy Code", icon="COPYDOWN")
        act.operator("blendpal.clear_chat",  text="Clear", icon="X")

        # ── Code viewer (collapsible) ────────────────────────
        if props.last_response:
            layout.separator(factor=0.5)
            box = layout.box()
            header = box.row()
            header.label(text="Last Generated Code", icon="TEXT")
            lines = props.last_response.splitlines()
            preview_lines = lines[:18]
            for line in preview_lines:
                display = line[:58] + "…" if len(line) > 58 else line
                box.label(text=display)
            if len(lines) > 18:
                box.label(text=f"… {len(lines)-18} more lines", icon="TRIA_DOWN")


# ══════════════════════════════════════════════════════════════
#  QUICK PRESETS (sub-panel under Chat)
# ══════════════════════════════════════════════════════════════

class BLENDPAL_PT_Presets(bpy.types.Panel):
    bl_label = "🎬 Quick Scene Presets"
    bl_idname = "BLENDPAL_PT_Presets"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "BlendPal"
    bl_parent_id = "BLENDPAL_PT_Root"
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        return context.scene.blendpal.active_tab == "CHAT"

    def draw(self, context):
        layout = self.layout
        layout.label(text="Click to load into prompt field:")
        layout.separator(factor=0.3)
        for label, prompt_text in QUICK_PROMPTS:
            row = layout.row()
            op = row.operator("blendpal.quick_prompt", text=label)
            op.preset = prompt_text


# ══════════════════════════════════════════════════════════════
#  ANIMATE TAB  (sub-tabs: Camera | Character)
# ══════════════════════════════════════════════════════════════

class BLENDPAL_PT_Animate(bpy.types.Panel):
    bl_label = ""
    bl_idname = "BLENDPAL_PT_Animate"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "BlendPal"
    bl_parent_id = "BLENDPAL_PT_Root"

    @classmethod
    def poll(cls, context):
        return context.scene.blendpal.active_tab == "ANIMATE"

    def draw(self, context):
        layout = self.layout
        props = context.scene.blendpal

        # Sub-tab selector
        row = layout.row(align=True)
        row.prop_enum(props, "anim_sub_tab", "CAMERA")
        row.prop_enum(props, "anim_sub_tab", "CHARACTER")

        layout.separator(factor=0.3)

        # Shared FPS / Duration
        timing_row = layout.row(align=True)
        timing_row.prop(props, "anim_fps")
        timing_row.prop(props, "anim_duration")

        layout.separator(factor=0.3)

        # ── CAMERA SUB-TAB ───────────────────────────────────
        if props.anim_sub_tab == "CAMERA":

            # AI Prompt
            ai_box = layout.box()
            ai_box.label(text="AI Camera Prompt", icon="BLENDER")
            ai_box.prop(props, "cam_anim_prompt", text="")
            send_row = ai_box.row()
            send_row.scale_y = 1.4
            if props.is_loading:
                send_row.enabled = False
                send_row.operator("blendpal.camera_ai_animate",
                                  text="Generating...", icon="SORTTIME")
            else:
                send_row.operator("blendpal.camera_ai_animate",
                                  text="✨ Animate Camera", icon="CAMERA_DATA")
            hint = ai_box.column(align=True)
            hint.scale_y = 0.75
            hint.label(text='e.g. "slowly orbit around the cabin"')
            hint.label(text='     "dolly in toward the character"')
            hint.label(text='     "handheld documentary feel"')
            hint.label(text='     "dramatic crane reveal from below"')

            layout.separator(factor=0.4)

            # Orbit presets
            orb_box = layout.box()
            orb_box.label(text="Orbit Shots", icon="SPHERE")
            col = orb_box.column(align=True)
            for pid, label, _, _ in cam_anim.ORBIT_PRESETS:
                op = col.operator("blendpal.apply_camera_preset", text=label)
                op.preset_id = pid

            layout.separator(factor=0.3)

            # Fly-through / dolly presets
            fly_box = layout.box()
            fly_box.label(text="Fly-Through & Dolly Shots", icon="VIEW_CAMERA")
            col = fly_box.column(align=True)
            for pid, label, _, _ in cam_anim.FLYTHROUGH_PRESETS:
                op = col.operator("blendpal.apply_camera_preset", text=label)
                op.preset_id = pid

        # ── CHARACTER SUB-TAB ────────────────────────────────
        elif props.anim_sub_tab == "CHARACTER":

            # Build rig button
            rig_box = layout.box()
            rig_box.label(text="Quick Rig Builder", icon="ARMATURE_DATA")
            rig_box.operator("blendpal.build_character_rig",
                             text="🧍 Build Biped Rig + Mesh", icon="ADD")
            hint = rig_box.column(align=True)
            hint.scale_y = 0.7
            hint.label(text="Generates a rigged character from scratch.")
            hint.label(text="Select it, then use poses & animations below.")

            layout.separator(factor=0.4)

            # AI Prompt
            ai_box = layout.box()
            ai_box.label(text="AI Character Prompt", icon="BLENDER")
            ai_box.prop(props, "char_anim_prompt", text="")
            send_row = ai_box.row()
            send_row.scale_y = 1.4
            if props.is_loading:
                send_row.enabled = False
                send_row.operator("blendpal.character_ai_animate",
                                  text="Generating...", icon="SORTTIME")
            else:
                send_row.operator("blendpal.character_ai_animate",
                                  text="✨ Animate Character", icon="POSE_HLT")
            hint = ai_box.column(align=True)
            hint.scale_y = 0.75
            hint.label(text='e.g. "make the character wave hello"')
            hint.label(text='     "walk forward 3 steps then stop"')
            hint.label(text='     "victory arms raised celebration"')

            layout.separator(factor=0.4)

            # Static Poses
            pose_box = layout.box()
            pose_box.label(text="Pose Presets  (sets at current frame)",
                           icon="POSE_HLT")
            col = pose_box.column(align=True)
            for pose_id, label, _ in char_anim.POSE_PRESETS:
                op = col.operator("blendpal.apply_pose_preset", text=label)
                op.pose_id = pose_id

            layout.separator(factor=0.3)

            # Animation Presets
            anim_box = layout.box()
            anim_box.label(text="Animation Presets", icon="ACTION")
            col = anim_box.column(align=True)
            for pid, label, _, _ in char_anim.ANIM_PRESETS:
                op = col.operator("blendpal.apply_char_anim_preset", text=label)
                op.preset_id = pid

        layout.separator(factor=0.5)

        # ── Shared Playback ──────────────────────────────────
        pb_box = layout.box()
        pb_box.label(text="Playback", icon="TIME")
        pb_row = pb_box.row(align=True)
        pb_row.operator("blendpal.play_animation", text="▶ Play / Pause", icon="PLAY")
        frame_row = pb_box.row(align=True)
        go_s = frame_row.operator("blendpal.go_to_frame", text="|◀ Start")
        go_s.frame = context.scene.frame_start
        go_e = frame_row.operator("blendpal.go_to_frame", text="End ▶|")
        go_e.frame = context.scene.frame_end
        pb_box.label(
            text=f"Frame: {context.scene.frame_current}  "
                 f"({context.scene.frame_start}–{context.scene.frame_end})"
        )
        layout.operator("blendpal.clear_keyframes", icon="X")


# ══════════════════════════════════════════════════════════════
#  SCENE TAB
# ══════════════════════════════════════════════════════════════

class BLENDPAL_PT_Scene(bpy.types.Panel):
    bl_label = ""
    bl_idname = "BLENDPAL_PT_Scene"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "BlendPal"
    bl_parent_id = "BLENDPAL_PT_Root"

    @classmethod
    def poll(cls, context):
        return context.scene.blendpal.active_tab == "SCENE"

    def draw(self, context):
        layout = self.layout

        # ── Stats ────────────────────────────────────────────
        try:
            data = get_scene_summary()
            stats = data["stats"]
            box = layout.box()
            box.label(text="Scene Stats", icon="SCENE_DATA")
            col = box.column(align=True)
            col.scale_y = 0.85

            col.label(text=f"Meshes:     {stats['mesh_objects']}")
            col.label(text=f"Lights:     {stats['total_lights']}")
            col.label(text=f"Cameras:    {stats['total_cameras']}")
            col.label(text=f"Materials:  {stats['total_materials']}")
            col.label(text=f"Vertices:   {stats['total_vertices']:,}")

            # Objects list
            if data["objects"]:
                layout.separator(factor=0.3)
                obj_box = layout.box()
                obj_box.label(text="Mesh Objects", icon="MESH_DATA")
                for obj in data["objects"][:15]:
                    row = obj_box.row()
                    row.scale_y = 0.75
                    vis_icon = "HIDE_OFF" if obj["visible"] else "HIDE_ON"
                    row.label(text=f"{obj['name']}", icon=vis_icon)
                    row.label(text=f"  {obj['dimensions'][0]:.1f}×{obj['dimensions'][1]:.1f}×{obj['dimensions'][2]:.1f}m")
                if len(data["objects"]) > 15:
                    obj_box.label(text=f"… and {len(data['objects'])-15} more")

            # Lights list
            if data["lights"]:
                layout.separator(factor=0.3)
                light_box = layout.box()
                light_box.label(text="Lights", icon="LIGHT")
                for l in data["lights"]:
                    row = light_box.row()
                    row.scale_y = 0.75
                    row.label(text=f"{l['name']} [{l['type']}]  {l['energy']}W")

        except Exception as e:
            layout.label(text=f"Scene read error: {e}", icon="ERROR")

        # ── Quick tools ──────────────────────────────────────
        layout.separator()
        layout.label(text="Quick Tools:", icon="TOOL_SETTINGS")
        col = layout.column(align=True)
        col.operator("blendpal.add_default_lighting", icon="LIGHT_SUN")
        col.operator("blendpal.add_camera",           icon="CAMERA_DATA")
        col.operator("blendpal.focus_all",            icon="ZOOM_ALL")
        col.separator()
        col.operator("blendpal.clear_meshes", icon="TRASH")


# ══════════════════════════════════════════════════════════════
#  SETTINGS TAB
# ══════════════════════════════════════════════════════════════

class BLENDPAL_PT_Settings(bpy.types.Panel):
    bl_label = ""
    bl_idname = "BLENDPAL_PT_Settings"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "BlendPal"
    bl_parent_id = "BLENDPAL_PT_Root"

    @classmethod
    def poll(cls, context):
        return context.scene.blendpal.active_tab == "SETTINGS"

    def draw(self, context):
        layout = self.layout
        props = context.scene.blendpal

        # ── Connection ───────────────────────────────────────
        conn_box = layout.box()
        conn_box.label(text="Ollama Connection", icon="NETWORK_DRIVE")
        conn_box.prop(props, "ollama_url")
        conn_box.prop(props, "ollama_model")
        conn_box.operator("blendpal.test_connection", icon="CHECKMARK")

        # ── Generation ───────────────────────────────────────
        layout.separator(factor=0.5)
        gen_box = layout.box()
        gen_box.label(text="Generation", icon="MODIFIER")
        gen_box.prop(props, "temperature", slider=True)
        gen_box.prop(props, "send_scene_context")
        gen_box.prop(props, "auto_frame_camera")
        gen_box.prop(props, "use_random_seed")

        # ── Help ─────────────────────────────────────────────
        layout.separator(factor=0.5)
        help_box = layout.box()
        help_box.label(text="Ollama Setup", icon="QUESTION")
        col = help_box.column(align=True)
        col.scale_y = 0.75
        col.label(text="1. Install:  https://ollama.com")
        col.label(text="2. Terminal: ollama serve")
        col.label(text="3. Pull:     ollama pull llama3")
        col.label(text="4. Click 'Test Connection' above")
        col.separator()
        col.label(text="Best models for coding scenes:")
        col.label(text="  • codellama   (most precise)")
        col.label(text="  • llama3      (great balance)")
        col.label(text="  • deepseek-coder (fast+accurate)")
        col.label(text="  • mistral     (quick responses)")


# ══════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════

def _wrap(text: str, width: int) -> list:
    """Simple word-wrap returning a list of strings."""
    words = text.split(" ")
    lines = []
    current = ""
    for word in words:
        if len(current) + len(word) + 1 <= width:
            current = current + " " + word if current else word
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines if lines else [text[:width]]


# ══════════════════════════════════════════════════════════════
#  REGISTRATION
# ══════════════════════════════════════════════════════════════

classes = [
    BLENDPAL_PT_Root,
    BLENDPAL_PT_Chat,
    BLENDPAL_PT_Presets,
    BLENDPAL_PT_Animate,
    BLENDPAL_PT_Scene,
    BLENDPAL_PT_Settings,
]


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
