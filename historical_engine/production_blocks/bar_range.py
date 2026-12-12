# historical_engine/production_blocks/bar_range.py
# SAMSUNG V4 — HISTORICAL ENGINE — TASK HE-P3-IMPLEMENTATION.
# ПЕРВЫЙ НАСТОЯЩИЙ PRODUCTION BLOCKEXECUTOR: BAR_RANGE = high - low.
#
# Нормативная основа (НЕ переосмысливается и НЕ расширяется):
#   01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/
#   HE_P2_FIRST_COMPUTATION_BLOCK_SPEC.md (§3.3, §4.3, §4.4, §5.1, §6).
#
# РЕЖИМ ПРОЕКТА (без изменений, не нарушается):
# READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE
# ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION
# ACTIVATION. execution_enabled остаётся False (HE-3).
#
# КОНТРАКТ (зафиксирован принятой спецификацией HE-P2 §3/§5.1; изменения
# материального контракта = НОВАЯ block_version):
#   block_id           = "bar_range"
#   block_version      = "1.0.0"
#   contract_version   = "block_contract_v1"  (уровень записи H.2)
#   family             = "volatility"          (уровень записи H.2)
#   outputs            = ("bar_range",)
#   param_names        = ()
#   stateful           = False
#   initial_state      = отсутствует
#   required_history_hint = 0                  (уровень записи H.2)
#   implementation_ref =
#       "historical_engine/production_blocks/bar_range.py::BAR_RANGE_EXECUTOR"
#
# ФОРМУЛА — ровно одна (HE-P2 §4.3):
#   value = float(context.event.payload["bar"]["high"])
#         - float(context.event.payload["bar"]["low"])
#
# ОБЯЗАТЕЛЬНЫЕ СВОЙСТВА (ТЗ HE-P3 §4):
#   * только текущий BAR_CLOSED; только high и low;
#   * возвращается ровно {"bar_range": value};
#   * значение — конечный float, включая допустимый 0.0 (high == low);
#   * никаких округлений, масштабирования и процентов;
#   * никаких порогов и сравнений с предыдущими барами;
#   * никаких параметров и скрытого состояния;
#   * никаких часов, случайности, файлов, сети или глобального
#     изменяемого состояния (контракт исполнителя blocks.py:27-39).
#
# ГРАНИЦА ОБЯЗАННОСТИ (HE-P2 §2.4): исполнитель НЕ добавляет
# альтернативную валидацию всего RuntimeEvent — вход уже проверен ядром
# (payload BAR_CLOSED валидируется ДВАЖДЫ до исполнителя: загрузка HE-1
# data_source.py и сборка события strategy_runtime/events.py:
# _validate_price -> конечное число > 0.0; OHLC-геометрия гарантирует
# high >= low). Единственная защита на уровне исполнителя —
# РЕКОМЕНДОВАННЫЙ защитный guard HE-P2 §4.4 (оборона в глубину, одна
# проверка; недостижим при валидированном payload и классифицируется
# как защитный, а не как валидация входа):
#   not math.isfinite(value) or value < 0.0 -> BlockExecutionError.
#
# НЕ ЯВЛЯЕТСЯ: торговой логикой, сигналом, решением BUY/SELL, фильтром
# или стратегией. bar_range — детерминированная вычисляемая переменная
# (мера диапазона бара) для будущих DecisionDefinition; пороги,
# операторы и торговые условия — отдельные этапы владельца, в этот
# модуль НЕ входят.
#
# РЕГИСТРАЦИЯ (HE-P2 §5.3/§7) — ЯВНАЯ, владельцем; при импорте модуля
# НИКАКИЕ реестры не создаются и НИКАКАЯ регистрация не выполняется:
#   1) спецификация: BlockRegistry(allow_fixtures=False).register(
#      <запись H.2 §5.1 спецификации HE-P2>);
#   2) исполнитель: register_production_executors((BAR_RANGE_EXECUTOR,),
#      executive_registry=..., specification_registry=...) — HE-P1
#      обвязка, делегирующая публичный ExecutiveBlockRegistry.register.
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

__all__ = ["BAR_RANGE_EXECUTOR"]


def _bar_range_execute(context: BlockExecutionContext) \
        -> BlockExecutionResult:
    """Чистая функция: bar_range = high - low текущего BAR_CLOSED.

    Только входные данные события; без времени/случайности/сети/файлов/
    глобального состояния (контракт blocks.py:27-36). Состояние не
    читается и не пишется: блок stateless, next_state не возвращается,
    параметры не используются (param_names = ()).
    """
    bar = context.event.payload["bar"]
    value = float(bar["high"]) - float(bar["low"])   # HE-P2 §4.3
    if not math.isfinite(value) or value < 0.0:      # HE-P2 §4.4 (guard)
        raise BlockExecutionError(
            f"bar_range: нарушение числового контракта ({value!r})")
    return BlockExecutionResult(outputs={"bar_range": value})


BAR_RANGE_EXECUTOR = BlockExecutor(
    block_id="bar_range",
    block_version="1.0.0",
    outputs=("bar_range",),
    param_names=(),
    stateful=False,
    execute=_bar_range_execute,
    description=("bar_range = high - low (детерминированная вычисляемая "
                 "переменная; НЕ торговая логика)"),
)
