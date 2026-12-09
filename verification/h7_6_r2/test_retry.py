# verification/h7_6_r2/test_retry.py
# SAMSUNG V4 CORE — H7.6 — R2 — T-W4: RETRY-СЕРИЯ (документ 3 §3.4/§6)
#
# Проверки (все детерминированы, без реального sleep):
#   * транзиентные ошибки на первых k<2 попытках → успех;
#   * исчерпание 3 попыток → StorageIOError;
#   * backoff-константы ровно {50 ms, 200 ms};
#   * ERROR_ACCESS_DENIED → та же транзиентная серия;
#   * ERROR_FILE_EXISTS → БЕЗ ретрая (write-once отказ);
#   * постоянные IO-коды → БЕЗ ретрая;
#   * deadline-инъекция → отказ при исчерпании;
#   * нормативные константы серии.
#
# Все серии исполняются на пути внутри tmp_path (изолированная ФС).

import pytest

from durable_persistence.platform.errors import (
    StorageIOError,
    WriteOnceViolationError,
)
from durable_persistence.platform.retry import (
    RETRY_BACKOFF_SECONDS,
    RETRY_DEADLINE_SECONDS,
    RETRY_MAX_ATTEMPTS,
    TRANSIENT_CREATE_ERROR_CODES,
    RetryPolicy,
    create_file_with_retry,
)

pytestmark = pytest.mark.h7_6_r2


def _create(api, clock, path):
    return create_file_with_retry(api, path, clock=clock)


class TestNormativeConstants:
    def test_series_constants_match_contract(self):
        # Документ 3 §3.4: ≤3 попытки; backoff {50 ms, 200 ms};
        # deadline 15 с; транзиентные коды ровно {32, 5}.
        assert RETRY_MAX_ATTEMPTS == 3
        assert RETRY_BACKOFF_SECONDS == (0.050, 0.200)
        assert RETRY_DEADLINE_SECONDS == 15.0
        assert TRANSIENT_CREATE_ERROR_CODES == frozenset({32, 5})
        policy = RetryPolicy()
        assert policy.max_attempts == 3
        assert policy.backoff_seconds == (0.050, 0.200)
        assert policy.deadline_seconds == 15.0

    def test_classification_table(self):
        assert classify_code(80) == "write_once_violation"
        assert classify_code(32) == "transient"
        assert classify_code(5) == "transient"
        for code in (0, 1, 2, 3, 4, 6, 21, 33, 87, 123, 1392):
            assert classify_code(code) == "permanent"


def classify_code(code):
    from durable_persistence.platform.retry import classify_create_failure
    return classify_create_failure(code)


class TestTW4RetrySeries:
    def test_transient_then_success_sharing_violation(
            self, tmp_path, fake_api, fake_clock):
        fake_api.queue_failure("create_file_w", 32)
        path = str(tmp_path / "ack-000001.json")
        handle = _create(fake_api, fake_clock, path)
        assert handle >= 1
        assert len(fake_api.calls_of("create_file_w")) == 2
        assert fake_clock.sleeps == [0.050]
        # Файл создан в изолированном каталоге (модель CREATE_NEW).
        assert (tmp_path / "ack-000001.json").exists()

    def test_transient_mixed_codes_then_success(self, tmp_path, fake_api,
                                                fake_clock):
        # Попытка 1: SHARING_VIOLATION; попытка 2: ACCESS_DENIED;
        # попытка 3: успех. Ровно максимальная серия.
        fake_api.queue_failure("create_file_w", 32)
        fake_api.queue_failure("create_file_w", 5)
        path = str(tmp_path / "ack-000002.json")
        handle = _create(fake_api, fake_clock, path)
        assert handle >= 1
        assert len(fake_api.calls_of("create_file_w")) == 3
        assert fake_clock.sleeps == [0.050, 0.200]

    def test_access_denied_series_success(self, tmp_path, fake_api,
                                          fake_clock):
        fake_api.queue_failure("create_file_w", 5)
        path = str(tmp_path / "ack-000003.json")
        handle = _create(fake_api, fake_clock, path)
        assert handle >= 1
        assert fake_clock.sleeps == [0.050]

    def test_exhaustion_after_three_attempts(self, tmp_path, fake_api,
                                             fake_clock):
        fake_api.queue_failure("create_file_w", 32)
        fake_api.queue_failure("create_file_w", 32)
        fake_api.queue_failure("create_file_w", 32)
        path = str(tmp_path / "ack-000004.json")
        with pytest.raises(StorageIOError) as excinfo:
            _create(fake_api, fake_clock, path)
        assert excinfo.value.step == "create_file_retry_exhausted"
        assert excinfo.value.attempts == 3
        assert excinfo.value.win32_code == 32
        assert len(fake_api.calls_of("create_file_w")) == 3
        assert fake_clock.sleeps == [0.050, 0.200]
        assert not (tmp_path / "ack-000004.json").exists()

    def test_error_file_exists_never_retried(self, tmp_path, fake_api,
                                             fake_clock):
        fake_api.queue_failure("create_file_w", 80)
        path = str(tmp_path / "ack-000005.json")
        with pytest.raises(WriteOnceViolationError) as excinfo:
            _create(fake_api, fake_clock, path)
        assert excinfo.value.win32_code == 80
        assert excinfo.value.target == path
        assert len(fake_api.calls_of("create_file_w")) == 1
        assert fake_clock.sleeps == []

    def test_error_file_exists_after_transient_not_retried(
            self, tmp_path, fake_api, fake_clock):
        # 80 на любой позиции серии прекращает серию немедленно.
        fake_api.queue_failure("create_file_w", 32)
        fake_api.queue_failure("create_file_w", 80)
        path = str(tmp_path / "ack-000006.json")
        with pytest.raises(WriteOnceViolationError):
            _create(fake_api, fake_clock, path)
        assert len(fake_api.calls_of("create_file_w")) == 2
        assert fake_clock.sleeps == [0.050]

    def test_permanent_io_code_never_retried(self, tmp_path, fake_api,
                                             fake_clock):
        fake_api.queue_failure("create_file_w", 3)   # ERROR_PATH_NOT_FOUND
        path = str(tmp_path / "ack-000007.json")
        with pytest.raises(StorageIOError) as excinfo:
            _create(fake_api, fake_clock, path)
        assert excinfo.value.step == "create_file"
        assert excinfo.value.attempts == 1
        assert excinfo.value.win32_code == 3
        assert len(fake_api.calls_of("create_file_w")) == 1
        assert fake_clock.sleeps == []

    def test_deadline_expiration_refuses_next_attempt(
            self, tmp_path, fake_api, fake_clock):
        fake_api.queue_failure("create_file_w", 32)
        fake_clock.enable_deadline_jump()
        path = str(tmp_path / "ack-000008.json")
        with pytest.raises(StorageIOError) as excinfo:
            _create(fake_api, fake_clock, path)
        assert excinfo.value.step == "create_file_retry_deadline"
        # Новая попытка после deadline не начиналась: попытка одна.
        assert excinfo.value.attempts == 1
        assert len(fake_api.calls_of("create_file_w")) == 1
        assert fake_clock.sleeps == [0.050]

    def test_deadline_at_exact_boundary_refuses(self, tmp_path, fake_api,
                                                fake_clock):
        # Детерминированная граница: время ровно 15.0 с после старта.
        fake_api.queue_failure("create_file_w", 32)
        original_sleep = fake_clock.sleep

        def sleep_then_jump(seconds):
            original_sleep(seconds)
            if fake_clock.now() < 15.0:
                fake_clock.set_time(15.0)

        fake_clock.sleep = sleep_then_jump  # детерминированная инъекция
        path = str(tmp_path / "ack-000009.json")
        with pytest.raises(StorageIOError) as excinfo:
            _create(fake_api, fake_clock, path)
        assert excinfo.value.step == "create_file_retry_deadline"
        assert fake_clock.now() == 15.0

    def test_retry_uses_normative_create_parameters(self, tmp_path,
                                                    fake_api, fake_clock):
        from durable_persistence.platform.windows_api import (
            CREATE_NEW,
            FILE_ATTRIBUTE_NORMAL,
            GENERIC_WRITE,
        )
        fake_api.queue_failure("create_file_w", 32)
        path = str(tmp_path / "ack-000010.json")
        _create(fake_api, fake_clock, path)
        for _, kwargs in fake_api.calls_of("create_file_w"):
            assert kwargs["desired_access"] == GENERIC_WRITE
            assert kwargs["share_mode"] == 0
            assert kwargs["creation_disposition"] == CREATE_NEW
            assert kwargs["flags_and_attributes"] == FILE_ATTRIBUTE_NORMAL

    @pytest.mark.windows_integration
    def test_real_windows_happy_path_without_delay(self, tmp_path,
                                                   real_windows_api):
        """РЕАЛЬНЫЙ Windows: happy path без серий ретраев; 80 без ретрая.

        Транзиентные ошибки CreateFileW воспроизводимо на реальном API
        не инъектируются (для этого существует seam-серия выше);
        проверяется граничное поведение: мгновенный успех и мгновенный
        write-once отказ.
        """
        import time
        from durable_persistence import durable_write_once
        name = "real-retry-ack.json"
        start = time.monotonic()
        result = durable_write_once(str(tmp_path), name, b"real-api\n",
                                    _api=real_windows_api)
        elapsed = time.monotonic() - start
        assert result.bytes_written == 9
        assert elapsed < 5.0  # happy path без серий ретраев

        # 80 — немедленный отказ без ретрая (по времени: мгновенный).
        start = time.monotonic()
        with pytest.raises(WriteOnceViolationError):
            durable_write_once(str(tmp_path), name, b"other\n",
                               _api=real_windows_api)
        assert time.monotonic() - start < 5.0
