"""Тесты обхода директорий и парсинга Markdown-ссылок."""

from pathlib import Path

from src.scanner import LinkKind, classify_url, extract_links, find_markdown_files


def _write(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


class TestFindMarkdownFiles:
    def test_finds_md_recursively(self, tmp_path: Path) -> None:
        _write(tmp_path / "README.md", "# hi")
        _write(tmp_path / "docs" / "guide.md", "# hi")
        _write(tmp_path / "a" / "b" / "deep.md", "# hi")
        files = find_markdown_files(tmp_path)
        assert sorted(f.name for f in files) == ["README.md", "deep.md", "guide.md"]

    def test_ignores_non_md_files(self, tmp_path: Path) -> None:
        _write(tmp_path / "notes.txt", "текст")
        assert find_markdown_files(tmp_path) == []

    def test_skips_service_directories(self, tmp_path: Path) -> None:
        _write(tmp_path / ".git" / "x.md", "x")
        _write(tmp_path / ".venv" / "y.md", "x")
        _write(tmp_path / "node_modules" / "z.md", "x")
        _write(tmp_path / "README.md", "x")
        assert find_markdown_files(tmp_path) == [tmp_path / "README.md"]


class TestClassifyUrl:
    def test_external(self) -> None:
        assert classify_url("https://example.com") is LinkKind.EXTERNAL
        assert classify_url("http://example.com/page") is LinkKind.EXTERNAL

    def test_local(self) -> None:
        assert classify_url("docs/guide.md") is LinkKind.LOCAL
        assert classify_url("./guide.md") is LinkKind.LOCAL
        assert classify_url("../guide.md") is LinkKind.LOCAL
        assert classify_url("/absolute/path.md") is LinkKind.LOCAL
        assert classify_url("file:///absolute/path.md") is LinkKind.LOCAL

    def test_ignored(self) -> None:
        assert classify_url("#section") is None
        assert classify_url("mailto:user@example.com") is None
        assert classify_url("ftp://example.com/file") is None


class TestExtractLinks:
    def test_extracts_links_with_line_numbers(self, tmp_path: Path) -> None:
        md = _write(
            tmp_path / "README.md",
            "# Заголовок\n\n[Google](https://google.com) и [гайд](docs/guide.md)\n"
            "[якорь](#top) не считается\n",
        )
        links = extract_links(md)
        assert [(link.text, link.url, link.kind, link.line) for link in links] == [
            ("Google", "https://google.com", LinkKind.EXTERNAL, 3),
            ("гайд", "docs/guide.md", LinkKind.LOCAL, 3),
        ]

    def test_link_with_title(self, tmp_path: Path) -> None:
        md = _write(tmp_path / "a.md", '[дока](docs/x.md "Заголовок")')
        (links,) = extract_links(md)
        assert links.url == "docs/x.md"

    def test_file_scheme_and_multiple_per_line(self, tmp_path: Path) -> None:
        md = _write(tmp_path / "b.md", "[один](file:///tmp/one.md) [два](./two.md)")
        links = extract_links(md)
        assert [link.url for link in links] == ["file:///tmp/one.md", "./two.md"]
        assert all(link.kind is LinkKind.LOCAL for link in links)

    def test_no_links(self, tmp_path: Path) -> None:
        md = _write(tmp_path / "c.md", "Простой текст без ссылок.")
        assert extract_links(md) == []
