"""Render a public request. Only fixed media options and dialogue are accepted."""

import shutil
from pathlib import Path
from studio import build, parse, ROOT


def request(text):
    opts = dict(
        intro=False, ratio="9:16", hd=False, voice="piper", music="ấm áp", subs=True
    )
    lines = []
    for line in text.splitlines():
        cmd, _, value = line.partition(":")
        value = value.strip()
        cmd = cmd.strip().upper()
        if cmd == "KHUNG" and value in ["9:16", "16:9"]:
            opts["ratio"] = value
        elif cmd == "CHẤT LƯỢNG":
            opts["hd"] = value.lower() == "1080p"
        elif cmd == "NHẠC" and value.lower() in [
            "ấm áp",
            "buồn",
            "bí ẩn",
            "căng thẳng",
            "tắt",
        ]:
            opts["music"] = value.lower()
        elif cmd == "PHỤ ĐỀ":
            opts["subs"] = value.lower() != "tắt"
        elif not line.startswith("//"):
            lines.append(line)
    opts["script"] = "\n".join(lines)
    return opts


if __name__ == "__main__":
    opts = request((ROOT / "DIEN_THOAI.txt").read_text(encoding="utf-8-sig"))
    warnings = parse(opts["script"])[2]
    if warnings:
        raise ValueError(" / ".join(warnings))
    shutil.copyfile(build(opts, print), Path("PhimHay34.mp4"))
