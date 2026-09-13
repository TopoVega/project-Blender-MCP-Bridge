# blender_mcp_addon/tools/printing.py

import os

import addon_utils  # type: ignore
import bmesh  # type: ignore
import bpy  # type: ignore

from ..utils import get_object


class PrintingTools:
    def set_scene_units(self, system="METRIC", length_unit="MILLIMETERS", scale=0.001):
        """Set scale and length units for the scene (crucial for 3D printing)."""
        scene = bpy.context.scene
        scene.unit_settings.system = system
        scene.unit_settings.length_unit = length_unit
        scene.unit_settings.scale_length = scale
        return {
            "success": True,
            "message": f"Scene units set to {system} ({length_unit}) with scale {scale}.",
        }

    def check_mesh_for_printing(self, object_name):
        """Analyze mesh topology for watertight/manifold checks."""
        obj = get_object(object_name)
        if obj.type != "MESH":
            return {
                "success": False,
                "error": f"Object '{object_name}' is not a mesh (type: {obj.type})",
            }

        # Try to use 3D Print Toolbox addon if enabled or enable it
        is_enabled, is_loaded = addon_utils.check("object_print3d_utils")
        if not is_enabled:
            try:
                addon_utils.enable("object_print3d_utils", default_saved=False)
                is_enabled = True
            except Exception as e:
                print(f"[MCP] Warning: Failed to enable object_print3d_utils addon: {e}")

        # Fallback and exact computation using BMesh
        bm = bmesh.new()
        bm.from_mesh(obj.data)

        # Calculate stats
        boundary_edges = [e for e in bm.edges if e.is_boundary]
        multi_manifold_edges = [e for e in bm.edges if not e.is_manifold and not e.is_boundary]
        degenerate_edges = [e for e in bm.edges if e.calc_length() <= 1e-6]
        degenerate_faces = [f for f in bm.faces if f.calc_area() <= 1e-6]

        # Check volume
        volume = 0.0
        try:
            volume = bm.calc_volume()
        except Exception:
            # Severely broken meshes might cause calculation error
            volume = -1.0

        bm.free()

        is_watertight = len(boundary_edges) == 0 and len(multi_manifold_edges) == 0

        report = {
            "success": True,
            "object_name": object_name,
            "is_watertight": is_watertight,
            "boundary_edges_count": len(boundary_edges),
            "multi_manifold_edges_count": len(multi_manifold_edges),
            "degenerate_edges_count": len(degenerate_edges),
            "degenerate_faces_count": len(degenerate_faces),
            "volume_cubic_meters": volume,
            "message": f"Mesh check completed for '{object_name}'.",
        }

        # If the 3D-Print Toolbox was successfully loaded, we can run print3d_check_all to populate Blender's UI
        if is_enabled:
            try:
                # Store active object & mode
                old_active = bpy.context.view_layer.objects.active
                bpy.context.view_layer.objects.active = obj

                # Check all operator
                bpy.ops.mesh.print3d_check_all()

                # Restore active object
                bpy.context.view_layer.objects.active = old_active
                report["message"] += " UI panel reports populated."
            except Exception as e:
                report["message"] += f" (Note: Failed to populate UI reports: {e})"

        return report

    def repair_mesh(self, object_name, merge_distance=0.0001, recalculate_normals=True):
        """Attempts automated repairs like remove doubles, normals recalculation, and hole filling."""
        obj = get_object(object_name)
        if obj.type != "MESH":
            return {
                "success": False,
                "error": f"Object '{object_name}' is not a mesh.",
            }

        # Store original state context
        original_active = bpy.context.view_layer.objects.active
        original_mode = obj.mode

        bpy.context.view_layer.objects.active = obj

        # Switch to Edit mode to perform repairs
        if obj.mode != "EDIT":
            bpy.ops.object.mode_set(mode="EDIT")

        # 1. Select all elements
        bpy.ops.mesh.select_all(action="SELECT")

        # 2. Merge doubles (remove overlapping vertices)
        bpy.ops.mesh.remove_doubles(threshold=merge_distance)

        # 3. Recalculate normals outside if requested
        if recalculate_normals:
            bpy.ops.mesh.normals_make_consistent(inside=False)

        # 4. Fill holes (Clean up boundary edges)
        bpy.ops.mesh.fill_holes(sides=0)  # sides=0 means fill all holes

        # Return to original mode
        if obj.mode != original_mode:
            bpy.ops.object.mode_set(mode=original_mode)
        bpy.context.view_layer.objects.active = original_active

        # Recheck status
        check_report = self.check_mesh_for_printing(object_name)

        return {
            "success": True,
            "message": f"Repair operations performed on '{object_name}'.",
            "check_after_repair": check_report,
        }

    def apply_voxel_remesh(self, object_name, voxel_size=0.1, adaptivity=0.0, clean_geometry=True):
        """Applies a voxel remesh modifier to fuse overlapping parts and make it manifold."""
        obj = get_object(object_name)

        # Store original active object
        original_active = bpy.context.view_layer.objects.active
        bpy.context.view_layer.objects.active = obj

        # Create and apply Remesh modifier
        mod_name = "MCPServer_VoxelRemesh"
        mod = obj.modifiers.new(name=mod_name, type="REMESH")
        mod.mode = "VOXEL"
        mod.voxel_size = voxel_size
        mod.adaptivity = adaptivity
        mod.use_remove_disconnected = clean_geometry

        # Apply modifier
        try:
            bpy.ops.object.modifier_apply(modifier=mod_name)
            msg = f"Voxel remesh modifier applied to '{object_name}' with voxel_size={voxel_size}."
        except Exception as e:
            # Cleanup if modifier apply failed
            obj.modifiers.remove(mod)
            return {"success": False, "error": f"Failed to apply remesh modifier: {e}"}

        # Restore active object
        bpy.context.view_layer.objects.active = original_active

        # Run topology check
        check_report = self.check_mesh_for_printing(object_name)

        return {
            "success": True,
            "message": msg,
            "check_after_remesh": check_report,
        }

    def export_model(self, object_name=None, filepath=None, format="STL", selection_only=True):
        """Export object(s) to STL, 3MF, or GLB format. Relative paths are resolved against BLENDER_ASSETS_DIR."""
        if not filepath:
            name_to_use = object_name if object_name else "scene_export"
            format_upper = format.upper()
            if format_upper == "STL":
                ext = ".stl"
            elif format_upper == "3MF":
                ext = ".3mf"
            elif format_upper in ("GLB", "GLTF"):
                ext = ".glb"
            else:
                ext = f".{format.lower()}"
            filepath = f"{name_to_use}{ext}"

        # Resolve relative path using BLENDER_ASSETS_DIR
        if not os.path.isabs(filepath):
            assets_dir = os.environ.get("BLENDER_ASSETS_DIR")
            if assets_dir:
                filepath = os.path.join(assets_dir, filepath)
            else:
                filepath = os.path.abspath(filepath)

        # Ensure directory path exists
        dirpath = os.path.dirname(filepath)
        if dirpath and not os.path.exists(dirpath):
            os.makedirs(dirpath, exist_ok=True)

        # Always ensure we are in Object Mode — previous sculpt/edit ops can
        # leave Blender in a mode where select_all is unavailable.
        try:
            if bpy.context.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass

        original_active = bpy.context.view_layer.objects.active
        selected_objects = bpy.context.selected_objects.copy()

        # Set selection context
        if object_name:
            obj = get_object(object_name)
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
        elif not selection_only:
            bpy.ops.object.select_all(action="SELECT")

        format_upper = format.upper()

        try:
            if format_upper == "STL":
                # Check for Blender 4.x new stl export vs legacy
                if hasattr(bpy.ops.wm, "stl_export"):
                    bpy.ops.wm.stl_export(filepath=filepath, export_selected_objects=selection_only)
                else:
                    bpy.ops.export_mesh.stl(filepath=filepath, use_selection=selection_only)
            elif format_upper in ("GLB", "GLTF"):
                export_format = (
                    "GLB"
                    if format_upper == "GLB" or filepath.lower().endswith(".glb")
                    else "GLTF_SEPARATE"
                )
                bpy.ops.export_scene.gltf(
                    filepath=filepath,
                    export_format=export_format,
                    use_selection=selection_only,
                    export_materials="EXPORT",
                )
            elif format_upper == "3MF":
                # 3MF export - search dynamically for any registered 3MF exporter operator
                exported = False
                export_error = None
                available_3mf_ops = []

                for mod_name in dir(bpy.ops):
                    try:
                        mod = getattr(bpy.ops, mod_name)
                        for op_name in dir(mod):
                            name_lower = f"{mod_name}.{op_name}".lower()
                            if (
                                "3mf" in name_lower or "threemf" in name_lower
                            ) and "export" in name_lower:
                                available_3mf_ops.append(
                                    (f"{mod_name}.{op_name}", getattr(mod, op_name))
                                )
                    except Exception:
                        pass

                for op_full_name, op in available_3mf_ops:
                    try:
                        # Try with standard kwargs
                        try:
                            op(
                                filepath=filepath,
                                use_selection=selection_only,
                                export_materials=True,
                            )
                            exported = True
                            break
                        except TypeError:
                            pass

                        try:
                            op(filepath=filepath, use_selection=selection_only)
                            exported = True
                            break
                        except TypeError:
                            pass

                        try:
                            op(filepath=filepath)
                            exported = True
                            break
                        except TypeError:
                            pass
                    except Exception as e:
                        export_error = f"{op_full_name}: {e}"

                if not exported:
                    # Also try standard known locations directly
                    for candidate in [
                        lambda: bpy.ops.export_scene.threemf(
                            filepath=filepath, use_selection=selection_only
                        ),
                        lambda: bpy.ops.export_mesh.threemf(
                            filepath=filepath, use_selection=selection_only
                        ),
                        lambda: bpy.ops.wm.threemf_export(filepath=filepath),
                        lambda: bpy.ops.threemf.export(filepath=filepath),
                    ]:
                        try:
                            candidate()
                            exported = True
                            break
                        except Exception as e:
                            export_error = str(e)

                if not exported:
                    detected_names = [name for name, _ in available_3mf_ops]
                    raise AttributeError(
                        f"Could not execute 3MF export. Detected 3MF operators: {detected_names}. Last error: {export_error}"
                    )
            else:
                raise ValueError(f"Unsupported export format: {format}")
        except Exception as e:
            return {"success": False, "error": f"Failed to export: {str(e)}"}
        finally:
            # Restore selection state
            if object_name:
                bpy.ops.object.select_all(action="DESELECT")
                for o in selected_objects:
                    try:
                        o.select_set(True)
                    except Exception:
                        pass
                bpy.context.view_layer.objects.active = original_active

        # Post-process 3MF to ensure 1:1 scale matrix and modern Bambu Studio config compatibility
        if format_upper == "3MF" and os.path.exists(filepath):
            try:
                import json
                import re
                import zipfile

                with zipfile.ZipFile(filepath, "r") as zin:
                    files = {name: zin.read(name) for name in zin.namelist()}

                modified = False

                # 1. Normalize 1000x transform matrices written by Blender 3MF exporter
                if "3D/3dmodel.model" in files:
                    model_xml = files["3D/3dmodel.model"].decode("utf-8")

                    def fix_transform(match):
                        raw_vals = match.group(1)
                        vals = [float(x) for x in raw_vals.split()]
                        if len(vals) == 12:
                            if (
                                abs(vals[0] - 1000.0) < 5.0
                                and abs(vals[4] - 1000.0) < 5.0
                                and abs(vals[8] - 1000.0) < 5.0
                            ):
                                vals[0] /= 1000.0
                                vals[4] /= 1000.0
                                vals[8] /= 1000.0
                                vals[9] /= 1000.0
                                vals[10] /= 1000.0
                                vals[11] /= 1000.0
                                formatted = " ".join(f"{v:.9f}" for v in vals)
                                return f'transform="{formatted}"'
                        return match.group(0)

                    new_model_xml = re.sub(r'transform="([^"]+)"', fix_transform, model_xml)
                    if new_model_xml != model_xml:
                        files["3D/3dmodel.model"] = new_model_xml.encode("utf-8")
                        modified = True

                # 2. Modernize project_settings.config for Bambu Studio
                if "Metadata/project_settings.config" in files:
                    try:
                        config = json.loads(
                            files["Metadata/project_settings.config"].decode("utf-8")
                        )
                        if config.get("ensure_vertical_shell_thickness") == "ensure_all":
                            config["ensure_vertical_shell_thickness"] = "enabled"
                            files["Metadata/project_settings.config"] = json.dumps(
                                config, indent=4
                            ).encode("utf-8")
                            modified = True
                    except Exception:
                        pass

                if modified:
                    with zipfile.ZipFile(filepath, "w", compression=zipfile.ZIP_DEFLATED) as zout:
                        for name, content in files.items():
                            zout.writestr(name, content)
            except Exception:
                pass

        return {
            "success": True,
            "filepath": filepath,
            "format": format_upper,
            "message": f"Successfully exported to '{filepath}'.",
        }

    def import_model(self, filepath):
        """Import a 3D model file (STL, OBJ, FBX, GLB, GLTF) into the scene and keep it."""
        import os

        if not filepath:
            return {"success": False, "error": "No filepath provided."}

        # Resolve path if relative
        if not os.path.isabs(filepath):
            # Check environment variable BLENDER_ASSETS_DIR if it exists
            assets_dir = os.environ.get("BLENDER_ASSETS_DIR")
            if assets_dir:
                filepath = os.path.join(assets_dir, filepath)
            else:
                # Try relative to workspace/current dir
                filepath = os.path.abspath(filepath)

        if not os.path.exists(filepath):
            return {"success": False, "error": f"File not found: {filepath}"}

        # Deselect all objects first to track what gets imported
        try:
            if bpy.context.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass
        bpy.ops.object.select_all(action="DESELECT")

        ext = os.path.splitext(filepath)[1].lower()
        try:
            if ext == ".stl":
                if hasattr(bpy.ops.wm, "stl_import"):
                    bpy.ops.wm.stl_import(filepath=filepath)
                else:
                    bpy.ops.import_mesh.stl(filepath=filepath)
            elif ext == ".obj":
                if hasattr(bpy.ops.wm, "obj_import"):
                    bpy.ops.wm.obj_import(filepath=filepath)
                else:
                    bpy.ops.import_scene.obj(filepath=filepath)
            elif ext == ".fbx":
                bpy.ops.import_scene.fbx(filepath=filepath)
            elif ext in (".glb", ".gltf"):
                bpy.ops.import_scene.gltf(filepath=filepath)
            else:
                return {"success": False, "error": f"Unsupported file format: {ext}"}
        except Exception as e:
            return {"success": False, "error": f"Failed to import model: {str(e)}"}

        imported_objects = [o.name for o in bpy.context.selected_objects]
        if not imported_objects:
            return {"success": False, "error": "No objects were imported."}

        # Set the active object to the first imported object
        bpy.context.view_layer.objects.active = bpy.context.selected_objects[0]

        return {
            "success": True,
            "message": f"Successfully imported {len(imported_objects)} object(s) from '{filepath}'.",
            "imported_objects": imported_objects,
        }

    def add_model_base(
        self,
        object_name,
        shape="CYLINDER",
        height=3.0,
        radius_or_width=None,
        chamfer_top=True,
        boolean_union=False,
    ):
        """Adds a display plinth / mounting base underneath a model for 3D printing stability."""
        obj = get_object(object_name)
        if obj.type != "MESH":
            return {"success": False, "error": f"Object '{object_name}' is not a mesh."}

        # Ensure object mode
        if bpy.context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")

        import mathutils

        # Get bounding box of target in world space
        bbox_corners = [obj.matrix_world @ mathutils.Vector(corner) for corner in obj.bound_box]
        min_x = min(c.x for c in bbox_corners)
        max_x = max(c.x for c in bbox_corners)
        min_y = min(c.y for c in bbox_corners)
        max_y = max(c.y for c in bbox_corners)
        min_z = min(c.z for c in bbox_corners)

        center_x = (min_x + max_x) / 2.0
        center_y = (min_y + max_y) / 2.0
        width_x = max_x - min_x
        depth_y = max_y - min_y

        base_dim = max(width_x, depth_y)
        if radius_or_width is None or radius_or_width <= 0:
            calc_radius = (base_dim / 2.0) * 1.15
        else:
            calc_radius = radius_or_width

        base_obj_name = f"{obj.name}_Base"
        base_z_center = min_z - (height / 2.0) + 0.1  # 0.1mm overlap for boolean union

        shape_upper = shape.upper()
        if shape_upper == "CYLINDER":
            bpy.ops.mesh.primitive_cylinder_add(
                radius=calc_radius,
                depth=height,
                vertices=64,
                location=(center_x, center_y, base_z_center),
            )
        elif shape_upper == "HEXAGON":
            bpy.ops.mesh.primitive_cylinder_add(
                radius=calc_radius,
                depth=height,
                vertices=6,
                location=(center_x, center_y, base_z_center),
            )
        elif shape_upper in ("BOX", "RECTANGLE", "CUBE"):
            size_x = calc_radius * 2.0 if radius_or_width else width_x * 1.2
            size_y = calc_radius * 2.0 if radius_or_width else depth_y * 1.2
            bpy.ops.mesh.primitive_cube_add(
                size=1.0,
                location=(center_x, center_y, base_z_center),
            )
            base_created = bpy.context.active_object
            base_created.scale = (size_x, size_y, height)
            bpy.ops.object.transform_apply(scale=True)
        else:
            return {"success": False, "error": f"Unsupported base shape: {shape}"}

        base_obj = bpy.context.active_object
        base_obj.name = base_obj_name

        # Optionally bevel / chamfer the top edges
        if chamfer_top:
            bev = base_obj.modifiers.new(name="BaseChamfer", type="BEVEL")
            bev.width = min(height * 0.3, 1.0)
            bev.segments = 2
            bev.limit_method = "ANGLE"
            bev.angle_limit = 0.785398  # ~45 deg
            try:
                bpy.ops.object.modifier_apply(modifier="BaseChamfer")
            except Exception:
                pass

        if boolean_union:
            # Union base into the target mesh
            bpy.context.view_layer.objects.active = obj
            bool_mod = obj.modifiers.new(name="BaseUnion", type="BOOLEAN")
            bool_mod.operation = "UNION"
            bool_mod.object = base_obj
            bool_mod.solver = "EXACT"
            try:
                bpy.ops.object.modifier_apply(modifier="BaseUnion")
                # Remove the standalone base object
                bpy.data.objects.remove(base_obj, do_unlink=True)
                return {
                    "success": True,
                    "message": f"Successfully created and boolean-unioned {shape_upper} base to '{obj.name}'.",
                    "object_name": obj.name,
                }
            except Exception as e:
                return {
                    "success": True,
                    "message": f"Created base '{base_obj.name}' but boolean union failed: {e}. Base kept as separate object.",
                    "base_object": base_obj.name,
                }

        return {
            "success": True,
            "message": f"Successfully created {shape_upper} base '{base_obj.name}' under '{obj.name}'.",
            "base_object": base_obj.name,
            "target_object": obj.name,
        }
