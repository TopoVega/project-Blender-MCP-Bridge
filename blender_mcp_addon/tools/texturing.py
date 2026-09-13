# blender_mcp_addon/tools/texturing.py

import math
import os

import bmesh  # type: ignore
import bpy  # type: ignore
import mathutils  # type: ignore

from ..utils import get_object


class TexturingTools:
    """Tools for reference-guided mesh coloring, UV camera projection, and texture baking."""

    def setup_model_and_reference(
        self,
        filepath,
        image_path=None,
        reference_type="CAMERA_BACKGROUND",
        scale_unit=1.0,
        ground_model=True,
    ):
        """Imports a model (STL/GLB/OBJ), centers/grounds it, and sets up a reference camera with image guide."""
        # 1. Resolve model path
        if not os.path.isabs(filepath):
            assets_dir = os.environ.get("BLENDER_ASSETS_DIR")
            if assets_dir:
                filepath = os.path.join(assets_dir, filepath)
            else:
                filepath = os.path.abspath(filepath)

        if not os.path.exists(filepath):
            return {"success": False, "error": f"Model file not found: {filepath}"}

        # 2. Ingest model using printing tool helper
        import_res = self.import_model(filepath)
        if not import_res.get("success"):
            return import_res

        imported_names = import_res.get("imported_objects", [])
        if not imported_names:
            return {"success": False, "error": "No objects imported."}

        # Pick primary mesh object
        target_obj = None
        for name in imported_names:
            obj = bpy.data.objects.get(name)
            if obj and obj.type == "MESH":
                target_obj = obj
                break
        if not target_obj:
            target_obj = bpy.data.objects.get(imported_names[0])

        bpy.context.view_layer.objects.active = target_obj
        if bpy.context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")

        # 3. Apply scale if requested
        if scale_unit != 1.0:
            target_obj.scale = (scale_unit, scale_unit, scale_unit)
            bpy.ops.object.transform_apply(scale=True)

        # 4. Center origin to geometry bounds
        bpy.ops.object.select_all(action="DESELECT")
        target_obj.select_set(True)
        bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")

        # 5. Calculate bounding box in world space
        bbox = [target_obj.matrix_world @ mathutils.Vector(c) for c in target_obj.bound_box]
        min_x = min(c.x for c in bbox)
        max_x = max(c.x for c in bbox)
        min_y = min(c.y for c in bbox)
        max_y = max(c.y for c in bbox)
        min_z = min(c.z for c in bbox)
        max_z = max(c.z for c in bbox)

        dim_x = max_x - min_x
        dim_y = max_y - min_y
        dim_z = max_z - min_z

        # 6. Ground model to Z=0
        if ground_model:
            target_obj.location.x -= (min_x + max_x) / 2.0
            target_obj.location.y -= (min_y + max_y) / 2.0
            target_obj.location.z -= min_z
            bpy.ops.object.transform_apply(location=True)
            # Recompute bounds after grounding
            min_z = 0.0
            max_z = dim_z

        cam_info = None
        # 7. Setup Reference Camera / Background image if provided
        if image_path:
            if not os.path.isabs(image_path):
                assets_dir = os.environ.get("BLENDER_ASSETS_DIR")
                if assets_dir:
                    image_path = os.path.join(assets_dir, image_path)
                else:
                    image_path = os.path.abspath(image_path)

            cam_info = self.setup_reference_camera(
                camera_name="ReferenceCamera",
                target_object=target_obj.name,
                image_path=image_path if os.path.exists(image_path) else None,
                reference_type=reference_type,
            )

        return {
            "success": True,
            "message": f"Model '{target_obj.name}' imported and setup successfully.",
            "target_object": target_obj.name,
            "dimensions_mm": {
                "width_x": round(dim_x, 3),
                "depth_y": round(dim_y, 3),
                "height_z": round(dim_z, 3),
            },
            "reference_camera": cam_info,
        }

    def setup_reference_camera(
        self,
        camera_name="ReferenceCamera",
        target_object=None,
        image_path=None,
        view_direction="FRONT",
        focal_length_mm=50.0,
        distance_factor=2.2,
        reference_type="CAMERA_BACKGROUND",
    ):
        """Creates or aligns a camera to frame the target object, loading a reference photo."""
        # Find or create target object reference
        target = None
        if target_object:
            target = bpy.data.objects.get(target_object)
        if not target and bpy.context.active_object:
            target = bpy.context.active_object

        # Calculate target bounding center and radius
        if target and target.type == "MESH":
            bbox = [target.matrix_world @ mathutils.Vector(c) for c in target.bound_box]
            center = mathutils.Vector(
                (
                    (min(c.x for c in bbox) + max(c.x for c in bbox)) / 2.0,
                    (min(c.y for c in bbox) + max(c.y for c in bbox)) / 2.0,
                    (min(c.z for c in bbox) + max(c.z for c in bbox)) / 2.0,
                )
            )
            diag = max(
                max(c.x for c in bbox) - min(c.x for c in bbox),
                max(c.y for c in bbox) - min(c.y for c in bbox),
                max(c.z for c in bbox) - min(c.z for c in bbox),
            )
            dist = max(diag * distance_factor, 10.0)
        else:
            center = mathutils.Vector((0.0, 0.0, 0.0))
            dist = 100.0

        # Determine camera location and rotation by view direction
        dir_upper = view_direction.upper()
        if dir_upper == "FRONT":
            cam_loc = mathutils.Vector((center.x, center.y - dist, center.z))
            cam_rot = (math.radians(90), 0, 0)
        elif dir_upper == "BACK":
            cam_loc = mathutils.Vector((center.x, center.y + dist, center.z))
            cam_rot = (math.radians(90), 0, math.radians(180))
        elif dir_upper in ("LEFT", "SIDE_LEFT"):
            cam_loc = mathutils.Vector((center.x - dist, center.y, center.z))
            cam_rot = (math.radians(90), 0, math.radians(-90))
        elif dir_upper in ("RIGHT", "SIDE_RIGHT"):
            cam_loc = mathutils.Vector((center.x + dist, center.y, center.z))
            cam_rot = (math.radians(90), 0, math.radians(90))
        elif dir_upper == "TOP":
            cam_loc = mathutils.Vector((center.x, center.y, center.z + dist))
            cam_rot = (0, 0, 0)
        elif dir_upper in ("ISO", "ISOMETRIC"):
            cam_loc = mathutils.Vector(
                (center.x - dist * 0.7, center.y - dist * 0.7, center.z + dist * 0.7)
            )
            cam_rot = (math.radians(54.736), 0, math.radians(-45))
        else:
            cam_loc = mathutils.Vector((center.x, center.y - dist, center.z))
            cam_rot = (math.radians(90), 0, 0)

        # Create or update camera object
        cam_obj = bpy.data.objects.get(camera_name)
        if not cam_obj or cam_obj.type != "CAMERA":
            cam_data = bpy.data.cameras.new(name=camera_name)
            cam_obj = bpy.data.objects.new(name=camera_name, object_data=cam_data)
            bpy.context.scene.collection.objects.link(cam_obj)
        else:
            cam_data = cam_obj.data

        cam_data.lens = focal_length_mm
        cam_obj.location = cam_loc
        cam_obj.rotation_euler = cam_rot

        # Set as active camera in scene
        bpy.context.scene.camera = cam_obj

        # Load reference image if provided
        loaded_img_name = None
        if image_path and os.path.exists(image_path):
            img = bpy.data.images.load(image_path, check_existing=True)
            loaded_img_name = img.name

            if reference_type.upper() == "CAMERA_BACKGROUND":
                cam_data.show_background_images = True
                bg = None
                if cam_data.background_images:
                    bg = cam_data.background_images[0]
                else:
                    bg = cam_data.background_images.new()
                bg.image = img
                bg.display_depth = "FRONT"
                bg.alpha = 0.6
                bg.frame_method = "FIT"

                # Match scene render aspect ratio to image dimensions
                if img.size[0] > 0 and img.size[1] > 0:
                    bpy.context.scene.render.resolution_x = img.size[0]
                    bpy.context.scene.render.resolution_y = img.size[1]

        return {
            "success": True,
            "camera_name": cam_obj.name,
            "view_direction": dir_upper,
            "focal_length": focal_length_mm,
            "reference_image": loaded_img_name,
            "location": [round(v, 2) for v in cam_loc],
        }

    def select_faces_and_assign_material(
        self,
        object_name,
        material_name,
        hex_color="#FFFFFF",
        z_min=None,
        z_max=None,
        x_min=None,
        x_max=None,
        y_min=None,
        y_max=None,
        normal_z_min=None,
        normal_z_max=None,
        normal_x_min=None,
        normal_x_max=None,
        normal_y_min=None,
        normal_y_max=None,
        camera_name=None,
        screen_u_min=None,
        screen_u_max=None,
        screen_v_min=None,
        screen_v_max=None,
        only_facing_camera=False,
        sample_image_path=None,
        color_match_hex=None,
        color_distance_threshold=0.3,
        roughness=0.4,
        metallic=0.0,
    ):
        """Selects mesh faces matching geometric, normal, or camera/image-space criteria, and assigns a colored material slot (for MMU/AMS 3D printing)."""
        import bpy_extras  # type: ignore

        obj = get_object(object_name)
        if obj.type != "MESH":
            return {"success": False, "error": f"Object '{object_name}' is not a mesh."}

        # 1. Ensure object mode first to read clean data
        if bpy.context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")

        bpy.context.view_layer.objects.active = obj

        # 2. Get or create material
        mat = bpy.data.materials.get(material_name)
        if not mat:
            mat = bpy.data.materials.new(name=material_name)
            mat.use_nodes = True

        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if not bsdf:
            bsdf = mat.node_tree.nodes.new(type="ShaderNodeBsdfPrincipled")

        # Convert Hex to RGBA
        clean_hex = hex_color.lstrip("#")
        if len(clean_hex) == 6:
            r = int(clean_hex[0:2], 16) / 255.0
            g = int(clean_hex[2:4], 16) / 255.0
            b = int(clean_hex[4:6], 16) / 255.0
            rgba = (r, g, b, 1.0)
        else:
            rgba = (1.0, 1.0, 1.0, 1.0)

        bsdf.inputs["Base Color"].default_value = rgba
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic

        # Add material slot to object if missing
        mat_index = -1
        for idx, slot in enumerate(obj.material_slots):
            if slot.material and slot.material.name == mat.name:
                mat_index = idx
                break

        if mat_index == -1:
            obj.data.materials.append(mat)
            mat_index = len(obj.data.materials) - 1

        # Camera & image setup for projection if specified
        cam_obj = None
        if camera_name:
            cam_obj = bpy.data.objects.get(camera_name)
            if not cam_obj or cam_obj.type != "CAMERA":
                return {"success": False, "error": f"Camera '{camera_name}' not found."}

        img_data = None
        img_w, img_h = 0, 0
        if sample_image_path:
            if not os.path.isabs(sample_image_path):
                assets_dir = os.environ.get("BLENDER_ASSETS_DIR")
                if assets_dir:
                    sample_image_path = os.path.join(assets_dir, sample_image_path)
                else:
                    sample_image_path = os.path.abspath(sample_image_path)
            if os.path.exists(sample_image_path):
                loaded_img = bpy.data.images.load(sample_image_path, check_existing=True)
                img_w, img_h = loaded_img.size
                if img_w > 0 and img_h > 0:
                    img_data = list(loaded_img.pixels)

        target_rgb = None
        if color_match_hex:
            t_hex = color_match_hex.lstrip("#")
            if len(t_hex) == 6:
                target_rgb = (
                    int(t_hex[0:2], 16) / 255.0,
                    int(t_hex[2:4], 16) / 255.0,
                    int(t_hex[4:6], 16) / 255.0,
                )

        # 3. Enter Edit mode and use bmesh for selection
        bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(obj.data)
        bm.faces.ensure_lookup_table()

        total_faces = len(bm.faces)
        selected_count = 0

        # Transform matrix to evaluate in world coordinates
        mat_world = obj.matrix_world
        scene = bpy.context.scene

        for face in bm.faces:
            # Face center in world space
            center_world = mat_world @ face.calc_center_median()
            # Face normal in world space
            norm_world = (mat_world.to_3x3() @ face.normal).normalized()

            match = True
            if z_min is not None and center_world.z < z_min:
                match = False
            if z_max is not None and center_world.z > z_max:
                match = False
            if x_min is not None and center_world.x < x_min:
                match = False
            if x_max is not None and center_world.x > x_max:
                match = False
            if y_min is not None and center_world.y < y_min:
                match = False
            if y_max is not None and center_world.y > y_max:
                match = False

            if normal_z_min is not None and norm_world.z < normal_z_min:
                match = False
            if normal_z_max is not None and norm_world.z > normal_z_max:
                match = False
            if normal_x_min is not None and norm_world.x < normal_x_min:
                match = False
            if normal_x_max is not None and norm_world.x > normal_x_max:
                match = False
            if normal_y_min is not None and norm_world.y < normal_y_min:
                match = False
            if normal_y_max is not None and norm_world.y > normal_y_max:
                match = False

            # Camera View & Screen Space Filtering
            if match and cam_obj:
                cam_pos = cam_obj.matrix_world.translation
                view_vec = (cam_pos - center_world).normalized()
                cam_dot = norm_world.dot(view_vec)

                if only_facing_camera and cam_dot <= 0.05:
                    match = False

                if match:
                    co_2d = bpy_extras.object_utils.world_to_camera_view(
                        scene, cam_obj, center_world
                    )
                    u, v, depth = co_2d.x, co_2d.y, co_2d.z
                    if depth <= 0:
                        match = False
                    if screen_u_min is not None and u < screen_u_min:
                        match = False
                    if screen_u_max is not None and u > screen_u_max:
                        match = False
                    if screen_v_min is not None and v < screen_v_min:
                        match = False
                    if screen_v_max is not None and v > screen_v_max:
                        match = False

                    # Reference Image Color Sampling & Matching
                    if match and img_data and (0.0 <= u <= 1.0) and (0.0 <= v <= 1.0):
                        px = min(max(int(u * img_w), 0), img_w - 1)
                        py = min(max(int(v * img_h), 0), img_h - 1)
                        idx = (py * img_w + px) * 4
                        sample_r = img_data[idx]
                        sample_g = img_data[idx + 1]
                        sample_b = img_data[idx + 2]

                        if target_rgb:
                            dist = math.sqrt(
                                (sample_r - target_rgb[0]) ** 2
                                + (sample_g - target_rgb[1]) ** 2
                                + (sample_b - target_rgb[2]) ** 2
                            )
                            if dist > color_distance_threshold:
                                match = False

            if match:
                face.select = True
                face.material_index = mat_index
                selected_count += 1

        bmesh.update_edit_mesh(obj.data)
        bpy.ops.object.mode_set(mode="OBJECT")

        pct = round((selected_count / max(total_faces, 1)) * 100.0, 1)
        return {
            "success": True,
            "message": f"Assigned material '{material_name}' ({hex_color}) to {selected_count}/{total_faces} faces ({pct}%).",
            "material_name": material_name,
            "hex_color": hex_color,
            "faces_assigned": selected_count,
            "total_faces": total_faces,
            "coverage_percent": pct,
        }

    def project_and_bake_texture(
        self,
        object_name,
        camera_name="ReferenceCamera",
        image_path=None,
        texture_resolution=1024,
        margin=16,
        bake_type="EMIT",
    ):
        """Projects reference image coordinates onto mesh from camera view and bakes to a clean UV texture atlas."""
        obj = get_object(object_name)
        if obj.type != "MESH":
            return {"success": False, "error": f"Object '{object_name}' is not a mesh."}

        # Ensure active
        if bpy.context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)

        cam_obj = bpy.data.objects.get(camera_name)
        if not cam_obj or cam_obj.type != "CAMERA":
            return {"success": False, "error": f"Camera '{camera_name}' not found."}

        # 1. Create or ensure standard unwrapped UV layer: UVMap_Baked
        if "UVMap_Baked" not in obj.data.uv_layers:
            uv_baked = obj.data.uv_layers.new(name="UVMap_Baked")
        else:
            uv_baked = obj.data.uv_layers["UVMap_Baked"]

        # Run Smart UV Project on UVMap_Baked
        obj.data.uv_layers.active = uv_baked
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=66.0, island_margin=0.02)
        bpy.ops.object.mode_set(mode="OBJECT")

        # 2. Create Camera-Projected UV layer: UVMap_Projected
        if "UVMap_Projected" not in obj.data.uv_layers:
            uv_proj = obj.data.uv_layers.new(name="UVMap_Projected")
        else:
            uv_proj = obj.data.uv_layers["UVMap_Projected"]

        # Project camera coordinates directly to UV layer
        import bpy_extras

        scene = bpy.context.scene
        uv_data = uv_proj.data
        mat_world = obj.matrix_world
        for poly in obj.data.polygons:
            for loop_index in poly.loop_indices:
                vert_idx = obj.data.loops[loop_index].vertex_index
                vert_co = mat_world @ obj.data.vertices[vert_idx].co
                co_2d = bpy_extras.object_utils.world_to_camera_view(scene, cam_obj, vert_co)
                uv_data[loop_index].uv = (co_2d.x, co_2d.y)

        # 3. Load Source Image
        if image_path:
            if not os.path.isabs(image_path):
                assets_dir = os.environ.get("BLENDER_ASSETS_DIR")
                if assets_dir:
                    image_path = os.path.join(assets_dir, image_path)
                else:
                    image_path = os.path.abspath(image_path)
            source_img = bpy.data.images.load(image_path, check_existing=True)
        elif cam_obj.data.background_images and cam_obj.data.background_images[0].image:
            source_img = cam_obj.data.background_images[0].image
        else:
            return {"success": False, "error": "No reference image provided or attached to camera."}

        # 4. Create Destination Baked Image
        bake_img_name = f"{obj.name}_Baked_Texture"
        bake_img = bpy.data.images.get(bake_img_name)
        if not bake_img:
            bake_img = bpy.data.images.new(
                name=bake_img_name,
                width=texture_resolution,
                height=texture_resolution,
                alpha=True,
            )

        # 5. Setup Temporary Baking Material
        bake_mat_name = f"{obj.name}_BakeMat"
        bake_mat = bpy.data.materials.get(bake_mat_name) or bpy.data.materials.new(
            name=bake_mat_name
        )
        bake_mat.use_nodes = True
        nodes = bake_mat.node_tree.nodes
        links = bake_mat.node_tree.links
        nodes.clear()

        # Nodes for projection & baking
        uv_proj_node = nodes.new(type="ShaderNodeUVMap")
        uv_proj_node.uv_map = "UVMap_Projected"
        uv_proj_node.location = (-600, 200)

        src_tex_node = nodes.new(type="ShaderNodeTexImage")
        src_tex_node.image = source_img
        src_tex_node.location = (-350, 200)

        emit_node = nodes.new(type="ShaderNodeEmission")
        emit_node.location = (-100, 200)

        out_node = nodes.new(type="ShaderNodeOutputMaterial")
        out_node.location = (150, 200)

        # Target image node for baking (must be active and selected)
        target_tex_node = nodes.new(type="ShaderNodeTexImage")
        target_tex_node.image = bake_img
        target_tex_node.location = (-100, -100)
        target_tex_node.select = True
        nodes.active = target_tex_node

        # Link projection nodes
        links.new(uv_proj_node.outputs["UV"], src_tex_node.inputs["Vector"])
        links.new(src_tex_node.outputs["Color"], emit_node.inputs["Color"])
        links.new(emit_node.outputs["Emission"], out_node.inputs["Surface"])

        # Assign bake_mat to object
        obj.data.materials.clear()
        obj.data.materials.append(bake_mat)

        # Target UV layer active for baking destination
        obj.data.uv_layers["UVMap_Baked"].active_render = True

        # 6. Execute Cycles Bake
        orig_engine = bpy.context.scene.render.engine
        bpy.context.scene.render.engine = "CYCLES"
        bpy.context.scene.cycles.bake_type = "EMIT"

        try:
            bpy.ops.object.bake(type="EMIT", margin=margin, use_selected_to_active=False)
        except Exception as e:
            bpy.context.scene.render.engine = orig_engine
            return {"success": False, "error": f"Texture bake failed: {e}"}

        bpy.context.scene.render.engine = orig_engine

        # 7. Setup Final Shading Material using the baked texture
        final_mat_name = f"{obj.name}_Textured"
        final_mat = bpy.data.materials.get(final_mat_name) or bpy.data.materials.new(
            name=final_mat_name
        )
        final_mat.use_nodes = True
        f_nodes = final_mat.node_tree.nodes
        f_links = final_mat.node_tree.links
        f_nodes.clear()

        f_uv = f_nodes.new(type="ShaderNodeUVMap")
        f_uv.uv_map = "UVMap_Baked"
        f_uv.location = (-600, 0)

        f_tex = f_nodes.new(type="ShaderNodeTexImage")
        f_tex.image = bake_img
        f_tex.location = (-350, 0)

        f_bsdf = f_nodes.new(type="ShaderNodeBsdfPrincipled")
        f_bsdf.location = (-50, 0)

        f_out = f_nodes.new(type="ShaderNodeOutputMaterial")
        f_out.location = (250, 0)

        f_links.new(f_uv.outputs["UV"], f_tex.inputs["Vector"])
        f_links.new(f_tex.outputs["Color"], f_bsdf.inputs["Base Color"])
        f_links.new(f_bsdf.outputs["BSDF"], f_out.inputs["Surface"])

        obj.data.materials.clear()
        obj.data.materials.append(final_mat)

        return {
            "success": True,
            "message": f"Successfully baked texture from '{source_img.name}' onto '{obj.name}' at {texture_resolution}x{texture_resolution}.",
            "baked_image": bake_img.name,
            "resolution": texture_resolution,
            "material_name": final_mat_name,
        }

    def get_mesh_color_slots(self, object_name):
        """Returns details on all materials, hex colors, and face count distribution on the mesh."""
        obj = get_object(object_name)
        if obj.type != "MESH":
            return {"success": False, "error": f"Object '{object_name}' is not a mesh."}

        total_faces = len(obj.data.polygons)
        slots_info = []

        face_counts = {}
        for poly in obj.data.polygons:
            idx = poly.material_index
            face_counts[idx] = face_counts.get(idx, 0) + 1

        for idx, slot in enumerate(obj.material_slots):
            mat = slot.material
            mat_name = mat.name if mat else "None"
            hex_col = "#808080"
            if mat and mat.use_nodes:
                bsdf = mat.node_tree.nodes.get("Principled BSDF")
                if bsdf and "Base Color" in bsdf.inputs:
                    col = bsdf.inputs["Base Color"].default_value
                    hex_col = (
                        f"#{int(col[0] * 255):02x}{int(col[1] * 255):02x}{int(col[2] * 255):02x}"
                    )

            count = face_counts.get(idx, 0)
            pct = round((count / max(total_faces, 1)) * 100.0, 1)

            slots_info.append(
                {
                    "slot_index": idx,
                    "material_name": mat_name,
                    "hex_color": hex_col,
                    "face_count": count,
                    "coverage_percent": pct,
                }
            )

        return {
            "success": True,
            "object_name": obj.name,
            "total_faces": total_faces,
            "material_slots_count": len(slots_info),
            "slots": slots_info,
        }

    def separate_mesh_by_material(self, object_name):
        """Splits a mesh into distinct child objects per material slot (for legacy multi-material slicers)."""
        obj = get_object(object_name)
        if obj.type != "MESH":
            return {"success": False, "error": f"Object '{object_name}' is not a mesh."}

        if bpy.context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")

        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj

        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.separate(type="MATERIAL")
        bpy.ops.object.mode_set(mode="OBJECT")

        separated_objects = [o.name for o in bpy.context.selected_objects]

        return {
            "success": True,
            "object_name": object_name,
            "separated_objects": separated_objects,
            "count": len(separated_objects),
            "message": (
                f"Separated '{object_name}' into {len(separated_objects)} object(s) by material."
            ),
        }

    def auto_color_from_reference(
        self,
        object_name,
        image_path,
        color_count=4,
        palette=None,
        view_direction="ISO",
        camera_name="ReferenceCamera",
        focal_length_mm=50.0,
        distance_factor=2.2,
        ignore_background=True,
        roughness=0.35,
        metallic=0.1,
    ):
        """
        Automatically colorizes a 3D mesh for multi-color 3D printing (Bambu AMS / Prusa MMU)
        by projecting camera rays to sample a 2D reference image, clustering colors via K-Means
        or snapping to a target palette, and assigning discrete material slots with zero hardcoding.
        """
        import random

        import bpy_extras  # type: ignore

        obj = get_object(object_name)
        if obj.type != "MESH":
            return {"success": False, "error": f"Object '{object_name}' is not a mesh."}

        # 1. Resolve image path
        if not os.path.isabs(image_path):
            assets_dir = os.environ.get("BLENDER_ASSETS_DIR")
            if assets_dir:
                image_path = os.path.join(assets_dir, image_path)
            else:
                image_path = os.path.abspath(image_path)

        if not os.path.exists(image_path):
            return {"success": False, "error": f"Reference image not found: {image_path}"}

        # 2. Ensure camera is aligned with the reference view
        self.setup_reference_camera(
            camera_name=camera_name,
            target_object=obj.name,
            image_path=image_path,
            view_direction=view_direction,
            focal_length_mm=focal_length_mm,
            distance_factor=distance_factor,
        )

        cam_obj = bpy.data.objects.get(camera_name)
        if not cam_obj:
            return {"success": False, "error": f"Camera '{camera_name}' setup failed."}

        # 3. Load image pixel buffer
        loaded_img = bpy.data.images.load(image_path, check_existing=True)
        img_w, img_h = loaded_img.size
        if img_w <= 0 or img_h <= 0:
            return {"success": False, "error": "Failed to read image dimensions."}

        pixels = list(loaded_img.pixels)  # RGBA floats 0..1

        # 4. Project mesh faces and sample colors
        if bpy.context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")

        mesh = obj.data
        mat_world = obj.matrix_world
        cam_pos = cam_obj.matrix_world.translation
        scene = bpy.context.scene

        face_rgbs = []
        face_weights = []  # Camera alignment weight

        for poly in mesh.polygons:
            co_world = mat_world @ poly.center
            norm_world = (mat_world.to_3x3() @ poly.normal).normalized()
            view_vec = (cam_pos - co_world).normalized()
            cam_dot = norm_world.dot(view_vec)

            co_2d = bpy_extras.object_utils.world_to_camera_view(scene, cam_obj, co_world)
            u, v = co_2d.x, co_2d.y

            if 0.0 <= u <= 1.0 and 0.0 <= v <= 1.0 and cam_dot > -0.1:
                px = min(max(int(u * img_w), 0), img_w - 1)
                py = min(max(int(v * img_h), 0), img_h - 1)
                idx = (py * img_w + px) * 4
                r, g, b, a = pixels[idx], pixels[idx + 1], pixels[idx + 2], pixels[idx + 3]

                # Filter out pure white or transparent background if requested
                if ignore_background and (a < 0.2 or (r > 0.94 and g > 0.94 and b > 0.94)):
                    face_rgbs.append(None)
                    face_weights.append(0.0)
                else:
                    face_rgbs.append((r, g, b))
                    face_weights.append(max(cam_dot, 0.1))
            else:
                face_rgbs.append(None)
                face_weights.append(0.0)

        # 5. Determine Palette Clusters
        target_palette_rgb = []
        target_palette_hex = []

        if palette and len(palette) > 0:
            for hex_col in palette:
                c_hex = hex_col.lstrip("#")
                if len(c_hex) == 6:
                    r = int(c_hex[0:2], 16) / 255.0
                    g = int(c_hex[2:4], 16) / 255.0
                    b = int(c_hex[4:6], 16) / 255.0
                    target_palette_rgb.append((r, g, b))
                    target_palette_hex.append(f"#{c_hex.upper()}")
        else:
            # Automatic K-Means quantization on sampled face colors
            valid_samples = [c for c in face_rgbs if c is not None]
            if not valid_samples:
                return {
                    "success": False,
                    "error": "No valid surface pixels sampled from reference.",
                }

            k = min(max(color_count, 2), 16)
            # Sub-sample for fast clustering
            if len(valid_samples) > 2000:
                cluster_data = random.sample(valid_samples, 2000)
            else:
                cluster_data = list(valid_samples)

            # Initialize centroids
            centroids = random.sample(cluster_data, k)
            for _ in range(8):  # 8 iterations of fast K-Means
                clusters = [[] for _ in range(k)]
                for col in cluster_data:
                    best_ci = 0
                    best_d = float("inf")
                    for ci, c_rgb in enumerate(centroids):
                        d = (
                            (col[0] - c_rgb[0]) ** 2
                            + (col[1] - c_rgb[1]) ** 2
                            + (col[2] - c_rgb[2]) ** 2
                        )
                        if d < best_d:
                            best_d = d
                            best_ci = ci
                    clusters[best_ci].append(col)

                new_centroids = []
                for ci in range(k):
                    if clusters[ci]:
                        avg_r = sum(c[0] for c in clusters[ci]) / len(clusters[ci])
                        avg_g = sum(c[1] for c in clusters[ci]) / len(clusters[ci])
                        avg_b = sum(c[2] for c in clusters[ci]) / len(clusters[ci])
                        new_centroids.append((avg_r, avg_g, avg_b))
                    else:
                        new_centroids.append(centroids[ci])
                centroids = new_centroids

            target_palette_rgb = centroids
            for c_rgb in centroids:
                hr = min(max(int(c_rgb[0] * 255), 0), 255)
                hg = min(max(int(c_rgb[1] * 255), 0), 255)
                hb = min(max(int(c_rgb[2] * 255), 0), 255)
                target_palette_hex.append(f"#{hr:02X}{hg:02X}{hb:02X}")

        # 6. Create Materials & Slots
        obj.data.materials.clear()
        created_materials = []
        for i, hex_code in enumerate(target_palette_hex):
            mat_name = f"Mat_AMS_{i + 1}_{hex_code.lstrip('#')}"
            mat = bpy.data.materials.new(name=mat_name)
            mat.use_nodes = True
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                c_rgb = target_palette_rgb[i]
                bsdf.inputs["Base Color"].default_value = (c_rgb[0], c_rgb[1], c_rgb[2], 1.0)
                if "Roughness" in bsdf.inputs:
                    bsdf.inputs["Roughness"].default_value = roughness
                if "Metallic" in bsdf.inputs:
                    bsdf.inputs["Metallic"].default_value = metallic
            obj.data.materials.append(mat)
            created_materials.append(mat)

        # 7. Assign nearest material index to each polygon
        dominant_slot = 0
        slot_counts = [0] * len(target_palette_rgb)

        for p_idx, poly in enumerate(mesh.polygons):
            col = face_rgbs[p_idx]
            if col is not None:
                best_si = 0
                best_dist = float("inf")
                for si, p_rgb in enumerate(target_palette_rgb):
                    d = (
                        (col[0] - p_rgb[0]) ** 2
                        + (col[1] - p_rgb[1]) ** 2
                        + (col[2] - p_rgb[2]) ** 2
                    )
                    if d < best_dist:
                        best_dist = d
                        best_si = si
                poly.material_index = best_si
                slot_counts[best_si] += 1
            else:
                # Unsampled / back-facing will be assigned dominant material in pass 2
                poly.material_index = -1

        # Determine dominant body color slot
        max_c = -1
        for si, count in enumerate(slot_counts):
            if count > max_c:
                max_c = count
                dominant_slot = si

        # Fill unsampled / back-facing faces with dominant body material
        for poly in mesh.polygons:
            if poly.material_index == -1:
                poly.material_index = dominant_slot
                slot_counts[dominant_slot] += 1

        total_faces = len(mesh.polygons)
        slots_summary = []
        for si, hex_code in enumerate(target_palette_hex):
            cnt = slot_counts[si]
            pct = round((cnt / max(total_faces, 1)) * 100.0, 1)
            slots_summary.append(
                {
                    "slot_index": si,
                    "material_name": created_materials[si].name,
                    "hex_color": hex_code,
                    "face_count": cnt,
                    "coverage_percent": pct,
                }
            )

        return {
            "success": True,
            "message": f"Successfully auto-colorized '{obj.name}' into {len(target_palette_hex)} AMS material slots from reference.",
            "object_name": obj.name,
            "total_faces": total_faces,
            "palette_count": len(target_palette_hex),
            "slots": slots_summary,
        }
