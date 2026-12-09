# verification/h7_6_r3/test_format_manifest.py
# SAMSUNG V4 CORE — H7.6 — R3 — паспорт storage_format.json
# (ТЗ R3 §5, §10.2; норматив Stage 0 §3.4 по решению владельца Q1)

import json

import pytest

from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_json,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.errors import (
    H2Error,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    CONTENT_SHA256_KEY,
    stamp_document,
)
from durable_persistence.storage.format_manifest import (
    CANONICALIZER,
    CANONICALIZER_KEY,
    FLUSH_ORDER,
    FLUSH_ORDER_KEY,
    JOURNAL_IDS,
    JOURNAL_IDS_KEY,
    MANIFEST_FILENAME,
    STAMP_ALGORITHM,
    STAMP_ALGORITHM_KEY,
    STORAGE_CREATED_AT_UTC_KEY,
    STORAGE_SCHEMA_VERSION_KEY,
    SUPPORTED_STORAGE_SCHEMA_VERSION,
    build_manifest_document,
    canonical_manifest_bytes,
    parse_manifest_bytes,
    validate_manifest_document,
)
from durable_persistence.storage import (
    ContentHashMismatchError,
    FormatVersionUnsupportedError,
    StorageFormatInvalidError,
)

pytestmark = pytest.mark.h7_6_r3

CREATED_AT = "2026-12-09T12:00:00Z"

ALL_KEYS = frozenset({
    STORAGE_SCHEMA_VERSION_KEY,
    JOURNAL_IDS_KEY,
    FLUSH_ORDER_KEY,
    STAMP_ALGORITHM_KEY,
    CANONICALIZER_KEY,
    STORAGE_CREATED_AT_UTC_KEY,
    CONTENT_SHA256_KEY,
})


def _valid_stamped():
    return build_manifest_document(CREATED_AT)


class TestBuildManifest:
    def test_exact_normative_keys(self):
        document = _valid_stamped()
        assert frozenset(document) == ALL_KEYS

    def test_exact_normative_values(self):
        document = _valid_stamped()
        assert document[STORAGE_SCHEMA_VERSION_KEY] == \
            SUPPORTED_STORAGE_SCHEMA_VERSION == 1
        assert document[JOURNAL_IDS_KEY] == list(JOURNAL_IDS)
        assert document[FLUSH_ORDER_KEY] == list(FLUSH_ORDER)
        assert document[STAMP_ALGORITHM_KEY] == STAMP_ALGORITHM
        assert document[CANONICALIZER_KEY] == CANONICALIZER
        assert document[STORAGE_CREATED_AT_UTC_KEY] == CREATED_AT

    def test_no_extra_identity_fields(self):
        # Решения владельца Q1/Q3: без storage_id, platform,
        # filesystem, mode, ack_protocol, format_name.
        document = _valid_stamped()
        for forbidden in ("storage_id", "platform", "filesystem",
                          "mode", "ack_protocol", "format_name"):
            assert forbidden not in document

    def test_stamp_follows_normative_h2_algorithm(self):
        document = _valid_stamped()
        payload = dict(document)
        declared = payload.pop(CONTENT_SHA256_KEY)
        recomputed = stamp_document(payload)[CONTENT_SHA256_KEY]
        assert declared == recomputed
        assert len(declared) == 64

    def test_created_at_must_be_iso_utc(self):
        for bad in ("2026-12-09 12:00:00", "2026-12-09T12:00:00",
                    "not-a-time", 12345, None):
            with pytest.raises(H2Error):
                build_manifest_document(bad)

    def test_deterministic_bytes(self):
        first = canonical_manifest_bytes(_valid_stamped())
        second = canonical_manifest_bytes(_valid_stamped())
        assert first == second

    def test_canonical_bytes_match_h2_convention(self):
        # Байт-равенство с нормативной конвенцией H2:
        # canonical_json + "\\n", UTF-8.
        stamped = _valid_stamped()
        expected = (canonical_json(stamped) + "\n").encode("utf-8")
        assert canonical_manifest_bytes(stamped) == expected

    def test_canonical_bytes_are_sorted_compact(self):
        text = canonical_manifest_bytes(_valid_stamped()).decode("utf-8")
        assert text.endswith("\n")
        document = json.loads(text)
        keys_in_text = [key for key in text.split('"')
                        if key in ALL_KEYS]
        assert keys_in_text == sorted(keys_in_text)
        assert ": " not in text  # компактные разделители
        assert ", " not in text


class TestParseManifest:
    def test_valid_bytes_roundtrip(self):
        raw = canonical_manifest_bytes(_valid_stamped())
        document = parse_manifest_bytes(raw)
        assert document == _valid_stamped()

    def test_rejects_non_bytes(self):
        with pytest.raises(StorageFormatInvalidError):
            parse_manifest_bytes("not-bytes")

    def test_rejects_invalid_utf8(self):
        with pytest.raises(StorageFormatInvalidError):
            parse_manifest_bytes(b"\xff\xfe{\x00}")

    def test_rejects_empty_file(self):
        with pytest.raises(StorageFormatInvalidError):
            parse_manifest_bytes(b"")

    def test_rejects_whitespace_only_file(self):
        with pytest.raises(StorageFormatInvalidError):
            parse_manifest_bytes(b"   \n")

    def test_rejects_corrupted_json(self):
        with pytest.raises(StorageFormatInvalidError):
            parse_manifest_bytes(b"{not valid json")

    def test_rejects_truncated_document(self):
        raw = canonical_manifest_bytes(_valid_stamped())
        with pytest.raises(StorageFormatInvalidError):
            parse_manifest_bytes(raw[: len(raw) // 2])

    def test_rejects_nan(self):
        with pytest.raises(StorageFormatInvalidError):
            parse_manifest_bytes(
                b'{"storage_schema_version": NaN}')

    def test_rejects_infinity(self):
        with pytest.raises(StorageFormatInvalidError):
            parse_manifest_bytes(
                b'{"storage_schema_version": Infinity}')

    def test_rejects_duplicate_keys(self):
        text = canonical_manifest_bytes(_valid_stamped()).decode("utf-8")
        mutated = text[:-2] + ', "journal_ids": []}\n'
        with pytest.raises(StorageFormatInvalidError) as excinfo:
            parse_manifest_bytes(mutated.encode("utf-8"))
        assert "duplicate" in str(excinfo.value)

    def test_rejects_non_object_top_level(self):
        with pytest.raises(StorageFormatInvalidError):
            parse_manifest_bytes(b'["EXECUTION_JOURNAL"]')
        with pytest.raises(StorageFormatInvalidError):
            parse_manifest_bytes(b"42")


class TestValidateManifest:
    def test_valid_document_accepted(self):
        assert validate_manifest_document(_valid_stamped()) is True

    @pytest.mark.parametrize("key", sorted(ALL_KEYS))
    def test_missing_required_field_rejected(self, key):
        document = dict(_valid_stamped())
        document.pop(key)
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(document)

    def test_unknown_field_rejected(self):
        document = dict(_valid_stamped())
        document["storage_id"] = "forbidden-by-owner-decision"
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(document)

    @pytest.mark.parametrize("version", [2, 3, 99])
    def test_higher_version_unsupported(self, version):
        document = dict(_valid_stamped())
        document[STORAGE_SCHEMA_VERSION_KEY] = version
        document = stamp_document(document)
        with pytest.raises(FormatVersionUnsupportedError):
            validate_manifest_document(document)

    @pytest.mark.parametrize("version", [0, -1, "1", True, 1.0, None])
    def test_non_integer_or_non_positive_version_is_damage(
            self, version):
        document = dict(_valid_stamped())
        document[STORAGE_SCHEMA_VERSION_KEY] = version
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(document)

    def test_version_checked_before_content(self):
        # Норматив SCHEMA_VERSIONING §2: версия РАНЬШЕ содержательных
        # проверок — несовместимая версия даже при множественных
        # повреждениях остальных полей.
        document = dict(_valid_stamped())
        document[STORAGE_SCHEMA_VERSION_KEY] = 7
        document[JOURNAL_IDS_KEY] = ["WRONG"]
        document[FLUSH_ORDER_KEY] = ["WRONG"]
        document[STAMP_ALGORITHM_KEY] = "unknown"
        document[CANONICALIZER_KEY] = "unknown"
        document = stamp_document(document)
        with pytest.raises(FormatVersionUnsupportedError):
            validate_manifest_document(document)

    def test_tampered_stamp_rejected(self):
        document = dict(_valid_stamped())
        document[STORAGE_CREATED_AT_UTC_KEY] = "2026-12-10T00:00:00Z"
        with pytest.raises(ContentHashMismatchError):
            validate_manifest_document(document)

    @pytest.mark.parametrize("declared", [64 * "z", "abc", 12345, None])
    def test_malformed_stamp_value_rejected(self, declared):
        document = dict(_valid_stamped())
        document[CONTENT_SHA256_KEY] = declared
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(document)

    @pytest.mark.parametrize("wrong", [
        ["EXECUTION_JOURNAL", "POSITION_JOURNAL"],
        ["POSITION_JOURNAL", "EXECUTION_JOURNAL", "AUDIT_JOURNAL"],
        ["EXECUTION_JOURNAL", "POSITION_JOURNAL", "AUDIT_JOURNAL",
         "EXTRA"],
        "EXECUTION_JOURNAL",
    ])
    def test_wrong_journal_ids_rejected(self, wrong):
        document = dict(_valid_stamped())
        document[JOURNAL_IDS_KEY] = wrong
        document = stamp_document(document)
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(document)

    @pytest.mark.parametrize("wrong", [
        ["POSITION_JOURNAL", "EXECUTION_JOURNAL", "AUDIT_JOURNAL"],
        ["EXECUTION_JOURNAL", "POSITION_JOURNAL"],
    ])
    def test_wrong_flush_order_rejected(self, wrong):
        document = dict(_valid_stamped())
        document[FLUSH_ORDER_KEY] = wrong
        document = stamp_document(document)
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(document)

    @pytest.mark.parametrize("key, wrong", [
        (STAMP_ALGORITHM_KEY, "sha256-custom"),
        (STAMP_ALGORITHM_KEY, 1),
        (CANONICALIZER_KEY, "json.dumps-default"),
        (CANONICALIZER_KEY, None),
    ])
    def test_wrong_protocol_fields_rejected(self, key, wrong):
        document = dict(_valid_stamped())
        document[key] = wrong
        document = stamp_document(document)
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(document)

    @pytest.mark.parametrize("bad", [
        "2026-12-09 12:00:00Z",
        "2026-12-09T12:00:00",
        20261209,
        None,
    ])
    def test_wrong_created_at_rejected(self, bad):
        document = dict(_valid_stamped())
        document[STORAGE_CREATED_AT_UTC_KEY] = bad
        document = stamp_document(document)
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(document)

    def test_non_mapping_rejected(self):
        with pytest.raises(StorageFormatInvalidError):
            validate_manifest_document(["not", "a", "mapping"])
