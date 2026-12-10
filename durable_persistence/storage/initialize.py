# durable_persistence/storage/initialize.py
# SAMSUNG V4 CORE — H7.6 — R3 — ЯВНАЯ ИНИЦИАЛИЗАЦИЯ ХРАНИЛИЩА
# (INITIALIZE_NEW / init_storage)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Роль (ТЗ R3 §6): центральная операция R3. Инициализация происходит
# ТОЛЬКО при явном вызове владельцем с явной меткой INITIALIZE_NEW.
# Никаких автоматических вызовов из импорта пакета, запуска бота,
# торгового цикла, восстановления, отсутствующего/повреждённого
# паспорта или построения StorageRoot (проверяется негативным набором).
#
# Предварительные проверки (ТЗ R3 §6.1) — все fail-closed, до создания
# артефактов:
#   1. тип и корректность пути;
#   2. локальный Windows-диск и NTFS — ТОЛЬКО через R2
#      (ensure_ntfs_volume);
#   3. операция явно помечена INITIALIZE_NEW;
#   4. отсутствие существующего паспорта;
#   5. отсутствие любых известных артефактов H7.6;
#   6. отсутствие конфликтующих файлов и каталогов: корень обязан быть
#      пустым или не существовать — любая существующая запись
#      (известный артефакт или неизвестный файл) приводит к отказу
#      (самое строгое чтение §6.1 п.5–6).
#
# Частичная инициализация (ТЗ R3 §6.3): отказ на любом шаге возвращает
# типизированную ошибку; созданные артефакты сохраняются КАК ЕСТЬ:
#   * никакого автоматического отката, требующего удаления или
#     замены артефактов;
#   * никакого автоматического повтора операции;
#   * директория не объявляется чистой;
#   * последующий вызов обнаружит конфликт и откажет.
#
# Граница durability (ТЗ R3 §6.4; решение владельца Q5): примитив R2
# доказывает долговечность СОДЕРЖИМОГО файла (FlushFileBuffers), но НЕ
# долговечность имени файла и каталогов после потери питания.
# Namespace durability остаётся UNPROVEN (U9) до отдельного R8-B;
# никаких заявлений обратного. Окно частичной инициализации при
# потере питания документируется в отчёте этапа.
#
# Права доступа каталогов не изменяются (рекомендация владельцу
# 0700/0600 — Stage 0 §3.1; H7.6 права сам не меняет).
#
# Correction R3-B (2026-12-10) — граница reparse-объектов:
#   модель StorageRoot (from_path) с R3-B отклоняет переадресацию
#   в ЛЮБОМ компоненте пути корня (symlink/junction/точка
#   монтирования/иначе reparse-объект — os.lstat, fail-closed),
#   поэтому существующий корень-переадресация больше не проходит
#   инициализацию. Окно подмены компонента МЕЖДУ проверкой и
#   созданием каталога (TOCTOU) ограничивается повторной проверкой
#   ensure_no_path_redirection ПОСЛЕ создания каждого каталога
#   раскладки и ПОЛНОЙ проверкой перед записью паспорта: подмена,
#   произошедшая в окне, обнаруживается до записи паспорта, отказ
#   типизирован (PathRedirectionError), созданные артефакты
#   сохраняются КАК ЕСТЬ (§6.3) — никакой очистки/отката/повтора.
#   Полная атомарность границы вне возможностей документированного
#   API уровня os (см. шапку root.py); redirect уровня буквы диска
#   (subst) не обнаруживается — ограничение, не гарантия.
#
# Correction R3-C (2026-12-10) — нормативное выравнивание раскладки
#   (решения владельца D1/D2 по отчёту
#   R4_NORMATIVE_RECONCILIATION_REPORT.md, находка F-2):
#   * создаваемая раскладка дополнена нормативным ACK-каталогом
#     "acks" (документ 2 §1: <storage_root>/acks/; Stage 0 §3.1 —
#     то же расположение); явная команда INITIALIZE_NEW создаёт его
#     РОВНО ОДИН РАЗ вместе с остальными каталогами, в нормативном
#     порядке перечисления (journals → metadata → acks → snapshots);
#     повторная проверка reparse-границы после создания acks и полная
#     проверка перед записью паспорта выполняются в силе (каталог
#     входит в STORAGE_LAYOUT_DIRECTORIES);
#   * каталог "incidents" НЕ создаётся: по документу 4 §2 он создаётся
#     лениво первой incident-записью, init_storage его НЕ создаёт;
#     никаких ack-файлов, incident-файлов, сегментов, metadata-файлов
#     и заглушек будущих компонентов (R4–R9) инициализация не
#     записывает — только каталоги раскладки и паспорт;
#   * все прежние гарантии сохранены: инициализация только по явной
#     метке INITIALIZE_NEW; существующий непустой корень — отказ;
#     никакой автоматической переинициализации; никакого удаления
#     частично созданных артефактов; никакого отката; никакого
#     повторного автоматического запуска; паспорт записывается только
#     после создания и проверки нормативной структуры.

import os
from datetime import datetime, timezone

from durable_persistence.platform.durable_write_once import (
    durable_write_once,
)
from durable_persistence.platform.errors import (
    StorageIOError,
    WriteOnceViolationError,
)
from durable_persistence.storage.errors import (
    AlreadyInitializedError,
    ArtifactConflictError,
    ManifestWriteError,
    OperationModeError,
    PathUnavailableError,
)
from durable_persistence.storage.format_manifest import (
    MANIFEST_FILENAME,
    STORAGE_LAYOUT_DIRECTORIES,
    build_manifest_document,
    canonical_manifest_bytes,
)
from durable_persistence.storage.root import (
    StorageRoot,
    ensure_no_path_redirection,
)

# Явная метка операции инициализации (ТЗ R3 §6.1 п.7). Единственное
# допустимое значение аргумента mode функции init_storage.
INITIALIZE_NEW = "INITIALIZE_NEW"

__all__ = ["INITIALIZE_NEW", "init_storage"]


def _utc_now_iso():
    """ISO-8601 UTC метка создания (формат нормативного шаблона H2:
    'YYYY-MM-DDTHH:MM:SSZ'; метка владельца, вне identity-хешей)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def init_storage(directory, *, mode, api=None):
    """Явная инициализация нового хранилища (INITIALIZE_NEW).

    Обязательный аргумент mode обязан быть РАВЕН константе
    INITIALIZE_NEW ("INITIALIZE_NEW") — операция без явной метки
    отклоняется до любых побочных действий.

    Шаги (все fail-closed):
      1. проверка явной метки операции;
      2. проверка пути и тома через модель StorageRoot (R2); с
         Correction R3-B модель также отклоняет переадресацию в
         любом компоненте пути (symlink/junction/точка монтирования/
         иначе reparse-объект);
      3. проверка состояния корня: путь обязан не существовать, либо
         быть пустым каталогом; любая существующая запись — отказ;
      4. создание нормативной раскладки каталогов (Stage 0 §3.1;
         Correction R3-C: включая ACK-каталог acks/ в нормативном
         расположении; incidents/ НЕ создаётся — документ 4 §2:
         ленивое создание первой incident-записью) —
         каждый каталог создаётся ровно один раз (os.makedirs без
         пересоздания); после создания КАЖДОГО каталога — повторная
         проверка границы reparse-объектов (Correction R3-B):
         подмена компонента в окне проверка→создание обнаруживается
         сразу, отказ типизирован, артефакты сохраняются как есть;
      5. полная проверка границы reparse-объектов для корня и всех
         нормативных каталогов непосредственно ПЕРЕД записью
         паспорта (Correction R3-B);
      6. построение паспорта storage_format.json по нормативной схеме
         Stage 0 §3.4 со штампом H2;
      7. запись паспорта ТОЛЬКО через примитив R2 durable_write_once
         (CREATE_NEW → WriteFile → FlushFileBuffers → CloseHandle):
         write-once контракт блокирует перезапись, включая гонку
         создателей.

    Аргумент api — fault-injection seam тестов (прозрачно передаётся
    в R2), по умолчанию — production-адаптер R2.

    Возвращает проверенную модель StorageRoot. Хранилище объявляется
    созданным только при успехе шагов 1–6; никакие durability-свойства
    namespace не заявляются (см. шапку модуля).

    Correction R3-C: паспорт записывается ТОЛЬКО после создания и
    проверки полной нормативной структуры (включая acks/); каталог
    incidents/ не создаётся и никаких заглушек будущих компонентов
    (R4–R9) не записывается.
    """
    if mode != INITIALIZE_NEW:
        raise OperationModeError(
            "explicit INITIALIZE_NEW mode is required for "
            f"init_storage; got mode={mode!r}")

    root = StorageRoot.from_path(directory, api=api)

    if os.path.exists(root.path):
        if not os.path.isdir(root.path):
            raise ArtifactConflictError(
                "storage root path exists and is not a directory: "
                f"{root.path!r}")
        try:
            entries = sorted(os.listdir(root.path))
        except OSError as exc:
            raise PathUnavailableError(
                f"storage root listing failed for {root.path!r}: "
                f"{exc}") from exc
        if entries:
            if MANIFEST_FILENAME in entries:
                raise AlreadyInitializedError(
                    "storage is already initialized: "
                    f"{MANIFEST_FILENAME} exists in {root.path!r}; "
                    "re-initialization is forbidden (spec §6.2)")
            raise ArtifactConflictError(
                "storage root is not empty: conflicting existing "
                f"entries {entries}; initialization refuses and does "
                "not modify existing artifacts (spec §6.1)")

    # Раскладка каталогов: строго один раз каждый, без отката.
    # Correction R3-B: после создания КАЖДОГО каталога — повторная
    # проверка границы reparse-объектов (окно TOCTOU между
    # constructed-моделью и созданием): подмена компонента на
    # symlink/junction/reparse-объект обнаруживается ДО записи
    # паспорта; созданные артефакты сохраняются как есть (§6.3).
    for parts in STORAGE_LAYOUT_DIRECTORIES:
        target = os.path.join(root.path, *parts)
        try:
            os.makedirs(target)
        except FileExistsError as exc:
            raise ArtifactConflictError(
                "conflicting artifact appeared during layout "
                f"creation: {target!r} already exists; no cleanup is "
                f"performed: {exc}") from exc
        except OSError as exc:
            raise PathUnavailableError(
                f"layout directory creation failed for {target!r}; "
                "created artifacts are kept as is (partial "
                f"initialization, spec §6.3): {exc}") from exc
        ensure_no_path_redirection(root.path, relative_parts=(parts,))

    # Correction R3-B: полная проверка границы reparse-объектов для
    # корня и ВСЕХ нормативных каталогов непосредственно перед
    # записью паспорта (паспорт не должен создаваться за
    # переадресацией).
    ensure_no_path_redirection(
        root.path,
        relative_parts=tuple(STORAGE_LAYOUT_DIRECTORIES),
    )

    document = build_manifest_document(_utc_now_iso())
    payload = canonical_manifest_bytes(document)
    try:
        durable_write_once(root.path, MANIFEST_FILENAME, payload,
                           _api=api)
    except WriteOnceViolationError as exc:
        raise AlreadyInitializedError(
            "manifest name was occupied at write time (CREATE_NEW "
            f"write-once contract): {exc}") from exc
    except StorageIOError as exc:
        raise ManifestWriteError(
            "manifest write failed through the R2 primitive; "
            "artifacts are kept as is, no automatic retry and no "
            f"cleanup (spec §6.3): {exc}") from exc
    return root
