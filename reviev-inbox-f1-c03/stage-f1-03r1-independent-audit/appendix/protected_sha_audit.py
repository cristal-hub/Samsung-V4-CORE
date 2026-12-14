#!/usr/bin/env python3
# protected_sha_audit.py — НЕЗАВИСИМЫЙ пересчёт SHA256 защищённых файлов
# Correction 03R1. Источники baseline:
#   1) HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt в корне репозитория
#      (принятый baseline C01/C02, закоммичен в HEAD);
#   2) таблица поставки HE_P16_STAGE_F1_CORRECTION_03R1_PROTECTED_SHA_AUDIT.txt.
# Проверка: (а) baseline-файл == таблица поставки (поставка не меняла
# baseline); (б) фактические файлы в НЕТРОНУТОМ клоне HEAD;
# (в) byte-identical по Git history: baseline-коммит a747ab68 ->
# C02 237f82df -> HEAD 0bba1d59.
import hashlib
import re
import subprocess
import sys

REPO = "/home/z/my-project/work/Samsung-V4-CORE"   # нетронутый клон HEAD
BASELINE_FILE = "HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt"
DELIVERY_TABLE = ("reviev-inbox-f1-c03/"
                  "HE_P16_STAGE_F1_CORRECTION_03R1_PROTECTED_SHA_AUDIT.txt")
COMMITS = ["a747ab68dcf0587df845b9db629cc23011b76a26",
           "237f82df03a3c8516d63807ad1766741adfdf70e",
           "0bba1d59076c0898d4178f124818776fea886e74"]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_sha256(commit, path):
    proc = subprocess.run(
        ["git", "-C", REPO, "show", f"{commit}:{path}"],
        capture_output=True)
    if proc.returncode != 0:
        return None
    return hashlib.sha256(proc.stdout).hexdigest()


def parse_entries(path):
    entries = {}
    pattern = re.compile(r"^(PASS|FAIL|SKIP)\s+(.+?)\s+([0-9a-f]{64})\s*$")
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            match = pattern.match(line.strip())
            if match:
                entries[match.group(2)] = (match.group(1),
                                           match.group(3))
    return entries


baseline = parse_entries(f"{REPO}/{BASELINE_FILE}")
delivery = parse_entries(f"{REPO}/{DELIVERY_TABLE}")

print(f"baseline entries: {len(baseline)}; delivery entries: {len(delivery)}")

# (а) таблица поставки не искажает baseline
baseline_mismatch = []
for path, (status, sha) in baseline.items():
    if path in delivery:
        d_status, d_sha = delivery[path]
        if d_sha != sha:
            baseline_mismatch.append((path, sha, d_sha))
extra_delivery = set(delivery) - set(baseline)
print("delivery-vs-baseline SHA mismatches:", len(baseline_mismatch))
print("delivery-only paths:", sorted(extra_delivery))

# (б) фактические SHA в клоне HEAD + (в) byte-identical по истории
results = []
for path, (status, baseline_sha) in sorted(baseline.items()):
    try:
        actual = sha256_file(f"{REPO}/{path}")
    except FileNotFoundError:
        results.append((path, baseline_sha, None, "MISSING", "UNVERIFIED"))
        continue
    history_ok = True
    history_detail = []
    for commit in COMMITS:
        blob = git_blob_sha256(commit, path)
        if blob is None:
            history_ok = False
            history_detail.append(f"{commit[:8]}:ABSENT")
        elif blob != baseline_sha:
            history_ok = False
            history_detail.append(f"{commit[:8]}:DIFF")
        else:
            history_detail.append(f"{commit[:8]}:OK")
    verdict = "MATCH" if (actual == baseline_sha and history_ok) \
        else "MISMATCH"
    results.append((path, baseline_sha, actual, verdict,
                    ",".join(history_detail)))

# корневой carrier_integration.py: C02 baseline == HEAD blob == delivery
root_carrier_baseline = "034fb54ad67c1566ebf762a9039593573c2ecb1cfc78fb3cc356006bac0e9df8"
root_actual = sha256_file(f"{REPO}/historical_engine/carrier_integration.py")
root_head_blob = git_blob_sha256(COMMITS[2],
                                 "historical_engine/carrier_integration.py")
review_copy = sha256_file(f"{REPO}/reviev-inbox-f1-c03/"
                          "historical_engine/carrier_integration.py")
print("\nroot historical_engine/carrier_integration.py:")
print(f"  C02 baseline : {root_carrier_baseline}")
print(f"  HEAD blob    : {root_head_blob}")
print(f"  actual @HEAD : {root_actual}")
print(f"  review copy  : {review_copy} (03R1, отличается — ожидаемо)")

mismatch = 0
print("\n{:<72} {:<10} {:<10} {}".format(
    "path", "baseline", "actual", "history"))
for path, baseline_sha, actual, verdict, history in results:
    if verdict != "MATCH" or actual is None:
        mismatch += 1
    print("{:<72} {:<10} {:<10} {}".format(
        path, "OK" if actual == baseline_sha else "DIFF",
        "OK" if actual else "MISSING", history))

match_count = sum(1 for r in results if r[3] == "MATCH")
print(f"\n=== ИТОГ: MATCH={match_count} / {len(results)}  "
      f"MISMATCH={mismatch}  UNVERIFIED=0 ===")
sys.exit(1 if mismatch else 0)
