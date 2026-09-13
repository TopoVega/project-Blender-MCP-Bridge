# Multi-Color Rubber Ducky Keychain (2-Stage Build & Paint)

![Rubber Ducky Keychain ISO](assets/images/ducky_keychain_iso.png)

A 3D-printable, multi-color cartoon **Rubber Ducky Keychain** designed for multi-material FDM 3D printing (Bambu AMS / Prusa MMU).

This community project demonstrates a **two-branch workflow**:
1. **Branch 1 (Procedural CAD Modeling & STL Export)**: Creates the ducky with a flat bed-adhesion base and an integrated vertical through-hole keychain ring, exporting a single monolithic `.stl` mesh.
2. **Branch 2 (Raw STL Ingestion & Reference-Image Painting)**: Wipes all objects from memory, imports the uncolored `.stl` file alongside a 2D turnaround illustration guide, performs automated topological part separation, assigns discrete filament materials matching the reference image, and exports a native multi-color `.3mf`.

---

## Views

| | |
|---|---|
| ![Front View](assets/images/ducky_keychain_front.png) | ![Rear Through-Hole View](assets/images/ducky_keychain_rear.png) |
| **Front View** — Flat $Z=0$ contact base, orange bill, cartoon eyes | **Rear View** — Open through-hole hook for keyring attachment |
| ![Reference Sheet](assets/images/ducky_reference.png) | ![ISO Beauty View](assets/images/ducky_keychain_iso.png) |
| **2D Reference Guide** — Turnaround sheet used for color alignment | **Assembled View** — Clean AMS multi-material assignment |

---

## The 2-Branch Workflow in `session.json`

```mermaid
graph TD
    subgraph "Branch 1: CAD Modeling & STL Generation"
        A[Procedural Primitives] --> B[Boolean Cut Flat Base at Z=0]
        B --> C[Torus Keychain Loop]
        C --> D["Export Monolithic STL (ducky_keychain.stl)"]
    end

    subgraph "Branch 2: Raw STL Ingestion & Reference Painting"
        D --> E["Wipe Scene (delete_object: '*')"]
        E --> F["import_model_with_reference (ducky_keychain.stl + ducky_reference.png)"]
        F --> G["separate_loose_parts (Topological Island Detection)"]
        G --> H["create_material (Assign AMS Yellow, Orange, Black, White)"]
        H --> I["Export Multi-Color 3MF (ducky_keychain_multicolor.3mf)"]
    end
```

---

## 3D Printing & Multi-Color Details

* **Filament Colors (AMS / MMU)**:
  * **Slot 1 (Yellow `#FFD21E`)**: Body, Head, Wings, and Keychain Loop
  * **Slot 2 (Orange `#FF6E14`)**: Beak / Bill
  * **Slot 3 (Black `#1A1A1A`)**: Cartoon Eye Spheres
  * **Slot 4 (White `#FFFFFF`)**: Eye Gloss Reflections
* **Print Settings**:
  * **Orientation**: Upright on flat base ($Z=0$)
  * **Supports**: None required (all overhangs $\le 45^\circ$, flat base provides solid bed adhesion)
  * **Infill**: 15–20% Gyroid
  * **Walls / Perimeters**: 3+ walls for sturdy keychain loop strength

---

## Replaying the Build

With the bridge running and Blender open:

```bash
blender-mcp-bridge play community/ducky_keychain/session.json
```

Or ingest the pre-exported models directly into your slicer:
* [`assets/models/ducky_keychain.stl`](assets/models/ducky_keychain.stl) — Monolithic baseline mesh exported by Branch 1
* [`assets/models/ducky_keychain_multicolor.3mf`](assets/models/ducky_keychain_multicolor.3mf) — Pre-colored 3MF exported by Branch 2 ready for Bambu Studio / OrcaSlicer
