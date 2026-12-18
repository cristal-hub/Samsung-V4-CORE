# historical_backtest/profile_loader.py
# ЗАГРУЗКА ПРОФИЛЯ СТРАТЕГИИ ИЗ ФАЙЛА (Stage C: выбор стратегии и
# загрузка соответствующего профиля владельцем перед запуском).
#
# Формат файла — принятая схема H.2 parameter_profile_v1 с штампом
# целостности content_sha256 (прецедент примеров Stage H.2;
# повреждение или правка задним числом обнаруживаются при загрузке,
# а не «починяются» на лету).
#
# FAIL-CLOSED: отсутствующий файл, не-JSON, битый штамп, неизвестные
# поля, повреждённая структура — BacktestConfigError с понятной
# причиной; запуск прекращается. Никаких дефолтных профилей.
#
# БЕЗОПАСНОСТЬ: только локальные файлы, только stdlib; секреты/токены
# в профилях запрещены схемой H.2 (неизвестные поля отклоняются).

from __future__ import annotations

import json
from pathlib import Path

from historical_backtest.errors import BacktestConfigError

_REASON_LOAD = "profile_load_failed"


def load_strategy_profile(path: str | Path):
    """Загрузка ParameterProfile из JSON-файла (fail-closed).

    Любой дефект файла — BacktestConfigError с reason_code:
      * profile_file_missing — файл не найден;
      * profile_not_json — не UTF-8 JSON;
      * profile_load_failed — битый штамп целостности / структура
        не соответствует parameter_profile_v1.
    """
    from parameter_profiles.store import load_profile_file

    path = Path(path)
    if not path.is_file():
        raise BacktestConfigError(
            f"профиль стратегии не найден: {path} "
            "(reason_code=profile_file_missing)",
            reason_code="profile_file_missing")
    try:
        raw_text = path.read_text(encoding="utf-8")
        json.loads(raw_text)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise BacktestConfigError(
            f"профиль {path} не является корректным UTF-8 JSON: {error} "
            "(reason_code=profile_not_json)",
            reason_code="profile_not_json") from error
    try:
        return load_profile_file(str(path))
    except Exception as error:
        raise BacktestConfigError(
            f"профиль {path} отклонён: {type(error).__name__}: {error} "
            "(повреждение/правка задним числом обнаружены при загрузке; "
            "автоматической починки не существует)",
            reason_code=_REASON_LOAD) from error


__all__ = ["load_strategy_profile"]
