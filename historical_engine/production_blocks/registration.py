# historical_engine/production_blocks/registration.py
# SAMSUNG V4 — HISTORICAL ENGINE — TASK HE-P1-IMPLEMENTATION.
# PRODUCTION BLOCKEXECUTOR FOUNDATION — ТОНКАЯ ТОЧКА ПОДКЛЮЧЕНИЯ.
#
# РЕЖИМ ПРОЕКТА (без изменений, не нарушается):
# READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE
# ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION
# ACTIVATION. execution_enabled остаётся False; пакет не содержит и не
# может содержать включения исполнения.
#
# НАЗНАЧЕНИЕ (ТЗ HE-P1 §5.1): единственная небольшая функция регистрации,
# через которую будущий владелец подключает НАСТОЯЩИЕ production
# BlockExecutor-реализации к СУЩЕСТВУЮЩИМ публичным контрактам:
#   * исполнитель — существующий frozen dataclass BlockExecutor
#     (strategy_runtime; реализация = экземпляр, подклассов нет);
#   * реестр спецификаций — существующий H.2 BlockRegistry
#     (block_registry.registry; владелец приносит РЕАЛЬНЫЙ реестр);
#   * реестр исполнителей — существующий ExecutiveBlockRegistry
#     (strategy_runtime; владелец приносит существующий экземпляр).
# Регистрация выполняется ИСКЛЮЧИТЕЛЬНО публичным
# ExecutiveBlockRegistry.register — проверка статусов, outputs,
# param_names, stateful и initial_state НЕ дублируется (это
# ответственность ядра, fail-closed цепочка blocks.py).
#
# ЧТО ЭТО НЕ (ТЗ HE-P1 §3/§5.1):
#   * НЕ альтернативный реестр и НЕ собственный lifecycle — пакет не
#     создаёт ни BlockRegistry, ни ExecutiveBlockRegistry;
#   * НЕ торговая логика — ни стратегии, ни сигналов, ни порогов, ни
#     фильтров;
#   * НЕ фиктивный executor — в пакете НЕТ ни одной реализации блоков
#     (первый вычислительный блок — отдельная задача после аудита
#     HE-P2);
#   * НЕ фабрика, НЕ конфигурационный фреймворк, НЕ plugin manager;
#   * НЕ persistence/retry/recovery/checkpoint.
#
# ДЕТЕРМИНИЗМ И БЕЗОПАСНОСТЬ (ТЗ HE-P1 §7): без системного времени,
# случайности (random/uuid/secrets), сети, файловых операций,
# subprocess, брокерских API; без глобального изменяемого состояния
# (модуль не содержит переменных уровня модуля); порядок регистрации —
# ровно как передал владелец; ошибки ядра распространяются без
# проглатывания и без «тихой» замены существующих исполнителей.

from __future__ import annotations

from typing import Sequence

from block_registry.registry import BlockRegistry
from strategy_runtime import BlockExecutor, ExecutiveBlockRegistry

__all__ = [
    "ProductionBlockRegistrationError",
    "register_production_executors",
]


class ProductionBlockRegistrationError(Exception):
    """Типизированная ошибка НЕПРАВИЛЬНОЙ ОБВЯЗКИ (аргументы функции).

    Отражает только misuse самой тонкой функции: неверный тип
    реестров/последовательности. ВСЕ проверки совместимости реализации
    со спецификацией (существование записи, статус, stateful, outputs,
    param_names, повторная регистрация, initial_state) выполняет ядро —
    ExecutiveBlockRegistry.register — своими типизированными отказами
    (ExecutiveBlockRegistrationError / UnsupportedBlock), которые
    распространяются без изменений.
    """

    def __init__(self, message: str, *, reason_code: str) -> None:
        super().__init__(message)
        self.reason_code = reason_code


def register_production_executors(
        executors: Sequence[BlockExecutor], *,
        executive_registry: ExecutiveBlockRegistry,
        specification_registry: BlockRegistry,
) -> ExecutiveBlockRegistry:
    """Регистрация production-исполнителей через СУЩЕСТВУЮЩЕЕ ядро.

    Принимает РОВНО то, что уже существует и принято:
      * executors — tuple/list СУЩЕСТВУЮЩИХ экземпляров BlockExecutor
        (frozen dataclass; НЕ подклассы; никакие новые executor'ы
        пакетом не создаются);
      * executive_registry — СУЩЕСТВУЮЩИЙ ExecutiveBlockRegistry
        владельца (пакет НЕ создаёт реестров);
      * specification_registry — СУЩЕСТВУЮЩИЙ H.2 BlockRegistry
        владельца (реальный реестр спецификаций).

    Каждый исполнитель регистрируется в переданном порядке публичным
    ExecutiveBlockRegistry.register(executor, specification_registry=...)
    — без дублирования каких-либо проверок ядра. Возвращается ТОТ ЖЕ
    executive_registry (готов для VirtualRunConfig.executive_registry;
    следующий шаг подключения — VirtualIntegrationBuilder.build(config)).

    Отказы (fail-closed, без «тихой» замены):
      * неверный тип executive_registry / specification_registry /
        executors — ProductionBlockRegistrationError этой обвязки;
      * все остальные отказы — типизированные отказы ядра
        (UnsupportedBlock: исполнителя/версии нет в реестре
        спецификаций, SPECIFIED ONLY, REGISTERED без
        fixture/implementation_ref; ExecutiveBlockRegistrationError:
        несовместимость stateful/outputs/param_names, повторная
        регистрация, состояние initial_state) — распространяются как
        есть. При отказе в середине последовательности уже
        зарегистрированные ранее исполнители ОСТАЮТСЯ зарегистрированы
        (никакой скрытой замены не существует); владелец собирает
        executive_registry заново на следующей попытке —
        retry/rollback-механика в пакете отсутствует.
    """
    if not isinstance(executive_registry, ExecutiveBlockRegistry):
        raise ProductionBlockRegistrationError(
            "executive_registry: ожидается СУЩЕСТВУЮЩИЙ "
            "ExecutiveBlockRegistry (strategy_runtime); получено "
            f"{type(executive_registry).__name__}",
            reason_code="executive_registry_type")
    if not isinstance(specification_registry, BlockRegistry):
        raise ProductionBlockRegistrationError(
            "specification_registry: ожидается СУЩЕСТВУЮЩИЙ BlockRegistry "
            "(block_registry, H.2); получено "
            f"{type(specification_registry).__name__}",
            reason_code="specification_registry_type")
    if isinstance(executors, (str, bytes)) or \
            not isinstance(executors, (tuple, list)):
        raise ProductionBlockRegistrationError(
            "executors: ожидается tuple/list СУЩЕСТВУЮЩИХ экземпляров "
            f"BlockExecutor; получено {type(executors).__name__}",
            reason_code="executors_type")
    for executor in executors:
        # Единственная содержательная операция — публичный регистр ядра.
        # Проверка совместимости целиком на стороне ядра (fail-closed).
        executive_registry.register(
            executor,
            specification_registry=specification_registry)
    return executive_registry
