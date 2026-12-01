# runtime_orchestration/instrument_directory.py
# SAMSUNG V4 — STAGE H.5. RUNTIME ASSEMBLY & EVENT ORCHESTRATION.
# InstrumentDirectory — единый реестр идентификации инструментов
# (CORRECTION C-1, ТЗ H.5 §5/§6.2).
#
# ПРОБЛЕМА (ТЗ §5, FACT): слой выбора H.2 идентифицирует инструмент
# парой (figi, ticker) (scope INSTRUMENT, model.py:80-81), а Runtime
# H.3 — instrument_id со строгим snake_case-паттерном
# ^[a-z][a-z0-9_]{2,63}$ (identity.py:59-64). Строки FIGI/ticker
# (заглавные буквы/цифры) этому паттерну НЕ удовлетворяют; никакое
# правило преобразования в принятом коде не определено.
#
# РЕШЕНИЕ (ТЗ §5): явная двусторонняя привязка 1:1 в InstrumentDirectory.
# instrument_id НЕ выводится из figi/ticker автоматически (никаких
# figi.lower(), никакой конкатенации) и НЕ подставляется молча:
# отсутствие/неоднозначность привязки — контролируемый отказ
# InstrumentIdentityError.
#
# Хранение привязок — в памяти; персистентность каталога НЕ входит
# в H.5 (каталог задаётся конфигурацией владельца; сценарий
# восстановления — вне этапа).
#
# БЕЗОПАСНОСТЬ: только stdlib; реализация на принятых примитивах H.2
# (deep_freeze); никаких сетевых/файловых/брокерских операций.

from __future__ import annotations

from typing import Mapping

from validators.immutability import deep_freeze
from validators.require import require_str

from strategy_runtime.identity import validate_instrument_id

from .errors import InstrumentIdentityError

# Максимальная длина figi/ticker — правила scope H.2 (model.py:76-79:
# require_str max_len=64).
_REF_MAX_LEN = 64


class InstrumentDirectory:
    """Явные двусторонние привязки 1:1: (figi, ticker) <-> instrument_id.

    Fail-closed (ТЗ §6.2):
      * figi/ticker — require_str (непустая строка, <=64) — правила
        scope H.2;
      * instrument_id — validate_instrument_id H.3 (импорт ПРИНЯТОЙ
        функции, не локальная копия паттерна);
      * конфликт любой стороны -> InstrumentIdentityError (состояние
        не меняется);
      * идентичная повторная привязка — идемпотентный no-op.
    """

    def __init__(self) -> None:
        self._by_ref: "dict[tuple[str, str], str]" = {}
        self._by_id: "dict[str, tuple[str, str]]" = {}

    # --- привязка ---------------------------------------------------------------

    def bind(self, *, figi: str, ticker: str, instrument_id: str) -> None:
        """Явная двусторонняя привязка 1:1 (fail-closed)."""
        # figi/ticker: правила scope H.2 (непустая строка <=64).
        try:
            figi = require_str(figi, "figi", max_len=_REF_MAX_LEN,
                               error=InstrumentIdentityError)
            ticker = require_str(ticker, "ticker", max_len=_REF_MAX_LEN,
                                 error=InstrumentIdentityError)
        except InstrumentIdentityError:
            raise
        # instrument_id: ПРИНЯТАЯ функция H.3 (identity.py:59-64);
        # ошибка H.3 заворачивается в ошибку слоя идентификации с
        # сохранением причины.
        try:
            instrument_id = validate_instrument_id(instrument_id)
        except Exception as exc:
            raise InstrumentIdentityError(
                f"instrument_id {instrument_id!r}: не удовлетворяет "
                "принятому паттерну ID_PATTERN H.3 "
                "^[a-z][a-z0-9_]{2,63}$; прямое использование строки "
                f"FIGI/ticker запрещено ({type(exc).__name__}: {exc})"
            ) from exc

        ref = (figi, ticker)
        existing_by_ref = self._by_ref.get(ref)
        existing_by_id = self._by_id.get(instrument_id)
        if existing_by_ref is not None and existing_by_ref != instrument_id:
            raise InstrumentIdentityError(
                f"конфликт привязки: пара {ref!r} уже связана с "
                f"instrument_id {existing_by_ref!r}; повторная привязка "
                f"к {instrument_id!r} отклонена (fail-closed, 1:1)")
        if existing_by_id is not None and existing_by_id != ref:
            raise InstrumentIdentityError(
                f"конфликт привязки: instrument_id {instrument_id!r} "
                f"уже связан с парой {existing_by_id!r}; повторная "
                f"привязка к {ref!r} отклонена (fail-closed, 1:1)")
        # Идентичная повторная привязка — идемпотентный no-op.
        if existing_by_ref is not None and existing_by_id is not None:
            return
        self._by_ref[ref] = instrument_id
        self._by_id[instrument_id] = ref

    # --- запросы -----------------------------------------------------------------

    def require_instrument_id(self, figi: str, ticker: str) -> str:
        """Прямой поиск; отсутствие -> InstrumentIdentityError."""
        figi = require_str(figi, "figi", max_len=_REF_MAX_LEN,
                           error=InstrumentIdentityError)
        ticker = require_str(ticker, "ticker", max_len=_REF_MAX_LEN,
                             error=InstrumentIdentityError)
        instrument_id = self._by_ref.get((figi, ticker))
        if instrument_id is None:
            raise InstrumentIdentityError(
                f"привязка для пары figi={figi!r}, ticker={ticker!r} "
                "не зарегистрирована (fail-closed: молчаливая "
                "подстановка instrument_id запрещена)")
        return instrument_id

    def require_instrument_ref(self, instrument_id: str) \
            -> "tuple[str, str]":
        """Обратный поиск -> (figi, ticker); отсутствие ->
        InstrumentIdentityError."""
        try:
            validate_instrument_id(instrument_id)
        except Exception as exc:
            raise InstrumentIdentityError(
                f"instrument_id {instrument_id!r}: не удовлетворяет "
                f"паттерну H.3 ({type(exc).__name__}: {exc})") from exc
        ref = self._by_id.get(instrument_id)
        if ref is None:
            raise InstrumentIdentityError(
                f"обратная привязка для instrument_id "
                f"{instrument_id!r} не зарегистрирована (fail-closed)")
        return ref

    def bindings(self) -> Mapping[str, "tuple[str, str]"]:
        """deep-frozen снимок {instrument_id: (figi, ticker)}.

        Мутация любого уровня -> TypeError/AttributeError (прецедент
        deep_freeze H.2).
        """
        snapshot = {
            instrument_id: ref
            for instrument_id, ref in sorted(self._by_id.items())
        }
        return deep_freeze(snapshot)
