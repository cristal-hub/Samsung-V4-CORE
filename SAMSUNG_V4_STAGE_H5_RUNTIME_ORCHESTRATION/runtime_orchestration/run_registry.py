# runtime_orchestration/run_registry.py
# SAMSUNG V4 — STAGE H.5. RUNTIME ASSEMBLY & EVENT ORCHESTRATION.
# RunSpec + ExecutionRunRegistry — документ идентичности прогона и
# write-once реестр прогонов (ТЗ H.5 §6.3; CORRECTION C-7).
#
# ПРАВИЛА (ТЗ §6.3):
#   * execution_run_id уникален в реестре; повторная регистрация
#     РАЗНЫХ хешей под тем же id — RunIdentityError;
#   * прогон = группа экземпляров (семантика H.3: ключ уникальности
#     экземпляра четырёхсоставный, один execution_run_id может нести
#     экземпляры на нескольких инструментах): сборка второго и
#     последующих экземпляров ПОД УЖЕ ЗАРЕГИСТРИРОВАННЫЙ
#     execution_run_id не повторно регистрирует RunSpec, а
#     ПРИСОЕДИНЯЕТСЯ — сверка ВСЕХ hash-поля новой сборки
#     (definition_sha256, profile_hash, config_hash, passport_sha256,
#     block_catalog_sha256) с зарегистрированным RunSpec; полное
#     совпадение -> присоединение; любое расхождение -> RunIdentityError;
#   * RunSpec собирается ТОЛЬКО из фактических артефактов (шаг 8 §6.4);
#   * run_spec_sha256 детерминирован и не зависит от created_at_utc
#     (прецедент profile_hash H.2: identity_payload без метаданных);
#   * дамп write-once: повторный save_directory в тот же каталог —
#     отказ (PersistenceError через принятый примитив H.2).
#
# ЕДИНСТВЕННАЯ ТОЧКА СИСТЕМНОГО ВРЕМЕНИ (ТЗ §3 правило 4): функция
# метаданных metadata_now_utc() этого модуля (прецедент
# active_selection/log.py now_utc_iso); в исполнении НЕ участвует.
#
# БЕЗОПАСНОСТЬ: только stdlib; никаких сетевых/брокерских операций;
# файловые операции — ТОЛЬКО через принятый validators.persistence H.2.

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from validators.canonical import canonical_sha256
from validators.ids import SEMVER_PATTERN, require_iso_utc
from validators.immutability import deep_freeze
from validators.persistence import (
    CONTENT_SHA256_KEY,
    load_json_file,
    stamp_document,
    verify_document_stamp,
    write_document_once,
)

from strategy_runtime.identity import HEX64_PATTERN
from validators.ids import ID_PATTERN


from .errors import RunIdentityError, RunNotFoundError

# Версия сборщика H.5, фиксируемая в RunSpec (семвер).
ASSEMBLER_VERSION = "1.0.0"

# Суффикс имени файла дампа RunSpec.
_RUN_SPEC_FILE_SUFFIX = ".run_spec.json"

# Поля RunSpec, образующие идентичность прогона (без created_at_utc —
# метаданные; прецедент profile_hash H.2).
_IDENTITY_FIELDS = (
    "execution_run_id",
    "strategy_id",
    "strategy_version",
    "definition_sha256",
    "profile_id",
    "profile_version",
    "profile_hash",
    "config_hash",
    "passport_sha256",
    "block_catalog_sha256",
    "assembler_version",
    "data_source_id",
)

# Хеш-поля, сверяемые при присоединении под зарегистрированный прогон
# (ТЗ §6.3.2; CORRECTION C-7).
_HASH_FIELDS = (
    "definition_sha256",
    "profile_hash",
    "config_hash",
    "passport_sha256",
    "block_catalog_sha256",
)

# Поля-идентификаторы, сверяемые при присоединении сверх хешей
# (profile_hash/definition_sha256 покрывают их логически; сверка
# явная — fail-closed).
_IDENTITY_NAME_FIELDS = (
    "strategy_id",
    "strategy_version",
    "profile_id",
    "profile_version",
)

RunSpecIdGenerator = Callable[[], str]


def _require_hex64(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not HEX64_PATTERN.match(value):
        raise RunIdentityError(
            f"{field_name}: ожидается SHA-256 hexdigest (64 hex-"
            f"символа); получено {value!r}")
    return value


@dataclass(frozen=True)
class RunSpec:
    """Документ идентичности прогона (ТЗ §6.3; frozen).

    Сборка — через RunSpecBuilder (в модульном контракте); прямой
    конструктор тоже провалидирован __post_init__ (fail-closed):
    частично валидный RunSpec не существует.
    """

    execution_run_id: str            # snake_case, валидация как в H.3
    strategy_id: str
    strategy_version: str
    definition_sha256: str           # hex64
    profile_id: str
    profile_version: str
    profile_hash: str                # hex64 (из ValidatedProfile)
    config_hash: str                 # hex64 (из ValidatedProfile/Stage A)
    passport_sha256: str             # hex64
    block_catalog_sha256: str        # hex64
    assembler_version: str           # семвер сборщика H.5
    data_source_id: str              # идентификатор набора данных (Q-04)
    created_at_utc: str              # метаданные (НЕ входит в identity)

    def __post_init__(self) -> None:
        if not isinstance(self.execution_run_id, str) or \
                not ID_PATTERN.match(self.execution_run_id):
            raise RunIdentityError(
                "execution_run_id: ожидается snake_case идентификатор "
                "^[a-z][a-z0-9_]{2,63}$ (валидация как в H.3 "
                f"identity.py); получено {self.execution_run_id!r}")
        if not isinstance(self.strategy_id, str) or \
                not ID_PATTERN.match(self.strategy_id):
            raise RunIdentityError(
                "strategy_id: ожидается snake_case идентификатор "
                f"(паттерн H.2/H.3); получено {self.strategy_id!r}")
        if not isinstance(self.strategy_version, str) or \
                not SEMVER_PATTERN.match(self.strategy_version):
            raise RunIdentityError(
                f"strategy_version: ожидается строгая SemVer "
                f"'MAJOR.MINOR.PATCH'; получено {self.strategy_version!r}")
        for field_name in _HASH_FIELDS:
            _require_hex64(getattr(self, field_name), field_name)
        if not isinstance(self.profile_id, str) or \
                not ID_PATTERN.match(self.profile_id):
            raise RunIdentityError(
                "profile_id: ожидается snake_case идентификатор "
                f"(паттерн H.2/H.3); получено {self.profile_id!r}")
        if not isinstance(self.profile_version, str) or \
                not SEMVER_PATTERN.match(self.profile_version):
            raise RunIdentityError(
                f"profile_version: ожидается строгая SemVer "
                f"'MAJOR.MINOR.PATCH'; получено {self.profile_version!r}")
        if not isinstance(self.assembler_version, str) or \
                not SEMVER_PATTERN.match(self.assembler_version):
            raise RunIdentityError(
                f"assembler_version: ожидается строгая SemVer; получено "
                f"{self.assembler_version!r}")
        if not isinstance(self.data_source_id, str) or \
                not self.data_source_id.strip() or \
                len(self.data_source_id) > 128:
            raise RunIdentityError(
                "data_source_id: ожидается непустая строка до 128 "
                f"символов; получено {self.data_source_id!r}")
        # created_at_utc — метаданные: строгая ISO-8601 UTC-метка.
        require_iso_utc(self.created_at_utc, "created_at_utc",
                        error=RunIdentityError)

    def identity_payload(self) -> "dict[str, Any]":
        """Идентичность прогона БЕЗ created_at_utc (прецедент
        profile_hash H.2: метаданные не входят в hash)."""
        return {name: getattr(self, name) for name in _IDENTITY_FIELDS}

    def run_spec_sha256(self) -> str:
        """Детерминированный SHA-256 идентичности (не зависит от
        created_at_utc)."""
        return canonical_sha256(self.identity_payload())

    def as_dict(self) -> "dict[str, Any]":
        """Независимая JSON-совместимая копия (для write-once дампа)."""
        payload = self.identity_payload()
        payload["created_at_utc"] = self.created_at_utc
        return payload


class RunSpecBuilder:
    """Единственная точка сборки RunSpec (ТЗ §6.3: «сборка только через
    RunSpecBuilder (внутри модуля)»).

    Валидация выполняется конструктором RunSpec (__post_init__):
    частично валидный RunSpec не существует (fail-closed).
    """

    @staticmethod
    def build(*, execution_run_id: str, strategy_id: str,
              strategy_version: str, definition_sha256: str,
              profile_id: str, profile_version: str, profile_hash: str,
              config_hash: str, passport_sha256: str,
              block_catalog_sha256: str,
              assembler_version: str = ASSEMBLER_VERSION,
              data_source_id: str,
              created_at_utc: str) -> RunSpec:
        return RunSpec(
            execution_run_id=execution_run_id,
            strategy_id=strategy_id,
            strategy_version=strategy_version,
            definition_sha256=definition_sha256,
            profile_id=profile_id,
            profile_version=profile_version,
            profile_hash=profile_hash,
            config_hash=config_hash,
            passport_sha256=passport_sha256,
            block_catalog_sha256=block_catalog_sha256,
            assembler_version=assembler_version,
            data_source_id=data_source_id,
            created_at_utc=created_at_utc,
        )


def _default_run_id() -> str:
    """Генератор по умолчанию: uuid4-based 'run_<hex>'.

    Удовлетворяет ID_PATTERN (^[a-z][a-z0-9_]{2,63}$); случайность
    затрагивает ТОЛЬКО идентификацию прогона (прецедент
    make_uuid_runtime_instance_id H.3). Допускается детерминированный
    последовательный генератор — программная инъекция, без чтения
    окружения (прецедент SequentialIdGenerator H.3).
    """
    return "run_" + uuid.uuid4().hex[:24]


class ExecutionRunRegistry:
    """Write-once реестр прогонов (ТЗ §6.3; CORRECTION C-7)."""

    def __init__(self, *,
                 id_generator: RunSpecIdGenerator | None = None) -> None:
        self._id_generator: RunSpecIdGenerator = \
            id_generator or _default_run_id
        self._specs: "dict[str, RunSpec]" = {}

    # --- генерация идентификатора ------------------------------------------------

    def generate_execution_run_id(self) -> str:
        """Новый execution_run_id инъекцируемого генератора
        (детерминированный генератор — для воспроизводимых прогонов)."""
        candidate = self._id_generator()
        if not isinstance(candidate, str) or \
                not ID_PATTERN.match(candidate):
            raise RunIdentityError(
                "id_generator: сгенерированный execution_run_id не "
                "удовлетворяет паттерну ^[a-z][a-z0-9_]{2,63}$; "
                f"получено {candidate!r}")
        return candidate

    def created_at_utc_metadata(self) -> str:
        """Метаданная момента регистрации (ЕДИНСТВЕННАЯ точка
        системного времени Stage H.5 — metadata_now_utc этого модуля,
        ТЗ §3 правило 4); в run_spec_sha256 НЕ входит."""
        return metadata_now_utc()

    # --- регистрация / присоединение ---------------------------------------------

    def register(self, spec: RunSpec) -> str:
        """Регистрация RunSpec; уникальность execution_run_id.

        Идентичный spec под тем же id — присоединение без второй записи
        (idempotent attach, CORRECTION C-7, сценарий 16); РАЗНЫЕ хеши
        или расхождение идентифицирующих полей — RunIdentityError
        (подмешивание другого definition/profile/каталога под
        существующий прогон запрещено, сценарии 10/17).
        """
        if not isinstance(spec, RunSpec):
            raise RunIdentityError(
                "register: ожидается RunSpec; получено "
                f"{type(spec).__name__}")
        if not isinstance(spec.execution_run_id, str) or \
                not ID_PATTERN.match(spec.execution_run_id):
            raise RunIdentityError(
                "register: execution_run_id не удовлетворяет паттерну "
                f"^[a-z][a-z0-9_]{{2,63}}$; получено "
                f"{spec.execution_run_id!r}")
        existing = self._specs.get(spec.execution_run_id)
        if existing is None:
            self._specs[spec.execution_run_id] = spec
            return spec.execution_run_id
        if self._equivalent(existing, spec):
            return spec.execution_run_id
        differing = self._first_difference(existing, spec)
        raise RunIdentityError(
            f"execution_run_id {spec.execution_run_id!r} уже "
            "зарегистрирован с другим составом артефактов; расхождение "
            f"в поле {differing!r} (подмешивание другого "
            "definition/profile/каталога под существующий прогон "
            "запрещено, ТЗ §6.3.2)")

    @staticmethod
    def _equivalent(existing: RunSpec, spec: RunSpec) -> bool:
        """Полное совпадение всех hash-полей и идентифицирующих полей
        (ТЗ §6.3.2: сверка ВСЕХ hash-полей новой сборки)."""
        for field_name in _HASH_FIELDS + _IDENTITY_NAME_FIELDS:
            if getattr(existing, field_name) != getattr(spec, field_name):
                return False
        return True

    @staticmethod
    def _first_difference(existing: RunSpec, spec: RunSpec) -> str:
        for field_name in _HASH_FIELDS + _IDENTITY_NAME_FIELDS:
            if getattr(existing, field_name) != getattr(spec, field_name):
                return field_name
        return "execution_run_id"

    # --- запросы -----------------------------------------------------------------

    def require(self, execution_run_id: str) -> RunSpec:
        spec = self._specs.get(execution_run_id)
        if spec is None:
            raise RunNotFoundError(
                f"execution_run_id {execution_run_id!r} не "
                "зарегистрирован (fail-closed: прогон не существует)")
        return spec

    def has(self, execution_run_id: str) -> bool:
        return execution_run_id in self._specs

    def count(self) -> int:
        return len(self._specs)

    def snapshot(self) -> Mapping[str, Mapping[str, Any]]:
        """Read-only deep-frozen копия реестра
        {execution_run_id: payload}."""
        payload = {
            execution_run_id: spec.as_dict()
            for execution_run_id, spec in sorted(self._specs.items())
        }
        return deep_freeze(payload)

    # --- write-once дамп ------------------------------------------------------------

    def save_directory(self, directory: str) -> "list[str]":
        """Write-once дамп всех RunSpec через принятый
        validators.persistence H.2 (штамп content_sha256 на каждом
        документе; повторная запись в тот же каталог — PersistenceError).
        """
        written: "list[str]" = []
        for execution_run_id in sorted(self._specs):
            spec = self._specs[execution_run_id]
            target = write_document_once(
                stamp_document(spec.as_dict()), directory,
                f"{execution_run_id}{_RUN_SPEC_FILE_SUFFIX}")
            written.append(target)
        return written

    @classmethod
    def load_directory(cls, directory: str) -> "ExecutionRunRegistry":
        """Восстановление реестра из каталога дампа (fail-closed).

        Каждый файл проверяется штампом целостности
        (verify_document_stamp); повреждённый документ отклоняется.
        """
        import os

        if not isinstance(directory, str) or not directory.strip():
            raise RunIdentityError(
                "directory: непустой путь каталога требуется")
        if not os.path.isdir(directory):
            raise RunNotFoundError(
                f"каталог дампа {directory!r} не существует "
                "(fail-closed)")
        registry = cls()
        names = sorted(name for name in os.listdir(directory)
                       if name.endswith(_RUN_SPEC_FILE_SUFFIX))
        for name in names:
            data = load_json_file(os.path.join(directory, name))
            verify_document_stamp(data)
            data.pop(CONTENT_SHA256_KEY, None)
            unknown = sorted(set(data) - set(_IDENTITY_FIELDS)
                             - {"created_at_utc"})
            if unknown:
                raise RunIdentityError(
                    f"{name}: неизвестные поля RunSpec (fail-closed): "
                    + ", ".join(unknown))
            spec = RunSpecBuilder.build(
                execution_run_id=data["execution_run_id"],
                strategy_id=data["strategy_id"],
                strategy_version=data["strategy_version"],
                definition_sha256=data["definition_sha256"],
                profile_id=data["profile_id"],
                profile_version=data["profile_version"],
                profile_hash=data["profile_hash"],
                config_hash=data["config_hash"],
                passport_sha256=data["passport_sha256"],
                block_catalog_sha256=data["block_catalog_sha256"],
                assembler_version=data["assembler_version"],
                data_source_id=data["data_source_id"],
                created_at_utc=data["created_at_utc"],
            )
            registry.register(spec)
        return registry


def metadata_now_utc() -> str:
    """Текущий момент UTC (ISO-8601) — ЕДИНСТВЕННАЯ точка системного
    времени Stage H.5 (ТЗ §3 правило 4; прецедент
    active_selection/log.py now_utc_iso). ТОЛЬКО метаданные
    RunSpec.created_at_utc; в run_spec_sha256 НЕ входит и в исполнении
    НЕ участвует."""
    import datetime
    return datetime.datetime.now(
        datetime.timezone.utc).isoformat(timespec="seconds") \
        .replace("+00:00", "Z")
