# historical_engine/production_blocks/candle_direction.py
# SAMSUNG V4 — HISTORICAL ENGINE — TASK HE-P9-IMPLEMENTATION (STAGE A).
# ЧЕТВЁРТЫЙ НАСТОЯЩИЙ PRODUCTION BLOCKEXECUTOR:
# CANDLE_DIRECTION = знак(close - open): +1.0 / 0.0 / -1.0.
#
# Нормативная основа (НЕ переосмысливается и НЕ расширяется):
#   01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/
#   HE_P8_NEXT_COMPUTATION_BLOCK_AUDIT.md (§3.1/§4/§8 — полный проект
#   контракта; §8.10 — запись H.2; §8.6 — guards); РЕШЕНИЯ ВЛАДЕЛЬЦА
#   ПРИНЯТЫ ЯВНО (ТЗ HE-P9 §0.1): family = "momentum"; нейтральный
#   класс 0.0 — исключительно геометрический класс doji (НЕ торговое
#   воздержание, НЕ отсутствие сигнала, НЕ BUY, НЕ SELL, НЕ разрешение
#   или запрет исполнения). Прецеденты реализации — bar_range.py
#   (HE-P3), candle_body.py (HE-P5), volume_value.py (HE-P7);
#   контракты принятых блоков НЕ изменяются.
#
# РЕЖИМ ПРОЕКТА (без изменений, не нарушается):
# READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE
# ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION
# ACTIVATION. execution_enabled остаётся False (HE-3).
#
# КОНТРАКТ (зафиксирован ТЗ HE-P9 §2.1 = HE-P8 §8.1-8.5, §8.10;
# изменения материального контракта = НОВАЯ block_version):
#   block_id           = "candle_direction"
#   block_version      = "1.0.0"
#   contract_version   = "block_contract_v1"  (уровень записи H.2)
#   family             = "momentum"           (уровень записи H.2;
#                       решение владельца ТЗ HE-P9 §0.1)
#   outputs            = ("candle_direction",)
#   param_names        = ()
#   stateful           = False
#   initial_state      = отсутствует
#   required_history_hint = 0                  (уровень записи H.2)
#   implementation_ref =
#       "historical_engine/production_blocks/candle_direction.py::"
#       "CANDLE_DIRECTION_EXECUTOR"
#
# ФОРМУЛА — ровно одна (ТЗ HE-P9 §2.2; HE-P8 §8.3):
#   close = float(context.event.payload["bar"]["close"])
#   open_price = float(context.event.payload["bar"]["open"])
#   if close > open_price:    value = 1.0
#   elif close < open_price:  value = -1.0
#   else:                     value = 0.0   # close == open_price, ТОЧНО
#
# ОБЯЗАТЕЛЬНЫЕ СВОЙСТВА (ТЗ HE-P9 §2.2-2.3; HE-P8 §8.2, §8.3, §8.7):
#   * сравнение ТОЧНОЕ, двойное, БЕЗ epsilon/tolerance/допусков — любой
#     допуск превратил бы классификацию в порог (запрещено ТЗ HE-P9
#     §0.1/§2.2; HE-P4 §9 п.6); никаких вычисляемых порогов;
#   * только текущий BAR_CLOSED; читаются ТОЛЬКО open и close
#     (is_complete, event_time, FIGI, volume, high, low не ожидаются и
#     не читаются); никакой арифметики над double (классификация —
#     сравнение, выход — литеральные константы);
#   * НИКАКОЙ связи с объёмом, диапазоном или телом свечи (значение не
#     изменяется volume_value/bar_range/candle_body — независимые
#     вычислительные переменные одного бара);
#   * никакого сравнения с предыдущими барами (look-ahead/look-back
#     исключены построением — вход только текущее событие);
#   * возвращается ровно {"candle_direction": value}; выход — ОДИН ИЗ
#     ТРЁХ литеральных float: 1.0, 0.0, -1.0 (домен ровно три значения;
#     -0.0, NaN, Inf и любые другие значения НЕВОЗМОЖНЫ ПО ПОСТРОЕНИЮ —
#     литеральные константы, отсутствие -0.0 фиксируется тестами
#     math.copysign на всех трёх ветках);
#   * 0.0 — ТОЛЬКО геометрический класс точного равенства close == open
#     (doji); НЕ воздержание от сделки, НЕ отсутствие сигнала, НЕ
#     разрешение/запрет исполнения (решение принимает DecisionEngine
#     через условия; значение переменной — ВХОД для будущих условий);
#   * никаких параметров и скрытого состояния (stateless; next_state
#     запрещён ядром instance.py:663-668);
#   * никаких часов, случайности, файлов, сети или глобального
#     изменяемого состояния (контракт исполнителя blocks.py:27-39).
#
# ГРАНИЦА ОБЯЗАННОСТИ (HE-P8 §8.6-§8.8; прецедент candle_body.py):
# исполнитель НЕ добавляет альтернативную валидацию всего RuntimeEvent
# — вход уже проверен ядром (payload BAR_CLOSED валидируется ДВАЖДЫ до
# исполнителя: загрузка HE-1 data_source.py и сборка события
# strategy_runtime/events.py: _validate_price -> конечное число > 0.0
# (:118-130); OHLC-геометрия :169-174 — равенства легальны, doji и
# бездиапазонный бар — валидные данные). Guards — ровно ДВА, по
# принятому проекту HE-P8 §8.6:
#   1) event-guard (§8.6.1; ТРЕБУЕМАЯ семантика fail-closed ТЗ HE-P9
#      §2.3 — маркировка входа, НЕ валидация payload; instance.py:601+
#      исполняет блоки на всех событиях, кроме RESET):
#         event_type is not BAR_CLOSED -> BlockExecutionError;
#   2) result-guard (§8.6.2, оборона в глубину):
#         not math.isfinite(value) or value not in (1.0, 0.0, -1.0)
#         -> BlockExecutionError.
#      ФОРМАЛЬНОЕ СВОЙСТВО (документировано честно, ТЗ HE-P9 §2.4 п.15):
#      формула присваивает ТОЛЬКО литеральные константы 1.0/-1.0/0.0,
#      поэтому ветка result-guard'а недостижима НЕ только через
#      валидированный вход ядра (как у bar_range/candle_body), а ЧЕРЕЗ
#      ЛЮБОЙ вход вообще — некорректный результат не может быть
#      произведён ни одной веткой формулы (строже прецедентов, где
#      guard-ветка достижима на синтетическом payload). Дополнительно
#      зафиксировано: проверка `value not in (...)` прошла бы и для
#      -0.0 (числовое равенство -0.0 == 0.0) — -0.0 тем не менее
#      НЕВОЗМОЖЕН, т.к. ни одна ветка формулы не присваивает -0.0;
#      отсутствие -0.0 в выходе доказывается тестами math.copysign на
#      всех трёх ветках (ТЗ HE-P9 §2.4 п.10). NaN/Inf ВХОДА отвергаются
#      UPSTREAM штатным конструктором RuntimeEvent (events.py:118-130)
#      и никогда не достигают исполнителя — эти входы НЕ выдаются за
#      достижимые (ТЗ HE-P9 §2.4 п.15).
#
# НЕ ЯВЛЯЕТСЯ: торговой логикой, сигналом, решением BUY/SELL, фильтром
# или стратегией. candle_direction — детерминированная вычисляемая
# переменная (геометрическая классификация знака разности закрытия и
# открытия текущего бара) для будущих DecisionDefinition; операторы
# сравнения, пороги и торговые условия — отдельные этапы владельца, в
# этот модуль НЕ входят. HE-4 не собирает сырое значение
# candle_direction автоматически (граница как у bar_range/candle_body/
# volume_value, HE-P2 §8.4).
#
# РЕГИСТРАЦИЯ (HE-P8 §8.9; прецеденты HE-P3/HE-P5/HE-P7, публичные
# API) — ЯВНАЯ, владельцем; при импорте модуля НИКАКИЕ реестры не
# создаются и НИКАКАЯ регистрация не выполняется:
#   1) спецификация: BlockRegistry(allow_fixtures=False).register(
#      <запись H.2 HE-P8 §8.10 — ровно 16 ключей _ENTRY_KEYS>);
#   2) исполнитель: register_production_executors(
#      (CANDLE_DIRECTION_EXECUTOR,), executive_registry=...,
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

__all__ = ["CANDLE_DIRECTION_EXECUTOR"]


def _candle_direction_execute(context: BlockExecutionContext) \
        -> BlockExecutionResult:
    """Чистая функция: candle_direction = знак(close - open) текущего
    BAR_CLOSED.

    Только входные данные события; без времени/случайности/сети/файлов/
    глобального состояния (контракт blocks.py:27-36). Состояние не
    читается и не пишется: блок stateless, next_state не возвращается,
    параметры не используются (param_names = ()). Сравнение ТОЧНОЕ,
    без epsilon/допусков; выход — литеральная константа 1.0 / -1.0 /
    0.0 (0.0 — геометрический класс doji, НЕ торговое воздержание;
    ТЗ HE-P9 §0.1). Постороннее событие (не BAR_CLOSED) отвергается
    fail-closed (ТЗ HE-P9 §2.3).
    """
    event_type = context.event.event_type
    if event_type is not RuntimeEventType.BAR_CLOSED:
        raise BlockExecutionError(
            f"candle_direction: событие {event_type.value!r} не является "
            "BAR_CLOSED; исполнитель интерпретирует ТОЛЬКО "
            "валидированные события BAR_CLOSED (fail-closed, "
            "ТЗ HE-P9 §2.3)")
    bar = context.event.payload["bar"]
    close = float(bar["close"])                            # HE-P8 §8.3
    open_price = float(bar["open"])                        # HE-P8 §8.3
    if close > open_price:
        value = 1.0
    elif close < open_price:
        value = -1.0
    else:
        value = 0.0                                        # doji (точно)
    if not math.isfinite(value) or \
            value not in (1.0, 0.0, -1.0):                 # guard (§8.6.2)
        raise BlockExecutionError(
            f"candle_direction: нарушение числового контракта ({value!r})")
    return BlockExecutionResult(outputs={"candle_direction": value})


CANDLE_DIRECTION_EXECUTOR = BlockExecutor(
    block_id="candle_direction",
    block_version="1.0.0",
    outputs=("candle_direction",),
    param_names=(),
    stateful=False,
    execute=_candle_direction_execute,
    description=("candle_direction = знак(close - open): +1.0/0.0/-1.0, "
                 "точное равенство (детерминированная вычисляемая "
                 "переменная; НЕ торговая логика)"),
)
