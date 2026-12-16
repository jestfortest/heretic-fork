# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026  Philipp Emanuel Weidmann <pew@worldwidemann.com> + contributors

"""
User prompting layer.

All interactive input goes through this module rather than through
`questionary` directly. It supports two modes that can be enabled through
the settings (`prompt.configure` is called by `main.run`):

* `numbered_menu`: replaces arrow-key menus with plain numbered text menus.
  Useful for terminals that don't support cursor position requests (CPR),
  and for scripting input through pipes.
* `non_interactive`: turns every prompt into a hard error, so that
  unattended runs fail fast instead of hanging on a question.
"""

from __future__ import annotations

import getpass
from typing import Any

import questionary
from questionary import Choice, Style  # noqa: F401  (re-exported)

from rich.markup import escape

from .utils import print

_non_interactive: bool = False
_numbered_menu: bool = False


def configure(non_interactive: bool, numbered_menu: bool) -> None:
    global _non_interactive, _numbered_menu
    _non_interactive = non_interactive
    _numbered_menu = numbered_menu


def is_non_interactive() -> bool:
    return _non_interactive


def _refuse(message: str) -> None:
    raise SystemExit(
        "heretic: non-interactive mode is enabled, but no value was provided for: "
        f"'{message.strip()}' "
        "(set the corresponding setting in config.toml, or through an environment "
        "variable or CLI flag - see --help)"
    )


def _entries(choices: list[Any]) -> list[tuple[str, Any]]:
    """
    Normalizes a list of choices (questionary `Choice` objects or plain values)
    into (title, value) pairs for the numbered menus.
    """
    entries: list[tuple[str, Any]] = []
    for choice in choices:
        if isinstance(choice, Choice):
            entries.append((str(choice.title), choice.value))
        else:
            entries.append((str(choice), choice))
    return entries


def _read_line() -> str | None:
    try:
        return input().strip()
    except (KeyboardInterrupt, EOFError):
        # Treat Ctrl+C/Ctrl+D like questionary's cancellation.
        print()
        return None


def _numbered_select(message: str, entries: list[tuple[str, Any]]) -> Any:
    print(message)
    for index, (title, _) in enumerate(entries, start=1):
        print(f"  {index}) {escape(title)}")

    if not entries:
        return None

    while True:
        print(
            f"[bold]Enter a number[/] (1-{len(entries)}), or press Enter to cancel:",
            end=" ",
        )
        answer = _read_line()
        if answer is None or answer == "":
            return None
        if answer.isdigit() and 1 <= int(answer) <= len(entries):
            return entries[int(answer) - 1][1]
        print(f"[red]Please enter a number between 1 and {len(entries)}.[/]")


def _numbered_checkbox(message: str, entries: list[tuple[str, Any]]) -> list[Any] | None:
    print(message)
    for index, (title, _) in enumerate(entries, start=1):
        print(f"  {index}) {escape(title)}")

    if not entries:
        return []

    while True:
        print(
            "[bold]Enter one or more numbers[/] separated by spaces "
            "('a' = all, Enter = none), or press Ctrl+C to cancel:",
            end=" ",
        )
        answer = _read_line()
        if answer is None:
            return None
        if answer == "":
            return []
        if answer.lower() in ("a", "all"):
            return [value for _, value in entries]

        indices: list[int] = []
        for token in answer.replace(",", " ").split():
            if not token.isdigit() or not (1 <= int(token) <= len(entries)):
                indices = []
                break
            index = int(token)
            if index in indices:
                indices = []
                break
            indices.append(index)

        if indices:
            return [entries[index - 1][1] for index in sorted(indices)]

        print(f"[red]Please enter numbers between 1 and {len(entries)}.[/]")


def _numbered_text(message: str, default: str | None) -> str | None:
    suffix = f" [{default}]" if default else ""
    print(f"{message}{suffix}", end=" ")
    answer = _read_line()
    if answer is None:
        return None
    if answer == "" and default is not None:
        return default
    return answer


def _numbered_password(message: str) -> str | None:
    try:
        return getpass.getpass(f"{message} ")
    except (KeyboardInterrupt, EOFError):
        print()
        return None


class Prompt:
    """
    A user prompt that delegates to `questionary` by default, and to a plain
    numbered text menu when `numbered_menu` is enabled.
    """

    def __init__(
        self,
        kind: str,
        message: str,
        question: questionary.Question,
        entries: list[tuple[str, Any]] | None = None,
        default: str | None = None,
    ):
        self.kind = kind
        self.message = message
        self.question = question
        self.entries = entries
        self.default = default

    def ask(self) -> Any:
        if _non_interactive:
            _refuse(self.message)
        if not _numbered_menu:
            return self.question.ask()
        match self.kind:
            case "select":
                return _numbered_select(self.message, self.entries or [])
            case "checkbox":
                return _numbered_checkbox(self.message, self.entries or [])
            case "password":
                return _numbered_password(self.message)
            case _:
                return _numbered_text(self.message, self.default)

    def unsafe_ask(self) -> Any:
        if _non_interactive:
            _refuse(self.message)
        if not _numbered_menu:
            return self.question.unsafe_ask()
        return self.ask()


def select(message: str, choices: list[Any], style: Any = None, **kwargs: Any) -> Prompt:
    return Prompt(
        "select",
        message,
        questionary.select(message, choices=choices, style=style, **kwargs),
        entries=_entries(choices),
    )


def checkbox(message: str, choices: list[Any], style: Any = None, **kwargs: Any) -> Prompt:
    return Prompt(
        "checkbox",
        message,
        questionary.checkbox(message, choices=choices, style=style, **kwargs),
        entries=_entries(choices),
    )


def text(message: str, default: str = "", qmark: str | None = None, **kwargs: Any) -> Prompt:
    if qmark is not None:
        kwargs["qmark"] = qmark
    return Prompt(
        "text",
        message,
        questionary.text(message, default=default, **kwargs),
        default=default or None,
    )


def path(message: str, only_directories: bool = False, **kwargs: Any) -> Prompt:
    return Prompt(
        "text",
        message,
        questionary.path(message, only_directories=only_directories, **kwargs),
    )


def password(message: str, **kwargs: Any) -> Prompt:
    return Prompt(
        "password",
        message,
        questionary.password(message, **kwargs),
    )
