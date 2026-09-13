# blender_mcp_bridge/tools/texturing.py

from mcp import types


def get_texturing_tools() -> list[types.Tool]:
    """Tools for Reference-Guided Mesh Coloring, Alignment, UV Texture Baking, and 3D Print Base Prep."""
    return [
        types.Tool(
            name="import_model_with_reference",
            description=(
                "Import a 3D model (STL, GLB, GLTF, OBJ, FBX) and align a reference photo. "
                "Automatically grounds the model to Z=0, centers its origin, and sets up a ReferenceCamera "
                "with the photo attached as a background guide."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "filepath": {
                        "type": "string",
                        "description": "Path to the 3D model file (STL, GLB, OBJ). Relative to BLENDER_ASSETS_DIR.",
                    },
                    "image_path": {
                        "type": "string",
                        "description": "Path to the reference photo/image (PNG, JPG). Relative to BLENDER_ASSETS_DIR.",
                    },
                    "reference_type": {
                        "type": "string",
                        "enum": ["CAMERA_BACKGROUND", "IMAGE_PLANE"],
                        "default": "CAMERA_BACKGROUND",
                        "description": "How the reference photo is attached.",
                    },
                    "scale_unit": {
                        "type": "number",
                        "default": 1.0,
                        "description": "Uniform scale factor applied on import.",
                    },
                    "ground_model": {
                        "type": "boolean",
                        "default": True,
                        "description": "Place the lowest point of the mesh on the ground plane (Z=0).",
                    },
                },
                "required": ["filepath"],
            },
        ),
        types.Tool(
            name="setup_reference_camera",
            description=(
                "Position and orient a ReferenceCamera to frame the model from a specific viewpoint "
                "(FRONT, BACK, LEFT, RIGHT, TOP, ISO) and load a reference photo."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "camera_name": {
                        "type": "string",
                        "default": "ReferenceCamera",
                        "description": "Name of camera to create or align.",
                    },
                    "target_object": {
                        "type": "string",
                        "description": "Name of mesh to frame. If omitted, uses active object.",
                    },
                    "image_path": {
                        "type": "string",
                        "description": "Path to reference image to display in background.",
                    },
                    "view_direction": {
                        "type": "string",
                        "enum": ["FRONT", "BACK", "LEFT", "RIGHT", "TOP", "ISO"],
                        "default": "FRONT",
                        "description": "Direction to view target object from.",
                    },
                    "focal_length_mm": {
                        "type": "number",
                        "default": 50.0,
                        "description": "Lens focal length in millimeters.",
                    },
                    "distance_factor": {
                        "type": "number",
                        "default": 2.2,
                        "description": "Multiplier on target bounding diameter to determine camera distance.",
                    },
                },
            },
        ),
        types.Tool(
            name="color_faces_by_rule",
            description=(
                "Assign a colored material slot to mesh faces matching geometric and normal constraints. "
                "Essential for preparing multi-color 3D prints (Bambu AMS / Prusa MMU) across distinct parts "
                "(e.g., hair, shirt, pants, boots, skin)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "object_name": {
                        "type": "string",
                        "description": "Target mesh object name.",
                    },
                    "material_name": {
                        "type": "string",
                        "description": "Material slot name (e.g., 'Mat_RedShirt', 'Mat_Skin').",
                    },
                    "hex_color": {
                        "type": "string",
                        "description": "Hex color code (e.g., '#FF3B30', '#1D1D1F').",
                    },
                    "z_min": {
                        "type": "number",
                        "description": "Minimum Z height in mm (world space).",
                    },
                    "z_max": {
                        "type": "number",
                        "description": "Maximum Z height in mm (world space).",
                    },
                    "x_min": {"type": "number", "description": "Minimum X in mm."},
                    "x_max": {"type": "number", "description": "Maximum X in mm."},
                    "y_min": {"type": "number", "description": "Minimum Y in mm."},
                    "y_max": {"type": "number", "description": "Maximum Y in mm."},
                    "normal_z_min": {
                        "type": "number",
                        "description": "Minimum upward normal vector component (-1.0 to 1.0).",
                    },
                    "normal_z_max": {
                        "type": "number",
                        "description": "Maximum upward normal vector component (-1.0 to 1.0).",
                    },
                    "roughness": {
                        "type": "number",
                        "default": 0.4,
                        "description": "Material roughness (0.0 to 1.0).",
                    },
                    "metallic": {
                        "type": "number",
                        "default": 0.0,
                        "description": "Material metallic value (0.0 to 1.0).",
                    },
                },
                "required": ["object_name", "material_name", "hex_color"],
            },
        ),
        types.Tool(
            name="project_and_bake_texture",
            description=(
                "Project a 2D reference photograph onto the 3D mesh from camera view and bake it into a "
                "clean, non-overlapping UV texture atlas using Blender Cycles."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "object_name": {
                        "type": "string",
                        "description": "Target mesh object name.",
                    },
                    "camera_name": {
                        "type": "string",
                        "default": "ReferenceCamera",
                        "description": "Camera to project view from.",
                    },
                    "image_path": {
                        "type": "string",
                        "description": "Path to reference image. If omitted, uses image attached to camera.",
                    },
                    "texture_resolution": {
                        "type": "integer",
                        "default": 1024,
                        "description": "Baked texture size in pixels (512, 1024, 2048).",
                    },
                    "margin": {
                        "type": "integer",
                        "default": 16,
                        "description": "Pixel bleed margin around UV islands.",
                    },
                },
                "required": ["object_name"],
            },
        ),
        types.Tool(
            name="get_mesh_color_slots",
            description="Query all material slots, hex colors, and face count/percentage distribution on a mesh.",
            inputSchema={
                "type": "object",
                "properties": {
                    "object_name": {
                        "type": "string",
                        "description": "Name of mesh to inspect.",
                    },
                },
                "required": ["object_name"],
            },
        ),
        types.Tool(
            name="separate_mesh_by_material",
            description="Splits a multi-material mesh into individual child objects per material slot (for legacy slicers).",
            inputSchema={
                "type": "object",
                "properties": {
                    "object_name": {
                        "type": "string",
                        "description": "Name of mesh to separate.",
                    },
                },
                "required": ["object_name"],
            },
        ),
        types.Tool(
            name="add_model_base",
            description=(
                "Generates a solid mounting base / display plinth underneath a model for 3D printing stability. "
                "Supports CYLINDER, HEXAGON, and BOX shapes with optional boolean fusion."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "object_name": {
                        "type": "string",
                        "description": "Name of model to place base under.",
                    },
                    "shape": {
                        "type": "string",
                        "enum": ["CYLINDER", "HEXAGON", "BOX"],
                        "default": "CYLINDER",
                        "description": "Shape of the base plinth.",
                    },
                    "height": {
                        "type": "number",
                        "default": 3.0,
                        "description": "Height/thickness of the base in mm.",
                    },
                    "radius_or_width": {
                        "type": "number",
                        "description": "Custom radius/width in mm. If omitted, automatically sized to fit model footprint.",
                    },
                    "chamfer_top": {
                        "type": "boolean",
                        "default": True,
                        "description": "Bevel / chamfer the top edge of the base.",
                    },
                    "boolean_union": {
                        "type": "boolean",
                        "default": False,
                        "description": "Fuse base directly into model mesh via Boolean Union.",
                    },
                },
                "required": ["object_name"],
            },
        ),
        types.Tool(
            name="get_viewport_screenshot",
            description=(
                "Capture a high-resolution preview screenshot from a camera or the active view. "
                "Enables AI visual verification of mesh alignment, color boundaries, and 3D print readiness."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "camera_name": {
                        "type": "string",
                        "description": "Camera to capture from. Defaults to active camera or ReferenceCamera.",
                    },
                    "output_path": {
                        "type": "string",
                        "default": "screenshot.png",
                        "description": "Output path for image file relative to BLENDER_ASSETS_DIR.",
                    },
                    "width": {
                        "type": "integer",
                        "default": 1024,
                        "description": "Image width in pixels.",
                    },
                    "height": {
                        "type": "integer",
                        "default": 1024,
                        "description": "Image height in pixels.",
                    },
                    "return_base64": {
                        "type": "boolean",
                        "default": False,
                        "description": "Include base64-encoded image string in response.",
                    },
                },
            },
        ),
        types.Tool(
            name="auto_color_from_reference",
            description=(
                "Automatically colorizes a 3D mesh for multi-color 3D printing (Bambu AMS / Prusa MMU) "
                "by projecting camera rays to sample a 2D reference image, clustering colors via K-Means "
                "or snapping to a target palette, and assigning discrete material slots with zero hardcoding."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "object_name": {
                        "type": "string",
                        "description": "Target mesh object name.",
                    },
                    "image_path": {
                        "type": "string",
                        "description": "Path to 2D reference photo/illustration (PNG, JPG). Relative to BLENDER_ASSETS_DIR.",
                    },
                    "color_count": {
                        "type": "integer",
                        "default": 4,
                        "description": "Number of discrete AMS filament colors to cluster (2 to 16).",
                    },
                    "palette": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional list of hex colors to snap to (e.g. ['#1E824C', '#E5B834', '#1E2024', '#E74C3C']).",
                    },
                    "view_direction": {
                        "type": "string",
                        "enum": ["FRONT", "BACK", "LEFT", "RIGHT", "TOP", "ISO"],
                        "default": "ISO",
                        "description": "Reference viewpoint angle.",
                    },
                    "camera_name": {
                        "type": "string",
                        "default": "ReferenceCamera",
                        "description": "Camera name used for projection.",
                    },
                    "focal_length_mm": {
                        "type": "number",
                        "default": 50.0,
                        "description": "Camera focal length in mm.",
                    },
                    "distance_factor": {
                        "type": "number",
                        "default": 2.2,
                        "description": "Distance factor from model bounding box.",
                    },
                    "ignore_background": {
                        "type": "boolean",
                        "default": True,
                        "description": "Ignore white/transparent background pixels in the reference image.",
                    },
                    "roughness": {
                        "type": "number",
                        "default": 0.35,
                        "description": "Material roughness value.",
                    },
                    "metallic": {
                        "type": "number",
                        "default": 0.1,
                        "description": "Material metallic value.",
                    },
                },
                "required": ["object_name", "image_path"],
            },
        ),
    ]
