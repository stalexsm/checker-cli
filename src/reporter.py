"""Формирование отчёта о проверке ссылок с помощью rich."""

from __future__ import annotations

from pathlib import Path

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from .checker import CheckResult
from .scanner import LinkKind


def _display_path(md_file: Path, workdir: Path) -> str:
    """Возвращает путь к .md-файлу относительно сканируемой директории."""
    try:
        return str(md_file.relative_to(workdir))
    except ValueError:
        return str(md_file)


def print_report(
    results: list[CheckResult],
    *,
    files_scanned: int,
    workdir: Path,
    console: Console | None = None,
) -> None:
    """Печатает сводку и таблицу сломанных ссылок."""
    console = console or Console()
    broken = [result for result in results if not result.ok]
    local_total = sum(1 for result in results if result.link.kind is LinkKind.LOCAL)
    external_total = len(results) - local_total

    summary = Table(title="Сводка", show_header=False)
    summary.add_column("Параметр", style="bold")
    summary.add_column("Значение", justify="right")
    summary.add_row("Проверено файлов", str(files_scanned))
    summary.add_row("Найдено ссылок", str(len(results)))
    summary.add_row("• локальных", str(local_total))
    summary.add_row("• внешних", str(external_total))
    errors_style = "red bold" if broken else "green"
    summary.add_row("Ошибок", f"[{errors_style}]{len(broken)}[/{errors_style}]")
    console.print(summary)

    if not broken:
        console.print("[bold green]Все ссылки работают — ошибок не найдено.[/bold green]")
        return

    table = Table(title="Сломанные ссылки (Broken Links)")
    table.add_column("Файл MD")
    table.add_column("Текст ссылки", max_width=30, overflow="ellipsis")
    table.add_column("URL", overflow="fold")
    table.add_column("Статус/Ошибка")
    for result in broken:
        # Красный — 404/500 и прочие ошибки, жёлтый — таймауты.
        style = "yellow" if result.is_timeout else "red"
        table.add_row(
            f"{escape(_display_path(result.link.file, workdir))}:{result.link.line}",
            escape(result.link.text) or "—",
            escape(result.link.url),
            f"[{style}]{escape(result.status)}[/{style}]",
        )
    console.print(table)
