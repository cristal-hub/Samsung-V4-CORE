# historical_engine/production_blocks/candle_body.py
# SAMSUNG V4 — HISTORICAL ENGINE — TASK HE-P5-IMPLEMENTATION.
# ВТОРОЙ НАСТОЯЩИЙ PRODUCTION BLOCKEXECUTOR: CANDLE_BODY = abs(close - open).
#
# Нормативная основа (НЕ переосмысливается и НЕ расширяется):
#   ТЗ HE-P5-IMPLEMENTATION §3/§5 (контракт и формула зафиксированы);
#   рекомендация принятого аудита HE-P4 (следующий вычислительный
#   блок); прецедент реализации — bar_range.py (HE-P3, контракт
#   BAR_RANGE не изменяется).
#
# РЕЖИМ ПРОЕКТА (без изменений, не нарушается):
# READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE
# ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION
# ACTIVATION. execution_enabled остаётся False (HE-3).
#
# КОНТРАКТ (зафиксирован ТЗ HE-P5 §5; изменения материального
# контракта = НОВАЯ block_version):
#   block_id           = "candle_body"
#   block_version      = "1.0.0"
#   contract_version   = "block_contract_v1"  (уровень записи H.2)
#   family             = "volatility"          (уровень записи H.2)
#   outputs            = ("candle_body",)
#   param_names        = ()
#   stateful           = False
#   initial_state      = отсутствует
#   required_history_hint = 0                  (уровень записи H.2)
#   implementation_ref =
#       "historical_engine/production_blocks/candle_body.py::CANDLE_BODY_EXECUTOR"
#
# ФОРМУЛА — ровно одна (ТЗ HE-P5 §5):
#   value = abs(float(context.event.payload["bar"]["close"])
#               - float(context.event.payload["bar"]["open"]))
#
# ОБЯЗАТЕЛЬНЫЕ СВОЙСТВА (ТЗ HE-P5 §5):
#   * только текущий BAR_CLOSED; читаются ТОЛЬКО open и close
#     (is_complete, event_time, FIGI и прочие поля не ожидаются);
#   * событие НЕ BAR_CLOSED -> отказ BlockExecutionError (fail-closed,
#     ТЗ HE-P5 §5: «молчаливой» интерпретации посторонних событий под
#     свечу НЕТ);
#   * возвращается ровно {"candle_body": value};
#   * значение — конечный float; doji (close == open) -> ровно +0.0;
#   * никаких округлений, масштабирования и процентов;
#   * никаких порогов, lookback и сравнений с предыдущими барами;
#   * никаких параметров и скрытого состояния;
#   * никаких часов, случайности, файлов, сети или глобального
#     изменяемого состояния (контракт исполнителя blocks.py:27-39).
#
# ГРАНИЦА ОБЯЗАННОСТИ: исполнитель НЕ добавляет альтернативную
# валидацию всего RuntimeEvent — вход уже проверен ядром (payload
# BAR_CLOSED валидируется ДВАЖДЫ до исполнителя: загрузка HE-1
# data_source.py и сборка события strategy_runtime/events.py:
# _validate_price -> конечное число > 0.0; OHLC-геометрия
# events.py:169-174). Явная проверка event_type — ТРЕБУЕМАЯ семантика
# fail-closed ТЗ HE-P5 §5 (маркировка входа, НЕ валидация payload).
# Единственная числовая защита — минимальный guard конечности/
# неотрицательности (оборона в глубину, одна проверка; через
# валидированный вход ветка недостижима: вычитание конечных double
# одного знака не переполняется — результат не превышает max(|a|,|b|) —
# и abs() конечного числа конечно; ветка value < 0.0 недостижима
# ПОСТРОЕНИЕМ abs(), сохранена зеркально принятому guard'у HE-P2 §4.4
# в bar_range.py):
#   not math.isfinite(value) or value < 0.0 -> BlockExecutionError.
#
# НЕ ЯВЛЯЕТСЯ: торговой логикой, сигналом, решением BUY/SELL, фильтром
# или стратегией. candle_body — детерминированная вычисляемая
# переменная (мера тела свечи) для будущих DecisionDefinition; пороги,
# операторы и торговые условия — отдельные этапы владельца, в этот
# модуль НЕ входят. HE-4 не собирает сырое значение candle_body
# автоматически (граница как у bar_range, HE-P2 §8.4).
#
# РЕГИСТРАЦИЯ (прецедент HE-P3, публичные API) — ЯВНАЯ, владельцем;
# при импорте модуля НИКАКИЕ реестры не создаются и НИКАКАЯ
# регистрация не выполняется:
#   1) спецификация: BlockRegistry(allow_fixtures=False).register(
#      <запись H.2 по ТЗ HE-P5 §5>);
#   2) исполнитель: register_production_executors(
#      (CANDLE_BODY_EXECUTOR,), executive_registry=...,
#      specification_registry=...) — HE-P1 обвязка, делегирующая
#      публичный ExecutiveBlockRegistry.register.
#
# БЕЗОПАСНОСТЬ: только stdlib (math) + принятые публичные типы
# strategy_runtime; никаких сетевых/файловых/брокерских операций;
# никаких системных часов; никаких переменных уровня модуля, кроме
# неизменяемого экземпляра исполнителя (frozen dataclass).

import math

from strategy_runtime.blocks import (
    BlockExecutionContext,
    BlockExecutionResult,
    BlockExecutor,
)
from strategy_runtime.errors import BlockExecutionError
from strategy_runtime.events import RuntimeEventType

__all__ = ["CANDLE_BODY_EXECUTOR"]


def _candle_body_execute(context: BlockExecutionContext) \
        -> BlockExecutionResult:
    """Чистая функция: candle_body = abs(close - open) текущего
    BAR_CLOSED.

    Только входные данные события; без времени/случайности/сети/файлов/
    глобального состояния (контракт blocks.py:27-36). Состояние не
    читается и не пишется: блок stateless, next_state не возвращается,
    параметры не используются (param_names = ()). Постороннее событие
    (не BAR_CLOSED) отвергается fail-closed (ТЗ HE-P5 §5).
    """
    event_type = context.event.event_type
    if event_type is not RuntimeEventType.BAR_CLOSED:
        raise BlockExecutionError(
            f"candle_body: событие {event_type.value!r} не является "
            "BAR_CLOSED; исполнитель интерпретирует ТОЛЬКО "
            "валидированные события BAR_CLOSED (fail-closed, "
            "ТЗ HE-P5 §5)")
    bar = context.event.payload["bar"]
    value = abs(float(bar["close"]) - float(bar["open"]))  # ТЗ HE-P5 §5
    if not math.isfinite(value) or value < 0.0:            # guard (§5)
        raise BlockExecutionError(
            f"candle_body: нарушение числового контракта ({value!r})")
    return BlockExecutionResult(outputs={"candle_body": value})


CANDLE_BODY_EXECUTOR = BlockExecutor(
    block_id="candle_body",
    block_version="1.0.0",
    outputs=("candle_body",),
    param_names=(),
    stateful=False,
    execute=_candle_body_execute,
    description=("candle_body = abs(close - open) (детерминированная "
                 "вычисляемая переменная; НЕ торговая логика)"),
)
