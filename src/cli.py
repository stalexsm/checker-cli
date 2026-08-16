"""Разбор CLI-аргументов и orchestration проверки ссылок."""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

import requests
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn

from .checker import CheckResult, check_external, check_local
from .reporter import print_report
from .scanner import LinkKind, extract_links, find_markdown_files

MISSING_WORKDIR_MESSAGE = (
    "Ошибка: Не указан параметр --workdir. Использование: python main.py --workdir /path/to/project"
)


def build_parser() -> argparse.ArgumentParser:
    """Создаёт парсер CLI-аргументов."""
    parser = argparse.ArgumentParser(
        prog="md-checker",
        description="Рекурсивная проверка ссылок в Markdown-файлах проекта.",
    )
    parser.add_argument("--workdir", help="Путь к сканируемой директории проекта")
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="Таймаут HTTP-запросов в секундах (по умолчанию: 10)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Точка входа. Возвращает exit code: 0 — ошибок нет, 1 — есть ошибки."""
    args = build_parser().parse_args(argv)

    if not args.workdir:
        print(MISSING_WORKDIR_MESSAGE, file=sys.stderr)
        return 1

    workdir = Path(args.workdir).expanduser()
    if not workdir.is_dir():
        print(f"Ошибка: директория не найдена: {workdir}", file=sys.stderr)
        return 1

    console = Console()
    md_files = find_markdown_files(workdir)
    links = [link for md_file in md_files for link in extract_links(md_file)]

    results: list[CheckResult] = []
    external_cache: dict[str, CheckResult] = {}
    with (
        requests.Session() as session,
        Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
            transient=True,
            disable=not console.is_terminal,
        ) as progress,
    ):
        task = progress.add_task("Проверка ссылок", total=len(links))
        for link in links:
            if link.kind is LinkKind.LOCAL:
                results.append(check_local(link))
            elif link.url in external_cache:
                results.append(replace(external_cache[link.url], link=link))
            else:
                result = check_external(link, timeout=args.timeout, session=session)
                external_cache[link.url] = result
                results.append(result)
            progress.advance(task)

    print_report(results, files_scanned=len(md_files), workdir=workdir, console=console)
    return 1 if any(not result.ok for result in results) else 0
