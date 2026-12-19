"""Tiến trình đọc giọng chạy riêng.

Nếu bộ giọng làm sập tiến trình (ví dụ máy thiếu lệnh AVX), chỉ tiến trình này tắt;
phần mềm chính vẫn chạy và báo cho người dùng chọn giọng khác.

Giao tiếp: mỗi dòng vào là JSON {"engine","text","voice","speed","out"}, mỗi dòng ra là
{"ok": true} hoặc {"error": "..."}.
"""

import hashlib, json, os, sys
from pathlib import Path
from urllib.request import urlopen

PIPER = [
    ("", "0567643f67b8329a46b3f0b549befc58e1e7e21ef558677768068d23a41d8471"),
    (".json", "19240ab1eb13e5eb9c7dd00f9d1de5db08ff88d591c5008cbd24f1a25f51e13a"),
]
URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/vi/vi_VN/vais1000/medium/vi_VN-vais1000-medium.onnx"
_models = {}


def cache_dir():
    home = Path(os.environ.get("PHIM3_HOME", Path.home() / "PhimHay3")).resolve()
    d = home / "cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def piper():
    if "piper" not in _models:
        cache = cache_dir()
        for ext, h in PIPER:
            p = cache / ("v.onnx" + ext)
            if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != h:
                with urlopen(URL + ext, timeout=120) as src:
                    data = src.read()
                if hashlib.sha256(data).hexdigest() != h:
                    raise ValueError(
                        "Không xác minh được gói giọng. Kiểm tra kết nối và thử lại."
                    )
                p.write_bytes(data)
        from piper_tts import PiperVoice

        _models["piper"] = PiperVoice.load(str(cache / "v.onnx"))
    return _models["piper"]


def vieneu():
    if "vieneu" not in _models:
        from vieneu import Vieneu

        # Bản 3.8.7 (cài trên máy tính) dùng mode="v3turbo"; bản mới trên máy dựng GitHub thì không.
        for kw in ({"mode": "v3turbo"}, {"precision": "fp32"}, {}):
            try:
                _models["vieneu"] = Vieneu(**kw)
                break
            except (TypeError, ValueError):
                continue
        else:
            raise RuntimeError("Không khởi động được VieNeu")
    return _models["vieneu"]


def preset(t, name):
    """Khớp tên giọng với danh sách giọng có sẵn của VieNeu (tên có thể dài hơn)."""
    try:
        names = [str(x[1] if isinstance(x, (list, tuple)) else x) for x in t.list_preset_voices()]
    except Exception:
        return name
    if not names or name in names:
        return name
    return next((n for n in names if name.lower() in n.lower()), name)


def synth(req):
    out = req["out"]
    if req["engine"] == "vieneu":
        t = vieneu()
        t.save(t.infer(req["text"], voice=preset(t, req["voice"])), out)
    elif req["engine"] == "piper":
        import wave
        from piper_tts.config import SynthesisConfig

        with wave.open(out, "wb") as f:
            piper().synthesize_wav(
                req["text"], f, SynthesisConfig(length_scale=float(req["speed"]))
            )
    elif req["engine"] == "thu":  # giọng giả để kiểm thử, không cần mô hình
        import numpy as np
        from scipy.io import wavfile

        n = int(len(req["text"].split()) * 0.28 * 22050)
        t = np.arange(n) / 22050
        y = np.sin(2 * np.pi * 180 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 4 * t)) ** 2
        wavfile.write(out, 22050, np.int16(y * 20000))
    elif req["engine"] == "sap":  # giả lập máy không chạy được, để kiểm thử
        os._exit(29)
    else:
        raise ValueError("Không có bộ giọng " + str(req["engine"]))


def main():
    # Thư viện hay in chữ ra màn hình; giữ kênh trả lời riêng để không lẫn.
    reply = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    if "--kiem-tra" in sys.argv:
        engine = sys.argv[-1]
        import tempfile

        voice = "Hải Đăng" if engine == "vieneu" else ""
        with tempfile.TemporaryDirectory() as d:
            synth(dict(engine=engine, text="Xin chào.", voice=voice, speed=1,
                       out=str(Path(d) / "a.wav")))
        print("Bộ giọng " + engine + " chạy được trên máy này.")
        return
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            synth(json.loads(line))
            msg = {"ok": True}
        except Exception as e:
            msg = {"error": (type(e).__name__ + ": " + str(e))[:400]}
        reply.write(json.dumps(msg) + "\n")
        reply.flush()


if __name__ == "__main__":
    main()
