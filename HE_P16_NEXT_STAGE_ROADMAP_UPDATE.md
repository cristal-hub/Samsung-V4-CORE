# HE-P16 — NEXT STAGE ROADMAP UPDATE
# Актуализированная последовательность работ после T-0 (задание, Часть 6)

**База:** HEAD `644e58c9753b98855bd98285e73cdd8d92a25267`; F1 (с Corrections 01/02/03/03R1) принят и интегрирован; T-0 runner реализован и верифицирован в этом пакете. Порядок этапов НЕ переносится ради скорости. Документ синхронизирован с: master-roadmap §16/§17 (гейты, параллелизм), HE-P16 спецификация §17 (ациклический порядок), F0 §14 (разбиение Stage F), F1-реестры решений.

**Правило параллелизма:** параллельно могут идти только этапы, не пересекающиеся по контрактам и защищённым поверхностям (master-roadmap §17.3: никогда не менять одни и те же контракты в двух задачах; зависимая задача не стартует до завершения входа).

---

## Этап 1. T-0 — Regression runner — **ЗАВЕРШЁН (этот пакет)**

* Содержание: `scripts/run_regression.py` + `scripts/tests/test_run_regression.py` + отчёт/манифест/лог/self-audit.
* Результат: полный per-package regression 22/22 PASS (3825 passed + 36 skipped + 0 failed, два независимых прогона, exit code 0); candidate — отдельно, честный FAIL 9/549/35 (legacy/environmental, не маскируется); self-test 21/21; exit-code/Ctrl+C/NOT RUN семантика доказана тестами.
* Owner-команды: `py -3.11 scripts/run_regression.py` (полный), `--list`, `--dry-run`, `--include-legacy`; самотест: `py -3.11 -m pytest scripts/tests/test_run_regression.py`.
* Остаточное: ни одного. Отметка окружения: прогон выполнен на Python 3.12.16 (3.11 в среде отсутствует; прецедент принятых прогонов; факт фиксируется в JSON-отчёте).

## Этап 2. F2 — PositionContext composition wiring — **READY / OWNER DECISION REQUIRED**

* Prerequisites: F1 принят; T-0 выполнен; решение владельца F0-OD-A в формулировке досье (`HE_P16_STAGE_F2_PREFLIGHT_AND_DECISION_DOSSIER.md`): Q-1 точка вызова, Q-2 под-вариант аргумента state (рекомендация S-B), Q-4 allowlist диффов.
* Owner decisions: F0-OD-A (Q-1/Q-2/Q-4); до приёмки — Q-3/Q-5/Q-6.
* Изменяемые области: `virtual_execution/composition.py` (~10-15 строк), `historical_engine/virtual_integration.py` (~5-10 строк), новый `historical_engine/tests/test_composition_exit_wiring.py`.
* Protected surfaces: 26-файловый baseline (включая сами изменяемые файлы — до диффа и после диффа SHA пересчитываются; изменение ТОЛЬКО в рамках allowlist, метод Stage E Correction 01 §7); BlockExecutionContext v1 — НИКОГДА; VPM lifecycle; Decision Engine; H.3.
* Acceptance criteria: N-1-тесты T-13..T-18 зелёные; двойной provisioning/вызов после advance — typed refusal; при wiring=None отчёты бит-в-бит идентичны прежним; полный regression runner'ом PASS; SHA-аудит 26 файлов PASS до/после; AST-границы не нарушены.
* Regression requirements: полный прогон runner'ом ≥ текущего объёма (3825+36) + новые F2-тесты; candidate отдельно.
* Rollback: revert диффов двух файлов (проверка SHA против baseline); удаление новых тест-файлов.
* Параллельная работа: F3-подготовка (проект уже есть) — без конфликтов (read-only); durable-persistence-спецификация — без конфликтов (не трогает те же файлы).

## Этап 3. F3 — Post-run parity harness — **READY (design complete) / реализация после F2 или параллельно в своём объёме**

* Prerequisites: F1-инфраструктура корреляции (есть); T-0 (есть); проект протокола — `HE_P16_STAGE_F3_PARITY_ARCHITECTURE_DRAFT.md`.
* Owner decisions: подтверждение схемы отчёта и reason-code словаря (F0-AR-4 — архитектурное, но новая публичная поверхность → ратификация владельцем); решение по остаточным B-4..B-8 (закрывать в F3 или отдельным этапом C04); подтверждение статуса NOT_COLLECTED для позиционных разделов до F2.
* Изменяемые области: только новые файлы (`verification/he_p16_stage_f3/` — parity-харнесс + тесты; прецедент NEW-F из FILE_MAP §12).
* Protected surfaces: все принятые пакеты (read-only); харнесс обязан быть AST-верифицируемым как не-мутирующий.
* Acceptance criteria: см. §12 проекта F3 (два побитово идентичных прогона, typed-refusal-набор зелёный, отчёт выпускается всегда, никакого агрегированного VERIFIED).
* Regression requirements: полный прогон runner'ом PASS; parity-отчёт приложен к поставке с SHA.
* Rollback: удаление новых файлов.
* Параллельная работа: с F2 — да, при независимых allowlist'ах и agreement по parity-разделу position_context (F3 реализует его как заготовку NOT_COLLECTED → VERIFIED после F2); с durable-этапом — нет (пересечение по модели рестарта).

## Этап 4. Exit Family — следующие этапы (подготовка спецификаций к Stage G/H)

* Содержание: ратификация недостающих OD, подготовка allowlist'ов блоков; НЕ реализация.
* Prerequisites: F2 (контекст доступен композиции); F3 (parity-слой доказывает базу); OD-2 финальный mapping; OD-3.
* Owner decisions (блокирующие): **OD-2 финальный mapping** (отображение exit-исходов в bool/indeterminate — до этапа 5); **OD-3** (значения параметров 7 блоков + представление disable + конвенции подсчёта баров: входной бар/начало счёта/граница max_bars/сессии — ВСЕГДА к FR-1 носителю, никогда к sequence — §6.8.2); далее по блокам OD-4 (ATR), OD-5 (trailing), OD-6 (break_even); OD-7 (partial close) — отдельное ТЗ высшего риска, вне основного пути.
* Изменяемые области: пока только документы; затем — allowlist'ы этапов 5-7.
* Acceptance: ратифицированные OD + acceptance-гейты соответствующих этапов.
* Параллельная работа: спецификация ExitResult-wiring (этап 5) может готовиться параллельно с ратификацией OD-3 (но не реализоваться до неё).

## Этап 5. Интеграция ExitResult (Stage F спецификации: exit_result_wiring)

* Prerequisites: этап 4 ратифицирован (OD-2 финальный mapping ОБЯЗАТЕЛЕН — таблица пуста = fail-closed, конструктор адаптера блокирует внедрение — exit_result_adapter.py:299-307); F2.
* Изменяемые области: новый `exit_glue/exit_result_wiring.py` + тесты (allowlist Row F спецификации §16.2); composition НЕ меняется повторно (конверт идёт отдельным каналом — Q-5 досье F2).
* Protected surfaces: Decision Engine/DecisionInput/DecisionResult — НИКОГДА; BlockExecutionContext v1; OD-1 дефолт BLOCKED_EVALUATION сохраняется (PolicyBinding).
* Acceptance: без truthiness/coercion; missing→False запрещён; NO_POSITION ≠ NO_EXIT (если статус ратифицирован); PROTECTIVE_LEVEL_UPDATED никогда не True; пустая таблица недостижима после ратификации; полный regression PASS.
* Rollback: удаление нового файла + revert OD-2-таблицы (данные, не код).
* Параллельная работа: нет по линии block_outputs (строго до этапа 6).

## Этап 6. Первый exit block — `time_exit` (Stage G)

* Prerequisites: этап 5; OD-3 (значение + конвенции); активированный FR-1 носитель в RuntimeState.blocks через F1-контур (прецедент F1) — вопрос Q-3 из досье F2 (подключение контура к композиционному пути) должен быть решён ДО этого этапа.
* Изменяемые области: `exit_blocks/time_exit.py` + fixture-definition + матрица-тесты; каталог — только через публичный promote API.
* Protected surfaces: BarProgressionCodec (Stage E) — формат не меняется; блоки считают бары ТОЛЬКО по носителю (I-4/I-5/I-6/I-7); никаких конвенций в коде блока.
* Acceptance: end-to-end на НЕ-торговой фикстуре: событие→решение→(ордера нет, OD-9 off)→audit RECONCILED; parity-категория 7 (детерминизм оценки) VERIFIED; bars_in_position только из носителя.
* Regression: полный прогон runner'ом PASS.
* Rollback: удаление файлов блока.
* Параллельная работа: D′ (этап 8) может идти параллельно — не пересекаются по контрактам.

## Этап 7. Остальные exit blocks (Stage H)

* Порядок: initial_stop → fixed_target → atr_stop → trailing_stop → break_even; каждый — после своего OD (OD-4/5/6); partial_close — только после отдельного OD-7 ТЗ (PD-5/ED-5 защищены).
* Acceptance/прочее: аналогично этапу 6, per-block.

## Этап 8. Trade Results / Metrics (D′: TC-5/TC-6)

* Prerequisites: позиции существуют в прогонах (после этапа 6 минимум); research-fill решение владельца; OD-9 остаётся OFF.
* Изменяемые области: новые модули результатов/метрик (Row D′); чтение ТОЛЬКО из RECONCILED-журналов.
* Protected surfaces: PnL копируется verbatim (I-10); метрики не пересчитывают PnL (I-11); никакого второго accounting path.
* Acceptance: ledger-summary alignment (G-18/OD-L1); полный regression PASS.
* Параллельная работа: параллельно с этапами 6-7 (независимая ветка от B по спецификации §17.1).

## Этап 9. Research Orchestrator (E′: TC-7 run store + сравнение)

* Prerequisites: этап 8; явное НЕ-пересечение с T-0 (run-store — НЕ функциональность runner'а; master-roadmap §2.5.6).
* Acceptance: multi-run эксперименты, записи неудачных прогонов, сравнения — без торговых решений.
* Параллельная работа: нет до завершения этапа 8.

## Этап 10. Integration Harness (Stage I / Gate F-направление)

* Prerequisites: этапы 6-8; fixture-стратегии над ратифицированным подмножеством.
* Acceptance: полный путь RECONCILED, ноль ордеров при disabled; паритет T-2 (master-roadmap §12.4).
* Параллельная работа: streaming-адаптер (J) — за границами этого roadmap-окна, отдельное решение.

---

## Сводка параллельных дорожек (не создавая конфликтов по одним и тем же контрактам)

| Дорожка A | Дорожка B | Условие параллельности |
|---|---|---|
| F2 (диффы композиции) | F3-подготовка/реализация (новые файлы) | независимые allowlist'ы; раздел position_context согласован заранее |
| Этапы 6-7 (exit blocks) | Этап 8 (D′ результаты) | не пересекаются по контрактам (спецификация §17.1) |
| T-0 (завершён) | всё | runner не входит ни в какие allowlist'ы других этапов |
| durable-persistence-этап (будущий) | F2/F3 | пересечение ТОЛЬКО по модели рестарта — фиксировать в спецификации durable-этапа до старта; strict restore не ослабляется |

**Жёсткие последовательные границы:** этап 5 → этап 6 → этап 7 (общая граница block_outputs); этап 8 → этап 9; F2 → раздел position_context F3-приёмки.

## Owner decisions, требуемые до следующей реализации (сводка)

1. **F0-OD-A** (Q-1/Q-2/Q-4 из досье F2) — блокирует F2.
2. Q-3/Q-5/Q-6 (досье F2) — до приёмки F2; Q-3 также блокирует этап 6.
3. Схема parity-отчёта + reason-коды + решение по B-4..B-8 — блокирует F3-реализацию.
4. OD-2 финальный mapping, OD-3 — блокируют этапы 5-6.
5. OD-4/OD-5/OD-6 — блокируют соответствующие блоки этапа 7; OD-7 — отдельное ТЗ.
