"""TXT 解析：编码探测 + 章节切分。

编码策略：依次尝试 utf-8-sig（带 BOM 的 UTF-8）、utf-8、gb18030。
gb18030 是 GBK 的超集且能表示任意码位，作为兜底几乎可以解所有中文 TXT，
因此不需要引入 chardet 之类的第三方库，结果也是确定性的，方便测试。
"""

import os
import re

ENCODINGS = ("utf-8-sig", "utf-8", "gb18030")

# 章节标题行：第X章 / 第12章 / 第１２章（全角数字）/ 第两百章 等
_CHAPTER_RE = re.compile(
    r"^\s*(第[0-9０-９零〇一二三四五六七八九十百千两]+章[^\n]*)[ \t]*$",
    re.MULTILINE,
)


def decode_bytes(raw: bytes) -> str:
    """按候选编码顺序解码字节，全部失败则用 gb18030 容错替换。"""
    for enc in ENCODINGS:
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("gb18030", errors="replace")


def split_chapters(text: str):
    """把整本小说文本切成 [(章节标题, 章节正文), ...]。

    找不到任何章节标题时，整本作为单一「正文」章节（兜底）。
    第一个章节标题之前若有内容（书名、简介等），保留为「卷首」章节。
    """
    matches = list(_CHAPTER_RE.finditer(text))
    if not matches:
        return [("正文", text.strip())]

    chapters = []
    preamble = text[: matches[0].start()].strip()
    if preamble:
        chapters.append(("卷首", preamble))

    for i, m in enumerate(matches):
        title = m.group(1).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        chapters.append((title, text[start:end].strip()))

    return chapters


def parse_txt(path):
    """解析 TXT 文件，返回 (书名, [(章节标题, 正文), ...])。书名取文件名（不含扩展名）。"""
    with open(path, "rb") as f:
        raw = f.read()
    text = decode_bytes(raw)
    title = os.path.splitext(os.path.basename(path))[0]
    return title, split_chapters(text)
