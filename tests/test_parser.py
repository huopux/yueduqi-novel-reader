"""parser 层测试：编码探测与章节切分。覆盖 UTF-8 / UTF-8-BOM / GBK 三种编码。"""

import pytest

from reader import parser


SAMPLE = "序：写在前面\n\n第一章 风起\n正文一。\n\n第二章 云涌\n正文二。\n第叁章不算数\n第三章 回头\n正文三。"


class TestDecode:
    def test_utf8(self):
        assert parser.decode_bytes("你好，世界".encode("utf-8")) == "你好，世界"

    def test_utf8_bom(self):
        assert parser.decode_bytes("带bom的书".encode("utf-8-sig")) == "带bom的书"

    def test_gbk(self):
        assert parser.decode_bytes("简体中文書".encode("gbk")) == "简体中文書"

    def test_garbage_does_not_crash(self):
        # 无法严格解码的字节也不应抛异常
        assert isinstance(parser.decode_bytes(b"\xff\xfe\x00\x01abc"), str)


class TestSplitChapters:
    def test_basic_split(self):
        chapters = parser.split_chapters(SAMPLE)
        titles = [t for t, _ in chapters]
        assert titles == ["卷首", "第一章 风起", "第二章 云涌", "第三章 回头"]

    def test_chapter_contents(self):
        chapters = parser.split_chapters(SAMPLE)
        assert chapters[0] == ("卷首", "序：写在前面")
        assert "正文一。" in chapters[1][1]
        assert "第叁章不算数" in chapters[2][1]  # 「叁」不在数字范围内，属于上一章正文

    def test_no_preamble(self):
        chapters = parser.split_chapters("第一章 直接开始\n内容")
        assert chapters[0][0] == "第一章 直接开始"
        assert len(chapters) == 1

    def test_no_chapters_fallback(self):
        chapters = parser.split_chapters("一整本没有章节标题的书。")
        assert chapters == [("正文", "一整本没有章节标题的书。")]

    def test_fullwidth_digits(self):
        chapters = parser.split_chapters("第１２章 全角\n内容")
        assert chapters[0][0] == "第１２章 全角"

    def test_chinese_numerals(self):
        chapters = parser.split_chapters("第两百零三章 中式数字\n内容")
        assert chapters[0][0] == "第两百零三章 中式数字"


class TestParseTxt:
    def test_parse_file(self, tmp_path):
        p = tmp_path / "我的小说.txt"
        p.write_bytes("第一章 开头\n你好".encode("gbk"))
        title, chapters = parser.parse_txt(str(p))
        assert title == "我的小说"
        assert chapters == [("第一章 开头", "你好")]


# ---------- EPUB ----------

import zipfile


def _make_epub(path, title="测试EPUB", chapters=None):
    """造一个最小合法的 EPUB：container.xml + content.opf + 每章一个 xhtml。"""
    chapters = chapters if chapters is not None else [
        ("第一章 开始", "<p>第一段。</p><p>第二段。</p>"),
        ("第二章 继续", "<p>第二章内容。</p>"),
    ]
    manifest_items = "".join(
        f'<item id="ch{i}" href="text/ch{i}.xhtml" media-type="application/xhtml+xml"/>'
        for i in range(len(chapters))
    )
    spine_items = "".join(f'<itemref idref="ch{i}"/>' for i in range(len(chapters)))
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "META-INF/container.xml",
            '<?xml version="1.0"?>'
            '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
            '<rootfiles><rootfile full-path="OEBPS/content.opf" '
            'media-type="application/oebps-package+xml"/></rootfiles></container>',
        )
        z.writestr(
            "OEBPS/content.opf",
            '<?xml version="1.0"?>'
            '<package xmlns="http://www.idpf.org/2007/opf">'
            f'<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f"<dc:title>{title}</dc:title></metadata>"
            f"<manifest>{manifest_items}</manifest>"
            f"<spine>{spine_items}</spine></package>",
        )
        for i, (heading, body) in enumerate(chapters):
            z.writestr(
                f"OEBPS/text/ch{i}.xhtml",
                f"<html><head><title>{heading}</title></head>"
                f"<body><h1>{heading}</h1>{body}</body></html>",
            )


class TestParseEpub:
    def test_parse_basic(self, tmp_path):
        p = tmp_path / "书.epub"
        _make_epub(str(p))
        title, chapters = parser.parse_epub(str(p))
        assert title == "测试EPUB"
        assert [t for t, _ in chapters] == ["第一章 开始", "第二章 继续"]
        assert "第一段。" in chapters[0][1]
        assert "<p>" not in chapters[0][1]  # HTML 标签已被剥离

    def test_paragraphs_become_linebreaks(self, tmp_path):
        p = tmp_path / "书.epub"
        _make_epub(str(p))
        _, chapters = parser.parse_epub(str(p))
        assert "第一段。\n" in chapters[0][1]  # 两个 <p> 之间有换行

    def test_fallback_title_from_filename(self, tmp_path):
        p = tmp_path / "无名.epub"
        _make_epub(str(p), title="")
        title, _ = parser.parse_epub(str(p))
        assert title == "无名"

    def test_missing_heading_uses_seq(self, tmp_path):
        p = tmp_path / "无标题.epub"
        with zipfile.ZipFile(str(p), "w") as z:
            z.writestr(
                "META-INF/container.xml",
                '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                '<rootfiles><rootfile full-path="content.opf"/></rootfiles></container>',
            )
            z.writestr(
                "content.opf",
                '<package xmlns="http://www.idpf.org/2007/opf">'
                '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
                "<dc:title>无标题</dc:title></metadata>"
                '<manifest><item id="a" href="a.xhtml" '
                'media-type="application/xhtml+xml"/></manifest>'
                '<spine><itemref idref="a"/></spine></package>',
            )
            z.writestr("a.xhtml", "<html><body><p>只有正文没有标题</p></body></html>")
        _, chapters = parser.parse_epub(str(p))
        assert chapters[0][0] == "第 1 节"

    def test_empty_epub_raises(self, tmp_path):
        p = tmp_path / "空.epub"
        _make_epub(str(p), chapters=[])
        with pytest.raises(ValueError):
            parser.parse_epub(str(p))

    def test_parse_file_dispatch(self, tmp_path):
        epub = tmp_path / "书.epub"
        _make_epub(str(epub))
        assert parser.parse_file(str(epub))[0] == "测试EPUB"
        txt = tmp_path / "书.txt"
        txt.write_bytes("第一章 好\n内容".encode("utf-8"))
        assert parser.parse_file(str(txt))[1][0][0] == "第一章 好"
