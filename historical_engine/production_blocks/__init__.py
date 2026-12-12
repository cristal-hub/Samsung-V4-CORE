# historical_engine/production_blocks/__init__.py
# SAMSUNG V4 — HISTORICAL ENGINE — TASK HE-P1-IMPLEMENTATION.
# PRODUCTION BLOCKEXECUTOR FOUNDATION — публичная точка подключения.
#
# РЕЖИМ ПРОЕКТА (без изменений, не нарушается):
# READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE
# ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION
# ACTIVATION. execution_enabled остаётся False (HE-3).
#
# ПУБЛИЧНЫЙ API ПАКЕТА (ТЗ HE-P1 §5.1 — минимальный):
#   register_production_executors(executors, *,
#       executive_registry, specification_registry)
#     -> ExecutiveBlockRegistry
#
#   Единственная небольшая функция регистрации: принимает СУЩЕСТВУЮЩИЕ
#   экземпляры BlockExecutor (strategy_runtime), СУЩЕСТВУЮЩИЙ
#   ExecutiveBlockRegistry и РЕАЛЬНЫЙ H.2 BlockRegistry владельца и
#   регистрирует исполнителей публичным ExecutiveBlockRegistry.register
#   — все проверки совместимости (статусы, outputs, param_names,
#   stateful, initial_state) выполняет ядро, обвязка их НЕ дублирует.
#
# СХЕМА ПОДКЛЮЧЕНИЯ (без изменения защищённых модулей):
#   1) спецификация блока — запись владельческого каталога H.2 со
#      статусом >= IMPLEMENTED и implementation_ref
#      (см. 01_DOCUMENTATION/.../PRODUCTION_BLOCK_CATALOG.md);
#   2) реализация — экземпляр BlockExecutor владельца;
#   3) регистрация — register_production_executors(...) против
#      ExecutiveBlockRegistry владельца;
#   4) подключение — VirtualRunConfig.specification_registry /
#      executive_registry (HE-3) -> RuntimeAssembler ->
#      RuntimeInstance._resolve_executors (без изменения RuntimeInstance).
#
# ГРАНИЦЫ ПАКЕТА (закреплены тестами historical_engine/tests/
# test_hep1_production_blocks.py):
#   * НЕТ ни одной реализации блоков (никаких фиктивных/нейтральных
#     executor'ов; первый вычислительный блок — HE-P2 после аудита);
#   * НЕТ собственной торговой логики, сигналов, порогов, фильтров;
#   * НЕТ альтернативных реестров/lifecycle (пакет не вызывает ни
#     BlockRegistry(...), ни ExecutiveBlockRegistry(...));
#   * НЕТ импортов decision_engine / decision_stream /
#     signal_interpretation / risk_gate / virtual_position /
#     virtual_execution / audit_ledger / execution_audit_glue /
#     runtime_orchestration / historical_engine (только
#     strategy_runtime, block_registry и stdlib typing);
#   * НЕТ системного времени, случайности, сети, файловых операций,
#     subprocess, брокерских API, глобального изменяемого состояния,
#     persistence/retry/recovery/checkpoint.

from .registration import (
    ProductionBlockRegistrationError,
    register_production_executors,
)

__all__ = [
    "ProductionBlockRegistrationError",
    "register_production_executors",
]
