"""Ảnh nhân vật, chớp mắt, nhấp miệng và đặt nhân vật lên khung hình."""

from math import sin, cos
from functools import lru_cache
from pathlib import Path
import cv2 as cv
import numpy as np
import kho


@lru_cache(16)
def image(path, stamp=0):
    a = cv.imdecode(np.fromfile(path, np.uint8), -1)
    if a is None:
        raise ValueError("Không đọc được ảnh " + Path(path).name)
    if a.ndim == 2:
        a = cv.cvtColor(a, cv.COLOR_GRAY2BGRA)
    if a.shape[2] == 3:
        a = cv.cvtColor(a, cv.COLOR_BGR2BGRA)
    return a


@lru_cache(8)
def _clean(path, stamp):
    return cut_background(image(path, stamp))


def sheet(who):
    nv = kho.nhan_vat[who]
    p = nv["duong_dan"]
    stamp = Path(p).stat().st_mtime_ns
    return _clean(p, stamp) if nv["tu_them"] else image(p, stamp)


def cell(who):
    return sheet(who).shape[0] // 3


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
                    cv.floodFill(
                        tile, mask, (x, y), 0, (14,) * 3, (14,) * 3,
                        4 | cv.FLOODFILL_MASK_ONLY | (255 << 8),
                    )
            gone[r * n : (r + 1) * n, col * n : (col + 1) * n] = mask[1:-1, 1:-1]
    alpha = 255 - cv.GaussianBlur(cv.dilate(gone, np.ones((3, 3), np.uint8)), (5, 5), 0)
    return np.dstack([rgb, alpha])


@lru_cache(3)
def background(scene):
    page, slot = divmod(scene - 1, 6)
    a = image(str(kho.AS / f"sheet{4 + page}.png"))[:, :, :3]
    h, w = a.shape[:2]
    r, c = divmod(slot, 2)
    return cv.resize(
        a[
            r * h // 3 + 10 : (r + 1) * h // 3 - 10,
            c * w // 2 + 12 : (c + 1) * w // 2 - 12,
        ],
        (1672, 941),
        interpolation=cv.INTER_CUBIC,
    )


def blink_on(t, seed=0):
    """Chớp mắt khoảng 2,5 giây một lần, mỗi vai lệch nhịp khác nhau."""
    period = 2.3 + 0.37 * (seed % 4)
    return (t + 0.61 * seed) % period < 0.13


def blink(a, who, k, t, seed=0):
    eyes = kho.nhan_vat[who].get("mat", {}).get(str(k))
    if not eyes or not blink_on(t, seed):
        return
    rx, ry = eyes.get("co", [12, 8])
    for x, y in eyes["diem"]:
        patch = a[y + ry + 22 : y + ry + 30, x - 4 : x + 4, :3].reshape(-1, 3)
        if not len(patch):
            continue
        skin = tuple(int(v) for v in np.median(patch, 0)) + (255,)
        cv.ellipse(a, (x, y), (rx + 3, ry + 3), 0, 0, 360, skin, -1, cv.LINE_AA)
        cv.ellipse(
            a, (x, y + 1), (rx + 1, max(3, ry // 2)), 0, 15, 165, (30, 26, 34, 255),
            2, cv.LINE_AA,
        )


def mouth(a, x, y, t, voice, width=13, color=(37, 30, 68)):
    j = int(t * 48000)
    q = voice[max(0, j - 640) : j + 1680]
    level = min(1, np.sqrt(np.mean(q**2)) * 4.5) if len(q) else 0
    if level <= 0.04:
        return
    w = round(width + 4 * cos(t * 23) + 3 * level)
    h = round(2 + 8 * level)

    def oval(dy, ww, hh, col):
        cv.ellipse(a, (x, y + dy), (ww, hh), 0, 0, 360, (*col, 255), -1, cv.LINE_AA)

    oval(0, w, h, color)
    if h > 5:
        oval(h // 2, w // 2, h // 4, (104, 100, 220))
        oval(-h // 2, int(w * 0.8), h // 4, (219, 244, 255))


def portrait(who, k, t, voice, seed=0):
    """Một ô tư thế. voice=None nghĩa là đang nghe: không nhấp miệng."""
    n = cell(who)
    row, col = divmod(k, 3)
    a = sheet(who)[n * row : n * row + n, n * col : n * col + n].copy()
    blink(a, who, k, t, seed)
    if voice is not None:
        x, y = kho.nhan_vat[who]["mieng"][k]
        mouth(a, x, y, t, voice, round(13 * n / 418))
    return a


def movement(i, t):
    pulse = (1 - cos(5 * t)) * 0.5
    sway = sin(3 * t)
    jump = max(0, sin(6 * t)) ** 4
    return [
        (3 * sway, 3 * sin(4 * t), sway, 1),
        (0, 15 * jump, -1.5 * jump, 1 - 0.018 * jump),
        (17 * sin(10 * t), 2 * sway, 3 * sin(10 * t), 1),
        (8 * pulse, 2 * sway, -6 * pulse, 1),
        (3 * sin(15 * t), -24 * jump, 3 * jump, 1 + 0.05 * jump),
        (5 * sway, -13 * abs(sin(6 * t)), 3 * sway, 1),
        (0, 33 * pulse, 4 * pulse, 1 - 0.05 * pulse),
        (-6 * jump, 4 * sway, -2 * jump, 1 + 0.10 * jump),
    ][i]


def listening(t, side, seed=0):
    """Người nghe: thở nhẹ, thỉnh thoảng gật đầu, nghiêng về phía người nói."""
    u = t + 0.9 * seed
    nod = max(0, sin(2.1 * u)) ** 14 * (1 if (u // 3.0) % 2 == 0 else 0)
    return (1.5 * sin(0.9 * u), 2 * sin(1.7 * u) + 9 * nod, side * 2.2 - 2 * nod * side, 1)


def place(a, cx, bottom, size, frame, move=(0, 0, 0, 1), tilt=0):
    """Xoay, phóng và đặt nhân vật. Trả về (ảnh, x, y) chỉ gồm phần nằm trong khung."""
    dx, dy, angle, zoom = move
    W, H = frame
    scale = size / a.shape[0] * zoom
    M = cv.getRotationMatrix2D((a.shape[1] / 2, a.shape[0]), angle + tilt, scale)
    M[:, 2] += [cx + dx - a.shape[1] / 2, bottom + dy - a.shape[0]]
    h, w = a.shape[:2]
    pts = M @ np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], float).T
    x0, y0 = max(0, int(pts[0].min()) - 2), max(0, int(pts[1].min()) - 2)
    x1, y1 = min(W, int(pts[0].max()) + 3), min(H, int(pts[1].max()) + 3)
    if x1 <= x0 or y1 <= y0:
        return None, 0, 0
    M[:, 2] -= [x0, y0]
    return cv.warpAffine(a, M, (x1 - x0, y1 - y0)), x0, y0

