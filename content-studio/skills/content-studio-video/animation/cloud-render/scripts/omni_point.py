"""Point-control inference for the fixed Omni checkpoint. Runs only inside the T4 study."""
OMNI_CODE = "4d47c0cc2bd0c4281963a7314ab330a5af36bfa8"
OMNI_REV = "70e803bfb4e127d534049d8ab8c8cb511780d485"
OMNI_WEIGHTS = "01c95e5f2588e324ebc05268231c92b3b1d9e83e5163723100ac958226c12a24"


def point_study(sheet, root, torch, sha):
    import sys
    import subprocess
    import numpy as np
    import trimesh
    from PIL import Image
    from huggingface_hub import hf_hub_download

    for name, digest in EXPECTED_GUIDES.items():
        if sha(sheet.with_name(name)) != digest:
            raise ValueError("Point study input mismatch")
    src = trimesh.load(str(sheet.with_name("source.glb")), force="mesh", process=False)
    guide = np.load(sheet.with_name("control.npy"), allow_pickle=False)
    if guide.shape != (4096, 3) or not np.isfinite(guide).all():
        raise ValueError("Invalid control cloud")
    # Match Tencent's 0.98 normalization, using the entire original for bounds.
    guide = (guide - src.bounds.mean(axis=0)) * (1.96 / src.extents.max())
    if np.abs(guide).max() > 1:
        raise ValueError("Points outside the source frame")
    image = Image.open(sheet)
    n = image.width // 3
    front = image.crop((0, 0, n, n))
    front.putalpha(front.getchannel("A").point(lambda a: 0 if a < 16 else a))
    front.save(root/"front.png")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "torchdiffeq", "setuptools<81",
                    "pytorch-lightning==1.9.5", "torchmetrics==1.6.0"], check=True)
    from hy3dshape.pipelines import Hunyuan3DOmniSiTFlowMatchingPipeline
    folder = root/"checkpoint"
    for component in ("model", "vae", "cond_encoder", "scheduler", "image_processor"):
        for item in (["config.json"] if component in ("scheduler", "image_processor")
                     else ["config.json", "pytorch_model.bin"]):
            hf_hub_download("tencent/Hunyuan3D-Omni", component+"/"+item,
                            revision=OMNI_REV, local_dir=str(folder))
    if sha(folder/"model/pytorch_model.bin") != OMNI_WEIGHTS:
        raise ValueError("Unexpected Omni weights")
    # Avoid simultaneous full-precision copies of the 12 GB model on small hosts.
    # Memory-map the verified state and allocate only the DiT directly in half.
    import hy3dshape.pipelines.pipeline_generation_sit_omni as backend
    original = backend.instantiate_from_config
    def build(config, *args, **kwargs):
        if not str(getattr(config, "target", "")).endswith(".HunYuanDiTPlain"):
            return original(config, *args, **kwargs)
        prior = torch.get_default_dtype()
        try:
            torch.set_default_dtype(torch.float16)
            return original(config, *args, **kwargs)
        finally:
            torch.set_default_dtype(prior)
    loader = torch.load
    def mapped(path, *args, **kwargs):
        if str(path).startswith(str(folder)):
            import zipfile
            kwargs.update(mmap=zipfile.is_zipfile(path), weights_only=True)
        return loader(path, *args, **kwargs)
    backend.instantiate_from_config = build
    torch.load = mapped
    try:
        pipe = Hunyuan3DOmniSiTFlowMatchingPipeline.from_pretrained(str(folder))
    finally:
        backend.instantiate_from_config = original
        torch.load = loader
    # The denoiser is no longer needed at extraction time.
    decode = pipe.vae.decode
    def extract(*args, **kwargs):
        pipe.model = None
        torch.cuda.empty_cache()
        return decode(*args, **kwargs)
    pipe.vae.decode = extract
    points = torch.as_tensor(guide, device="cuda", dtype=torch.float16).unsqueeze(0)
    torch.cuda.synchronize()
    import time
    ready = time.monotonic()
    print("One Omni inference", flush=True)
    result = pipe(image=str(root/"front.png"), point=points, num_inference_steps=50,
                  octree_resolution=512, fast_decode=True, mc_level=0, num_chunks=8000,
                  guidance_scale=4.5, generator=torch.Generator("cuda").manual_seed(1234))
    return result["shapes"][0][0], ready, folder/"model/config.json"
