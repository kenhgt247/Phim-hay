"""Phim Hay 4.1 — dựng phim trên máy tính, mỗi câu thoại là một đoạn dựng lại được."""

import hashlib, json, os, re, shutil, subprocess, sys, threading, traceback, webbrowser
import base64, io, importlib.util
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from functools import lru_cache
from math import sin, cos, pi, ceil
import cv2 as c
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.io import wavfile
from scipy.signal import resample
import imageio_ffmpeg
from pairing import Pairing, addresses

import kho
from kho import ROOT, AS, DATA
from story import actors, parse, scenes
from stage import portrait, place, background, movement, listening, blink_on
from dao_dien import plan

pair = Pairing()
phones = []
CACHE = DATA / "cache"
OUT = DATA / "video"
for p in (CACHE, OUT):
    p.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT.parent / "phan_mem"))
import am_thanh

FF = imageio_ffmpeg.get_ffmpeg_exe()
F = 48000
fps = 24
c.setNumThreads(2)
AVX = kho.has_avx()
BRAND = "BÙI VĂN BẮC   /   CHUYỆN DU HỌC"


def key(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()[:24]


def load(name):
    img = c.imdecode(np.fromfile(AS / name, np.uint8), -1)
    if img is None:
        raise ValueError("Thiếu ảnh " + name)
    return img


bg = load("b7.png")
bl = c.GaussianBlur(bg, (17, 17), 4)
_sprites = {}


def sprite(name):
    if name not in _sprites:
        _sprites[name] = load(name)
    return _sprites[name]


class Voices:
    """Giữ một tiến trình đọc giọng riêng. Tiến trình sập thì báo lỗi dễ hiểu."""

    def __init__(self):
        self.proc = None
        self.engine = None
        self.guard = threading.Lock()

    def start(self):
        env = dict(os.environ, PHIM3_HOME=str(DATA), PYTHONIOENCODING="utf-8")
        self.proc = subprocess.Popen(
            [sys.executable, str(ROOT / "tts_worker.py")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env=env,
            cwd=str(ROOT),
        )

    def say(self, engine, text, voice, speed, out):
        with self.guard:
            if self.proc is None or self.proc.poll() is not None:
                self.start()
            req = dict(engine=engine, text=text, voice=voice, speed=speed, out=str(out))
            try:
                self.proc.stdin.write(json.dumps(req) + "\n")
                self.proc.stdin.flush()
                line = self.proc.stdout.readline()
            except OSError:
                line = ""
            if not line:
                code = self.proc.wait()
                for f in (self.proc.stdin, self.proc.stdout):
                    try:
                        f.close()
                    except OSError:
                        pass
                self.proc = None
                hint = " Máy này thiếu lệnh AVX mà bộ giọng AI thường cần." if AVX is False else ""
                raise RuntimeError(
                    f"Bộ giọng {engine} bị tắt đột ngột (mã {code}).{hint}"
                    " Hãy chọn bộ giọng khác hoặc dựng trên máy mạnh hơn."
                )
            reply = json.loads(line)
            if "error" in reply:
                raise RuntimeError("Lỗi giọng " + engine + ": " + reply["error"])


voices = Voices()


def speak(text, engine, g):
    """Đọc một câu bằng giọng số g trong bảng giọng. Kết quả lưu lại để dùng lại."""
    info = kho.giong[g]
    p = CACHE / (key([engine, text, info, "tts41"]) + ".wav")
    if not p.exists():
        tmp = p.with_suffix(".new.wav")
        voices.say(engine, text, info["vieneu"], info.get("toc_do", 1), tmp)
        rate, pcm = wavfile.read(tmp)
        if not len(pcm) or not np.any(pcm):
            raise ValueError("Giọng đọc trống, thử lại.")
        tmp.replace(p)
    rate, x = wavfile.read(p)
    x = x.astype(float)
    if x.ndim == 2:
        x = x.mean(1)
    pitch = info.get("cao_do", 1) if engine == "piper" else 1
    y = resample(x, round(len(x) * F / rate / pitch))
    return np.tanh(y / (np.max(abs(y)) + 1e-8) * 1.65) * 0.62


def paste(dst, src, x, y):
    x, y = round(x), round(y)
    h, w = src.shape[:2]
    a, b = max(x, 0), max(y, 0)
    u, v = min(x + w, dst.shape[1]), min(y + h, dst.shape[0])
    if u <= a or v <= b:
        return
    S = src[b - y : v - y, a - x : u - x]
    D = dst[b:v, a:u]
    alpha = S[:, :, 3:4].astype("uint16")
    D[:, :, :3] = (S[:, :, :3] * alpha + D[:, :, :3] * (255 - alpha)) // 255
    if dst.shape[2] == 4:
        D[:, :, 3] = np.maximum(D[:, :, 3], S[:, :, 3])


def label(txt, size, fg, bg, pad=22):
    font = ImageFont.truetype(str(AS / "Nunito_700Bold.ttf"), size)
    w = int(font.getlength(txt)) + 2 * pad
    h = int(size * 1.6)
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 14, fill=bg)
    d.text((w / 2, h / 2 - 2), txt, font=font, fill=fg, anchor="mm")
    return c.cvtColor(np.array(im), c.COLOR_RGBA2BGRA)


ink = (15, 30, 48, 233)
cream = "#fff8e8"
gold = "#ffce58"


def face(k, t, voice):
    X = 627 * (k % 2)
    Y = 627 * (k // 2)
    talk = sprite(kho.nhan_vat[kho.narrator()]["vay_tay"])
    A = talk[Y : Y + 626, X : X + 627].copy()
    if k == 0:
        arm = A.copy()
        mask = np.zeros(A.shape[:2], "uint8")
        c.fillPoly(
            mask,
            [
                np.int32(
                    [
                        [0, 0],
                        [205, 0],
                        [212, 282],
                        [137, 355],
                        [129, 391],
                        [52, 374],
                        [0, 335],
                    ]
                )
            ],
            255,
        )
        arm[mask == 0] = 0
        A[mask > 0] = 0
        c.ellipse(A, (94, 367), (32, 14), 14, 0, 360, (130, 184, 246, 255), -1)
        arm = c.warpAffine(
            arm, c.getRotationMatrix2D((95, 364), 8 * sin(10 * t), 1), (627, 626)
        )
        paste(A, arm, 0, 0)
    eyes = [
        [(307, 160), (382, 158)],
        [(901, 160), (977, 158)],
        [(317, 802), (390, 783)],
        [],
    ][k]
    if blink_on(t, 3):
        for x, y in eyes:
            x -= X
            y -= Y
            c.ellipse(
                A,
                (x, y),
                (23, 15),
                -14 if k == 2 else 0,
                0,
                360,
                (131, 188, 247, 255),
                -1,
                c.LINE_AA,
            )
            c.ellipse(
                A,
                (x, y - 3),
                (18, 7),
                -14 if k == 2 else 0,
                10,
                170,
                (18, 20, 28, 255),
                3,
                c.LINE_AA,
            )
    x, y, r = [(349, 218, 0), (944, 218, 0), (374, 861, -15), (963, 854, -16)][k]
    x -= X
    y -= Y
    j = int(t * 48000)
    q = voice[max(0, j - 680) : j + 1720]
    a = min(1, np.sqrt(np.mean(q**2)) * 5.4)
    if a > 0.035:
        color = tuple(int(v) for v in A[y + 6, x - 8])
        color = color[:3] + (255,)
        c.ellipse(A, (x, y), (39, 12), r, 0, 360, color, -1, c.LINE_AA)
        width = round((22 + 8 * cos(t * 22)) if k != 2 else (15 + 4 * cos(t * 22)))
        height = round(2 + 11 * a)

        def oval(dx, dy, w, h, col):
            R = r * pi / 180
            c.ellipse(
                A,
                (
                    round(x + dx * cos(R) - dy * sin(R)),
                    round(y + dy * cos(R) + dx * sin(R)),
                ),
                (w, h),
                r,
                0,
                360,
                col,
                -1,
                c.LINE_AA,
            )

        oval(0, 0, width, height, (26, 21, 52, 255))
        if height > 6:
            oval(
                0,
                height * 0.54,
                int(width * 0.57),
                int(height * 0.29),
                (100, 101, 219, 255),
            )
            if width > 20:
                oval(
                    0,
                    -height * 0.54,
                    int(width * 0.79),
                    int(height * 0.28),
                    (222, 244, 255, 255),
                )
    return A


def captions(text, vertical):
    if not text:
        return []
    size = 39 if vertical else 37
    width = 635 if vertical else 1140
    font = ImageFont.truetype(str(AS / "Nunito_700Bold.ttf"), size)
    lines = []
    line = ""
    for word in text.split():
        if font.getlength(line + " " + word) > width and line:
            lines.append(line)
            line = ""
        line = (line + " " + word).strip()
    if line:
        lines.append(line)
    groups = []
    weight = 0
    for j in range(0, len(lines), 2):
        batch = lines[j : j + 2]
        weight += sum(map(len, batch))
        imgs = []
        for l in batch:
            a = label(l, size, cream, ink)
            if a.shape[1] > width + 44:
                a = c.resize(a, (width + 44, a.shape[0]))
            imgs.append(a)
        groups.append((weight, imgs))
    return groups


def frame_size(vertical):
    return (720, 1280) if vertical else (1280, 720)


# Góc máy: (bề rộng cắt nền, cỡ nhân vật, đáy nhân vật) cho khổ dọc / ngang.
LAYOUT = {
    ("trung", True): (505, 865, 1020),
    ("trung", False): (1472, 735, 820),
    ("toan", True): (529, 560, 905),
    ("toan", False): (1672, 600, 800),
    ("can", True): (430, 1240, 1290),
    ("can", False): (1250, 1080, 1040),
}


def actor_image(who, k, t, voice):
    nv = kho.nhan_vat[who]
    if k == 1 and nv.get("vay_tay") and voice is not None:
        return face(0, t, voice)
    return portrait(who, k, t, voice, who)


def stage(b, t, who, k, motion, voice, other, shot, vertical, listen_pose=0):
    """Vẽ người nói (và người nghe nếu có) lên nền b. Trả về tâm ngang người nói."""
    W, H = frame_size(vertical)
    _, size, bottom = LAYOUT[(shot, vertical)]
    pairshot = other is not None and (shot == "toan" or (shot == "trung" and not vertical))
    cx = W / 2
    if pairshot:
        if shot == "toan":
            left, right = (215, 505) if vertical else (430, 850)
            lsize = size
            lbottom = bottom
        else:
            left, right = 365, W - 365
            lsize, lbottom = 626, 820
        cx = left if who < other else right
        ox = right if who < other else left
        side = 1 if ox < cx else -1
        a = portrait(other, listen_pose, t, None, other)
        img, x, y = place(a, ox, lbottom, lsize, (W, H), listening(t, side, other))
        if img is not None:
            paste(b, img, x, y)
    tilt = 0
    if pairshot:
        tilt = 2.5 if cx > W / 2 else -2.5
    a = actor_image(who, k, t, voice)
    if shot == "can":
        cx = W / 2 + (18 if who % 2 else -18)
    img, x, y = place(a, cx, bottom, size, (W, H), movement(motion, t), tilt)
    if img is not None:
        paste(b, img, x, y)
    return cx, bottom - size


def render_clip(path, beat, opts, title, shot, other):
    k, text, who, scene, motion, serial, _ = beat
    bgshot = bg if not scene else background(scene)
    soft = bl if not scene else c.GaussianBlur(bgshot, (11, 11), 2)
    badge = label(actors[who].upper(), 24, ink, gold)
    place_tag = label(scenes[scene], 22, cream, ink)
    brand = label(opts.get("kenh") or BRAND, 23, gold, (15, 29, 47, 255), 4)
    vertical = opts["ratio"] == "9:16"
    W, H = frame_size(vertical)
    cast = opts.get("cast") or [nv["giong"] for nv in kho.nhan_vat]
    if k < 0:
        voice = np.zeros(F * 4)
        sound = voice.copy()
        words = voice
        for j in range(8):
            i = int((0.1 + j * 0.50) * F)
            fx = am_thanh.buoc_chan(0.6)
            sound[i : i + len(fx)] += fx
    else:
        words = speak(text, opts["voice"], cast[who])
        voice = np.pad(words, (2400, 21000 if text.endswith(("…", "...")) else 12000))
        sound = voice
    frames = ceil(len(sound) / 2000)
    wav = path.with_suffix(".wav")
    wavfile.write(
        wav, F, np.int16(np.pad(sound, (0, frames * 2000 - len(sound))) * 32000)
    )
    subs = captions(text, vertical) if opts["subs"] else []
    tag = label(title[:38] or "ĐÀI LOAN   /   NGÀY 01", 24, ink, gold)
    if tag.shape[1] > W - 70:
        tag = c.resize(tag, (W - 70, tag.shape[0]))
    if brand.shape[1] > W - 200:
        brand = c.resize(brand, (W - 200, brand.shape[0]))
    size = "1080:1920" if vertical else "1920:1080"
    args = [
        FF, "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{W}x{H}", "-r", "24", "-i", "-", "-i", str(wav),
    ]
    if opts["hd"]:
        args += ["-vf", "scale=" + size + ":flags=lanczos"]
    temp = path.with_suffix(".tmp.mkv")
    args += [
        "-c:v", "libx264", "-threads", "4", "-preset", "veryfast", "-crf", "17",
        "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(temp),
    ]
    ww, _, _ = LAYOUT.get((shot, vertical), LAYOUT[("trung", vertical)])
    hh = round(ww * H / W)
    y0 = max(0, min(941 - hh, (941 - hh) // 2 if shot == "can" else 12))
    walk = sprite(kho.walker(who)) if k < 0 else None
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        try:
            for i in range(frames):
                t = i / fps
                u = i / frames
                if k < 0:
                    x0 = int(220 + 500 * u) if vertical else 0
                    b = c.resize(
                        bgshot[:, x0 : x0 + 529] if vertical else bgshot, (W, H)
                    )
                    idx = (i // 3) % 8
                    row, col = divmod(idx, 4)
                    spr = walk[row * 444 : row * 444 + 440, col * 444 : col * 444 + 440]
                    z = 1.54 if vertical else 1
                    x = round((-60 + 550 * u) if vertical else (-60 + 875 * u))
                    y = 1060 if vertical else 625
                    c.ellipse(
                        b, (x - int(65 * z), y), (int(190 * z), 13), 0, 0, 360,
                        (88, 109, 140), -1, c.LINE_AA,
                    )
                    paste(b, c.resize(spr, None, fx=z, fy=z), x - 238 * z, y - 416 * z)
                    paste(b, tag, 34, 86 if vertical else 44)
                else:
                    drift = 0.04 if shot != "can" else 0.06
                    xx = int((1672 - ww) * (0.50 + drift * sin(t * 0.55)))
                    b = c.resize(soft[y0 : y0 + hh, xx : xx + ww], (W, H))
                    cx, top = stage(b, t, who, k, motion, voice, other, shot, vertical)
                    paste(b, place_tag, 28, 57 if vertical else 24)
                    if vertical:
                        b[895:] = (47, 29, 15)
                        b[892:897] = (88, 206, 255)
                        paste(b, badge, 36, 925)
                        paste(b, brand, 52 + badge.shape[1], 928)
                    elif shot == "trung":
                        paste(b, badge, cx - badge.shape[1] / 2, 484)
                    elif shot == "toan":
                        paste(b, badge, cx - badge.shape[1] / 2, max(70, top - 10))
                    else:
                        paste(b, badge, 28, 64)
                    if subs:
                        frac = min(1, max(0, (i * 2000 - 2400) / len(words)))
                        ls = next(
                            lines for end, lines in subs if end >= frac * subs[-1][0]
                        )
                        y = (H - 124 if vertical else H - 32) - sum(
                            m.shape[0] + 3 for m in ls
                        )
                        for sub in ls:
                            paste(b, sub, (W - sub.shape[1]) / 2, y)
                            y += sub.shape[0] + 3
                proc.stdin.write(b.tobytes())
        finally:
            proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg không dựng được đoạn phim.")
    temp.replace(path)
    wav.unlink()


def build(opts, report):
    title, beats, warn = parse(opts["script"])
    teller = kho.narrator()
    if (
        opts["intro"]
        and beats[0][0] != -1
        and beats[0][2] == teller
        and kho.walker(teller)
    ):
        beats.insert(0, (-1, "", teller, beats[0][3], 0, beats[0][5], ""))
    version = kho.version()
    stem = key([version, opts])
    video = OUT / (stem + ".mp4")
    if video.exists():
        return video
    shots = plan(beats)
    cast = opts.get("cast") or [nv["giong"] for nv in kho.nhan_vat]
    paths = []
    for i, beat in enumerate(beats):
        k, txt, who, scene, motion, serial, _ = beat
        shot, other = shots[i]
        path = CACHE / (
            key(
                [
                    version, who, scene, motion, other, shot, opts["ratio"],
                    opts["voice"], kho.giong[cast[who]], opts["subs"], opts["hd"],
                    opts.get("kenh") or BRAND, k, txt, title if k == -1 else "",
                ]
            )
            + ".mkv"
        )
        report(
            i,
            len(beats),
            ("Dùng lại" if path.exists() else "Đang dựng")
            + f" đoạn {i + 1}/{len(beats)}",
        )
        if not path.exists():
            render_clip(path, beat, opts, title, shot, other)
        paths.append(path)
    report(len(paths), len(paths), "Đang ghép hình và tiếng")
    listing = CACHE / (stem + ".txt")
    listing.write_text(
        "".join("file '" + p.name + "'\n" for p in paths), encoding="ascii"
    )
    temp = video.with_suffix(".tmp.mp4")
    args = [FF, "-loglevel", "error", "-y", "-f", "concat", "-safe", "1", "-i", str(listing)]
    if opts["music"] != "tắt":
        music = CACHE / (stem + "-music.wav")
        samples = am_thanh.nhac(opts["music"], 32)
        wavfile.write(music, F, np.int16(np.clip(samples, -1, 1) * 32000))
        args += [
            "-stream_loop", "-1", "-i", str(music), "-filter_complex",
            "[1:a]volume=0.105[bed];[0:a][bed]amix=inputs=2:duration=first:normalize=0[m]",
            "-map", "0:v", "-map", "[m]",
        ]
    args += [
        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
        str(temp),
    ]
    subprocess.run(args, check=True)
    temp.replace(video)
    listing.unlink()
    if opts["music"] != "tắt":
        music.unlink()
    return video


state = {"active": False, "message": "Sẵn sàng", "progress": 0}
lock = threading.Lock()


def run_job(opts):
    def status(i, n, txt):
        state.update(message=txt, progress=round(96 * i / n))

    try:
        p = build(opts, status)
        state.update(message="Phim đã sẵn sàng", video="/video/" + p.name, progress=100)
    except Exception as e:
        traceback.print_exc()
        state.update(
            message="Dựng bị ngắt. " + str(e)[:240] + " • Bấm dựng lại để tiếp tục.",
            error=True,
        )
    finally:
        state["active"] = False


def cut_background(img):
    """Ảnh không có nền trong suốt: xóa nền liền với mép mỗi ô (nền trơn một màu)."""
    if img.shape[2] == 4 and (img[:, :, 3] < 250).mean() > 0.05:
        return img
    rgb = img[:, :, :3].copy()
    n = rgb.shape[0] // 3
    gone = np.zeros(rgb.shape[:2], np.uint8)
    for r in range(3):
        for col in range(3):
            tile = np.ascontiguousarray(rgb[r * n : (r + 1) * n, col * n : (col + 1) * n])
            mask = np.zeros((n + 2, n + 2), np.uint8)
            seeds = [(x, y) for x in (0, n // 2, n - 1) for y in (0, n - 1)]
            seeds += [(0, n // 2), (n - 1, n // 2)]
            for x, y in seeds:
                if not mask[y + 1, x + 1]:
                    c.floodFill(
                        tile, mask, (x, y), 0, (14,) * 3, (14,) * 3,
                        4 | c.FLOODFILL_MASK_ONLY | (255 << 8),
                    )
            gone[r * n : (r + 1) * n, col * n : (col + 1) * n] = mask[1:-1, 1:-1]
    alpha = 255 - c.GaussianBlur(c.dilate(gone, np.ones((3, 3), np.uint8)), (5, 5), 0)
    return np.dstack([rgb, alpha])


def add_character(data):
    """Nhận ảnh lưới 3x3 và các điểm miệng, mắt anh bấm trên trang Thêm nhân vật."""
    name = " ".join(str(data.get("ten", "")).split())
    if not 1 <= len(name) <= 20 or not re.fullmatch(r"[\w ]+", name):
        raise ValueError("Tên nhân vật 1–20 chữ, không dùng ký hiệu")
    lower = {n.lower() for nv in kho.nhan_vat if not nv["tu_them"] for n in [nv["ten"], *nv.get("goi_khac", [])]}
    if name.lower() in lower:
        raise ValueError("Tên này trùng nhân vật có sẵn")
    g = data.get("giong")
    if type(g) != int or not 0 <= g < len(kho.giong):
        raise ValueError("Chọn giọng cho nhân vật")
    raw = base64.b64decode(str(data.get("anh", "")).split(",")[-1], validate=True)
    img = c.imdecode(np.frombuffer(raw, np.uint8), c.IMREAD_UNCHANGED)
    if img is None or img.ndim != 3:
        raise ValueError("Không đọc được ảnh. Hãy dùng ảnh PNG hoặc JPG.")
    h, w = img.shape[:2]
    if not 0.8 < w / h < 1.25:
        raise ValueError("Ảnh cần gần vuông: lưới 3 hàng × 3 cột tư thế.")
    if img.shape[2] == 3:
        img = c.cvtColor(img, c.COLOR_BGR2BGRA)
    img = c.resize(img, (1254, 1254), interpolation=c.INTER_AREA)
    img = cut_background(img)

    def points(v, count):
        if not isinstance(v, list) or len(v) != count:
            raise ValueError("Chưa bấm đủ điểm")
        out = []
        for p in v:
            if not (isinstance(p, list) and len(p) == 2 and all(type(q) in (int, float) and 0 <= q <= 1 for q in p)):
                raise ValueError("Điểm bấm không hợp lệ")
            out.append([round(p[0] * 418), round(p[1] * 418)])
        return out

    mouths = points(data.get("mieng"), 9)
    eyes = points(data.get("mat"), 2)
    gap = abs(eyes[1][0] - eyes[0][0])
    entry = dict(
        ten=name,
        giong=g,
        mieng=mouths,
        mat={"0": {"diem": eyes, "co": [max(6, round(gap * 0.22)), max(4, round(gap * 0.14))]}},
    )
    ok, png = c.imencode(".png", img)
    kho.save_user(entry, png.tobytes())


class Server(BaseHTTPRequestHandler):
    def send(self, data, kind="application/json", code=200):
        if isinstance(data, dict):
            data = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        return self.server.desktop or pair.valid(self.headers.get("Cookie", ""))

    def end_headers(self):
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def do_GET(self):
        if self.headers.get("Host") != self.server.addr:
            return self.send_error(403)
        if not self.allowed():
            if self.path == "/":
                return self.send(
                    (ROOT / "pair.html").read_bytes(), "text/html; charset=utf-8"
                )
            return self.send_error(403)
        if (
            self.path.startswith("/qr/")
            and self.server.desktop
            and self.path[4:] in phones
        ):
            return self.send(pair.issue(self.path[4:]), "image/png")
        if self.path == "/app.js":
            return self.send(
                (ROOT / "app.js").read_bytes(), "text/javascript; charset=utf-8"
            )
        if self.path == "/sample":
            return self.send(
                (ROOT / "MAU.txt").read_bytes(), "text/plain; charset=utf-8"
            )
        if (
            self.path.startswith("/video/")
            and not self.server.desktop
            and self.path != state.get("video")
        ):
            return self.send_error(403)

        if self.path == "/":
            return self.send(
                (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8"
            )
        if self.path == "/state":
            return self.send(state.copy())
        if self.path == "/catalog":
            from story import poses, motions

            return self.send(
                dict(
                    phones=phones if self.server.desktop else [],
                    desktop=self.server.desktop,
                    voices=[g["vieneu"] for g in kho.giong],
                    piper=[g["piper"] for g in kho.giong],
                    vie=importlib.util.find_spec("vieneu") is not None,
                    avx=AVX,
                    actor=actors,
                    default_cast=[nv["giong"] for nv in kho.nhan_vat],
                    added=[nv["ten"] for nv in kho.nhan_vat if nv["tu_them"]],
                    teller=kho.narrator(),
                    walker=[bool(nv.get("di_bo")) for nv in kho.nhan_vat],
                    brand=BRAND,
                    pose=poses,
                    motion=motions,
                    scene=scenes,
                )
            )
        if re.fullmatch(r"/scene/([1-9]|1[0-9]|2[0-4])", self.path):
            return self.send(
                c.imencode(".jpg", background(int(self.path[7:])))[1].tobytes(),
                "image/jpeg",
            )
        if self.path == "/b7.png":
            return self.send((AS / "b7.png").read_bytes(), "image/png")
        m = re.fullmatch(r"/nv/(\d{1,3})\.png", self.path)
        if m and int(m[1]) < len(kho.nhan_vat):
            p = Path(kho.nhan_vat[int(m[1])]["duong_dan"])
            return self.send(p.read_bytes(), "image/png")
        if self.path == "/them" and self.server.desktop:
            return self.send(
                (ROOT / "them.html").read_bytes(), "text/html; charset=utf-8"
            )
        if re.fullmatch("/video/[0-9a-f]{24}.mp4", self.path):
            p = OUT / self.path[7:]
            if p.is_file():
                size = p.stat().st_size
                h = self.headers.get("Range", "")
                m = re.fullmatch(r"bytes=(\d+)-(\d*)", h)
                start, end = (
                    (int(m[1]), min(size - 1, int(m[2] or size - 1)))
                    if m
                    else (0, size - 1)
                )
                if not 0 <= start <= end < size:
                    return self.send_error(416)
                self.send_response(206 if m else 200)
                if m:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(end - start + 1))
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Type", "video/mp4")
                self.end_headers()
                with p.open("rb") as f:
                    f.seek(start)
                    while start <= end:
                        buf = f.read(min(262144, end - start + 1))
                        if not buf:
                            break
                        self.wfile.write(buf)
                        start += len(buf)
                return
        self.send_error(404)

    def do_POST(self):
        if (
            self.headers.get("Host") != self.server.addr
            or self.headers.get("Origin") != "http://" + self.server.addr
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.send_error(403)
        try:
            length = int(self.headers["Content-Length"])
            if not 0 < length <= 12_000_000:
                raise ValueError("Dữ liệu gửi lên vượt quá 12 MB")
            data = json.loads(self.rfile.read(length))
            if self.path == "/pair" and not self.server.desktop:
                token = pair.redeem(data.get("ticket"))
                if not token:
                    return self.send_error(403)
                self.send_response(204)
                self.send_header(
                    "Set-Cookie", "ph4=" + token + "; HttpOnly; SameSite=Strict; Path=/"
                )
                self.end_headers()
                return
            if not self.allowed():
                return self.send_error(403)
            if self.path == "/them-nhan-vat":
                if not self.server.desktop:
                    return self.send_error(403)
                with lock:
                    if state["active"]:
                        raise ValueError("Đợi phim dựng xong rồi thêm nhân vật")
                    add_character(data)
                return self.send({"ok": True, "actor": list(actors)})
            if self.path == "/xoa-nhan-vat":
                if not self.server.desktop:
                    return self.send_error(403)
                with lock:
                    if state["active"]:
                        raise ValueError("Đợi phim dựng xong rồi xóa nhân vật")
                    kho.delete_user(str(data.get("ten", "")))
                return self.send({"ok": True})
            if self.path == "/listen":
                who = data["who"]
                if (
                    type(who) != int
                    or who not in range(len(kho.giong))
                    or data["voice"] not in ["piper", "vieneu"]
                ):
                    raise ValueError("Sai giọng")
                with lock:
                    if state["active"]:
                        raise ValueError("Đợi phim dựng xong để nghe thử")
                    audio = speak(
                        "Hôm nay là ngày đầu tiên con xa nhà.", data["voice"], who
                    )
                buf = io.BytesIO()
                wavfile.write(buf, F, np.int16(audio * 32000))
                return self.send(buf.getvalue(), "audio/wav")
            if self.path != "/render":
                return self.send_error(404)
            opts = {
                k: data[k]
                for k in ["script", "voice", "ratio", "hd", "music", "intro", "subs"]
            }
            if (
                opts["voice"] not in ["piper", "vieneu"]
                or opts["music"] not in ["tắt", "ấm áp", "căng thẳng", "bí ẩn", "buồn"]
                or opts["ratio"] not in ["16:9", "9:16"]
                or not isinstance(opts["script"], str)
                or not all(type(opts[k]) == bool for k in ["hd", "intro", "subs"])
            ):
                raise ValueError("Tùy chọn không hợp lệ")
            brand = data.get("kenh", BRAND)
            if not isinstance(brand, str) or len(brand) > 60:
                raise ValueError("Tên kênh tối đa 60 chữ")
            opts["kenh"] = " ".join(brand.split()).replace(" / ", "   /   ") or BRAND
            default = [nv["giong"] for nv in kho.nhan_vat]
            cast = data.get("cast", default)
            if not isinstance(cast, list) or not all(
                type(x) == int and 0 <= x < len(kho.giong) for x in cast
            ):
                raise ValueError("Sai phân vai")
            # Thêm nhân vật mới sau khi trang đã mở: phần thiếu dùng giọng mặc định.
            opts["cast"] = (cast + default[len(cast) :])[: len(default)]
            _, beats, warn = parse(opts["script"])
            if warn and not data.get("accept"):
                return self.send({"warning": warn[:5]})
        except Exception as e:
            return self.send({"error": str(e)}, code=400)
        with lock:
            if state["active"]:
                return self.send({"error": "Đang dựng một phim khác"}, code=409)
            (DATA / "last.json").write_text(
                json.dumps(opts, ensure_ascii=False), encoding="utf8"
            )
            state.update(
                active=True,
                video=None,
                progress=0,
                message="Chuẩn bị giọng và hình…",
                error=False,
            )
            threading.Thread(target=run_job, args=(opts,)).start()
        return self.send({"ok": True})

    def log_message(self, *a):
        pass


def serve(ip, desktop, port=8764):
    server = ThreadingHTTPServer((ip, port), Server)
    server.addr = ip + ":" + str(server.server_port)
    server.desktop = desktop
    return server


if __name__ == "__main__":
    server = serve("127.0.0.1", True)
    if "--wifi" in sys.argv:
        for ip in addresses():
            try:
                lan = serve(ip, False)
            except OSError:
                continue
            phones.append(lan.addr)
            threading.Thread(target=lan.serve_forever, daemon=True).start()
    url = "http://" + server.addr
    print(url, flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    server.serve_forever()
