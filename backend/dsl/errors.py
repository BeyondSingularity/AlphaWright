"""Структурированные ошибки DSL.

Два вида ошибок разделены, чтобы вызывающий код и API фазы 5 могли отличать
*синтаксическую* проблему от проблемы *типов*:

- :class:`DslParseError` — текст не является корректно записанной формулой
  и отклоняется грамматикой.
- :class:`DslTypeError` — формула успешно разбирается, но имеет некорректные
  типы: несовпадение формы или типа элементов, неизвестный символ, неверное
  число аргументов.

Оба вида ошибок могут содержать позицию в исходном тексте, чтобы сообщение
указывало на проблемное место, например:
``line 1, col 12: rank(...) returns Field<Number>, but ...``.
"""

from __future__ import annotations

from backend.dsl.ast_nodes import SourcePos


class DslError(Exception):
    """Базовый класс для всех ошибок компиляции DSL: синтаксиса и типов."""

    def __init__(self, message: str, pos: SourcePos | None = None) -> None:
        self.message = message
        self.pos = pos
        super().__init__(str(self))

    def __str__(self) -> str:
        return f"{self.pos}: {self.message}" if self.pos is not None else self.message


class DslParseError(DslError):
    """Исходный текст не является синтаксически корректной формулой."""


class DslTypeError(DslError):
    """Формула синтаксически корректна, но имеет ошибку типов."""
