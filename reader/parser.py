"""TXT 解析：编码探测 + 章节切分。

编码策略：依次尝试 utf-8-sig（带 BOM 的 UTF-8）、utf-8、gb18030。
gb18030 是 GBK 的超集且能表示任意码位，作为兜底几乎可以解所有中文 TXT，
因此不需要引入 chardet 之类的第三方库，结果也是确定性的，方便测试。
"""

import os
import posixpath
import re
import zipfile
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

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


# ---------- EPUB ----------

# EPUB 本质是一个 zip 包：
#   META-INF/container.xml  → 指向 content.opf（书的索引）
#   content.opf             → manifest（所有文件清单）+ spine（阅读顺序）+ 书名等元数据
#   每章是一个 xhtml 文件
_NS_CONTAINER = {"c": "urn:oasis:names:tc:opendocument:xmlns:container"}
_NS_OPF = {"opf": "http://www.idpf.org/2007/opf", "dc": "http://purl.org/dc/elements/1.1/"}


class _ChapterHTML(HTMLParser):
    """从一章的 HTML 中提取纯文本，并记住遇到的第一个标题（h1-h3）。"""

    BLOCK_TAGS = {"p", "div", "br", "li", "section", "tr",
                  "h1", "h2", "h3", "h4", "h5", "h6"}
    HEADING_TAGS = {"h1", "h2", "h3"}

    def __init__(self):
        super().__init__()
        self.parts = []
        self._skip = 0          # 在 script/style 内部时 > 0
        self._in_heading = False
        self.heading = None

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        if tag in self.BLOCK_TAGS:
            self.parts.append("\n")
        if tag in self.HEADING_TAGS:
            self._in_heading = True

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        if tag in self.BLOCK_TAGS:
            self.parts.append("\n")
        if tag in self.HEADING_TAGS:
            self._in_heading = False

    def handle_data(self, data):
        if self._skip:
            return
        self.parts.append(data)
        if self._in_heading and self.heading is None and data.strip():
            self.heading = data.strip()

    def text(self):
        text = "".join(self.parts)
        text = re.sub(r"[ \t　]+", " ", text)   # 压缩行内空白
        text = re.sub(r"\n\s*\n+", "\n\n", text)  # 压缩空行
        return text.strip()


def parse_epub(path):
    """解析 EPUB 文件，返回 (书名, [(章节标题, 正文), ...])。"""
    with zipfile.ZipFile(path) as z:
        container = ET.fromstring(z.read("META-INF/container.xml"))
        rootfile = container.find(".//c:rootfile", _NS_CONTAINER)
        if rootfile is None:
            raise ValueError("EPUB 结构不完整：container.xml 里没有 rootfile")
        opf_path = rootfile.get("full-path")
        if not opf_path:
            raise ValueError("EPUB 结构不完整：rootfile 缺少 full-path")
        base = posixpath.dirname(opf_path)

        opf = ET.fromstring(z.read(opf_path))
        fallback = (os.path.splitext(os.path.basename(path))[0]
                    if isinstance(path, (str, os.PathLike)) else "")
        title = opf.findtext(".//dc:title", namespaces=_NS_OPF) or fallback

        manifest = {
            item.get("id"): item.get("href")
            for item in opf.findall(".//opf:manifest/opf:item", _NS_OPF)
        }
        spine = [ir.get("idref")
                 for ir in opf.findall(".//opf:spine/opf:itemref", _NS_OPF)]

        chapters = []
        for idref in spine:
            href = manifest.get(idref)
            if not href:
                continue
            full = posixpath.normpath(posixpath.join(base, href)) if base else href
            if full not in z.namelist():
                continue
            html = z.read(full).decode("utf-8", errors="replace")
            extractor = _ChapterHTML()
            extractor.feed(html)
            text = extractor.text()
            if text:
                chapters.append(
                    (extractor.heading or f"第 {len(chapters) + 1} 节", text)
                )

    if not chapters:
        raise ValueError("EPUB 中没有可读取的正文内容")
    return title, chapters


def parse_file(path):
    """按扩展名自动选择解析器（.epub / 其余按 TXT 处理）。"""
    if os.path.splitext(path)[1].lower() == ".epub":
        return parse_epub(path)
    return parse_txt(path)


def parse_bytes(filename, raw):
    """网页上传场景：只有字节内容和文件名，按扩展名选择解析器。"""
    import io

    stem = os.path.splitext(os.path.basename(filename))[0]
    if filename.lower().endswith(".epub"):
        title, chapters = parse_epub(io.BytesIO(raw))
        return (title or stem), chapters
    return stem, split_chapters(decode_bytes(raw))
