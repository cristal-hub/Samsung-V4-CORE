# HE-P16 R1.4 — OWNER CORRECTION NOTE

**Date:** 2026-12-15  
**Base delivery:** `02e78073acc06d2b23e10b91178aaf749adb81b6`  
**Correction commits:**  
- `ab28e524d7f548221d13e1af7c785f62533bdf24` — W25/W29 rewritten.
- `8f15de239205d79e46d6db7a06eb320a0a6d66b5` — W29 cleanup hardened.
- `00143c58c9f7028a53a3324d46c993b8061bbd55` — W25 made robust to Windows HANDLE value reuse.

## Scope

Only `scripts/tests/test_run_regression.py` and this test-matrix documentation were changed. Production implementation `scripts/run_regression.py`, protected project files, strategy logic, trading logic, thresholds, filters, and parameters were not modified.

## W25 correction

The previous W25 launched an ordinary running process, waited for its PID marker, and only then created/assigned a Job Object. That did not exercise the R1.4 production lifecycle.

The corrected W25 performs five sequential runs through `rr.default_exec_fn`. Each run uses the production path: create/configure Job Object before spawn, `CREATE_SUSPENDED`, assign before `ResumeThread`, timeout termination, accounting confirmation, and Job HANDLE close. A tracking adapter verifies five Job Objects were created, each successfully closed, and no active Job HANDLE remains. It does not assume Windows will allocate a numerically unique HANDLE value after a prior handle is closed; each run's PID is checked dead.

## W29 correction

The previous W29 also started a normal running process before creating and assigning its Job Object.

The corrected W29 creates the Job Object first, starts the process with `CREATE_SUSPENDED`, confirms assignment, and only then resumes the primary thread. It injects one `CloseHandle` failure specifically for that Job HANDLE. It verifies successful Job accounting termination, records `close_ok=False` / error 6, verifies the process is dead, and finally closes the still-open real HANDLE through the original kernel32 adapter. The test's own finally block also reaps the process and closes resources if an earlier assertion fails.

## Verification status

- Static source review: completed for the rewritten W25/W29 blocks.
- Windows API acceptance: **NOT RUN** in this environment. These two tests remain Windows-only and must be executed on the owner's Windows 10/11 machine.
- Full regression after correction: **NOT RUN** here. Previous R1.4 Linux regression numbers predate these test edits and must not be represented as post-correction results.
- Protected source and production implementation were not edited by these correction commits.
- No ZIP is expected in the repository: the ZIP is a delivery/transfer format and is unpacked by the owner before uploading the contents.

## Current acceptance

R1.4 remains **PARTIAL — WINDOWS ACCEPTANCE NOT RUN** until the corrected tests and full regression are run on the target environment. This note supersedes the earlier W25/W29 descriptions in the original R1.4 delivery report.
