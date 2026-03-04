"""
scene_inspector.py
Gives the AI eyes into the current Blender scene.
Collects objects, materials, lights, cameras, and world settings
and returns a compact JSON summary the AI can reason over.
"""

import bpy
import json
import math


def get_scene_summary() -> dict:
    """Return a structured summary of the current Blender scene."""
    scene = bpy.context.scene
    summary = {
        "scene_name": scene.name,
        "frame_current": scene.frame_current,
        "frame_range": [scene.frame_start, scene.frame_end],
        "render_engine": scene.render.engine,
        "objects": [],
        "lights": [],
        "cameras": [],
        "collections": [],
        "world": _get_world_info(),
        "stats": _get_stats(),
    }

    for obj in scene.objects:
        if obj.type == "MESH":
            summary["objects"].append(_describe_mesh(obj))
        elif obj.type == "LIGHT":
            summary["lights"].append(_describe_light(obj))
        elif obj.type == "CAMERA":
            summary["cameras"].append(_describe_camera(obj))

    for col in bpy.data.collections:
        summary["collections"].append(col.name)

    return summary


def _describe_mesh(obj) -> dict:
    loc = obj.location
    rot = obj.rotation_euler
    scl = obj.scale
    dims = obj.dimensions

    mats = [m.name for m in obj.data.materials if m] if obj.data.materials else []

    return {
        "name": obj.name,
        "type": "MESH",
        "location": [round(loc.x, 3), round(loc.y, 3), round(loc.z, 3)],
        "rotation_deg": [
            round(math.degrees(rot.x), 1),
            round(math.degrees(rot.y), 1),
            round(math.degrees(rot.z), 1),
        ],
        "scale": [round(scl.x, 3), round(scl.y, 3), round(scl.z, 3)],
        "dimensions": [round(dims.x, 3), round(dims.y, 3), round(dims.z, 3)],
        "vertex_count": len(obj.data.vertices),
        "materials": mats,
        "visible": obj.visible_get(),
        "collection": obj.users_collection[0].name if obj.users_collection else "Scene",
    }


def _describe_light(obj) -> dict:
    light = obj.data
    loc = obj.location
    return {
        "name": obj.name,
        "type": light.type,
        "location": [round(loc.x, 3), round(loc.y, 3), round(loc.z, 3)],
        "energy": round(light.energy, 2),
        "color": [round(c, 3) for c in light.color],
        "shadow": light.use_shadow if hasattr(light, "use_shadow") else True,
    }


def _describe_camera(obj) -> dict:
    cam = obj.data
    loc = obj.location
    rot = obj.rotation_euler
    return {
        "name": obj.name,
        "location": [round(loc.x, 3), round(loc.y, 3), round(loc.z, 3)],
        "rotation_deg": [
            round(math.degrees(rot.x), 1),
            round(math.degrees(rot.y), 1),
            round(math.degrees(rot.z), 1),
        ],
        "lens_mm": round(cam.lens, 1),
        "clip_start": cam.clip_start,
        "clip_end": cam.clip_end,
        "is_active": bpy.context.scene.camera == obj,
    }


def _get_world_info() -> dict:
    world = bpy.context.scene.world
    if not world:
        return {"exists": False}
    info = {"name": world.name, "exists": True}
    if world.use_nodes:
        bg = world.node_tree.nodes.get("Background")
        if bg:
            color = bg.inputs[0].default_value
            strength = bg.inputs[1].default_value
            info["background_color"] = [round(c, 3) for c in color[:3]]
            info["background_strength"] = round(strength, 3)
    return info


def _get_stats() -> dict:
    scene = bpy.context.scene
    total_verts = 0
    total_faces = 0
    mesh_count = 0
    for obj in scene.objects:
        if obj.type == "MESH":
            mesh_count += 1
            total_verts += len(obj.data.vertices)
            total_faces += len(obj.data.polygons)
    return {
        "mesh_objects": mesh_count,
        "total_vertices": total_verts,
        "total_faces": total_faces,
        "total_objects": len(scene.objects),
        "total_lights": len([o for o in scene.objects if o.type == "LIGHT"]),
        "total_cameras": len([o for o in scene.objects if o.type == "CAMERA"]),
        "total_materials": len(bpy.data.materials),
    }


def scene_summary_as_text() -> str:
    """Return a compact, human-readable scene summary for the AI system prompt."""
    try:
        data = get_scene_summary()
        lines = [
            f"=== CURRENT BLENDER SCENE: '{data['scene_name']}' ===",
            f"Engine: {data['render_engine']} | Frame: {data['frame_current']}",
            "",
            f"STATS: {data['stats']['mesh_objects']} meshes, "
            f"{data['stats']['total_lights']} lights, "
            f"{data['stats']['total_cameras']} cameras, "
            f"{data['stats']['total_materials']} materials",
            "",
        ]

        if data["objects"]:
            lines.append("MESH OBJECTS:")
            for obj in data["objects"]:
                lines.append(
                    f"  • {obj['name']} | loc={obj['location']} | "
                    f"dims={obj['dimensions']} | mats={obj['materials']}"
                )
        else:
            lines.append("MESH OBJECTS: (none)")

        if data["lights"]:
            lines.append("LIGHTS:")
            for l in data["lights"]:
                lines.append(
                    f"  • {l['name']} [{l['type']}] | loc={l['location']} | energy={l['energy']}"
                )

        if data["cameras"]:
            lines.append("CAMERAS:")
            for c in data["cameras"]:
                active = " [ACTIVE]" if c["is_active"] else ""
                lines.append(
                    f"  • {c['name']}{active} | loc={c['location']} | lens={c['lens_mm']}mm"
                )

        if data["world"]["exists"]:
            w = data["world"]
            lines.append(
                f"WORLD: '{w.get('name', 'World')}' | "
                f"bg_color={w.get('background_color', 'N/A')} | "
                f"strength={w.get('background_strength', 'N/A')}"
            )

        lines.append("=== END SCENE DATA ===")
        return "\n".join(lines)
    except Exception as e:
        return f"[Scene inspection error: {e}]"
