"""Đạo diễn tự động: chọn góc máy và người đứng cạnh cho từng câu thoại.

Góc máy:
  toan  — toàn cảnh: hai người cùng khung, thấy rõ bối cảnh (mở đầu mỗi cảnh hội thoại)
  trung — trung cảnh: người nói chiếm khung; khổ ngang có thêm người nghe bên cạnh
  can   — cận cảnh: mặt người nói, dùng cho cảm xúc mạnh hoặc khi một người nói lâu

Kịch bản có thể ép góc máy: "Mẹ (cận, lo lắng): ..." hoặc "Bố (toàn cảnh): ...".
"""

STRONG = {3, 4, 5}  # tức giận, lo lắng, ngạc nhiên


def plan(beats):
    """Trả về danh sách (góc máy, người cùng khung hoặc None) theo từng câu."""
    speakers = {}
    for b in beats:
        if b[0] >= 0:
            speakers.setdefault(b[5], [])
            if b[2] not in speakers[b[5]]:
                speakers[b[5]].append(b[2])

    def partner(i):
        k, _, who, _, _, serial, _ = beats[i]
        for j in sorted(range(len(beats)), key=lambda j: abs(j - i)):
            b = beats[j]
            if j != i and b[5] == serial and b[0] >= 0 and b[2] != who:
                return b[2]
        return None

    out = []
    run = 0  # số câu liền nhau cùng người nói, cùng góc trung
    for i, (k, _, who, _, _, serial, hint) in enumerate(beats):
        if k < 0:
            out.append(("di", None))
            run = 0
            continue
        other = partner(i)
        first = i == 0 or beats[i - 1][5] != serial or beats[i - 1][0] < 0
        prev = out[-1][0] if out else ""
        same = i > 0 and beats[i - 1][2] == who and beats[i - 1][5] == serial
        if hint:
            shot = hint
        elif first and other is not None:
            shot = "toan"
        elif k in STRONG and prev != "can":
            shot = "can"
        elif same and run >= 2 and prev != "can":
            shot = "can"
        else:
            shot = "trung"
        if shot == "toan" and other is None:
            shot = "trung"
        run = run + 1 if (same and shot == "trung") else (1 if shot == "trung" else 0)
        out.append((shot, other))
    return out
