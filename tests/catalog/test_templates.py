"""Проверки каталога шаблонов.

Каждая формула должна компилироваться в Field-сигнал, slug должны быть уникальными,
а категории — входить в известный набор. Это не позволяет сломанному шаблону попасть
в поставку. Тесты выполняются офлайн, на чистом Python.
"""

from __future__ import annotations

import pytest

from backend.catalog import Template, get_catalog
from backend.dsl import Shape, type_of

_CATEGORIES = {"momentum", "mean_reversion", "trend", "volatility", "volume"}


def test_catalogue_has_enough_templates() -> None:
    assert len(get_catalog()) >= 12


def test_slugs_are_unique() -> None:
    slugs = [t.slug for t in get_catalog()]
    assert len(slugs) == len(set(slugs))


@pytest.mark.parametrize("template", get_catalog(), ids=lambda t: t.slug)
def test_template_compiles_to_a_field_signal(template: Template) -> None:
    assert template.category in _CATEGORIES, template.category
    assert template.name_en.strip() and template.name_ru.strip()
    assert template.description_en.strip() and template.description_ru.strip()
    assert type_of(template.formula).shape is Shape.FIELD
