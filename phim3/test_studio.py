import unittest
from studio import parse, captions


class Test(unittest.TestCase):
    def test_multiline(self):
        title, beats, warn = parse(
            "TÊN: B7\nCẢNH: sân bay\nNam [kéo vali]\nNam (vẫy tay):\nXin chào!\nNam (bối rối): Ủa?\nNam (cười): Vui quá."
        )
        self.assertEqual(title, "B7")
        self.assertEqual([b[0] for b in beats], [-1, 0, 2, 3])
        self.assertFalse(warn)

    def test_unsupported(self):
        self.assertEqual(len(parse("CẢNH: Quán ăn\nMẹ: Con ơi!")[2]), 2)

    def test_long(self):
        text = "Tôi đang học tiếng Trung ở Đài Loan. " * 1300
        beats = parse(text)[1]
        self.assertEqual(len(beats), 1300)
        self.assertEqual(" ".join(t for k, t in beats), text.strip())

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
