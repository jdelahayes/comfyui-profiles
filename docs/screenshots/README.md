# Screenshots of the documentation

`make.sh` regenerates every image of `docs/images` in a throwaway ComfyUI, in Docker, without
touching any other ComfyUI instance:

```bash
docs/screenshots/make.sh            # every screenshot, copied into docs/images
KEEP=1 docs/screenshots/make.sh     # leaves the container running, on http://127.0.0.1:8189
```

- **ComfyUI**: the `IMAGE` Docker image (default `runpod-comfy-test:local`, built by
  [runpod-comfy-blackwell](https://github.com/jdelahayes/runpod-comfy-blackwell)), started on CPU.
  Any image with ComfyUI in `/workspace/ComfyUI` and its Python on the `PATH` works. The plugin
  is mounted read-only from this repository; models, `user/` and custom nodes are in `.work/`
  (git-ignored).
- **Profiles**: `profiles.json`, a subset of
  [comfyui-profiles-repo](https://github.com/jdelahayes/comfyui-profiles-repo), with short
  English descriptions.
- **Installed profiles** are simulated (`fake.py`): sparse files of the right size, which take no
  disk space, empty custom nodes as git clones of their repository. Same for the files "on disk,
  outside the profiles" and the partial downloads.
- **Workflows** (`workflows.py`): the FLUX.3 [klein] int8 workflow of comfyui-profiles-repo, as
  downloaded from Hugging Face (models without their subfolder, no "Workflow profiles" node), and
  with a node declaring three profiles.
- **Screenshots** (`shots.py`): Playwright and Chromium, installed in `.work/venv` the first
  time, dark theme, English, panel 440 px wide at 2x.

Only the "Downloads" screenshot downloads for real: a few seconds of `krea2-styles[int8]`, then
**Stop**. A fake `HF_TOKEN` lights the HF badge for the other screenshots.

`python shots.py <shot>...` retakes some of them against a running container (`KEEP=1`), with
`WORK` and `PORT` set as in `make.sh`.
