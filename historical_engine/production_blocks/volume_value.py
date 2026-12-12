# historical_engine/production_blocks/volume_value.py
# SAMSUNG V4 — HISTORICAL ENGINE — TASK HE-P7-IMPLEMENTATION.
# ТРЕТИЙ НАСТОЯЩИЙ PRODUCTION BLOCKEXECUTOR: VOLUME_VALUE = float(volume).
#
# Нормативная основа (НЕ переосмысливается и НЕ расширяется):
#   01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/
#   HE_P6_NEXT_COMPUTATION_BLOCK_AUDIT.md (§7.1-7.13 — контракт;
#   §4.1-4.7 — числовая семантика); прецеденты реализации —
#   bar_range.py (HE-P3) и candle_body.py (HE-P5, контракты не меняются).
#
# РЕЖИМ ПРОЕКТА (без изменений, не нарушается):
# READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE
# ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION
# ACTIVATION. execution_enabled остаётся False (HE-3).
#
# КОНТРАКТ (зафиксирован принятым аудитом HE-P6 §7.1-7.4; изменения
# материального контракта = НОВАЯ block_version):
#   block_id           = "volume_value"
#   block_version      = "1.0.0"
#   contract_version   = "block_contract_v1"  (уровень записи H.2)
#   family             = "volume"              (уровень записи H.2)
#   outputs            = ("volume_value",)
#   param_names        = ()
#   stateful           = False
#   initial_state      = отсутствует
#   required_history_hint = 0                  (уровень записи H.2)
#   implementation_ref =
#       "historical_engine/production_blocks/volume_value.py::VOLUME_VALUE_EXECUTOR"
#
# ФОРМУЛА — ровно одна (HE-P6 §7.5):
#   value = float(context.event.payload["bar"]["volume"])
#
# ОБЯЗАТЕЛЬНЫЕ СВОЙСТВА (HE-P6 §7.5-7.7; ТЗ HE-P7 §5):
#   * только текущий BAR_CLOSED; читается ТОЛЬКО volume
#     (is_complete, event_time, FIGI и прочие поля не ожидаются);
#   * событие НЕ BAR_CLOSED -> отказ BlockExecutionError (fail-closed,
#     ТЗ HE-P7 §6; HE-P6 §7.6.1: «молчаливой» интерпретации посторонних
#     событий под свечу НЕТ);
#   * возвращается ровно {"volume_value": value};
#   * результат преобразования float(...) сохраняется БЕЗ дополнительных
#     преобразований (ТЗ HE-P7 §5):
#       - нулевой объём 0.0 валиден (guard НЕ использует value <= 0);
#       - -0.0 сохраняется побитово, знак нуля НЕ нормализуется
#         (HE-P6 §4.2/§7.6.2: value < 0.0 ложно для -0.0 — ФИКСИРОВАННОЕ
#         документированное поведение, НЕ упущение);
#       - subnormal (5e-324) сохраняется; большие конечные (~1e308)
#         сохраняются без переполнения;
#       - целые payload -> штатное преобразование float() (int >= 2^53 —
#         документированное ОКРУГЛЕНИЕ САМОГО ПРЕОБРАЗОВАНИЯ float,
#         НЕ округление блока);
#   * никаких округлений, масштабирования, процентов и единиц измерения;
#   * никаких относительных/оконных семантик (relative_volume / obv /
#     turnover остаются ОТДЕЛЬНЫМИ SPECIFIED контрактами каталога);
#   * никаких порогов, сравнений с историей, средними и окнами;
#   * никаких параметров и скрытого состояния;
#   * никаких часов, случайности, файлов, сети или глобального
#     изменяемого состояния (контракт исполнителя blocks.py:27-39).
#
# ГРАНИЦА ОБЯЗАННОСТИ (HE-P6 §7.6/§7.8): исполнитель НЕ добавляет
# альтернативную валидацию всего RuntimeEvent — вход уже проверен ядром
# (payload BAR_CLOSED валидируется ДВАЖДЫ до исполнителя: загрузка HE-1
# data_source.py и сборка события strategy_runtime/events.py:
# _validate_bar -> volume обязан быть конечным числом >= 0.0, bool
# запрещён (events.py:160-168); bool/NaN/Inf/отрицательные отвергаются
# UPSTREAM и никогда не достигают исполнителя). Явная проверка
# event_type — ТРЕБУЕМАЯ семантика fail-closed ТЗ HE-P7 §6 (маркировка
# входа, НЕ валидация payload; instance.py:601+ исполняет блоки на всех
# событиях, кроме RESET). Единственная числовая защита — минимальный
# guard конечности/неотрицательности (рекомендация HE-P6 §7.6.2,
# оборона в глубину, ОДНА проверка; через валидированный вход ветка
# недостижима; ВАЖНО: НЕ value <= 0 — нулевой объём валиден, ТЗ HE-P7
# §5):
#   not math.isfinite(value) or value < 0.0 -> BlockExecutionError.
#
# НЕ ЯВЛЯЕТСЯ: торговой логикой, сигналом, решением BUY/SELL, фильтром
# или стратегией. volume_value — детерминированная вычисляемая
# переменная (сырой заявленный объём свечи), открывающая адресуемость
# исходного объёма для будущих DecisionDefinition condition bindings
# (сырой payload условиями недостижим — decision_engine/condition_
# evaluator.py:209-215); нормализация, относительный объём, средние,
# пороги и торговые условия — отдельные этапы владельца, в этот модуль
# НЕ входят. HE-4 не собирает сырое значение volume_value автоматически
# (граница как у bar_range/candle_body, HE-P2 §8.4).
#
# РЕГИСТРАЦИЯ (HE-P6 §7.9; прецедент HE-P3/HE-P5, публичные API) —
# ЯВНАЯ, владельцем; при импорте модуля НИКАКИЕ реестры не создаются и
# НИКАКАЯ регистрация не выполняется:
#   1) спецификация: BlockRegistry(allow_fixtures=False).register(
#      <запись H.2 HE-P6 §7.10 — ровно 16 ключей _ENTRY_KEYS>);
#   2) исполнитель: register_production_executors(
#      (VOLUME_VALUE_EXECUTOR,), executive_registry=...,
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

__all__ = ["VOLUME_VALUE_EXECUTOR"]


def _volume_value_execute(context: BlockExecutionContext) \
        -> BlockExecutionResult:
    """Чистая функция: volume_value = float(volume) текущего BAR_CLOSED.

    Только входные данные события; без времени/случайности/сети/файлов/
    глобального состояния (контракт blocks.py:27-36). Состояние не
    читается и не пишется: блок stateless, next_state не возвращается,
    параметры не используются (param_names = ()). Результат float(...)
    передаётся БЕЗ преобразований: 0.0 валиден, -0.0 сохраняет знак,
    subnormal и большие конечные значения сохраняются. Постороннее
    событие (не BAR_CLOSED) отвергается fail-closed (ТЗ HE-P7 §6).
    """
    event_type = context.event.event_type
    if event_type is not RuntimeEventType.BAR_CLOSED:
        raise BlockExecutionError(
            f"volume_value: событие {event_type.value!r} не является "
            "BAR_CLOSED; исполнитель интерпретирует ТОЛЬКО "
            "валидированные события BAR_CLOSED (fail-closed, "
            "ТЗ HE-P7 §6)")
    bar = context.event.payload["bar"]
    value = float(bar["volume"])                           # HE-P6 §7.5
    if not math.isfinite(value) or value < 0.0:            # guard (§7.6.2)
        raise BlockExecutionError(
            f"volume_value: нарушение числового контракта ({value!r})")
    return BlockExecutionResult(outputs={"volume_value": value})


VOLUME_VALUE_EXECUTOR = BlockExecutor(
    block_id="volume_value",
    block_version="1.0.0",
    outputs=("volume_value",),
    param_names=(),
    stateful=False,
    execute=_volume_value_execute,
    description=("volume_value = float(volume) (сырой заявленный объём "
                 "свечи; детерминированная вычисляемая переменная; "
                 "НЕ торговая логика)"),
)
