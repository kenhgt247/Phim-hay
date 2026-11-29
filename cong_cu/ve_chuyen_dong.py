"""Generate two character sprite sheets using existing Gemini credentials, validate and align.
Only approved character IDs; source sheets retained for visual QA. No key in output.
"""
import argparse, io, json, os, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage
from ve_kho import goi_api, tim_mau, KHOA, GIU_MAT

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "kho" / "chuyen_dong"
SAMPLES = {
    "hien": ("hien_di_a", "hien_hien_ngam", "hien_hien_ngam.png"),
    "kela": ("kela_di_a", "kela_ngam", "kela_ngam.png"),
    "lan": ("lan_bang_3", "lan_tao", "lan_tao.png"),
    "tung": ("tung_bang_3", "tung_tao", "tung_tao.png"),
}
WALK = """Draw a sprite sheet of EXACTLY 4 columns x 2 rows = 8 equal cells, read left to right, then the second row.
The same character as the reference image, seen in strict side profile facing RIGHT in every cell: same face, hair,
clothes, body size and head size. A calm, natural, adult everyday walk (like walking home on a street).
Classic 8-pose walk cycle, every cell DIFFERENT:
1 contact: left foot forward heel touching ground, right foot behind on toes, legs in an inverted V; right arm forward, left arm back.
2 recoil: left foot flat, left knee only slightly bent, right foot lifting behind.
3 passing: standing on straight left leg, right leg passing under the body with knee slightly bent, arms close to the body.
4 high point: on the ball of the left foot, right leg swinging forward, body at its highest.
5 contact: RIGHT foot forward heel touching ground, left foot behind on toes; LEFT arm forward, right arm back.
6 recoil: right foot flat, right knee only slightly bent, left foot lifting behind.
7 passing: standing on straight right leg, left leg passing under the body.
8 high point: on the ball of the right foot, left leg swinging forward.
Back always straight and upright, head level. NEVER crouch, squat, hunch, tiptoe or sneak. Knees bend only a little.
Head height changes by no more than 2 percent between cells. Arms hang relaxed with open hands and swing gently,
never raised, no fists, no marching. Nothing in the hands. Exactly one full-body figure per cell, feet on the same
ground line. No grid lines, no text, no numbers, no shadows, pure white #FFFFFF background. Leave at least 8 percent
margin around each figure; the figure is about 80 percent of the cell height."""
IDLE = """Vẽ sprite sheet CHÍNH XÁC 2 cột x 2 hàng, 4 ô bằng nhau; mỗi ô đúng một nhân vật toàn thân giống hệt
ảnh mẫu, giữ nguyên góc nhìn, tóc, nét, quần áo, tư thế tay và chân, tỷ lệ, vị trí. CHỈ đổi mắt và miệng.
Ô trên trái: mắt mở miệng ngậm; trên phải: mắt khép tự nhiên miệng ngậm; dưới trái: mắt mở miệng hé;
dưới phải: mắt mở miệng mở lớn khi nói, không đổi biểu cảm. Nền trắng #FFFFFF, không chữ, số, bóng hay đường phân ô,
chừa ít nhất 7% biên từng ô, người cao khoảng 82% ô."""

def mau_cua(ma):
    """Ảnh mẫu để vẽ dáng đi / nháy mắt: có sẵn cho nhân vật cũ, nhân vật mới lấy từ kho chung xuong/nhan_vat.json."""
    if ma in SAMPLES: return SAMPLES[ma]
    lib=json.loads((ROOT/"xuong"/"nhan_vat.json").read_text(encoding="utf-8"))
    if ma not in lib: raise KeyError(f"Chưa có nhân vật '{ma}' trong xuong/nhan_vat.json")
    mau=lib[ma].get("mau") or ma+"_tao"
    di=f"{ma}_bang_3" if tim_mau(f"{ma}_bang_3") else mau
    return (di, mau, mau+".png")

def split_sheet(im, rows, cols):
    """Extract disconnected silhouettes, independent of the position of a drawn grid."""
    im=im.convert("RGB"); a=np.asarray(im).astype(np.int16)
    ink=(a.min(2)<222)|((a.max(2)-a.min(2))>24)
    labels,n=ndimage.label(ndimage.binary_dilation(ink,iterations=1))
    if n==0: raise ValueError("Bảng ảnh trống")
    areas=ndimage.sum(ink,labels,range(1,n+1))
    ids=[i+1 for i,v in enumerate(areas) if v>=max(areas)*.12 and v>=ink.size*.003]
    if len(ids)!=rows*cols:
        raise ValueError(f"Cần {rows*cols} hình độc lập, nhận được {len(ids)}; hình có thể dính nhau hoặc thiếu")
    objects=ndimage.find_objects(labels)
    parts=[]
    for i in ids:
        y,x=objects[i-1]
        if min(y.start,x.start,a.shape[0]-y.stop,a.shape[1]-x.stop)<2:
            raise ValueError("Hình chạm mép ảnh gốc")
        mask=ndimage.binary_fill_holes((labels[y,x]==i)&ink[y,x])
        mask=ndimage.binary_fill_holes(ndimage.binary_closing(mask,iterations=1,border_value=0)) | mask
        alpha=(ndimage.gaussian_filter(mask.astype(float),.5)*255).astype(np.uint8)
        rgba=Image.fromarray(np.dstack((a[y,x].astype(np.uint8),alpha)),"RGBA")
        rgba=rgba.crop(rgba.getbbox())
        parts.append(((y.start+y.stop)/2,(x.start+x.stop)/2,rgba))
    parts.sort(key=lambda p:p[0]); cells=[]
    for r in range(rows):
        row=sorted(parts[r*cols:(r+1)*cols],key=lambda p:p[1]); cells.extend(p[2] for p in row)
    hs=[x.height for x in cells]
    if max(hs)/min(hs)>1.30: raise ValueError("Tỷ lệ chiều cao giữa các frame lệch quá lớn")
    if rows*cols==8 and min(hs)/max(hs)<0.93:
        raise ValueError("Có frame khom/khuỵu gối (thấp hơn 93% frame cao nhất)")
    scale=480/max(hs)
    res=[x.resize((max(1,round(x.width*scale)),max(1,round(x.height*scale))),Image.Resampling.LANCZOS) for x in cells]
    width=max(x.width for x in res)+12
    out=[]
    for x in res:
        frame=Image.new("RGBA",(width,480),(0,0,0,0))
        frame.alpha_composite(x,((width-x.width)//2,480-x.height))
        out.append(frame)
    return out

def make(ma, force=False):
    OUT.mkdir(parents=True,exist_ok=True)
    mf=OUT/(ma+".json")
    if mf.exists() and not force:
        old=json.loads(mf.read_text(encoding="utf-8"))
        if all((OUT/f).is_file() for k in ("walk","idle") for f in old.get(k,{}).get("frames",[])) and all(old.get(k,{}).get("frames") for k in ("walk","idle")):
            print("Đã có pack, dùng lại"); return
    if not KHOA: raise RuntimeError("Thiếu GEMINI_API_KEY")
    walk,idle,pose=mau_cua(ma)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        manifest={"version":1,"review":"pending_visual_review"}
        for kind,ref,prompt,rows,cols,ratio in (
            ("walk",walk,WALK,2,4,"16:9"),("idle",idle,IDLE,2,2,"3:4")):
            sample=tim_mau(ref)
            if not sample: raise FileNotFoundError(ref)
            diagnostics=ROOT/"ket_qua"/"motion_diagnostics"
            diagnostics.mkdir(parents=True, exist_ok=True)
            frames=None
            reuse=os.environ.get("MOTION_REUSE_DIR")
            if reuse and not force:
                for candidate in sorted(Path(reuse).glob(f"{ma}_{kind}_attempt*.jpg"),reverse=True):
                    try:
                        sheet=Image.open(candidate).convert("RGB")
                        frames=split_sheet(sheet,rows,cols)
                        print("Dùng lại ảnh đã tạo:",candidate.name,flush=True)
                        break
                    except (OSError,ValueError) as exc:
                        print("Ảnh lưu chưa đạt:",exc,flush=True)
            for attempt in range(3 if frames is None else 0):
                print("Vẽ sheet",ma,kind,"lần",attempt+1,flush=True)
                extra = "" if attempt == 0 else (
                    " IMPORTANT: strictly regular grid, huge white gutters between poses, "
                    "reduce each character to 65-70% cell height, no touching any grid boundary. "
                    "All figures fully visible; no overlapping figures, no crop, exactly the requested count.")
                raw=goi_api(GIU_MAT+prompt+extra,sample,ratio,"2K")
                sheet=Image.open(io.BytesIO(raw)).convert("RGB")
                sheet.save(diagnostics/f"{ma}_{kind}_attempt{attempt+1}.jpg",quality=95)
                try:
                    frames=split_sheet(sheet,rows,cols)
                    break
                except ValueError as exc:
                    print("Kiểm tra sheet:",exc,flush=True)
                    if attempt == 2: raise
            sheet.save(tmp/f"{ma}_{kind}_sheet.jpg",quality=95)
            names=[]
            for i,im in enumerate(frames):
                name=f"anim_{ma}_{kind}_{i:02d}.png"
                im.save(tmp/name)
                names.append(name)
            manifest[kind]={"frames":names,"direction":"phải"} if kind=="walk" else {"frames":names,"pose":pose}
        (tmp/mf.name).write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
        # Publish only a complete pack. Manifest last.
        for p in tmp.iterdir():
            if p.name!=mf.name: os.replace(p,OUT/p.name)
        os.replace(tmp/mf.name,mf)
    print("Đã tạo pack",ma,flush=True)

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--character",default="hien",help="mã nhân vật, nhiều mã cách nhau dấu phẩy")
    cli.add_argument("--force",action="store_true")
    a=cli.parse_args()
    loi=[]
    for ma in [x.strip() for x in a.character.split(",") if x.strip()]:
        try: make(ma,a.force)
        except Exception as e: print("Không vẽ được dáng đi cho",ma,":",e,flush=True); loi.append(ma)
    if loi: sys.exit("Lỗi: "+", ".join(loi))
