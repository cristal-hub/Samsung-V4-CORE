# conftest.py — ИНДЕПЕНДЕНТ-АУДИТ 03R1 (вне репозитория).
# Готовит sys.path на ИЗОЛИРОВАННУЮ копию репозитория с наложенной
# review-поставкой 03R1. Никаких модификаций исходников.
import os
import sys

REPO = "/home/z/my-project/work/isolated/Samsung-V4-CORE"
H2_ROOT = os.path.join(REPO, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
H3_ROOT = os.path.join(REPO, "Samsung_V4_STAGE_H3",
                       "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")
HE_TESTS = os.path.join(REPO, "historical_engine", "tests")

for path in (REPO, H2_ROOT, H3_ROOT, HE_TESTS):
    if path not in sys.path:
        sys.path.insert(0, path)
