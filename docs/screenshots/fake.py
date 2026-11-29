# Runs in the container: creates sparse files (no disk space used) so that profiles look
# installed. Arguments: profiles, "profile@0.5" for only half of the profile's own files.
import json
import subprocess
import sys
from pathlib import Path

CP = "custom_nodes/comfyui-profiles/comfy_profiles.py"
ROOT = Path("/workspace/ComfyUI")

for arg in sys.argv[1:]:
    spec, _, frac = arg.partition("@")
    out = subprocess.run([sys.executable, CP, "show", spec, "--json"],
                         capture_output=True, text=True, check=True).stdout
    items = json.loads(out[out.index("["):])
    if frac:
        own = [i for i in items if not i["inherited"]]
        items = own[: max(1, int(len(own) * float(frac)))]
    for item in items:
        if not item["missing"]:
            continue
        name = item["name"]
        if item["kind"] == "custom_node":
            (ROOT / "custom_nodes" / name).mkdir(parents=True, exist_ok=True)
            continue
        if item["kind"] == "workflow":  # shown as "workflow/<file>"
            path = ROOT / "user/default/workflows" / name.split("/", 1)[-1]
        else:
            path = ROOT / "models" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            f.truncate(item["size"] or 1024)
