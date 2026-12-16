#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HE-P16 T-0 (R1) — регрессионный запускатель репозитория Samsung-V4-CORE, hardened.

Запуск из корня репозитория (Windows / Python 3.11):

    py -3.11 scripts/run_regression.py
    py -3.11 scripts/run_regression.py --list
    py -3.11 scripts/run_regression.py --dry-run
    py -3.11 scripts/run_regression.py --include-legacy
    py -3.11 scripts/run_regression.py --json-out PATH
    py -3.11 scripts/run_regression.py --suite-timeout 600
    py -3.11 scripts/run_regression.py --allow-registry-drift   (только диагностика)
    py -3.11 scripts/run_regression.py --overwrite-report       (разрешить перезапись --json-out)

История версий схемы отчёта:
  * schema_version = 1 — поставка HE-P16 (коммит 9e326b4): базовые статусы
    PASS/FAIL/NOT RUN/SKIP, классификация по exit code, JSON scripts/artifacts/.
  * schema_version = 2 — поставка HE-P16 R1 (коммит 654796da). Аддитивные изменения:
      - новые статусы наборов: TIMEOUT, COLLECTION ERROR,
        INFRASTRUCTURE ERROR, INTERRUPTED (дочерний pytest прерван);
      - новые итоговые коды возврата: 3 (REGISTRY DRIFT), 4 (REPORT ERROR);
      - per-suite таймаут (--suite-timeout, дефолт 900с) с завершением
        ДЕРЕВА процессов (POSIX: killpg; Windows: taskkill /F /T);
      - min_expected_passed у каждого набора: PASS невозможен при
        0 passed / неполном skipped / счётчиках ниже floor (защита от
        ложного PASS при all-skipped и потере тестов);
      - registry drift detection: новые/удалённые/переименованные
        тестовые деревья, не покрытые реестром, fail-closed (exit 3);
      - JSON-отчёт по умолчанию пишется ВНЕ репозитория (system temp,
        имя с меткой времени и PID) — в дереве не создаётся мусора;
        --json-out требует --overwrite-report для перезаписи существующего
        файла (защита пользовательских отчётов);
      - в реестр добавлен набор scripts_selftest (самотесты runner'а) —
        закрыт разрыв D-T0-4 (самотест не был частью regression);
      - все новые поля JSON аддитивны; порядок ключей стабилен (sort_keys).
  * schema_version = 3 — поставка HE-P16 R1.2 (настоящая). Аддитивные
    изменения поверх v2 (v2-поля сохранены без изменений):
      - floor_class у каждого набора (STABLE | PLATFORM_VARIABLE | LEGACY)
        и точные pass floors (политика pass floors R1.1 §3/§5, фактическая
        реализация и подтверждение — R1.2); floor STABLE = точное число
        passed принятого прогона: тихая потеря даже одного теста невозможна;
      - discovery тестовых корней по ОБОИМ дефолтным шаблонам python_files
        pytest (test_*.py и *_test.py; R1.2 FIX-01);
      - завершение ВСЕЙ группы процессов на POSIX с ограниченным ожиданием
        и диагностикой; Windows — Job Object (TerminateJobObject) как
        первичный механизм, taskkill /F /T — fallback (R1.2 FIX-02);
      - ошибка записи drift-отчёта -> итоговый статус REPORT ERROR (exit 4)
        с fallback-evidence в system temp (R1.2 FIX-03).

  * schema_version = 4 — поставка WRC-R1 (Windows Regression Correction
    Package R1, workstream A). Аддитивные изменения поверх v3 (v3-поля
    сохранены без изменений; поставки R1.3 и R1.4 v3 не изменяли):
      - платформенно-осведомлённые pass floors: у Suite появляется
        platform_min_expected_passed — явная карта {os.name -> floor} для
        класса PLATFORM_VARIABLE; фактический floor набора резолвится по
        платформе запуска (resolve_suite_floor): известная платформа —
        значение карты, неизвестная платформа — СТРОГИЙ (максимальный)
        floor карты (fail-closed: PASS невозможен без положительного
        доказательства);
      - h7_6_r3 переклассифицирован STABLE -> PLATFORM_VARIABLE с картой
        {nt: 257, posix: 259}: первый реальный Windows-прогон показал
        257 passed + 13 skipped при POSIX 259 passed + 11 skipped (итого
        270 тестов на обеих платформах; расхождение — закономерные
        платформенные skip-маркеры 2×POSIX_ONLY + 11×POSIX_REAL_SYMLINK_ONLY
        на Windows против 2×WINDOWS_ONLY + 9×REAL_WINDOWS_ONLY на POSIX;
        матрица воспроизведена в self-тестах и отчёте поставки). Это
        перекалибровка по процедуре §7 политики pass floors (источник
        значений — фактические прогоны обеих платформ), а не ослабление:
        на каждой платформе floor остаётся ТОЧНЫМ числом passed принятого
        прогона этой платформы;
      - results[] дополняются полем floor_platform (платформа, по которой
        резолвился floor); план дополняется полем platform_min_expected_passed.

Поставка R1.3 (Windows process-tree termination hardening): schema v3
  НЕ изменяется, contract exit-кодов НЕ изменяется. Windows-механика
  завершения дерева переписана: единый WinAPI-адаптер kernel32 (полные
  argtypes/restype, pointer-sized HANDLE, GetLastError-диагностика;
  R1.3 FIX-01), доказательное подтверждение завершения (счётчик членов
  задания + пер-PID-проба OpenProcess/GetExitCodeProcess + замыкание
  по снимку Toolhelp32; R1.3 FIX-02), полная диагностика taskkill-fallback
  (rc/stdout/stderr/timeout/ошибка запуска; rc=0 не является
  доказательством; R1.3 FIX-03), идемпотентный владелец HANDLE задания
  (ровно одно CloseHandle на любом пути, R1.3 FIX-05). POSIX-механика
  групп не изменялась (R1.3 FIX-06).

Поставка R1.4 (Windows process lifecycle architecture): schema v3 НЕ
  изменяется, exit-коды runner'а НЕ изменяются. УСТРАНЕНА spawn race
  «Popen → Assign» (R1.3 задокументировала её как неустранимую —
  утверждение опровергнуто): Windows-последовательность запуска —
  Job Object создаётся и настраивается ДО spawn; процесс создаётся
  CREATE_SUSPENDED (первичный поток приостановлен ядром, пользовательский
  код невозможен); назначение в задание подтверждается ДО ResumeThread;
  первичный поток извлекается через Toolhelp32 thread-snapshot +
  OpenThread(THREAD_SUSPEND_RESUME) и возобновляется ResumeThread (ожидаемый
  предыдущий счётчик приостановок — 1); любой отказ до Resume → terminate
  suspended-процесса (код никогда не исполнялся) + закрытие задания +
  набор получает INFRASTRUCTURE ERROR (существующая классификация кодов >5;
  схема/exit-коды не изменяются). Разделены статусы завершения
  (NOT_ATTEMPTED/JOB_CREATED/PROCESS_CREATED_SUSPENDED/JOB_ASSIGNED/
  PROCESS_RESUMED/TERMINATION_REQUESTED/TERMINATION_CONFIRMED/
  TERMINATION_UNCONFIRMED/JOB_CLOSED/CLEANUP_FAILED); доказательство
  завершения — QueryInformationJobObject ActiveProcesses==0 (ограниченный
  опрос, время подтверждения фиксируется), независимо от способа запроса
  завершения (TerminateJobObject или taskkill при назначенном задании);
  BREAKAWAY_OK/SILENT_BREAKAWAY_OK никогда не устанавливаются; для деревьев
  без задания закрыт слепой пятно ложного доказательства
  (неатрибутируемые сироты/proof_blind_spot); неожиданное исключение
  communicate изолируется на уровне набора (INFRASTRUCTURE ERROR) — JSON
  пишется, остальные наборы продолжаются. POSIX-механика групп НЕ изменялась.

Назначение и границы (задание T-0 + R1):
  * каждый regression-набор запускается ОТДЕЛЬНЫМ pytest-процессом
    (никакого общего pytest-discovery);
  * используется фактический интерпретатор, которым запущен сам скрипт
    (sys.executable) — при запуске `py -3.11` это Python 3.11;
  * результат каждого пакета фиксируется отдельно;
  * сбор результатов продолжается после отказа пакета;
  * один зависший набор НЕ блокирует весь прогон (per-suite timeout);
  * ненулевой exit code при любом провале (включая NOT RUN/TIMEOUT/DRIFT);
  * машиночитаемый JSON-отчёт стабильной схемы;
  * runner НЕ изменяет исходный код и тестовые данные, НЕ удаляет
    пользовательские отчёты, НЕ использует сеть/брокера/внешние сервисы,
    НЕ запускает торговые сценарии, НЕ исправляет тесты автоматически;
  * управление кешем безопасно и предсказуемо: существующие каталоги
    .pytest_cache / __pycache__ НИКОГДА не удаляются и не изменяются;
    дочерним pytest-процессам задаётся PYTHONDONTWRITEBYTECODE=1 и
    флаг -p no:cacheprovider, чтобы прогон не создавал новые кеш-каталоги;
  * запрет запуска не из корня репозитория (проверка маркеров корня и cwd).

Контракт прерывания (Ctrl+C, платформенно-корректный):
  * POSIX: дочерний pytest стартует в СВОЕЙ сессии (start_new_session),
    поэтому Ctrl+C в терминале доставляет SIGINT только runner'у;
    runner, получив KeyboardInterrupt, завершает дерево процессов набора
    (SIGTERM группе -> grace -> SIGKILL группе), помечает текущий набор
    INTERRUPTED, остальные — NOT RUN, пишет JSON и завершается с кодом 130.
  * Windows: CTRL_C_EVENT консоли доставляется всем процессам, привязанным
    к консоли, включая дочерний pytest; возможны два исхода: дочерний
    процесс завершается сам (exit code 2) и/или runner завершает дерево
    (Job Object: TerminateJobObject с подтверждением; fallback — taskkill
    /F /T с полной диагностикой; R1.3). Завершение дерева подтверждается
    доказательствами (счётчик членов задания, пер-PID-проба, замыкание
    по снимку процессов); при неподтверждённом завершении в stderr-хвост
    пишется явное предупреждение runner'а. В обоих случаях набор НЕ может
    получить PASS: runner классифицирует как INTERRUPTED (child exit 2)
    либо завершает набор сам и помечает INTERRUPTED; JSON пишется;
    exit 130.
  * Гарантии «нет ложного PASS после прерывания» и «JSON всегда пишется»
    одинаковы на обеих платформах; механика доставки сигнала различается
    и не переносится с POSIX на Windows (см. HE_P16_R1_WINDOWS_COMPATIBILITY_REPORT.md).

Таймаут набора (R1 B2):
  * --suite-timeout SECONDS (дефолт 900с; максимальное наблюдаемое время
    набора на принятых прогонах ~55с — запас более 16x);
  * при превышении: завершение ДЕРЕВА процессов; статус TIMEOUT (не PASS);
    последующие наборы выполняются штатно; в JSON сохраняются
    timeout, duration, tails и причина.

Минимальный проход (R1 B3 + политика pass floors R1.1 §3, реализована R1.2 FIX-04;
платформенно-осведомлённые floors — WRC-R1 WS-A):
  * у каждого набора поле min_expected_passed — floor реального числа
    passed: PASS невозможен, если фактически прошло меньше тестов;
  * floor_class: STABLE (21 production-набор: floor = точное число passed
    принятого прогона, сумма 3566; тихая потеря даже одного теста
    обнаруживается), PLATFORM_VARIABLE (наборы с закономерной платформенной
    дельтой passed; WRC-R1: таких набора два — scripts_selftest, floor =
    минимум passed по платформам, и h7_6_r3 с ЯВНОЙ картой платформенных
    floors {nt: 257, posix: 259}: на каждой платформе floor остаётся точным
    числом passed принятого прогона этой платформы; фактический floor
    резолвится по os.name (resolve_suite_floor); неизвестная платформа —
    строгий (максимальный) floor карты, fail-closed), LEGACY
    (candidate_legacy: floor=1; полный skip не может быть PASS);
  * рост suite floor не ограничивает; контролируемое удаление тестов —
    только явная перекалибровка (HE_P16_R1_1_PASS_FLOOR_POLICY.md §7);
    платформенная карта — та же процедура: каждое значение карты должно
    быть подтверждено фактическим прогоном соответствующей платформы;
  * дополнительно: exit 0 при passed == 0 (полный skip или пустой набор)
    ВСЕГДА является отказом; exit 0 без распознаваемой summary-строки
    pytest — отказ (fail-closed);

Registry drift (R1 B4 + R1.2 FIX-01):
  * discovery всех каталогов, непосредственно содержащих тестовые файлы
    по дефолтным шаблонам python_files pytest (test_*.py И *_test.py),
    с явными исключениями (inbox-копии, легаси-candidate, кеш, .git);
  * сопоставление с покрытием реестра; НОВЫЕ/УДАЛЁННЫЕ корни = REGISTRY
    DRIFT: без --allow-registry-drift регрессия НЕ запускается (exit 3);
    с флагом — запускается, но итог не может быть чистым PASS (exit 3,
    final_status отражает drift); состав регрессии НИКОГДА не меняется
    автоматически.

Набор regression-наборов — ЯВНЫЙ НЕИЗМЕНЯЕМЫЙ кортеж REGISTRY ниже.
Источники списка: фактическое дерево репозитория (HEAD 644e58c9...) и
принятые per-package протоколы (HE_P16_STAGE_F1_REGRESSION_LOG.txt,
HE_P16_STAGE_F1_CORRECTION_03R1_REGRESSION_LOG.txt); устаревшие списки
из старых отчётов не копировались.

Только stdlib; никаких новых зависимостей.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

SCHEMA_VERSION = 4

EXIT_OK = 0
EXIT_FAILURES = 1          # любой провал на уровне набора (вкл. TIMEOUT/NOT RUN)
EXIT_USAGE = 2             # конфигурация/аргументы/отказ перезаписи отчёта
EXIT_REGISTRY_DRIFT = 3    # обнаружен registry drift (fail-closed)
EXIT_REPORT_ERROR = 4      # JSON-отчёт не записан (целостность evidence нарушена)
EXIT_INTERRUPTED = 130     # Ctrl+C

STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
STATUS_TIMEOUT = "TIMEOUT"
STATUS_SKIP = "SKIP"
STATUS_NOT_RUN = "NOT RUN"
STATUS_COLLECTION_ERROR = "COLLECTION ERROR"
STATUS_INFRA_ERROR = "INFRASTRUCTURE ERROR"
STATUS_INTERRUPTED = "INTERRUPTED"

SUITE_STATUSES: Tuple[str, ...] = (
    STATUS_PASS,
    STATUS_FAIL,
    STATUS_TIMEOUT,
    STATUS_SKIP,
    STATUS_NOT_RUN,
    STATUS_COLLECTION_ERROR,
    STATUS_INFRA_ERROR,
    STATUS_INTERRUPTED,
)

ROLE_CORE = "CORE"
ROLE_VERIFICATION = "VERIFICATION"
ROLE_LEGACY = "LEGACY"

# Классы floor-политики (R1.2 FIX-04; модель — HE_P16_R1_1_PASS_FLOOR_POLICY.md §3)
FLOOR_CLASS_STABLE = "STABLE"                      # floor = точное число passed принятого прогона
FLOOR_CLASS_PLATFORM_VARIABLE = "PLATFORM_VARIABLE"  # floor = минимум passed по платформам
FLOOR_CLASS_LEGACY = "LEGACY"                      # floor = 1; полный skip не может быть PASS

# Платформенно-осведомлённые floors (WRC-R1 WS-A). Ключ карты — значение
# os.name запуска ("nt" — Windows, "posix" — POSIX-системы). Карта допустима
# ТОЛЬКО у floor_class == PLATFORM_VARIABLE и фиксируется по фактическим
# прогонам каждой платформы (процедура §7 политики pass floors). Резолв:
# известный ключ -> значение карты; НЕИЗВЕСТНАЯ платформа -> СТРОГИЙ
# (максимальный) floor карты — PASS на некалиброванной платформе невозможен
# без положительного доказательства (fail-closed).

DEFAULT_JSON_DIRNAME = "samsung_v4_regression_reports"
DEFAULT_SUITE_TIMEOUT_SEC = 900.0
TREE_KILL_GRACE_SEC = 10.0        # SIGTERM -> ограниченное ожидание ИСЧЕЗНОВЕНИЯ ВСЕЙ ГРУППЫ
TREE_KILL_FINAL_SEC = 5.0         # SIGKILL -> ограниченное ожидание группы (R1.2 FIX-02)
TREE_KILL_POLL_SEC = 0.05         # шаг опроса группы и сбора родителя
TREE_KILL_REAP_SEC = 30.0         # сбор остаточного вывода после kill

STDOUT_TAIL_LINES = 60
STDERR_TAIL_LINES = 60

PYTEST_COLLECTION_ERROR_MARKER = "errors collected during collection"

# --------------------------------------------------------------------------- #
# Типизированные ошибки
# --------------------------------------------------------------------------- #


class RegressionError(Exception):
    """Базовая ошибка запускателя."""


class RegressionConfigError(RegressionError):
    """Некорректная конфигурация запуска (не из корня, нет интерпретатора)."""


class RegressionUsageError(RegressionError):
    """Некорректные аргументы командной строки."""


class RegressionReportError(RegressionError):
    """JSON-отчёт не удалось записать (evidence-цепочка нарушена)."""


# --------------------------------------------------------------------------- #
# Явный неизменяемый список regression-наборов
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Suite:
    """Один regression-набор: точная команда и условия запуска.

    min_expected_passed — floor реального числа passed (R1 B3): PASS
    невозможен, если фактически прошло меньше тестов. С R1.2 (FIX-04)
    политику задаёт floor_class (HE_P16_R1_1_PASS_FLOOR_POLICY.md §3/§5):
      * STABLE (21 production-набор): floor = ТОЧНОЕ число passed принятого
        прогона (baseline поставки 9e326b4; платформенных дельт не выявлено,
        кроме учтённого отдельно h7_6_r3 — с WRC-R1 в PLATFORM_VARIABLE).
        Любая потеря passed-теста обнаруживается; рост набора не ограничен;
        контролируемое удаление — только явная перекалибровка (§7):
        тихо потерять тесты невозможно.
      * PLATFORM_VARIABLE: floor = минимум passed по платформам
        (закономерная платформенная дельта). Два режима:
        - scripts_selftest: единый floor (минимум по платформам) без карты;
        - h7_6_r3 (WRC-R1 WS-A): явная карта platform_min_expected_passed
          {os.name -> floor}; фактический floor резолвится по платформе
          запуска (resolve_suite_floor), на каждой платформе floor остаётся
          ТОЧНЫМ числом passed принятого прогона этой платформы; неизвестная
          платформа получает СТРОГИЙ (максимальный) floor карты.
      * LEGACY (candidate_legacy): floor=1; состав легаси нестабилен,
        сохраняется единственный инвариант «полный skip/пустой набор — не PASS».
    timeout_sec — опциональный per-suite override общего --suite-timeout.
    """

    suite_id: str
    target: str          # аргумент pytest (относительно cwd набора)
    cwd: str             # рабочая директория относительно корня репозитория
    role: str            # CORE | VERIFICATION | LEGACY
    purpose: str         # назначение набора
    in_default_regression: bool
    exclude_reason: str  # "" если входит в основной regression
    min_expected_passed: int = 1
    timeout_sec: Optional[float] = None
    floor_class: str = FLOOR_CLASS_STABLE
    # Карта платформенных floors {os.name -> floor} (WRC-R1 WS-A); допустима
    # только с floor_class == PLATFORM_VARIABLE (иначе — конфигурационная
    # ошибка, resolve_suite_floor завершается RegressionConfigError).
    platform_min_expected_passed: Optional[Dict[str, int]] = None


REGISTRY: Tuple[Suite, ...] = (
    # — База H.3 / H.2 --------------------------------------------------------
    Suite(
        "h3_strategy_runtime",
        "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests",
        ".",
        ROLE_CORE,
        "H.3 strategy_runtime: RuntimeInstance/RuntimeState/events/identity/blocks/persistence (strict restore, OD-10)",
        True,
        "",
        min_expected_passed=150,
    ),
    Suite(
        "h2_integrated_verified",
        "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests",
        ".",
        ROLE_CORE,
        "H.2 contract layer: definitions/profiles/passports/selection/validators",
        True,
        "",
        min_expected_passed=159,
    ),
    # — Пакеты ядра -----------------------------------------------------------
    Suite(
        "exit_contracts",
        "exit_contracts/tests",
        ".",
        ROLE_CORE,
        "HE-P16 Stage B/C/D/E контракты: TC-1..TC-4, TC-3 state document, FR-1 носитель (bar_progression), AST-границы",
        True,
        "",
        min_expected_passed=445,
    ),
    Suite(
        "exit_glue",
        "exit_glue/tests",
        ".",
        ROLE_CORE,
        "HE-P16 Stage C/D provisioning glue: PositionContextWiring/HistoricalContextWiring, adversarial A-J",
        True,
        "",
        min_expected_passed=85,
    ),
    Suite(
        "runtime_orchestration",
        "runtime_orchestration/tests",
        ".",
        ROLE_CORE,
        "H.5: SequentialEventLoop, EventDispatcher, RuntimeAssembler, deterministic_stream_merge, ordering",
        True,
        "",
        min_expected_passed=85,
    ),
    Suite(
        "virtual_execution",
        "virtual_execution/tests",
        ".",
        ROLE_CORE,
        "H7.5: ExecutionEngine, ExecutionCompositionRoot, протокол двух журналов, EXECUTION_DISABLED",
        True,
        "",
        min_expected_passed=312,
    ),
    Suite(
        "virtual_position",
        "virtual_position/tests",
        ".",
        ROLE_CORE,
        "H7.3.1 VPM: lifecycle, journal, recovery, reset, watermark (единственный владелец позиции/PnL)",
        True,
        "",
        min_expected_passed=207,
    ),
    Suite(
        "decision_engine",
        "decision_engine/tests",
        ".",
        ROLE_CORE,
        "H.6 Decision Engine / DecisionInputAdapter (state_version_after только из DispatchOutcome)",
        True,
        "",
        min_expected_passed=180,
    ),
    Suite(
        "decision_stream",
        "decision_stream/tests",
        ".",
        ROLE_CORE,
        "H7.0 DecisionStreamReader (в т.ч. ResetNotice)",
        True,
        "",
        min_expected_passed=62,
    ),
    Suite(
        "signal_interpretation",
        "signal_interpretation/tests",
        ".",
        ROLE_CORE,
        "H7.1 SignalInterpreter",
        True,
        "",
        min_expected_passed=53,
    ),
    Suite(
        "risk_gate",
        "risk_gate/tests",
        ".",
        ROLE_CORE,
        "H7.2.5 RiskGate",
        True,
        "",
        min_expected_passed=93,
    ),
    Suite(
        "audit_ledger",
        "audit_ledger/tests",
        ".",
        ROLE_CORE,
        "H7.4 AuditLedger/journal/reconcile (включая AST-тест точного состава пакета test_G6)",
        True,
        "",
        min_expected_passed=145,
    ),
    Suite(
        "execution_audit_glue",
        "execution_audit_glue/tests",
        ".",
        ROLE_CORE,
        "H7.4 glue: ExecutionAuditCoordinator, watermark после RECONCILED",
        True,
        "",
        min_expected_passed=54,
    ),
    Suite(
        "historical_engine",
        "historical_engine/tests",
        ".",
        ROLE_CORE,
        "HE-1..HE-4 + Stage F1/F1-Corrections: драйвер, virtual_integration, сертификация, контур носителя, restore, корреляция, payload parity, non-BAR witness",
        True,
        "",
        min_expected_passed=766,
    ),
    # — Verification ----------------------------------------------------------
    Suite(
        "h7_5_gate2_pre",
        "verification/h7_5_gate2_pre/tests",
        ".",
        ROLE_VERIFICATION,
        "H7.5 gate2 pre-verification (TOBL-эквивалентность исполнения)",
        True,
        "",
        min_expected_passed=89,
    ),
    Suite(
        "h7_6_r2",
        "verification/h7_6_r2",
        ".",
        ROLE_VERIFICATION,
        "H7.6 durable_persistence round 2 (fault injection, write-once, NTFS)",
        True,
        "",
        min_expected_passed=108,
    ),
    Suite(
        "h7_6_r3",
        "verification/h7_6_r3",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 3",
        True,
        "",
        min_expected_passed=257,
        floor_class=FLOOR_CLASS_PLATFORM_VARIABLE,
        # WRC-R1 WS-A: перекалибровка по §7 политики pass floors — первый
        # реальный Windows-прогон (py -3.11 scripts/run_regression.py,
        # отчёт regression_report_20261215T191638Z_pid11284.json) и
        # пользовательский целевой прогон py -3.11 -m pytest -q -rs
        # verification/h7_6_r3 показали ЗАКОНОМЕРНУЮ платформенную дельту:
        #   POSIX (Linux, подтверждено прогоном): 259 passed + 11 skipped
        #     (2× WINDOWS_ONLY test_harness_isolation + 9× REAL_WINDOWS_ONLY
        #     test_initialization/test_reparse_boundary);
        #   Windows (подтверждено прогоном владельца): 257 passed + 13 skipped
        #     (2× POSIX_ONLY test_harness_isolation + 11× POSIX_REAL_SYMLINK_ONLY
        #     TestRealSymlinkRejectionPosix/TestRaceSubstitutionDeterministic);
        # итого 270 собранных тестов на ОБЕИХ платформах; ни один тест не
        # удалялся и не ослаблялся. Карта фиксирует floor каждой платформы
        # как точное число passed её принятого прогона (максимальная
        # чувствительность к потере тестов на каждой платформе); неизвестная
        # платформа получает строгий floor 259 (fail-closed). floor STABLE=259
        # от эпохи Linux-калибровки R1.1/R1.2 на Windows объявлял FAIL без
        # единого провалившегося теста — ложный отказ runner'а.
        platform_min_expected_passed={"nt": 257, "posix": 259},
    ),
    Suite(
        "h7_6_r4",
        "verification/h7_6_r4",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 4 (segment/metadata store, chains, coordinator cycle)",
        True,
        "",
        min_expected_passed=218,
    ),
    Suite(
        "h7_6_r5",
        "verification/h7_6_r5",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 5",
        True,
        "",
        min_expected_passed=126,
        floor_class=FLOOR_CLASS_PLATFORM_VARIABLE,
        platform_min_expected_passed={"nt": 126, "posix": 128},
    ),
    Suite(
        "h7_6_r6",
        "verification/h7_6_r6",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 6",
        True,
        "",
        min_expected_passed=106,
    ),
    Suite(
        "h7_6_r7",
        "verification/h7_6_r7",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 7",
        True,
        "",
        min_expected_passed=82,
    ),
    Suite(
        "h7_6_r8",
        "verification/h7_6_r8",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 8 (медленный набор: ~20-55с)",
        True,
        "",
        min_expected_passed=39,
    ),
    # — Инфраструктура --------------------------------------------------------
    Suite(
        "scripts_selftest",
        "scripts/tests",
        ".",
        ROLE_VERIFICATION,
        "Самотесты regression runner'а (scripts/tests/test_run_regression.py): CLI, статусы, таймаут, drift, JSON, реальные subprocess-интеграционные тесты. Закрывает D-T0-4 (самотест не был частью regression).",
        True,
        "",
        min_expected_passed=119,
        floor_class=FLOOR_CLASS_PLATFORM_VARIABLE,  # калибровка R1.2 FIX-04 (PLATFORM_VARIABLE): floor = минимум passed
        # по платформам = Linux-счётчик калибровочного прогона R1.2: 119 passed + 7 skipped
        # (все skipped Windows-only; см. HE_P16_R1_1_PASS_FLOOR_POLICY.md §6-§7 — процедура перекалибровки).
        # R1.3: счётчик Linux самотестов вырос до 143 passed + 24 skipped (блоки C5/C6/C7 +
        # 19 Windows-only W-тестов); floor=119 сохранён БЕЗ изменения (задание R1.3 §8) —
        # floor является минимумом и рост набора не ограничивает; перекалибровка — решение владельца (§7 политики).
    ),
    # — Legacy ----------------------------------------------------------------
    Suite(
        "candidate_legacy",
        "tests",
        "candidate",
        ROLE_LEGACY,
        "LEGACY-стек candidate: брокерский SDK/telegram/pandas (выполняется ТОЛЬКО из cwd=candidate; "
        "из корня — pre-existing collection error: conftest.py импортирует модуль main). "
        "Известные environmental отказы: 9 failed (pandas_ta_classic-заглушка без реального API) "
        "на 549 passed + 35 skipped — пре-существующее состояние, задокументированное в F0 §4.6 и F1-логе. "
        "НЕ является частью production regression и НЕ считается зелёным набором.",
        False,
        "LEGACY: отдельный легаси-стек (брокерский SDK), известные environmental отказы, "
        "требует отдельного cwd; в production regression не входит и зелёным не объявляется "
        "(см. HE_P16_STAGE_F1_REGRESSION_LOG.txt, раздел candidate)",
        min_expected_passed=1,
        floor_class=FLOOR_CLASS_LEGACY,
    ),
)

def resolve_suite_floor(suite: "Suite", platform_name: Optional[str] = None) -> Tuple[int, str]:
    """Резолв фактического pass-floor набора для платформы (WRC-R1 WS-A).

    Возвращает (floor, floor_platform), где floor_platform — ключ платформы
    (значение os.name запуска), по которому резолвился floor. Правила:
      * STABLE / LEGACY: floor = min_expected_passed на ЛЮБОЙ платформе;
        карта platform_min_expected_passed у таких классов запрещена
        (RegressionConfigError — конфигурационная ошибка реестра);
      * PLATFORM_VARIABLE без карты: floor = min_expected_passed
        (единый минимум по платформам — режим scripts_selftest, поведение
        R1.2 сохранено без изменений);
      * PLATFORM_VARIABLE с картой {os.name -> floor}: известный ключ —
        значение карты (floor платформы = точное число passed её принятого
        прогона); НЕИЗВЕСТНАЯ платформа — СТРОГИЙ (максимальный) floor карты
        (fail-closed: некалиброванная платформа не может получить PASS при
        passed ниже максимума; поддержка новой платформы — явная
        калибровка §7 политики, а не тихое ослабление).

    platform_name — явный ключ платформы для тестов/диагностики; None
    означает фактическую платформу запуска (os.name).
    """
    key = os.name if platform_name is None else platform_name
    if suite.floor_class != FLOOR_CLASS_PLATFORM_VARIABLE:
        if suite.platform_min_expected_passed is not None:
            raise RegressionConfigError(
                "набор %s: platform_min_expected_passed допустим только с "
                "floor_class=PLATFORM_VARIABLE (фактический класс: %s)"
                % (suite.suite_id, suite.floor_class)
            )
        return suite.min_expected_passed, key
    if not suite.platform_min_expected_passed:
        return suite.min_expected_passed, key
    floor = suite.platform_min_expected_passed.get(key)
    if floor is None:
        # Неизвестная платформа: строгий (максимальный) floor карты.
        return max(suite.platform_min_expected_passed.values()), key
    return floor, key


ROOT_MARKERS: Tuple[str, ...] = (
    "HE_P16_STAGE_F0_DECISION_REGISTER.md",
    "historical_engine",
    "exit_contracts",
    "exit_glue",
    "virtual_execution",
)

PYTEST_BASE_ARGS: Tuple[str, ...] = ("-m", "pytest", "-q", "-p", "no:cacheprovider")

# --------------------------------------------------------------------------- #
# Registry drift: правила discovery и явные исключения (R1 B4)
# --------------------------------------------------------------------------- #

# Каталоги, которые НИКОГДА не обходятся (ни как кандидаты, ни вглубь).
DRIFT_PRUNED_DIR_NAMES: Tuple[str, ...] = (
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".venv",
    "venv",
    "node_modules",
    ".idea",
    ".vscode",
)

# Поддеревья, целиком исключённые из discovery (только чтение/документация).
DRIFT_PRUNED_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("reviev-inbox-f1-c03", "inbox-копии уже интегрированных поставок C03/C03R1 (T-0 §1.3); дублируют корневые наборы"),
)

# Каталоги-кандидаты, снятые с учёта ЯВНО и поимённо (сами, не поддеревья).
DRIFT_NAMED_EXCLUSIONS: Tuple[Tuple[str, str], ...] = (
    (
        "candidate",
        "корневые test_*.py легаси-стека candidate (часть candidate_legacy, T-0 §1.3); "
        "сам candidate/tests зарегистрирован; из корня не запускается (conftest main)",
    ),
)

TEST_FILE_PATTERNS: Tuple[str, ...] = ("test_*.py", "*_test.py")
# Оба дефолтных шаблона python_files pytest (R1.2 FIX-01): pytest без конфига
# собирает файлы, соответствующие ЛЮБОЙ из масок. Проект не переопределяет
# python_files (pytest.ini/pyproject.toml/setup.cfg/tox.ini отсутствуют),
# поэтому discovery runner'а обязан видеть те же файлы, что и pytest.
# Семантика fnmatch совпадает с семантикой python_files: "*" допускает
# пустую часть ("_test.py" соответствует "*_test.py", как и у pytest).


def is_test_filename(name: str) -> bool:
    """True, если имя файла соответствует одному из дефолтных шаблонов
    python_files pytest (test_*.py или *_test.py; семантика fnmatch).
    Используется discover_test_roots(); центральная точка изменения
    правил discovery (R1.2 FIX-01)."""
    return any(fnmatch.fnmatch(name, pattern) for pattern in TEST_FILE_PATTERNS)

# --------------------------------------------------------------------------- #
# Планирование
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class PlannedSuite:
    """Конкретная команда для одного набора (argv — авторитетная форма)."""

    suite: Suite
    argv: Tuple[str, ...]
    command_display: str          # Windows-совместимое представление (subprocess.list2cmdline)
    cwd_abs: Path
    target_abs: Path
    target_exists: bool


@dataclass
class SuiteResult:
    suite_id: str
    status: str                    # PASS | FAIL | TIMEOUT | SKIP | NOT RUN | COLLECTION ERROR | INFRASTRUCTURE ERROR | INTERRUPTED
    exit_code: Optional[int]
    duration_sec: Optional[float]
    command_argv: Tuple[str, ...]
    command_display: str
    cwd: str
    parsed_counts: Dict[str, Optional[int]] = field(default_factory=dict)
    summary_line: str = ""
    reason: str = ""
    stdout_tail: str = ""
    stderr_tail: str = ""
    min_expected_passed: int = 1
    timeout_sec: Optional[float] = None
    min_pass_violation: bool = False
    floor_platform: str = ""       # ключ платформы (os.name), по которому резолвился floor (WRC-R1 WS-A)


@dataclass
class RunReport:
    schema_version: int
    started_utc: str
    finished_utc: str
    python_executable: str
    python_version: str
    interpreter_note: str
    repo_root: str
    git_head: Optional[str]
    argv: Tuple[str, ...]
    include_legacy: bool
    suite_timeout_sec: float
    json_out: Optional[str]
    environment_notes: List[str]
    plan: List[Dict[str, Any]]
    results: List[SuiteResult]
    summary: Dict[str, Any]

    def to_json_dict(self) -> Dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "run": {
                "started_utc": self.started_utc,
                "finished_utc": self.finished_utc,
                "python_executable": self.python_executable,
                "python_version": self.python_version,
                "interpreter_note": self.interpreter_note,
                "repo_root": self.repo_root,
                "git_head": self.git_head,
                "runner_argv": list(self.argv),
                "include_legacy": self.include_legacy,
                "suite_timeout_sec": self.suite_timeout_sec,
                "json_out": self.json_out,
                "environment_notes": list(self.environment_notes),
            },
            "plan": self.plan,
            "results": [
                {
                    "suite_id": r.suite_id,
                    "status": r.status,
                    "exit_code": r.exit_code,
                    "duration_sec": r.duration_sec,
                    "command_argv": list(r.command_argv),
                    "command_display": r.command_display,
                    "cwd": r.cwd,
                    "parsed_counts": dict(r.parsed_counts),
                    "summary_line": r.summary_line,
                    "reason": r.reason,
                    "stdout_tail": r.stdout_tail,
                    "stderr_tail": r.stderr_tail,
                    "min_expected_passed": r.min_expected_passed,
                    "timeout_sec": r.timeout_sec,
                    "min_pass_violation": r.min_pass_violation,
                    "floor_platform": r.floor_platform,
                }
                for r in self.results
            ],
            "summary": self.summary,
        }


def detect_repo_root(script_path: Optional[Path] = None) -> Path:
    """Корень репозитория = родитель каталога scripts/; проверка маркеров и cwd."""
    resolved = Path(script_path).resolve() if script_path is not None else Path(__file__).resolve()
    root = resolved.parent.parent
    missing = [m for m in ROOT_MARKERS if not (root / m).exists()]
    if missing:
        raise RegressionConfigError(
            "run_regression.py должен находиться в scripts/ корня репозитория "
            "Samsung-V4-CORE; не найдены маркеры корня: %s (root=%s)" % (", ".join(missing), root)
        )
    cwd = Path.cwd().resolve()
    if cwd != root:
        raise RegressionConfigError(
            "Запуск разрешён только из корня репозитория.\n"
            "  ожидаемый cwd: %s\n  фактический cwd: %s\n"
            "Команда: py -3.11 scripts/run_regression.py  (из корня репозитория)" % (root, cwd)
        )
    return root


def select_suites(include_legacy: bool) -> Tuple[List[Suite], List[Suite]]:
    """Разделение реестра на выбранные и явно пропущенные (SKIP)."""
    selected: List[Suite] = []
    skipped: List[Suite] = []
    for suite in REGISTRY:
        if suite.in_default_regression:
            selected.append(suite)
        elif include_legacy:
            selected.append(suite)
        else:
            skipped.append(suite)
    return selected, skipped


def build_command_display(argv: Sequence[str]) -> str:
    """Отображаемая форма команды (кавычки по правилам Windows CRT)."""
    return subprocess.list2cmdline(list(argv))


def build_plan(root: Path, suites: Sequence[Suite], python_executable: str) -> List[PlannedSuite]:
    """Формирование точных команд; существование цели проверяется сразу (диагностика)."""
    if not python_executable:
        raise RegressionConfigError("Путь к интерпретатору Python пуст (sys.executable не определён).")
    planned: List[PlannedSuite] = []
    for suite in suites:
        cwd_abs = (root / suite.cwd).resolve()
        target_abs = (root / suite.cwd / suite.target).resolve()
        argv = (python_executable,) + PYTEST_BASE_ARGS + (suite.target,)
        planned.append(
            PlannedSuite(
                suite=suite,
                argv=argv,
                command_display=build_command_display(argv),
                cwd_abs=cwd_abs,
                target_abs=target_abs,
                target_exists=target_abs.exists(),
            )
        )
    return planned


# --------------------------------------------------------------------------- #
# Разбор вывода pytest (best-effort; классификация по exit code + floor-гейт)
# --------------------------------------------------------------------------- #

_COUNT_PATTERNS: Tuple[Tuple[str, str], ...] = (
    ("passed", r"(\d+) passed"),
    ("failed", r"(\d+) failed"),
    ("skipped", r"(\d+) skipped"),
    ("errors", r"(\d+) error"),
    ("warnings", r"(\d+) warning"),
    ("deselected", r"(\d+) deselected"),
)


def parse_pytest_summary(stdout: str) -> Tuple[Dict[str, Optional[int]], str]:
    """Извлечение счётчиков из последней содержательной строки вывода pytest."""
    counts: Dict[str, Optional[int]] = {key: None for key, _ in _COUNT_PATTERNS}
    meaningful = ""
    for line in reversed(stdout.splitlines()):
        stripped = line.strip()
        if not stripped:
            continue
        meaningful = stripped
        break
    if meaningful:
        for key, pattern in _COUNT_PATTERNS:
            m = re.search(pattern, meaningful)
            if m:
                counts[key] = int(m.group(1))
    return counts, meaningful


def _tail(text: str, max_lines: int) -> str:
    lines = text.splitlines()
    return "\n".join(lines[-max_lines:])


def classify_suite_exit(
    returncode: Optional[int],
    parsed_counts: Dict[str, Optional[int]],
    min_expected_passed: int,
    stdout: str,
) -> Tuple[str, str, bool]:
    """Однозначная классификация исхода набора (R1 B2/B3/B6).

    Возвращает (status, reason, min_pass_violation).

    Контракт:
      * TIMEOUT (returncode is None) — зависший набор, завершённый runner'ом;
      * pytest exit 5 -> COLLECTION ERROR (нет собранных тестов);
      * pytest exit 2 -> INTERRUPTED, НО если stdout содержит маркер
        «errors collected during collection» -> COLLECTION ERROR
        (pytest использует код 2 в обоих случаях; различаем по выводу);
      * pytest exit 3/4, отрицательный код (сигнал ОС), неизвестный
        положительный код -> INFRASTRUCTURE ERROR;
      * pytest exit 1 -> FAIL;
      * pytest exit 0 -> PASS только при: passed распознан, passed >= 1,
        passed >= min_expected_passed. Иначе FAIL (fail-closed):
          - passed == 0: полный skip или пустой набор — PASS невозможен;
          - passed не распознан (некорректный/отсутствующий summary) —
            PASS невозможен: нет положительного доказательства;
          - passed < floor: внутри-наборная потеря тестов.
    """
    if returncode is None:
        return STATUS_TIMEOUT, "suite timeout: превышен лимит времени, процесс завершён runner'ом", False
    if returncode == 5:
        return STATUS_COLLECTION_ERROR, "pytest exit 5: no tests collected (пустой набор)", False
    if returncode == 2:
        if PYTEST_COLLECTION_ERROR_MARKER in stdout:
            return (
                STATUS_COLLECTION_ERROR,
                "pytest exit 2: collection errors (%s)" % PYTEST_COLLECTION_ERROR_MARKER,
                False,
            )
        return STATUS_INTERRUPTED, "pytest exit 2: выполнение набора прервано", False
    if returncode in (3, 4):
        return (
            STATUS_INFRA_ERROR,
            "pytest exit %d: внутренняя/usage-ошибка pytest (не результат тестов)" % returncode,
            False,
        )
    if returncode < 0:
        return STATUS_INFRA_ERROR, "процесс завершён сигналом ОС (%d)" % returncode, False
    if returncode > 5:
        return STATUS_INFRA_ERROR, "неизвестный exit code pytest (%d)" % returncode, False
    if returncode == 1:
        return STATUS_FAIL, "pytest exit code 1", False
    # returncode == 0 — гейт минимального прохода
    passed = parsed_counts.get("passed")
    if passed is None:
        skipped = parsed_counts.get("skipped")
        if skipped is not None and skipped > 0:
            return (
                STATUS_FAIL,
                "exit 0 при passed=0: ВСЕ тесты набора skipped (summary частично распознан) — PASS невозможен (R1 B3)",
                True,
            )
        return (
            STATUS_FAIL,
            "exit 0, но pytest summary не распознан — невозможно подтвердить минимальный проход (fail-closed)",
            False,
        )
    if passed == 0:
        skipped = parsed_counts.get("skipped")
        if skipped is not None and skipped > 0:
            reason = "exit 0 при passed=0: ВСЕ тесты набора skipped — PASS невозможен (R1 B3)"
        else:
            reason = "exit 0 при passed=0: ни одного пройденного теста (пустой/скипнутый набор) — PASS невозможен (R1 B3)"
        return STATUS_FAIL, reason, True
    if passed < min_expected_passed:
        return (
            STATUS_FAIL,
            "exit 0, но passed=%d ниже min_expected_passed=%d (внутри-наборная потеря тестов, R1 B3)" % (
                passed,
                min_expected_passed,
            ),
            True,
        )
    return STATUS_PASS, "", False


# --------------------------------------------------------------------------- #
# Исполнение: реальный subprocess, timeout, дерево процессов
# --------------------------------------------------------------------------- #

ExecFn = Callable[[PlannedSuite, Dict[str, str], Optional[float]], Tuple[Optional[int], str, str, float]]


# --------------------------------------------------------------------------- #
# Windows WinAPI adapter (R1.3 FIX-01): ЕДИНСТВЕННОЕ место объявлений kernel32
# --------------------------------------------------------------------------- #

_IS_WINDOWS = os.name == "nt"

# ctypes — stdlib; типы и структуры платформенно-независимы (wintypes
# импортируется и на POSIX — используется только таблицей объявлений и тестами).
import ctypes  # noqa: E402
import ctypes.wintypes as _wt  # noqa: E402

_WINAPI_ERROR_EXCEPTION = -1   # отказ уровня ctypes: API не был выполнен
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value  # беззнаковая форма INVALID_HANDLE_VALUE

_TASKKILL_ARGV_BASE: Tuple[str, ...] = ("taskkill", "/F", "/T")  # R1.3 FIX-03; точка подмены в тестах запуска
_TASKKILL_TIMEOUT_SEC = 30.0

_JOB_TERMINATE_EXIT_CODE = 1
_JOB_INFOCLASS_EXTENDED_LIMIT = 9     # JobObjectExtendedLimitInformation
_JOB_INFOCLASS_BASIC_ACCOUNTING = 1   # JobObjectBasicAccountingInformation
_JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_STILL_ACTIVE_EXIT_CODE = 259
_TH32CS_SNAPPROCESS = 0x00000002
_TH32CS_SNAPTHREAD = 0x00000004       # R1.4: снимок потоков (первичный поток suspended-процесса)
_THREAD_SUSPEND_RESUME = 0x0002       # THREAD_SUSPEND_RESUME (OpenThread/ResumeThread)
_EXPECTED_SUSPEND_COUNT = 1           # свежий CREATE_SUSPENDED-процесс: счётчик приостановок первичного потока

# R1.4 fail-closed: код возврата exec_fn для набора, НЕ запущенного из-за отказа
# инфраструктуры контроля (job/thread/spawn). Существующий путь классификации
# classify_suite_exit: код > 5 -> INFRASTRUCTURE ERROR. Схема и exit-коды runner'а
# НЕ изменяются (это код "дочернего процесса", который runner не запускал).
_INFRA_FAIL_EXIT_CODE = 6

# Lifecycle-стадии процесса набора (R1.4, задание §4.2; имена фиксированы).
_LC_NOT_ATTEMPTED = "NOT_ATTEMPTED"
_LC_ADAPTER_UNAVAILABLE = "ADAPTER_UNAVAILABLE"
_LC_JOB_CREATED = "JOB_CREATED"
_LC_PROCESS_CREATED_SUSPENDED = "PROCESS_CREATED_SUSPENDED"
_LC_JOB_ASSIGNED = "JOB_ASSIGNED"
_LC_PROCESS_RESUMED = "PROCESS_RESUMED"
_LC_TERMINATION_REQUESTED = "TERMINATION_REQUESTED"
_LC_TERMINATION_CONFIRMED = "TERMINATION_CONFIRMED"
_LC_TERMINATION_UNCONFIRMED = "TERMINATION_UNCONFIRMED"
_LC_JOB_CLOSED = "JOB_CLOSED"
_LC_CLEANUP_FAILED = "CLEANUP_FAILED"

# CREATE_SUSPENDED вычисляется ОДИН раз по ФАКТИЧЕСКОЙ платформе (не по
# monkeypatch-флагу тестов): на POSIX значение 0 (Popen отвергает ненулевые
# creationflags), на Windows — приостановленный старт первичного потока.
_WIN_SPAWN_CREATIONFLAGS = getattr(subprocess, "CREATE_SUSPENDED", 0x00000004) if os.name == "nt" else 0


def _winapi_get_last_error() -> int:
    """GetLastError последнего ctypes-вызова (DLL открыта с use_last_error=True).

    Ограничение платформы: ctypes.get_last_error существует ТОЛЬКО на Windows
    (импортируется в ctypes под условием _os.name == "nt"), поэтому на POSIX
    hook возвращает 0 и подменяется в контролируемых тестах адаптера. Код
    снимается НЕМЕДЛЕННО после API-вызова (до любых промежуточных вызовов).
    """
    if _IS_WINDOWS:
        return ctypes.get_last_error()
    return 0


def _winapi_format_error(code: int) -> str:
    """Читаемое сообщение для кода WinAPI-ошибки (nt: ctypes.FormatError).

    Никогда не бросает исключений; отрицательный код (отказ уровня ctypes)
    форматируется явной меткой.
    """
    formatter = getattr(ctypes, "FormatError", None)
    if formatter is not None and code >= 0:
        try:
            message = formatter(code)
            if message:
                return "%d (%s)" % (code, message)
        except Exception:
            pass
    return "%d" % code if code >= 0 else "ctypes-level failure"


class _IO_COUNTERS(ctypes.Structure):
    """IO_COUNTERS (WinAPI): счётчики ввода-вывода задания."""

    _fields_ = [
        ("ReadOperationCount", ctypes.c_ulonglong),
        ("WriteOperationCount", ctypes.c_ulonglong),
        ("OtherOperationCount", ctypes.c_ulonglong),
        ("ReadTransferCount", ctypes.c_ulonglong),
        ("WriteTransferCount", ctypes.c_ulonglong),
        ("OtherTransferCount", ctypes.c_ulonglong),
    ]


class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    """JOBOBJECT_BASIC_LIMIT_INFORMATION (WinAPI)."""

    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", _wt.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", _wt.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", _wt.DWORD),
        ("UILimit", _wt.DWORD),
    ]


class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    """JOBOBJECT_EXTENDED_LIMIT_INFORMATION (WinAPI)."""

    _fields_ = [
        ("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION),
        ("IoInfo", _IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class _JOBOBJECT_BASIC_ACCOUNTING_INFORMATION(ctypes.Structure):
    """JOBOBJECT_BASIC_ACCOUNTING_INFORMATION (WinAPI): источник ActiveProcesses."""

    _fields_ = [
        ("TotalUserTime", ctypes.c_longlong),
        ("TotalKernelTime", ctypes.c_longlong),
        ("ThisPeriodTotalUserTime", ctypes.c_longlong),
        ("ThisPeriodTotalKernelTime", ctypes.c_longlong),
        ("TotalPageFaultCount", _wt.DWORD),
        ("TotalProcesses", _wt.DWORD),
        ("ActiveProcesses", _wt.DWORD),
        ("TotalTerminatedProcesses", _wt.DWORD),
    ]


class _PROCESSENTRY32W(ctypes.Structure):
    """PROCESSENTRY32W (WinAPI): запись снимка процессов Toolhelp32."""

    _fields_ = [
        ("dwSize", _wt.DWORD),
        ("cntUsage", _wt.DWORD),
        ("th32ProcessID", _wt.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),  # ULONG_PTR (pointer-sized)
        ("th32ModuleID", _wt.DWORD),
        ("cntThreads", _wt.DWORD),
        ("th32ParentProcessID", _wt.DWORD),
        ("pcPriClassBase", ctypes.c_long),       # LONG
        ("dwFlags", _wt.DWORD),
        ("szExeFile", _wt.WCHAR * 260),
    ]


class _THREADENTRY32W(ctypes.Structure):
    """THREADENTRY32W (WinAPI): запись снимка потоков Toolhelp32 (R1.4).

    Используется для извлечения ИДЕНТИФИКАТОРА первичного потока
    suspended-процесса: у процесса, созданного с CREATE_SUSPENDED, до
    ResumeThread существует РОВНО ОДИН поток (первичный), поэтому фильтр
    th32OwnerProcessID == pid даёт однозначное соответствие.
    """

    _fields_ = [
        ("dwSize", _wt.DWORD),
        ("cntUsage", _wt.DWORD),
        ("th32ThreadID", _wt.DWORD),
        ("th32OwnerProcessID", _wt.DWORD),
        ("tpBasePri", _wt.LONG),
        ("tpDeltaPri", _wt.LONG),
        ("dwFlags", _wt.DWORD),
    ]


# Единая таблица прототипов kernel32 (R1.3 FIX-01): имя -> (argtypes, restype).
# HANDLE — wintypes.HANDLE (c_void_p, pointer-sized): усечение на x64 исключено.
_KERNEL32_PROTOTYPES: Dict[str, Tuple[Tuple[Any, ...], Any]] = {
    "CreateJobObjectW": (
        (_wt.LPVOID, _wt.LPWSTR), _wt.HANDLE,
    ),
    "SetInformationJobObject": (
        (_wt.HANDLE, _wt.DWORD, _wt.LPVOID, _wt.DWORD), _wt.BOOL,
    ),
    "AssignProcessToJobObject": (
        (_wt.HANDLE, _wt.HANDLE), _wt.BOOL,
    ),
    "TerminateJobObject": (
        (_wt.HANDLE, _wt.UINT), _wt.BOOL,
    ),
    "QueryInformationJobObject": (
        (_wt.HANDLE, _wt.DWORD, _wt.LPVOID, _wt.DWORD, _wt.LPDWORD), _wt.BOOL,
    ),
    "CloseHandle": (
        (_wt.HANDLE,), _wt.BOOL,
    ),
    "OpenProcess": (
        (_wt.DWORD, _wt.BOOL, _wt.DWORD), _wt.HANDLE,
    ),
    "GetExitCodeProcess": (
        (_wt.HANDLE, ctypes.POINTER(_wt.DWORD)), _wt.BOOL,
    ),
    "CreateToolhelp32Snapshot": (
        (_wt.DWORD, _wt.DWORD), _wt.HANDLE,
    ),
    "Process32FirstW": (
        (_wt.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)), _wt.BOOL,
    ),
    "Process32NextW": (
        (_wt.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)), _wt.BOOL,
    ),
    # R1.4: извлечение и возобновление первичного потока suspended-процесса
    "OpenThread": (
        (_wt.DWORD, _wt.BOOL, _wt.DWORD), _wt.HANDLE,
    ),
    "ResumeThread": (
        (_wt.HANDLE,), _wt.DWORD,
    ),
    "Thread32First": (
        (_wt.HANDLE, ctypes.POINTER(_THREADENTRY32W)), _wt.BOOL,
    ),
    "Thread32Next": (
        (_wt.HANDLE, ctypes.POINTER(_THREADENTRY32W)), _wt.BOOL,
    ),
}


class _Kernel32Adapter:
    """Единый адаптер kernel32 (R1.3 FIX-01).

    Инварианты:
      * argtypes/restype применяются РОВНО ОДИН раз при создании (DLL не
        переоткрывается; повторных объявлений в коде нет);
      * HANDLE — pointer-sized (wintypes.HANDLE == c_void_p): корректно на
        32- и 64-битной Windows;
      * обёртки НЕ бросают исключений от самого API: возвращают
        (результат, код_ошибки); код _WINAPI_ERROR_EXCEPTION означает отказ
        уровня ctypes (API не выполнен) — он никогда не маскируется;
      * GetLastError снимается немедленно после вызова (_winapi_get_last_error).
    """

    def __init__(self, lib: Any = None) -> None:
        self._lib = ctypes.WinDLL("kernel32", use_last_error=True) if lib is None else lib
        self.declared: Dict[str, Tuple[Tuple[Any, ...], Any]] = {}
        for name, (argtypes, restype) in _KERNEL32_PROTOTYPES.items():
            fn = getattr(self._lib, name)
            fn.argtypes = list(argtypes)
            fn.restype = restype
            self.declared[name] = (tuple(argtypes), restype)

    # -- Job Object -----------------------------------------------------------

    def create_job(self) -> Tuple[int, int]:
        """CreateJobObjectW(NULL, NULL). Возвращает (handle|0, GetLastError).

        NULL (0) — отказ создания; INVALID_HANDLE_VALUE не возвращается этим
        API (правило зафиксировано в HE_P16_R1_3_WINDOWS_API_AUDIT.md §2).
        """
        try:
            hjob = self._lib.CreateJobObjectW(None, None)
        except Exception:
            return 0, _WINAPI_ERROR_EXCEPTION
        return (int(hjob) if hjob else 0), _winapi_get_last_error()

    def set_job_limits(self, hjob: int) -> Tuple[bool, int]:
        """SetInformationJobObject: JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE через
        JOBOBJECT_EXTENDED_LIMIT_INFORMATION."""
        info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        try:
            ok = self._lib.SetInformationJobObject(
                hjob, _JOB_INFOCLASS_EXTENDED_LIMIT,
                ctypes.byref(info), ctypes.sizeof(info),
            )
        except Exception:
            return False, _WINAPI_ERROR_EXCEPTION
        return bool(ok), _winapi_get_last_error()

    def assign_process(self, hjob: int, hprocess: int) -> Tuple[bool, int]:
        """AssignProcessToJobObject (hprocess заимствуется у Popen: владелец —
        subprocess.Popen, runner не дублирует и не закрывает его)."""
        try:
            ok = self._lib.AssignProcessToJobObject(hjob, hprocess)
        except Exception:
            return False, _WINAPI_ERROR_EXCEPTION
        return bool(ok), _winapi_get_last_error()

    def terminate_job(self, hjob: int, exit_code: int = _JOB_TERMINATE_EXIT_CODE) -> Tuple[bool, int]:
        """TerminateJobObject: ИНИЦИАЦИЯ завершения всех членов задания.

        TRUE не является подтверждением смерти членов — подтверждение
        выполняется опросом QueryInformationJobObject (см. _windows_kill_tree).
        """
        try:
            ok = self._lib.TerminateJobObject(hjob, exit_code)
        except Exception:
            return False, _WINAPI_ERROR_EXCEPTION
        return bool(ok), _winapi_get_last_error()

    def query_job_accounting(self, hjob: int) -> Tuple[bool, Optional[int], int]:
        """QueryInformationJobObject(BasicAccountingInformation).

        Возвращает (ok, ActiveProcesses|None, GetLastError): None — механизм
        недоступен (использовать как доказательство смерти нельзя).
        """
        info = _JOBOBJECT_BASIC_ACCOUNTING_INFORMATION()
        try:
            ok = self._lib.QueryInformationJobObject(
                hjob, _JOB_INFOCLASS_BASIC_ACCOUNTING,
                ctypes.byref(info), ctypes.sizeof(info), None,
            )
        except Exception:
            return False, None, _WINAPI_ERROR_EXCEPTION
        if not ok:
            return False, None, _winapi_get_last_error()
        return True, int(info.ActiveProcesses), 0

    # -- HANDLE / процессы ----------------------------------------------------

    def close_handle(self, handle: int) -> Tuple[bool, int]:
        """CloseHandle: (ok, GetLastError). Отказ НЕ глотается — контракт
        вызывающего кода обязан зафиксировать его в диагностике (FIX-05)."""
        try:
            ok = self._lib.CloseHandle(handle)
        except Exception:
            return False, _WINAPI_ERROR_EXCEPTION
        return bool(ok), _winapi_get_last_error()

    def open_process(self, pid: int) -> Tuple[int, int]:
        """OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION): (handle|0, GetLastError).

        NULL + ERROR_ACCESS_DENIED (5) — существование процесса не опровергнуто
        (защищённый процесс): консервативная трактовка в _windows_probe_alive.
        """
        try:
            handle = self._lib.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        except Exception:
            return 0, _WINAPI_ERROR_EXCEPTION
        return (int(handle) if handle else 0), _winapi_get_last_error()

    def get_exit_code(self, handle: int) -> Tuple[bool, int, int]:
        """GetExitCodeProcess: (ok, код_выхода, GetLastError)."""
        code = _wt.DWORD(0)
        try:
            ok = self._lib.GetExitCodeProcess(handle, ctypes.byref(code))
        except Exception:
            return False, 0, _WINAPI_ERROR_EXCEPTION
        if not ok:
            return False, 0, _winapi_get_last_error()
        return True, int(code.value), 0

    def create_snapshot(self, flags: int = _TH32CS_SNAPPROCESS, pid: int = 0) -> Tuple[int, int]:
        """CreateToolhelp32Snapshot: (handle, GetLastError).

        Возвращает INVALID_HANDLE_VALUE (_INVALID_HANDLE_VALUE) при отказе —
        правило этого API (в отличие от CreateJobObjectW, возвращающего NULL).
        """
        try:
            handle = self._lib.CreateToolhelp32Snapshot(flags, pid)
        except Exception:
            return _INVALID_HANDLE_VALUE, _WINAPI_ERROR_EXCEPTION
        if handle is None:
            return 0, _winapi_get_last_error()
        return int(handle), _winapi_get_last_error()

    def process32_first(self, snapshot: int, entry: _PROCESSENTRY32W) -> Tuple[bool, int]:
        """Process32FirstW(snapshot, entry)."""
        try:
            ok = self._lib.Process32FirstW(snapshot, ctypes.byref(entry))
        except Exception:
            return False, _WINAPI_ERROR_EXCEPTION
        return bool(ok), _winapi_get_last_error()

    def process32_next(self, snapshot: int, entry: _PROCESSENTRY32W) -> Tuple[bool, int]:
        """Process32NextW(snapshot, entry). FALSE + ERROR_NO_MORE_FILES —
        нормальное окончание перечисления."""
        try:
            ok = self._lib.Process32NextW(snapshot, ctypes.byref(entry))
        except Exception:
            return False, _WINAPI_ERROR_EXCEPTION
        return bool(ok), _winapi_get_last_error()

    # -- Первичный поток suspended-процесса (R1.4) ----------------------------

    def open_thread(self, tid: int, access: int = _THREAD_SUSPEND_RESUME) -> Tuple[int, int]:
        """OpenThread(access, FALSE, tid): (handle|0, GetLastError).

        Владелец handle — вызывающий helper: закрывается ровно один раз
        (CloseHandle-отказ фиксируется, никогда не глотается).
        """
        try:
            handle = self._lib.OpenThread(access, False, tid)
        except Exception:
            return 0, _WINAPI_ERROR_EXCEPTION
        return (int(handle) if handle else 0), _winapi_get_last_error()

    def resume_thread(self, handle: int) -> Tuple[Optional[int], int]:
        """ResumeThread(handle): (предыдущий_счётчик|None, GetLastError).

        (DWORD)-1 — отказ API; возврат None + код ошибки. Успешный возврат —
        предыдущий счётчик приостановок (свежий CREATE_SUSPENDED-поток: 1).
        """
        try:
            prev = self._lib.ResumeThread(handle)
        except Exception:
            return None, _WINAPI_ERROR_EXCEPTION
        if prev == 0xFFFFFFFF:  # (DWORD)-1: отказ
            return None, _winapi_get_last_error()
        return int(prev), 0

    def thread32_first(self, snapshot: int, entry: _THREADENTRY32W) -> Tuple[bool, int]:
        """Thread32First(snapshot, entry)."""
        try:
            ok = self._lib.Thread32First(snapshot, ctypes.byref(entry))
        except Exception:
            return False, _WINAPI_ERROR_EXCEPTION
        return bool(ok), _winapi_get_last_error()

    def thread32_next(self, snapshot: int, entry: _THREADENTRY32W) -> Tuple[bool, int]:
        """Thread32Next(snapshot, entry). FALSE + ERROR_NO_MORE_FILES —
        нормальное окончание перечисления."""
        try:
            ok = self._lib.Thread32Next(snapshot, ctypes.byref(entry))
        except Exception:
            return False, _WINAPI_ERROR_EXCEPTION
        return bool(ok), _winapi_get_last_error()


_KERNEL32_ADAPTER: Optional[_Kernel32Adapter] = None


def _kernel32() -> Optional[_Kernel32Adapter]:
    """Единая точка доступа к адаптеру kernel32 (синглтон; DLL открыта один раз).

    На POSIX возвращает None (Windows-механика недоступна). Тесты подменяют
    функцию целиком для контролируемой оркестрации (mock НЕ заменяет
    реальную Windows-приёмку).
    """
    global _KERNEL32_ADAPTER
    if not _IS_WINDOWS:
        return None
    if _KERNEL32_ADAPTER is None:
        _KERNEL32_ADAPTER = _Kernel32Adapter()
    return _KERNEL32_ADAPTER


def _posix_resolve_pgid(proc: subprocess.Popen) -> Optional[int]:
    """Разрешение pgid дерева с учётом гонки "родитель умер раньше" (R1.2 FIX-02).

    Порядок: os.getpgid(proc.pid); для уже собранного/завершённого лидера —
    проба os.killpg(proc.pid, 0): дочерний процесс запускается в СВОЕЙ сессии
    (start_new_session), поэтому pgid == pid, и группа с сиротами продолжает
    существовать после смерти лидера. PermissionError трактуется как
    "группа существует, но недоступна" (консервативно: pgid найден).
    Возвращает None только если родителя нет И группы pgid==pid тоже нет
    (случай уже очищенного дерева).
    """
    try:
        return os.getpgid(proc.pid)
    except (ProcessLookupError, OSError):
        pass
    try:
        os.killpg(proc.pid, 0)
        return proc.pid
    except ProcessLookupError:
        return None
    except PermissionError:
        return proc.pid
    except OSError:
        return None


def _posix_group_alive(pgid: int) -> bool:
    """Признак жизни группы: os.killpg(pgid, 0).

    ProcessLookupError => группа пуста; PermissionError => есть недоступный
    член — консервативно "жива" (нельзя заявлять завершение без доказательства).
    """
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return True


def _posix_kill_tree(
    proc: subprocess.Popen,
    *,
    grace_sec: float = TREE_KILL_GRACE_SEC,
    final_sec: float = TREE_KILL_FINAL_SEC,
) -> Dict[str, Any]:
    """POSIX: завершение ВСЕЙ группы процессов с ограниченным ожиданием (R1.2 FIX-02).

    Контракт:
      * начальный сигнал — SIGTERM всей группе (os.killpg); если pgid
        неопределим — группы уже нет, сигналы не подаются;
      * ожидание — ОГРАНИЧЕННОЕ (grace_sec) исчезновения ВСЕЙ группы
        (опрос _posix_group_alive с одновременным сбором родителя,
        чтобы zombie не удерживал группу);
      * эскалация — SIGKILL всей группе, затем ограниченное ожидание
        (final_sec); бесконечного ожидания нет ни в одной фазе;
      * группа самого runner'а (os.getpgrp()) НИКОГДА не сигнализируется;
      * отсутствие группы — idempotent no-op без исключений и сигналов;
      * повторный вызов после очистки — no-op.

    Возвращает диагностический dict {pgid, sigterm_group, sigkill_group,
    group_terminated, parent_reaped}; используется default_exec_fn для
    проверки и предупреждения в evidence. SIGKILL не перехватывается, но
    процесс в uninterruptible sleep (state D) может формально существовать
    до завершения syscall'а — если группа не подтверждена умершей, cleanup
    НЕ объявляет успех (group_terminated=False).
    """
    diag: Dict[str, Any] = {
        "pgid": None,
        "sigterm_group": False,
        "sigkill_group": False,
        "group_terminated": False,
        "parent_reaped": False,
    }

    def _reap_parent() -> None:
        try:
            proc.wait(timeout=TREE_KILL_POLL_SEC)
            diag["parent_reaped"] = True
        except (subprocess.TimeoutExpired, ValueError):
            pass

    pgid = _posix_resolve_pgid(proc)
    diag["pgid"] = pgid
    if pgid is None:
        # родитель собран/завершён и группы pgid==pid больше нет: no-op
        _reap_parent()
        diag["group_terminated"] = True
        return diag

    def _signal_group(sig: int) -> bool:
        if pgid == os.getpgrp():
            return False  # защита: никогда не сигналить собственную группу
        try:
            os.killpg(pgid, sig)
            return True
        except ProcessLookupError:
            return False  # группа исчезла — нормальная гонка
        except OSError:
            # группа недоступна — последний рубеж: прямой pid
            try:
                os.kill(proc.pid, sig)
                return True
            except (ProcessLookupError, OSError):
                return False

    # Фаза 1: SIGTERM всей группе + ограниченное ожидание исчезновения группы
    diag["sigterm_group"] = _signal_group(signal.SIGTERM)
    deadline = time.monotonic() + max(grace_sec, 0.0)
    while time.monotonic() < deadline:
        if not _posix_group_alive(pgid):
            diag["group_terminated"] = True
            _reap_parent()
            return diag
        _reap_parent()
        time.sleep(TREE_KILL_POLL_SEC)

    # Фаза 2: эскалация SIGKILL всей группе + ограниченное ожидание
    diag["sigkill_group"] = _signal_group(signal.SIGKILL)
    deadline = time.monotonic() + max(final_sec, 0.0)
    while time.monotonic() < deadline:
        if not _posix_group_alive(pgid):
            diag["group_terminated"] = True
            break
        _reap_parent()
        time.sleep(TREE_KILL_POLL_SEC)
    _reap_parent()
    return diag


class _WindowsLifecycle:
    """Машина состояний lifecycle процесса набора (R1.4, задание §4.2).

    Стадии (в порядке исполнения Windows-ветки default_exec_fn):
      NOT_ATTEMPTED → ADAPTER_UNAVAILABLE | JOB_CREATED →
      PROCESS_CREATED_SUSPENDED → JOB_ASSIGNED → PROCESS_RESUMED →
      TERMINATION_REQUESTED → TERMINATION_CONFIRMED | TERMINATION_UNCONFIRMED →
      JOB_CLOSED; CLEANUP_FAILED фиксируется отдельно и НЕ маскирует
      первичное состояние.

    Инварианты:
      * каждая стадия фиксируется ОДИН раз с исходом/ошибкой/временем;
      * отказ стадии НЕ перезаписывает последнюю УСПЕШНУЮ стадию (stage),
        а попадает в failed_stage — диагностическая честность;
      * describe() — только JSON-сериализуемые типы.
    """

    def __init__(self) -> None:
        self.stage: str = _LC_NOT_ATTEMPTED          # последняя УСПЕШНАЯ стадия
        self.failed_stage: str = ""                  # последняя НЕУДАВШАЯЯ стадия
        self.cleanup_failed: bool = False
        self.events: List[Dict[str, Any]] = []

    def mark(self, stage: str, ok: bool = True, error: str = "") -> None:
        self.events.append({
            "stage": stage,
            "ok": bool(ok),
            "error": error,
            "ts": round(time.monotonic(), 6),
        })
        if ok:
            self.stage = stage
        else:
            self.failed_stage = stage

    def mark_cleanup_failed(self, error: str) -> None:
        self.cleanup_failed = True
        self.events.append({
            "stage": _LC_CLEANUP_FAILED,
            "ok": False,
            "error": error,
            "ts": round(time.monotonic(), 6),
        })

    def describe(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "failed_stage": self.failed_stage,
            "cleanup_failed": self.cleanup_failed,
            "events": list(self.events),
        }


@dataclass
class _WindowsJob:
    """Владелец HANDLE Job Object'а одного suite-запуска (R1.3 FIX-02/FIX-05).

    Инварианты:
      * hjob имеет ЕДИНСТВЕННОГО владельца — этот объект; фактический
        CloseHandle выполняется ровно один раз (close() идемпотентен);
      * при частичном отказе создания (Set/Assign) handle закрывается
        здесь же — утечки не возникает;
      * каждая стадия отказа фиксируется явно (stage + win32_error +
        error_message) и никогда не маскируется;
      * hjob == 0 — handle отсутствует (POSIX, отказ создания или закрыт).
    """

    hjob: int = 0
    assigned: bool = False
    stage: str = _LC_NOT_ATTEMPTED  # not_attempted|adapter_unavailable|create|set_limits|created_pre_spawn|assign|assigned_pre_resume
    win32_error: int = 0          # код WinAPI-ошибки последней неудавшейся стадии (0 = нет)
    error_message: str = ""       # человекочитаемая диагностика стадии отказа
    closed: bool = False
    close_ok: bool = False
    close_error: int = 0

    def close(self) -> None:
        """Идемпотентное закрытие задания: ровно один фактический CloseHandle (FIX-05).

        Повторный вызов — безопасный no-op. Отказ CloseHandle фиксируется в
        close_ok/close_error и никогда не теряется. Для задания без handle
        (POSIX/отказ создания) закрытие не требуется — это не отказ.
        KILL_ON_JOB_CLOSE при закрытии живого задания завершает оставшихся
        членов — последний рубеж после всех доказательных механизмов.
        """
        if self.closed:
            return
        self.closed = True
        if not self.hjob:
            self.close_ok = True
            return
        adapter = _kernel32()
        if adapter is None:
            self.close_ok = False
            self.close_error = _WINAPI_ERROR_EXCEPTION
            self.error_message = (self.error_message + "; " if self.error_message else "") + (
                "CloseHandle недоступен: kernel32 adapter отсутствует"
            )
            return
        ok, err = adapter.close_handle(self.hjob)
        self.close_ok = ok
        self.close_error = err
        if not ok:
            self.error_message = (self.error_message + "; " if self.error_message else "") + (
                "CloseHandle failed: %s" % _winapi_format_error(err)
            )
        # stage НЕ перезаписывается: он сохраняет стадию жизненного цикла
        # (ready/create/set_limits/assign), состояние закрытия фиксирует closed=True

    def describe(self) -> Dict[str, Any]:
        """Диагностическая сводка состояния (только JSON-сериализуемые типы)."""
        return {
            "hjob": self.hjob,
            "assigned": self.assigned,
            "stage": self.stage,
            "win32_error": self.win32_error,
            "error": self.error_message,
            "closed": self.closed,
            "close_ok": self.close_ok,
            "close_error": self.close_error,
        }


def _windows_create_job_pre_spawn() -> _WindowsJob:
    """Windows: Job Object создаётся и настраивается ДО spawn (R1.4).

    Контракт (задание R1.4 §3.1, fail-closed):
      * отказ любого шага фиксируется ЯВНО (стадия + код WinAPI + сообщение);
      * при отказе создания/настройки handle закрывается здесь же (без утечки);
      * KILL_ON_JOB_CLOSE — единственный LimitFlags; BREAKAWAY_OK и
        SILENT_BREAKAWAY_OK НИКОГДА не устанавливаются (потомки не могут
        покинуть задание; попытка breakaway у члена задания завершается
        ошибкой CreateProcess — проверяется W18);
      * на POSIX возвращается job со stage=NOT_ATTEMPTED (механика недоступна);
      * отказ → процесс НЕ создаётся вовсе (spawn не начинается).

    Заменяет R1.3-функцию _windows_setup_job_object(proc): назначение
    выполняется ОТДЕЛЬНО (на приостановленном процессе, до ResumeThread) —
    см. _windows_assign_suspended. Race «Popen → Assign» устранён
    архитектурно: до подтверждённого назначения пользовательский код
    невозможен (первичный поток приостановлен ядром).
    """
    job = _WindowsJob()
    if not _IS_WINDOWS:
        return job
    adapter = _kernel32()
    if adapter is None:
        job.stage = "adapter_unavailable"
        job.error_message = "kernel32 adapter недоступен"
        return job
    hjob, err = adapter.create_job()
    if not hjob:
        job.stage = "create"
        job.win32_error = err
        job.error_message = "CreateJobObjectW failed: %s" % _winapi_format_error(err)
        return job
    job.hjob = hjob
    ok, err = adapter.set_job_limits(job.hjob)
    if not ok:
        job.stage = "set_limits"
        job.win32_error = err
        job.error_message = "SetInformationJobObject failed: %s" % _winapi_format_error(err)
        job.close()  # без утечки handle (FIX-05)
        return job
    job.stage = "created_pre_spawn"
    return job


def _windows_assign_suspended(job: _WindowsJob, proc: subprocess.Popen) -> Tuple[bool, str]:
    """Назначение SUSPENDED-процесса в задание ДО ResumeThread (R1.4).

    AssignProcessToJobObject выполняется, пока первичный поток приостановлен
    ядром: пользовательский код ещё невозможен. Назначение считается
    состоявшимся ТОЛЬКО при TRUE. Job-handle при отказе НЕ закрывается здесь:
    владелец (default_exec_fn) выполняет terminate suspended-процесса и
    закрытие задания в своём fail-closed пути (однозначный владелец).
    Возвращает (успех, сообщение_об_ошибке).
    """
    adapter = _kernel32()
    if adapter is None:
        job.stage = "adapter_unavailable"
        job.error_message = "kernel32 adapter недоступен"
        return False, job.error_message
    ok, err = adapter.assign_process(job.hjob, int(proc._handle))
    if not ok:
        job.stage = "assign"
        job.win32_error = err
        job.error_message = "AssignProcessToJobObject failed: %s" % _winapi_format_error(err)
        return False, job.error_message
    job.assigned = True
    job.stage = "assigned_pre_resume"
    return True, ""


def _windows_find_primary_thread_id(adapter: Any, pid: int) -> Tuple[Optional[int], str]:
    """ИД первичного потока suspended-процесса (R1.4).

    Снимок потоков Toolhelp32 (TH32CS_SNAPTHREAD) + фильтр
    th32OwnerProcessID == pid. У процесса, созданного с CREATE_SUSPENDED,
    до ResumeThread существует РОВНО ОДИН поток; любое другое число —
    отказ (несоответствие модели). Snapshot-handle закрывается ровно один
    раз на любом пути (FIX-05); отказ CloseHandle не глотается.
    Переиспользование PID исключено: runner держит proc._handle (Windows Popen process HANDLE).
    Возвращает (tid|None, ошибка).
    """
    snapshot, err = adapter.create_snapshot(_TH32CS_SNAPTHREAD, 0)
    if snapshot in (0, _INVALID_HANDLE_VALUE):
        return None, "CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD) failed: %s" % _winapi_format_error(err)
    tids: List[int] = []
    close_ok, close_err = False, 0
    try:
        entry = _THREADENTRY32W()
        entry.dwSize = ctypes.sizeof(_THREADENTRY32W)
        ok, _ = adapter.thread32_first(snapshot, entry)
        while ok:
            if int(entry.th32OwnerProcessID) == pid:
                tids.append(int(entry.th32ThreadID))
            entry = _THREADENTRY32W()
            entry.dwSize = ctypes.sizeof(_THREADENTRY32W)
            ok, _ = adapter.thread32_next(snapshot, entry)
    finally:
        close_ok, close_err = adapter.close_handle(snapshot)
    if not close_ok:
        return None, "CloseHandle(thread snapshot) failed: %s" % _winapi_format_error(close_err)
    if len(tids) == 1:
        return tids[0], ""
    if not tids:
        return None, "первичный поток не найден (процесс уже завершился?)"
    return None, "неоднозначность потоков: ожидался ровно 1 поток suspended-процесса, найдено %d" % len(tids)


def _windows_resume_primary_process(adapter: Any, pid: int) -> Tuple[bool, Dict[str, Any]]:
    """Возобновление suspended-процесса через его первичный поток (R1.4).

    OpenThread(THREAD_SUSPEND_RESUME) → ResumeThread → CloseHandle. Контракт:
      * thread-handle принадлежит этому helper и закрывается РОВНО ОДИН раз
        на любом пути (finally); отказ CloseHandle фиксируется, не глотается;
      * возврат ResumeThread обязан быть ==1 (свежий suspended-поток);
        0 или >1 — отказ модели (terminate на стороне вызывающего);
      * отказ OpenThread/ResumeThread → (False, диагностика): процесс остаётся
        приостановленным, пользовательский код не исполнялся.
    """
    info: Dict[str, Any] = {
        "tid": None,
        "prev_suspend_count": None,
        "resumed": False,
        "open_error": 0,
        "resume_error": 0,
        "close_ok": None,
        "close_error": 0,
        "error": "",
    }
    tid, err = _windows_find_primary_thread_id(adapter, pid)
    if tid is None:
        info["error"] = err
        return False, info
    info["tid"] = tid
    hthread, err = adapter.open_thread(tid)
    if not hthread:
        info["open_error"] = err
        info["error"] = "OpenThread failed: %s" % _winapi_format_error(err)
        return False, info
    try:
        prev, rerr = adapter.resume_thread(hthread)
        if prev is None:
            info["resume_error"] = rerr
            info["error"] = "ResumeThread failed: %s" % _winapi_format_error(rerr)
            return False, info
        info["prev_suspend_count"] = prev
        if prev != _EXPECTED_SUSPEND_COUNT:
            info["error"] = (
                "неожиданный счётчик приостановок %d (ожидался %d): модель suspended-старта нарушена"
                % (prev, _EXPECTED_SUSPEND_COUNT)
            )
            return False, info
        info["resumed"] = True
        return True, info
    finally:
        close_ok, close_err = adapter.close_handle(hthread)
        info["close_ok"] = close_ok
        info["close_error"] = close_err
        if not close_ok:
            info["error"] = (info["error"] + "; " if info["error"] else "") + (
                "CloseHandle(thread) failed: %s" % _winapi_format_error(close_err)
            )


def _windows_terminate_suspended(proc: subprocess.Popen) -> Dict[str, Any]:
    """Завершение ЕЩЁ НЕ ЗАПУЩЕННОГО (suspended) процесса: terminate + bounded
    reap (R1.4). Пользовательский код не исполнялся; зависших suspended-
    процессов не остаётся. Возвращает диагностику."""
    info: Dict[str, Any] = {"terminated": False, "reaped": False, "error": ""}
    try:
        proc.kill()  # TerminateProcess по process-handle (работает и для suspended)
        info["terminated"] = True
    except (ProcessLookupError, OSError) as exc:
        info["error"] = "%s: %s" % (type(exc).__name__, exc)
    try:
        proc.wait(timeout=TREE_KILL_REAP_SEC)
        info["reaped"] = True
    except (subprocess.TimeoutExpired, ValueError):
        pass
    return info


def _windows_snapshot_process_table() -> Tuple[Dict[int, int], str]:
    """Единый снимок процессов Toolhelp32: {pid: parent_pid} (R1.3 FIX-03).

    Handle снимка закрывается ровно один раз при любом исходе (FIX-05);
    отказ CloseHandle снимка не глотается, а попадает в error.
    Возвращает (таблица, error): error != "" означает, что механизм
    недоступен и доказательства через снимок НЕ заявляются.
    """
    adapter = _kernel32()
    if adapter is None:
        return {}, "kernel32 adapter недоступен"
    snapshot, err = adapter.create_snapshot(_TH32CS_SNAPPROCESS, 0)
    if snapshot in (0, _INVALID_HANDLE_VALUE):
        return {}, "CreateToolhelp32Snapshot failed: %s" % _winapi_format_error(err)
    table: Dict[int, int] = {}
    close_ok, close_err = False, 0
    try:
        entry = _PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
        ok, _ = adapter.process32_first(snapshot, entry)
        while ok:
            pid = int(entry.th32ProcessID)
            if pid != 0:  # System Idle Process не участвует в деревьях
                table[pid] = int(entry.th32ParentProcessID)
            entry = _PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
            ok, _ = adapter.process32_next(snapshot, entry)
    finally:
        close_ok, close_err = adapter.close_handle(snapshot)
    if not close_ok:
        return table, "CloseHandle(snapshot) failed: %s" % _winapi_format_error(close_err)
    return table, ""


def _windows_snapshot_descendant_pids(root_pid: int) -> Tuple[List[int], str]:
    """Снимок ВСЕХ живых потомков root_pid на момент снимка (BFS по
    ParentProcessId; R1.3 FIX-03).

    Корень может быть уже мёртв — поиск ведётся по связи parent==root_pid
    (Windows НЕ пере-родительит процессы: сироты сохраняют исходный
    th32ParentProcessID). Возвращает (pids, error).
    """
    table, error = _windows_snapshot_process_table()
    if error:
        return [], error
    descendants: List[int] = []
    frontier = [root_pid]
    seen = {root_pid}
    while frontier:
        parent_pids = set(frontier)
        frontier = []
        for pid, parent in table.items():
            if parent in parent_pids and pid not in seen:
                seen.add(pid)
                descendants.append(pid)
                frontier.append(pid)
    return sorted(descendants), ""


def _windows_live_tree_closure(
    root_pid: int,
    known_pids: Sequence[int],
) -> Tuple[List[int], List[int], str]:
    """Живые процессы дерева ПОСЛЕ завершения + «неатрибутируемые сироты» (R1.4).

    Старт: root_pid + known_pids (снимок до завершения). Любой ЖИВОЙ процесс
    пост-снимка, чей ParentProcessId входит во множество дерева, считается
    принадлежащим дереву — покрывает поздних потомков (рождённых после
    пред-снимка) и сирот с умершим промежуточным звеном, ЕСЛИ это звено
    было захвачено пред-снимком (Windows не пере-родительит).
    Итерируется до неподвижной точки.

    Дополнительно (R1.4, R-24): возвращаются «неатрибутируемые сироты» —
    живые процессы, чей ParentProcessId не разрешается НИ в живую таблицу,
    НИ в множество дерева. Для дерева БЕЗ задания такой процесс может быть
    потомком дерева с разорванной цепочкой (промежуточное звено умерло до
    пред-снимка) — доказывать полноту завершения в этом случае запрещено
    (слепое пятно снимка; W24). Возвращаются (живые pids дерева,
    неатрибутируемые сироты, error).
    """
    table, error = _windows_snapshot_process_table()
    if error:
        return [], [], error
    tree_pids = {root_pid} | set(known_pids)
    live_owned: List[int] = []
    changed = True
    while changed:
        changed = False
        for pid, parent in table.items():
            if pid in tree_pids:
                continue
            if parent in tree_pids:
                tree_pids.add(pid)
                live_owned.append(pid)
                changed = True
    unattributed = [
        pid for pid, parent in table.items()
        if pid not in tree_pids and parent not in tree_pids and parent not in table
    ]
    return sorted(set(live_owned)), sorted(unattributed)[:50], ""


def _windows_probe_alive(pids: Sequence[int]) -> Tuple[List[int], int, int]:
    """Пер-PID-проба OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION) +
    GetExitCodeProcess (R1.3 FIX-03/§4 матрицы).

    Критерий смерти: OpenProcess вернул NULL с кодом, отличным от
    ERROR_ACCESS_DENIED (типично ERROR_INVALID_PARAMETER — процесса нет),
    ЛИБО код выхода != STILL_ACTIVE. ACCESS_DENIED и отказ чтения кода
    выхода трактуется КОНСЕРВАТИВНО как «жив»: нельзя заявлять завершение
    без доказательства. Каждый успешно открытый handle закрывается
    немедленно; отказ CloseHandle фиксируется (FIX-05).
    Возвращает (живые pids, inconclusive, close_failures).
    """
    adapter = _kernel32()
    if adapter is None:
        return list(pids), len(pids), 0  # механизм недоступен: консервативно все «живы»
    alive: List[int] = []
    inconclusive = 0
    close_failures = 0
    for pid in pids:
        handle, err = adapter.open_process(pid)
        if not handle:
            if err == 5:  # ERROR_ACCESS_DENIED: существование не опровергнуто
                alive.append(pid)
                inconclusive += 1
            continue  # прочие коды (INVALID_PARAMETER и т.п.) => процесса нет
        try:
            ok, code, _err2 = adapter.get_exit_code(handle)
        finally:
            ok_close, _ = adapter.close_handle(handle)
            if not ok_close:
                close_failures += 1
        if not ok:
            alive.append(pid)  # код выхода недоступен: консервативно «жив»
            inconclusive += 1
            continue
        if code == _STILL_ACTIVE_EXIT_CODE:
            alive.append(pid)
    return alive, inconclusive, close_failures


def _windows_run_taskkill(pid: int) -> Dict[str, Any]:
    """taskkill /F /T /PID (R1.3 FIX-03): ПОЛНАЯ фиксация исхода вызова.

    rc==0 НЕ является доказательством завершения дерева — это только факт
    успешной попытки; доказательства дают _windows_probe_alive и
    _windows_live_tree_closure. Фиксируются: код возврата, tails вывода,
    факт timeout, ошибка запуска (в т.ч. отсутствие taskkill).
    """
    result: Dict[str, Any] = {
        "attempted": False,
        "rc": None,
        "timed_out": False,
        "spawn_error": "",
        "stdout_tail": "",
        "stderr_tail": "",
    }
    argv = list(_TASKKILL_ARGV_BASE) + ["/PID", str(pid)]
    try:
        completed = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=_TASKKILL_TIMEOUT_SEC,
            check=False,
        )
    except subprocess.TimeoutExpired:
        result["attempted"] = True
        result["timed_out"] = True
        return result
    except (OSError, subprocess.SubprocessError) as exc:
        result["spawn_error"] = "%s: %s" % (type(exc).__name__, exc)
        return result
    result["attempted"] = True
    result["rc"] = int(completed.returncode)
    result["stdout_tail"] = _tail(completed.stdout or "", 10)
    result["stderr_tail"] = _tail(completed.stderr or "", 10)
    return result


def _windows_kill_tree(
    proc: subprocess.Popen,
    job: Optional[_WindowsJob] = None,
    *,
    grace_sec: float = TREE_KILL_GRACE_SEC,
) -> Dict[str, Any]:
    """Windows: завершение дерева процессов с ДОКАЗАТЕЛЬСТВОМ результата (R1.4).

    Контракт (развитие R1.3; задание §4/§5):
      * состав дерева фиксируется снимком Toolhelp32 ДО завершения;
      * механизм 1 (Job Object, первичный): TerminateJobObject (ЗАПРОС
        TERMINATION_REQUESTED) + ограниченный опрос QueryInformationJobObject
        до ActiveProcesses==0 (ПОДТВЕРЖДЕНИЕ TERMINATION_CONFIRMED) —
        доказательство смерти всех членов задания, НЕ зависящее от PID;
      * механизм 2 (fallback, документированный): taskkill /F /T с полной
        диагностикой (rc/tails/timeout/ошибка запуска); rc==0 НЕ является
        доказательством; для дерева С НАЗНАЧЕННЫМ заданием после fallback
        выполняется ОТДЕЛЬНЫЙ ограниченный опрос accounting (члены задания
        умирают от taskkill → ActiveProcesses→0 — доказательство сохраняется);
        для дерева БЕЗ задания — proof_blind_spot: живые процессы с
        неатрибутируемым ParentProcessId запрещают заявление доказательства
        (слепое пятно снимка, R-24/W24);
      * родитель: proc.kill() + ограниченное ожидание (parent_reaped);
      * доказательство дерева: accounting (приоритет) ИЛИ пер-PID проба +
        пост-замыкание по снимку (дополнительная диагностика; снимок —
        момент времени, а не полное доказательство при наличии гонок);
      * group_terminated=True ТОЛЬКО при полном доказательстве;
        TERMINATION_UNCONFIRMED — при недоступности доказательств;
      * Job handle закрывается ЗДЕСЬ (после всех механизмов, diag["job"]);
        KILL_ON_JOB_CLOSE — последний рубеж, но НЕ доказательство.
    НЕ является переносом POSIX-решения.
    """
    diag: Dict[str, Any] = {
        "pgid": None,
        "sigterm_group": False,
        "sigkill_group": False,
        "group_terminated": False,
        "parent_reaped": False,
        "platform": "windows",
        "mechanism": "none",
        "pid_reuse_caveat": True,
        # R1.4: разделение событий завершения (задание §4.2)
        "termination_requested": False,
        "termination_status": "NOT_ATTEMPTED",
        "accounting_confirmed": False,
        "accounting_active_after": None,
        "confirmation_wait_sec": None,
        "proof_blind_spot": False,
        "unattributed_orphans": [],
    }
    adapter = _kernel32()
    confirmation_started = time.monotonic()

    # 1. Состав дерева до завершения (доказательная база)
    captured, capture_error = _windows_snapshot_descendant_pids(proc.pid)
    diag["captured_pids"] = captured
    diag["capture_error"] = capture_error
    tree_pids: Set[int] = set(captured)
    tree_pids.add(proc.pid)

    # 2. Механизм завершения
    term_info: Dict[str, Any] = {}
    accounting_confirmed = False
    terminated_via_job = False
    job_usable = job is not None and job.assigned and bool(job.hjob)

    def _confirm_accounting(deadline_sec: float) -> Tuple[bool, Optional[int]]:
        """Ограниченный опрос ActiveProcesses до 0 (подтверждение смерти
        членов задания; доказательство НЕ зависит от PID и от того, КАК
        было запрошено завершение — TerminateJobObject или taskkill)."""
        if adapter is None or job is None or not job.hjob:
            return False, None
        deadline = time.monotonic() + max(deadline_sec, 0.0)
        while True:
            ok_q, active, _qerr = adapter.query_job_accounting(job.hjob)
            if (not ok_q) or active == 0 or time.monotonic() >= deadline:
                return (ok_q and active == 0), (active if ok_q else None)
            time.sleep(TREE_KILL_POLL_SEC)

    if job_usable:
        if adapter is None:
            term_info["terminate"] = False
            term_info["terminate_error"] = _WINAPI_ERROR_EXCEPTION
            term_info["error"] = "kernel32 adapter недоступен"
        else:
            ok, err = adapter.terminate_job(job.hjob, _JOB_TERMINATE_EXIT_CODE)
            term_info["terminate"] = ok
            term_info["terminate_error"] = err
            terminated_via_job = ok
            diag["termination_requested"] = True
            diag["termination_status"] = _LC_TERMINATION_REQUESTED
            if ok:
                diag["sigkill_group"] = True
                # ограниченное подтверждение смерти членов: ActiveProcesses -> 0
                confirmed, active = _confirm_accounting(grace_sec)
                term_info["active_count_after"] = active
                term_info["active_query_error"] = 0
                if confirmed:
                    accounting_confirmed = True
                    term_info["active_confirmed"] = True
                elif active is not None:
                    term_info["active_confirmed"] = False
                else:
                    term_info["active_confirmed"] = None  # механизм подтверждения недоступен

    # taskkill выполняется ТОЛЬКО при недоступности/отказе Job-механизма:
    # в этот момент родитель ещё не завершён runner'ом (pid не переиспользуем);
    # после успешного TerminateJobObject taskkill по уже мёртвому pid опасен
    # (риск попадания в переиспользованный pid) и не выполняется.
    if terminated_via_job:
        diag["mechanism"] = "job_object"
        diag["taskkill"] = {
            "attempted": False, "rc": None, "timed_out": False,
            "spawn_error": "", "stdout_tail": "", "stderr_tail": "",
        }
    else:
        # Job недоступен (не создан / назначение не подтверждено / Terminate
        # отказал) — явно документированный fallback; его гарантии слабее (FIX-03)
        diag["mechanism"] = "taskkill_fallback"
        diag["taskkill"] = _windows_run_taskkill(proc.pid)
        if diag["taskkill"].get("attempted"):
            diag["termination_requested"] = True
            diag["termination_status"] = _LC_TERMINATION_REQUESTED

        # Если Job Object не назначен, taskkill /T по корню не гарантирует
        # завершение потомков, чей промежуточный родитель уже умер (сироты).
        # После попытки по корню повторно проверяем захваченные PID и адресно
        # завершаем только ещё живые процессы. Результат каждого fallback
        # сохраняется; доказательство по-прежнему строится отдельной пробой.
        orphan_taskkill: List[Dict[str, Any]] = []
        if not job_usable and captured:
            still_alive, _inconclusive, _close_failures = _windows_probe_alive(captured)
            for descendant_pid in still_alive:
                attempt = _windows_run_taskkill(descendant_pid)
                orphan_taskkill.append({"pid": descendant_pid, **attempt})
        diag["orphan_taskkill"] = orphan_taskkill

        # R1.4: для дерева С НАЗНАЧЕННЫМ заданием доказательство сохраняется
        # после fallback: члены задания умирают от taskkill → accounting → 0
        if job_usable:
            confirmed, active = _confirm_accounting(grace_sec)
            if confirmed:
                accounting_confirmed = True
            term_info["fallback_active_count_after"] = active
            term_info["fallback_accounting_confirmed"] = confirmed

    # 3. Родитель: завершение + ограниченный сбор
    try:
        proc.kill()
    except (ProcessLookupError, OSError):
        pass  # уже завершён — нормальная гонка
    try:
        proc.wait(timeout=TREE_KILL_REAP_SEC)
        diag["parent_reaped"] = True
    except (subprocess.TimeoutExpired, ValueError):
        pass

    # 4. Доказательство завершения дерева (accounting | пер-PID проба + пост-замыкание)
    if adapter is None:
        probe_alive, probe_inconclusive, probe_close_failures = (
            sorted(tree_pids), len(tree_pids), 0,
        )
        probe_error = "kernel32 adapter недоступен"
        live_descendants, unattributed, closure_error = [], [], "kernel32 adapter недоступен"
    else:
        probe_alive, probe_inconclusive, probe_close_failures = _windows_probe_alive(sorted(tree_pids))
        probe_error = ""
        live_descendants, unattributed, closure_error = _windows_live_tree_closure(proc.pid, tree_pids)
    diag["probe"] = {
        "alive_pids": probe_alive,
        "inconclusive": probe_inconclusive,
        "close_failures": probe_close_failures,
        "error": probe_error,
        "live_descendants": live_descendants,
        "unattributed_orphans": unattributed,
        "closure_error": closure_error,
    }
    diag["unattributed_orphans"] = unattributed
    diag["confirmation_wait_sec"] = round(time.monotonic() - confirmation_started, 6)
    diag["accounting_confirmed"] = accounting_confirmed

    closure_clean = (not closure_error) and (not live_descendants)
    job_proof = accounting_confirmed and closure_clean
    # R1.4 (R-24): для дерева БЕЗ задания живые процессы с неатрибутируемым
    # ParentProcessId — возможные потомки с разорванной цепочкой: доказательства
    # недостаточно, полный контроль принадлежности невозможен.
    blind_spot = (not job_usable) and bool(unattributed)
    diag["proof_blind_spot"] = blind_spot
    probe_proof = (
        (not probe_alive)
        and closure_clean
        and (not capture_error)
        and (not probe_error)
        and not blind_spot
    )
    if job_proof or probe_proof:
        diag["group_terminated"] = True
        diag["termination_status"] = _LC_TERMINATION_CONFIRMED
    elif diag["termination_requested"]:
        diag["termination_status"] = _LC_TERMINATION_UNCONFIRMED

    # 5. Закрытие задания (после всех механизмов; KILL_ON_JOB_CLOSE — рубеж)
    if job is not None:
        job.close()
        job_diag = job.describe()
        job_diag.update(term_info)
        diag["job"] = job_diag
    else:
        diag["job"] = None
    return diag


def _windows_terminate_job_leftovers(
    job: Optional[_WindowsJob],
    *,
    grace_sec: float = TREE_KILL_GRACE_SEC,
) -> Optional[Dict[str, Any]]:
    """Штатное завершение suite (R1.3 §3.5, статусы R1.4): члены задания,
    пережившие дочерний pytest, завершаются ЯВНО с диагностикой — никаких
    скрытых kill через KILL_ON_JOB_CLOSE при закрытии handle.

    TerminateJobObject на задании без членов — безвредный no-op (TRUE),
    поэтому при недоступности счётчика завершение выполняется безусловно;
    счётчик подтверждает результат ограниченным опросом с фиксацией статуса
    (TERMINATION_CONFIRMED/UNCONFIRMED) и длительности подтверждения.
    Возвращает диагностику или None (POSIX / задания нет).
    """
    if job is None or not job.assigned or not job.hjob:
        return None
    adapter = _kernel32()
    info: Dict[str, Any] = {
        "checked": True,
        "termination_status": "NOT_ATTEMPTED",
        "confirmation_wait_sec": None,
    }
    if adapter is None:
        info["error"] = "kernel32 adapter недоступен"
        info["termination_status"] = _LC_TERMINATION_UNCONFIRMED
        return info
    confirm_started = time.monotonic()
    ok, active, err = adapter.query_job_accounting(job.hjob)
    if not ok:
        info["active_count_before"] = None
        info["query_error"] = err
        ok_t, err_t = adapter.terminate_job(job.hjob, _JOB_TERMINATE_EXIT_CODE)
        info["terminated"] = ok_t
        info["terminate_error"] = err_t
        info["termination_status"] = (
            _LC_TERMINATION_REQUESTED if ok_t else _LC_TERMINATION_UNCONFIRMED
        )
        info["confirmation_wait_sec"] = round(time.monotonic() - confirm_started, 6)
        return info
    info["active_count_before"] = active
    if active == 0:
        info["terminated"] = False
        info["note"] = "членов задания нет — завершение не требовалось"
        info["termination_status"] = "NO_LEFTOVERS"
        info["confirmation_wait_sec"] = round(time.monotonic() - confirm_started, 6)
        return info
    ok_t, err_t = adapter.terminate_job(job.hjob, _JOB_TERMINATE_EXIT_CODE)
    info["terminated"] = ok_t
    info["terminate_error"] = err_t
    info["termination_status"] = _LC_TERMINATION_REQUESTED if ok_t else _LC_TERMINATION_UNCONFIRMED
    if not ok_t:
        info["confirmation_wait_sec"] = round(time.monotonic() - confirm_started, 6)
        return info
    deadline = time.monotonic() + max(grace_sec, 0.0)
    while time.monotonic() < deadline:
        ok_q, active_q, _ = adapter.query_job_accounting(job.hjob)
        if ok_q and active_q == 0:
            active = 0
            break
        time.sleep(TREE_KILL_POLL_SEC)
    info["active_count_after"] = active
    info["termination_status"] = (
        _LC_TERMINATION_CONFIRMED if (ok_q and active == 0) else _LC_TERMINATION_UNCONFIRMED
    )
    info["confirmation_wait_sec"] = round(time.monotonic() - confirm_started, 6)
    return info


def _kill_process_tree(
    proc: subprocess.Popen,
    job: Optional[_WindowsJob] = None,
    *,
    grace_sec: float = TREE_KILL_GRACE_SEC,
) -> Dict[str, Any]:
    """Платформенная диспетчеризация завершения дерева; возвращает диагностику
    (см. _posix_kill_tree / _windows_kill_tree)."""
    if not _IS_WINDOWS:
        return _posix_kill_tree(proc, grace_sec=grace_sec)
    return _windows_kill_tree(proc, job=job, grace_sec=grace_sec)


def _reap_output(proc: subprocess.Popen) -> Tuple[str, str]:
    """Сбор остаточного вывода после завершения/убийства процесса.

    Best-effort (R1.4): отказ пайпов (OSError) не маскирует первичную
    диагностику/исключение — сбор возвращает пустые хвосты."""
    try:
        out, err = proc.communicate(timeout=TREE_KILL_REAP_SEC)
        return out or "", err or ""
    except (subprocess.TimeoutExpired, ValueError, OSError):
        return "", ""


def _infra_fail_result(
    started: float,
    *,
    reason: str,
    diag: Dict[str, Any],
) -> Tuple[int, str, str, float]:
    """Fail-closed результат exec_fn для набора, НЕ запущенного из-за отказа
    инфраструктуры контроля (R1.4). Код _INFRA_FAIL_EXIT_CODE (>5) классифицируется
    существующим путём classify_suite_exit как INFRASTRUCTURE ERROR: набор не
    может получить PASS, остальные наборы продолжаются, JSON пишется."""
    duration = time.monotonic() - started
    err = (
        "[RUNNER INFRA] fail-closed: набор НЕ запущен (%s); диагностика: %s"
        % (reason, json.dumps(diag, sort_keys=True, default=str))
    )
    return _INFRA_FAIL_EXIT_CODE, "", err, duration


def _safe_kill_tree(proc: subprocess.Popen, job: Optional[_WindowsJob], lifecycle: "_WindowsLifecycle") -> Dict[str, Any]:
    """Завершение дерева, устойчивое к исключениям (R1.4 §7): каждый шаг cleanup
    продолжается настолько, насколько безопасно; вторичный отказ НЕ маскирует
    работу cleanup (возвращается диагностика с cleanup_error), а lifecycle
    получает CLEANUP_FAILED при недоведённых шагах. KeyboardInterrupt внутри
    cleanup не прерывает оставшиеся шаги."""
    diag: Dict[str, Any] = {"cleanup_error": ""}
    try:
        diag.update(_kill_process_tree(proc, job=job))
    except BaseException as exc:  # первичное исключение выше; cleanup фиксируется
        diag["cleanup_error"] = "%s: %s" % (type(exc).__name__, exc)
        lifecycle.mark_cleanup_failed(diag["cleanup_error"])
    return diag


def default_exec_fn(
    planned: PlannedSuite,
    child_env: Dict[str, str],
    timeout_sec: Optional[float] = None,
) -> Tuple[Optional[int], str, str, float]:
    """Реальный запуск одного pytest-процесса.

    Контракт ExecFn: returncode None означает TIMEOUT (набор превыш лимит
    и был завершён runner'ом; дерево процессов убито). Ctrl+C: дерево
    процессов набора завершается (платформенно-корректно), KeyboardInterrupt
    пробрасывается в execute_plan. Дочерний процесс не остаётся без контроля.
    Неожиданное исключение (не KeyboardInterrupt) изолируется на уровне набора:
    дерево завершается, набор получает INFRASTRUCTURE ERROR (_INFRA_FAIL_EXIT_CODE),
    runner продолжает остальные наборы и пишет JSON (R1.4 §7).

    R1.4 (устранение spawn race, задание §2): Windows —
      1. Job Object создаётся и настраивается ДО создания процесса;
         отказ -> набор НЕ запускается (fail-closed до spawn);
      2. процесс создаётся CREATE_SUSPENDED (первичный поток приостановлен
         ядром: пользовательский код невозможен);
      3. назначение в задание подтверждается ДО ResumeThread;
      4. первичный поток извлекается (Toolhelp32 thread-snapshot) и
         возобновляется ResumeThread; отказ/неожиданный счётчик —
         terminate suspended + fail-closed (код никогда не исполнялся);
      5. только после этого допускается нормальное исполнение.
    Любой отказ до ResumeThread: terminate suspended-процесса (bounded wait),
    закрытие задания, INFRASTRUCTURE ERROR. Зависших suspended-процессов нет.

    R1.2 FIX-02 / R1.3: timeout / Ctrl+C / НЕОЖИДАННЫЙ отказ communicate —
    завершение дерева с доказательством результата; штатное завершение —
    ЯВНАЯ проверка членов задания (никаких скрытых kill через
    KILL_ON_JOB_CLOSE); HANDLE задания закрывается ровно один раз на ЛЮБОМ
    пути (идемпотентный владелец + finally; FIX-05). POSIX — завершение
    ВСЕЙ группы с ограниченным ожиданием и диагностикой (механика R1.2
    сохранена БЕЗ изменений).
    """
    started = time.monotonic()
    lifecycle = _WindowsLifecycle()
    job: Optional[_WindowsJob] = _WindowsJob()
    proc: Optional[subprocess.Popen] = None

    # --- Windows: подготовка контроля ДО spawn (fail-closed) -----------------
    if _IS_WINDOWS:
        adapter = _kernel32()
        if adapter is None:
            lifecycle.mark(_LC_ADAPTER_UNAVAILABLE, ok=False, error="kernel32 adapter недоступен")
            return _infra_fail_result(
                started,
                reason="kernel32 adapter недоступен: контроль процесса невозможен",
                diag={"lifecycle": lifecycle.describe()},
            )
        job = _windows_create_job_pre_spawn()
        if not (job.hjob and job.stage == "created_pre_spawn"):
            lifecycle.mark(_LC_JOB_CREATED, ok=False, error=job.error_message)
            return _infra_fail_result(
                started,
                reason="Job Object не создан/не настроен: набор не запускается (fail-closed)",
                diag={"lifecycle": lifecycle.describe(), "job": job.describe()},
            )
        lifecycle.mark(_LC_JOB_CREATED)

    # --- Spawn (Windows: CREATE_SUSPENDED) ------------------------------------
    try:
        proc = subprocess.Popen(
            list(planned.argv),
            cwd=str(planned.cwd_abs),
            env=child_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            # POSIX: собственная сессия -> Ctrl+C терминала не доставляется
            # дочернему процессу напрямую; runner управляет завершением сам.
            # Windows: параметр игнорируется (нет понятия session); контроль
            # обеспечивает Job Object (см. ниже suspended-последовательность).
            start_new_session=(os.name == "posix"),
            creationflags=_WIN_SPAWN_CREATIONFLAGS,  # 0 на POSIX; CREATE_SUSPENDED на nt
        )
    except BaseException as exc:
        # процесс не создан (или создан частично средствами subprocess, которые
        # сами чистят пайпы); задание закрывается — зависших ресурсов нет
        lifecycle.mark(_LC_PROCESS_CREATED_SUSPENDED, ok=False, error="%s: %s" % (type(exc).__name__, exc))
        job.close()
        raise

    if _IS_WINDOWS:
        lifecycle.mark(_LC_PROCESS_CREATED_SUSPENDED)
        ok, msg = _windows_assign_suspended(job, proc)
        if not ok:
            # отказ назначения: terminate ЕЩЁ НЕ ЗАПУЩЕННОГО процесса
            # (код пользователя не исполнялся) + закрытие задания (владелец)
            term_info = _windows_terminate_suspended(proc)
            lifecycle.mark(_LC_JOB_ASSIGNED, ok=False, error=msg)
            job.close()
            lifecycle.mark(_LC_JOB_CLOSED, ok=bool(job.close_ok), error="" if job.close_ok else "CloseHandle failed")
            return _infra_fail_result(
                started,
                reason="AssignProcessToJobObject отказал: suspended-процесс завершён до исполнения кода",
                diag={
                    "lifecycle": lifecycle.describe(),
                    "job": job.describe(),
                    "suspended_terminated": term_info,
                },
            )
        lifecycle.mark(_LC_JOB_ASSIGNED)

        adapter = _kernel32()
        resume_info: Dict[str, Any] = {"error": "kernel32 adapter недоступен"}
        if adapter is not None:
            resume_ok, resume_info = _windows_resume_primary_process(adapter, proc.pid)
        if adapter is None or not resume_ok:
            term_info = _windows_terminate_suspended(proc)
            lifecycle.mark(_LC_PROCESS_RESUMED, ok=False, error=str(resume_info.get("error", "")))
            job.close()
            lifecycle.mark(_LC_JOB_CLOSED, ok=bool(job.close_ok), error="" if job.close_ok else "CloseHandle failed")
            return _infra_fail_result(
                started,
                reason="ResumeThread отказал: suspended-процесс завершён до исполнения кода",
                diag={
                    "lifecycle": lifecycle.describe(),
                    "job": job.describe(),
                    "resume": resume_info,
                    "suspended_terminated": term_info,
                },
            )
        lifecycle.mark(_LC_PROCESS_RESUMED)
        # далее процесс исполняет пользовательский код УЖЕ ПОД КОНТРОЛЕМ задания

    try:
        try:
            if timeout_sec is not None and timeout_sec > 0:
                stdout, stderr = proc.communicate(timeout=timeout_sec)
            else:
                stdout, stderr = proc.communicate()
        except subprocess.TimeoutExpired:
            diag = _safe_kill_tree(proc, job, lifecycle)
            out2, err2 = _reap_output(proc)
            duration = time.monotonic() - started
            if not diag.get("group_terminated", False):
                warning = (
                    "[RUNNER WARNING] cleanup: завершение группы процессов не подтверждено "
                    "в пределах лимитов; диагностика: %s"
                    % json.dumps(diag, sort_keys=True)
                )
                err2 = ((err2 or "") + "\n" + warning).strip()
            return None, out2, err2, duration
        except KeyboardInterrupt:
            # вторичный отказ cleanup НЕ вытесняет KeyboardInterrupt;
            # cleanup продолжается по шагам, насколько безопасно (R1.4 §7)
            diag = _safe_kill_tree(proc, job, lifecycle)
            _reap_output(proc)
            raise
        except BaseException as exc:
            # неожиданный отказ communicate (например OSError на пайпах):
            # дерево и HANDLE задания не остаются без контроля; исключение
            # ИЗОЛИРУЕТСЯ на уровне набора (R1.4 §7): набор — INFRASTRUCTURE
            # ERROR, runner продолжает остальные наборы и пишет JSON
            diag = _safe_kill_tree(proc, job, lifecycle)
            out2, err2 = _reap_output(proc)
            diag["lifecycle"] = lifecycle.describe()
            diag["primary_exception"] = "%s: %s" % (type(exc).__name__, exc)
            duration = time.monotonic() - started
            warning = (
                "[RUNNER INFRA] неожиданный отказ communicate: дерево завершено, набор "
                "классифицирован INFRASTRUCTURE ERROR; диагностика: %s"
                % json.dumps(diag, sort_keys=True, default=str)
            )
            err2 = ((err2 or "") + "\n" + warning).strip()
            return _INFRA_FAIL_EXIT_CODE, out2, err2, duration
        duration = time.monotonic() - started
        # Штатное завершение: ЯВНАЯ проверка членов задания (никаких скрытых
        # kill) + ЯВНОЕ закрытие HANDLE с диагностикой (R1.3 FIX-02 §3.5)
        err_tail = stderr or ""
        leftover_info = _windows_terminate_job_leftovers(job)
        # R1.4: NO_LEFTOVERS (членов нет, завершение не требовалось) — штатное
        # состояние, предупреждения НЕ порождает (дефект R1.3 на пути
        # нормального завершения закрыт); предупреждение — при членах,
        # завершении, отказе или неподтверждённом состоянии
        if leftover_info is not None and (
            leftover_info.get("termination_status") != "NO_LEFTOVERS"
        ):
            warning = (
                "[RUNNER WARNING] job cleanup: состояние членов задания после выхода "
                "дочернего процесса зафиксировано runner'ом; диагностика: %s"
                % json.dumps(leftover_info, sort_keys=True)
            )
            err_tail = ((err_tail or "") + "\n" + warning).strip()
        job.close()
        lifecycle.mark(_LC_JOB_CLOSED, ok=bool(job.close_ok), error="" if job.close_ok else "CloseHandle failed")
        if not job.close_ok:
            warning = (
                "[RUNNER WARNING] job cleanup: CloseHandle задания завершился отказом "
                "(error=%s); диагностика: %s"
                % (job.close_error, json.dumps(job.describe(), sort_keys=True))
            )
            err_tail = ((err_tail or "") + "\n" + warning).strip()
        return (
            proc.returncode if proc.returncode is not None else -1,
            stdout or "",
            err_tail,
            duration,
        )
    finally:
        try:
            job.close()  # идемпотентно: единственное фактическое закрытие на любом пути
            lifecycle.mark(_LC_JOB_CLOSED, ok=bool(job.close_ok), error="" if job.close_ok else "CloseHandle failed")
        except BaseException as exc:
            lifecycle.mark_cleanup_failed("%s: %s" % (type(exc).__name__, exc))


def _existing_cache_dirs(root: Path) -> List[str]:
    """Read-only обход: существующие кеш-каталоги (НИКОГДА не удаляются runner'ом)."""
    found: List[str] = []
    for dirpath, dirnames, _files in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in list(dirnames):
            if name in ("__pycache__", ".pytest_cache"):
                rel = os.path.relpath(os.path.join(dirpath, name), root)
                found.append(rel.replace(os.sep, "/"))
                if len(found) >= 20:
                    return found
    return found


def _git_head(root: Path) -> Optional[str]:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
        return out.stdout.strip() or None
    except (subprocess.SubprocessError, OSError):
        return None


def _utc_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _default_json_out() -> Path:
    """Дефолтный путь JSON-отчёта: ВНЕ репозитория (system temp).

    Имя содержит метку времени UTC и PID: повторные прогоны не перезаписывают
    друг друга; старые отчёты никогда не удаляются runner'ом; в рабочем дереве
    репозитория не создаётся мусора (R1 B5).
    """
    base = Path(tempfile.gettempdir()) / DEFAULT_JSON_DIRNAME
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    return base / ("regression_report_%s_pid%d.json" % (stamp, os.getpid()))


def execute_plan(
    plan: Sequence[PlannedSuite],
    skipped_suites: Sequence[Suite],
    *,
    repo_root: Path,
    runner_argv: Sequence[str],
    include_legacy: bool,
    exec_fn: ExecFn = default_exec_fn,
    json_out: Optional[Path] = None,
    suite_timeout_sec: float = DEFAULT_SUITE_TIMEOUT_SEC,
    drift_summary: Optional[Dict[str, Any]] = None,
    stream: Any = None,
) -> RunReport:
    """Последовательный запуск наборов; сбор результатов продолжается после отказа.

    Один зависший набор не блокирует прогон: per-suite timeout завершает
    его дерево процессов и помечает TIMEOUT; последующие наборы выполняются
    штатно (R1 B2). Timeout/Interrupt/Collection Error/Infra никогда не
    классифицируются как PASS (R1 B6).

    stream=None разрешается в момент вызова (не в момент определения
    функции): подмена sys.stdout тестовыми фикстурами (capsys) обязана
    работать — дефект тестопригодности v1 исправлен (R1 B7).
    """
    if stream is None:
        stream = sys.stdout
    started_utc = _utc_now()
    started_monotonic = time.monotonic()

    python_executable = plan[0].argv[0] if plan else sys.executable
    python_version = "%d.%d.%d" % sys.version_info[:3]
    interpreter_note = ""
    if sys.version_info[:2] != (3, 11):
        interpreter_note = (
            "Базовый Python задания — 3.11; фактический интерпретатор прогона: %s. "
            "Запуск не блокируется (прецедент принятых прогонов), факт фиксируется в отчёте." % python_version
        )

    child_env = os.environ.copy()
    child_env["PYTHONDONTWRITEBYTECODE"] = "1"

    environment_notes: List[str] = []
    caches = _existing_cache_dirs(repo_root)
    if caches:
        environment_notes.append(
            "В рабочем дереве уже существуют кеш-каталоги (runner их НЕ удаляет и НЕ изменяет): "
            + ", ".join(caches)
        )
    environment_notes.append(
        "Политика кеша: PYTHONDONTWRITEBYTECODE=1 и pytest -p no:cacheprovider у дочерних процессов; "
        "новые .pytest_cache/__pycache__ прогоном не создаются."
    )
    environment_notes.append(
        "Политика таймаута: per-suite лимит %.1fs (--suite-timeout); при превышении дерево процессов "
        "набора завершается, набор получает TIMEOUT (не PASS)." % suite_timeout_sec
    )

    results: List[SuiteResult] = []
    interrupted = False
    interrupted_index = -1

    for index, planned in enumerate(plan):
        suite = planned.suite
        effective_timeout = suite.timeout_sec if suite.timeout_sec else suite_timeout_sec
        # WRC-R1 WS-A: фактический floor набора резолвится по платформе
        # запуска (STABLE/LEGACY и PLATFORM_VARIABLE без карты — без изменений;
        # PLATFORM_VARIABLE с картой — значение для текущего os.name).
        suite_floor, floor_platform = resolve_suite_floor(suite)
        base_kwargs: Dict[str, Any] = {
            "suite_id": suite.suite_id,
            "command_argv": planned.argv,
            "command_display": planned.command_display,
            "cwd": suite.cwd,
            "min_expected_passed": suite_floor,
            "timeout_sec": effective_timeout,
            "floor_platform": floor_platform,
        }
        if not planned.target_exists:
            results.append(
                SuiteResult(
                    status=STATUS_NOT_RUN,
                    exit_code=None,
                    duration_sec=None,
                    reason="target_not_found: %s (cwd=%s)" % (suite.target, suite.cwd),
                    **base_kwargs,
                )
            )
            print("[%s] %-24s %s" % (STATUS_NOT_RUN, suite.suite_id, results[-1].reason), file=stream)
            continue

        if interrupted:
            results.append(
                SuiteResult(
                    status=STATUS_NOT_RUN,
                    exit_code=None,
                    duration_sec=None,
                    reason="not_started_after_interrupt",
                    **base_kwargs,
                )
            )
            continue

        print(
            "[%2d/%2d] RUN  %-24s cwd=%s timeout=%.0fs" % (
                index + 1,
                len(plan),
                suite.suite_id,
                suite.cwd,
                effective_timeout,
            ),
            file=stream,
        )
        stream.flush()
        try:
            returncode, stdout, stderr, duration = exec_fn(planned, child_env, effective_timeout)
        except KeyboardInterrupt:
            interrupted = True
            interrupted_index = index
            results.append(
                SuiteResult(
                    status=STATUS_INTERRUPTED,
                    exit_code=None,
                    duration_sec=None,
                    reason="interrupted_by_user (Ctrl+C); дерево процессов набора завершено",
                    **base_kwargs,
                )
            )
            print("[%s] %s прерван пользователем" % (STATUS_INTERRUPTED, suite.suite_id), file=stream)
            continue

        counts, summary_line = parse_pytest_summary(stdout)
        status, reason, min_pass_violation = classify_suite_exit(
            returncode, counts, suite_floor, stdout
        )
        results.append(
            SuiteResult(
                status=status,
                exit_code=returncode,
                duration_sec=round(duration, 3),
                parsed_counts=counts,
                summary_line=summary_line,
                reason=reason,
                stdout_tail=_tail(stdout, STDOUT_TAIL_LINES),
                stderr_tail=_tail(stderr, STDERR_TAIL_LINES),
                min_pass_violation=min_pass_violation,
                **base_kwargs,
            )
        )
        display_line = summary_line or ("exit=%s" % returncode)
        if status != STATUS_PASS and reason:
            display_line = "%s | %s" % (display_line, reason[:120])
        print(
            "[%s] %-24s %s (%.2fs)"
            % (status, suite.suite_id, display_line, duration),
            file=stream,
        )

    for suite in skipped_suites:
        results.append(
            SuiteResult(
                suite_id=suite.suite_id,
                status=STATUS_SKIP,
                exit_code=None,
                duration_sec=None,
                command_argv=(),
                command_display="",
                cwd=suite.cwd,
                reason=suite.exclude_reason or "not_selected",
                min_expected_passed=suite.min_expected_passed,
            )
        )

    pass_n = sum(1 for r in results if r.status == STATUS_PASS)
    fail_n = sum(1 for r in results if r.status == STATUS_FAIL)
    timeout_n = sum(1 for r in results if r.status == STATUS_TIMEOUT)
    not_run_n = sum(1 for r in results if r.status == STATUS_NOT_RUN)
    skip_n = sum(1 for r in results if r.status == STATUS_SKIP)
    collection_n = sum(1 for r in results if r.status == STATUS_COLLECTION_ERROR)
    infra_n = sum(1 for r in results if r.status == STATUS_INFRA_ERROR)
    child_interrupted_n = sum(1 for r in results if r.status == STATUS_INTERRUPTED)
    min_pass_violations = sum(1 for r in results if r.min_pass_violation)
    selected_n = len(plan)
    all_passed = bool(
        fail_n == 0
        and not_run_n == 0
        and timeout_n == 0
        and collection_n == 0
        and infra_n == 0
        and child_interrupted_n == 0
        and selected_n > 0
    )
    if drift_summary:
        all_passed = False  # drift не может выглядеть как чистый PASS

    finished_utc = _utc_now()
    summary: Dict[str, Any] = {
        "selected_total": selected_n,
        "pass": pass_n,
        "fail": fail_n,
        "timeout": timeout_n,
        "not_run": not_run_n,
        "skip": skip_n,
        "collection_error": collection_n,
        "infrastructure_error": infra_n,
        "interrupted_child": child_interrupted_n,
        "interrupted": interrupted,
        "interrupted_at_suite": plan[interrupted_index].suite.suite_id if interrupted_index >= 0 else None,
        "min_pass_violations": min_pass_violations,
        "all_passed": all_passed,
        "duration_sec": round(time.monotonic() - started_monotonic, 3),
    }
    if drift_summary:
        summary["registry_drift"] = drift_summary
    summary["final_status"] = _final_status(summary)

    report = RunReport(
        schema_version=SCHEMA_VERSION,
        started_utc=started_utc,
        finished_utc=finished_utc,
        python_executable=python_executable,
        python_version=python_version,
        interpreter_note=interpreter_note,
        repo_root=str(repo_root),
        git_head=_git_head(repo_root),
        argv=tuple(runner_argv),
        include_legacy=include_legacy,
        suite_timeout_sec=suite_timeout_sec,
        json_out=str(json_out) if json_out is not None else None,
        environment_notes=environment_notes,
        plan=[
            {
                "suite_id": p.suite.suite_id,
                "role": p.suite.role,
                "target": p.suite.target,
                "cwd": p.suite.cwd,
                "purpose": p.suite.purpose,
                "in_default_regression": p.suite.in_default_regression,
                "min_expected_passed": p.suite.min_expected_passed,
                "floor_class": p.suite.floor_class,
                "platform_min_expected_passed": (
                    dict(p.suite.platform_min_expected_passed)
                    if p.suite.platform_min_expected_passed is not None
                    else None
                ),
                "timeout_sec": p.suite.timeout_sec if p.suite.timeout_sec else suite_timeout_sec,
                "target_exists": p.target_exists,
                "command_argv": list(p.argv),
                "command_display": p.command_display,
            }
            for p in plan
        ],
        results=results,
        summary=summary,
    )

    if json_out is not None:
        _write_json_report(report, json_out, stream=stream)

    _print_summary(report, stream=stream)
    return report


def _final_status(summary: Dict[str, Any]) -> str:
    """Однозначный итоговый статус (R1 B6). Регламент переходов:
    INTERRUPTED > REGISTRY DRIFT > REPORT ERROR > suite-level провалы > PASS.
    (REPORT ERROR присваивается после попытки записи JSON и может
    переопределить значение здесь — см. _write_json_report.)
    """
    if summary.get("interrupted"):
        return "INTERRUPTED"
    if summary.get("registry_drift"):
        return "REGISTRY DRIFT"
    return "PASS" if summary.get("all_passed") else "FAIL"


def _write_json_report(report: RunReport, json_out: Path, *, stream: Any) -> Optional[str]:
    """Атомарная запись JSON-отчёта; ошибка записи НЕ маскирует результат.

    При невозможности записи: summary.report_error=True, final_status
    переводится в REPORT ERROR, консоль получает точную диагностику;
    report_exit_code вернёт EXIT_REPORT_ERROR — «невозможность записи
    отчёта не скрывает реальную ошибку» и «нет ложного PASS при ошибке
    записи» (R1 B5/B6).
    """
    payload = json.dumps(report.to_json_dict(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    try:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = json_out.with_suffix(json_out.suffix + ".tmp")
        tmp_path.write_text(payload, encoding="utf-8")
        os.replace(tmp_path, json_out)
    except OSError as exc:
        report.summary["report_error"] = True
        report.summary["report_error_message"] = "%s: %s" % (type(exc).__name__, exc)
        report.summary["final_status"] = "REPORT ERROR"
        print(
            "ОШИБКА ЗАПИСИ JSON-ОТЧЁТА (%s): %s\nРезультат прогона НЕ зафиксирован как PASS "
            "(exit=%d). Полная сводка ниже — только на консоли." % (
                json_out,
                report.summary["report_error_message"],
                EXIT_REPORT_ERROR,
            ),
            file=stream,
        )
        return report.summary["report_error_message"]
    print("JSON-отчёт: %s" % json_out, file=stream)
    return None


def _print_summary(report: RunReport, *, stream: Any) -> None:
    print("", file=stream)
    print("=== СВОДКА REGRESSION ===", file=stream)
    for r in report.results:
        if r.status in (STATUS_PASS, STATUS_FAIL) and r.summary_line:
            counts = r.summary_line
        elif r.status in (STATUS_NOT_RUN, STATUS_SKIP) and r.reason:
            counts = r.reason[:100]
        elif r.reason:
            counts = r.reason[:100]
        else:
            counts = ""
        print("  %-22s %-28s %s" % (r.status, r.suite_id, counts), file=stream)
    s = report.summary
    print(
        "ИТОГО: selected=%d  PASS=%d  FAIL=%d  TIMEOUT=%d  NOT RUN=%d  SKIP=%d  "
        "COLL.ERR=%d  INFRA=%d  INTERRUPTED(child)=%d  ->  %s"
        % (
            s["selected_total"],
            s["pass"],
            s["fail"],
            s["timeout"],
            s["not_run"],
            s["skip"],
            s["collection_error"],
            s["infrastructure_error"],
            s["interrupted_child"],
            s["final_status"],
        ),
        file=stream,
    )
    if s.get("min_pass_violations"):
        print(
            "ВНИМАНИЕ: нарушений минимального прохода (min_expected_passed): %d" % s["min_pass_violations"],
            file=stream,
        )
    if s.get("registry_drift"):
        print(
            "ВНИМАНИЕ: registry drift зафиксирован (new=%d, missing=%d) — результат НЕ эквивалентен "
            "чистой полной регрессии." % (
                len(s["registry_drift"].get("new_roots", [])),
                len(s["registry_drift"].get("missing_roots", [])),
            ),
            file=stream,
        )
    if s.get("report_error"):
        print("ВНИМАНИЕ: JSON-отчёт НЕ записан (%s); итог REPORT ERROR." % s.get("report_error_message"), file=stream)
    if report.interpreter_note:
        print("ПРИМЕЧАНИЕ: %s" % report.interpreter_note, file=stream)


def report_exit_code(report: RunReport) -> int:
    """Приоритет кодов возврата: INTERRUPTED(130) > REPORT ERROR(4) > DRIFT(3)
    > all_passed(0) > FAILURES(1)."""
    s = report.summary
    if s.get("interrupted"):
        return EXIT_INTERRUPTED
    if s.get("report_error"):
        return EXIT_REPORT_ERROR
    if s.get("registry_drift"):
        return EXIT_REGISTRY_DRIFT
    if s.get("all_passed"):
        return EXIT_OK
    return EXIT_FAILURES


# --------------------------------------------------------------------------- #
# Registry drift detection (R1 B4)
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class DriftItem:
    kind: str      # new_root | missing_root | excluded_root
    path: str      # путь относительно корня репозитория (POSIX-разделители)
    detail: str


@dataclass
class DriftReport:
    covered_roots: List[str]
    new_roots: List[DriftItem]
    missing_roots: List[DriftItem]
    excluded_roots: List[DriftItem]
    scan_completed: bool
    scan_note: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "covered_roots": list(self.covered_roots),
            "new_roots": [{"path": i.path, "detail": i.detail} for i in self.new_roots],
            "missing_roots": [{"path": i.path, "detail": i.detail} for i in self.missing_roots],
            "excluded_roots": [{"path": i.path, "detail": i.detail} for i in self.excluded_roots],
            "scan_completed": self.scan_completed,
            "scan_note": self.scan_note,
        }

    @property
    def has_drift(self) -> bool:
        return bool(self.new_roots or self.missing_roots)


def _relposix(p: Path, root: Path) -> str:
    return p.relative_to(root).as_posix()


def discover_test_roots(root: Path) -> Tuple[Set[Path], List[DriftItem]]:
    """Discovery тестовых корней: каталоги, НЕПОСРЕДСТВЕННО содержащие тестовые
    файлы по дефолтным шаблонам python_files pytest (test_*.py И *_test.py;
    R1.2 FIX-01 — правило единственно через is_test_filename).

    Возвращает (roots, excluded_hits). Корни под явными исключениями
    возвращаются в excluded_hits с причиной (прозрачность), не в roots.
    Один файл не может быть учтён дважды: проверка — any() по именам одного
    каталога, множество roots исключает дубликаты путей.
    """
    roots: Set[Path] = set()
    excluded_hits: List[DriftItem] = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath)
        rel_posix = _relposix(rel_dir, root)
        # prune: исключённые имена каталогов
        dirnames[:] = [d for d in dirnames if d not in DRIFT_PRUNED_DIR_NAMES]
        # prune: исключённые поддеревья (первый уровень совпадения префикса)
        if any(rel_posix == pre or rel_posix.startswith(pre + "/") for pre, _ in DRIFT_PRUNED_PREFIXES):
            dirnames[:] = []
            continue
        named_exclusion = None
        for name, why in DRIFT_NAMED_EXCLUSIONS:
            if rel_posix == name:
                named_exclusion = why
                break
        has_tests = any(is_test_filename(f) for f in filenames)
        if has_tests:
            # корень репозитория тоже учитывается: test_*.py / *_test.py прямо
            # в корне должны попадать в ручную классификацию, а не оставаться незаметными
            if named_exclusion:
                excluded_hits.append(DriftItem("excluded_root", rel_posix, named_exclusion))
            else:
                roots.add(rel_dir.resolve())
    return roots, excluded_hits


def check_registry_drift(root: Path) -> DriftReport:
    """Сопоставление фактических тестовых корней с покрытием REGISTRY (R1 B4).

    Fail-closed: любой новый корень или отсутствующий зарегистрированный
    корень => has_drift. Состав регрессии runner'ом не изменяется.
    """
    covered: List[Path] = []
    for suite in REGISTRY:
        covered.append((root / suite.cwd / suite.target).resolve())
    covered_resolved = covered

    discovered, excluded_hits = discover_test_roots(root)

    covered_roots_rel: List[str] = []
    missing_roots: List[DriftItem] = []
    for suite, cpath in zip(REGISTRY, covered_resolved):
        covered_roots_rel.append(_relposix(cpath, root) if cpath.exists() else _relposix(cpath, root))
        if not cpath.exists():
            missing_roots.append(
                DriftItem(
                    "missing_root",
                    _relposix(cpath, root),
                    "зарегистрированный корень набора %s отсутствует (удалён или переименован)" % suite.suite_id,
                )
            )

    new_roots: List[DriftItem] = []
    for droot in sorted(discovered):
        is_covered = any(droot == cpath or cpath in droot.parents for cpath in covered_resolved if cpath.exists())
        if not is_covered:
            new_roots.append(
                DriftItem(
                    "new_root",
                    _relposix(droot, root),
                    "тестовый корень не покрыт реестром REGISTRY — требуется ручная классификация владельцем",
                )
            )

    return DriftReport(
        covered_roots=covered_roots_rel,
        new_roots=new_roots,
        missing_roots=missing_roots,
        excluded_roots=excluded_hits,
        scan_completed=True,
    )


def _print_drift(drift: DriftReport, *, stream: Any, mode: str) -> None:
    print("", file=stream)
    print("=== REGISTRY DRIFT CHECK (%s) ===" % mode, file=stream)
    print("Зарегистрированные корни покрытия: %d" % len(drift.covered_roots), file=stream)
    for item in drift.missing_roots:
        print("  [MISSING] %-50s %s" % (item.path, item.detail), file=stream)
    for item in drift.new_roots:
        print("  [NEW]     %-50s %s" % (item.path, item.detail), file=stream)
    for item in drift.excluded_roots:
        print("  [EXCLUDED] %-49s %s" % (item.path, item.detail), file=stream)
    if drift.has_drift:
        print(
            "РЕЗУЛЬТАТ: DRIFT (%d new, %d missing). Без --allow-registry-drift регрессия не запускается. "
            "Состав регрессии runner'ом не изменяется — классификация новых корней выполняется владельцем." % (
                len(drift.new_roots),
                len(drift.missing_roots),
            ),
            file=stream,
        )
    else:
        print("РЕЗУЛЬТАТ: OK — расхождений между фактическими тестовыми корнями и реестром нет.", file=stream)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def _print_plan(plan: Sequence[PlannedSuite], skipped: Sequence[Suite], *, verbose: bool, stream: Any) -> None:
    mode = "DRY-RUN (точные команды, без запуска)" if verbose else "ПЛАН запуска"
    print("=== %s ===" % mode, file=stream)
    for p in plan:
        marker = "" if p.target_exists else "  [ОТСУТСТВУЕТ: %s]" % p.target_abs
        eff_timeout = p.suite.timeout_sec if p.suite.timeout_sec else DEFAULT_SUITE_TIMEOUT_SEC
        # WRC-R1 WS-A: для наборов с картой платформенных floors показывается
        # резолвленный floor текущей платформы и вся карта (прозрачность).
        platform_note = ""
        floor_value = p.suite.min_expected_passed
        if p.suite.platform_min_expected_passed:
            floor_value, _ = resolve_suite_floor(p.suite)
            platform_note = " платформы:%s" % ",".join(
                "%s=%d" % (k, v) for k, v in sorted(p.suite.platform_min_expected_passed.items())
            )
        print(
            "[%s] %-28s cwd=%s floor=%d[%s]%s timeout=%.0fs%s" % (
                p.suite.role,
                p.suite.suite_id,
                p.suite.cwd,
                floor_value,
                p.suite.floor_class,
                platform_note,
                eff_timeout,
                marker,
            ),
            file=stream,
        )
        print("      purpose: %s" % p.suite.purpose, file=stream)
        if verbose:
            print("      argv:    %s" % (list(p.argv),), file=stream)
            print("      command: %s" % p.command_display, file=stream)
    for s in skipped:
        print("[SKIP] %-28s reason: %s" % (s.suite_id, s.exclude_reason or "not_selected"), file=stream)
    print(
        "Всего наборов в реестре: %d; выбрано: %d; SKIP: %d" % (len(REGISTRY), len(plan), len(skipped)),
        file=stream,
    )


def _resolve_json_out(args: argparse.Namespace) -> Tuple[Optional[Path], Optional[str]]:
    """Разрешение пути JSON-отчёта (R1 B5).

    Явный --json-out: перезапись существующего файла требует
    --overwrite-report (защита пользовательских отчётов). Без --json-out:
    путь ВНЕ репозитория (system temp, имя с временем+PID).
    Возвращает (path, error_message).
    """
    if args.json_out:
        path = Path(args.json_out).expanduser().resolve()
        if path.exists() and not args.overwrite_report:
            return None, (
                "JSON-отчёт по пути %s уже существует; перезапись пользовательских отчётов "
                "без явного разрешения запрещена. Повторите с --overwrite-report или укажите новый путь." % path
            )
        return path, None
    return _default_json_out(), None


def _write_drift_fallback_evidence(
    drift: DriftReport,
    *,
    error_message: str,
    requested_path: Path,
    root: Path,
    runner_argv: Sequence[str],
    base_dir: Optional[Path] = None,
) -> Optional[str]:
    """Fallback-evidence при неудаче основной записи drift-отчёта (R1.2 FIX-03).

    Тот же состав фактов (kind, registry_drift.to_dict(), final_status) плюс
    аддитивные поля report_error/report_error_message/requested_path —
    в system temp (%TEMP%/samsung_v4_regression_reports/), чтобы факты drift
    не терялись вместе с несостоявшейся записью. Возвращает путь или None
    (недоступность fallback печатается вызывающим кодом и не скрывается).
    base_dir — точка внедрения каталога для тестов (реальная запись,
    не mock); по умолчанию — system temp по политике Runner.
    """
    payload = {
        "schema_version": SCHEMA_VERSION,
        "kind": "registry_drift",
        "started_utc": _utc_now(),
        "repo_root": str(root),
        "runner_argv": list(runner_argv),
        "registry_drift": drift.to_dict(),
        "final_status": "REGISTRY DRIFT",
        "report_error": True,
        "report_error_message": error_message,
        "requested_path": str(requested_path),
    }
    if base_dir is not None:
        base = Path(base_dir)
    else:
        base = Path(tempfile.gettempdir()) / DEFAULT_JSON_DIRNAME
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    fallback_path = base / ("registry_drift_%s_pid%d.json" % (stamp, os.getpid()))
    try:
        fallback_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = fallback_path.with_suffix(fallback_path.suffix + ".tmp")
        tmp_path.write_text(
            json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp_path, fallback_path)
        return fallback_path
    except OSError:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass  # мусор от неудачного tmp не маскирует исходную ошибку — она уже доложена
        return None


def _write_drift_only_report(
    drift: DriftReport,
    *,
    root: Path,
    runner_argv: Sequence[str],
    json_out: Path,
    stream: Any,
    fallback_base_dir: Optional[Path] = None,
) -> Optional[str]:
    """JSON-фиксация drift при отказе запуска (fail-closed evidence).

    R1.2 FIX-03: возвращает None при успехе либо точное сообщение об ошибке
    записи. Сообщение «JSON-отчёт (registry drift): …» печатается ТОЛЬКО
    после фактической записи (os.replace). При неудаче — исходная ошибка
    не скрывается, счётчики и факт drift повторяются в консоли, выполняется
    попытка fallback-сохранения evidence в system temp.
    """
    payload = {
        "schema_version": SCHEMA_VERSION,
        "kind": "registry_drift",
        "started_utc": _utc_now(),
        "repo_root": str(root),
        "runner_argv": list(runner_argv),
        "registry_drift": drift.to_dict(),
        "final_status": "REGISTRY DRIFT",
    }
    tmp_path = json_out.with_suffix(json_out.suffix + ".tmp")
    try:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.write_text(
            json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp_path, json_out)
    except OSError as exc:
        message = "%s: %s" % (type(exc).__name__, exc)
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass  # не маскирует message: исходная ошибка доложена ниже
        print("ОШИБКА ЗАПИСИ JSON-ОТЧЁТА (%s): %s" % (json_out, message), file=stream)
        print(
            "REGISTRY DRIFT сохраняется как факт: new=%d, missing=%d (полный список выше)."
            % (len(drift.new_roots), len(drift.missing_roots)),
            file=stream,
        )
        fallback_path = _write_drift_fallback_evidence(
            drift,
            error_message=message,
            requested_path=json_out,
            root=root,
            runner_argv=runner_argv,
            base_dir=fallback_base_dir,
        )
        if fallback_path is not None:
            print("fallback-evidence записана: %s" % fallback_path, file=stream)
        else:
            print(
                "fallback-evidence также не записана — drift-факты доступны только в консоли.",
                file=stream,
            )
        return message
    print("JSON-отчёт (registry drift): %s" % json_out, file=stream)
    return None


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="run_regression.py",
        description="HE-P16 T-0 (R1) regression runner (каждый набор — отдельный pytest-процесс; timeout; drift; min-pass).",
    )
    parser.add_argument("--list", action="store_true", help="показать план запуска и выйти (ничего не запускает)")
    parser.add_argument("--dry-run", action="store_true", help="показать точные команды без запуска")
    parser.add_argument(
        "--include-legacy",
        action="store_true",
        help="добавить LEGACY-набор candidate (известные environmental отказы; FAIL не маскируется)",
    )
    parser.add_argument(
        "--json-out", default=None, help="путь JSON-отчёта (по умолчанию ВНЕ репозитория: system temp, время+PID)"
    )
    parser.add_argument(
        "--overwrite-report",
        action="store_true",
        help="разрешить перезапись существующего --json-out (защита пользовательских отчётов)",
    )
    parser.add_argument(
        "--suite-timeout",
        type=float,
        default=DEFAULT_SUITE_TIMEOUT_SEC,
        help="лимит времени одного набора в секундах (дефолт %.0f; при превышении статус TIMEOUT, дерево процессов завершается)" % DEFAULT_SUITE_TIMEOUT_SEC,
    )
    parser.add_argument(
        "--allow-registry-drift",
        action="store_true",
        help="запустить regression несмотря на registry drift (диагностика; итог всё равно не чистый PASS, exit=3)",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.list and args.dry_run:
        print("Флаги --list и --dry-run взаимоисключающие.", file=sys.stderr)
        return EXIT_USAGE

    if args.suite_timeout <= 0:
        print("ОШИБКА ИСПОЛЬЗОВАНИЯ: --suite-timeout должен быть положительным числом секунд.", file=sys.stderr)
        return EXIT_USAGE

    try:
        root = detect_repo_root()
    except RegressionConfigError as exc:
        print("ОШИБКА КОНФИГУРАЦИИ: %s" % exc, file=sys.stderr)
        return EXIT_USAGE

    python_executable = sys.executable

    # R1 B4: drift-проверка выполняется ВСЕГДА (в т.ч. в --list/--dry-run как предупреждение)
    drift = check_registry_drift(root)

    selected, skipped = select_suites(include_legacy=args.include_legacy)
    try:
        plan = build_plan(root, selected, python_executable)
    except RegressionConfigError as exc:
        print("ОШИБКА КОНФИГУРАЦИИ: %s" % exc, file=sys.stderr)
        return EXIT_USAGE

    if args.list or args.dry_run:
        _print_plan(plan, skipped, verbose=args.dry_run, stream=sys.stdout)
        if drift.has_drift:
            _print_drift(drift, stream=sys.stdout, mode="просмотр")
            print(
                "ПРИМЕЧАНИЕ: при запуске regression drift приведёт к отказу (exit=%d) без --allow-registry-drift."
                % EXIT_REGISTRY_DRIFT,
                file=sys.stdout,
            )
        return EXIT_OK

    if drift.has_drift and not args.allow_registry_drift:
        _print_drift(drift, stream=sys.stdout, mode="пре-запуск")
        json_out_path, resolve_err = _resolve_json_out(args)
        if resolve_err:
            print("ОШИБКА ИСПОЛЬЗОВАНИЯ: %s" % resolve_err, file=sys.stderr)
            return EXIT_USAGE
        report_error = None
        if json_out_path is not None:
            report_error = _write_drift_only_report(
                drift, root=root, runner_argv=tuple(sys.argv), json_out=json_out_path, stream=sys.stdout
            )
        if report_error is not None:
            # R1.2 FIX-03: ошибка записи обязательного отчёта имеет однозначный
            # приоритет — итоговый статус REPORT ERROR, а не REGISTRY DRIFT
            print(
                "ИТОГ: REGISTRY DRIFT (regression не запускался, fail-closed) "
                "+ ОШИБКА СОХРАНЕНИЯ ОТЧЁТА -> итоговый статус REPORT ERROR (exit=%d)."
                % EXIT_REPORT_ERROR,
                file=sys.stdout,
            )
            return EXIT_REPORT_ERROR
        print("ИТОГ: REGISTRY DRIFT — regression не запускался (fail-closed).", file=sys.stdout)
        return EXIT_REGISTRY_DRIFT

    json_out_path, resolve_err = _resolve_json_out(args)
    if resolve_err:
        print("ОШИБКА ИСПОЛЬЗОВАНИЯ: %s" % resolve_err, file=sys.stderr)
        return EXIT_USAGE

    drift_summary: Optional[Dict[str, Any]] = drift.to_dict() if drift.has_drift else None

    report = execute_plan(
        plan,
        skipped,
        repo_root=root,
        runner_argv=tuple(sys.argv),
        include_legacy=args.include_legacy,
        exec_fn=default_exec_fn,
        json_out=json_out_path,
        suite_timeout_sec=args.suite_timeout,
        drift_summary=drift_summary,
    )
    return report_exit_code(report)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(EXIT_INTERRUPTED)
