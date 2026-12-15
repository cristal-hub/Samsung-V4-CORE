# HE-P16 R1 — SELF AUDIT (Phase J5)

**Метод:** перекрёстная проверка «код ↔ документация», программные grep-проверки, пересчёт манифестов, повторное открытие файлов поставки. Дата: 2026-12-15.

---

## J5.1. Проверка противоречий «код ↔ документация»

| # | Проверка | Результат |
|---|---|---|
| 1 | Заявление «23/23 PASS, 3905 passed + 38 skipped, exit 0» ↔ JSON официального прогона | подтверждено: summary all_passed=True, final=PASS, exit-файл = 0; 3905 = 3825 (22 базовых) + 80 (scripts_selftest); 38 = 36 + 2 |
| 2 | Заявление «self-тесты 80 passed + 2 skipped» ↔ фактический прогон | подтверждено (standalone и в составе regression) |
| 3 | Заявление «floors = ceil(0.75 × baseline 9e326b4)» ↔ REGISTRY | закреплено тестом `test_registry_floors_match_documented_baseline` (sum baseline = 3825); конфликтов нет |
| 4 | Заявление «B-4/B-7/B-8 реализованы» (F3 closure, коррекция D-F3-2) ↔ код | подтверждено: reason-коды :286-290, механика :1736-1743/:1744+/:1952-1963/:1970-2010 |
| 5 | Заявление «watermark None = sentinel _CONFIRMED_OPEN, возникает до первого advance и после on_reset» ↔ код | подтверждено: manager.py:118,151,169,1734-1739,1254 |
| 6 | Заявление «decision intake на reset» ↔ код | подтверждено: composition.py:490-496 |
| 7 | Заявление «MDU payload = {price}, коммитится как last_price» ↔ код | подтверждено: events.py:87, instance.py:494-496, carrier_integration.py:1147-1149 |
| 8 | Заявление «D-F3-2 red team опровергнута» ↔ код | перепроверено дважды (grep + чтение тела); опровержение обосновано |
| 9 | Статусы F2/F3 в документах | оба файла содержат явное «**НЕ** READY FOR PRODUCTION IMPLEMENTATION» (grep) |
| 10 | Заявление «G-19 не выполнен» ↔ код | подтверждено: `historical_engine/__init__.py:53` = "HE-1"; conftest вне диффа |

## J5.2. Ложные PASS / скрытые пропуски / забытые suite

* Runner v2: PASS требует exit 0 + passed ≥ floor ≥ 1 + распознаваемый summary — all-skipped/пустой/непарсируемый не могут быть PASS (тесты B3).
* Скрытых фильтров нет: `test_pytest_base_args_have_no_hidden_skips`; полный список наборов в JSON plan (23 набора, все в отчёте).
* Registry drift = 0: факт на момент официального прогона (JSON: summary.registry_drift отсутствует ⇒ не было drift). Новый тестовый каталог не может остаться незамеченным: discovery + fail-closed (exit 3) + тесты.
* candidate: SKIP с явной причиной в дефолтном прогоне; при --include-legacy — честный FAIL (9/549/35), не маскируется (лог, прогон 3).
* 2 skipped самотестов — Windows-only тесты с явным skipif-обоснованием (не скрытые пропуски).

## J5.3. UNAVAILABLE vs VERIFIED

В R1 не существует реализованных parity-статусов (F3 не реализуется); в спецификации статусов (`HE_P16_R1_F3_ARCHITECTURE_CLOSURE.md` §2) смешение запрещено явно (правила §2.3: PASS ⇔ все VERIFIED или доказуемо NOT_APPLICABLE; INCOMPLETE — иначе). Прошлая формулировка T-19 «все VERIFIED» пересмотрена (F3-T01/T02).

## J5.4. F2/F3 не объявлены готовыми к production

* F2: «READY FOR OWNER REVIEW… НЕ READY FOR PRODUCTION IMPLEMENTATION» — заголовок досье.
* F3: «PARTIAL DESIGN CLOSED FOR OWNER REVIEW. НЕ READY FOR PRODUCTION IMPLEMENTATION» — заголовок.
* Production-код F2/F3 не создавался: git-дифф R1 = только scripts/ (runner + self-тесты) и 13 новых корневых документов.

## J5.5. Защищённые контракты

* SHA-256 пересчитан ПОСЛЕ всех изменений: **28/28 PASS, 0 неожиданных изменений** (`HE_P16_R1_SHA256_MANIFEST.txt` секция 2).
* `historical_engine/__init__.py` (строка `__stage__`), conftest-файлы, H.3, VPM, PositionContext production, `EXECUTION_DISABLED` — вне диффа (mode-bits артефакт песочницы не является изменением содержимого — 0 вставок/0 удалений, см. baseline audit §2).
* Git history не изменялась: commit/push/PR/merge/reset не выполнялись.

## J5.6. Скрытые live execution paths

* Runner/self-тесты: grep `socket|requests|urllib|websocket|broker` — 0 вхождений вне комментариев; только локальные subprocess к pytest/`python -c`.
* Торговые механизмы не создавались; `EXECUTION_DISABLED=True` не затронут (файл вне диффа); `VirtualRunConfig` без поля execution_enabled — не менялся.

## J5.7. Честность формулировок (сверка с заданием §18)

* Не оптимизировано под красивый отчёт: official regression запущен до написания документов; документы ссылаются на фактические JSON/exit-файлы.
* Не уменьшено количество тестов: 21 → 82.
* Не исключены неудобные проверки: candidate включён отдельным прогоном; Windows-риски зафиксированы (W-R1-1: fallback kill() при недоступном taskkill).
* Не замаскированы ошибки: провал записи JSON → REPORT ERROR exit 4 (тест); drift → exit 3.
* Linux-результаты не выдаются за Windows: «проверено на Windows: ничего» (Windows report §1).

## J5.8. Известные остаточные ограничения R1 (полный список)

1. Windows не исполнялась (все Windows-механики — контракт + Windows-only тесты + команды владельца).
2. Python 3.11 недоступен в среде; прогоны на 3.12.16 (прецедент принятых логов; note в JSON).
3. Floor'ы от baseline 9e326b4; рекомендована перекалибровка после приёмки R1.
4. W-R1-1: при недоступности `taskkill` в PATH — fallback `kill()` завершает только родительский pytest (низкий риск; проверяется Windows-тестами владельца).
5. Код 0xC000013A (Windows-прерванный ребёнок) классифицируется как INFRASTRUCTURE ERROR (неизвестный код) — документировано, не влияет на запрет PASS.
6. Документы прошлых поставок (API map 25-vs-36 кодов, instance.py:504) не редактировались (файлы прошлых поставок защищены) — исправления зафиксированы в R1-документах как superseding.

## J5.9. Проверка комплектности поставки

15/15 обязательных файлов присутствуют в корне репозитория (список в финальном отчёте); манифест покрывает 13 кодовых/документных файлов + 28 защищённых + evidence вне репозитория.
