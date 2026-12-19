"""Kiểm thử bản 4.1: gói nhân vật, đạo diễn góc máy, tiến trình giọng, thêm nhân vật."""

import base64, os, shutil, tempfile, unittest
from pathlib import Path

import cv2 as c
import numpy as np

import kho
import studio
from story import parse
from dao_dien import plan


class Director(unittest.TestCase):
    def test_shots(self):
        _, beats, _ = parse(
            "CẢNH: Bếp nhà\nMẹ: Con ăn chưa?\nBố: Ăn rồi.\nMẹ (ngạc nhiên): Thật à?\n"
            "Bố: Thật. Thật mà. Thật đấy. Thật luôn.\n"
            "CẢNH: Ký túc xá\nNam: Một mình con.\nNam (toàn cảnh): Vẫn một mình."
        )
        shots = plan(beats)
        self.assertEqual(shots[0], ("toan", 1))  # mở cảnh hội thoại: hai người
        self.assertEqual(shots[2][0], "can")  # cảm xúc mạnh: cận
        self.assertIn("can", [s for s, _ in shots[3:7]])  # nói lâu: đổi sang cận
        self.assertEqual(shots[7], ("trung", None))  # cảnh một người: không toàn
        self.assertEqual(shots[8][0], "trung")  # ép toàn nhưng không có ai: trung

    def test_hint(self):
        _, beats, _ = parse("CẢNH: Bếp nhà\nMẹ: A.\nBố (cận cảnh, cười): B.")
        self.assertEqual(beats[1][6], "can")
        self.assertEqual(beats[1][0], 6)
        self.assertEqual(plan(beats)[1][0], "can")


class Worker(unittest.TestCase):
    def test_crash_is_reported(self):
        v = studio.Voices()
        out = Path(tempfile.mkdtemp()) / "a.wav"
        with self.assertRaises(RuntimeError) as e:
            v.say("sap", "xin chào", "", 1, out)
        self.assertIn("tắt đột ngột", str(e.exception))
        v.say("thu", "xin chào bạn", "", 1, out)  # tự khởi động lại
        self.assertTrue(out.stat().st_size > 1000)
        with self.assertRaises(RuntimeError):
            v.say("khong_co", "a", "", 1, out)


class Characters(unittest.TestCase):
    def setUp(self):
        self.addCleanup(kho.reload)
        self.addCleanup(lambda: shutil.rmtree(kho.USER, ignore_errors=True) or kho.USER.mkdir(parents=True, exist_ok=True))

    def test_add_and_use(self):
        img = np.full((900, 900, 3), 255, np.uint8)
        for r in range(3):
            for col in range(3):
                cx, cy = col * 300 + 150, r * 300 + 160
                c.circle(img, (cx, cy), 80, (120, 170, 230), -1)
                c.rectangle(img, (cx - 110, cy + 70), (cx + 110, 299 + r * 300), (60, 90, 40), -1)
        png = base64.b64encode(c.imencode(".png", img)[1].tobytes()).decode()
        mouth = [[0.5, 0.65]] * 9
        studio.add_character(
            dict(ten="Bà", giong=0, anh="data:image/png;base64," + png, mieng=mouth, mat=[[0.4, 0.45], [0.6, 0.45]])
        )
        self.assertIn("Bà", kho.actors)
        who = kho.actors.index("Bà")
        sheet = c.imread(kho.nhan_vat[who]["duong_dan"], -1)
        self.assertEqual(sheet.shape, (1254, 1254, 4))
        self.assertEqual(sheet[5, 5, 3], 0)  # nền trắng đã xóa
        self.assertEqual(sheet[209, 209, 3], 255)  # mặt giữ nguyên
        _, beats, warn = parse("CẢNH: Sân nhà\nBà (cười): Cháu về rồi à?\nNam: Dạ.")
        self.assertFalse(warn)
        self.assertEqual(beats[0][2], who)
        with self.assertRaises(ValueError):
            studio.add_character(dict(ten="Mẹ", giong=0, anh=png, mieng=mouth, mat=mouth[:2]))
        kho.delete_user("Bà")
        self.assertNotIn("Bà", kho.actors)
        with self.assertRaises(ValueError):
            kho.delete_user("Mẹ")


class Render(unittest.TestCase):
    def test_all_shots_both_ratios(self):
        script = (
            "TÊN: Thử góc máy\nCẢNH: Bếp nhà\nMẹ (cười): Con ăn cơm chưa?\n"
            "Bố (chỉ tay): Ăn đi con.\nMẹ (lo lắng): Ở bên ấy lạnh không?"
        )
        for ratio in ["9:16", "16:9"]:
            opts = dict(script=script, voice="thu", ratio=ratio, hd=False, music="tắt",
                        intro=True, subs=True, kenh="KÊNH THỬ")
            video = studio.build(opts, lambda *a: None)
            self.assertTrue(video.stat().st_size > 10000)


class Web(unittest.TestCase):
    def test_job(self):
        import json, chay_web

        d = Path(tempfile.mkdtemp())
        (d / "job.json").write_text(json.dumps({
            "script": "TÊN: Thử web\nCẢNH: Bếp nhà\nMẹ: Con ăn chưa?\nBố: Ăn rồi.",
            "khung": "ca_hai", "hd": False, "music": "tắt", "giong": {"Mẹ": "Mai Anh"},
        }), encoding="utf-8")
        os.environ["FAKE_TTS"] = "1"
        self.addCleanup(os.environ.pop, "FAKE_TTS")
        self.assertEqual(chay_web.main(d / "job.json", d / "out"), 0)
        info = json.loads((d / "out" / "info.json").read_text(encoding="utf-8"))
        self.assertTrue(info["ok"])
        self.assertEqual(info["file_ngang"], "thu_web_ngang_16x9.mp4")
        self.assertTrue((d / "out" / "video_ngang.mp4").exists())


if __name__ == "__main__":
    unittest.main()
