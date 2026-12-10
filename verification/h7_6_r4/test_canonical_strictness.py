# verification/h7_6_r4/test_canonical_strictness.py
# SAMSUNG V4 CORE — H7.6 — R4 — CORRECTION R4-A §8.1: ДЕЙСТВИТЕЛЬНО
# СТРОГИЙ CANONICAL JSON.
#
# Требование ТЗ R4-A §3 (ЗАДАЧА A): после строгого разбора JSON парсер
# обязан проверить canonical_bytes(parsed_document) == original_raw_bytes
# ПОБАЙТОВО; парсер отклоняет пробелы/отступы, отсутствующие в H2
# canonical JSON, неправильный порядок ключей, неканонические разделители,
# альтернативное представление Unicode и любые другие варианты,
# разбираемые как JSON, но не совпадающие с точным результатом H2
# canonical serializer. Корректные байты canonical_bytes(document)
# ОБЯЗАНЫ проходить парсер.
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import pytest

from durable_persistence.flush.serialization import (
    canonical_bytes,
    parse_canonical_bytes,
)

pytestmark = pytest.mark.h7_6_r4

_NOT_CANONICAL = "canonical"


# --- ПОЗИТИВ: корректные байты canonical_bytes ОБЯЗАНЫ проходить ---------

def test_canonical_bytes_pass_the_strict_parser():
    """Корректные байты canonical_bytes(document) проходят парсер
    (ТЗ R4-A §3: «корректные байты ... обязаны успешно проходить»)."""
    documents = [
        {"a": 1, "b": [1, 2, {"c": None, "d": True}], "z": "текст"},
        {"nested": {"deep": {"x": 1.5, "y": -0.25, "z": 0.0}}},
        {"empty": {}, "list": [], "s": "", "n": None},
        {"unicode": {"escaped": "\u0442", "pair": "\U0001f600"}},
        {"bools": [True, False], "big": 12345678901234567890},
    ]
    for document in documents:
        raw = canonical_bytes(document)
        assert parse_canonical_bytes(raw) == document


def test_full_artifact_bytes_from_real_flush_pass_parser(make_cycle):
    """Байты реальных артефактов (metadata/ack/сегмент цикла) проходят
    строгий парсер без изменений."""
    import os

    from verification.h7_6_r4.conftest import make_suffix
    cycle = make_cycle()
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 0, 2))
    result = cycle.coordinator.flush(
        suffix_pj=cycle.sources.suffix_after("pj", last_confirmed_index=-1),
        suffix_ej=cycle.sources.suffix_after("ej", last_confirmed_index=-1),
        suffix_aj=cycle.sources.suffix_after("aj", last_confirmed_index=-1),
    )
    assert result.generation == 1
    for parts in (("metadata", "metadata-000001.json"),
                  ("acks", "ack-000001.json"),
                  ("journals", "position_journal",
                   "segment-000001-0001.json")):
        path = cycle.root.path
        for part in parts:
            path = os.path.join(path, part)
        with open(path, "rb") as handle:
            raw = handle.read()
        assert raw.endswith(b"\n")
        assert parse_canonical_bytes(raw) is not None


# --- НЕГАТИВ: parseable-но-неканонические байты ОТКЛОНЯЮТСЯ --------------

def test_parser_rejects_space_after_separator():
    """JSON с пробелами в разделителях (неканонические разделители)."""
    for raw in (b'{"a": 1}\n',          # пробел после ":"
                b'{"a":1, "b":2}\n',    # пробел после ","
                b'{"a":1 ,"b":2}\n'):   # пробел перед ","
        with pytest.raises(ValueError, match=_NOT_CANONICAL):
            parse_canonical_bytes(raw)


def test_parser_rejects_indentation_and_multiline():
    """JSON с отступами/переносами строк (отсутствуют в H2 canonical
    JSON; внутренние "\\n" невозможны — ensure_ascii + компактные
    разделители)."""
    for raw in (b'{ "a":1 }\n',
                b'{\n  "a": 1\n}\n',
                b'{"a":\n1}\n',
                b'{\t"a":1}\n'):
        with pytest.raises(ValueError):
            parse_canonical_bytes(raw)


def test_parser_rejects_wrong_key_order():
    """Неправильный порядок ключей: H2 canonical_json сортирует ключи
    (sort_keys=True) — любой иной порядок байтов отклоняется."""
    document = {"b": 2, "a": 1, "c": {"y": 2, "x": 1}}
    wrong_order = b'{"b":2,"a":1,"c":{"y":2,"x":1}}\n'
    with pytest.raises(ValueError, match=_NOT_CANONICAL):
        parse_canonical_bytes(wrong_order)
    # Тот же документ в канонической форме — проходит:
    parsed = parse_canonical_bytes(canonical_bytes(document))
    assert parsed == {"a": 1, "b": 2, "c": {"x": 1, "y": 2}}


def test_parser_rejects_alternative_unicode_representation():
    r"""Альтернативное представление Unicode: литеральный UTF-8 вне
    \uXXXX-экранирования H2 (ensure_ascii=True) отклоняется; каноническая
    экранированная форма того же документа проходит."""
    raw_literal = '{"z":"\u0442\u0435\u043a\u0441\u0442"}\n'.encode("utf-8")
    with pytest.raises(ValueError, match=_NOT_CANONICAL):
        parse_canonical_bytes(raw_literal)
    canonical = canonical_bytes({"z": "\u0442\u0435\u043a\u0441\u0442"})
    assert canonical == ('{"z":"\\u0442\\u0435\\u043a\\u0441\\u0442"}\n'
                         .encode("ascii"))
    assert parse_canonical_bytes(canonical) == {
        "z": "\u0442\u0435\u043a\u0441\u0442"}


def test_parser_rejects_alternative_unicode_escaped_vs_literal_nested():
    """Смешанный документ: литеральный не-ASCII в НЕТРОНУТОМ поле —
    побайтовое расхождение с ensure_ascii-формой — отказ."""
    raw = '{"ascii":"ok","z":"\u0442"}\n'.encode("utf-8")
    with pytest.raises(ValueError, match=_NOT_CANONICAL):
        parse_canonical_bytes(raw)


def test_parser_rejects_non_canonical_numeric_forms():
    """Иные формы чисел, разбираемые как JSON, но не совпадающие с
    json.dumps parsed-значения: экспоненциальная форма, лишние нули,
    -0, ведущие пробелы в числе."""
    for raw in (b'{"a":1e2}\n',      # 1e2 → 100.0 → "100.0"
                b'{"a":1E2}\n',      # 1E2 → 100.0 → "100.0"
                b'{"a":1.50}\n',     # 1.50 → 1.5 → "1.5"
                b'{"a":-0}\n',       # -0 → 0 → "0"
                b'{"a":0.10}\n',     # 0.10 → 0.1 → "0.1"
                b'{"a":100.000}\n',  # 100.000 → 100.0 → "100.0"
                ):
        with pytest.raises(ValueError, match=_NOT_CANONICAL):
            parse_canonical_bytes(raw)


def test_parser_rejects_leading_and_trailing_whitespace():
    """Пробельные обрамления (не входят в H2 canonical bytes)."""
    for raw in (b' {"a":1}\n',
                b'{"a":1} \n',
                b'{"a":1}\t\n',
                b'\t{"a":1}\n'):
        with pytest.raises(ValueError):
            parse_canonical_bytes(raw)


def test_parser_rejects_parseable_but_non_canonical_nested_forms():
    """Прочие parseable-но-неканонические варианты: пустой объект с
    пробелом, массив с пробелами, escaped solidus (\\/), escaped буква."""
    for raw in (b'{"a":{ }}\n',
                b'{"a":[1, 2]}\n',
                b'{"a":"b\\/c"}\n',       # \/ эквивалентен / — не каноничен
                b'{"a":"\\u0061"}\n'):    # \u0061 эквивалентен "a"
        with pytest.raises(ValueError, match=_NOT_CANONICAL):
            parse_canonical_bytes(raw)


def test_parser_byte_comparison_is_exact_even_for_equal_semantics():
    """Документ, семантически идентичный каноническому, но отличающийся
    байтами, отклоняется; побайтово канонический — принимается.
    canonical_bytes(parsed_document) == original_raw_bytes — точная
    проверка ТЗ R4-A §3."""
    import json
    document = {"k": ["v1", "v2"], "n": 7}
    canonical = canonical_bytes(document)
    # переупорядоченные ключи + пробелы + литеральный unicode:
    variants = [
        b'{ "n":7, "k":["v1","v2"] }\n',
        b'{"k":["v1","v2"],"n":7}\n\n',  # дополнительный \n
        (b'{"k": ["v1", "v2"], "n": 7}\n'),
    ]
    for variant in variants:
        assert json.loads(variant.decode("utf-8").strip()) == document
        with pytest.raises(ValueError):
            parse_canonical_bytes(variant)
    assert parse_canonical_bytes(canonical) == document
    assert canonical_bytes(parse_canonical_bytes(canonical)) == canonical


def test_strict_parser_rejects_non_canonical_bytes_of_tampered_artifact():
    """Подмена артефакта НЕканоническими байтами (внешнее вмешательство):
    отказ происходит на строгости байтов (до содержательных проверок)."""
    raw = b'{"a": 1, "b": 2}\n'  # с пробелами
    with pytest.raises(ValueError, match=_NOT_CANONICAL):
        parse_canonical_bytes(raw)
