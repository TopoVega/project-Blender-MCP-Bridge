# Reference-Guided Mesh Coloring & Multi-Color 3D Printing Guide

This guide describes how AI agents use the `blender-mcp-bridge` texturing and coloring toolset to ingest raw 3D models (STL, OBJ, GLB), generate silhouette-locked 2D reference illustrations, and paint discrete material slots for multi-material slicers (Bambu Studio / AMS, Prusa MMU).

---

## The Challenge with 3D Mesh Coloring

When coloring raw untextured 3D models from AI concepts:
1. **Planar Bounding Boxes Fail on Curves**: Slicing along axis planes ($X \ge 80\text{ mm}$, $Z \le 20\text{ mm}$) cuts straight vertical/horizontal seams across curved limbs, snouts, and feet.
2. **2D Silhouette Mismatches**: Unconstrained text-to-image prompts often generate different poses or proportions, causing projected camera rays to bleed background colors onto foreground geometry.

---

## The 2-Step Silhouette-Locked Workflow

```mermaid
graph TD
    A[Raw 3D Model: STL / OBJ / GLB] -->|import_model_with_reference| B[Blender Centered & Grounded Model]
    B -->|get_viewport_screenshot / generate_views| C[Clean Viewport Silhouette Guide]
    C -->|AI Image Gen with Silhouette Lock| D[1:1 Geometry-Matched Reference Image]
    D -->|auto_color_from_reference / color_faces_by_rule| E[Discrete AMS Material Slots Assigned]
    E -->|export_model format=3MF| F[Multi-Color .3MF Slicer File]
```

### Step 1: Ingest and Capture the Viewport Silhouette
Before generating the colored concept, load the mesh and capture its exact silhouette:

```python
# 1. Ingest model into empty scene
import_model_with_reference(
    filepath="spot.stl", ground_model=True, scale_unit=1.0
)

# 2. Setup reference camera
setup_reference_camera(
    camera_name="ReferenceCamera",
    target_object="spot",
    view_direction="SIDE_RIGHT",
    distance_factor=1.6,
)

# 3. Capture neutral silhouette guide
get_viewport_screenshot(
    camera_name="ReferenceCamera", output_path="spot_guide.png"
)
```

### Step 2: Generate Geometry-Matched Reference
Pass the captured silhouette image as an image-to-image / reference guide to your image generator:

```
Prompt: "Colorize this exact 3D render of Spot the cow for multi-color 3D printing, matching the exact silhouette and pose. White body, organic black cow spots, pink snout and inner ears, dark hooves."
Reference Image: spot_guide.png -> Outputs spot_reference.png
```

### Step 3: Project & Colorize Discrete AMS Slots
Call `auto_color_from_reference` or `color_faces_by_rule` with screen-space sampling:

```python
# Fully autonomous quantization into N discrete AMS filaments:
auto_color_from_reference(
    object_name="spot",
    image_path="spot_reference.png",
    color_count=4,
    palette=["#F4F5F7", "#F2A494", "#1C1C1F", "#36363E"],
    camera_name="ReferenceCamera",
    view_direction="RIGHT",
)
```

### Step 4: Export to Bambu Studio 3MF
```python
export_model(
    filepath="spot_multicolor.3mf",
    format="3MF",
    object_name="spot",
    selection_only=False,
)
```

---

## Available Texturing & Coloring Tools

| Tool | Purpose | Key Parameters |
| :--- | :--- | :--- |
| `import_model_with_reference` | Ingests mesh, centers, grounds to $Z=0$, and aligns camera | `filepath`, `image_path`, `scale_unit`, `ground_model` |
| `setup_reference_camera` | Positions camera at specific viewpoint (FRONT, BACK, ISO, etc.) | `camera_name`, `target_object`, `view_direction`, `image_path` |
| `auto_color_from_reference` | Autonomous K-Means / palette color quantization from reference photo | `object_name`, `image_path`, `color_count`, `palette`, `view_direction` |
| `color_faces_by_rule` | Samples discrete color or filters by screen $(u, v)$ & normals | `object_name`, `material_name`, `sample_image_path`, `color_match_hex` |
| `project_and_bake_texture` | Bakes continuous UV texture atlas from camera rays via Cycles | `object_name`, `camera_name`, `image_path`, `texture_resolution` |
| `get_mesh_color_slots` | Reports breakdown of all assigned material slots and face counts | `object_name` |
| `separate_mesh_by_material` | Splits multi-material mesh into distinct child objects | `object_name` |
