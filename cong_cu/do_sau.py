"""Tạo bản đồ độ sâu cho ảnh nền (gần = trắng, xa = đen) để dựng hiệu ứng nhiều lớp (parallax).
Chạy trên GitHub Actions: pip install torch transformers. Chỉ tính ảnh chưa có."""
import glob, os, sys
import numpy as np
from PIL import Image
from transformers import pipeline

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RA = os.path.join(GOC, "kho", "do_sau")
os.makedirs(RA, exist_ok=True)
anh = sorted(glob.glob(os.path.join(GOC, "kho", "goc", "nen_*.png")) + glob.glob(os.path.join(GOC, "mau", "bg_*.png")))
can = [p for p in anh if not os.path.exists(os.path.join(RA, os.path.basename(p)))]
print(len(anh), "ảnh nền,", len(can), "cần tính độ sâu", flush=True)
if not can: sys.exit(0)
pipe = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=-1)
for p in can:
    im = Image.open(p).convert("RGB")
    k = 1024 / max(im.size); nho = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    d = np.asarray(pipe(nho)["predicted_depth"].squeeze().cpu().numpy(), dtype=np.float32)
    d = (d - np.percentile(d, 1)) / (np.percentile(d, 99) - np.percentile(d, 1) + 1e-6)
    out = Image.fromarray((np.clip(d, 0, 1) * 255).astype(np.uint8)).resize(nho.size, Image.BILINEAR)
    out.save(os.path.join(RA, os.path.basename(p)))
    print("xong", os.path.basename(p), flush=True)
