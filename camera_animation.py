"""
camera_animation.py  —  BlendPal v4
Cinematic camera animation presets + AI system prompt.
Covers: orbits, fly-throughs, dolly/zoom, crane shots, handheld shake,
        rack focus simulation, and multi-waypoint paths.
"""

import bpy
import math
import random


# ─────────────────────────────────────────────────────────────────
#  AI SYSTEM PROMPT  —  camera animation specialist
# ─────────────────────────────────────────────────────────────────

CAMERA_AI_PROMPT = """
You are BlendPal Camera, an expert in cinematic Blender camera animation using Python (bpy).
Output ONLY raw executable Python. No markdown fences, no explanations.

CAMERA ANIMATION RULES:
1. Always get or create the active camera:
   cam = bpy.context.scene.camera
   if not cam:
       bpy.ops.object.camera_add()
       cam = bpy.context.active_object
       bpy.context.scene.camera = cam

2. Set frame range to match the animation:
   bpy.context.scene.frame_start = 1
   bpy.context.scene.frame_end = END_FRAME

3. Insert location + rotation keyframes together:
   cam.location = (x, y, z)
   cam.rotation_euler = (rx, ry, rz)  # always in radians
   cam.keyframe_insert(data_path="location", frame=f)
   cam.keyframe_insert(data_path="rotation_euler", frame=f)

4. For smooth curves, set BEZIER interpolation after all keyframes:
   if cam.animation_data and cam.animation_data.action:
       for fc in cam.animation_data.action.fcurves:
           for kp in fc.keyframe_points:
               kp.interpolation = 'BEZIER'

5. For orbit shots: use math.cos/sin to compute circular path around origin.

6. For fly-through: position camera at several waypoints along a path.

7. For crane/boom: camera rises vertically while tilting down.

8. For handheld: add small random offsets every few frames using random.uniform.

9. For depth of field: cam.data.dof.use_dof = True
   cam.data.dof.focus_distance = DIST
   cam.data.dof.aperture_fstop = 2.8

10. Always import math and random at the top.

LOOK-AT HELPER (point camera toward a world position):
  import mathutils
  direction = mathutils.Vector(target) - cam.location
  rot_quat = direction.to_track_quat('-Z', 'Y')
  cam.rotation_euler = rot_quat.to_euler()

Produce complete, runnable code every single time.
""".strip()


# ─────────────────────────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────────────────────────

def _get_or_create_camera():
    """Return the active scene camera, creating one if needed."""
    cam = bpy.context.scene.camera
    if cam:
        return cam
    bpy.ops.object.camera_add(location=(7, -7, 5))
    cam = bpy.context.active_object
    cam.name = "Camera_BlendPal"
    bpy.context.scene.camera = cam
    return cam


def _smooth_fcurves(obj):
    """Apply BEZIER interpolation to all f-curves on an object."""
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"


def _look_at(cam, target=(0, 0, 0)):
    """Point the camera toward a world-space target."""
    import mathutils
    direction = mathutils.Vector(target) - cam.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam.rotation_euler = rot_quat.to_euler()


# ─────────────────────────────────────────────────────────────────
#  ORBIT PRESETS
# ─────────────────────────────────────────────────────────────────

def preset_orbit_full(fps=24, duration_sec=6.0, radius=8.0, height=4.0,
                      target=(0, 0, 0), clockwise=False):
    """Full 360° orbit around the scene origin."""
    cam = _get_or_create_camera()
    end_frame = int(fps * duration_sec)
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, end_frame)
    direction = -1 if clockwise else 1

    for f in range(1, end_frame + 1):
        angle = direction * (2 * math.pi) * (f - 1) / (end_frame - 1)
        cam.location.x = target[0] + radius * math.cos(angle)
        cam.location.y = target[1] + radius * math.sin(angle)
        cam.location.z = target[2] + height
        _look_at(cam, target)
        cam.keyframe_insert(data_path="location",       frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)

    # Linear interpolation keeps orbit smooth
    if cam.animation_data and cam.animation_data.action:
        for fc in cam.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

    return f"✓ 360° orbit over {duration_sec}s (r={radius}, h={height})."


def preset_orbit_arc(fps=24, duration_sec=4.0, radius=8.0, height=4.0,
                     arc_degrees=180, target=(0, 0, 0)):
    """Orbit through a partial arc (default 180°)."""
    cam = _get_or_create_camera()
    end_frame = int(fps * duration_sec)
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, end_frame)
    arc_rad = math.radians(arc_degrees)

    for f in range(1, end_frame + 1):
        angle = arc_rad * (f - 1) / (end_frame - 1)
        cam.location.x = target[0] + radius * math.cos(angle)
        cam.location.y = target[1] + radius * math.sin(angle)
        cam.location.z = target[2] + height
        _look_at(cam, target)
        cam.keyframe_insert(data_path="location",       frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)

    _smooth_fcurves(cam)
    return f"✓ {arc_degrees}° arc orbit over {duration_sec}s."


def preset_orbit_rising(fps=24, duration_sec=5.0, radius=8.0,
                        start_height=1.0, end_height=8.0, target=(0, 0, 0)):
    """Orbit while rising — dramatic reveal shot."""
    cam = _get_or_create_camera()
    end_frame = int(fps * duration_sec)
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, end_frame)

    for f in range(1, end_frame + 1):
        t = (f - 1) / (end_frame - 1)
        angle = 2 * math.pi * t
        height = start_height + (end_height - start_height) * t
        cam.location.x = target[0] + radius * math.cos(angle)
        cam.location.y = target[1] + radius * math.sin(angle)
        cam.location.z = target[2] + height
        _look_at(cam, target)
        cam.keyframe_insert(data_path="location",       frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)

    if cam.animation_data and cam.animation_data.action:
        for fc in cam.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

    return f"✓ Rising orbit from h={start_height} to h={end_height} over {duration_sec}s."


# ─────────────────────────────────────────────────────────────────
#  FLY-THROUGH / DOLLY PRESETS
# ─────────────────────────────────────────────────────────────────

def preset_dolly_in(fps=24, duration_sec=3.0, push_factor=0.5):
    """Push camera forward toward the scene — classic dolly in."""
    cam = _get_or_create_camera()
    end_frame = int(fps * duration_sec)
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, end_frame)

    start = cam.location.copy()
    import mathutils
    forward = cam.matrix_world.to_quaternion() @ mathutils.Vector((0, 0, -1))
    dist = start.length * push_factor
    end_loc = start + forward * dist

    cam.location = start
    cam.keyframe_insert(data_path="location", frame=1)
    cam.location = end_loc
    cam.keyframe_insert(data_path="location", frame=end_frame)
    _smooth_fcurves(cam)

    return f"✓ Dolly in over {duration_sec}s."


def preset_dolly_out(fps=24, duration_sec=3.0, pull_factor=0.5):
    """Pull camera backward away from the scene."""
    cam = _get_or_create_camera()
    end_frame = int(fps * duration_sec)
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, end_frame)

    start = cam.location.copy()
    import mathutils
    forward = cam.matrix_world.to_quaternion() @ mathutils.Vector((0, 0, -1))
    dist = start.length * pull_factor
    end_loc = start - forward * dist

    cam.location = start
    cam.keyframe_insert(data_path="location", frame=1)
    cam.location = end_loc
    cam.keyframe_insert(data_path="location", frame=end_frame)
    _smooth_fcurves(cam)

    return f"✓ Dolly out over {duration_sec}s."


def preset_flythrough_path(fps=24, duration_sec=6.0,
                           waypoints=None, target=(0, 0, 0)):
    """
    Fly the camera through a sequence of waypoints.
    Default path: sweeping approach from afar, banking around origin.
    """
    cam = _get_or_create_camera()
    end_frame = int(fps * duration_sec)
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, end_frame)

    if waypoints is None:
        waypoints = [
            (15, -15, 8),
            (10, -5,  5),
            (3,   3,  3),
            (-5,  8,  6),
            (-12, 2,  9),
        ]

    frames = [int(1 + i * (end_frame - 1) / (len(waypoints) - 1))
              for i in range(len(waypoints))]

    for wp, f in zip(waypoints, frames):
        cam.location = wp
        _look_at(cam, target)
        cam.keyframe_insert(data_path="location",       frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)

    _smooth_fcurves(cam)
    return f"✓ Fly-through via {len(waypoints)} waypoints over {duration_sec}s."


def preset_crane_shot(fps=24, duration_sec=4.0, start_height=0.5,
                      end_height=12.0, radius=8.0, target=(0, 0, 0)):
    """Crane/boom shot — camera rises and tilts down to reveal scene."""
    cam = _get_or_create_camera()
    end_frame = int(fps * duration_sec)
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, end_frame)

    for f in range(1, end_frame + 1):
        t = (f - 1) / (end_frame - 1)
        # Ease-out with smoothstep
        t_smooth = t * t * (3 - 2 * t)
        height = start_height + (end_height - start_height) * t_smooth
        angle = math.radians(30) * t  # slight arc as rising
        cam.location.x = target[0] + radius * math.cos(angle + math.radians(45))
        cam.location.y = target[1] + radius * math.sin(angle + math.radians(45))
        cam.location.z = target[2] + height
        _look_at(cam, target)
        cam.keyframe_insert(data_path="location",       frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)

    _smooth_fcurves(cam)
    return f"✓ Crane shot from h={start_height} to h={end_height} over {duration_sec}s."


def preset_handheld(fps=24, duration_sec=3.0, intensity=0.05, drift=0.02):
    """Handheld camera feel — subtle random positional & rotational noise."""
    cam = _get_or_create_camera()
    end_frame = int(fps * duration_sec)
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, end_frame)

    base_loc = cam.location.copy()
    base_rot = cam.rotation_euler.copy()

    for f in range(1, end_frame + 1):
        cam.location.x = base_loc.x + random.gauss(0, intensity)
        cam.location.y = base_loc.y + random.gauss(0, intensity)
        cam.location.z = base_loc.z + random.gauss(0, intensity * 0.5)
        cam.rotation_euler.x = base_rot.x + random.gauss(0, math.radians(drift))
        cam.rotation_euler.y = base_rot.y + random.gauss(0, math.radians(drift * 0.5))
        cam.rotation_euler.z = base_rot.z + random.gauss(0, math.radians(drift))
        cam.keyframe_insert(data_path="location",       frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)

    # Constant interpolation = no smoothing (true handheld noise)
    if cam.animation_data and cam.animation_data.action:
        for fc in cam.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

    return f"✓ Handheld shake applied over {duration_sec}s (intensity={intensity})."


def preset_tracking_shot(fps=24, duration_sec=4.0,
                         start=(-8, 0, 3), end=(8, 0, 3), target=(0, 0, 1)):
    """Lateral tracking shot — camera slides sideways tracking a subject."""
    cam = _get_or_create_camera()
    end_frame = int(fps * duration_sec)
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, end_frame)

    cam.location = start
    _look_at(cam, target)
    cam.keyframe_insert(data_path="location",       frame=1)
    cam.keyframe_insert(data_path="rotation_euler", frame=1)

    cam.location = end
    _look_at(cam, target)
    cam.keyframe_insert(data_path="location",       frame=end_frame)
    cam.keyframe_insert(data_path="rotation_euler", frame=end_frame)

    _smooth_fcurves(cam)
    return f"✓ Lateral tracking shot over {duration_sec}s."


def preset_zoom_dof(fps=24, duration_sec=3.0,
                    focus_near=2.0, focus_far=10.0, fstop=1.8):
    """Animate depth-of-field focus pull (rack focus effect)."""
    cam = _get_or_create_camera()
    end_frame = int(fps * duration_sec)
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, end_frame)

    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = fstop

    cam.data.dof.focus_distance = focus_near
    cam.data.dof.keyframe_insert(data_path="focus_distance", frame=1)
    cam.data.dof.focus_distance = focus_far
    cam.data.dof.keyframe_insert(data_path="focus_distance", frame=end_frame)

    _smooth_fcurves(cam)
    return f"✓ Rack focus pull from {focus_near}m to {focus_far}m over {duration_sec}s."


# ─────────────────────────────────────────────────────────────────
#  PRESET REGISTRY
# ─────────────────────────────────────────────────────────────────

ORBIT_PRESETS = [
    ("orbit_full",    "🔵 Full 360° Orbit",    "Complete revolution around origin",     preset_orbit_full),
    ("orbit_arc",     "🌙 Arc Orbit (180°)",   "Half-circle orbit arc",                 preset_orbit_arc),
    ("orbit_rising",  "🌅 Rising Orbit",        "Orbit while rising for epic reveal",    preset_orbit_rising),
]

FLYTHROUGH_PRESETS = [
    ("dolly_in",      "🚂 Dolly In",           "Push toward the scene",                 preset_dolly_in),
    ("dolly_out",     "🚃 Dolly Out",          "Pull away from the scene",              preset_dolly_out),
    ("flythrough",    "✈️ Fly-Through",         "Sweep through scene via waypoints",     preset_flythrough_path),
    ("crane_shot",    "🏗️ Crane / Boom",        "Rise up and tilt down over scene",      preset_crane_shot),
    ("tracking_shot", "🎯 Tracking Shot",       "Lateral slide tracking a subject",      preset_tracking_shot),
    ("handheld",      "📷 Handheld",           "Subtle documentary handheld noise",     preset_handheld),
    ("rack_focus",    "🔍 Rack Focus (DOF)",   "Animate depth-of-field focus pull",     preset_zoom_dof),
]

ALL_CAMERA_PRESETS = {
    p[0]: p[3] for p in ORBIT_PRESETS + FLYTHROUGH_PRESETS
}
