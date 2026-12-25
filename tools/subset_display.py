#!/usr/bin/env python3
"""Maintainers only. Build the offline display face from Smiley Sans Oblique 2.0.1.

Run with fonttools, brotli and jieba installed. Does not read any user metrics.
Usage: python3 tools/subset_display.py ~/Library/Fonts/SmileySans-Oblique.ttf
"""

from collections import Counter
from importlib.util import find_spec
from pathlib import Path
import sys

from fontTools import subset
from fontTools.ttLib import TTFont

SKILL = Path(__file__).resolve().parents[1] / "skills" / "ai-wrapped"


def display_characters():
    # Frequency selection retains more common simplified characters at a given
    # byte budget than a prefix of a character set sorted by pinyin.
    chars = set()
    spec = find_spec("jieba")
    if spec and spec.origin:
        weights = Counter()
        dictionary = Path(spec.origin).with_name("dict.txt")
        for entry in dictionary.read_text(encoding="utf-8").splitlines():
            word, count, *_ = entry.split()
            for char in word:
                if "\u4e00" <= char <= "\u9fff":
                    weights[char] += int(count)
        chars.update(ch for ch, _ in weights.most_common(3100))
    else:
        # Preserve every existing glyph when rebuilding without jieba installed.
        existing = SKILL / "assets" / "fonts" / "wrapped-display.woff2"
        if existing.is_file():
            old_font = TTFont(existing)
            chars.update(chr(cp) for cp in old_font.getBestCmap())
            old_font.close()
    for rel in (
        "scripts/render_wrapped.py",
        "scripts/collect_chats.py",
        "assets/chronicle-2026.json",
        "assets/report.css",
        "assets/report.js",
        "references/editorial-guide.md",
    ):
        p = SKILL / rel
        if p.is_file():
            chars.update(p.read_text(encoding="utf-8"))
    chars.update(
        "解锁渲染剪辑昵称虾搭档闪烁口头禅启幕迭代焕新巨幕返航星舰启航轨迹"
        "折叠屏跨模创意爆发交互网页硬核齐飞登场播客忒撼氚蹬鲸帧馏€™≈≠∞"
    )
    points = set(map(ord, chars))
    for start, end in ((32, 256), (0x2000, 0x2070), (0x2190, 0x219A), (0x3000, 0x3040), (0xFF01, 0xFF60)):
        points.update(range(start, end))
    return points


def build(source):
    font = TTFont(source, recalcTimestamp=False)
    options = subset.Options()
    options.hinting = False
    options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 8, 9, 13, 14]
    options.drop_tables += ["vhea", "vmtx", "GSUB", "GPOS", "GDEF"]
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(unicodes=display_characters() & set(font.getBestCmap()))
    subsetter.subset(font)
    # The OFL reserves the upstream names. Use a different family and PS name.
    names = {1: "Wrapped Display", 2: "Regular", 3: "2.001;WRAP;WrappedDisplay-Regular",
             4: "Wrapped Display Regular", 6: "WrappedDisplay-Regular"}
    for key, name in names.items():
        font["name"].setName(name, key, 3, 1, 1033)
    font.flavor = "woff2"
    out_woff2 = SKILL / "assets" / "fonts" / "wrapped-display.woff2"
    font.save(out_woff2)
    chars_out = SKILL / "assets" / "fonts" / "wrapped-display.chars.txt"
    chars_out.write_text("".join(sorted(chr(cp) for cp in font.getBestCmap())), encoding="utf-8")


if __name__ == "__main__":
    build(sys.argv[1])
