# durable_persistence/recovery/discovery.py
# SAMSUNG V4 CORE — H7.6 — R5 — READ-ONLY DISCOVERY (ГЕЙТЫ N0/N1)
# CORRECTION R5-A §4 — ПОЛНЫЙ ИНВЕНТАРЬ ПРИ BLOCKED НА N0
# CORRECTION R5-B — NO-FOLLOW INVENTORY (SYMLINK/JUNCTION/REPARSE)
# CORRECTION R5-C — FIX B: NO-FOLLOW GUARD КОМПОНЕНТОВ POSIX-ПУТИ
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * MODE_N_ACK_AND_METADATA_PROTOCOL.md §1.2 (документ 2) — закрытый
#     перечень допустимых шаблонов имён; ЛЮБОЙ другой файл/имя в
#     дерево-зоне (включая временные/backup-суффиксы и
#     witness-подобные) — неизвестный артефакт → UnknownArtifactError
#     (H76-B-28N); повреждённый incident record → предупреждение, НЕ
#     BLOCKED (Correction A-3; документ 5 §9.1 п.3);
#   * документ 5 §3 Шаг 1: «RECOVERY_BLOCKED с кодом и ПОЛНЫМ
#     инвентарём артефактов в диагностике» — CORRECTION R5-A §4:
#     при отказе N0 отчёт содержит МАКСИМАЛЬНО полный безопасно
#     получаемый инвентарь дерева; недоступный/отсутствующий каталог
#     ЧЕСТНО помечается (uninventoried_paths), НЕ подменяется пустым
#     «успешно инвентаризированным» списком; исходная причина BLOCKED
#     и её H76-код сохраняются; диагностический отказ инвентаризации
#     НЕ превращается в успешный результат;
#   * Correction R3-B (durable_persistence/storage/root.py) — граница
#     reparse-объектов; документ 2 §7 N0/N1; документ 2 §4/OD-NEW-1 —
#     голова ACK; план §5 (discovery), §16.3 (модуль), §6.5
#     (переиспользование), §13 (снимки — только имена в N0–N4).
#
# CORRECTION R5-B — NO-FOLLOW INVENTORY (SYMLINK/JUNCTION/REPARSE):
#   * перед перечислением ЛЮБОГО каталога (корень и каждое поддерево)
#     и открытием ЛЮБОЙ записи выполняется reparse-граница через
#     ПУБЛИЧНЫЙ read-only helper R3 ensure_no_path_redirection —
#     os.lstat НЕ проходит ни ссылки, ни reparse-объекты; отказ по
#     ЛЮБОМУ ненулевому st_reparse_tag (symlink, junction, точка
#     монтирования, иной reparse-объект — перечень stat.IO_REPARSE_TAG_*
#     не исчерпывающий, поэтому проверяется ноль-тег) и по
#     stat.S_ISLNK; os.path.isdir()/os.path.isfile() НЕ считаются
#     проверками безопасности — они следуют ссылкам;
#   * переадресованный корень/поддерево НЕ перечисляются: путь честно
#     помечается (uninventoried_paths), содержимое внешнего каталога
#     НЕ читается; классификация переадресации остаётся ЗА R3
#     (discover_storage проверяет те же поддеревья тем же helper'ом
#     ДО любых обращений и штатно поднимает PathRedirectionError →
#     H76-B-37N); исходное R3-исключение не маскируется;
#   * запись, не являющаяся обычным файлом без переадресации
#     (symlink/junction/reparse/каталог), НЕ открывается, НЕ читается,
#     digest её содержимого НЕ вычисляется — существующая
#     классификация неизвестных артефактов (H76-B-28N), новые коды не
#     вводятся;
#   * ограничение TOCTOU (документировано и в шапке R3-B): проверка
#     НЕ атомарна — между lstat и listdir/open возможна конкурентная
#     подмена пути; redirect уровня буквы диска (subst) не
#     обнаруживается; сложная новая подсистема файлового доступа НЕ
#     добавляется — максимально консервативная проверка в пределах
#     текущей архитектуры.
#
# Переиспользование (план §6.5 — запрет дублирования):
#   * discover_storage (R3) — паспорт/reparse-граница/раскладка;
#   * ensure_no_path_redirection (Correction R3-B,
#     durable_persistence/storage/root.py) — ПУБЛИЧНЫЙ read-only
#     helper границы reparse-объектов, тот же контракт, что
#     использует R3;
#   * ACK_NAME_PATTERN/METADATA_NAME_PATTERN/SEGMENT_NAME_PATTERN
#     (R4 boundaries) — закрытые шаблоны имён;
#   * parse_canonical_bytes (R4-A) — строгий парс incident records
#     (только диагностика повреждения; вне verify-гейтов — A-3).
#
# Границы: ТОЛЬКО чтение (ни одной записи/удаления/переименования,
# ни одного создания каталога); не выходить за корень хранилища
# (включая переадресации через symlink/junction/reparse); порядок —
# только по именам/поколениям (B-2); содержимое снимков НЕ читается
# (B-4; план §13); содержимое incidents читается ТОЛЬКО для
# нормативной диагностики повреждённой записи (A-3) и ТОЛЬКО после
# no-follow-проверки записи; ОДНА реализация обхода обслуживает и
# успешный discovery, и частичный инвентарь BLOCKED-отчёта (никакой
# второй независимой реализации — CORRECTION R5-A §4).

import os
import re
import stat as stat_module
from typing import Tuple

from durable_persistence.storage.discovery import discover_storage
from durable_persistence.storage.root import ensure_no_path_redirection
from durable_persistence.storage.format_manifest import (
    ACKS_DIRNAME,
    INCIDENTS_DIRNAME,
    JOURNALS_ALLOWED_ENTRIES,
    JOURNALS_DIRNAME,
    MANIFEST_FILENAME,
    METADATA_DIRNAME,
    SNAPSHOTS_DIRNAME,
)
from durable_persistence.flush.boundaries import (
    ACK_NAME_PATTERN,
    JOURNAL_DIRECTORY_BY_KEY,
    JOURNAL_KEYS,
    METADATA_NAME_PATTERN,
    SEGMENT_NAME_PATTERN,
    parse_ack_name,
)
from durable_persistence.flush.serialization import parse_canonical_bytes
from durable_persistence.recovery.errors import InvalidPathError
from durable_persistence.recovery.errors import PathRedirectionError
from durable_persistence.recovery.errors import PathUnavailableError
from durable_persistence.recovery.errors import PersistenceError
from durable_persistence.recovery.results import (
    DiscoveryReport,
    StorageInventory,
)

__all__ = ["inventory_storage_tree", "discover_for_recovery",
           "ensure_no_redirection_for_recovery"]

# Дополнительные закрытые шаблоны гейта N0 (документ 2 §1.2); шаблоны
# сегментов/metadata/ack переиспользуются из boundaries (R4).
SNAPSHOT_NAME_PATTERN = re.compile(r"^snapshot-(\d{6})\.json$")
INCIDENT_NAME_PATTERN = re.compile(r"^incident-(\d{6})\.json$")

_ROOT_ALLOWED = frozenset({
    MANIFEST_FILENAME,
    JOURNALS_DIRNAME,
    METADATA_DIRNAME,
    ACKS_DIRNAME,
    SNAPSHOTS_DIRNAME,
    INCIDENTS_DIRNAME,
})

# Детерминированный порядок обхода поддеревьев (CORRECTION R5-A §4:
# собирать максимально полный инвентарь до отказа; первый отказ в
# порядке обхода — сообщаемая причина).
_WALK_ORDER = (
    (JOURNALS_DIRNAME,),
    (JOURNALS_DIRNAME, JOURNAL_DIRECTORY_BY_KEY["pj"]),
    (JOURNALS_DIRNAME, JOURNAL_DIRECTORY_BY_KEY["ej"]),
    (JOURNALS_DIRNAME, JOURNAL_DIRECTORY_BY_KEY["aj"]),
    (METADATA_DIRNAME,),
    (ACKS_DIRNAME,),
    (SNAPSHOTS_DIRNAME,),
    (INCIDENTS_DIRNAME,),
)


def _read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


# --- CORRECTION R5-C — FIX B: no-follow guard компонентов POSIX-пути ----------
#
# Замечание аудита R5-B (ТЗ R5-C §1 п.2): на POSIX публичный R3 helper
# ensure_no_path_redirection проверяет путь КАК ДАН (lstat полного
# пути) и компоненты корня в Windows-каноническом разложении
# (_windows_path_components строится на ntpath.splitdrive) —
# родительские компоненты АБСОЛЮТНОГО POSIX-пути ("/a/b/root")
# полностью не проверялись. R3 НЕ изменяется (protected path; ТЗ §4
# п.8): R5 добавляет НЕБОЛЬШОЙ ПРИВАТНЫЙ helper (ТЗ §4 — «допускается
# небольшой приватный helper в R5») поверх того же публичного
# контракта R3, без новой подсистемы доступа к файловой системе и
# без дублирования реализации R3 (план §16.3: перечень модулей
# закрыт — helper размещён в существующем модуле).
#
# Контракт (ТЗ R5-C §4):
#   * Windows: публичный R3 helper ensure_no_path_redirection — БЕЗ
#     изменений (п.7);
#   * POSIX (абсолютный путь): тот же R3 helper + проверка КАЖДОГО
#     СУЩЕСТВУЮЩЕГО компонента от корня ФС до storage root через
#     os.lstat, БЕЗ следования (п.1-2);
#   * обнаруженная переадресация (stat.S_ISLNK либо ненулевой
#     st_reparse_tag — ЛЮБОЙ reparse-объект) → СУЩЕСТВУЮЩЕЕ
#     исключение R3 PathRedirectionError (новых классов/кодов нет —
#     §3 п.7); перечисление storage root НЕ начинается (п.3-4);
#   * FileNotFoundError — компонент отсутствует: пройти его нельзя,
#     переадресацией быть не может; проверка завершается
#     (нормативный путь отсутствия корня — StorageRootNotFoundError);
#   * прочие ошибки — fail-closed СУЩЕСТВУЮЩИМИ
#     PathUnavailableError/InvalidPathError (п.5); '.'/'..' —
#     fail-closed: их промежуточная резолюция выполняется ядром и
#     может пройти по ссылке, гарантия «без следования» для таких
#     путей не обеспечивается — честный отказ;
#   * строковые эвристики (startswith/realpath/normpath как
#     «доказательство внутри root») НЕ используются (п.6); разложение
#     пути — чисто лексическое (split по '/');
#   * TOCTOU: проверка НЕ атомарна (шапка R3-B); абсолютная защита
#     НЕ заявляется.

def _posix_parents_no_redirection(path):
    """Проверка КАЖДОГО существующего компонента АБСОЛЮТНОГО
    POSIX-пути от корня ФС ("/") до storage root включительно через
    os.lstat, БЕЗ следования по ссылкам и reparse-объектам
    (документированное поведение os.lstat; st_reparse_tag у
    результата lstat присутствует на Windows, на POSIX отсутствует —
    getattr-проверка безопасна на обеих платформах).

    FileNotFoundError на любом префиксе — компонент отсутствует,
    дальше не адресуется — проверка завершается. Прочие ошибки —
    fail-closed. Возврат: None. Отказ: PathRedirectionError
    (переадресация), PathUnavailableError (ошибка lstat / '.'/'..'),
    InvalidPathError (недопустимые для платформы символы) — все
    СУЩЕСТВУЮЩИЕ классы R3, mapping H76-B-37N — engine."""
    parts = [p for p in path.split("/") if p]
    if "." in parts or ".." in parts:
        raise PathUnavailableError(
            "posix path component guard refuses paths with '.'/'..' "
            "components: their intermediate resolution is performed "
            "by the kernel and may follow a link, so a no-follow "
            f"guarantee cannot be provided for {path!r}")
    for i in range(1, len(parts) + 1):
        prefix = "/" + "/".join(parts[:i])
        try:
            st = os.lstat(prefix)
        except FileNotFoundError:
            # компонент отсутствует — его нельзя пройти; путь не
            # переадресован; последующие компоненты не адресуются
            return
        except ValueError as exc:
            raise InvalidPathError(
                "posix path component guard: path contains characters "
                "that are not valid for the platform: "
                f"{path!r}: {exc}") from exc
        except OSError as exc:
            # fail-closed: неопределённость не маскируется успехом
            raise PathUnavailableError(
                "posix path component guard could not inspect path "
                f"component {prefix!r}: {exc}") from exc
        if stat_module.S_ISLNK(st.st_mode) or \
                getattr(st, "st_reparse_tag", 0) != 0:
            raise PathRedirectionError(
                "posix path parent component is a link/junction/mount "
                "point/reparse point; following it could redirect "
                "recovery outside the storage root; the path was NOT "
                f"followed: {prefix!r}")


def ensure_no_redirection_for_recovery(root_path):
    """No-follow guard пути хранения для R5 (CORRECTION R5-C Fix B;
    CORRECTION R5-D — ПОРЯДОК ПРОВЕРОК).

    POSIX + АБСОЛЮТНЫЙ путь (R5-D, замечание аудита R5-C): СНАЧАЛА
    приватная проверка КАЖДОГО существующего родительского компонента
    (_posix_parents_no_redirection, os.lstat без следования) — и
    только ПОСЛЕ её успеха публичный R3 helper
    ensure_no_path_redirection. Обоснование: lstat КОНЕЧНОГО пути в
    R3 helper резолвит родительские symlink при поиске конечного
    компонента (разрешение пути ядром), поэтому любой вызов R3 helper
    по переадресованному абсолютному пути следовал бы по ссылкам ДО
    проверки компонентов; R5-D устраняет этот порядок. При
    обнаружении symlink родительским guard'ом R3 helper НЕ
    вызывается вовсе. Семантика отсутствующих компонентов, ошибок и
    существующих исключений НЕ изменена (те же СУЩЕСТВУЮЩИЕ классы
    R3: PathRedirectionError / PathUnavailableError /
    InvalidPathError; для пути, отказоносного для ОБОИХ guard'ов,
    на POSIX теперь первым срабатывает компонентный отказ — то же
    fail-closed семейство R3; см. отчёт R5-D §3).

    Windows и относительные пути (R5-D: БЕЗ ИЗМЕНЕНИЙ): ПУБЛИЧНЫЙ R3
    helper ensure_no_path_redirection — контракт R3 не меняется
    (ТЗ R5-C §4 п.7); Windows-механика не затронута; R3 helper НЕ
    удаляется и НЕ заменяется собственной реализацией.

    Возврат: None (путь безопасен для перечисления корня). Отказ:
    PathRedirectionError / PathUnavailableError / InvalidPathError —
    СУЩЕСТВУЮЩИЕ классы R3 (без новых исключений и H76-кодов).
    Ограничение TOCTOU: проверка не атомарна — между lstat компонента
    и последующим обращением возможна конкурентная подмена пути."""
    if os.name == "posix" and os.path.isabs(root_path):
        # CORRECTION R5-D: проверка родительских компонентов ПЕРВОЙ —
        # до любого обращения R3 helper к конечному пути.
        _posix_parents_no_redirection(root_path)
    # Штатный R3 helper — обе платформы: Windows — РОВНО он (поведение
    # не изменено); POSIX — только после успешной компонентной
    # проверки.
    ensure_no_path_redirection(root_path)


def _plain_regular_file(path):
    """No-follow проверка записи (CORRECTION R5-B §5.1/§7): os.lstat
    НЕ проходит ни символические ссылки, ни reparse-объекты
    (документированное поведение; st_reparse_tag у результата lstat на
    Windows — с версии 3.8). Отказ по ЛЮБОМУ ненулевому
    st_reparse_tag (symlink, junction, точка монтирования, иной
    reparse-объект — перечень stat.IO_REPARSE_TAG_* не исчерпывающий,
    поэтому проверяется ноль-тег) и по stat.S_ISLNK — тот же контракт,
    что у публичного helper'а R3-B _reject_if_reparse.

    True — обычный файл без переадресации; False —
    symlink/junction/reparse point/каталог/иной не-обычный-файл
    объект (НЕ открывается, НЕ читается, digest НЕ вычисляется);
    None — ошибка lstat (честная пометка недоступности, не
    «неизвестный артефакт»). os.path.isfile() НЕ используется: он
    следует ссылкам и не различает reparse-объекты.
    """
    try:
        st = os.lstat(path)
    except OSError:
        return None
    if stat_module.S_ISLNK(st.st_mode) or \
            getattr(st, "st_reparse_tag", 0) != 0 or \
            not stat_module.S_ISREG(st.st_mode):
        return False
    return True


def _attach_partial_inventory(exc, inventory, warnings):
    """CORRECTION R5-A §4: частично собранный инвентарь прикрепляется
    к СУЩЕСТВУЮЩЕМУ исключению закрытой модели (атрибут экземпляра;
    классы/коды закрытой модели не расширяются) и передаётся в
    BLOCKED-отчёт."""
    exc.recovery_partial_inventory = (inventory, tuple(warnings))
    return exc


def inventory_storage_tree(root_path):
    """Инвентаризация по закрытому перечню документ 2 §1.2 (гейт N0)
    — ПОЛНЫЙ безопасно получаемый обход дерева (CORRECTION R5-A §4)
    БЕЗ следования по ссылкам/reparse-объектам (CORRECTION R5-B §5).

    Порядок обхода фиксированный (_WALK_ORDER): journals/ → три
    каталога журналов → metadata/ → acks/ → snapshots/ → incidents/.
    Обход НЕ останавливается на первом нарушении: собираются имена
    ВСЕХ безопасно доступных поддеревьев (детерминированно,
    сортированные); сообщаемой причиной остаётся ПЕРВОЕ нарушение в
    порядке обхода.

    * reparse-граница КОРНЯ и компонентов пути — ПЕРЕД любым
      перечислением (§5.4): PathRedirectionError R3 — КАК ЕСТЬ, ничего
      не листится;
    * reparse-граница КАЖДОГО поддерева — ДО его перечисления (§5.1):
      переадресованный каталог НЕ листится, честно помечается в
      uninventoried_paths, классификация переадресации остаётся ЗА R3
      discover_storage (§6) — R5 не подменяет её общей ошибкой;
    * имя вне закрытого шаблона → нарушение (UnknownArtifactError,
      H76-B-28N, в конце обхода);
    * запись, не являющаяся обычным файлом без переадресации
      (symlink/junction/reparse/каталог), по lstat БЕЗ следования
      (§7): НЕ открывается, НЕ читается, digest НЕ вычисляется —
      нарушение H76-B-28N (существующая классификация, новые коды не
      вводятся);
    * OSError/lstat-ошибка при листинге/инспекции → «недоступен» →
      честная пометка (PathUnavailableError в конце обхода, B-37N);
    * отсутствие ОБЯЗАТЕЛЬНОГО каталога раскладки / каталог,
      оказавшийся файлом → честная пометка uninventoried
      (структурная классификация — discover_storage R3);
    * отсутствие НЕобязательной владельческой области incidents/
      (ленивое создание, документ 4 §2) — нормативно, НЕ помечается.

    Содержимое снимков НЕ читается (B-4); содержимое incident records
    читается ТОЛЬКО для диагностики повреждения (неканонические байты
    → предупреждение, НЕ BLOCKED — Correction A-3) и ТОЛЬКО после
    no-follow-проверки записи.

    Успех → (StorageInventory с uninventoried_paths=(), warnings).
    Отказ → PathRedirectionError (R3, как есть) /
    UnknownArtifactError/PathUnavailableError с прикреплённым
    частичным инвентарём (recovery_partial_inventory = (inventory,
    warnings)). ТОЛЬКО чтение; никаких изменений дерева. Ограничение
    TOCTOU: проверка не атомарна (шапка модуля; шапка R3-B)."""
    from durable_persistence.recovery.errors import (
        PathUnavailableError,
        UnknownArtifactError,
    )

    violations = []       # детерминированный порядок обхода
    unavailable = []      # OSError/lstat-ошибка (недоступно, честно)
    uninventoried = []    # отсутствует/не-каталог/переадресация:
                          # инвентаризация невозможна — честная пометка
    warnings = []

    # CORRECTION R5-B §5.4 + CORRECTION R5-C Fix B: reparse-граница
    # КОРНЯ и КАЖДОГО компонента пути — ПЕРЕД любым перечислением.
    # Windows: публичный R3 helper ensure_no_path_redirection; POSIX:
    # тот же helper + приватная проверка родительских компонентов
    # (приватный helper в этом модуле — замечание аудита
    # R5-B Fix B). Переадресованный
    # корень НЕ листится: R3-исключение PathRedirectionError
    # пробрасывается КАК ЕСТЬ (классификация R3 сохраняется, §6.7), к
    # нему прикрепляется частичный инвентарь с честной пометкой "."
    # (нечего перечислять).
    try:
        ensure_no_redirection_for_recovery(root_path)
    except PathRedirectionError as exc:
        inventory = StorageInventory(
            root_entries=(),
            journals_entries=(),
            segment_names={key: () for key in JOURNAL_KEYS},
            metadata_names=(),
            ack_names=(),
            snapshot_names=(),
            incident_names=(),
            uninventoried_paths=(".",),
        )
        _attach_partial_inventory(exc, inventory, warnings)
        raise

    try:
        root_entries = sorted(os.listdir(root_path))
    except OSError as exc:
        inventory = StorageInventory(
            root_entries=(),
            journals_entries=(),
            segment_names={key: () for key in JOURNAL_KEYS},
            metadata_names=(),
            ack_names=(),
            snapshot_names=(),
            incident_names=(),
            uninventoried_paths=(".",),
        )
        raise _attach_partial_inventory(
            PathUnavailableError(
                f"storage root listing failed for {root_path!r}: "
                f"{exc} (H76-B-37N; the tree could not be inventoried)"),
            inventory, warnings) from exc

    for entry in root_entries:
        if entry not in _ROOT_ALLOWED:
            violations.append(
                "storage root contains a name outside the closed "
                "template list (document 2 §1.2): "
                f"{entry!r} (H76-B-28N; no automatic removal; the "
                "inventory belongs to the owner; gate N0, R5)")

    def _list_dir(relative, *, required):
        """sorted(os.listdir) поддерева — ТОЛЬКО после reparse-границы
        (CORRECTION R5-B §5.1): переадресация → путь НЕ перечисляется,
        честно помечается, классификация остаётся за R3
        (discover_storage проверяет те же поддеревья тем же helper'ом
        и штатно поднимает PathRedirectionError); OSError/ошибка
        reparse-аудита → недоступен (честная пометка); отсутствие/
        не-каталог → uninventoried: обязательный каталог раскладки —
        всегда; необязательный (incidents) — только если на его месте
        не-каталог."""
        # §5.1: проверка ДО any isdir/listdir — без следования.
        try:
            ensure_no_path_redirection(
                root_path, relative_parts=(relative,))
        except PathRedirectionError as exc:
            uninventoried.append("/".join(relative))
            warnings.append(
                "directory NOT inventoried (link/junction/reparse "
                "redirection detected BEFORE listing; the path was NOT "
                "followed and its contents were NOT read; honest "
                "marking, NOT presented as an empty inventory; R3 "
                "discover_storage classifies the redirection): "
                f"{'/'.join(relative)!r}: {exc}")
            return None
        except PathUnavailableError as exc:
            unavailable.append("/".join(relative))
            warnings.append(
                "directory could not be inventoried (reparse boundary "
                "audit failed; reported honestly, NOT presented as an "
                f"empty inventory): {'/'.join(relative)!r}: {exc}")
            return None
        target = os.path.join(root_path, *relative)
        if not os.path.isdir(target):
            if os.path.lexists(target):
                uninventoried.append("/".join(relative))
            elif required:
                uninventoried.append("/".join(relative))
            return None
        try:
            return sorted(os.listdir(target))
        except OSError as exc:
            unavailable.append("/".join(relative))
            warnings.append(
                "directory could not be inventoried (listing failed; "
                "reported honestly, NOT presented as an empty "
                f"inventory): {'/'.join(relative)!r}: {exc}")
            return None

    # journals/ и три каталога журналов
    journals_entries: Tuple[str, ...] = ()
    segment_names = {key: () for key in JOURNAL_KEYS}
    journals_listing = _list_dir((JOURNALS_DIRNAME,), required=True)
    if journals_listing is not None:
        for entry in journals_listing:
            if entry not in JOURNALS_ALLOWED_ENTRIES:
                violations.append(
                    "journals directory contains a name outside the "
                    f"closed layout list: {entry!r} (H76-B-28N)")
        journals_entries = tuple(journals_listing)
    for key in JOURNAL_KEYS:
        relative = (JOURNALS_DIRNAME, JOURNAL_DIRECTORY_BY_KEY[key])
        listing = _list_dir(relative, required=True)
        if listing is None:
            continue
        collected = []
        for entry in listing:
            full = os.path.join(root_path, *relative, entry)
            if SEGMENT_NAME_PATTERN.match(entry) is None:
                violations.append(
                    "journal directory contains a name outside the "
                    f"closed segment template: {'/'.join(relative)}/"
                    f"{entry!r} (H76-B-28N)")
                continue
            # CORRECTION R5-B §7: no-follow — symlink/junction/reparse
            # НЕ открываются, НЕ читаются, digest НЕ вычисляется;
            # существующая классификация неизвестных артефактов.
            plain = _plain_regular_file(full)
            if plain is None:
                unavailable.append("/".join(relative + (entry,)))
                warnings.append(
                    "entry could not be inspected (lstat failed; "
                    "reported honestly, NOT presented as an inventoried "
                    f"artifact): {'/'.join(relative)}/{entry!r}")
                continue
            if plain is False:
                violations.append(
                    "journal directory contains a name outside the "
                    f"closed segment template (or a non-plain-file "
                    "entry — symlink/junction/reparse point is NOT "
                    f"followed and NOT read): {'/'.join(relative)}/"
                    f"{entry!r} (H76-B-28N)")
                continue
            collected.append(entry)
        segment_names[key] = tuple(collected)

    # metadata/, acks/, snapshots/, incidents/ — один и тот же сборщик
    def _collect_named(relative, pattern, where, *, required):
        listing = _list_dir(relative, required=required)
        if listing is None:
            return ()
        collected = []
        for entry in listing:
            full = os.path.join(root_path, *relative, entry)
            if pattern.match(entry) is None:
                violations.append(
                    f"{where} contains a name outside the closed "
                    f"template {pattern.pattern!r}: "
                    f"{'/'.join(relative)}/{entry!r} "
                    "(H76-B-28N; no automatic removal; the inventory "
                    "belongs to the owner; gate N0, R5)")
                continue
            # CORRECTION R5-B §7: no-follow — запись-не-обычный-файл
            # (symlink/junction/reparse/каталог) НЕ открывается и НЕ
            # читается; безопасные сведения — только о самом факте.
            plain = _plain_regular_file(full)
            if plain is None:
                unavailable.append("/".join(relative + (entry,)))
                warnings.append(
                    "entry could not be inspected (lstat failed; "
                    "reported honestly, NOT presented as an inventoried "
                    f"artifact): {'/'.join(relative)}/{entry!r}")
                continue
            if plain is False:
                violations.append(
                    f"{where} contains a name outside the closed "
                    f"template {pattern.pattern!r} (or a non-plain-file "
                    "entry — symlink/junction/reparse point is NOT "
                    f"followed and NOT read): {'/'.join(relative)}/"
                    f"{entry!r} (H76-B-28N; no automatic removal; the "
                    "inventory belongs to the owner; gate N0, R5)")
                continue
            collected.append(entry)
        return tuple(collected)

    metadata_names = _collect_named(
        (METADATA_DIRNAME,), METADATA_NAME_PATTERN, "metadata directory",
        required=True)
    ack_names = _collect_named(
        (ACKS_DIRNAME,), ACK_NAME_PATTERN, "acks directory",
        required=True)
    # Содержимое снимков НЕ читается и НЕ проверяется в N0–N4 (B-4);
    # только имена.
    snapshot_names = _collect_named(
        (SNAPSHOTS_DIRNAME,), SNAPSHOT_NAME_PATTERN,
        "snapshots directory", required=True)
    incident_names = _collect_named(
        (INCIDENTS_DIRNAME,), INCIDENT_NAME_PATTERN,
        "incidents directory", required=False)

    # Нормативная диагностика повреждённых incident records (A-3):
    # ТОЛЬКО чтение, только предупреждение, вне verify-гейтов.
    for name in incident_names:
        path = os.path.join(root_path, INCIDENTS_DIRNAME, name)
        try:
            parse_canonical_bytes(_read_bytes(path))
        except (OSError, ValueError) as exc:
            warnings.append(
                "damaged incident record (warning only, NOT "
                "BLOCKED; Correction A-3; outside verify gates): "
                f"{name!r}: {exc}")

    inventory = StorageInventory(
        root_entries=tuple(root_entries),
        journals_entries=journals_entries,
        segment_names=segment_names,
        metadata_names=metadata_names,
        ack_names=ack_names,
        snapshot_names=snapshot_names,
        incident_names=incident_names,
        uninventoried_paths=tuple(sorted(
            set(unavailable) | set(uninventoried))),
    )

    if violations:
        raise _attach_partial_inventory(
            UnknownArtifactError(violations[0]),
            inventory, warnings)
    if unavailable:
        raise _attach_partial_inventory(
            PathUnavailableError(
                "storage tree inventory incomplete: directory listing "
                f"failed for {unavailable[0]!r} (H76-B-37N; the "
                "unavailable directory is reported honestly, NOT "
                "presented as an empty inventory)"),
            inventory, warnings)
    return inventory, tuple(warnings)


def discover_for_recovery(root_path, *, api=None):
    """Гейты N0/N1: инвентарь по закрытому перечню + паспорт (R3) +
    голова ACK по именам (документ 2 §4/OD-NEW-1).

    Порядок (детерминированный, документ 5 §3 Шаги 0–2):
      1. инвентаризация закрытого перечня (неизвестный артефакт →
         UnknownArtifactError, H76-B-28N; частичный инвентарь
         прикрепляется к исключению — CORRECTION R5-A §4);
      2. discover_storage (R3): паспорт/reparse-граница/раскладка —
         строгая проверка схемы паспорта и профиля; при отказе
         УЖЕ СОБРАННЫЙ инвентарь прикрепляется к исключению;
      3. голова ACK по именам acks/ (максимум индекса; 0 — пусто).

    Отказы структурной раскладки/паспорта — типизированные классы R3
    (mapping в закрытые коды — engine). Возвращает DiscoveryReport.
    Ноль записей: состояние хранилища байт-идентично.
    """
    inventory, warnings = inventory_storage_tree(root_path)
    try:
        discovered = discover_storage(root_path, api=api)
    except PersistenceError as exc:
        if not hasattr(exc, "recovery_partial_inventory"):
            _attach_partial_inventory(exc, inventory, warnings)
        raise
    from durable_persistence.recovery.errors import PersistenceFormatError

    head_ack_index = 0
    for name in inventory.ack_names:
        parsed = parse_ack_name(name)
        if parsed is not None and parsed > head_ack_index:
            head_ack_index = parsed

    # Профиль Mode N v1 выражается ЗАКРЫТОЙ схемой паспорта R3-C
    # (точный набор ключей + точные нормативные значения journal_ids/
    # flush_order/stamp_algorithm/canonicalizer; witness-поли-
    # морфные записи невозможны) — отдельного поля "profile" в схеме
    # паспорта §3.4 нет; DiscoveryReport.profile несёт нормативную
    # константу после строгой валидации паспорта discover_storage.
    from durable_persistence.storage.format_manifest import (
        FLUSH_ORDER,
        JOURNAL_IDS,
    )
    manifest = discovered.manifest
    if tuple(manifest["flush_order"]) != FLUSH_ORDER or \
            tuple(manifest["journal_ids"]) != JOURNAL_IDS:
        raise PersistenceFormatError(
            "storage manifest does not carry the normative Mode N v1 "
            f"journal set/order (H76-B-01N): flush_order="
            f"{manifest['flush_order']!r}, journal_ids="
            f"{manifest['journal_ids']!r}")
    return DiscoveryReport(
        root_path=discovered.storage_root.path,
        storage_schema_version=discovered.schema_version,
        profile="MODE_N_V1",
        inventory=inventory,
        head_ack_index=head_ack_index,
        warnings=warnings,
    )
