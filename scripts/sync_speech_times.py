"""按字数回填答辩讲稿的每页时长、时间分配表与总时长（240 字/分，另加 20 秒视频）。"""

from __future__ import annotations

import re
from pathlib import Path

MD = Path(__file__).resolve().parents[1] / "docs" / "答辩" / "答辩演讲稿-7分钟.md"
VIDEO_SEC = 20
CPS = 4  # 240 字/分


def count_chars(body: str) -> int:
    text = re.sub(r"[*`>#\-\s]", "", body)
    return len(text)


def mmss(sec: int) -> str:
    return f"{sec // 60} 分 {sec % 60:02d} 秒"


def main() -> None:
    s = MD.read_text(encoding="utf-8")
    lines = s.splitlines()

    # 切分逐页段
    idx = [i for i, l in enumerate(lines) if l.startswith("### P")]
    idx.append(next(i for i, l in enumerate(lines) if l.startswith("## 上台提示")))
    secs: dict[int, int] = {}
    total_chars = 0
    for a, b in zip(idx[:-1], idx[1:]):
        m = re.match(r"### P(\d+) (.+?)(?:（(.*?)）)?$", lines[a])
        page = int(m.group(1))
        name, desc = m.group(2), m.group(3)
        body = "\n".join(lines[a + 1:b])
        n = count_chars(body)
        total_chars += n
        sec = max(5, round(n / CPS))
        secs[page] = sec
        desc_new = re.sub(r"\d+ s$", f"{sec} s", desc) if desc else desc
        lines[a] = f"### P{page} {name}（{desc_new}）" if desc_new else f"### P{page} {name}"

    s = "\n".join(lines) + "\n"

    # 时间分配表
    def fix_row(m: re.Match) -> str:
        page = int(m.group(1))
        return f"| {page} | {m.group(2).strip()} | {secs[page]} s |"

    s = re.sub(r"(?m)^\| (\d+) \| ([^|]+) \| \d+ s \|", fix_row, s)

    speech = sum(secs.values())
    total = speech + VIDEO_SEC

    # 说明段
    s = re.sub(r"口语稿约 \d+ 字，按每分钟约 240 字计约 \d+ 分 \d+ 秒，另加第 \d+ 页约 20 秒演示视频。",
               f"口语稿约 {total_chars} 字，按每分钟约 240 字计约 {mmss(speech)}，另加第 11 页约 20 秒演示视频。", s)
    # 上台提示
    s = re.sub(r"本版约 \d+ 分 \d+ 秒（加 20 秒视频约 \d+ 分 \d+ 秒）。",
               f"本版约 {mmss(speech)}（加 20 秒视频约 {mmss(total)}）。", s)

    MD.write_text(s, encoding="utf-8")
    print("chars:", total_chars, "speech:", mmss(speech), "total:", mmss(total))
    for k in sorted(secs):
        print(f"  P{k}: {secs[k]} s")


if __name__ == "__main__":
    main()
