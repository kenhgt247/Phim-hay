"""Parser shared by desktop and Actions. All indexes are part of the cached shot key."""

import re, unicodedata
from kho import actors, nhan_vat, narrator, walker, POSES as poses

scenes = [
    "Sân bay B7",
    "Sân nhà",
    "Phòng khách",
    "Bếp nhà",
    "Phòng ngủ",
    "Băng chuyền hành lý",
    "Máy bay",
    "Đại học",
    "Lớp học",
    "Thư viện",
    "Ký túc xá",
    "Văn phòng du học",
    "Căng tin",
    "Chợ đêm",
    "Nhà hàng",
    "Bếp nhà hàng",
    "Cửa hàng tiện lợi",
    "Tàu điện",
    "Đường phố",
    "Bệnh viện",
    "Ngân hàng",
    "Công viên",
    "Đón taxi",
    "Lễ tốt nghiệp",
    "Chợ Tết",
]
aliases = {
    "sân bay": 0,
    "nội bài": 0,
    "đào viên": 0,
    "b7": 0,
    "nhà quê": 1,
    "sân gạch": 1,
    "nhà mẹ": 2,
    "nhà nam": 2,
    "nhà bếp": 3,
    "bếp": 3,
    "phòng trọ": 10,
    "lấy hành lý": 5,
    "khoang bay": 6,
    "sân trường": 7,
    "trường học": 7,
    "giảng đường": 8,
    "ktx": 10,
    "văn phòng": 11,
    "căn tin": 12,
    "nhà ăn": 12,
    "quán ăn": 14,
    "rửa bát": 15,
    "siêu thị": 16,
    "mrt": 17,
    "phố đài bắc": 18,
    "phòng khám": 19,
    "bờ sông": 21,
    "taxi": 22,
    "tốt nghiệp": 23,
    "chợ hoa": 24,
}
aliases.update({s.lower(): i for i, s in enumerate(scenes)})
motions = [
    "nhẹ nhàng",
    "gật đầu",
    "lắc đầu",
    "nghiêng đầu",
    "giật mình",
    "nhún vai",
    "cúi đầu",
    "nhấn mạnh",
]


def pose(s):
    for p, k in [
        ("điện thoại|gọi điện|alo|nghe máy", 7),
        ("chào|vẫy", 1),
        ("chỉ tay|giải thích|dặn|nhắc", 2),
        ("tức|giận|quát|cáu|nghiêm", 3),
        ("buồn|khóc|lo lắng|nhớ nhà|rưng rưng|lo âu", 4),
        ("ngạc nhiên|bất ngờ|hốt hoảng|giật mình|tròn mắt", 5),
        ("cười|vui|ha ha", 6),
        ("bối rối|gãi|suy nghĩ|phân vân|thắc mắc|\\?", 8),
    ]:
        if re.search(p, s, re.I):
            return k
    return 0


SHOTS = {"toàn cảnh": "toan", "toàn": "toan", "cận cảnh": "can", "cận": "can", "trung cảnh": "trung"}


def names():
    """Tên vai (viết thường) -> số thứ tự, gồm cả tên gọi khác."""
    out = {}
    for i, nv in enumerate(nhan_vat):
        for n in [nv["ten"], *nv.get("goi_khac", [])]:
            out[n.lower()] = i
    return out


def shot_of(direction):
    d = direction.lower()
    return next((v for k, v in SHOTS.items() if re.search(r"\b" + k + r"\b", d)), "")


def parse(script):
    title = ""
    beats = []
    warnings = []
    lookup = names()
    teller = narrator()
    who = teller
    direction = ""
    scene = 0
    serial = 0
    for raw in unicodedata.normalize("NFC", script).splitlines():
        s = raw.strip().strip("*# ").replace("**", "").strip()
        if not s or s.startswith(("---", "```")) or s.lower() in ("plaintext", "text"):
            continue
        m = re.match(
            r"(?i)^(tên|tiêu đề|cảnh(?:\s+\d+)?|nhạc|thời lượng|nguồn|camera|sfx|cận|bảng|nhân vật)\s*[:：](.*)",
            s.strip("[]"),
        )
        if m:
            label = m[1].lower()
            val = m[2].split("|")[0].strip()
            if label in ("tên", "tiêu đề"):
                title = val
            if label.startswith("cảnh"):
                serial += 1
                direction = ""
                who = teller
                scene = next(
                    (
                        aliases[n]
                        for n in sorted(aliases, key=len, reverse=True)
                        if n in val.lower()
                    ),
                    None,
                )
                if scene is None:
                    warnings.append("Dùng sân bay B7 thay cho " + val[:70])
                    scene = 0
            continue
        move = re.fullmatch(r"([^\[\]:：]{0,30}?)\s*\[(.+)\]", s)
        if move and (not move[1] or move[1].strip().lower() in lookup):
            if move[1]:
                who = lookup[move[1].strip().lower()]
            if walker(who) and re.search(
                "đi bộ|kéo vali|bước vào|đi vào", move[2], re.I
            ):
                beats.append((-1, "", who, scene, 0, serial, ""))
            else:
                direction = move[2]
            continue
        role = re.match(
            r"^([\w ]{1,30}?)\s*(?:[(\[]([^\])]+)[)\]])?\s*[:：]\s*(.*)$", s
        )
        if role:
            name = role[1].strip()
            if name.lower() not in lookup:
                warnings.append(actors[teller] + " đọc thay " + name)
            who = lookup.get(name.lower(), teller)
            direction = role[2] or direction
            s = role[3]
        if not s:
            continue
        exact = direction.split(",")[0].lower().strip()
        k = poses.index(exact) if exact in poses else pose(direction or s)
        motion = next(
            (i for i, n in enumerate(motions) if n in direction.lower()),
            [0, 1, 7, 2, 6, 4, 5, 3, 3][k],
        )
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
                    beats.append(
                        (k, phrase, who, scene, motion, serial, shot_of(direction))
                    )
        direction = ""
    if not any(b[1] for b in beats):
        raise ValueError("Hãy nhập ít nhất một câu thoại.")
    return title, beats, list(dict.fromkeys(warnings))
