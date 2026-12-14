# F1_03R1_REPRODUCIBILITY.md
# STAGE F1 — CORRECTION 03R1 — ВОСПРОИЗВОДИМОСТЬ НЕЗАВИСИМОГО АУДИТА

## 1. Среда

| Параметр | Значение |
|---|---|
| ОС | Linux 5.10.134 x86_64 (sandbox) |
| Python | 3.12.16 (CPython, Clang 23.1.3) — `/home/z/.venv/bin/python3` |
| pytest | 9.0.2 |
| Python 3.11 | НЕ установлен в среде (не устанавливался; системный Python не менялся) |
| Git | клон https://github.com/cristal-hub/Samsung-V4-CORE |
| HEAD | `0bba1d59076c0898d4178f124818776fea886e74` (локальный == origin/main; проверено `git rev-parse HEAD` / `git rev-parse origin/main`) |

## 2. Топология прогона (изоляция)

```
/home/z/my-project/work/Samsung-V4-CORE/     # НЕТРОНУТЫЙ клон HEAD (эталон SHA)
/home/z/my-project/work/isolated/Samsung-V4-CORE/   # изолированная копия для прогонов
  └── historical_engine/carrier_integration.py      # <- заменён review-версией 03R1
  └── historical_engine/tests/                      # <- добавлены 6 тест-файлов поставки
/home/z/my-project/work/adversarial/         # независимый набор аудитора (ВНЕ репозитория)
  ├── conftest.py                            # sys.path на изолированную копию
  └── test_independent_audit_03r1.py         # 41 кейс A/B/C/D/F/G
/home/z/my-project/work/logs/                # stdout/stderr всех прогонов
/home/z/my-project/scripts/                  # скрипты аудита (SHA, генераторы отчётов)
```

Наложение изолированной копии:
```bash
cp -r Samsung-V4-CORE isolated/
cd isolated/Samsung-V4-CORE
cp reviev-inbox-f1-c03/historical_engine/carrier_integration.py \
   historical_engine/carrier_integration.py
cp reviev-inbox-f1-c03/historical_engine/tests/*.py historical_engine/tests/
```
Контроль: `sha256sum historical_engine/carrier_integration.py` →
`04e378d9…e845` (== SHA review-копии). Tracked-файлы нетронутого клона
HEAD чисты (`git status --porcelain` — пусто по tracked).

## 3. Точные команды (полный порядок §9 задания)

Мастер-скрипт: `/home/z/my-project/scripts/full_regression_run.sh`
(каждый набор — отдельный `python -m pytest -q <suite>` со своим
rootdir; `PYTHONDONTWRITEBYTECODE=1`). Ключевые команды:

```bash
# 1. adversarial (вне репозитория)
cd /home/z/my-project/work/adversarial
python -m pytest test_independent_audit_03r1.py -v
#   -> 41 passed, exit 0   (log: 01_adversarial.log)

# 2. поставка 03R1
cd /home/z/my-project/work/isolated/Samsung-V4-CORE
python -m pytest historical_engine/tests/test_stage_f1_correction03r1_nonbar_witness.py -v
#   -> 12 passed, exit 0   (log: 02_delivery_03r1.log)

# 3. весь historical_engine
python -m pytest historical_engine/ -q          # -> 766 passed, exit 0

# 4-5. H.3 / H.2
python -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests/ -q   # 150 passed
python -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests/ -q                    # 159 passed, 1 skipped

# 6-16. пакеты
python -m pytest exit_contracts/ -q            # 445
python -m pytest exit_glue/ -q                 # 85
python -m pytest runtime_orchestration/ -q     # 85
python -m pytest virtual_execution/ -q         # 312
python -m pytest virtual_position/ -q          # 207
python -m pytest decision_engine/ -q           # 180
python -m pytest decision_stream/ -q           # 62
python -m pytest signal_interpretation/ -q     # 53
python -m pytest risk_gate/ -q                 # 93
python -m pytest audit_ledger/ -q              # 1 failed, 144 (baseline-артефакт)
python -m pytest execution_audit_glue/ -q      # 54, 3 warnings

# 17-18. verification
python -m pytest verification/h7_5_gate2_pre/ -q     # 89
python -m pytest verification/h7_6_r2/ -q            # 108/9
python -m pytest verification/h7_6_r3/ -q            # 259/11
python -m pytest verification/h7_6_r4/ -q            # 218/5
python -m pytest verification/h7_6_r5/ -q            # 128/7
python -m pytest verification/h7_6_r6/ -q            # 106/2
python -m pytest verification/h7_6_r7/ -q            # 82/1
python -m pytest verification/h7_6_r8/ -q            # 39

# 19. смежные delivery
python -m pytest historical_engine/tests/test_stage_f1_correction03r_trusted_parity.py \
  historical_engine/tests/test_stage_f1_correction03_trusted_parity.py \
  historical_engine/tests/test_stage_f1_correction02_payload_parity.py \
  historical_engine/tests/test_stage_f1_carrier_runtime.py \
  historical_engine/tests/test_stage_f1_import_boundaries.py -q    # 131
```

Все stdout/stderr с полными счётчиками — `work/logs/*.log`
(01_adversarial, 02_delivery_03r1, 03_historical_engine_full, 04_h3,
05_h2, pkg_*, 17_gate2_pre, 18_h7_6_r2..r8, 19_delivery_related,
15/15b_audit_ledger*, 20_candidate_baseline). Полное время прогона
всех наборов < 2 минут.

## 4. Protected SHA256 (независимый пересчёт)

```bash
python3 -I /home/z/my-project/scripts/protected_sha_audit.py
# -> MATCH=26/26 MISMATCH=0 UNVERIFIED=0
python3 -I /home/z/my-project/scripts/gen_protected_sha_report.py
# -> формирует F1_03R1_PROTECTED_SHA_AUDIT.txt из фактических данных
```
Логика: parse baseline из корневого `HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt`
(26 записей) + cross-check с таблицей поставки; sha256 фактических
файлов; `git show <commit>:<path>` для byte-verification в трёх
коммитах (a747ab68 C01-baseline, 237f82df C02, 0bba1d59 HEAD).

## 5. Верификационные проверки, выполненные grep/cmp/diff

* `diff reviev-inbox-f1-c03/historical_engine/carrier_integration.py historical_engine/carrier_integration.py` → 1167 строк отличий
  (03R1 live в review-копии; корень на C02).
* `cmp` delivery-тестов vs 03-поставку: 2 файла identical, 2 содержат
  только маркеры «Correction 03R»; маркеры «03R1» — только в новом
  тест-файле (AUD-IND-03).
* `grep -n "_verify_runtime_witness"` в активном корне → 0 (witness
  появился в 03R; в 03-поставке отсутствует).
* `grep "last_price"` в carrier_integration/progression/virtual_integration →
  только запись зеркала (подтверждение blast radius AUD-IND-01).

## 6. Воспроизведение ключевых ручных проверок

```bash
# root cause audit_ledger (baseline-артефакт):
cd /home/z/my-project/work/Samsung-V4-CORE     # чистый клон HEAD
python -m pytest audit_ledger/ -q              # -> 1 failed, 144 passed
find audit_ledger -maxdepth 1 -name __pycache__  # артефакт pytest-импорта
rm -rf audit_ledger/__pycache__
PYTHONDONTWRITEBYTECODE=1 python -m pytest audit_ledger/ -q   # -> 145 passed

# candidate (второй baseline-артефакт, вне списка §9):
python -m pytest candidate/ -q                 # -> ModuleNotFoundError: No module named 'main'

# слоестые reason-коды (probe):
python -I /home/z/my-project/scripts/refusal_codes_probe.py
# A05 CONTOUR_SEQUENCE_CONTINUITY_MISMATCH; A06/A08/D02/F03
#   EventCertificationError/TRACE_RECORD_NOT_FOUND; A10/D03
#   PARITY_RUNTIME_WITNESS_MISMATCH; D08 SINK_OUTCOME_SHAPE_INVALID
#   (в составе набора)
```

## 7. Что необходимо для полного повторения

1. Linux + Python 3.12.x + pytest 9.x (3.11 — отдельно, недоступен).
2. Клон репозитория на HEAD `0bba1d59…` + наложение review-файлов
   из `reviev-inbox-f1-c03/` (точные команды §2).
3. Файлы аудита: `test_independent_audit_03r1.py`, `conftest.py`,
   скрипты `protected_sha_audit.py`, `gen_protected_sha_report.py`,
   `refusal_codes_probe.py`, `full_regression_run.sh`
   (передаются в ZIP аудита как приложения, где применимо).
4. Ожидаемый результат: 41/41 adversarial; 4006 passed / 1 baseline
   failed / 36 skipped (или 4007/0/36 при PYTHONDONTWRITEBYTECODE=1 на
   чистом дереве); SHA 26/26 MATCH.
