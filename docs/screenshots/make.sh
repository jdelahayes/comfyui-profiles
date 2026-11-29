#!/usr/bin/env bash
# Regenerates the screenshots of docs/images in a throwaway ComfyUI (Docker), without touching any
# other ComfyUI: the plugin is mounted read-only from this repository, everything else lives in
# $WORK. Installed profiles are simulated with sparse files (no disk space used); only the
# "Downloads" screenshot downloads for real, a few seconds of krea2-styles[int8].
#
#   docs/screenshots/make.sh            # every screenshot, copied into docs/images
#   KEEP=1 docs/screenshots/make.sh     # leaves the container running (http://127.0.0.1:$PORT)
#
# Variables: IMAGE (Docker image with ComfyUI in /workspace/ComfyUI and its Python on the PATH),
# WORK (work folder), PORT (local port).
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
IMAGE="${IMAGE:-runpod-comfy-test:local}"
WORK="${WORK:-$HERE/.work}"
PORT="${PORT:-8189}"
NAME=cprof-shots
COMFY=/workspace/ComfyUI
WF_URL=https://raw.githubusercontent.com/jdelahayes/comfyui-profiles-repo/main/flux3/klein

export WORK PORT
export PLAYWRIGHT_BROWSERS_PATH="$WORK/browsers"

# --- Playwright (venv in $WORK) ---
if [[ ! -x "$WORK/venv/bin/python" ]]; then
  mkdir -p "$WORK"
  python3 -m venv "$WORK/venv"
  "$WORK/venv/bin/pip" -q install playwright
  "$WORK/venv/bin/playwright" install chromium
fi
PY=("$WORK/venv/bin/python" -I)

# --- Fresh ComfyUI state ---
docker rm -f "$NAME" >/dev/null 2>&1 || true
rm -rf "$WORK/state" "$WORK/out"
mkdir -p "$WORK"/state/{models,user/default/workflows,custom_nodes,input,output,temp,home} "$WORK/out"
# No first-run dialog (workflow templates) over the page.
echo '{"Comfy.TutorialCompleted": true}' > "$WORK/state/user/default/comfy.settings.json"

for f in t2i i2i mi2i; do
  curl -fsSL "$WF_URL/flux3_klein_int8_$f.json" -o "$WORK/state/user/default/workflows/flux3_klein_int8_$f.json"
done
"${PY[@]}" "$HERE/workflows.py" "$WORK/state/user/default/workflows/flux3_klein_int8_t2i.json" "$WORK"

start() {  # start [extra docker args...]
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  local S="$WORK/state"
  docker run -d --name "$NAME" --user "$(id -u):$(id -g)" -e HOME=/home/u -p "127.0.0.1:$PORT:8188" \
    -e COMFY_PROFILES_SEED=/seed/profiles.json -e COMFY_PROFILES=krea2-turbo "$@" \
    -v "$HERE/profiles.json:/seed/profiles.json:ro" \
    -v "$S/home:/home/u" -v "$S/models:$COMFY/models" -v "$S/user:$COMFY/user" \
    -v "$S/input:$COMFY/input" -v "$S/output:$COMFY/output" -v "$S/temp:$COMFY/temp" \
    -v "$S/custom_nodes:$COMFY/custom_nodes" -v "$REPO:$COMFY/custom_nodes/comfyui-profiles:ro" \
    --entrypoint python -w "$COMFY" "$IMAGE" main.py --cpu --listen 0.0.0.0 --port 8188 --disable-auto-launch >/dev/null
  for _ in $(seq 1 60); do
    curl -sf -m 2 -o /dev/null "http://127.0.0.1:$PORT/comfy-profiles/profiles" && return
    sleep 3
  done
  echo "ComfyUI did not start:" >&2; docker logs "$NAME" 2>&1 | tail -20 >&2; exit 1
}
cprof() { docker exec "$NAME" python custom_nodes/comfyui-profiles/comfy_profiles.py "$@"; }

# Fake token: green HF badge. Removed for the real download (Hugging Face refuses a bad token).
start -e HF_TOKEN=hf_fake_for_screenshots

# --- Simulated installation ---
# profile@fraction: only that share of the profile's own files (partially installed).
docker exec -i "$NAME" python - "comfyui-common" "krea2-turbo[int8]" "krea2-styles[int8]@0.5" \
  "flux3-klein[int8]" "z-image-turbo[int8]@0.4" < "$HERE/fake.py"
# Managed, except z-image-turbo: "not managed" chip.
cprof adopt "comfyui-common,krea2-turbo[int8],krea2-styles[int8],flux3-klein[int8]" >/dev/null

# Custom nodes as git clones of their repository (otherwise "not a git clone" in the logs).
"${PY[@]}" - "$HERE/profiles.json" "$WORK/state/custom_nodes" <<'EOF'
import json, subprocess, sys
from pathlib import Path
profiles, root = json.load(open(sys.argv[1]))["profiles"], Path(sys.argv[2])
urls = {}
for p in profiles.values():
    for n in p.get("custom_nodes", []):
        if "git" in n:
            urls[n.get("name") or n["git"].rstrip("/").split("/")[-1].removesuffix(".git")] = n["git"]
for d in root.iterdir():
    if d.name in urls and not (d / ".git").exists():
        (d / "__init__.py").write_text("# placeholder\n")
        git = ["git", "-C", str(d)]
        subprocess.run(git + ["init", "-q", "-b", "main"], check=True)
        subprocess.run(git + ["remote", "add", "origin", urls[d.name]], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qm", "init"], check=True)
EOF

# On disk, outside the profiles.
M="$WORK/state/models"
mkdir -p "$M/checkpoints/sdxl" "$M/loras/old" "$M/upscale_models" "$WORK/state/custom_nodes/ComfyUI-Old-Experiments"
truncate -s 6938M "$M/checkpoints/sdxl/juggernautXL_v9.safetensors"
truncate -s 2132M "$M/checkpoints/sdxl/ponyDiffusionV6XL.safetensors"
truncate -s 228M "$M/loras/old/watercolor_v2.safetensors"
truncate -s 151M "$M/loras/old/inkpunk.safetensors"
truncate -s 64M "$M/upscale_models/4x-UltraSharp.pth"
echo "# old" > "$WORK/state/custom_nodes/ComfyUI-Old-Experiments/__init__.py"
echo '{"nodes":[]}' > "$WORK/state/user/default/workflows/test_inpaint.json"

# Partial downloads, for the Settings.
mkdir -p "$M/diffusion_models/z-image"
truncate -s 2100M "$M/loras/krea2/style/krea2_retroanime.safetensors.part"
truncate -s 3400M "$M/diffusion_models/z-image/z_image_turbo_bf16.safetensors.part"

# --- Screenshots ---
"${PY[@]}" "$HERE/shots.py" overview variants settings editor uninstall orphans nodecl models declared
rm -f "$M"/loras/krea2/style/*.part "$M"/diffusion_models/z-image/*.part
start
"${PY[@]}" "$HERE/shots.py" downloads

[[ -n "${KEEP:-}" ]] || docker rm -f "$NAME" >/dev/null
cp "$WORK"/out/*.png "$REPO/docs/images/"
echo ">> $(ls "$WORK/out" | wc -l) screenshots copied into docs/images"
