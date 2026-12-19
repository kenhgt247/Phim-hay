"""Phim Hay 3.0 — local renderer, one independently resumable clip per beat."""

import hashlib, json, os, re, shutil, subprocess, sys, threading, traceback, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen
from functools import lru_cache
from math import sin, cos, pi, ceil
import cv2 as c
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.io import wavfile
from scipy.signal import resample
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parent
AS = ROOT / "assets"
DATA = Path(os.environ.get("PHIM3_HOME", Path.home() / "PhimHay3")).resolve()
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
walk = load("walk.png")
talk = load("nam.png")
VERSION = key(
    [
        hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [Path(__file__), Path(am_thanh.__file__), *sorted(AS.glob("*.png"))]
    ]
)


def pose(h):
    for pat, k in [
        ("vẫy|xin chào|chào mọi", 0),
        ("gãi|ngạc nhiên|bối rối|thắc mắc|lo lắng|[?]", 2),
        ("cười|vui|hạnh phúc|ha ha", 3),
    ]:
        if re.search(pat, h, re.I):
            return k
    return 1


def parse(script):
    title = ""
    beats = []
    warnings = []
    direction = ""
    for raw in script.splitlines():
        s = raw.strip().strip("`*# ").replace("**", "")
        if not s or s.startswith(("---", "```")) or s.lower() in ["text", "plaintext"]:
            continue
        m = re.match(
            r"(?i)^(tên|tiêu đề|cảnh(?:\s+\d+)?|nhạc|thời lượng|nguồn|camera|sfx)\s*[:：](.*)",
            s.strip("[]"),
        )
        if m:
            if m[1].lower() in ("tên", "tiêu đề"):
                title = m[2].strip()
            if m[1].lower().startswith("cảnh") and not re.search(
                "sân bay|B7", m[2], re.I
            ):
                warnings.append("Dùng nền B7 cho " + s[:75])
            continue
        move = re.fullmatch(r"(?i)(?:Nam\s*)?\[(.+)\]", s)
        if move:
            if re.search("đi bộ|kéo vali|bước vào|đi vào", move[1], re.I):
                beats.append((-1, ""))
            else:
                direction = move[1]
            continue
        role = re.match(
            r"^([\w ]{1,26}?)\s*(?:[(\[]([^\])]+)[)\]])?\s*[:：]\s*(.*)$", s
        )
        if role:
            who = role[1].strip()
            if who.casefold() not in ["nam", "kể", "dẫn chuyện", "lời kể", "mc"]:
                warnings.append("Nam đọc thay " + who)
            direction = role[2] or direction
            s = role[3]
        if not s:
            continue
        for sentence in re.split(r"(?<=[.!?…])\s+", s):
            words = sentence.split()
            while words:
                n = min(22, len(words))
                if n < len(words):
                    n = next(
                        (
                            j
                            for j in range(n, 8, -1)
                            if words[j - 1].endswith((",", ";", ":"))
                        ),
                        n,
                    )
                phrase = " ".join(words[:n])
                words = words[n:]
                if re.search(r"\w", phrase):
                    beats.append((pose(direction or phrase), phrase))
        direction = ""
    if not any(t for k, t in beats):
        raise ValueError("Hãy nhập ít nhất một câu thoại.")
    return title, beats, list(dict.fromkeys(warnings))


def model():
    for ext, h in [
        ("", "0567643f67b8329a46b3f0b549befc58e1e7e21ef558677768068d23a41d8471"),
        (".json", "19240ab1eb13e5eb9c7dd00f9d1de5db08ff88d591c5008cbd24f1a25f51e13a"),
    ]:
        p = CACHE / ("v.onnx" + ext)
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != h:
            url = (
                "https://huggingface.co/rhasspy/piper-voices/resolve/main/vi/vi_VN/vais1000/medium/vi_VN-vais1000-medium.onnx"
                + ext
            )
            with urlopen(url, timeout=120) as src:
                data = src.read()
            if hashlib.sha256(data).hexdigest() != h:
                raise ValueError(
                    "Không xác minh được gói giọng. Kiểm tra kết nối và thử lại."
                )
            p.write_bytes(data)
    from piper_tts import PiperVoice

    return PiperVoice.load(str(CACHE / "v.onnx"))


model = lru_cache(1)(model)


@lru_cache(1)
def vie():
    from vieneu import Vieneu

    return Vieneu()


def speak(text, engine):
    import wave

    p = CACHE / (key([engine, text, "tts1"]) + ".wav")
    if not p.exists():
        tmp = p.with_suffix(".new.wav")
        if engine == "vieneu":
            t = vie()
            t.save(t.infer(text, voice="Thiện Minh"), str(tmp))
        else:
            with wave.open(str(tmp), "wb") as out:
                model().synthesize_wav(text, out)
        rate, pcm = wavfile.read(tmp)
        if not len(pcm) or not np.any(pcm):
            raise ValueError("Giọng đọc trống, thử lại.")
        tmp.replace(p)
    rate, x = wavfile.read(p)
    x = x.astype(float)
    if x.ndim == 2:
        x = x.mean(1)
    y = resample(x, round(len(x) * F / rate / (0.715 if engine == "piper" else 1)))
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
    if (t + 0.26) % 2.53 < 0.135:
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


brand = label("BÙI VĂN BẮC   /   CHUYỆN DU HỌC", 23, gold, (15, 29, 47, 255), 4)


def render_clip(path, k, text, opts, title):
    vertical = opts["ratio"] == "9:16"
    W, H = (720, 1280) if vertical else (1280, 720)
    if k < 0:
        voice = np.zeros(F * 4)
        sound = voice.copy()
        for j in range(8):
            i = int((0.1 + j * 0.50) * F)
            fx = am_thanh.buoc_chan(0.6)
            sound[i : i + len(fx)] += fx
    else:
        words = speak(text, opts["voice"])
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
    size = "1080:1920" if vertical else "1920:1080"
    args = [
        FF,
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{W}x{H}",
        "-r",
        "24",
        "-i",
        "-",
        "-i",
        str(wav),
    ]
    if opts["hd"]:
        args += ["-vf", "scale=" + size + ":flags=lanczos"]
    temp = path.with_suffix(".tmp.mkv")
    args += [
        "-c:v",
        "libx264",
        "-threads",
        "4",
        "-preset",
        "veryfast",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "pcm_s16le",
        str(temp),
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        try:
            for i in range(frames):
                t = i / fps
                u = i / frames
                if k < 0:
                    x0 = int(220 + 500 * u) if vertical else 0
                    b = c.resize(bg[:, x0 : x0 + 529] if vertical else bg, (W, H))
                    idx = (i // 3) % 8
                    row, col = divmod(idx, 4)
                    spr = walk[row * 444 : row * 444 + 440, col * 444 : col * 444 + 440]
                    z = 1.54 if vertical else 1
                    x = round((-60 + 550 * u) if vertical else (-60 + 875 * u))
                    y = 1060 if vertical else 625
                    c.ellipse(
                        b,
                        (x - int(65 * z), y),
                        (int(190 * z), 13),
                        0,
                        0,
                        360,
                        (88, 109, 140),
                        -1,
                        c.LINE_AA,
                    )
                    paste(b, c.resize(spr, None, fx=z, fy=z), x - 238 * z, y - 416 * z)
                    paste(b, tag, 34, 86 if vertical else 44)
                else:
                    ww = 505 if vertical else 1472
                    hh = round(ww * H / W)
                    xx = int((1672 - ww) * (0.50 + 0.04 * sin(t * 0.55)))
                    b = c.resize(bl[12 : 12 + hh, xx : xx + ww], (W, H))
                    a = face(k, t, voice)
                    cx = [349, 317, 354, 319][k]
                    z = (
                        (1.22 if k == 0 else 1.36)
                        if vertical
                        else [1.14, 1.19, 1.33, 1.18][k]
                    )
                    z += 0.04 * min(t / 4, 1)
                    dy = (
                        6 * sin(t * 3)
                        + 2 * sin(t * 10)
                        + (6 * sin(t * 19) if k == 3 else 0)
                    )
                    M = c.getRotationMatrix2D(
                        (cx, 200), 1.3 * sin(2.8 * t) + 0.6 * sin(t * 6), z
                    )
                    M[:, 2] += [
                        W / 2
                        - cx
                        + (39 if vertical and k == 0 else 0)
                        + 6 * sin(t * 2),
                        (207 if vertical else 54) + dy,
                    ]
                    layer = c.warpAffine(a, M, (W, H))
                    paste(b, layer, 0, 0)
                    if vertical:
                        b[895:] = (47, 29, 15)
                        b[892:897] = (88, 206, 255)
                        paste(b, brand, 39, 932)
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
    if opts["intro"] and beats[0][0] != -1:
        beats.insert(0, (-1, ""))
    stem = key([VERSION, opts])
    video = OUT / (stem + ".mp4")
    if video.exists():
        return video
    paths = []
    for i, (k, txt) in enumerate(beats):
        path = CACHE / (
            key(
                [
                    VERSION,
                    opts["ratio"],
                    opts["voice"],
                    opts["subs"],
                    opts["hd"],
                    k,
                    txt,
                    title if k == -1 else "",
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
            render_clip(path, k, txt, opts, title)
        paths.append(path)
    report(len(paths), len(paths), "Đang ghép hình và tiếng")
    listing = CACHE / (stem + ".txt")
    listing.write_text(
        "".join("file '" + p.name + "'\n" for p in paths), encoding="ascii"
    )
    temp = video.with_suffix(".tmp.mp4")
    args = [
        FF,
        "-loglevel",
        "error",
        "-y",
        "-f",
        "concat",
        "-safe",
        "1",
        "-i",
        str(listing),
    ]
    if opts["music"] != "tắt":
        music = CACHE / (stem + "-music.wav")
        samples = am_thanh.nhac(opts["music"], 32)
        wavfile.write(music, F, np.int16(np.clip(samples, -1, 1) * 32000))
        args += [
            "-stream_loop",
            "-1",
            "-i",
            str(music),
            "-filter_complex",
            "[1:a]volume=0.105[bed];[0:a][bed]amix=inputs=2:duration=first:normalize=0[m]",
            "-map",
            "0:v",
            "-map",
            "[m]",
        ]
    args += [
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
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

    def do_GET(self):
        if self.path == "/":
            return self.send(
                (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8"
            )
        if self.path == "/state":
            return self.send(state.copy())
        if self.path in ["/b7.png", "/nam.png"]:
            return self.send((AS / self.path[1:]).read_bytes(), "image/png")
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
            self.path != "/render"
            or self.headers.get("Origin") != url
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.send_error(403)
        try:
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            opts = {
                k: data[k]
                for k in ["script", "voice", "ratio", "hd", "music", "intro", "subs"]
            }
            if (
                opts["voice"] not in ["piper", "vieneu"]
                or opts["music"] not in ["tắt", "ấm áp", "căng thẳng", "bí ẩn", "buồn"]
                or opts["ratio"] not in ["16:9", "9:16"]
            ):
                raise ValueError("Tùy chọn không hợp lệ")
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


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8763), Server)
    url = "http://127.0.0.1:8763"
    print(url, flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    server.serve_forever()
