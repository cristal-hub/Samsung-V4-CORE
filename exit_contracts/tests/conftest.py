# exit_contracts/tests/conftest.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B. Конфигурация тестовой
# среды контрактного пакета (прецедент conftest H.3/H.5/H.6/H.7.3).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Bootstrap (прецедент decision_engine/tests/conftest.py): поиск корней
# принятых пакетов среди предков и sys.path.insert. SHA-гейт: примитивы
# H.2 canonical/immutability обязаны быть принятыми якорями baseline
# b860a5947aa6613f0bae46d335e7e8042a5ca588 — тесты запрещено запускать
# на изменённой базе (fail-closed).
#
# Тесты Stage B автономны: реальный VPM, брокер, сеть, исторические
# загрузки и исполнение НЕ требуются (ТЗ Stage B §12.6).

from __future__ import annotations

import hashlib
import importlib.util
import os
import sys

import pytest

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_PACKAGE_ROOT = os.path.dirname(_TESTS_DIR)
_REPO_ROOT = os.path.dirname(_PACKAGE_ROOT)

_H2_ROOT = os.path.join(_REPO_ROOT, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")

for _path in (_REPO_ROOT, _H2_ROOT, _TESTS_DIR):
    if os.path.isdir(_path) and _path not in sys.path:
        sys.path.insert(0, _path)

# Принятые якоря H.2-примитивов (SHA-256 файлов на обязательном baseline;
# прецедент SHA-гейта conftest H.6/H.7.3).
ACCEPTED_H2_CANONICAL_SHA256 = (
    "7911b8ffbf3d654ec49b3efa746868fa57966993526ebb9db6055da0372e84c0")
ACCEPTED_H2_IMMUTABILITY_SHA256 = (
    "35e7a28e627906fbeb81bfeba705f6272961ed0484c4df3ea0ae2f9a5cd38e0b")


def _file_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _require_anchor(relative_path: str, expected_sha256: str) -> None:
    full = os.path.join(_REPO_ROOT, relative_path)
    spec = importlib.util.find_spec("validators")
    if spec is None and not os.path.isfile(full):
        pytest.exit(
            f"exit_contracts/tests: отсутствует принятый примитив "
            f"{relative_path} — среда не соответствует baseline "
            f"(fail-closed)", returncode=2)
    if not os.path.isfile(full):
        pytest.exit(
            f"exit_contracts/tests: примитив {relative_path} не найден "
            f"относительно корня репозитория (fail-closed)", returncode=2)
    actual = _file_sha256(full)
    if actual != expected_sha256:
        pytest.exit(
            f"exit_contracts/tests: SHA-256 {relative_path} = {actual}, "
            f"ожидается принятый якорь {expected_sha256} — тесты "
            f"запрещено запускать на изменённой базе (fail-closed)",
            returncode=2)


_require_anchor(
    "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators/canonical.py",
    ACCEPTED_H2_CANONICAL_SHA256)
_require_anchor(
    "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators/immutability.py",
    ACCEPTED_H2_IMMUTABILITY_SHA256)
