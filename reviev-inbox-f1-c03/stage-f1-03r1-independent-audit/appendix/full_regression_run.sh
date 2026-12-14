#!/bin/bash
# full_regression_run.sh — полный доступный regression suite (порядок §9
# задания независимого аудита 03R1). Каждый suite — отдельный pytest-процесс
# со своим rootdir (раскладка репозитория не допускает одного mega-run:
# коллизии имён conftest между пакетами — штатная граница, не дефект).
# PYTHONDONTWRITEBYTECODE=1 исключает артефакт __pycache__ (доказанно
# влияет только на audit_ledger/test_G6_package_composition — см. отчёт).
set -u
REPO=/home/z/my-project/work/isolated/Samsung-V4-CORE
LOGS=/home/z/my-project/work/logs
mkdir -p "$LOGS"
cd "$REPO" || exit 1
export PYTHONDONTWRITEBYTECODE=1

run() {
  local name="$1"; shift
  python -m pytest "$@" -q > "$LOGS/$name.log" 2>&1
  local exit=$?
  local tail_line
  tail_line=$(grep -E "^[0-9]+ (passed|failed)|passed|failed|no tests ran" "$LOGS/$name.log" | tail -1 | head -c 150)
  printf "%-34s EXIT=%-3s %s\n" "$name" "$exit" "$tail_line"
  echo "$exit" > "$LOGS/$name.exit"
}

# 1. Независимый adversarial-набор (вне репозитория)
cd /home/z/my-project/work/adversarial || exit 1
run "01_adversarial" test_independent_audit_03r1.py -v
cd "$REPO" || exit 1

# 2. Тесты Correction 03R1 (поставка)
run "02_delivery_03r1" historical_engine/tests/test_stage_f1_correction03r1_nonbar_witness.py

# 3. Весь historical_engine (с наложенной поставкой 03R1)
run "03_historical_engine_full" historical_engine/

# 4. H.3
run "04_h3" Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests/

# 5. H.2
run "05_h2" Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests/

# 6-7. exit_contracts, exit_glue
run "06_exit_contracts" exit_contracts/
run "07_exit_glue" exit_glue/

# 8. runtime_orchestration
run "08_runtime_orchestration" runtime_orchestration/

# 9-10. virtual_execution, virtual_position
run "09_virtual_execution" virtual_execution/
run "10_virtual_position" virtual_position/

# 11-12. decision_engine, decision_stream
run "11_decision_engine" decision_engine/
run "12_decision_stream" decision_stream/

# 13. signal_interpretation
run "13_signal_interpretation" signal_interpretation/

# 14. risk_gate
run "14_risk_gate" risk_gate/

# 15. audit_ledger
run "15_audit_ledger" audit_ledger/

# 16. execution_audit_glue
run "16_execution_audit_glue" execution_audit_glue/

# 17. Gate-2 pre
run "17_gate2_pre" verification/h7_5_gate2_pre/

# 18. H7.6 R2-R8
for r in h7_6_r2 h7_6_r3 h7_6_r4 h7_6_r5 h7_6_r6 h7_6_r7 h7_6_r8; do
  run "18_$r" "verification/$r/"
done

# 19. Повтор поставки 03R/03/02/carrier/import (смежные delivery-тесты)
run "19_delivery_related" \
  historical_engine/tests/test_stage_f1_correction03r_trusted_parity.py \
  historical_engine/tests/test_stage_f1_correction03_trusted_parity.py \
  historical_engine/tests/test_stage_f1_correction02_payload_parity.py \
  historical_engine/tests/test_stage_f1_carrier_runtime.py \
  historical_engine/tests/test_stage_f1_import_boundaries.py

echo "=== PYTHON / PYTEST ==="
python --version
python -m pytest --version 2>&1 | head -1
