# runtime_orchestration/__init__.py
# SAMSUNG V4 — STAGE H.5. RUNTIME ASSEMBLY & EVENT ORCHESTRATION.
# Публичный API слоя оркестрации (ТЗ H.5 §10.1).
#
# САМОБОРОТ ЗАВИСИМОСТЕЙ (fail-closed): пакет кладётся в КОРЕНЬ рядом с
# candidate/ и Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/ (ТЗ §3 правило 8);
# импорты H.2/H.3 — абсолютные (прецедент H.3). Перед импортом
# подмодулей выполняется детерминированный поиск принятых баз по
# предкам каталога пакета (тот же трёхраскладочный поиск, что и в
# conftest, — прецедент H.3 conftest.py): если validators/strategy_
# runtime/runtime_test_blocks ещё не импортируемы, каталоги базы H.2 и
# поставки H.3 добавляются в sys.path. Никакого чтения окружения;
# никакой подмены принятых контрактов.
#
# НАЗНАЧЕНИЕ: соединить принятые H.2 (Definition/Profile/Passport/
# BlockRegistry/ActiveSelection) и H.3 (RuntimeManager/
# RuntimeInstance/RuntimeEvent) в исполняемую цепочку:
#   выбор (figi, ticker) -> идентификация инструмента -> сборка
#   экземпляра -> явная инициализация -> ЯВНАЯ активация ->
#   детерминированная последовательная доставка событий ->
#   изолированное исполнение -> (RESET_REQUESTED) -> RESET ->
#   ЯВНАЯ повторная инициализация -> ЯВНАЯ повторная активация ->
#   продолжение -> trace/snapshot.
#
# ГРАНИЦЫ: H.5 — связующий инфраструктурный слой, а не торговый движок:
# нет Decision Engine, Portfolio/Risk/Position/Order, брокерского
# исполнения, сети, исторического загрузчика и Backtest Engine;
# никакой торговой логики и оптимизации стратегий (ТЗ §2.2/§3).
#
# ЗАПРЕТЫ (ТЗ §0): NO AUTOMATIC LIFECYCLE TRANSITIONS (сборка не
# активирует; диспетчер/цикл не выполняют initialize()/start()/reset());
# NO EVENT BUFFERING BETWEEN BATCHES (никакой скрытой очереди —
# политика R-1); FAIL-CLOSED EVERYWHERE; DETERMINISM ONLY; NO THREADS /
# NO ASYNC; только stdlib.
#
# БЕЗОПАСНОСТЬ: только stdlib; никаких сетевых/файловых/брокерских
# операций; окружение не читается.

from __future__ import annotations

import importlib.util
import os
import sys

__version__ = "1.0.0"

# Модули принятых баз, импортируемые подмодулями пакета напрямую.
_REQUIRED_BASE_MODULES = ("validators", "strategy_runtime",
                          "runtime_test_blocks")

# Раскладки принятой базы H.2 (прецедент трёхраскладочного поиска
# conftest H.3) и поставки H.3.
_H2_LAYOUTS = (
    ("Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED", None),
    ("Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED",
     "SAMSUNG_V4_STAGE_H2_STRATEGY_PROFILES_AND_REGISTRY"),
    ("Samsung_V4_STAGE_H2",
     "SAMSUNG_V4_STAGE_H2_STRATEGY_PROFILES_AND_REGISTRY"),
)
_H3_LAYOUTS = (
    ("Samsung_V4_STAGE_H3", "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME"),
    ("SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME", None),
)


def _module_importable(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _search_base_roots(start_dir: str) -> "tuple[str | None, str | None]":
    """Детерминированный поиск корней базы H.2 и поставки H.3 по
    предкам каталога пакета (до 8 уровней; никакой автоматики свыше)."""
    h2_root = None
    h3_root = None
    current = start_dir
    for _ in range(8):
        if h2_root is None:
            for top, nested in _H2_LAYOUTS:
                candidate = os.path.join(current, top)
                if nested is not None:
                    candidate = os.path.join(candidate, nested)
                if os.path.isfile(os.path.join(
                        candidate, "strategy_definitions", "model.py")) \
                        and os.path.isfile(os.path.join(
                            candidate, "validators", "canonical.py")):
                    h2_root = candidate
                    break
        if h3_root is None:
            for top, nested in _H3_LAYOUTS:
                candidate = os.path.join(current, top)
                if nested is not None:
                    candidate = os.path.join(candidate, nested)
                if os.path.isfile(os.path.join(
                        candidate, "strategy_runtime", "__init__.py")) \
                        and os.path.isfile(os.path.join(
                            candidate, "runtime_test_blocks",
                            "__init__.py")):
                    h3_root = candidate
                    break
        if h2_root is not None and h3_root is not None:
            break
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return h2_root, h3_root


def _bootstrap_base_paths() -> "tuple[str | None, str | None]":
    """Гарантировать импортируемость принятых баз H.2/H.3.

    Возвращает (h2_root, h3_root); любое из значений может быть None,
    если соответствующая база уже доступна через sys.path (например,
    conftest H.3 настроил пути раньше).
    """
    if all(_module_importable(name) for name in _REQUIRED_BASE_MODULES):
        return None, None
    package_dir = os.path.dirname(os.path.abspath(__file__))
    h2_root, h3_root = _search_base_roots(package_dir)
    missing = [name for name in _REQUIRED_BASE_MODULES
               if not _module_importable(name)]
    if missing:
        if h2_root is not None and h2_root not in sys.path:
            sys.path.insert(0, h2_root)
        if h3_root is not None and h3_root not in sys.path:
            sys.path.insert(0, h3_root)
        still_missing = [name for name in _REQUIRED_BASE_MODULES
                         if not _module_importable(name)]
        if still_missing:
            raise ImportError(
                "runtime_orchestration: принятые базы не найдены рядом с "
                f"пакетом ({package_dir}); отсутствуют модули: "
                + ", ".join(still_missing)
                + " (fail-closed: ожидается раскладка <корень>/"
                "runtime_orchestration рядом с "
                "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/ и "
                "Samsung_V4_STAGE_H3/)")
    return h2_root, h3_root


_H2_ROOT_FOUND, _H3_ROOT_FOUND = _bootstrap_base_paths()

from .errors import (  # noqa: E402
    DISPATCH_REASON_AMBIGUOUS_TARGET,
    DISPATCH_REASON_NO_ACTIVE_TARGET,
    DISPATCH_REASON_NO_INSTANCE_FOR_KEY,
    AmbiguousDispatchError,
    AssemblyError,
    BarSourceError,
    DispatchError,
    InstrumentIdentityError,
    OrchestrationStateError,
    RunIdentityError,
    RunNotFoundError,
    RuntimeOrchestrationError,
)
from .instrument_directory import InstrumentDirectory  # noqa: E402
from .run_registry import (  # noqa: E402
    ASSEMBLER_VERSION,
    ExecutionRunRegistry,
    RunSpec,
    RunSpecBuilder,
)
from .assembler import AssemblyResult, RuntimeAssembler  # noqa: E402
from .lifecycle_controller import (  # noqa: E402
    ActivationResult,
    ReinitializeResult,
    RuntimeLifecycleController,
)
from .dispatcher import (  # noqa: E402
    REASON_CODES,
    REASON_CODE_H3_REJECTED,
    REASON_CODE_OK,
    DispatchOutcome,
    EventDispatcher,
)
from .event_loop import (  # noqa: E402
    EventLoopResult,
    SequentialEventLoop,
    deterministic_stream_merge,
)
from .bar_source import InMemoryBarSource  # noqa: E402

__all__ = [
    # errors (§6.1)
    "RuntimeOrchestrationError",
    "InstrumentIdentityError",
    "AssemblyError",
    "RunIdentityError",
    "RunNotFoundError",
    "DispatchError",
    "AmbiguousDispatchError",
    "BarSourceError",
    "OrchestrationStateError",
    "DISPATCH_REASON_NO_INSTANCE_FOR_KEY",
    "DISPATCH_REASON_NO_ACTIVE_TARGET",
    "DISPATCH_REASON_AMBIGUOUS_TARGET",
    # instrument identity (§6.2, CORRECTION C-1)
    "InstrumentDirectory",
    # run identity (§6.3, CORRECTION C-7)
    "RunSpec",
    "RunSpecBuilder",
    "ExecutionRunRegistry",
    "ASSEMBLER_VERSION",
    # assembler (§6.4)
    "RuntimeAssembler",
    "AssemblyResult",
    # lifecycle controller (§7, CORRECTION C-3/R-5)
    "RuntimeLifecycleController",
    "ActivationResult",
    "ReinitializeResult",
    # dispatcher (§8.4, CORRECTION T-2/R-6)
    "EventDispatcher",
    "DispatchOutcome",
    "REASON_CODES",
    "REASON_CODE_OK",
    "REASON_CODE_H3_REJECTED",
    # event loop (§8.3, CORRECTION T-1/T-2/T-2.1)
    "SequentialEventLoop",
    "EventLoopResult",
    "deterministic_stream_merge",
    # bar source (§8.5)
    "InMemoryBarSource",
]
