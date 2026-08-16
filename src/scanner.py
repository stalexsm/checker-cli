"""Рекурсивный обход директорий и парсинг Markdown-файлов."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path

# Служебные директории, которые нет смысла сканировать.
SKIPPED_DIRS = frozenset(
    {".git", ".venv", "node_modules", "__pycache__", ".mypy_cache", ".ruff_cache", ".pytest_cache"}
)

# Markdown-ссылка: [текст](url) или [текст](url "необязательный заголовок")
MD_LINK_RE = re.compile(r"\[([^\[\]]*)\]\(\s*([^)\s]+)(?:\s+\"[^\"]*\")?\s*\)")


class LinkKind(Enum):
    """Тип проверяемой ссылки."""

    LOCAL = auto()
    EXTERNAL = auto()


@dataclass(frozen=True)
class Link:
    """Ссылка, извлечённая из Markdown-файла."""

    file: Path
    text: str
    url: str
    kind: LinkKind
    line: int


def find_markdown_files(workdir: Path) -> list[Path]:
    """Рекурсивно находит все .md-файлы, пропуская служебные директории."""
    files: list[Path] = []
    for path in workdir.rglob("*.md"):
        if any(part in SKIPPED_DIRS for part in path.relative_to(workdir).parts):
            continue
        if path.is_file():
            files.append(path)
    files.sort()
    return files


def classify_url(url: str) -> LinkKind | None:
    """Определяет тип ссылки.

    Локальные ссылки начинаются с ``/``, ``./``, ``../``, ``file://`` либо не имеют схемы.
    Внешние — ``http://`` или ``https://``. Якоря (``#...``) и служебные схемы
    (``mailto:``, ``tel:`` и т.п.) не проверяются — возвращается ``None``.
    """
    if url.startswith("#"):
        return None
    if url.startswith(("http://", "https://")):
        return LinkKind.EXTERNAL
    if url.startswith("file://"):
        return LinkKind.LOCAL
    if url.startswith(("mailto:", "tel:")):
        return None
    if "://" in url:  # прочие схемы (ftp:// и т.п.) не проверяем
        return None
    return LinkKind.LOCAL


def extract_links(md_file: Path) -> list[Link]:
    """Извлекает все проверяемые ссылки из Markdown-файла."""
    links: list[Link] = []
    content = md_file.read_text(encoding="utf-8", errors="replace")
    for line_no, line in enumerate(content.splitlines(), start=1):
        for match in MD_LINK_RE.finditer(line):
            text, url = match.group(1), match.group(2)
            kind = classify_url(url)
            if kind is not None:
                links.append(Link(file=md_file, text=text, url=url, kind=kind, line=line_no))
    return links
