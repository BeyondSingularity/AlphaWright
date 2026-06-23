"""Дисковый кэш для загруженных рыночных данных.

Кэш является **постоянным, но одноразовым**: он сохраняется между запусками, поэтому
повторные backtest на тех же данных не обращаются к T-Invest заново. При этом кэш
содержит только производные данные, которые в любой момент можно заново получить
из API. Он принципиально отделен от базы данных приложения Phase 5, которая является
основным источником записей. Удаление каталога кэша гарантирует свежий "cold run".

Хранение реализовано обычными файлами, без отдельной базы данных:

* ``candles/<figi>.parquet`` — дневная история OHLCV по одному инструменту.
  Формат Parquet выбран для точного сохранения типов при чтении и записи:
  даты остаются датами, вещественные значения остаются вещественными, а pandas
  читает и пишет такие файлы одной командой.
* ``tables/<name>.parquet`` — небольшие вспомогательные таблицы, например список
  инструментов MOEX, используемый при сопоставлении ticker→FIGI.
* ``coverage.json`` — для каждого инструмента хранит **диапазон дат, который был
  фактически запрошен**. Благодаря этому повторный запрос может обслуживаться
  из кэша даже тогда, когда конечная дата приходится на неторговый день и последняя
  строка сохраненных данных находится раньше запрошенного конца интервала.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

DEFAULT_CACHE_DIR = Path(".cache/market_data")


@dataclass(frozen=True)
class CachedCandles:
    """Кэшированная таблица свечей вместе с диапазоном дат, который она покрывает."""

    frame: pd.DataFrame
    covered_start: date
    covered_end: date


class DataCache:
    """Файловый кэш с одним корневым каталогом"""

    def __init__(self, cache_dir: Path | str = DEFAULT_CACHE_DIR) -> None:
        self._root = Path(cache_dir)
        self._candles_dir = self._root / "candles"
        self._tables_dir = self._root / "tables"
        self._coverage_path = self._root / "coverage.json"

    @property
    def root(self) -> Path:
        return self._root

    def get_candles(self, figi: str) -> CachedCandles | None:
        path = self._candles_dir / f"{figi}.parquet"
        coverage = self._load_coverage().get(figi)
        if not path.exists() or coverage is None:
            return None
        covered_start, covered_end = coverage
        return CachedCandles(
            frame=pd.read_parquet(path),
            covered_start=covered_start,
            covered_end=covered_end,
        )

    def put_candles(
        self, figi: str, frame: pd.DataFrame, *, covered_start: date, covered_end: date
    ) -> None:
        self._candles_dir.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(self._candles_dir / f"{figi}.parquet")
        coverage = self._load_coverage()
        coverage[figi] = (covered_start, covered_end)
        self._save_coverage(coverage)

    def get_table(self, name: str) -> pd.DataFrame | None:
        path = self._tables_dir / f"{name}.parquet"
        return pd.read_parquet(path) if path.exists() else None

    def put_table(self, name: str, frame: pd.DataFrame) -> None:
        self._tables_dir.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(self._tables_dir / f"{name}.parquet")

    def clear(self) -> None:
        """Полностью удаляет каталог кэша; используется для холодного запуска."""
        if self._root.exists():
            shutil.rmtree(self._root)

    def _load_coverage(self) -> dict[str, tuple[date, date]]:
        if not self._coverage_path.exists():
            return {}
        raw = json.loads(self._coverage_path.read_text())
        return {
            figi: (date.fromisoformat(start), date.fromisoformat(end))
            for figi, (start, end) in raw.items()
        }

    def _save_coverage(self, coverage: dict[str, tuple[date, date]]) -> None:
        self._root.mkdir(parents=True, exist_ok=True)
        raw = {
            figi: [start.isoformat(), end.isoformat()] for figi, (start, end) in coverage.items()
        }
        self._coverage_path.write_text(json.dumps(raw, indent=2, sort_keys=True))
