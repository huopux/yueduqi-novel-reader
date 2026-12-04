"""Web 端 API 测试：导入（上传）→ 列表 → 目录 → 正文 → 进度 → 删除。

用 FastAPI TestClient，不需要真的启动服务器。
"""

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from reader.web.server import create_app

CONTENT = "序\n\n第一章 起\n内容一\n第二章 承\n内容二"


@pytest.fixture()
def client(tmp_path):
    app = create_app(str(tmp_path / "web.db"))
    return TestClient(app)


@pytest.fixture()
def book_id(client):
    res = client.post(
        "/api/books",
        files={"file": ("测试小说.txt", CONTENT.encode("utf-8"), "text/plain")},
    )
    assert res.status_code == 201
    return res.json()["id"]


class TestImport:
    def test_import_utf8(self, client, book_id):
        assert book_id >= 1

    def test_import_gbk_no_garbled(self, client):
        res = client.post(
            "/api/books",
            files={"file": ("旧书.txt", "第一章 老\n简体内容".encode("gbk"), "text/plain")},
        )
        assert res.status_code == 201
        bid = res.json()["id"]
        ch = client.get(f"/api/books/{bid}/chapters/0").json()
        assert "简体内容" in ch["content"]

    def test_import_empty_rejected(self, client):
        res = client.post("/api/books", files={"file": ("空.txt", b"", "text/plain")})
        assert res.status_code == 400

    def test_import_mojibake_filename_fixed(self, client):
        # 浏览器上传中文名时，multipart 头按 latin-1 解码会乱码，服务端应还原
        mojibake = "示例小说.txt".encode("utf-8").decode("latin-1")
        res = client.post(
            "/api/books",
            files={"file": (mojibake, CONTENT.encode("utf-8"), "text/plain")},
        )
        assert res.status_code == 201
        assert res.json()["title"] == "示例小说"


class TestBooks:
    def test_list_with_percent(self, client, book_id):
        client.put(f"/api/books/{book_id}/progress", json={"chapter_seq": 1})
        books = client.get("/api/books").json()
        assert len(books) == 1
        assert books[0]["title"] == "测试小说"
        assert books[0]["percent"] == 67  # 共 3 章（含卷首），读到第 2 章 → 2/3

    def test_chapter_toc_and_content(self, client, book_id):
        toc = client.get(f"/api/books/{book_id}/chapters").json()
        assert [c["title"] for c in toc] == ["卷首", "第一章 起", "第二章 承"]
        ch = client.get(f"/api/books/{book_id}/chapters/1").json()
        assert ch["content"] == "内容一"

    def test_missing_chapter_404(self, client, book_id):
        assert client.get(f"/api/books/{book_id}/chapters/99").status_code == 404

    def test_missing_book_404(self, client):
        assert client.get("/api/books/999/chapters").status_code == 404

    def test_delete_book(self, client, book_id):
        assert client.delete(f"/api/books/{book_id}").status_code == 200
        assert client.get("/api/books").json() == []
        assert client.get(f"/api/books/{book_id}/chapters").status_code == 404


class TestProgress:
    def test_no_progress_404(self, client, book_id):
        assert client.get(f"/api/books/{book_id}/progress").status_code == 404

    def test_save_and_read_back(self, client, book_id):
        client.put(
            f"/api/books/{book_id}/progress",
            json={"chapter_seq": 2, "scroll_pos": 300},
        )
        p = client.get(f"/api/books/{book_id}/progress").json()
        assert p["chapter_seq"] == 2
        assert p["scroll_pos"] == 300


class TestPage:
    def test_index_served(self, client):
        res = client.get("/")
        assert res.status_code == 200
        assert "建伟小说阅读器" in res.text

    def test_index_has_night_mode(self, client):
        html = client.get("/").text
        assert "body.night" in html
        assert "reader.theme" in html


class TestEpubImport:
    def test_upload_epub(self, client, tmp_path):
        from test_parser import _make_epub

        epub_path = tmp_path / "上传.epub"
        _make_epub(str(epub_path), title="上传的EPUB")
        res = client.post(
            "/api/books",
            files={"file": ("上传.epub", epub_path.read_bytes(),
                            "application/epub+zip")},
        )
        assert res.status_code == 201
        data = res.json()
        assert data["title"] == "上传的EPUB"
        assert data["chapter_count"] == 2
        ch = client.get(f"/api/books/{data['id']}/chapters/0").json()
        assert "第一段。" in ch["content"]
