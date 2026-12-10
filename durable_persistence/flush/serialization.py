# durable_persistence/flush/serialization.py
# SAMSUNG V4 CORE — H7.6 — R4 — КАНОНИЧЕСКАЯ СЕРИАЛИЗАЦИЯ И СТРОГИЙ ПАРСИНГ
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * R4_IMPLEMENTATION_PLAN.md §7.1 — байты артефакта =
#     canonical_json(document).encode("utf-8") + b"\n"; canonical_json —
#     ПРИНЯТЫЙ слой H2 (никакой собственной канонизации R4 не вводит);
#   * MODE_N_ACK_AND_METADATA_PROTOCOL.md §1 (документ 2) — все файлы —
#     canonical JSON + "\n", записываются ТОЛЬКО примитивом R2;
#   * документ 2 §1.2 — строгий парс при перечитывании: запрет
#     дублирующихся ключей, запрет NaN/Infinity, отказ на
#     trailing-данных; утрата финального "\n" = частичный файл
#     (классификация — R5, не R4);
#   * ТЗ CORRECTION R4-A §3 (ЗАДАЧА A) — «ДЕЙСТВИТЕЛЬНО строгий
#     canonical JSON»: после строгого разбора документ
#     ПОВТОРНО сериализуется существующим H2 canonical_json (через
#     canonical_bytes) и сравнивается С ИСХОДНЫМИ БАЙТАМИ ПОБАЙТОВО.
#     Расхождение → отказ. Тем самым парсер принимает ТОЛЬКО точные
#     байты H2-канонической формы: пробелы/отступы, иной порядок
#     ключей, неканонические разделители, альтернативное
#     Unicode-представление (литеральный UTF-8 вместо \uXXXX), иные
#     формы чисел — всё, что разбирается как JSON, но не совпадает
#     побайтово с результатом H2 canonical serializer, — ОТКЛОНЯЕТСЯ.
#
# Собственная канонизация ЗАПРЕЩЕНА планом (§7.1) и ТЗ R4-A §3
# («никакой собственной альтернативной канонизации»; «Не копировать
# алгоритм H2»): сериализация — дословно принятый H2 canonical_json
# (sort_keys, компактные разделители, ensure_ascii, запрет NaN/Infinity
# — fail-closed); проверка каноничности = ПОБАЙТОВОЕ сравнение с
# повторной сериализацией тем же принятым слоем H2.

import json

from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_json,
)

__all__ = [
    "canonical_bytes",
    "parse_canonical_bytes",
]


def canonical_bytes(document):
    """Канонические байты артефакта: canonical_json + "\\n", UTF-8
    (план §7.1; документ 2 §1).

    Вход проверяется нормативным validate_json_value внутри H2
    canonical_json: не-JSON типы и NaN/Infinity отклоняются
    (fail-closed) — никаких «тихих» преобразований.
    """
    return (canonical_json(document) + "\n").encode("utf-8")


def _reject_json_constant(name):
    """Запрет NaN/Infinity в тексте артефакта (детерминированная
    сериализация невозможна — конвенция H2; прецедент R3
    format_manifest.py)."""
    raise ValueError(
        f"artifact contains non-deterministic JSON constant {name!r}; "
        "NaN/Infinity are forbidden (H2 canonical convention)")


def _object_pairs_no_duplicates(pairs):
    """Строгий разбор: дубликаты ключей JSON-объекта — отказ
    (тихое схлопывание дубликатов недопустимо; прецедент R3
    format_manifest.py)."""
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError(
                f"artifact contains duplicate JSON key {key!r}")
        seen[key] = value
    return seen


def parse_canonical_bytes(raw):
    """Строгий разбор байтов артефакта (план §7.1; документ 2 §1.2;
    ТЗ CORRECTION R4-A §3 — ЗАДАЧА A).

    Проверки (любое нарушение — ValueError; вызывающие компоненты R4
    переводят отказ в закрытую модель ошибок по плану §9 —
    ChainCorruptionError при резолюции подтверждённого состояния,
    VerifyFailedError при перечитывании VERIFY-0):
      * вход — bytes/bytearray;
      * декодирование UTF-8 (иначе отказ);
      * файл завершается РОВНО одним "\\n" (утрата = частичный файл;
        внутренние "\\n" в canonical JSON невозможны — ensure_ascii и
        компактные разделители H2; лишний "\\n" = не-канонические
        байты — отказ);
      * json.loads СТРОГО: запрет дублирующихся ключей
        (object_pairs_hook), запрет NaN/Infinity (parse_constant),
        отказ на trailing-данных (стандартное поведение json.loads);
      * результат — JSON-объект (артефакты Mode N — объекты);
      * ПОБАЙТОВАЯ каноничность (R4-A §3): документ повторно
        сериализуется существующим H2 canonical_json (через
        canonical_bytes) и сравнивается С ИСХОДНЫМИ байтами; любое
        parseable-но-неканоническое представление (пробелы/отступы,
        иной порядок ключей, неканонические разделители, альтернативное
        Unicode-представление, иные формы чисел) — отказ. Никакой
        собственной альтернативной канонизации: используется РОВНО
        принятый слой H2.
    """
    if not isinstance(raw, (bytes, bytearray)):
        raise ValueError(
            "artifact bytes must be bytes; got "
            f"{type(raw).__name__}")
    try:
        text = bytes(raw).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"artifact is not valid UTF-8: {exc}") from exc
    if not text.endswith("\n"):
        raise ValueError(
            "artifact does not end with the normative '\\n' terminator "
            "(partial file semantics; classification is R5)")
    body = text[:-1]
    if "\n" in body:
        raise ValueError(
            "artifact contains an embedded newline; canonical JSON "
            "bytes are exactly canonical_json + single '\\n'")
    if not body.strip():
        raise ValueError("artifact file is empty")
    try:
        document = json.loads(
            body,
            object_pairs_hook=_object_pairs_no_duplicates,
            parse_constant=_reject_json_constant,
        )
    except ValueError as exc:
        raise ValueError(f"artifact is not strict canonical JSON: {exc}") from exc
    if not isinstance(document, dict):
        raise ValueError(
            "artifact must be a JSON object; got "
            f"{type(document).__name__}")
    # ТЗ CORRECTION R4-A §3: canonical_bytes(parsed_document) ==
    # original_raw_bytes — побайтовое сравнение; парсер принимает
    # ТОЛЬКО точные H2 canonical bytes.
    try:
        canonical = canonical_bytes(document)
    except Exception as exc:  # fail-closed: повторная сериализация
        # невозможна (например, переполнение float → inf) — байты не
        # канонические
        raise ValueError(
            "artifact bytes are not the exact H2 canonical encoding "
            f"(re-serialization refused): {exc}") from exc
    if canonical != bytes(raw):
        raise ValueError(
            "artifact bytes are not the exact H2 canonical encoding of "
            "the parsed document (canonical_bytes(document) != raw "
            "bytes); parseable-but-non-canonical JSON variants — "
            "whitespace, indentation, key order, separators, "
            "alternative Unicode representation, alternative numeric "
            "forms — are rejected (CORRECTION R4-A §3)")
    return document
