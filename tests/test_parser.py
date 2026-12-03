"""parser 层测试：编码探测与章节切分。覆盖 UTF-8 / UTF-8-BOM / GBK 三种编码。"""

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
