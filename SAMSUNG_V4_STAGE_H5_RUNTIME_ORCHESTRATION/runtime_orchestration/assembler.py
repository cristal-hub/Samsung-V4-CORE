# runtime_orchestration/assembler.py
# SAMSUNG V4 — STAGE H.5. RUNTIME ASSEMBLY & EVENT ORCHESTRATION.
# RuntimeAssembler — сборка RuntimeInstance из артефактов H.2/H.3 по
# выбору профиля (ActiveSelection или явное указание) с полным
# использованием принятых проверок (CORRECTION C-1/C-3, ТЗ H.5 §6.4).
#
# ПОРЯДОК assemble() (fail-closed; каждый шаг через ПРИНЯТЫЙ контракт):
#   1) figi/ticker: require_str (<=64) — правила scope H.2; иначе
#      InstrumentIdentityError;
#   2) instrument_id = instruments.require_instrument_id(figi, ticker)
#      [незнакомая пара -> InstrumentIdentityError];
#   3) разрешение стратегии/профиля:
#      a) явный путь: strategy_id+profile_id+profile_version заданы ВСЕ
#         ТРИ (частичная явность = AssemblyError) -> definition/profile
#         из хранилищ (require; ошибки хранилищ -> AssemblyError с
#         причиной);
#      b) путь выбора: selection.current_for_instrument(figi, ticker)
#         [ТОЧНАЯ сигнатура H.2, два аргумента; отсутствие выбора ->
#         NoActiveSelectionError — ПРОБРОС без обёртки];
#         GLOBAL-перекрытие не вызывается отдельным методом: приоритет
#         «INSTRUMENT точное -> последнее GLOBAL» уже реализован в
#         current_for_instrument (log.py:58-71) — дублировать запрещено;
#   4) validated = validate_profile(profile, definition,
#      specification_registry) — ПОЛНАЯ валидация В МОМЕНТ СБОРКИ;
#   5) только путь выбора: согласованность записи выбора со свежей
#      валидацией: record.profile_hash == validated.profile_hash И
#      record.config_hash == validated.config_hash, иначе AssemblyError
#      (защита глубины);
#   6) passport = build_passport(definition, specification_registry);
#      verify_passport(passport, definition, specification_registry)
#      обязателен (быстрый отказ до H.3);
#   7) instance = RuntimeManager.create_instance(...) — ВСЕ проверки
#      H.3 (UnsupportedBlock при неисполнимых блоках и
#      InvalidRuntimeIdentity при конфликте идентичности ПРОБРАСЫВАЮТСЯ);
#   8) RunSpec из фактических хешей; регистрация в run_registry по
#      правилам §6.3.2 (новый id -> register; уже зарегистрированный id
#      -> сверка всех хешей: совпадение = присоединение, расхождение =
#      RunIdentityError);
#   9) instance.initialize() — сборщик возвращает экземпляр в
#      INITIALIZED; start() ВНУТРИ СБОРЩИКА ЗАПРЕЩЁН (CORRECTION C-3:
#      активация — решение отдельного слоя, §7). Сборщик выполняет
#      initialize() ТОЛЬКО на свежесозданном CREATED-экземпляре данной
#      сборки; повторная инициализация RESET-экземпляра сборщиком НЕ
#      выполняется никогда (R-5).
#
# ЗАПРЕТЫ (ТЗ §6.4): Assembler НЕ принимает готовый passport как
# аргумент (только строит), НЕ вычисляет хеши самостоятельно (только из
# артефактов), НЕ меняет lifecycle дальше initialize() на СВОЁМ
# свежесозданном экземпляре (никаких initialize() на чужих/
# существующих экземплярах, никаких start()), НЕ выполняет
# current_global() напрямую, НЕ конструирует instrument_id из строк
# figi/ticker.
#
# БЕЗОПАСНОСТЬ: только stdlib; никаких сетевых/файловых/брокерских
# операций; окружение не читается.

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from active_selection.manager import ActiveSelectionManager
from active_selection.model import SelectionRecord
from block_registry.registry import BlockRegistry
from parameter_profiles.model import ParameterProfile
from parameter_profiles.store import ProfileStore
from parameter_profiles.validate import validate_profile
from strategy_definitions.model import DefinitionDocument
from strategy_definitions.store import DefinitionStore
from strategy_passports.builder import build_passport
from strategy_passports.verify import verify_passport
from validators.require import require_str

from strategy_runtime.blocks import ExecutiveBlockRegistry
from strategy_runtime.instance import RuntimeInstance
from strategy_runtime.manager import RuntimeManager

from .errors import (
    AssemblyError,
    InstrumentIdentityError,
    RunIdentityError,
)
from .instrument_directory import InstrumentDirectory
from .run_registry import (
    ASSEMBLER_VERSION,
    ExecutionRunRegistry,
    RunSpec,
    RunSpecBuilder,
)

_REF_MAX_LEN = 64  # правила scope H.2 (figi/ticker <= 64)


@dataclass(frozen=True)
class AssemblyResult:
    """Итог сборки (ТЗ §6.4)."""

    instance: RuntimeInstance                  # lifecycle_status == INITIALIZED
    run_spec: RunSpec
    instrument_ref: "tuple[str, str]"          # (figi, ticker) — из запроса
    instrument_id: str                         # из InstrumentDirectory
    selection: "SelectionRecord | None"        # если выбор из ActiveSelection


class RuntimeAssembler:
    """Сборщик RuntimeInstance; НЕ активирует экземпляр (CORRECTION
    C-3). Все проверки — ПРИНЯТЫЕ контракты H.2/H.3 (повторное
    использование, не дублирование, ТЗ §3 правило 2)."""

    def __init__(self, *, definitions: DefinitionStore,
                 profiles: ProfileStore,
                 selection: ActiveSelectionManager,
                 specification_registry: BlockRegistry,
                 executive_registry: ExecutiveBlockRegistry,
                 run_registry: ExecutionRunRegistry,
                 instruments: InstrumentDirectory,
                 runtime_manager: Optional[RuntimeManager] = None) -> None:
        """Типовые проверки зависимостей (fail-closed).

        runtime_manager — необязательная программная инъекция
        (прецедент id_generator H.3): по умолчанию сборщик создаёт
        СВОЙ RuntimeManager; инъекция с детерминированным
        SequentialIdGenerator — для воспроизводимых прогонов
        (сценарий 67). Активаций менеджер не выполняет.
        """
        if not isinstance(definitions, DefinitionStore):
            raise AssemblyError(
                "definitions: ожидается DefinitionStore (контракт H.2); "
                f"получено {type(definitions).__name__}")
        if not isinstance(profiles, ProfileStore):
            raise AssemblyError(
                "profiles: ожидается ProfileStore (контракт H.2); "
                f"получено {type(profiles).__name__}")
        if not isinstance(selection, ActiveSelectionManager):
            raise AssemblyError(
                "selection: ожидается ActiveSelectionManager (контракт "
                f"H.2); получено {type(selection).__name__}")
        if not isinstance(specification_registry, BlockRegistry):
            raise AssemblyError(
                "specification_registry: ожидается BlockRegistry "
                f"(контракт H.2); получено "
                f"{type(specification_registry).__name__}")
        if not isinstance(executive_registry, ExecutiveBlockRegistry):
            raise AssemblyError(
                "executive_registry: ожидается ExecutiveBlockRegistry "
                f"(контракт H.3); получено "
                f"{type(executive_registry).__name__}")
        if not isinstance(run_registry, ExecutionRunRegistry):
            raise AssemblyError(
                "run_registry: ожидается ExecutionRunRegistry (ТЗ §6.3); "
                f"получено {type(run_registry).__name__}")
        if not isinstance(instruments, InstrumentDirectory):
            raise AssemblyError(
                "instruments: ожидается InstrumentDirectory (ТЗ §6.2); "
                f"получено {type(instruments).__name__}")
        if runtime_manager is not None and \
                not isinstance(runtime_manager, RuntimeManager):
            raise AssemblyError(
                "runtime_manager: ожидается RuntimeManager (контракт "
                f"H.3) или None; получено {type(runtime_manager).__name__}")
        self._definitions = definitions
        self._profiles = profiles
        self._selection = selection
        self._specification_registry = specification_registry
        self._executive_registry = executive_registry
        self._run_registry = run_registry
        self._instruments = instruments
        self._manager = runtime_manager if runtime_manager is not None \
            else RuntimeManager()

    # --- сборка -------------------------------------------------------------------

    def assemble(self, *, figi: str, ticker: str,
                 execution_run_id: "str | None" = None,
                 strategy_id: "str | None" = None,
                 profile_id: "str | None" = None,
                 profile_version: "str | None" = None,
                 data_source_id: str = "unspecified") -> AssemblyResult:
        """Сборка экземпляра (шаги 1-9 выше; fail-closed).

        data_source_id — необязательный явный идентификатор набора
        данных/источника (Q-04, метаданные RunSpec; по умолчанию
        'unspecified' — отсутствие явного источника фиксируется явно,
        а не подменяется догадкой).
        """
        # 1) figi/ticker — правила scope H.2 (непустая строка <=64).
        try:
            figi = require_str(figi, "figi", max_len=_REF_MAX_LEN,
                               error=InstrumentIdentityError)
            ticker = require_str(ticker, "ticker", max_len=_REF_MAX_LEN,
                                 error=InstrumentIdentityError)
        except InstrumentIdentityError:
            raise
        # 2) instrument_id — ТОЛЬКО из InstrumentDirectory (никакого
        #    конструирования из строк figi/ticker).
        try:
            instrument_id = self._instruments.require_instrument_id(
                figi, ticker)
        except InstrumentIdentityError:
            raise

        # 3) разрешение стратегии/профиля.
        explicit_given = [strategy_id is not None, profile_id is not None,
                          profile_version is not None]
        if all(explicit_given):
            # (3a) явный путь: ВСЕ ТРИ идентификатора. Версия definition
            # определяется ХРАНИЛИЩЕМ: для strategy_id в store
            # обязана существовать РОВНО ОДНА версия (явный путь ТЗ
            # §6.4.3a не фиксирует strategy_version; выбор из многих
            # версий запрещён — fail-closed, никакой "последней").
            try:
                versions = self._definitions.versions_of(strategy_id)
            except Exception as exc:
                raise AssemblyError(
                    f"definitions.versions_of({strategy_id!r}) не "
                    f"пройдена: {type(exc).__name__}: {exc}") from exc
            if len(versions) > 1:
                raise AssemblyError(
                    f"assemble: для {strategy_id!r} зарегистрировано "
                    f"несколько версий {versions!r}; явный путь не "
                    "фиксирует strategy_version — выбор за владельцем "
                    "(fail-closed: молчаливый выбор версии запрещён, "
                    "ТЗ §6.4.3a)")
            resolved_strategy_version = versions[0] if versions else None
            try:
                definition = self._definitions.require(
                    strategy_id, resolved_strategy_version)
            except Exception as exc:
                raise AssemblyError(
                    f"definitions.require({strategy_id!r}:"
                    f"{resolved_strategy_version!r}) не пройдена: "
                    f"{type(exc).__name__}: {exc}") from exc
            try:
                profile = self._profiles.require(
                    strategy_id, profile_id, profile_version)
            except Exception as exc:
                raise AssemblyError(
                    f"profiles.require({strategy_id!r}:{profile_id!r}:"
                    f"{profile_version!r}) не пройдена: "
                    f"{type(exc).__name__}: {exc}") from exc
            record: "SelectionRecord | None" = None
        elif any(explicit_given):
            # Частичная явность (два из трёх или один) — AssemblyError.
            missing = [name for name, given in
                       (("strategy_id", strategy_id is not None),
                        ("profile_id", profile_id is not None),
                        ("profile_version", profile_version is not None))
                       if not given]
            raise AssemblyError(
                "assemble: частичная явность запрещена (ТЗ §6.4.3a): "
                f"заданы не ВСЕ ТРИ идентификатора; отсутствуют: "
                + ", ".join(missing))
        else:
            # (3b) путь выбора: ТОЧНАЯ сигнатура H.2 — ровно (figi,
            # ticker); отсутствие выбора -> NoActiveSelectionError
            # ПРОБРОС без обёртки. Приоритет «INSTRUMENT точное ->
            # последнее GLOBAL» реализован контрактом H.2 ВНУТРИ
            # current_for_instrument (log.py:58-71); отдельного вызова
            # current_global() сборщик не выполняет.
            record = self._selection.current_for_instrument(figi, ticker)
            try:
                definition = self._definitions.require(
                    record.strategy_id, record.strategy_version)
            except Exception as exc:
                raise AssemblyError(
                    f"definitions.require({record.strategy_id!r}:"
                    f"{record.strategy_version!r}) не пройдена: "
                    f"{type(exc).__name__}: {exc}") from exc
            try:
                profile = self._profiles.require(
                    record.strategy_id, record.profile_id,
                    record.profile_version)
            except Exception as exc:
                raise AssemblyError(
                    f"profiles.require({record.strategy_id!r}:"
                    f"{record.profile_id!r}:"
                    f"{record.profile_version!r}) не пройдена: "
                    f"{type(exc).__name__}: {exc}") from exc

        # 4) ПОЛНАЯ валидация профиля В МОМЕНТ СБОРки (прецедент
        #    activate()); ошибки валидации — AssemblyError с причиной.
        try:
            validated = validate_profile(profile, definition,
                                         self._specification_registry)
        except Exception as exc:
            raise AssemblyError(
                f"validate_profile({profile.profile_id!r}:"
                f"{profile.profile_version!r}) против definition "
                f"{definition.strategy_id!r}:"
                f"{definition.strategy_version!r} не пройдена: "
                f"{type(exc).__name__}: {exc}") from exc

        # 5) только путь выбора: защита глубины записи выбора.
        if record is not None:
            if record.profile_hash != validated.profile_hash or \
                    record.config_hash != validated.config_hash:
                raise AssemblyError(
                    "запись выбора "
                    f"{record.selection_id!r} не согласована со свежей "
                    "валидацией (защита глубины, ТЗ §6.4.5): "
                    f"profile_hash записи {record.profile_hash[:12]}... "
                    f"!= validated {validated.profile_hash[:12]}... или "
                    f"config_hash записи {record.config_hash[:12]}... "
                    f"!= validated {validated.config_hash[:12]}... "
                    "(устаревшая/подменённая запись выбора)")

        # 6) паспорт строится ЗАНОВО из definition+реестра (никаких
        #    «принесённых» паспортов); verify_passport обязателен
        #    (быстрый отказ до H.3).
        try:
            passport = build_passport(definition,
                                      self._specification_registry)
        except Exception as exc:
            raise AssemblyError(
                f"build_passport({definition.strategy_id!r}:"
                f"{definition.strategy_version!r}) не пройдена: "
                f"{type(exc).__name__}: {exc}") from exc
        try:
            verify_passport(passport, definition,
                            self._specification_registry)
        except Exception as exc:
            raise AssemblyError(
                f"verify_passport({passport.passport_sha256[:12]}...) "
                f"не пройдена: {type(exc).__name__}: {exc}") from exc

        # 7) создание экземпляра — ТОЛЬКО принятый
        #    RuntimeManager.create_instance; ВСЕ проверки H.3
        #    (UnsupportedBlock, InvalidRuntimeIdentity,
        #    PassportValidationError, DefinitionProfileMismatch)
        #    ПРОБРАСЫВАЮТСЯ как есть.
        resolved_run_id = execution_run_id \
            if execution_run_id is not None \
            else self._run_registry.generate_execution_run_id()
        instance = self._manager.create_instance(
            definition=definition,
            profile=profile,
            passport=passport,
            specification_registry=self._specification_registry,
            executive_registry=self._executive_registry,
            instrument_id=instrument_id,
            execution_run_id=resolved_run_id,
        )

        # 8) RunSpec ТОЛЬКО из фактических хешей артефактов (никаких
        #    самостоятельных вычислений); сборка через RunSpecBuilder
        #    (ТЗ §6.3); регистрация/присоединение по правилам §6.3.2
        #    (CORRECTION C-7).
        run_spec = RunSpecBuilder.build(
            execution_run_id=resolved_run_id,
            strategy_id=definition.strategy_id,
            strategy_version=definition.strategy_version,
            definition_sha256=definition.definition_sha256(),
            profile_id=profile.profile_id,
            profile_version=profile.profile_version,
            profile_hash=validated.profile_hash,
            config_hash=validated.config_hash,
            passport_sha256=passport.passport_sha256,
            block_catalog_sha256=self._specification_registry
            .catalog_sha256(),
            assembler_version=ASSEMBLER_VERSION,
            data_source_id=data_source_id,
            created_at_utc=self._run_registry.created_at_utc_metadata(),
        )
        try:
            self._run_registry.register(run_spec)
        except RunIdentityError:
            raise

        # 9) initialize() ТОЛЬКО на свежесозданном CREATED-экземпляре
        #    данной сборки; start() ЗАПРЕЩЁН (CORRECTION C-3/R-5).
        if instance.lifecycle_status.value != "CREATED":
            raise AssemblyError(
                f"assemble: ожидается свежесозданный экземпляр "
                f"(CREATED); получено {instance.lifecycle_status.value} "
                "(fail-closed: сборщик не переинициализирует чужие "
                "экземпляры)")
        instance.initialize()

        return AssemblyResult(
            instance=instance,
            run_spec=run_spec,
            instrument_ref=(figi, ticker),
            instrument_id=instrument_id,
            selection=record,
        )
