# verification/h7_6_r2/test_write_once.py
# SAMSUNG V4 CORE — H7.6 — R2 — T-W1 / T-W2 / T-W5 / T-W8
# (документ 3 §6) + контракт аргументов + РЕАЛЬНЫЙ Windows-вариант T-W1.
#
# T-W1 — happy path + повтор (write-once по контракту CREATE_NEW).
# T-W2 — отказы WriteFile / неполная запись / FlushFileBuffers;
#        fail-closed; частичный файл остаётся; повторного имени нет.
# T-W5 — недоступность CREATE_NEW-пути → полный отказ примитива,
#        никакого fallback (os.replace/temp+rename отсутствуют).
# T-W8 — wall-clock-изоляция: время не попадает в артефакты.
#
# Все seam-тесты детерминированы: проверки по счётчикам/флагам/журналу
# вызовов, НЕ по sleep-времени (документ 3 §6).

import os

import pytest

from durable_persistence import (
    StorageIOError,
    WriteOnceViolationError,
    durable_write_once,
)
from durable_persistence.platform.windows_api import (
    CREATE_NEW,
    FILE_ATTRIBUTE_NORMAL,
    GENERIC_WRITE,
)

pytestmark = pytest.mark.h7_6_r2

PAYLOAD = b'{"ack_schema_version":1,"generation":7}\n'


# ---------------------------------------------------------------------------
# T-W1 — happy path + повтор
# ---------------------------------------------------------------------------

class TestTW1HappyPathAndRepeat:
    def test_happy_path_creates_exact_content(self, tmp_path, fake_api):
        target = tmp_path / "ack-000007.json"
        result = durable_write_once(str(tmp_path), "ack-000007.json",
                                    PAYLOAD, _api=fake_api)

        # Точное содержимое (payload не изменён, без дописей).
        assert target.read_bytes() == PAYLOAD

        # Результат: полный путь и точное количество байтов.
        assert result.target_path == str(target)
        assert result.bytes_written == len(PAYLOAD)

        # Нормативная последовательность §3.1: РОВНО
        # create → write → flush → close, по одному разу.
        assert fake_api.sequence() == [
            "create_file_w", "write_file", "flush_file_buffers",
            "close_handle",
        ]

        # Точные нормативные параметры CreateFileW (§3.3).
        create_kwargs = fake_api.calls_of("create_file_w")[0][1]
        assert create_kwargs["desired_access"] == GENERIC_WRITE
        assert create_kwargs["share_mode"] == 0
        assert create_kwargs["creation_disposition"] == CREATE_NEW
        assert create_kwargs["flags_and_attributes"] == FILE_ATTRIBUTE_NORMAL

        # WriteFile получил полный payload и lpOverlapped-семантику
        # (запись одним вызовом; повторных записей нет).
        assert len(fake_api.calls_of("write_file")) == 1
        assert fake_api.calls_of("write_file")[0][1]["length"] == len(PAYLOAD)

        # HANDLE закрыт; утечек нет (санитарная проверка seam).
        assert fake_api.open_handles == set()

    def test_repeat_same_name_is_write_once_violation(
            self, tmp_path, fake_api):
        first = durable_write_once(str(tmp_path), "ack-000007.json",
                                   PAYLOAD, _api=fake_api)
        creates_before = len(fake_api.calls_of("create_file_w"))
        total_calls_before = len(fake_api.calls)

        with pytest.raises(WriteOnceViolationError) as excinfo:
            durable_write_once(str(tmp_path), "ack-000007.json",
                               b'{"other":1}\n', _api=fake_api)

        # Источник отказа — контракт CREATE_NEW (ERROR_FILE_EXISTS=80),
        # НЕ предпроверка существования.
        assert excinfo.value.win32_code == 80
        assert excinfo.value.target == str(first.target_path)
        create_calls = fake_api.calls_of("create_file_w")[creates_before:]
        assert len(create_calls) == 1
        assert create_calls[0][1]["creation_disposition"] == CREATE_NEW

        # Существующий файл НЕ изменён (write-once).
        assert (tmp_path / "ack-000007.json").read_bytes() == PAYLOAD

        # Ни write, ни flush, ни close по существующему имени не было.
        new_calls = [c[0] for c in fake_api.calls[total_calls_before:]]
        assert "write_file" not in new_calls
        assert "flush_file_buffers" not in new_calls

    def test_repeat_after_partial_file_is_violation_no_overwrite(
            self, tmp_path, fake_api):
        # Частичный файл с финальным именем (T-W2 → W-β): повторная
        # запись поверх него невозможна (B-2E).
        fake_api.queue_failure("write_file", ("partial", 2))
        with pytest.raises(StorageIOError):
            durable_write_once(str(tmp_path), "seg-000001.json",
                               b"ABCDE", _api=fake_api)
        assert (tmp_path / "seg-000001.json").read_bytes() == b"AB"

        fake_api.calls.clear()
        with pytest.raises(WriteOnceViolationError):
            durable_write_once(str(tmp_path), "seg-000001.json",
                               b"XYZ", _api=fake_api)
        # Поверх частичного файла записи нет (B-2E).
        assert "write_file" not in fake_api.sequence()
        assert (tmp_path / "seg-000001.json").read_bytes() == b"AB"

    def test_empty_payload_is_legal_write_once(self, tmp_path, fake_api):
        result = durable_write_once(str(tmp_path), "metadata-000001.json",
                                    b"", _api=fake_api)
        assert result.bytes_written == 0
        assert (tmp_path / "metadata-000001.json").read_bytes() == b""

    @pytest.mark.windows_integration
    def test_real_windows_create_and_repeat(self, tmp_path, real_windows_api):
        """РЕАЛЬНЫЙ Windows API (kernel32): CREATE_NEW + ERROR_FILE_EXISTS.

        Исполняется только на Windows (ТЗ R2 §13: реальная интеграция
        не подменяется mock-объектами).
        """
        target = os.path.join(str(tmp_path), "real-ack-000001.json")
        result = durable_write_once(str(tmp_path), "real-ack-000001.json",
                                    PAYLOAD, _api=real_windows_api)
        assert result.target_path == target
        with open(target, "rb") as fh:
            assert fh.read() == PAYLOAD

        with pytest.raises(WriteOnceViolationError) as excinfo:
            durable_write_once(str(tmp_path), "real-ack-000001.json",
                               b"OTHER", _api=real_windows_api)
        assert excinfo.value.win32_code == 80
        with open(target, "rb") as fh:
            assert fh.read() == PAYLOAD


# ---------------------------------------------------------------------------
# T-W2 — отказы записи/flush; частичный файл; без повторной записи
# ---------------------------------------------------------------------------

class TestTW2WriteAndFlushFailures:
    def test_write_file_failure_fail_closed(self, tmp_path, fake_api):
        fake_api.queue_failure("write_file", 21)  # ERROR_NOT_READY (прим.)
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "pj-0001-0001.json",
                               PAYLOAD, _api=fake_api)
        # Диагностика: исходный WinAPI-код сохранён (ТЗ R2 §7).
        assert excinfo.value.win32_code == 21
        assert excinfo.value.api_name == "WriteFile"

        # Частичный файл с финальным именем остался (W-β), ПУСТОЙ
        # (модель create-then-write).
        assert (tmp_path / "pj-0001-0001.json").read_bytes() == b""

        # Последовательность остановлена после WriteFile; close выполнен
        # (правило шага 4: закрыть handle на выходе); flush НЕ был.
        seq = fake_api.sequence()
        assert seq == ["create_file_w", "write_file", "close_handle"]

        # НИКАКОЙ повторной записи: в журнале ровно один write_file.
        assert len(fake_api.calls_of("write_file")) == 1

        # Повторное имя → write-once отказ; поверх частичного файла
        # записи нет (B-2E).
        fake_api.calls.clear()
        with pytest.raises(WriteOnceViolationError):
            durable_write_once(str(tmp_path), "pj-0001-0001.json",
                               PAYLOAD, _api=fake_api)
        assert "write_file" not in fake_api.sequence()

    def test_partial_write_is_failure_without_rewrite(
            self, tmp_path, fake_api):
        fake_api.queue_failure("write_file", ("partial", 5))
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "ej-0001-0001.json",
                               PAYLOAD, _api=fake_api)
        assert excinfo.value.step == "write_file_length"
        assert "written=5" in str(excinfo.value)

        # Частичное содержимое: ровно 5 байтов, файл НЕ удалён и НЕ
        # исправлен примитивом (W-β → классификация будущего recovery).
        partial = (tmp_path / "ej-0001-0001.json").read_bytes()
        assert partial == PAYLOAD[:5]

        # РОВНО ОДИН вызов WriteFile (никакой дозаписи/повтора).
        assert len(fake_api.calls_of("write_file")) == 1

        # close после частичной записи выполнен; flush не достигнут.
        assert fake_api.sequence() == [
            "create_file_w", "write_file", "close_handle",
        ]

    def test_flush_failure_fail_closed_close_not_masked(
            self, tmp_path, fake_api):
        fake_api.queue_failure("flush_file_buffers", 33)
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "metadata-000001.json",
                               PAYLOAD, _api=fake_api)
        assert excinfo.value.win32_code == 33
        assert excinfo.value.api_name == "FlushFileBuffers"

        # Содержимое записано (модель ФС), но flush отказал → отказ
        # примитива; success не возвращён.
        seq = fake_api.sequence()
        assert seq == [
            "create_file_w", "write_file", "flush_file_buffers",
            "close_handle",
        ]
        assert len(fake_api.calls_of("write_file")) == 1  # без повторов

        # Повтор того же имени → write-once отказ (имя уже существует).
        fake_api.calls.clear()
        with pytest.raises(WriteOnceViolationError):
            durable_write_once(str(tmp_path), "metadata-000001.json",
                               PAYLOAD, _api=fake_api)

    def test_failure_leaves_no_extra_files_in_directory(
            self, tmp_path, fake_api):
        fake_api.queue_failure("write_file", 21)
        with pytest.raises(StorageIOError):
            durable_write_once(str(tmp_path), "aj-0001-0001.json",
                               PAYLOAD, _api=fake_api)
        # В каталоге ровно один артефакт (частичный, с финальным
        # именем); никаких temp-файлов, никаких копий.
        entries = sorted(os.listdir(tmp_path))
        assert entries == ["aj-0001-0001.json"]


# ---------------------------------------------------------------------------
# T-W5 — недоступность CREATE_NEW → полный отказ, никакого fallback
# ---------------------------------------------------------------------------

class TestTW5CreateNewUnavailable:
    def test_permanent_create_failure_full_refusal(self, tmp_path, fake_api):
        # CREATE_NEW-путь недоступен (постоянный код при каждой
        # попытке) — примитив полностью отказывает.
        fake_api.queue_failure("create_file_w", 3)   # ERROR_PATH_NOT_FOUND
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "ack-000001.json",
                               PAYLOAD, _api=fake_api)
        assert excinfo.value.win32_code == 3

        # Никакого fallback: каталог ПУСТ; ни os.replace/temp+rename,
        # ни другого механизма перезаписи не существует структурно.
        assert os.listdir(tmp_path) == []

    def test_retry_exhaustion_is_full_refusal(self, tmp_path, fake_api,
                                              fake_clock):
        fake_api.queue_failure("create_file_w", 32)
        fake_api.queue_failure("create_file_w", 32)
        fake_api.queue_failure("create_file_w", 32)
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "ack-000001.json",
                               PAYLOAD, _api=fake_api, _clock=fake_clock)
        assert excinfo.value.step == "create_file_retry_exhausted"
        assert excinfo.value.attempts == 3
        assert os.listdir(tmp_path) == []


# ---------------------------------------------------------------------------
# Контракт аргументов (ТЗ R2 §7): traversal, типы, платформенные правила
# ---------------------------------------------------------------------------

class TestArgumentContract:
    def test_str_payload_is_rejected_without_encoding(self, tmp_path,
                                                      fake_api):
        with pytest.raises(TypeError):
            durable_write_once(str(tmp_path), "ack-000001.json",
                               '{"x":1}\n', _api=fake_api)
        # Ничего не создано, ни одного WinAPI-вызова не было.
        assert os.listdir(tmp_path) == []
        assert fake_api.calls == []

    def test_bytearray_and_memoryview_rejected(self, tmp_path, fake_api):
        with pytest.raises(TypeError):
            durable_write_once(str(tmp_path), "a.json", bytearray(b"x"),
                               _api=fake_api)
        with pytest.raises(TypeError):
            durable_write_once(str(tmp_path), "a.json",
                               memoryview(b"x"), _api=fake_api)
        assert fake_api.calls == []

    def test_path_traversal_forms_rejected(self, tmp_path, fake_api):
        bad_names = [
            "..",
            "../ack.json",
            "..\\ack.json",
            "sub/ack.json",
            "sub\\ack.json",
            "/abs/ack.json",
            "C:\\ack.json",
            "ack.json/../../x",
        ]
        for name in bad_names:
            with pytest.raises(ValueError):
                durable_write_once(str(tmp_path), name, PAYLOAD,
                                   _api=fake_api)
        assert fake_api.calls == []
        assert os.listdir(tmp_path) == []

    def test_reserved_device_names_rejected(self, tmp_path, fake_api):
        for name in ("CON", "con.txt", "PRN", "AUX", "NUL", "COM1",
                     "com9", "LPT1", "lpt9", "NUL.json"):
            with pytest.raises(ValueError):
                durable_write_once(str(tmp_path), name, PAYLOAD,
                                   _api=fake_api)
        assert fake_api.calls == []

    def test_invalid_filename_characters_rejected(self, tmp_path, fake_api):
        for name in ('a<b>c"d', "e|f", "g?h", "i*j", "k:l", "m\x01n",
                     "trailing.", "trailing ", "", "a\x00b"):
            with pytest.raises(ValueError):
                durable_write_once(str(tmp_path), name, PAYLOAD,
                                   _api=fake_api)
        assert fake_api.calls == []

    def test_path_length_limit(self, tmp_path, fake_api):
        # joined = len(tmp_path) + 1 + len(name) >= 260 (MAX_PATH)
        long_name = "x" * (259 - len(str(tmp_path)))
        target_len = len(os.path.join(str(tmp_path), long_name))
        assert target_len >= 260
        with pytest.raises(ValueError):
            durable_write_once(str(tmp_path), long_name, PAYLOAD,
                               _api=fake_api)
        assert fake_api.calls == []

    def test_missing_directory_not_created(self, tmp_path_factory,
                                           fake_api):
        missing = os.path.join(
            str(tmp_path_factory.mktemp("missing_parent")), "no_such_dir"
        )
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(missing, "ack.json", PAYLOAD,
                               _api=fake_api)
        assert excinfo.value.step == "ensure_directory"
        assert not os.path.exists(missing)
        assert fake_api.calls == []


# ---------------------------------------------------------------------------
# T-W8 — wall-clock-изоляция
# ---------------------------------------------------------------------------

class TestTW8WallClockIsolation:
    def test_retry_deadline_series_changes_no_artifact_bytes(
            self, tmp_path, fake_api, fake_clock):
        # Серия с ретраями и почти-исчерпанным deadline — артефакт
        # побайтно равен happy-path артефакту того же payload.
        fake_api.queue_failure("create_file_w", 32)
        fake_api.queue_failure("create_file_w", 5)
        fake_clock.set_time(0.0)

        result = durable_write_once(str(tmp_path), "ack-000001.json",
                                    PAYLOAD, _api=fake_api,
                                    _clock=fake_clock)

        stored = (tmp_path / "ack-000001.json").read_bytes()
        assert stored == PAYLOAD                      # содержимое без времени
        assert result.bytes_written == len(PAYLOAD)

        # Имя файла ровно запрошенное: никаких временных меток в имени.
        assert os.listdir(tmp_path) == ["ack-000001.json"]

        # В содержимом нет ни одного байта сверх payload (никаких
        # time-полей примитив не добавляет).
        assert PAYLOAD not in (b"", stored) or stored == PAYLOAD
        assert stored.count(b"\n") == PAYLOAD.count(b"\n")

    def test_deadline_exhaustion_creates_no_artifact(
            self, tmp_path, fake_api, fake_clock):
        fake_api.queue_failure("create_file_w", 32)
        fake_clock.enable_deadline_jump()
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "ack-000001.json",
                               PAYLOAD, _api=fake_api, _clock=fake_clock)
        assert excinfo.value.step == "create_file_retry_deadline"
        # Ни артефакта, ни временного имени не существует.
        assert os.listdir(tmp_path) == []

    def test_backoffs_are_normative_constants_no_wall_clock_in_output(
            self, tmp_path, fake_api, fake_clock):
        # Серия на изолированном пути: две транзиентные ошибки →
        # исчерпание; backoff-константы точно {50 ms, 200 ms} (§3.4);
        # время прошло только через адаптер и не записано никуда
        # (артефактов нет).
        fake_api.queue_failure("create_file_w", 32)
        fake_api.queue_failure("create_file_w", 32)
        fake_api.queue_failure("create_file_w", 32)
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "a.json", b"p",
                               _api=fake_api, _clock=fake_clock)
        assert excinfo.value.step == "create_file_retry_exhausted"
        assert fake_clock.sleeps == [0.050, 0.200]
        assert os.listdir(tmp_path) == []
