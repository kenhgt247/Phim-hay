# -*- coding: utf-8 -*-
"""Đọc lời thoại bằng VieNeu (mỗi câu 3 lượt) rồi cho Whisper nghe lại để kiểm tra chữ."""
import json, os, sys
from vieneu import Vieneu
d = sys.argv[1]; ra = os.path.join(d, "giong"); os.makedirs(ra, exist_ok=True)
loi = json.load(open(os.path.join(d, "loi.json"), encoding="utf-8"))
tts = Vieneu(); ds = []
for ma, g, chu in loi:
    for k in range(3):
        f = f"{ma}_{k}.wav"
        try:
            tts.save(tts.infer(chu, voice=g), os.path.join(ra, f)); ds.append((f, ma, chu))
        except Exception as e: print("LỖI", f, e, flush=True)
    print(ma, g, flush=True)
kq = {}
try:
    from faster_whisper import WhisperModel
    m = WhisperModel("small", device="cpu", compute_type="int8")
    for f, ma, chu in ds:
        s, _ = m.transcribe(os.path.join(ra, f), language="zh" if ma == "f2" else "vi", word_timestamps=True)
        w = [(x.word, round(x.start, 2), round(x.end, 2)) for q in s for x in q.words]
        kq[f] = {"goc": chu, "nghe": "".join(x[0] for x in w).strip(), "tu": w}
except Exception as e: print("Whisper lỗi", e)
json.dump(kq, open(os.path.join(ra, "kiem_tra.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
