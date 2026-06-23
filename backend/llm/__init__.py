"""Вспомогательные компоненты для работы с LLM (этап 7): интерфейсный слой над формальным ядром.

Модуль экспортирует единый переиспользуемый класс
:class:`~backend.llm.client.LlmClient`. На его основе реализуются прикладные
возможности, включая перевод запросов с естественного языка в DSL и формирование
кратких описаний. LLM не участвует в основной расчетной логике системы.
"""

from backend.llm.client import Completion, LlmClient, Usage
from backend.llm.errors import LlmError, LlmNotConfiguredError, LlmRequestError

__all__ = [
    "Completion",
    "LlmClient",
    "LlmError",
    "LlmNotConfiguredError",
    "LlmRequestError",
    "Usage",
]
