HE-P16 STAGE E CORRECTION 01 — SHA-256 / REGRESSION EVIDENCE
Baseline: 523d99995794e7bd970d0d33030879db83969690 (origin/main)
Method:
  BASELINE_SHA256_MANIFEST_523d999.txt — sha256 of blob content of all
    1059 tracked files at HEAD (git show HEAD:<path>);
  POST_CHANGE_SHA256_MANIFEST.txt — sha256 of working-tree files after
    Correction 01 (same tracked set);
  MANIFEST_DIFF.txt — diff of the two manifests: changed == exactly the
    three allowlist files; added == []; deleted == [];
  REGRESSION_LOGS/ — full pytest logs, one file per package, each run as
    a separate command (Python 3.12.16 / pytest 9.0.2).
Changed files (allowlist):
  exit_contracts/carriers/bar_progression.py
  exit_contracts/carriers/__init__.py
  exit_contracts/tests/test_bar_progression.py
Unchanged allowlist files (byte-identical to baseline):
  exit_contracts/state_document.py
  exit_contracts/tests/test_state_document.py
