import bpy


class BlendPalProperties(bpy.types.PropertyGroup):

    prompt: bpy.props.StringProperty(
        name="Prompt",
        description="Describe what you want to build or change",
        default="",
        maxlen=2048,
    )
    ollama_url: bpy.props.StringProperty(
        name="Ollama URL",
        default="http://localhost:11434",
    )
    ollama_model: bpy.props.StringProperty(
        name="Model",
        description="e.g. llama3, codellama, mistral, deepseek-coder",
        default="llama3",
    )
    temperature: bpy.props.FloatProperty(
        name="Temperature",
        description="0=precise  1=creative",
        default=0.4, min=0.0, max=1.0,
    )
    clear_scene_before_build: bpy.props.BoolProperty(
        name="Clear Scene First",
        default=False,
    )
    use_random_seed: bpy.props.BoolProperty(
        name="Vary Output",
        default=True,
    )
    send_scene_context: bpy.props.BoolProperty(
        name="Send Scene Context to AI",
        description="Let AI see what objects already exist before generating code",
        default=True,
    )
    auto_frame_camera: bpy.props.BoolProperty(
        name="Auto-Frame After Build",
        description="Zoom viewport to fit all objects after building",
        default=True,
    )
    is_loading: bpy.props.BoolProperty(default=False)
    status_message: bpy.props.StringProperty(default="Ready — describe your scene")
    last_response: bpy.props.StringProperty(default="", maxlen=32767)
    chat_log: bpy.props.StringProperty(default="[]", maxlen=65535)
    conversation_history: bpy.props.StringProperty(default="[]", maxlen=32767)
    active_tab: bpy.props.EnumProperty(
        name="Tab",
        items=[
            ("CHAT",     "💬 Chat",     "Chat with BlendPal AI"),
            ("ANIMATE",  "🎬 Animate",  "AI animation & presets"),
            ("SCENE",    "🔍 Scene",    "Current scene inspector"),
            ("SETTINGS", "⚙️ Settings", "Model & connection settings"),
        ],
        default="CHAT",
    )

    # ── Animation ────────────────────────────────────────────────
    anim_prompt: bpy.props.StringProperty(
        name="Animation Prompt",
        description="Describe the animation you want",
        default="", maxlen=2048,
    )
    cam_anim_prompt: bpy.props.StringProperty(
        name="Camera Prompt",
        description="Describe the camera move (e.g. 'orbit slowly around the scene')",
        default="", maxlen=2048,
    )
    char_anim_prompt: bpy.props.StringProperty(
        name="Character Prompt",
        description="Describe the character animation (e.g. 'walk forward and wave')",
        default="", maxlen=2048,
    )
    anim_fps: bpy.props.IntProperty(
        name="FPS",
        description="Frames per second for presets",
        default=24, min=12, max=120,
    )
    anim_duration: bpy.props.FloatProperty(
        name="Duration (sec)",
        description="Duration for preset animations",
        default=3.0, min=0.5, max=30.0,
    )
    anim_sub_tab: bpy.props.EnumProperty(
        name="Animation Sub-Tab",
        items=[
            ("CAMERA",    "🎥 Camera",    "Camera animation"),
            ("CHARACTER", "🧍 Character", "Character & rig animation"),
        ],
        default="CAMERA",
    )


def register():
    bpy.utils.register_class(BlendPalProperties)
    bpy.types.Scene.blendpal = bpy.props.PointerProperty(type=BlendPalProperties)


def unregister():
    del bpy.types.Scene.blendpal
    bpy.utils.unregister_class(BlendPalProperties)
