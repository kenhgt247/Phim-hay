"""Character atlas and camera motions, in 418 pixel cell coordinates."""

from math import sin, cos
from functools import lru_cache
from pathlib import Path
import cv2 as cv
import numpy as np

mouths = [
    [
        (215, 169),
        (634, 169),
        (1052, 169),
        (216, 594),
        (634, 591),
        (1052, 591),
        (216, 1005),
        (634, 1005),
        (1061, 1004),
    ],
    [
        (212, 153),
        (632, 153),
        (1050, 153),
        (213, 577),
        (636, 575),
        (1050, 575),
        (215, 986),
        (637, 987),
        (1057, 982),
    ],
    [
        (218, 172),
        (638, 171),
        (1058, 170),
        (222, 592),
        (640, 592),
        (1052, 598),
        (224, 1010),
        (640, 1009),
        (1059, 1007),
    ],
    [
        (215, 164),
        (630, 162),
        (1045, 162),
        (215, 586),
        (629, 585),
        (1046, 585),
        (217, 997),
        (631, 997),
        (1049, 999),
    ],
]


@lru_cache(8)
def sheet(n):
    return cv.imdecode(
        np.fromfile(Path(__file__).parent / "assets" / f"sheet{n}.png", np.uint8), -1
    )


@lru_cache(3)
def background(scene):
    page, slot = divmod(scene - 1, 6)
    a = sheet(4 + page)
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


def portrait(who, k, t, voice):
    row, col = divmod(k, 3)
    left, top = 418 * col, 418 * row
    a = sheet(who)[top : top + 418, left : left + 418].copy()
    if voice is None:
        return a
    x, y = mouths[who][k]
    x -= left
    y -= top
    j = int(t * 48000)
    q = voice[max(0, j - 640) : j + 1680]
    level = min(1, np.sqrt(np.mean(q**2)) * 4.5)
    if level > 0.04:
        w = round(13 + 4 * cos(t * 23) + 3 * level)
        h = round(2 + 8 * level)

        def oval(dy, width, height, color):
            cv.ellipse(
                a,
                (x, y + dy),
                (width, height),
                0,
                0,
                360,
                (*color, 255),
                -1,
                cv.LINE_AA,
            )

        oval(0, w, h, (37, 30, 68))
        if h > 5:
            oval(h // 2, w // 2, h // 4, (104, 100, 220))
            oval(-h // 2, int(w * 0.8), h // 4, (219, 244, 255))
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


def project(a, cx, vertical, t, motion, listener=False):
    dx, dy, angle, zoom = movement(motion, t)
    size = (865 if vertical else 735) if not listener else 626
    scale = size / a.shape[0] * zoom
    bottom = 1020 if vertical else 820
    M = cv.getRotationMatrix2D((a.shape[1] / 2, a.shape[0]), angle, scale)
    M[:, 2] += [cx + dx - a.shape[1] / 2, bottom + dy - a.shape[0]]
    return cv.warpAffine(a, M, (720, 1280) if vertical else (1280, 720))
