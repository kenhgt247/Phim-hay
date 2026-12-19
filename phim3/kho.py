"""Kho nhân vật và giọng: đọc nhan_vat.json đi kèm phần mềm và nhân vật anh tự thêm.

Nhân vật tự thêm nằm trong thư mục PhimHay3/nhan_vat của máy tính, không cần sửa mã.
"""

import json, os, re, hashlib, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AS = ROOT / "assets"
DATA = Path(os.environ.get("PHIM3_HOME", Path.home() / "PhimHay3")).resolve()
USER = DATA / "nhan_vat"
USER.mkdir(parents=True, exist_ok=True)
USER_JSON = USER / "nhan_vat.json"

POSES = [
    "bình thường",
    "vẫy tay",
    "chỉ tay",
    "tức giận",
    "lo lắng",
    "ngạc nhiên",
    "cười",
    "điện thoại",
    "suy nghĩ",
]

# Danh sách dùng chung, được cập nhật tại chỗ khi nạp lại.
nhan_vat = []
giong = []
actors = []


def _read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def user_list():
    try:
        data = _read(USER_JSON)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def reload():
    base = _read(ROOT / "nhan_vat.json")
    items = []
    for nv in base["nhan_vat"]:
        items.append(dict(nv, duong_dan=str(AS / nv["anh"]), tu_them=False))
    for nv in user_list():
        p = USER / nv.get("anh", "")
        if p.is_file() and nv.get("ten") and len(nv.get("mieng", [])) == 9:
            items.append(dict(nv, duong_dan=str(p), tu_them=True))
    giong[:] = base["giong"]
    seen = set()
    nhan_vat.clear()
    for nv in items:
        if nv["ten"] in seen:
            continue
        seen.add(nv["ten"])
        g = nv.get("giong", 0)
        if isinstance(g, str):  # cho phép ghi tên giọng thay cho số thứ tự
            names = [x["vieneu"].lower() for x in giong]
            g = names.index(g.lower()) if g.lower() in names else 0
        nv["giong"] = min(max(int(g), 0), len(giong) - 1)
        nhan_vat.append(nv)
    actors[:] = [nv["ten"] for nv in nhan_vat]
    _version.clear()


_version = []


def version():
    """Dấu vân tay của mã, ảnh và nhân vật: đổi thứ gì thì phim dựng lại phần đó."""
    if not _version:
        h = hashlib.sha256()
        files = sorted(ROOT.glob("*.py")) + sorted(AS.glob("*.png"))
        files += [ROOT / "nhan_vat.json", ROOT.parent / "phan_mem" / "am_thanh.py"]
        files += [Path(nv["duong_dan"]) for nv in nhan_vat if nv["tu_them"]]
        for p in files:
            if p.is_file():
                h.update(p.read_bytes())
        h.update(json.dumps(nhan_vat, sort_keys=True, ensure_ascii=False).encode())
        _version.append(h.hexdigest()[:24])
    return _version[0]


def narrator():
    return next((i for i, nv in enumerate(nhan_vat) if nv.get("nguoi_ke")), 0)


def walker(who):
    return nhan_vat[who].get("di_bo")


def slug(name):
    s = unicodedata.normalize("NFD", name.replace("đ", "d").replace("Đ", "D"))
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s.encode("ascii", "ignore").decode()).strip("_")
    return s.lower()[:40] or "nhan_vat"


def save_user(entry, png_bytes):
    items = [nv for nv in user_list() if nv.get("ten") != entry["ten"]]
    name = slug(entry["ten"]) + ".png"
    (USER / name).write_bytes(png_bytes)
    items.append(dict(entry, anh=name))
    tmp = USER_JSON.with_suffix(".new")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(USER_JSON)
    reload()


def delete_user(name):
    items = user_list()
    keep = [nv for nv in items if nv.get("ten") != name]
    if len(keep) == len(items):
        raise ValueError("Chỉ xóa được nhân vật anh tự thêm.")
    tmp = USER_JSON.with_suffix(".new")
    tmp.write_text(json.dumps(keep, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(USER_JSON)
    reload()


def has_avx():
    """True/False nếu biết, None nếu không đọc được. Nhiều bộ giọng AI cần AVX."""
    try:
        if os.name == "nt":
            import ctypes

            return bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(39))
        text = Path("/proc/cpuinfo").read_text()
        return re.search(r"\bavx\b", text) is not None
    except Exception:
        return None


reload()
