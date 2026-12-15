#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HE-P16 R1.2 — read-only сверка защищённых файлов (FIX-05).

Контрольные точки:
  A. Принятый 26-эталон F1: HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt (in-repo)
  C. R1-манифест §2: HE_P16_R1_SHA256_MANIFEST.txt §2 (28 файлов, коммит 654796da)
  D. Дерево коммита задания R1.1 654796da (git show)
  W. Текущее рабочее дерево (фактические файлы)

Скрипт НИЧЕГО не изменяет; выводит таблицу и итог.
"""
import hashlib
import subprocess
import sys
from pathlib import Path

REPO = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/home/z/my-project/Samsung-V4-CORE")
R1_COMMIT = "654796daab5bdfe850568863944b06957d75f703"

# 28 файлов из HE_P16_R1_SHA256_MANIFEST.txt §2 (in-repo, загружен владельцем)
MANIFEST_28 = {
    "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/blocks.py": "d36b71af6f217c32b020fee56331897eaae8decb5c23b9338ee75451f77b7800",
    "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/events.py": "d0d6d1197ea4e03f0a98dcee9a4237e814372ec72f129bf6e67a45d590b6df19",
    "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/identity.py": "1a00ca776300017f76ec77fa99d98f4a8245165d7ac87fd96dcf2819efda7e5b",
    "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/instance.py": "f614a0d38be184595c2581559fb6f051b59f4e14a95e7832584b3c05bc1770fb",
    "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/persistence.py": "17a19bef5cb2a49e467bbe98fc9167728ba2a1b2ac8a35523323deadd10175ed",
    "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/state.py": "312dd9aa8511dfb6de89a1278151ad339a2aba118199c4b462c34c427d3225a6",
    "decision_engine/decision_engine.py": "a4e3f529cc7f5ec716d3b65b0f9a3d742e250a067681e0d82031a4cab82a404d",
    "decision_engine/decision_input.py": "d09ab8f688a868545c4fa75dbc9f8e48227006f6351c1cd2905308327aacd8b2",
    "exit_contracts/__init__.py": "49df5b767907fc9ee450fb79e77acb3bd465f2f9ee0cd76ad5c1e553c310f9a0",
    "exit_contracts/carriers/__init__.py": "38dd4aed6fbf3d711f66078686ef7cc41c081d4962a516e644140aca69181506",
    "exit_contracts/carriers/bar_progression.py": "b955e9af2cc67d0a63c199be970d1fa9ceb0289d4b1bb0d3de58557dd6959e7e",
    "exit_contracts/errors.py": "1333662a91009ed2cb1d38e8891f40432b55f8d77f70ffd1ace2c86a63e4894b",
    "exit_contracts/exit_result.py": "ff6779ac086aa64df85a7a94d64d122e5c744b98652ef4c5f072d400e913bfd8",
    "exit_contracts/exit_result_adapter.py": "7d7b18e22200df6cd50be3dba4e58a8dad8e21299e312d14902e3c05a611ab45",
    "exit_contracts/historical_context.py": "d934467f7e474f289aa4f91d33930f22527d7f466913442c18087bc9b5f8a93f",
    "exit_contracts/position_context.py": "2ab83d2238a7f25b503d75c4595a4be0d732aa1efb6a0868462ee51816b42be9",
    "exit_contracts/providers/__init__.py": "ddbda3ce22b882b4132f2ea5768de0c5878ee5dff57d3080f36ed37d85c1654e",
    "exit_contracts/providers/historical_context_provider.py": "7de69a7449739c524160c94e1c64f706c5005ca7624b3b5899b6ce88eeab0d3f",
    "exit_contracts/providers/position_context_provider.py": "4f6a124b37a9ef51ae0de59308853cc875d1580eaf95a9827a970104da5c953e",
    "exit_contracts/state_document.py": "59a35434972eeabfbe4d8c1203f30268f3a7704d212a6317f09a06a856acee9b",
    "exit_contracts/versioning.py": "29d24eb8852a1821e407b0e32bd81ef0393cca83bf099447297b93515431f200",
    "exit_glue/historical_context_wiring.py": "c91d468877434e97b938fef7d7805ec66f3f37043a42d62e0d6a39f0bdc4ec3c",
    "exit_glue/position_context_wiring.py": "ccf8726f14997256134bbb7fe81ef3a54b6a286d318e6564e81603bf1e41c62e",
    "historical_engine/carrier_integration.py": "bd1527c9b85c63d0c4e4dfda83ec000d6295488920e7cbf148d4bcffd8f87038",
    "historical_engine/event_certification.py": "333a2b9474c9450df6997d6c6277c46d0ac484141c5f737b9f5edde1dff8a989",
    "historical_engine/event_driver.py": "002d9afd4cd1cded07cdc1dd5a62517550003fddb6d596b3a66a10fc5a5830b8",
    "historical_engine/virtual_integration.py": "f652d5015db6b0f236b7bf6133e489c90cc464f44b2d8243b5630ae80eb4c3d5",
    "virtual_execution/composition.py": "d5b0cb364c21481df44931ebec0f7813de8bcbd66cdcb3191c8ea1ec956daf38",
}


def parse_f1_audit():
    """Формат: PASS  <путь>  <sha-256> (26 строк с PASS)."""
    path = REPO / "HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt"
    out = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        if len(parts) == 3 and parts[0] in ("PASS", "FAIL", "SKIP") and len(parts[2]) == 64:
            out[parts[1]] = parts[2]
    return out


def sha256_file(p):
    h = hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()


def sha256_git(commit, rel):
    r = subprocess.run(["git", "show", "%s:%s" % (commit, rel)], cwd=str(REPO),
                       capture_output=True, timeout=30)
    if r.returncode != 0:
        return None
    return hashlib.sha256(r.stdout).hexdigest()


def main():
    f1 = parse_f1_audit()
    rows = []
    mismatch = missing = 0
    for rel, sha_c in sorted(MANIFEST_28.items()):
        cur = sha256_file(REPO / rel) if (REPO / rel).exists() else None
        git_d = sha256_git(R1_COMMIT, rel)
        sha_a = f1.get(rel)  # None для 2 F1-owned
        statuses = []
        ok = True
        if cur is None:
            statuses.append("MISSING-IN-WORKTREE"); ok = False; missing += 1
        elif sha_c != cur:
            statuses.append("MISMATCH-C-vs-current"); ok = False; mismatch += 1
        if git_d is None:
            statuses.append("MISSING-IN-654796d"); ok = False
        elif git_d != sha_c:
            statuses.append("MISMATCH-C-vs-D"); ok = False
        if rel not in f1:
            statuses.append("F1-owned(нет в 26-эталоне)")
        elif sha_a != sha_c:
            statuses.append("MISMATCH-A-vs-C"); ok = False
        rows.append((rel, sha_a, sha_c, git_d, cur, ("OK" if ok else "|".join(statuses)) + ("" if rel in f1 else " (F1-owned)")))
    print("Файл | 26-эталон(A) | R1-манифест(C) | 654796da(D) | текущее(W) | статус")
    for rel, sha_a, sha_c, git_d, cur, st in rows:
        print("%s | %s | %s | %s | %s | %s" % (
            rel, (sha_a or "-")[:12], sha_c[:12],
            (git_d or "NONE")[:12],
            (cur or "NONE")[:12] if cur else "NONE", st))
    n_ok = sum(1 for r in rows if r[5] == "OK")
    print("ИТОГО: %d файлов; OK=%d; MISMATCH=%d; MISSING=%d; F1-owned=%d" % (
        len(rows), n_ok, mismatch, missing,
        sum(1 for r in rows if "F1-owned" in r[5])))
    print("A(26-эталон) распознано записей: %d" % len(f1))
    return 0 if (mismatch == 0 and missing == 0 and len(rows) == 28) else 1


if __name__ == "__main__":
    sys.exit(main())
