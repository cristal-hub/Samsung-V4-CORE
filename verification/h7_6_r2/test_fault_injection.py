# verification/h7_6_r2/test_fault_injection.py
# SAMSUNG V4 CORE — H7.6 — R2 — T-W3 + ПОКРЫТИЕ SEAM-ТОЧЕК + T-W9
# (документ 3 §6; ТЗ R2 §8/§9)
#
# T-W3 — гонка двух создателей одного имени: ровно один успех, второй —
#        WriteOnceViolationError; исход НЕ зависит от предпроверки
#        существования (защита — только контракт CREATE_NEW).
# T-W9 — гигиена последовательности: отказ CloseHandle → StorageIOError
#        + диагностика; HANDLE не переиспользуется; нет смешивания
#        HANDLE/fd; нет temp/имён-посредников.
#
# Seam-покрытие (ТЗ R2 §8, все 10 точек):
#   1. CreateFileW success/failure            — здесь + test_retry
#   2. WriteFile success/failure              — здесь + test_write_once
#   3. WriteFile неполная запись              — здесь + test_write_once
#   4. FlushFileBuffers success/failure       — здесь
#   5. CloseHandle success/failure            — здесь
#   6. ERROR_FILE_EXISTS                      — здесь + test_retry
#   7. ERROR_SHARING_VIOLATION                — здесь + test_retry
#   8. ERROR_ACCESS_DENIED                    — здесь + test_retry
#   9. Deadline expiration                    — здесь + test_retry
#  10. Race двух создателей                   — здесь (T-W3)

import threading

import pytest

from durable_persistence import (
    StorageIOError,
    WriteOnceViolationError,
    durable_write_once,
)

pytestmark = pytest.mark.h7_6_r2

PAYLOAD_A = b'{"creator":"A"}\n'
PAYLOAD_B = b'{"creator":"B"}\n'


# ---------------------------------------------------------------------------
# T-W3 — гонка двух создателей
# ---------------------------------------------------------------------------

class TestTW3CreatorRace:
    def test_race_exactly_one_success_seam(self, tmp_path, fake_api):
        # Два одновременных создателя одного имени через единый порт с
        # атомарной семантикой CREATE_NEW (блокировка = атомарность
        # ядра). Ровно один успех; второй — WriteOnceViolationError.
        barrier = threading.Barrier(2, timeout=10)
        results = {}
        errors = {}

        def creator(tag, payload):
            barrier.wait()
            try:
                results[tag] = durable_write_once(
                    str(tmp_path), "race-ack-000001.json", payload,
                    _api=fake_api,
                )
            except Exception as exc:  # noqa: BLE001 — фиксация класса
                errors[tag] = exc

        threads = [
            threading.Thread(target=creator, args=("A", PAYLOAD_A)),
            threading.Thread(target=creator, args=("B", PAYLOAD_B)),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

        assert len(results) == 1, f"успехов: {list(results)}"
        assert len(errors) == 1, f"отказов: {list(errors)}"
        (loser_tag, loser_exc), = errors.items()
        assert isinstance(loser_exc, WriteOnceViolationError)
        assert loser_exc.win32_code == 80

        # Содержимое артефакта — РОВНО payload победителя (без
        # смешивания/перезаписи).
        winner_payload = PAYLOAD_A if "A" in results else PAYLOAD_B
        stored = (tmp_path / "race-ack-000001.json").read_bytes()
        assert stored == winner_payload

        # Ровно две попытки CreateFileW (по одной от создателя).
        assert len(fake_api.calls_of("create_file_w")) == 2

    def test_race_independent_of_precheck(self, tmp_path, fake_api,
                                          monkeypatch):
        # Предпроверка существования НЕ влияет на исход: она
        # отключена (os.path.exists → False для диагностики), при этом
        # гонка по-прежнему даёт ровно один успех (защита — CREATE_NEW).
        import importlib
        dw_mod = importlib.import_module(
            "durable_persistence.platform.durable_write_once"
        )
        monkeypatch.setattr(dw_mod.os.path, "exists", lambda path: False)
        barrier = threading.Barrier(2, timeout=10)
        outcomes = []

        def creator(tag, payload):
            barrier.wait()
            try:
                durable_write_once(str(tmp_path),
                                   "race-precheck-ack.json", payload,
                                   _api=fake_api)
                outcomes.append(("ok", tag))
            except WriteOnceViolationError:
                outcomes.append(("violation", tag))

        threads = [
            threading.Thread(target=creator, args=("A", PAYLOAD_A)),
            threading.Thread(target=creator, args=("B", PAYLOAD_B)),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

        assert sorted(outcomes) == [("ok", "A"), ("violation", "B")] or \
            sorted(outcomes) == [("ok", "B"), ("violation", "A")]
        assert len(outcomes) == 2

    @pytest.mark.windows_integration
    def test_real_windows_race_two_creators(self, tmp_path,
                                            real_windows_api):
        """РЕАЛЬНЫЙ Windows API: гонка двух создателей (T-W3).

        Оба потока вызывают примитив с РЕАЛЬНЫМ kernel32 CREATE_NEW;
        атомарность гарантируется ядром, не предпроверкой.
        """
        import os
        outcomes = []
        barrier = threading.Barrier(2, timeout=10)

        def creator(tag):
            barrier.wait()
            try:
                durable_write_once(str(tmp_path), "real-race-ack.json",
                                   PAYLOAD_A if tag == "A" else PAYLOAD_B,
                                   _api=real_windows_api)
                outcomes.append(("ok", tag))
            except WriteOnceViolationError:
                outcomes.append(("violation", tag))

        threads = [threading.Thread(target=creator, args=("A",)),
                   threading.Thread(target=creator, args=("B",))]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

        assert sorted(t[0] for t in outcomes) == ["ok", "violation"]
        files = os.listdir(tmp_path)
        assert files == ["real-race-ack.json"]


# ---------------------------------------------------------------------------
# Seam-покрытие точек отказа (ТЗ R2 §8: пункты 1-9)
# ---------------------------------------------------------------------------

class TestFaultPointCoverage:
    def test_1_create_failure_success_matrix(self, tmp_path, fake_api):
        # Успех → результат; отказ (постоянный код) → StorageIOError.
        r = durable_write_once(str(tmp_path), "f-1-ok.json", b"x",
                               _api=fake_api)
        assert r.bytes_written == 1
        fake_api.queue_failure("create_file_w", 2)   # ERROR_FILE_NOT_FOUND
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "f-1-fail.json", b"x",
                               _api=fake_api)
        assert excinfo.value.api_name == "CreateFileW"
        assert excinfo.value.win32_code == 2

    def test_2_write_failure_stops_sequence_before_flush(
            self, tmp_path, fake_api):
        fake_api.queue_failure("write_file", 19)
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "f-2.json", b"data",
                               _api=fake_api)
        assert excinfo.value.api_name == "WriteFile"
        assert fake_api.sequence() == [
            "create_file_w", "write_file", "close_handle",
        ]

    def test_3_partial_write_recorded_fail_closed(self, tmp_path, fake_api):
        fake_api.queue_failure("write_file", ("partial", 1))
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "f-3.json", b"abcdef",
                               _api=fake_api)
        assert excinfo.value.step == "write_file_length"
        assert (tmp_path / "f-3.json").read_bytes() == b"a"

    def test_4_flush_failure(self, tmp_path, fake_api):
        fake_api.queue_failure("flush_file_buffers", 112)
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "f-4.json", b"q",
                               _api=fake_api)
        assert excinfo.value.api_name == "FlushFileBuffers"
        assert excinfo.value.win32_code == 112   # ERROR_DISK_FULL класс

    def test_5_close_failure_not_masked_by_success(self, tmp_path, fake_api):
        fake_api.queue_failure("close_handle", 6)   # ERROR_INVALID_HANDLE
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "f-5.json", b"q",
                               _api=fake_api)
        assert excinfo.value.api_name == "CloseHandle"
        assert excinfo.value.win32_code == 6
        assert excinfo.value.step == "close_handle"
        # Полная последовательность была выполнена (write+flush ok),
        # но успех НЕ возвращён (шаг 5 §3.1).
        assert fake_api.sequence() == [
            "create_file_w", "write_file", "flush_file_buffers",
            "close_handle",
        ]

    def test_6_error_file_exists_point(self, tmp_path, fake_api):
        (tmp_path / "f-6.json").write_bytes(b"seed")
        with pytest.raises(WriteOnceViolationError) as excinfo:
            durable_write_once(str(tmp_path), "f-6.json", b"new",
                               _api=fake_api)
        assert excinfo.value.win32_code == 80
        assert (tmp_path / "f-6.json").read_bytes() == b"seed"

    def test_7_8_transient_codes_retry_then_succeed(self, tmp_path,
                                                    fake_api, fake_clock):
        for code in (32, 5):
            fake_api.queue_failure("create_file_w", code)
        durable_write_once(str(tmp_path), "f-7-8.json", b"q",
                           _api=fake_api, _clock=fake_clock)
        assert fake_clock.sleeps == [0.050, 0.200]

    def test_9_deadline_point(self, tmp_path, fake_api, fake_clock):
        fake_api.queue_failure("create_file_w", 32)
        fake_clock.enable_deadline_jump()
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "f-9.json", b"q",
                               _api=fake_api, _clock=fake_clock)
        assert excinfo.value.step == "create_file_retry_deadline"

    def test_10_race_point_covered_by_tw3(self):
        # Пункт 10 (race) покрыт TestTW3CreatorRace; фиксируется явно
        # для полноты матрицы seam-покрытия.
        assert True


# ---------------------------------------------------------------------------
# T-W9 — гигиена последовательности (документ 3 §6; B-2)
# ---------------------------------------------------------------------------

class TestTW9CloseHandleHygiene:
    def test_close_failure_diagnostics_carry_code_and_target(
            self, tmp_path, fake_api):
        fake_api.queue_failure("close_handle", 6)
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "t-w9.json", PAYLOAD_A,
                               _api=fake_api)
        assert excinfo.value.api_name == "CloseHandle"
        assert excinfo.value.win32_code == 6
        assert excinfo.value.target == str(tmp_path / "t-w9.json")
        assert "CloseHandle" in str(excinfo.value)

    def test_handle_not_reused_after_any_outcome(self, tmp_path, fake_api):
        # Успех: ровно один handle, закрыт, повторно не используется.
        durable_write_once(str(tmp_path), "h-ok.json", b"1",
                           _api=fake_api)
        assert fake_api.open_handles == set()
        # Отказ WriteFile: handle закрыт на выходе, повторно не
        # используется; в отказном вызове ровно ОДНА попытка записи
        # (никакой повторной записи после отказа).
        fake_api.queue_failure("write_file", 21)
        writes_before = len(fake_api.calls_of("write_file"))
        with pytest.raises(StorageIOError):
            durable_write_once(str(tmp_path), "h-fail.json", b"2",
                               _api=fake_api)
        assert fake_api.open_handles == set()
        write_calls = fake_api.calls_of("write_file")[writes_before:]
        assert len(write_calls) == 1  # ровно одна попытка записи

    def test_no_handle_leak_on_close_failure(self, tmp_path, fake_api):
        fake_api.queue_failure("close_handle", 6)
        with pytest.raises(StorageIOError):
            durable_write_once(str(tmp_path), "leak.json", b"q",
                               _api=fake_api)
        # Примитив НЕ предпринимает вторую попытку закрытия/записи:
        # ровно один вызов close_handle (диагностика, не ретрай).
        assert len(fake_api.calls_of("close_handle")) == 1

    def test_close_failure_after_write_failure_recorded_not_masked(
            self, tmp_path, fake_api):
        # Основная ошибка — WriteFile; отказ close фиксируется в
        # диагностике и не подменяет её.
        fake_api.queue_failure("write_file", 21)
        fake_api.queue_failure("close_handle", 6)
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "double-fail.json", b"q",
                               _api=fake_api)
        assert excinfo.value.api_name == "WriteFile"
        assert excinfo.value.win32_code == 21
        assert "close_handle also failed" in excinfo.value.step


# ---------------------------------------------------------------------------
# CORRECTION R2-A — диагностический кейс двойного отказа:
# неполная запись (written < len) + отказ CloseHandle.
# Детерминированный seam-тест; классификация ошибок, RetryPolicy,
# нормативная последовательность WinAPI не изменяются.
# ---------------------------------------------------------------------------

class TestR2APartialWritePlusCloseFailure:
    def test_partial_write_plus_close_failure_diagnostics(
            self, tmp_path, fake_api):
        # Сценарий R2-A (полностью детерминирован seam-очередью):
        #   1. CreateFileW — успех;
        #   2. WriteFile возвращает НЕПОЛНОЕ количество байтов (3 из 6);
        #   3. CloseHandle также завершается ошибкой.
        #
        # Требования CORRECTION R2-A:
        #   * основная ошибка остаётся StorageIOError с
        #     step=write_file_length;
        #   * ошибка CloseHandle дополнительно отражается в диагностике
        #     основной ошибки, её код не теряется;
        #   * исходная информация отказа WriteFile не теряется
        #     (частичная запись возвращала успех и не несёт кода
        #     GetLastError — сохраняются api_name и written/requested;
        #     выдуманный код не подставляется);
        #   * никакой повторной записи и повторного закрытия;
        #   * частичный файл остаётся нетронутым;
        #   * нормативная последовательность не меняется: после
        #     неполной записи FlushFileBuffers не выполняется.
        fake_api.queue_failure("write_file", ("partial", 3))
        fake_api.queue_failure("close_handle", 6)
        with pytest.raises(StorageIOError) as excinfo:
            durable_write_once(str(tmp_path), "r2a-double-failure.json",
                               b"abcdef", _api=fake_api)

        error = excinfo.value
        # Основная ошибка: классификация неполной записи не изменена;
        # отказ CloseHandle отражён в диагностике (step), код 6 не
        # потерян.
        assert error.api_name == "WriteFile"
        assert error.step == (
            "write_file_length; close_handle also failed (win32_code=6)"
        )
        assert "close_handle also failed" in error.step
        assert "win32_code=6" in error.step
        # Исходная информация отказа WriteFile сохранена в сообщении;
        # новый код WinAPI не выдумывается.
        assert "written=3" in str(error)
        assert "requested=6" in str(error)
        assert error.win32_code is None
        # Нормативная последовательность без повторов: ровно один
        # write_file и ровно один close_handle; flush не выполнялся
        # (после неполной записи — fail-closed).
        assert fake_api.sequence() == [
            "create_file_w", "write_file", "close_handle",
        ]
        assert len(fake_api.calls_of("write_file")) == 1
        assert len(fake_api.calls_of("close_handle")) == 1
        # Частичный файл остаётся нетронутым: ровно записанные 3 байта,
        # финальное имя, удаления/переименования/исправления нет.
        assert (tmp_path / "r2a-double-failure.json").read_bytes() == b"abc"
