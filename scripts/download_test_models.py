import os
import urllib.request

import trimesh

DOWNLOADS_DIR = os.path.abspath("downloads")
os.makedirs(DOWNLOADS_DIR, exist_ok=True)

BASE_URL = "https://raw.githubusercontent.com/alecjacobson/common-3d-test-models/master/data/"

MODELS = [
    "spot.obj",
    "homer.obj",
    "woody.obj",
    "ogre.obj",
    "cheburashka.obj",
    "xyzrgb_dragon.obj",
    "suzanne.obj",
    "beetle.obj",
]

print(f"Target gitignored directory: {DOWNLOADS_DIR}")

for model_file in MODELS:
    obj_url = BASE_URL + model_file
    base_name = os.path.splitext(model_file)[0]
    temp_obj = os.path.join(DOWNLOADS_DIR, model_file)
    target_stl = os.path.join(DOWNLOADS_DIR, f"{base_name}.stl")

    try:
        print(f"Downloading {model_file}...")
        urllib.request.urlretrieve(obj_url, temp_obj)

        # Convert to clean STL
        mesh = trimesh.load(temp_obj, file_type='obj', process=True)
        if isinstance(mesh, trimesh.Scene):
            mesh = trimesh.util.concatenate(mesh.dump())

        mesh.export(target_stl, file_type='stl')
        stl_size_kb = os.path.getsize(target_stl) / 1024
        print(f"  -> Converted & saved STL: {target_stl} ({stl_size_kb:.1f} KB, {len(mesh.vertices)} verts, {len(mesh.faces)} faces)")
    except Exception as e:
        print(f"  -> Error processing {model_file}: {e}")

print("\nDone! Downloaded and converted all test models to downloads/ directory.")
