# From the FLUX.3 [klein] workflow of comfyui-profiles-repo, writes into WORK:
# - wf-upstream.json: as downloaded from Hugging Face (models without their subfolder, no
#   "Workflow profiles" node), for the "Models of the workflow" dialog;
# - wf-declared.json: declares an installed profile, a missing one, and one absent from the file.
import copy
import json
import sys

src = json.load(open(sys.argv[1]))
work = sys.argv[2]

up = copy.deepcopy(src)
up["nodes"] = [n for n in up["nodes"] if n.get("type") != "WorkflowProfiles"]
text = json.dumps(up)
for name in ("flux2/flux2-vae.safetensors",
             "flux3-klein/flux3-image-klein-int8-convrot.safetensors",
             "flux3-klein/qwen3.5_9b_flux3_prompt_upsampler_w4a8.safetensors",
             "qwen3vl/qwen3vl_4b_int8_convrot.safetensors"):
    text = text.replace(f'"{name}"', '"' + name.split("/")[-1] + '"')
open(f"{work}/wf-upstream.json", "w").write(text)

declared = copy.deepcopy(src)
for n in declared["nodes"]:
    if n.get("type") == "WorkflowProfiles":
        n["widgets_values"][0] = "flux3-klein[int8], z-image-turbo[int8], moss-image[int8]"
json.dump(declared, open(f"{work}/wf-declared.json", "w"))
