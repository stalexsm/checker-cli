"""Тесты CLI: точка входа, коды выхода, сквозной сценарий без сети."""

from pathlib import Path

from src.cli import main


def test_missing_workdir_exits_with_1(capsys) -> None:
    assert main([]) == 1
    assert "--workdir" in capsys.readouterr().err


def test_nonexistent_workdir_exits_with_1(capsys) -> None:
    assert main(["--workdir", "/nonexistent/path/xyz"]) == 1
    assert "директория не найдена" in capsys.readouterr().err


def test_all_links_ok(tmp_path: Path, capsys) -> None:
    (tmp_path / "guide.md").write_text("# Гайд\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("[гайд](./guide.md) и [якорь](#раздел)\n", encoding="utf-8")
    assert main(["--workdir", str(tmp_path)]) == 0
    assert "Ошибок" in capsys.readouterr().out


def test_broken_local_link_exits_with_1(tmp_path: Path, capsys) -> None:
    (tmp_path / "README.md").write_text("[потерянный](./missing.md)\n", encoding="utf-8")
    assert main(["--workdir", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "Файл не найден" in out
    assert "missing.md" in out


def test_timeout_argument_accepted(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("без ссылок\n", encoding="utf-8")
    assert main(["--workdir", str(tmp_path), "--timeout", "5"]) == 0
