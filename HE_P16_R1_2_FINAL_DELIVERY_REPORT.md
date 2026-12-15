# HE-P16 R1.2 — FINAL DELIVERY REPORT

**Пакет:** HE_P16_R1_2 — ACTUAL SOURCE CORRECTION. Дата: 2026-12-15.
**База:** HEAD `3c0f3fd6fc16790e628e8e5ee175f10bfe66bc76` (origin/main; фактические исходники = поставка R1; заявленные в R1.1 SHA никогда не загружались — доказано в `HE_P16_R1_2_BASELINE_AUDIT.md` §2).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY — соблюдён. Git-операций записи нет: commit/push/merge/rebase/reset/force-push не выполнялись; PR не создавался; история не переписывалась; локальная поставка предназначена для независимой проверки владельцем.

---

## A. SOURCE STATUS

| Файл | Статус | SHA до (HEAD 3c0f3fd) | SHA после | Diff |
|---|---|---|---|---|
| `scripts/run_regression.py` | **MODIFIED** | `8f8d14f6f2aa63ed5048b564b73a598f93069022e576bb168a6ae1fbcece5a72` | `63975a10c03d7e456dd3994f2f14ef3708019e144ffe4dfbb29bd39f5c031143` | +489/−89 (1658 → 2058 строк) |
| `scripts/tests/test_run_regression.py` | **MODIFIED** | `926c2a2a28bee17573a3dfc0100f37053fbc4313ab3b387a6d8901c4a9edcd9b` | `afd17aee199dbcb87a7cdd36a313f7d09081033bbe1a2139084d4daae6a5dac1` | +753/−15 (1403 → 2141 строк; 82 → 124 теста) |

Оба файла физически содержат исправления (привязка FIX → функции: CORRECTION_REPORT §2.1-§2.2); совпадение с прежними SHA исключено.

## B. FIX STATUS

| FIX | Статус | Обоснование |
|---|---|---|
| FIX-01 (обнаружение тестовых файлов) | **PASS** | Оба дефолтных шаблона python_files (`test_*.py`, `*_test.py`) через `is_test_filename()` (fnmatch); без дублей; исключения и границы сохранены; drift на suffix-only корне fail-closed. Тесты: 11 C1, вкл. интеграцию с реальным pytest 9.0.2. Реальное дерево: drift=False |
| FIX-02 (завершение дерева процессов) | **PASS** (POSIX-часть доказана; Windows-часть реализована, приёмка за владельцем) | POSIX: завершение ВСЕЙ группы TERM→bounded wait→KILL→bounded wait→диагностика; сироты-родитель, SIG_IGN-потомок, повторный вызов, отсутствующая группа — 8 POSIX-тестов на реальных деревьях + /proc-обход сирот; бесконечного ожидания нет (10+5с лимиты); Windows: Job Object (TerminateJobObject) первичный + taskkill fallback, 3 Windows-only теста подготовлены (skip на Linux — честно) |
| FIX-03 (ошибка записи отчёта) | **PASS** | Ошибка записи обязательного drift-отчёта → EXIT_REPORT_ERROR (4) с сохранением факта drift в консоли и fallback-evidence в system temp; «успех» печатается только после os.replace; защита перезаписи пользовательских отчётов сохранена (EXIT_USAGE). Тесты: 8 C3 на реальной ФС |
| FIX-04 (политика pass floor) | **PASS** | Модель классов STABLE (22 набора, точные accepted passed, сумма ровно 3825 — подтверждено pre-hardening прогоном R1.2 бит-в-бит) / PLATFORM_VARIABLE (selftest, floor=119 = калибровочный Linux-счётчик; Windows-ожидание 124) / LEGACY (1); SCHEMA_VERSION 3 аддитивно; 9 тестов C4 + policy-тест. Новых произвольных порогов нет — политика следует из in-repo контракта (`HE_P16_R1_1_PASS_FLOOR_POLICY.md` §3/§5) + фактических данных. Ратификация владельцем — OPEN ISSUE №3 |
| FIX-05 (protected baseline provenance) | **CUSTODY GAP** | 28/28 hash-совпадение на 4 контрольных точках (A: 26-эталон F1; C: R1-манифест §2; D: дерево 654796da; W: рабочее дерево) до и после изменений; 0 mismatch / 0 missing. Origin `carrier_integration.py = bd1527c9…` между F1-C02 и R1 не закреплён манифестом — custody gap сохранён честно и передан владельцу (RECONCILIATION §4); 28/28 НЕ объявляется «полностью доказанным» |

## C. TEST STATUS

| Категория | Результат | Детали |
|---|---|---|
| Целевые тесты FIX-01..FIX-04 | **PASS** | 39 новых тестов (C1: 11; C2: 11; C3: 8; C4: 9) + policy-тест; 3 обновлённых; 82 R1-теста сохранены (2 заменены по схеме v3 с сохранением проверяемых инвариантов, строгие проверки не ослаблены) |
| Самотесты (полный набор scripts/tests) | **119 passed, 5 skipped, 0 failed, exit 0** ×3 идентичных прогона | Команда: `python3 -m pytest scripts/tests/test_run_regression.py -q -p no:cacheprovider` (из корня); Python 3.12.16; pytest 9.0.2 |
| Полная регрессия (официальный прогон №1) | **PASS: 23/23, exit 0** | 3944 passed + 41 skipped; production-сумма passed ровно 3825 (бит-в-бит с принятым baseline); min_pass_violations=0 |
| Полная регрессия (подтверждающий прогон №2) | **PASS: 23/23, exit 0** | идентичные счётчики — детерминизм подтверждён |
| Linux | все результаты выше — Linux (песочница) | Python 3.12.16, pytest 9.0.2 |
| Windows | **NOT RUN** (не заявляется выполненным) | целевая среда владельца; 5 Windows-only тестов самотестов + Windows-путь FIX-02 + перерасчёт floors — чек-лист ниже |
| Пропущенные тесты | 5 skip с явной причиной (Windows-only); NOT RUN — 0 | root-зависимые сценарии под euid=0 — честный skip |

Прочие проверки: `--list` (exit 0, floors с классами), `--dry-run` (exit 0), registry drift (False, excluded=[candidate]), candidate из cwd=candidate (9 failed / 549 passed / 35 skipped, exit 1 — бит-в-бит пре-существующее environmental-состояние), protected SHA audit (28/28 до и после), отсутствие изменений вне scope (`git status`).

## D. PROTECTED STATUS

| Показатель | Значение |
|---|---|
| Количество проверенных файлов | 28 (контрольные точки A/C/D/W; сверка до и после изменений) |
| Количество совпадений | 28/28 (26 VERIFIED UNCHANGED + 2 NEWLY PROTECTED F1-owned VERIFIED UNCHANGED) |
| Количество расхождений | 0 HASH MISMATCH |
| Отсутствующих эталонов | 0 BASELINE MISSING |
| Подтверждение отсутствия изменений | ДА: рабочее дерево побайтно идентично до/после по всем 28 файлам; скрипт сверки воспроизводим (`python3 r1_2_protected_audit.py <repo>` — read-only) |
| Custody gap | 1 (процессуальный): `carrier_integration.py = bd1527c9…` между F1-C02 и R1 не закреплён манифестом — честно вынесен владельцу, не скрыт |

## E. DELIVERY STATUS

Список новых файлов R1.2 (все в корне репозитория, без обёрток):

| Файл | Назначение |
|---|---|
| `HE_P16_R1_2_BASELINE_AUDIT.md` | обязательный предварительный аудит (задание §2) |
| `HE_P16_R1_2_CORRECTION_REPORT.md` | реализация FIX-01..05 + доказательства §7 + анализ FIX-04 |
| `HE_P16_R1_2_FINAL_DELIVERY_REPORT.md` | этот отчёт |
| `HE_P16_R1_2_REGRESSION_LOG.txt` | полный журнал проверок |
| `HE_P16_R1_2_PROTECTED_SHA_RECONCILIATION.md` | FIX-05 сверка + custody gap |
| `HE_P16_R1_2_SELF_AUDIT.md` | 13 обязательных вопросов |
| `HE_P16_R1_2_SHA256_MANIFEST.txt` | манифест фактических SHA |
| `HE_P16_R1_2_OPEN_ISSUES.md` | открытые вопросы владельца |

SHA-256 обоих исходников — см. секцию A (и `HE_P16_R1_2_SHA256_MANIFEST.txt`). SHA-256 манифеста — в независимом повторном расчёте ниже; собственный SHA в манифест не включается (самоссылка).

**Подтверждение наличия реальных изменений:** diff 1801 строка; 7 новых функций runner + 39 новых тестов; оба хеша изменены; целевые тесты каждого FIX + полная регрессия ×2 + воспроизводимые SHA — всё приложено.

## F. OPEN ISSUES

Полный перечень с формами решения — `HE_P16_R1_2_OPEN_ISSUES.md`: (1) Windows-acceptance FIX-02; (2) FIX-05 custody gap / формализация 28-манифеста; (3) ратификация floor-значений; (4) L-06 (пре-существующая нестабильность H.6, вне scope). Неподтверждённые утверждения: Windows-поведение FIX-02 не проверялось; full-pass JSON хранится в песочнице поставки (вне git, по политике Runner).

---

## Гейты поставки (все подтверждены фактическими проверками)

| Гейт | Статус |
|---|---|
| G1. Scope: изменены только разрешённые файлы | PASS (`git status --porcelain`) |
| G2. Оба исходника реально изменены (diff + SHA + целевые тесты) | PASS |
| G3. FIX-01..FIX-04 реализованы и протестированы | PASS |
| G4. FIX-05 честная сверка без подмены baseline | PASS (со статусом CUSTODY GAP — по определению задания) |
| G5. Самотесты + полная регрессия ×2 (exit 0, 23/23) | PASS |
| G6. Защищённые файлы побайтно неизменны (28/28 × до/после) | PASS |
| G7. Манифест по факту + независимый повторный расчёт | PASS |
| G8. Windows-приёмка | НЕ ВЫПОЛНЕНО (за владельцем; чек-лист ниже) |

**ИТОГОВЫЙ СТАТУС ПОСТАВКИ: PARTIAL — OWNER DECISION REQUIRED**

Основание: по заданию §8 статус PASS недостижим, пока не подтверждены все обязательные пункты. Подтверждено всё, что проверяемо в Linux-среде (пункты 1-6, 8-10, 12-13 §8 — см. SELF_AUDIT §1); НЕ подтверждены: Windows-приёмка FIX-02 (п. 11 — тесты вне среды) и происхождение одного звена FIX-05 (п. 7 — открытое решение владельца). Оба пункта документированы с конкретными формами решения и не блокируют независимую ревью поставки.

## Windows-чек-лист владельца (acceptance, НЕ выполнялось исполнителем)

1. `py -3.11 scripts/run_regression.py --list` — план с floors `…[STABLE]`, selftest `floor=119[PLATFORM_VARIABLE]`; exit 0.
2. `py -3.11 -m pytest scripts/tests/test_run_regression.py -q` — ожидается **124 passed, 0 skipped** (119 Linux-эквивалент + 5 Windows-only); при 124 passed зафиксировать Windows-счётчик selftest (PLATFORM_VARIABLE: floor 119 остаётся корректным; дельта +5 задокументирована).
3. Timeout-тесты C2 на Windows: `test_c2_windows_job_object_timeout_kills_tree_with_grandchild`, `test_c2_windows_job_object_normal_completion_untouched`, `test_c2_windows_taskkill_fallback_when_job_unavailable` — TerminateJobObject убивает всё дерево; fallback taskkill завершает прямой процесс.
4. Полная регрессия `py -3.11 scripts/run_regression.py` — сверить per-suite passed с CORRECTION_REPORT §4 (таблица floors; единственная ожидаемая платформенная дельта — scripts_selftest).
5. Повторить protected audit 28/28 (`python3 r1_2_protected_audit.py <repo>`).
6. Прогон 3.11-интерпретатором: прецедент принятых прогонов сохраняется (факт фиксируется Runner'ом в JSON).
