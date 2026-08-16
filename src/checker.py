"""Проверка локальных и внешних ссылок."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

import requests

from .scanner import Link

USER_AGENT = "md-checker/0.1"


@dataclass(frozen=True)
class CheckResult:
    """Результат проверки одной ссылки."""

    link: Link
    ok: bool
    status: str
    is_timeout: bool = False


def _local_target(link: Link) -> Path:
    """Преобразует URL локальной ссылки в абсолютный путь.

    Относительные пути разрешаются относительно директории .md-файла;
    из ссылки отбрасываются якорная часть и query-параметры,
    а процентное кодирование (%20 и т.п.) декодируется.
    """
    url = link.url
    if url.startswith("file://"):
        url = url.removeprefix("file://")
    url = url.split("#", 1)[0].split("?", 1)[0]
    path = Path(unquote(url))
    if not path.is_absolute():
        path = link.file.parent / path
    return path


def check_local(link: Link) -> CheckResult:
    """Проверяет существование локального файла по относительному пути."""
    target = _local_target(link)
    if target.exists():
        return CheckResult(link=link, ok=True, status="OK")
    return CheckResult(link=link, ok=False, status="Файл не найден")


def check_external(link: Link, *, timeout: float, session: requests.Session) -> CheckResult:
    """Проверяет внешнюю ссылку: сначала HEAD, при отказе — fallback на GET."""
    status_text = "Ошибка запроса"
    for method in ("HEAD", "GET"):
        try:
            response = session.request(method, link.url, timeout=timeout, allow_redirects=True)
        except requests.exceptions.Timeout:
            return CheckResult(link=link, ok=False, status="Таймаут соединения", is_timeout=True)
        except requests.exceptions.ConnectionError:
            return CheckResult(link=link, ok=False, status="Ошибка соединения")
        except requests.exceptions.RequestException as err:
            return CheckResult(link=link, ok=False, status=f"Ошибка запроса: {type(err).__name__}")
        status_text = f"{response.status_code} {response.reason}".strip()
        if response.status_code < 400:
            return CheckResult(link=link, ok=True, status=status_text)
    return CheckResult(link=link, ok=False, status=status_text)
