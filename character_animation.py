"""
character_animation.py  —  BlendPal v4
Rigged character animation: procedural rig builder, pose presets,
walk cycle, idle, and AI system prompt for character animation.
"""

import bpy
import math
import mathutils


# ─────────────────────────────────────────────────────────────────
#  AI SYSTEM PROMPT  —  character animation specialist
# ─────────────────────────────────────────────────────────────────

CHARACTER_AI_PROMPT = """
You are BlendPal Character, a Blender Python expert for rigged character animation.
Output ONLY raw executable Python. No markdown, no prose, no fences.

KEY RULES:
1. Always work in POSE mode for posing bones:
   bpy.ops.object.mode_set(mode='POSE')

2. Access bones via the armature's pose bones:
   arm_obj = bpy.data.objects["Armature"]   # or by name
   bones = arm_obj.pose.bones

3. Rotate bones using rotation_euler or rotation_quaternion:
   bone = bones["upper_arm_L"]
   bone.rotation_mode = 'XYZ'
   bone.rotation_euler = (math.radians(45), 0, 0)

4. Insert keyframes on pose bones:
   bone.keyframe_insert(data_path="rotation_euler", frame=1)
   bone.keyframe_insert(data_path="location",       frame=1)

5. After posing, return to OBJECT mode:
   bpy.ops.object.mode_set(mode='OBJECT')

6. For walk cycles, use sine/cosine waves with phase offsets:
   import math
   angle = math.sin(2 * math.pi * frame / cycle_length) * amplitude

7. Standard Rigify bone names (use these when a Rigify rig exists):
   Spine:  "spine", "spine.001", "spine.002", "spine.003", "spine.004", "spine.005", "spine.006"
   Arms:   "upper_arm_fk.L/R", "forearm_fk.L/R", "hand_fk.L/R"
   Legs:   "thigh_fk.L/R", "shin_fk.L/R", "foot_fk.L/R", "toe.L/R"
   Head:   "head", "neck"
   Root:   "root", "torso"

8. For non-Rigify rigs, inspect first:
   for b in arm_obj.pose.bones:
       print(b.name)

9. Always check bone exists before accessing:
   if "head" in bones: bones["head"].rotation_euler = (...)

10. For shape keys (blend shapes):
    mesh_obj.data.shape_keys.key_blocks["smile"].value = 0.8
    mesh_obj.data.shape_keys.key_blocks["smile"].keyframe_insert("value", frame=1)

Produce complete, working code every time.
""".strip()


# ─────────────────────────────────────────────────────────────────
#  PROCEDURAL BIPED RIG BUILDER
# ─────────────────────────────────────────────────────────────────

def build_simple_biped_rig(name="BlendPal_Character", scale=1.0):
    """
    Build a simple humanoid armature from scratch using bpy.
    Bone names are compatible with the character animation presets.
    Returns (armature_object, mesh_object).
    """
    s = scale

    # ── Create armature ──────────────────────────────────────────
    bpy.ops.object.armature_add(enter_editmode=True, location=(0, 0, 0))
    arm_obj = bpy.context.active_object
    arm_obj.name = name
    arm = arm_obj.data
    arm.name = name + "_Armature"

    # Remove default bone
    bpy.ops.armature.select_all(action='SELECT')
    bpy.ops.armature.delete()

    def add_bone(bname, head, tail, parent_name=None, connected=False):
        bpy.ops.armature.bone_primitive_add(name=bname)
        b = arm.edit_bones[bname]
        b.head = head
        b.tail = tail
        if parent_name and parent_name in arm.edit_bones:
            b.parent = arm.edit_bones[parent_name]
            b.use_connect = connected
        return b

    # Spine
    add_bone("pelvis",     (0, 0, s*1.0),  (0, 0, s*1.2))
    add_bone("spine",      (0, 0, s*1.2),  (0, 0, s*1.5),  "pelvis",    True)
    add_bone("chest",      (0, 0, s*1.5),  (0, 0, s*1.85), "spine",     True)
    add_bone("neck",       (0, 0, s*1.85), (0, 0, s*2.0),  "chest",     True)
    add_bone("head",       (0, 0, s*2.0),  (0, 0, s*2.25), "neck",      True)

    # Left arm
    add_bone("shoulder_L", (s*0.1,  0, s*1.8),  (s*0.35, 0, s*1.8),  "chest")
    add_bone("upper_arm_L",(s*0.35, 0, s*1.8),  (s*0.75, 0, s*1.8),  "shoulder_L", True)
    add_bone("forearm_L",  (s*0.75, 0, s*1.8),  (s*1.1,  0, s*1.8),  "upper_arm_L", True)
    add_bone("hand_L",     (s*1.1,  0, s*1.8),  (s*1.3,  0, s*1.8),  "forearm_L",  True)

    # Right arm (mirror)
    add_bone("shoulder_R", (-s*0.1,  0, s*1.8),  (-s*0.35, 0, s*1.8), "chest")
    add_bone("upper_arm_R",(-s*0.35, 0, s*1.8),  (-s*0.75, 0, s*1.8), "shoulder_R", True)
    add_bone("forearm_R",  (-s*0.75, 0, s*1.8),  (-s*1.1,  0, s*1.8), "shoulder_R")
    add_bone("hand_R",     (-s*1.1,  0, s*1.8),  (-s*1.3,  0, s*1.8), "forearm_R",  True)

    # Left leg
    add_bone("thigh_L",    (s*0.18, 0, s*1.0),  (s*0.18, 0, s*0.5),  "pelvis")
    add_bone("shin_L",     (s*0.18, 0, s*0.5),  (s*0.18, 0, s*0.05), "thigh_L",   True)
    add_bone("foot_L",     (s*0.18, 0, s*0.05), (s*0.18, s*0.15, 0), "shin_L",    True)
    add_bone("toe_L",      (s*0.18, s*0.15, 0), (s*0.18, s*0.3,  0), "foot_L",    True)

    # Right leg (mirror)
    add_bone("thigh_R",    (-s*0.18, 0, s*1.0),  (-s*0.18, 0, s*0.5),  "pelvis")
    add_bone("shin_R",     (-s*0.18, 0, s*0.5),  (-s*0.18, 0, s*0.05), "thigh_R",   True)
    add_bone("foot_R",     (-s*0.18, 0, s*0.05), (-s*0.18, s*0.15, 0), "shin_R",    True)
    add_bone("toe_R",      (-s*0.18, s*0.15, 0), (-s*0.18, s*0.3,  0), "foot_R",    True)

    bpy.ops.object.mode_set(mode='OBJECT')

    # ── Basic material ────────────────────────────────────────────
    arm_obj.show_in_front = True
    arm.display_type = 'STICK'

    return arm_obj


def build_character_mesh(arm_obj, scale=1.0):
    """
    Build a simple low-poly humanoid mesh and parent it to the armature.
    Uses a capsule-like construction from primitives.
    """
    s = scale
    parts = []

    def add_part(ptype, loc, dims, name):
        if ptype == "box":
            bpy.ops.mesh.primitive_cube_add(location=loc)
        elif ptype == "sphere":
            bpy.ops.mesh.primitive_uv_sphere_add(location=loc, segments=8, ring_count=6)
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = dims
        bpy.ops.object.transform_apply(scale=True)
        parts.append(obj)
        return obj

    # Body segments
    add_part("box",    (0, 0, s*1.5),   (s*0.28, s*0.18, s*0.18), "Body_Torso")
    add_part("box",    (0, 0, s*1.1),   (s*0.22, s*0.15, s*0.12), "Body_Pelvis")
    add_part("sphere", (0, 0, s*2.1),   (s*0.18, s*0.18, s*0.18), "Body_Head")
    add_part("box",    (0, 0, s*1.9),   (s*0.12, s*0.1,  s*0.08), "Body_Neck")

    # Arms
    for side, sx in (("L", s*0.7), ("R", -s*0.7)):
        add_part("box",    (sx*0.55, 0, s*1.78), (s*0.2,  s*0.1, s*0.1),  f"Body_UpperArm_{side}")
        add_part("box",    (sx*0.93, 0, s*1.78), (s*0.18, s*0.09,s*0.09), f"Body_Forearm_{side}")
        add_part("box",    (sx*1.22, 0, s*1.78), (s*0.1,  s*0.08,s*0.06), f"Body_Hand_{side}")

    # Legs
    for side, sx in (("L", s*0.18), ("R", -s*0.18)):
        add_part("box",    (sx, 0, s*0.72),  (s*0.14, s*0.14, s*0.25), f"Body_Thigh_{side}")
        add_part("box",    (sx, 0, s*0.25),  (s*0.12, s*0.12, s*0.22), f"Body_Shin_{side}")
        add_part("box",    (sx, s*0.08, 0),  (s*0.1,  s*0.18, s*0.06), f"Body_Foot_{side}")

    # Join all parts
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    mesh_obj = bpy.context.active_object
    mesh_obj.name = arm_obj.name + "_Mesh"

    # Add material
    mat = bpy.data.materials.new(name="Character_Mat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.7, 0.55, 0.45, 1)
    bsdf.inputs["Roughness"].default_value = 0.8
    mesh_obj.data.materials.append(mat)

    # Parent mesh to armature with automatic weights
    bpy.ops.object.select_all(action='DESELECT')
    mesh_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

    return mesh_obj


# ─────────────────────────────────────────────────────────────────
#  POSE PRESETS
# ─────────────────────────────────────────────────────────────────

def _get_armature():
    """Get the active armature or first armature in scene."""
    obj = bpy.context.active_object
    if obj and obj.type == 'ARMATURE':
        return obj
    for o in bpy.context.scene.objects:
        if o.type == 'ARMATURE':
            return o
    return None


def _set_bone_rot(bones, name, x=0, y=0, z=0):
    """Safely set a bone's XYZ rotation (degrees) if bone exists."""
    if name not in bones:
        return
    b = bones[name]
    b.rotation_mode = 'XYZ'
    b.rotation_euler = (math.radians(x), math.radians(y), math.radians(z))


def _keyframe_bone(bones, name, frame, data_paths=("rotation_euler",)):
    if name not in bones:
        return
    b = bones[name]
    for dp in data_paths:
        b.keyframe_insert(data_path=dp, frame=frame)


def _apply_pose(pose_data: dict, frame: int, arm_obj):
    """Apply a dict of {bone_name: (rx_deg, ry_deg, rz_deg)} at a frame."""
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='POSE')
    bones = arm_obj.pose.bones
    for bone_name, (rx, ry, rz) in pose_data.items():
        _set_bone_rot(bones, bone_name, rx, ry, rz)
        _keyframe_bone(bones, bone_name, frame)
    bpy.ops.object.mode_set(mode='OBJECT')


# ── Pose definitions ─────────────────────────────────────────────

T_POSE = {
    "pelvis": (0, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0),
    "neck": (0, 0, 0), "head": (0, 0, 0),
    "upper_arm_L": (0, 0, -90), "forearm_L": (0, 0, 0), "hand_L": (0, 0, 0),
    "upper_arm_R": (0, 0,  90), "forearm_R": (0, 0, 0), "hand_R": (0, 0, 0),
    "thigh_L": (0, 0, 0), "shin_L": (0, 0, 0), "foot_L": (90, 0, 0),
    "thigh_R": (0, 0, 0), "shin_R": (0, 0, 0), "foot_R": (90, 0, 0),
}

A_POSE = {
    "upper_arm_L": (0, 0, -45), "forearm_L": (0, 0, 0),
    "upper_arm_R": (0, 0,  45), "forearm_R": (0, 0, 0),
    "thigh_L": (0, 0, 0), "shin_L": (0, 0, 0),
    "thigh_R": (0, 0, 0), "shin_R": (0, 0, 0),
}

IDLE_POSE = {
    "pelvis": (0, 0, 0), "spine": (2, 0, 0), "chest": (3, 0, 0),
    "neck": (-2, 0, 0), "head": (0, 0, 0),
    "upper_arm_L": (-15, 10, -30), "forearm_L": (0, -15, 0), "hand_L": (0, 0, 5),
    "upper_arm_R": (-15, -10,  30), "forearm_R": (0,  15, 0), "hand_R": (0, 0, -5),
    "thigh_L": (5, 0, 3), "shin_L": (-5, 0, 0), "foot_L": (85, 0, 0),
    "thigh_R": (5, 0, -3),"shin_R": (-5, 0, 0), "foot_R": (85, 0, 0),
}

WAVE_POSE = {
    "upper_arm_R": (0, 0, 150), "forearm_R": (0, -30, 0), "hand_R": (0, 0, 20),
    "spine": (0, 0, 10), "chest": (0, 0, 8), "head": (0, 0, -5),
}

POINT_POSE = {
    "upper_arm_R": (-20, 0, 60), "forearm_R": (0, 0, 0), "hand_R": (0, 0, 0),
    "spine": (0, 0, 15), "chest": (0, 0, 10), "head": (0, 0, -10),
}

CROUCH_POSE = {
    "pelvis": (-20, 0, 0), "spine": (-15, 0, 0), "chest": (-10, 0, 0),
    "head": (10, 0, 0),
    "upper_arm_L": (-10, 5, -25), "forearm_L": (-30, 0, 0),
    "upper_arm_R": (-10, -5, 25), "forearm_R": (-30, 0, 0),
    "thigh_L": (-60, 0, 5), "shin_L": (60, 0, 0), "foot_L": (70, 0, 0),
    "thigh_R": (-60, 0, -5),"shin_R": (60, 0, 0), "foot_R": (70, 0, 0),
}

VICTORY_POSE = {
    "spine": (-5, 0, 0), "chest": (-8, 0, 0), "head": (-5, 0, 0),
    "upper_arm_L": (0, 20, -150), "forearm_L": (0, -20, 0), "hand_L": (0, 0, 0),
    "upper_arm_R": (0, -20, 150), "forearm_R": (0,  20, 0), "hand_R": (0, 0, 0),
    "thigh_L": (-5, 0, 3), "thigh_R": (-5, 0, -3),
}


NAMED_POSES = {
    "t_pose":     ("🧍 T-Pose",    T_POSE),
    "a_pose":     ("🅰️ A-Pose",    A_POSE),
    "idle":       ("😌 Idle",       IDLE_POSE),
    "wave":       ("👋 Wave",       WAVE_POSE),
    "point":      ("☝️ Point",      POINT_POSE),
    "crouch":     ("🦆 Crouch",    CROUCH_POSE),
    "victory":    ("🏆 Victory",   VICTORY_POSE),
}


def apply_pose_preset(pose_id: str, frame: int = 1) -> str:
    arm_obj = _get_armature()
    if not arm_obj:
        return "No armature found in scene. Add a character rig first."
    if pose_id not in NAMED_POSES:
        return f"Unknown pose: {pose_id}"
    label, pose_data = NAMED_POSES[pose_id]
    _apply_pose(pose_data, frame, arm_obj)
    return f"✓ {label} applied at frame {frame}."


# ─────────────────────────────────────────────────────────────────
#  WALK CYCLE
# ─────────────────────────────────────────────────────────────────

def preset_walk_cycle(fps=24, steps=4, step_frames=12,
                      stride=0.6, arm_swing=25, leg_swing=35):
    """
    Generate a procedural bipedal walk cycle using sine/cosine curves.
    steps       : number of complete steps (left+right = 2 steps)
    step_frames : frames per individual step
    """
    arm_obj = _get_armature()
    if not arm_obj:
        return "No armature found. Build or add a character rig first."

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='POSE')
    bones = arm_obj.pose.bones
    cycle = step_frames * 2         # full cycle = left step + right step
    total_frames = cycle * (steps // 2) + 1
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, total_frames)

    for f in range(1, total_frames + 1):
        t = (f - 1) / cycle  # cycles elapsed
        phase = 2 * math.pi * t

        # Legs: 180° out of phase
        leg_L = math.sin(phase)  * math.radians(leg_swing)
        leg_R = math.sin(phase + math.pi) * math.radians(leg_swing)

        # Shin bend: always slightly bent, more when swinging forward
        shin_L = math.radians(max(0, -leg_L * 0.6 + 10))
        shin_R = math.radians(max(0, -leg_R * 0.6 + 10))

        # Foot angle compensates for leg rotation
        foot_angle = math.radians(85)

        # Arms: opposite phase to legs
        arm_L = math.sin(phase + math.pi) * math.radians(arm_swing)
        arm_R = math.sin(phase) * math.radians(arm_swing)

        # Spine/pelvis counter-rotation
        spine_z = math.sin(phase) * math.radians(5)
        pelvis_z = -spine_z * 0.5

        # Apply poses
        if "thigh_L" in bones:
            b = bones["thigh_L"]
            b.rotation_mode = 'XYZ'
            b.rotation_euler = (leg_L, 0, 0)
            b.keyframe_insert(data_path="rotation_euler", frame=f)

        if "thigh_R" in bones:
            b = bones["thigh_R"]
            b.rotation_mode = 'XYZ'
            b.rotation_euler = (leg_R, 0, 0)
            b.keyframe_insert(data_path="rotation_euler", frame=f)

        if "shin_L" in bones:
            b = bones["shin_L"]
            b.rotation_mode = 'XYZ'
            b.rotation_euler = (-shin_L, 0, 0)
            b.keyframe_insert(data_path="rotation_euler", frame=f)

        if "shin_R" in bones:
            b = bones["shin_R"]
            b.rotation_mode = 'XYZ'
            b.rotation_euler = (-shin_R, 0, 0)
            b.keyframe_insert(data_path="rotation_euler", frame=f)

        if "foot_L" in bones:
            b = bones["foot_L"]
            b.rotation_mode = 'XYZ'
            b.rotation_euler = (foot_angle, 0, 0)
            b.keyframe_insert(data_path="rotation_euler", frame=f)

        if "foot_R" in bones:
            b = bones["foot_R"]
            b.rotation_mode = 'XYZ'
            b.rotation_euler = (foot_angle, 0, 0)
            b.keyframe_insert(data_path="rotation_euler", frame=f)

        if "upper_arm_L" in bones:
            b = bones["upper_arm_L"]
            b.rotation_mode = 'XYZ'
            b.rotation_euler = (arm_L, 0, math.radians(-30))
            b.keyframe_insert(data_path="rotation_euler", frame=f)

        if "upper_arm_R" in bones:
            b = bones["upper_arm_R"]
            b.rotation_mode = 'XYZ'
            b.rotation_euler = (arm_R, 0, math.radians(30))
            b.keyframe_insert(data_path="rotation_euler", frame=f)

        if "spine" in bones:
            b = bones["spine"]
            b.rotation_mode = 'XYZ'
            b.rotation_euler = (math.radians(3), 0, spine_z)
            b.keyframe_insert(data_path="rotation_euler", frame=f)

        if "pelvis" in bones:
            b = bones["pelvis"]
            b.rotation_mode = 'XYZ'
            b.rotation_euler = (0, 0, pelvis_z)
            b.keyframe_insert(data_path="rotation_euler", frame=f)

        # Pelvis vertical bob
        if "pelvis" in bones:
            bob = abs(math.sin(phase * 2)) * 0.04
            bones["pelvis"].location.z = -bob
            bones["pelvis"].keyframe_insert(data_path="location", frame=f)

        # Forward movement
        if arm_obj.type == 'ARMATURE':
            arm_obj.location.y = stride * (f - 1) / fps
            arm_obj.keyframe_insert(data_path="location", frame=f)

    # Smooth all fcurves
    bpy.ops.object.mode_set(mode='OBJECT')
    if arm_obj.animation_data and arm_obj.animation_data.action:
        for fc in arm_obj.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"

    return (f"✓ Walk cycle: {steps} steps, {step_frames} frames/step, "
            f"{total_frames} total frames.")


def preset_idle_breathe(fps=24, duration_sec=3.0, breath_cycles=2):
    """Subtle idle breathing animation — chest rise/fall."""
    arm_obj = _get_armature()
    if not arm_obj:
        return "No armature found."

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='POSE')
    bones = arm_obj.pose.bones
    end_frame = int(fps * duration_sec)
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, end_frame)
    cycle = end_frame / breath_cycles

    for f in range(1, end_frame + 1):
        t = (f - 1) / cycle
        phase = 2 * math.pi * t
        breath = math.sin(phase) * 0.5   # degrees

        for bone_name, scale in [("chest", 1.0), ("spine", 0.6), ("neck", 0.2)]:
            if bone_name in bones:
                b = bones[bone_name]
                b.rotation_mode = 'XYZ'
                b.rotation_euler.x = math.radians(-breath * scale)
                b.keyframe_insert(data_path="rotation_euler", frame=f)

    bpy.ops.object.mode_set(mode='OBJECT')
    return f"✓ Idle breathing over {duration_sec}s ({breath_cycles} breath cycles)."


def preset_head_look(fps=24, duration_sec=2.0,
                     look_h=30, look_v=15):
    """Head look — turn and tilt the head to a direction."""
    arm_obj = _get_armature()
    if not arm_obj:
        return "No armature found."

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='POSE')
    bones = arm_obj.pose.bones
    end_frame = int(fps * duration_sec)
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, end_frame)
    mid = end_frame // 2

    def kf_head(frame, h, v):
        for bname in ["head", "neck"]:
            if bname in bones:
                b = bones[bname]
                b.rotation_mode = 'XYZ'
                b.rotation_euler = (math.radians(v * 0.5),
                                    0,
                                    math.radians(h * 0.5))
                b.keyframe_insert(data_path="rotation_euler", frame=frame)

    kf_head(1, 0, 0)
    kf_head(mid, look_h, look_v)
    kf_head(end_frame, 0, 0)

    bpy.ops.object.mode_set(mode='OBJECT')
    return f"✓ Head look ({look_h}° horizontal, {look_v}° vertical)."


# ─────────────────────────────────────────────────────────────────
#  PRESET REGISTRY
# ─────────────────────────────────────────────────────────────────

POSE_PRESETS = [(k, v[0], v[1]) for k, v in NAMED_POSES.items()]

ANIM_PRESETS = [
    ("walk_cycle",    "🚶 Walk Cycle",      "Procedural bipedal walk cycle",   preset_walk_cycle),
    ("idle_breathe",  "😮‍💨 Idle Breathe",   "Subtle breathing idle animation", preset_idle_breathe),
    ("head_look",     "👀 Head Look",        "Head turn & tilt animation",      preset_head_look),
]

ALL_CHARACTER_PRESETS = {p[0]: p[3] for p in ANIM_PRESETS}
