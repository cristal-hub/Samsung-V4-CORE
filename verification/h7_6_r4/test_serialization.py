# verification/h7_6_r4/test_serialization.py
# SAMSUNG V4 CORE — H7.6 — R4 — ГРУППА 4 (план §10): канонический JSON +
# "\n"; строгий парсер (документ 2 §1/§1.2; план §7.1).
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


def test_canonical_bytes_is_canonical_json_plus_newline():
    document = {"b": 2, "a": [1, {"c": None}], "z": "текст"}
    raw = canonical_bytes(document)
    assert raw.endswith(b"\n")
    body = raw[:-1]
    # канонический порядок ключей, компактные разделители, ensure_ascii
    assert body == b'{"a":[1,{"c":null}],"b":2,"z":"\\u0442\\u0435\\u043a\\u0441\\u0442"}'


def test_canonical_bytes_is_deterministic_regardless_of_key_order():
    first = canonical_bytes({"a": 1, "b": 2, "c": {"x": 1, "y": 2}})
    second = canonical_bytes({"c": {"y": 2, "x": 1}, "b": 2, "a": 1})
    assert first == second


def test_canonical_bytes_rejects_nan_and_non_json():
    with pytest.raises(Exception):
        canonical_bytes({"x": float("nan")})
    with pytest.raises(Exception):
        canonical_bytes({"x": {1, 2}})


def test_parse_canonical_bytes_roundtrip():
    document = {"meta_schema_version": 1, "flush_generation": 7,
                "prev_metadata_sha256": None, "journals": {}}
    assert parse_canonical_bytes(canonical_bytes(document)) == document


def test_strict_parser_rejects_missing_newline():
    raw = b'{"a":1}'
    with pytest.raises(ValueError, match="terminator"):
        parse_canonical_bytes(raw)


def test_strict_parser_rejects_embedded_newline():
    raw = b'{"a":1}\n\n'
    with pytest.raises(ValueError, match="embedded newline"):
        parse_canonical_bytes(raw)


def test_strict_parser_rejects_duplicate_keys():
    raw = b'{"a":1,"a":2}\n'
    with pytest.raises(ValueError, match="duplicate JSON key"):
        parse_canonical_bytes(raw)


def test_strict_parser_rejects_nan_infinity():
    for token in (b"NaN", b"Infinity", b"-Infinity"):
        raw = b'{"a":' + token + b"}\n"
        with pytest.raises(ValueError, match="canonical JSON"):
            parse_canonical_bytes(raw)


def test_strict_parser_rejects_trailing_data():
    raw = b'{"a":1}\ntrailing'
    with pytest.raises(ValueError):
        parse_canonical_bytes(raw)


def test_strict_parser_rejects_non_utf8():
    raw = b'{"a":"\xff\xfe"}\n'
    with pytest.raises(ValueError, match="UTF-8"):
        parse_canonical_bytes(raw)


def test_strict_parser_rejects_non_object_root():
    raw = b"[1,2,3]\n"
    with pytest.raises(ValueError, match="JSON object"):
        parse_canonical_bytes(raw)


def test_strict_parser_rejects_empty_file():
    with pytest.raises(ValueError):
        parse_canonical_bytes(b"\n")
    with pytest.raises(ValueError):
        parse_canonical_bytes(b"")


def test_strict_parser_rejects_non_bytes():
    with pytest.raises(ValueError, match="bytes"):
        parse_canonical_bytes('{"a":1}\n')
