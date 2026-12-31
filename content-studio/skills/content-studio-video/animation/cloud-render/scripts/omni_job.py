"""Fixed Colab payload. An isolated mesh, control points and reviewed sheet enter the VM."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

REPO = OMNI_CODE
REV = OMNI_REV
WEIGHTS = OMNI_WEIGHTS


def sha(path):
    with open(path, "rb") as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
        return h.hexdigest()


def contact_sheet(mesh, filename, detail):
    """Neutral untextured inspection. Y up and +Z front must be verified."""
    import math
    import numpy as np
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    points = vtk.vtkPoints()
    points.SetData(numpy_to_vtk(np.asarray(mesh.vertices), deep=True))
    cells = vtk.vtkCellArray()
    ids = np.ascontiguousarray(mesh.faces, dtype=np.int64).ravel()
    offsets = np.arange(0,len(ids)+1,3,dtype=np.int64)
    cells.SetData(numpy_to_vtkIdTypeArray(offsets,deep=True), numpy_to_vtkIdTypeArray(ids,deep=True))
    model = vtk.vtkPolyData()
    model.SetPoints(points)
    model.SetPolys(cells)
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputData(model)
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    actor.GetProperty().SetColor(.87,.81,.74)
    actor.GetProperty().SetAmbient(.19)
    window = vtk.vtkRenderWindow()
    window.SetOffScreenRendering(True)
    window.SetMultiSamples(0)
    window.SetSize(3072,2048)
    center = mesh.bounds.mean(axis=0)
    height = float(mesh.extents[1])
    for i, yaw in enumerate([0,90,180,-90,35,-35]):
        angle = math.radians(yaw)
        row,col = divmod(i,3)
        renderer = vtk.vtkRenderer()
        renderer.SetViewport(col/3,(1-row)/2,(col+1)/3,(2-row)/2)
        renderer.SetBackground(.12,.14,.18)
        renderer.AddActor(actor)
        window.AddRenderer(renderer)
        cam = renderer.GetActiveCamera()
        target = center.copy()
        if detail:
            target[1] += .391*height
        cam.SetFocalPoint(*target)
        cam.SetPosition(*(target+height*3*np.array([math.sin(angle),0,math.cos(angle)])))
        cam.SetViewUp(0,1,0)
        cam.ParallelProjectionOn()
        cam.SetParallelScale(height*(.125 if detail else .53))
        renderer.ResetCameraClippingRange()
    window.Render()
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(window)
    grab.ReadFrontBufferOff()
    grab.Update()
    writer = vtk.vtkPNGWriter()
    writer.SetInputConnection(grab.GetOutputPort())
    writer.SetFileName(str(filename))
    writer.Write()
    window.Finalize()
    return sha(filename)


def main():
    print("Loading T4 environment",flush=True)
    import torch
    start = time.monotonic()
    gpu = torch.cuda.get_device_properties(0)
    if "T4" not in gpu.name or gpu.total_memory < 14 * 1024**3:
        raise RuntimeError("Insufficient GPU memory")
    # Colab CLI uses the Jupyter contents root, which can be / rather
    # than the kernel's /content working directory. Return to that same root.
    import os
    roots = (Path("/"), Path("/content"), Path.cwd(), Path.home(), Path("/root"))
    sheet = next((base/"views.png" for base in roots
                  if (base/"views.png").is_file() and sha(base/"views.png")==EXPECTED_SHEET), None)
    if sheet is None:
        raise ValueError("Uploaded views missing at Jupyter roots")
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    os.environ["HF_HUB_DOWNLOAD_TIMEOUT"] = "120"
    os.environ["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    if sha(sheet) != EXPECTED_SHEET:
        raise ValueError("Uploaded sheet hash mismatch")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "omegaconf",
                    "trimesh", "pymeshlab", "pygltflib", "diffusers", "einops", "safetensors",
                    "transformers<5", "huggingface_hub", "scikit-image", "timm", "accelerate", "vtk>=9.4,<10"], check=True)
    repo = Path("/content/hy")
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "fetch", "--depth=1", "https://github.com/Tencent-Hunyuan/Hunyuan3D-Omni.git",
                    REPO], cwd=repo, check=True)
    subprocess.run(["git", "checkout", "--detach", REPO], cwd=repo, check=True)
    sys.path.insert(0, str(repo))
    torch.cuda.reset_peak_memory_stats()
    mesh, ready, config = point_study(sheet, repo, torch, sha)
    torch.cuda.synchronize()
    elapsed = time.monotonic()-ready
    target = Path("/content/model.glb")
    mesh.export(str(target))
    # Isolate offscreen OpenGL so driver failure cannot lose the completed GLB.
    renderer = ("import hashlib, trimesh\n"+PREVIEW_CODE
                +"\nmesh=trimesh.load('/content/model.glb',force='mesh')\n"
                +"for name in ['body.png','faces.png']:contact_sheet(mesh,'/content/'+name,name=='faces.png')\n")
    previews = {}
    try:
        subprocess.run([sys.executable,"-c",renderer],check=True,timeout=150)
        previews = {name:sha(target.with_name(name)) for name in ("body.png","faces.png")}
    except Exception:
        pass
    report = dict(previews=previews, gpu=gpu.name, vram=gpu.total_memory, peak=torch.cuda.max_memory_allocated(),
                  seconds=elapsed, total_seconds=time.monotonic()-start, vertices=len(mesh.vertices),
                  faces=len(mesh.faces), sha256=sha(target), source=sha(sheet), model_revision=REV,
                  weights=WEIGHTS, code=REPO, config=sha(config), torch=torch.__version__,
                  seed=1234, steps=50, resolution=512, views=["front"], guides=EXPECTED_GUIDES)
    import zipfile
    bundle = sheet.with_name("result.zip")
    with zipfile.ZipFile(bundle,"w") as archive:
        for filename in ("model.glb",*previews):
            archive.write(target.with_name(filename),filename)
    report["bundle"] = sha(bundle)
    # The session URI is a scoped capability. Never print it or include it
    # in the result archive. A failed transfer can still use the same job.
    if USE_DRIVE:
        import requests
        ticket = sheet.with_name("upload.txt")
        try:
            uri = ticket.read_text().strip()
            with bundle.open("rb") as stream:
                response = requests.put(uri,data=stream,timeout=90,allow_redirects=False,
                                        headers={"Content-Type":"application/zip"})
            if response.status_code in (200,201):
                data = response.json()
                if data["sha256Checksum"]==report["bundle"] and int(data["size"])==bundle.stat().st_size:
                    report["drive_id"] = data["id"]
        except Exception:
            report["transfer"] = "Drive upload unconfirmed"
        finally:
            ticket.unlink(missing_ok=True)
    print("\nSTUDIO_RESULT "+json.dumps(report, separators=(",", ":")))


try:
    main()
except Exception as error:
    import re
    # Report the failing operation without credentials, URLs or account data.
    msg = re.sub(r'https?://\S+|\S{60,}', '[redacted]', str(error))
    import traceback
    where = [f"{Path(f.filename).name}:{f.lineno}" for f in traceback.extract_tb(error.__traceback__)[-5:]]
    print("\nSTUDIO_ERROR "+json.dumps([type(error).__name__,msg[:320],where]))
