import modal
import json
import urllib.request
import time
import subprocess
import base64
from pydantic import BaseModel

# 1. Define the Cloud Container (Installing ComfyUI, FastAPI, & Your Models)
comfy_image = (
    modal.Image.debian_slim(python_version="3.10")
    .apt_install("git", "wget")
    .pip_install("fastapi[standard]") # <-- THE NEW FIX HERE
    .run_commands(
        "git clone https://github.com/comfyanonymous/ComfyUI.git /root/ComfyUI",
        "cd /root/ComfyUI && pip install -r requirements.txt",
        # Download SDXL Base and rename it to match your local file
        "wget -O /root/ComfyUI/models/checkpoints/sdXL_v10VAEFix.safetensors https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors",
        # Download Pixel Art LoRA and rename it to match your local file
        "wget -O /root/ComfyUI/models/loras/pixel-art-xl-v1.1.safetensors https://huggingface.co/nerijs/pixel-art-xl/resolve/main/pixel-art-xl.safetensors"
    )
    # Mount the JSON file right onto the image
    .add_local_file("workflow_api.json", remote_path="/root/workflow_api.json")
)

app = modal.App("pixel-art-api")

class GenerationRequest(BaseModel):
    prompt: str

# 2. Deploy to a fast GPU
@app.cls(
    image=comfy_image,
    gpu="A10G", # Fast, cost-effective GPU
    scaledown_window=120 # Keeps the GPU warm for 2 mins to avoid cold-starts
)
class ComfyUIAPI:
    
    # 3. This runs ONCE when the container wakes up
    @modal.enter()
    def start_server(self):
        print("Booting up ComfyUI Engine...")
        self.server_process = subprocess.Popen(
            ["python", "main.py", "--listen", "127.0.0.1", "--port", "8188"],
            cwd="/root/ComfyUI"
        )
        time.sleep(25) # Wait for ComfyUI to load those massive models into VRAM

    # 4. This is your public API Endpoint!
    @modal.fastapi_endpoint(method="POST")
    def generate(self, req: GenerationRequest):
        # Read your exported workflow
        with open("/root/workflow_api.json", "r") as f:
            workflow_str = f.read()
            
        # Inject the user's prompt (with Pixel Art styling triggers)
        final_prompt = f"pixel art style, 16-bit sprite, {req.prompt}, isolated on white background"
        workflow_str = workflow_str.replace("YOUR_PROMPT_HERE", final_prompt)
        workflow = json.loads(workflow_str)
        
        # Submit to the local ComfyUI server
        data = json.dumps({"prompt": workflow}).encode('utf-8')
        req_post = urllib.request.Request("http://127.0.0.1:8188/prompt", data=data)
        response = json.loads(urllib.request.urlopen(req_post).read())
        prompt_id = response['prompt_id']
        
        # Poll for completion
        while True:
            history_req = urllib.request.Request("http://127.0.0.1:8188/history")
            history = json.loads(urllib.request.urlopen(history_req).read())
            if prompt_id in history:
                break
            time.sleep(1.5)
            
        # Get the filename of the finished image
        outputs = history[prompt_id]['outputs']
        filename = None
        for node_id in outputs:
            if 'images' in outputs[node_id]:
                filename = outputs[node_id]['images'][0]['filename']
                break
                
        # Grab the image bytes and turn them into Base64 (Web Format)
        image_req = urllib.request.Request(f"http://127.0.0.1:8188/view?filename={filename}&type=output")
        image_bytes = urllib.request.urlopen(image_req).read()
        
        base64_img = base64.b64encode(image_bytes).decode("utf-8")
        return {"image_data": f"data:image/png;base64,{base64_img}"}