import unittest
from studio import parse, captions


class Test(unittest.TestCase):
    def test_multiline(self):
        title, beats, warn = parse(
            "TÊN: B7\nCẢNH: sân bay\nNam [kéo vali]\nNam (vẫy tay):\nXin chào!\nNam (bối rối): Ủa?\nNam (cười): Vui quá."
        )
        self.assertEqual(title, "B7")
        self.assertEqual([b[0] for b in beats], [-1, 1, 8, 6])
        self.assertFalse(warn)

    def test_unsupported(self):
        self.assertEqual(len(parse("CẢNH: Sao Hỏa\nLan: Con ơi!")[2]), 2)

    def test_long(self):
        text = "Tôi đang học tiếng Trung ở Đài Loan. " * 1300
        beats = parse(text)[1]
        self.assertEqual(len(beats), 1300)
        self.assertEqual(" ".join(b[1] for b in beats), text.strip())

    def test_catalog(self):
        from story import actors, poses, motions, scenes
        from stage import portrait, background

        for n, name in enumerate(scenes):
            self.assertEqual(parse(f"CẢNH: {name}\nNam: Vâng")[1][0][3], n)
            if n:
                self.assertEqual(background(n).shape, (941, 1672, 3))
        for i, a in enumerate(actors):
            for j, b in enumerate(poses):
                self.assertEqual(portrait(i, j, 0, None).shape, (418, 418, 4))
                for k, c in enumerate(motions):
                    row = parse(f"{a} ({b}, {c}): Xin chào")[1][0]
                    self.assertEqual((row[2], row[0], row[4]), (i, j, k))

    def test_mobile(self):
        from cloud import request, ROOT

        opts = request((ROOT / "DIEN_THOAI.txt").read_text(encoding="utf8"))
        self.assertFalse(parse(opts["script"])[2])
        self.assertEqual(request("KHUNG: 16:9")["ratio"], "16:9")

    def test_empty(self):
        with self.assertRaises(ValueError):
            parse("Nam [kéo vali]")

    def test_subs(self):
        for v in [True, False]:
            for _, imgs in captions(
                "Mình muốn kể cho các bạn nghe chuyện một ngày đầu tiên ở sân bay tại Đài Loan",
                v,
            ):
                self.assertLessEqual(len(imgs), 2)
                self.assertTrue(all(im.shape[1] <= (720 if v else 1280) for im in imgs))


if __name__ == "__main__":
    unittest.main()
