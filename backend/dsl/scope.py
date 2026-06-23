"""Контекст расширений, к которому проверка типов обращается помимо встроенных элементов.

Проверка типов ([types.py](types.py)) знает встроенные входы и операторы
(``signatures.py``). Всё остальное, что может встретиться в формуле, — plugin-оператор
(``lib::rsi``), лист plugin-источника данных (``owner::lib::sentiment``) или
локальный параметр внутри тела псевдонима — разрешается через :class:`Scope`,
переданный на этапе проверки.

Это граница, благодаря которой слой ``dsl`` не зависит от слоя ``plugins``:
проверка типов вызывает только эти три метода, а plugin-система, которая знает
текущего пользователя, загруженные библиотеки и правила доступа, реализует их.
По умолчанию проверка запускается с :data:`EMPTY_SCOPE`, поэтому обычная формула
и весь корпус 101-alpha проверяются так же, как раньше: только по встроенным
элементам.

Разрешение сокращённой формы находится здесь, а не в парсере:
:class:`~backend.dsl.ast_nodes.Qualifier` с ``owner is None`` — форма
``lib::member`` — означает «библиотека текущего пользователя», а кто является
текущим пользователем, знает только Scope.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from backend.dsl.ast_nodes import Qualifier
from backend.dsl.signatures import DslType, Signature


@runtime_checkable
class Scope(Protocol):
    """Что проверка типов может разрешить помимо встроенных элементов."""

    def param(self, name: str) -> DslType | None:
        """Тип параметра ``name`` из тела псевдонима или ``None``, если это не параметр.

        Непустой результат возможен только при проверке тела псевдонима во время
        регистрации. Для обычной формулы любой Scope возвращает ``None``, и простые
        имена дальше проверяются как встроенные входы.
        """
        ...

    def operator(self, qualifier: Qualifier, member: str) -> Signature | None:
        """Сигнатура plugin-оператора или псевдонима ``qualifier::member`` либо ``None``.

        ``None`` означает, что доступного элемента с таким именем нет. После этого
        проверка типов сообщает о неизвестном операторе; так же для пользователя
        выглядит недоступная приватная библиотека другого владельца.
        """
        ...

    def data_input(self, qualifier: Qualifier, member: str) -> DslType | None:
        """Тип листа plugin-источника данных ``qualifier::member`` либо ``None``."""
        ...


class _EmptyScope:
    """Scope без plugins и параметров: значение по умолчанию только со встроенными элементами."""

    def param(self, name: str) -> DslType | None:
        return None

    def operator(self, qualifier: Qualifier, member: str) -> Signature | None:
        return None

    def data_input(self, qualifier: Qualifier, member: str) -> DslType | None:
        return None


#: Контекст по умолчанию: только встроенные элементы, без plugins и параметров псевдонимов.
EMPTY_SCOPE: Scope = _EmptyScope()
