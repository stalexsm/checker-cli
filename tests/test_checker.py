"""Тесты проверки локальных и внешних ссылок."""

from pathlib import Path
from unittest.mock import MagicMock

import requests
from src.checker import check_external, check_local
from src.scanner import Link, LinkKind


def _write(path: Path, content: str = "текст") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _local_link(md_file: Path, url: str) -> Link:
    return Link(file=md_file, text="ссылка", url=url, kind=LinkKind.LOCAL, line=1)


def _external_link(url: str) -> Link:
    return Link(file=Path("README.md"), text="внешняя", url=url, kind=LinkKind.EXTERNAL, line=1)


class _FakeResponse:
    def __init__(self, status_code: int, reason: str = "") -> None:
        self.status_code = status_code
        self.reason = reason


def _session(responses=None, side_effect=None) -> MagicMock:
    session = MagicMock(spec=requests.Session)
    if side_effect is not None:
        session.request.side_effect = side_effect
    else:
        session.request.side_effect = responses
    return session


class TestCheckLocal:
    def test_existing_relative_path(self, tmp_path: Path) -> None:
        md = _write(tmp_path / "README.md")
        _write(tmp_path / "docs" / "guide.md")
        assert check_local(_local_link(md, "docs/guide.md")).ok

    def test_missing_relative_path(self, tmp_path: Path) -> None:
        md = _write(tmp_path / "README.md")
        result = check_local(_local_link(md, "docs/missing.md"))
        assert not result.ok
        assert result.status == "Файл не найден"

    def test_parent_directory_path(self, tmp_path: Path) -> None:
        md = _write(tmp_path / "docs" / "guide.md")
        _write(tmp_path / "README.md")
        assert check_local(_local_link(md, "../README.md")).ok

    def test_fragment_is_stripped(self, tmp_path: Path) -> None:
        md = _write(tmp_path / "README.md")
        _write(tmp_path / "guide.md")
        assert check_local(_local_link(md, "./guide.md#section")).ok

    def test_percent_decoding(self, tmp_path: Path) -> None:
        md = _write(tmp_path / "README.md")
        _write(tmp_path / "my file.md")
        assert check_local(_local_link(md, "my%20file.md")).ok

    def test_file_scheme(self, tmp_path: Path) -> None:
        md = _write(tmp_path / "README.md")
        target = _write(tmp_path / "docs" / "guide.md")
        assert check_local(_local_link(md, f"file://{target}")).ok


class TestCheckExternal:
    def test_head_ok(self) -> None:
        session = _session(responses=[_FakeResponse(200, "OK")])
        result = check_external(_external_link("https://ok.example"), timeout=5.0, session=session)
        assert result.ok
        assert result.status == "200 OK"
        session.request.assert_called_once_with(
            "HEAD", "https://ok.example", timeout=5.0, allow_redirects=True
        )

    def test_head_404_fallback_to_get_ok(self) -> None:
        session = _session(responses=[_FakeResponse(404, "Not Found"), _FakeResponse(200, "OK")])
        result = check_external(_external_link("https://x.example"), timeout=5.0, session=session)
        assert result.ok
        assert session.request.call_count == 2

    def test_dead_link_404(self) -> None:
        session = _session(
            responses=[_FakeResponse(404, "Not Found"), _FakeResponse(404, "Not Found")]
        )
        result = check_external(_external_link("https://x.example"), timeout=5.0, session=session)
        assert not result.ok
        assert result.status == "404 Not Found"
        assert not result.is_timeout

    def test_dead_link_500(self) -> None:
        session = _session(
            responses=[
                _FakeResponse(500, "Internal Server Error"),
                _FakeResponse(500, "Internal Server Error"),
            ]
        )
        result = check_external(_external_link("https://x.example"), timeout=5.0, session=session)
        assert not result.ok
        assert result.status == "500 Internal Server Error"

    def test_timeout(self) -> None:
        session = _session(side_effect=requests.exceptions.Timeout)
        result = check_external(
            _external_link("https://slow.example"), timeout=1.0, session=session
        )
        assert not result.ok
        assert result.is_timeout
        assert result.status == "Таймаут соединения"

    def test_connection_error(self) -> None:
        session = _session(side_effect=requests.exceptions.ConnectionError)
        result = check_external(
            _external_link("https://dead.example"), timeout=1.0, session=session
        )
        assert not result.ok
        assert result.status == "Ошибка соединения"
