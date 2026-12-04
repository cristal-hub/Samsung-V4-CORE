# audit_ledger/tests/conftest.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Конфигурация тестовой среды
# Audit Ledger (прецедент conftest H.6/H.7.0/H.7.1/H.7.2.5/H.7.3).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY /
# READ_ONLY / RESEARCH_ONLY / VIRTUAL_EXECUTION_ONLY.
#
# Bootstrap: поиск корней принятых пакетов и sys.path.insert
# (прецедент virtual_position/tests/conftest.py). Тесты H.7.4
# потребляют ТОЛЬКО публичные API принятых пакетов (журналы слоёв —
# реальные append/all_records/digest протоколы; DecisionJournal H.6 —
# публичный digest-only API); audit_ledger и его зависимости не
# изменяются. Фикстуры не подменяют проверяемую бизнес-логику:
# контролируемые тестовые источники реализуют РЕАЛЬНЫЕ публичные
# протоколы (JournalDigestSource §4 PUBLIC_API; протокол AuditJournal
# AL-2).

from __future__ import annotations

import os
import sys

import pytest

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_AL_ROOT = os.path.dirname(_TESTS_DIR)
_REPO_ROOT = os.path.dirname(_AL_ROOT)
_H2_ROOT = os.path.join(_REPO_ROOT,
                        "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
_H3_ROOT = os.path.join(_REPO_ROOT, "Samsung_V4_STAGE_H3",
                        "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")

for _path in (_REPO_ROOT, _H2_ROOT, _H3_ROOT, _TESTS_DIR):
    if os.path.isdir(_path) and _path not in sys.path:
        sys.path.insert(0, _path)

# Принятые пакеты слоёв (реальные журналы для интеграционных групп B/C/D/E)
import decision_engine  # noqa: F401,E402  (bootstrap + публичный API H.6)
import decision_stream  # noqa: F401,E402  (публичный API H.7.0)
import signal_interpretation  # noqa: F401,E402  (публичный API H.7.1)
import risk_gate  # noqa: F401,E402  (публичный API H.7.2)
import virtual_position  # noqa: F401,E402  (публичный API H.7.3)

import audit_ledger  # noqa: E402


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "infrastructure: только инфраструктурные проверки "
        "(NOT_A_PROFITABLE_STRATEGY)")


# --- общие константы числовых примеров PHASE 1.3 (AUDIT_RECORD_MODEL
# --- §10; IDEMPOTENCY §7) ---------------------------------------------

DECISION_SHA_10 = ("5a51836d2195a6ad164536c364272483badaa7020b983e654703967"
                   "a354c7457")
SIGNAL_SHA_10 = ("fd5a32a8da5153808d725f6185905968cfafe2ff55181f1761b17351c"
                 "96de7f2")
VERDICT_SHA_10 = ("6825790d485f05d89d1e7c8ac416986aa832531f0a19834c49a98a5a"
                  "6a2441f7")
PREV_11_10 = ("6140aebd0097de85f77995d70b55e9ff0549fb6274021f092dbf7aa855757"
              "be3")
DEF_SHA_10 = ("3ed82e32237b44fdd78cfbe2bb4d8a4957eec7801eb1c029aa0ba60468a6"
              "754c")
PROFILE_HASH_10 = ("4777bef92a7915654e30cb0de7ade7027c9b7da83c87ee426d1e320"
                   "4d502e44e")
POSITION_CONFIG_SHA_10 = ("66a7e6515b7327f351bf55d93e6478423fe2c4393b66e170"
                          "5b65bf479f09c00b")
RUN_IDENTITY_SHA_10 = ("f77278cf7ef8783c0dd16c6e30edcd31803171bbaa733e0356c"
                       "841e600e45453")
POSITION_ID_10 = ("a1fbf9a58887f9b8a355e9a2fd0db1c675df78a13f58a6e2b8cfbee6"
                  "311f725f")
TRANSITION_SHA_10 = ("13a3d5928931ad67b6cbc8800cd2658be317bf8bc3ff91ed9d0377"
                     "d6eaa1afea")
RECORD_SHA_10 = ("e4aeb3de009de5ea6880f0f19055cc833588cc900932c013bca7379c9"
                 "20ee7b4")
AUDIT_SHA_A_10 = ("dcaf0c0319f4861017d4233545cffb85b53c5ea36498ae41ee73e79d"
                  "787967fd")
GENESIS_10 = ("fd178e29053b48c2b1306e35afbe67846f9f5d50806ee1bbcd71d74cb68e"
              "62ba")
RECORD_SHA_B2_10 = ("43df46fea2a4bb8a76d0aa87f3a9db0525bdde438af82ae72e9b93"
                    "999fe01405")
AUDIT_SHA_B2_10 = ("482651646e991885952cca45d3b9cddc936f208e04a725696a33b56"
                   "023286c72")
TRANSITION_SHA_C_10 = ("79bc0f93b4092db8e25be2b459c917ff4d5f953ffe22cee61370"
                       "869a52b65e65")
RECORD_SHA_C_10 = ("4836146a4adc6b66add708730725157ab4f2e49cc50a3354ded835e"
                   "55591aad3")
AUDIT_SHA_C_10 = ("54db1d77cd1fcdeb04b431caa8481554f6420abe0487736f90a806905"
                  "85fd7ce")
SCENARIO1_RECORD_SHA = ("b0d314ed637686bb861bef73b34c3b272a1c26bfc6f1c9030d"
                        "85a9d0cc8dad6f")
SCENARIO2_OP_ID_MISMATCH = ("52a4fb21be9dfb26881e5a4b7de623591cf96f4f5a8fa2"
                            "f0ebfc77fedca640ad")
SCENARIO2_3_OP_ID_CHECKPOINT = ("bb71209c50b2cbffed963812538e7bc10c85360ff9"
                                "f80db5d92eaaac9f2a980e")

RID = "rti_demo_a"
RID_B = "rti_demo_b"
RUN_ID = "run_h74_demo"


# --- фикстуры -------------------------------------------------------------

@pytest.fixture()
def run_identity():
    """RunIdentity полного состава AL-1 (PHASE 1.3 §10 fixture)."""
    return audit_ledger.RunIdentity(
        execution_run_id=RUN_ID,
        strategy_id="audit_demo_strategy",
        strategy_version="1.0.0",
        definition_sha256=DEF_SHA_10,
        profile_id="audit_demo_profile",
        profile_version="1.0.0",
        profile_hash=PROFILE_HASH_10,
        config_hash=("1697ac1ed79eb9afebd3580d77b02a575cfb49ca3cc1d547735872"
                     "7dba65d666"),
        passport_sha256=("852b84f54f192f750fa49b9f6bcb2dbfac1f72e78efa8fcd05"
                         "105cea11a3594b"),
        block_catalog_sha256=("ad60ae59610486df07fd33799e446de39d8e6e0c767e6"
                              "d4fe5418dd008f955e6"),
        assembler_version="1.0.0",
        data_source_id="demo_dataset_h74",
    )


@pytest.fixture()
def policy():
    return audit_ledger.AuditOperationPolicy(
        audit_policy_version="ap_v1_demo",
        enabled_layers=audit_ledger.V1_ENABLED_LAYERS)


@pytest.fixture()
def ledger(run_identity, policy):
    return audit_ledger.AuditLedger(run_identity=run_identity, policy=policy)


@pytest.fixture()
def position_journal():
    """РЕАЛЬНЫЙ PositionJournal H.7.3.1 (контролируемое наполнение через
    публичный append)."""
    import virtual_position as vp
    return vp.PositionJournal()


@pytest.fixture()
def reader_journal():
    import decision_stream as ds
    return ds.ReaderJournal()


@pytest.fixture()
def signal_journal():
    import signal_interpretation as si
    return si.SignalJournal()


@pytest.fixture()
def risk_journal():
    import risk_gate as rg
    return rg.RiskJournal()


@pytest.fixture()
def decision_journal():
    """РЕАЛЬНЫЙ DecisionJournal H.6 — внешний digest-only источник."""
    from decision_engine import DecisionJournal
    return DecisionJournal()
