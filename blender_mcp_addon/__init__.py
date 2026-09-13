# blender_mcp_addon/__init__.py


import bpy  # type: ignore
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    PointerProperty,
    StringProperty,
)  # type: ignore

from .server import BlenderMCPServer
from .utils import DEFAULT_PORT

bl_info = {
    "name": "Blender MCP Bridge",
    "author": "seehiong",
    "version": (0, 1, 4),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > Blender MCP",
    "description": "Blender Model Context Protocol (MCP) server for AI agents with Reference-Guided Mesh Coloring & 3D Print Prep",
    "category": "Development",
}

_server_instance = None


class BLENDERMCP_OT_StartServer(bpy.types.Operator):
    """Start MCP Server"""

    bl_idname = "blendermcp.start_server"
    bl_label = "Start MCP Server"

    def execute(self, context):
        global _server_instance
        if _server_instance is None:
            _server_instance = BlenderMCPServer()
        _server_instance.start_server()
        self.report({"INFO"}, "MCP Server started")
        return {"FINISHED"}


class BLENDERMCP_OT_StopServer(bpy.types.Operator):
    """Stop MCP Server"""

    bl_idname = "blendermcp.stop_server"
    bl_label = "Stop MCP Server"

    def execute(self, context):
        global _server_instance
        if _server_instance:
            _server_instance.stop_server()
            self.report({"INFO"}, "MCP Server stopped")
        return {"FINISHED"}


class BLENDERMCP_OT_ImportModelAndReference(bpy.types.Operator):
    """Import Model (GLB/STL/OBJ) and Align Reference Photo"""

    bl_idname = "blendermcp.import_model_reference"
    bl_label = "Import Model & Reference"

    def execute(self, context):
        global _server_instance
        if _server_instance is None:
            _server_instance = BlenderMCPServer()

        props = context.scene.blendermcp_props
        if not props.model_filepath:
            self.report({"ERROR"}, "Please select a 3D Model file.")
            return {"CANCELLED"}

        res = _server_instance.setup_model_and_reference(
            filepath=props.model_filepath,
            image_path=props.reference_image_path if props.reference_image_path else None,
            ground_model=True,
        )
        if res.get("success"):
            self.report({"INFO"}, res.get("message", "Model imported."))
            return {"FINISHED"}
        else:
            self.report({"ERROR"}, res.get("error", "Import failed."))
            return {"CANCELLED"}


class BLENDERMCP_OT_AssignColor(bpy.types.Operator):
    """Assign Color to Selected Faces / Rule"""

    bl_idname = "blendermcp.assign_color"
    bl_label = "Assign Color"

    def execute(self, context):
        global _server_instance
        if _server_instance is None:
            _server_instance = BlenderMCPServer()

        props = context.scene.blendermcp_props
        obj = context.active_object
        if not obj or obj.type != "MESH":
            self.report({"ERROR"}, "Please select an active Mesh object.")
            return {"CANCELLED"}

        # Convert FloatVector to Hex
        col = props.active_color
        r, g, b = int(col[0] * 255), int(col[1] * 255), int(col[2] * 255)
        hex_color = f"#{r:02X}{g:02X}{b:02X}"

        z_min = props.z_min if props.use_z_filter else None
        z_max = props.z_max if props.use_z_filter else None

        res = _server_instance.select_faces_and_assign_material(
            object_name=obj.name,
            material_name=props.material_name,
            hex_color=hex_color,
            z_min=z_min,
            z_max=z_max,
        )
        if res.get("success"):
            self.report({"INFO"}, res.get("message", "Color assigned."))
            return {"FINISHED"}
        else:
            self.report({"ERROR"}, res.get("error", "Assignment failed."))
            return {"CANCELLED"}


class BLENDERMCP_OT_ProjectAndBake(bpy.types.Operator):
    """Project Camera View UV and Bake Texture"""

    bl_idname = "blendermcp.project_and_bake"
    bl_label = "Project & Bake Texture"

    def execute(self, context):
        global _server_instance
        if _server_instance is None:
            _server_instance = BlenderMCPServer()

        props = context.scene.blendermcp_props
        obj = context.active_object
        if not obj or obj.type != "MESH":
            self.report({"ERROR"}, "Please select an active Mesh object.")
            return {"CANCELLED"}

        res = _server_instance.project_and_bake_texture(
            object_name=obj.name,
            camera_name="ReferenceCamera",
            image_path=props.reference_image_path if props.reference_image_path else None,
            texture_resolution=int(props.bake_resolution),
        )
        if res.get("success"):
            self.report({"INFO"}, res.get("message", "Texture baked."))
            return {"FINISHED"}
        else:
            self.report({"ERROR"}, res.get("error", "Bake failed."))
            return {"CANCELLED"}


class BLENDERMCP_OT_AddModelBase(bpy.types.Operator):
    """Add Display Base / Plinth for 3D Printing"""

    bl_idname = "blendermcp.add_base"
    bl_label = "Add Model Base"

    def execute(self, context):
        global _server_instance
        if _server_instance is None:
            _server_instance = BlenderMCPServer()

        props = context.scene.blendermcp_props
        obj = context.active_object
        if not obj or obj.type != "MESH":
            self.report({"ERROR"}, "Please select an active Mesh object.")
            return {"CANCELLED"}

        res = _server_instance.add_model_base(
            object_name=obj.name,
            shape=props.base_shape,
            height=props.base_height,
            boolean_union=props.base_boolean_union,
        )
        if res.get("success"):
            self.report({"INFO"}, res.get("message", "Base created."))
            return {"FINISHED"}
        else:
            self.report({"ERROR"}, res.get("error", "Failed to create base."))
            return {"CANCELLED"}


class BLENDERMCP_OT_RepairAndCheckPrint(bpy.types.Operator):
    """Repair Mesh and Check Watertight Status"""

    bl_idname = "blendermcp.repair_check_print"
    bl_label = "Repair & Check Mesh"

    def execute(self, context):
        global _server_instance
        if _server_instance is None:
            _server_instance = BlenderMCPServer()

        obj = context.active_object
        if not obj or obj.type != "MESH":
            self.report({"ERROR"}, "Please select an active Mesh object.")
            return {"CANCELLED"}

        res = _server_instance.repair_mesh(object_name=obj.name)
        if res.get("success"):
            msg = res.get("message", "Mesh repaired.")
            check = res.get("check_after_repair", {})
            if check.get("is_watertight"):
                msg += " (Watertight ✓)"
            else:
                msg += f" (Non-manifold edges: {check.get('multi_manifold_edges_count', 0)})"
            self.report({"INFO"}, msg)
            return {"FINISHED"}
        else:
            self.report({"ERROR"}, res.get("error", "Repair failed."))
            return {"CANCELLED"}


class BLENDERMCP_OT_Export3MF(bpy.types.Operator):
    """Export Active Object to Multi-Material 3MF"""

    bl_idname = "blendermcp.export_3mf"
    bl_label = "Export Multi-Color 3MF"

    def execute(self, context):
        global _server_instance
        if _server_instance is None:
            _server_instance = BlenderMCPServer()

        obj = context.active_object
        if not obj or obj.type != "MESH":
            self.report({"ERROR"}, "Please select an active Mesh object.")
            return {"CANCELLED"}

        res = _server_instance.export_model(
            object_name=obj.name,
            format="3MF",
            selection_only=True,
        )
        if res.get("success"):
            self.report({"INFO"}, f"Exported: {res.get('filepath')}")
            return {"FINISHED"}
        else:
            self.report({"ERROR"}, res.get("error", "Export failed."))
            return {"CANCELLED"}


class BLENDERMCP_PG_Settings(bpy.types.PropertyGroup):
    """Settings property group for Blender MCP Bridge UI"""

    model_filepath: StringProperty(
        name="Model File",
        description="Path to GLB, STL, OBJ 3D model",
        subtype="FILE_PATH",
    )
    reference_image_path: StringProperty(
        name="Reference Photo",
        description="Path to reference photo/image",
        subtype="FILE_PATH",
    )
    active_color: FloatVectorProperty(
        name="Material Color",
        subtype="COLOR",
        size=4,
        min=0.0,
        max=1.0,
        default=(0.85, 0.2, 0.2, 1.0),
    )
    material_name: StringProperty(
        name="Material Name",
        default="Part_Color",
    )
    use_z_filter: BoolProperty(
        name="Filter by Height (Z)",
        default=False,
    )
    z_min: FloatProperty(
        name="Min Z (mm)",
        default=0.0,
    )
    z_max: FloatProperty(
        name="Max Z (mm)",
        default=50.0,
    )
    bake_resolution: EnumProperty(
        name="Bake Resolution",
        items=[
            ("512", "512 x 512", "Fast preview"),
            ("1024", "1024 x 1024", "Standard quality"),
            ("2048", "2048 x 2048", "High resolution"),
        ],
        default="1024",
    )
    base_shape: EnumProperty(
        name="Base Shape",
        items=[
            ("CYLINDER", "Circular Cylinder", "Round plinth"),
            ("HEXAGON", "Hexagonal", "Hex plinth"),
            ("BOX", "Rectangular Box", "Box plinth"),
        ],
        default="CYLINDER",
    )
    base_height: FloatProperty(
        name="Base Height (mm)",
        default=3.0,
        min=0.5,
        max=50.0,
    )
    base_boolean_union: BoolProperty(
        name="Fuse with Model (Union)",
        default=True,
    )


class BLENDERMCP_PT_Panel(bpy.types.Panel):
    """MCP Control Panel"""

    bl_label = "Blender MCP Bridge"
    bl_idname = "BLENDERMCP_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Blender MCP"

    def draw(self, context):
        global _server_instance
        layout = self.layout
        props = context.scene.blendermcp_props

        # Server Status Box
        box = layout.box()
        if _server_instance and _server_instance.running:
            row = box.row()
            row.label(text="Server: Running", icon="CHECKMARK")
            box.operator("blendermcp.stop_server", text="Stop MCP Server", icon="PAUSE")
        else:
            row = box.row()
            row.label(text="Server: Stopped", icon="X")
            row.alert = True
            box.operator("blendermcp.start_server", text="Start MCP Server", icon="PLAY")

        box.label(text=f"Port: {DEFAULT_PORT} | 95+ Tools", icon="NETWORK_DRIVE")

        # Ingestion & Alignment Section
        col_ref = layout.column(align=True)
        col_ref.label(text="1. Ingest Model & Reference", icon="IMAGE_PLANE")
        col_ref.prop(props, "model_filepath")
        col_ref.prop(props, "reference_image_path")
        col_ref.operator(
            "blendermcp.import_model_reference", text="Import & Setup Reference", icon="IMPORT"
        )

        layout.separator()

        # Coloring & Texturing Section
        col_mat = layout.column(align=True)
        col_mat.label(text="2. Reference-Guided Coloring", icon="MATERIAL")
        col_mat.prop(props, "material_name")
        col_mat.prop(props, "active_color")
        col_mat.prop(props, "use_z_filter")
        if props.use_z_filter:
            r = col_mat.row(align=True)
            r.prop(props, "z_min")
            r.prop(props, "z_max")
        col_mat.operator(
            "blendermcp.assign_color", text="Assign Color to Mesh", icon="COLORSET_01_HL"
        )

        col_mat.separator()
        col_mat.prop(props, "bake_resolution")
        col_mat.operator(
            "blendermcp.project_and_bake", text="Project & Bake UV Texture", icon="RENDER_STILL"
        )

        layout.separator()

        # 3D Print Preparation Section
        col_print = layout.column(align=True)
        col_print.label(text="3. 3D Print Preparation", icon="PRINTER")
        col_print.operator(
            "blendermcp.repair_check_print", text="Repair & Watertight Check", icon="CHECKLIST"
        )

        row_b = col_print.row(align=True)
        row_b.prop(props, "base_shape", text="")
        row_b.prop(props, "base_height", text="H")
        col_print.prop(props, "base_boolean_union")
        col_print.operator("blendermcp.add_base", text="Add Mounting Base", icon="MESH_CYLINDER")

        col_print.separator()
        col_print.operator(
            "blendermcp.export_3mf", text="Export Multi-Color 3MF (Bambu/Orca)", icon="EXPORT"
        )


classes = [
    BLENDERMCP_OT_StartServer,
    BLENDERMCP_OT_StopServer,
    BLENDERMCP_OT_ImportModelAndReference,
    BLENDERMCP_OT_AssignColor,
    BLENDERMCP_OT_ProjectAndBake,
    BLENDERMCP_OT_AddModelBase,
    BLENDERMCP_OT_RepairAndCheckPrint,
    BLENDERMCP_OT_Export3MF,
    BLENDERMCP_PG_Settings,
    BLENDERMCP_PT_Panel,
]


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.blendermcp_props = PointerProperty(type=BLENDERMCP_PG_Settings)


def unregister():
    global _server_instance
    if _server_instance:
        _server_instance.stop_server()
        _server_instance = None
    if hasattr(bpy.types.Scene, "blendermcp_props"):
        del bpy.types.Scene.blendermcp_props
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
