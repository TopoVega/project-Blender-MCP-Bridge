import json
import os
import re
import zipfile


def sanitize_3mf(filepath):
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}")
        return False

    with zipfile.ZipFile(filepath, 'r') as zin:
        files = {name: zin.read(name) for name in zin.namelist()}

    modified = False

    # 1. Fix 3dmodel.model transform matrices (1000x scale bug from Blender)
    if '3D/3dmodel.model' in files:
        model_xml = files['3D/3dmodel.model'].decode('utf-8')

        def fix_transform(match):
            raw_vals = match.group(1)
            vals = [float(x) for x in raw_vals.split()]
            if len(vals) == 12:
                # If diagonal scale components are ~1000.0
                if abs(vals[0] - 1000.0) < 5.0 and abs(vals[4] - 1000.0) < 5.0 and abs(vals[8] - 1000.0) < 5.0:
                    vals[0] /= 1000.0
                    vals[4] /= 1000.0
                    vals[8] /= 1000.0
                    vals[9] /= 1000.0   # tx
                    vals[10] /= 1000.0  # ty
                    vals[11] /= 1000.0  # tz
                    formatted = " ".join(f"{v:.9f}" for v in vals)
                    return f'transform="{formatted}"'
            return match.group(0)

        new_model_xml = re.sub(r'transform="([^"]+)"', fix_transform, model_xml)
        if new_model_xml != model_xml:
            files['3D/3dmodel.model'] = new_model_xml.encode('utf-8')
            modified = True

    # 2. Fix Metadata/project_settings.config compatibility
    if 'Metadata/project_settings.config' in files:
        try:
            config = json.loads(files['Metadata/project_settings.config'].decode('utf-8'))
            if config.get('ensure_vertical_shell_thickness') == 'ensure_all':
                config['ensure_vertical_shell_thickness'] = 'enabled'
                files['Metadata/project_settings.config'] = json.dumps(config, indent=4).encode('utf-8')
                modified = True
        except Exception as e:
            print(f"Config parse notice: {e}")

    if modified:
        with zipfile.ZipFile(filepath, 'w', compression=zipfile.ZIP_DEFLATED) as zout:
            for name, content in files.items():
                zout.writestr(name, content)
        print(f"Sanitized: {filepath}")
        return True
    else:
        print(f"No sanitization needed for: {filepath}")
        return False

if __name__ == "__main__":
    targets = [
        "F:/github-proj/blender-mcp-n8n/assets/ducky_keychain_multicolor.3mf",
        "f:/github-proj/blender-mcp-bridge/assets/ducky_keychain_multicolor.3mf",
        "F:/github-proj/printable/uploads/ducky_keychain_multicolor.3mf",
        "f:/github-proj/blender-mcp-bridge/community/ducky_keychain/assets/models/ducky_keychain_multicolor.3mf"
    ]
    for t in targets:
        sanitize_3mf(t)
