# SAMSUNG V4 — H7.5 PHASE 2 — CORRECTION A — CORRECTION AUDIT REPORT

**Дата:** 2026-12-06.
**Исполнитель:** GLM (корректирующая поставка ZIP владельцу; commit/push/PR НЕ выполняются).
**Репозиторий:** `cristal-hub/Samsung-V4-CORE`, ветка `main`.
**Характер поставки:** УЗКАЯ корректировка H7.5 Virtual Execution Engine v1 по результатам независимого аудита. H7.5 НЕ переписан; несвязанного рефакторинга НЕТ; утверждённая архитектура (ED-1…ED-31) НЕ изменена.
**Статус:** корректирующая поставка для ПОВТОРНОГО аудита. Принятие H7.5 НЕ заявляется.

---

## 1. Базовая точка и фактический HEAD

| Параметр | Значение |
|---|---|
| Обязательный baseline ТЗ CORRECTION A | `768b0aed45198f02bffd075d6302a53ae0970313` («Add files via upload» — реализация V1, применённая владельцем) |
| Наличие baseline в истории | ПОДТВЕРЖДЕНО (`git log --oneline core/main` → `768b0ae` = HEAD `core/main`; `git rev-parse HEAD` после checkout → `768b0aed…`) |
| Актуальный main после fetch | `git fetch core main` → `baadaa3..768b0ae main -> core/main`; main НЕ продвинулся дальше baseline на момент начала работ |
| Фактический рабочий HEAD | `768b0aed45198f02bffd075d6302a53ae0970313` (detached checkout в чистом clone `Samsung-V4-CORE`) |
| Диффа baseline↔предыдущий (`baadaa3..768b0ae`) | РОВНО 30 файлов — все `A` (добавлены): применение поставки IMPLEMENTATION V1 владельцем; никаких иных изменений; перезаписи/конфликтов НЕТ |

Все работы выполнены поверх актуального потомка baseline (сам baseline и есть текущий main). Ничего не откатывалось и не перезаписывалось.

## 2. Исходная проблема (по результатам независимого аудита)

**2.1. Fail-open Position View (CORRECTION A).** В `virtual_execution/composition.py` метод `_open_positions_count()` содержал:

```python
try:
    view = self._vpm.position_view(rid)
except Exception:
    return 0
if view is not None and getattr(view, "status", None) == "OPEN":
    return 1
return 0
```

Дефекты: (а) любое исключение VPM (unavailable/ambiguous/invalid/stale/неожиданное) молча превращалось в «0 открытых позиций»; (б) `position_view(rid) == None` ([ФАКТ manager.py:1731-1732] — view не может быть произведён) также давало 0; (в) фиктивный 0 передавался в RiskContext → Risk Gate принимал решение по подставленным данным; (г) чтение шло напрямую через `self._vpm` в обход типизированного glue-источника. Это нарушало ARCHITECTURE_H7_5 §4.7.7 (каждая строка таблицы отказов предписывает `order_not_created(POSITION_VIEW_*)`) и принцип «отсутствие данных ≠ ноль» (AI-13; RISK_GATE_INTEGRATION_CONTRACT §3).

**2.2. Проверка публичного API против blueprint (CORRECTION B1/B2).** Аудит обозначил два отклонения для вердикации: тип `WindowEventAnchors` в публичных путях вместо (дополнительно к) утверждённого `BarEvidence` (ED-23), и параметр `fill_evidence` в `engine.on_reset()` сверх blueprint-формы `engine.on_reset(notice)` (R §5.1 шаг 2).

**2.3. Python.** Первоначальная поставка тестировалась только на Python 3.12.16; рабочая среда владельца — 3.11.6.

## 3. Изменённые файлы (полный список)

Изменено (4):

| Файл | Суть изменения |
|---|---|
| `virtual_execution/composition.py` | CORRECTION A: `VpmPositionStateSource` — единообразный typed fail-closed маппинг ВСЕХ публичных чтений (helper `_typed_failure`; `portfolio_freshness`/`is_applied`/`transition_for`/watermark-геттеры wrap'ируются); composition root хранит `self._position_source` (единый канал ED-21); `_risk_phase` — fail-closed чтение ДО Risk Gate; `_open_positions_count(signal, rid)` переработан (подтверждённый счёт ИЛИ типизированный отказ; структурная валидация PositionView; staleness §4.7.5-зеркало); новый `_position_view_failure` (диагностика + систематический отказ → halt); счётчик `_view_read_failures` |
| `virtual_execution/engine.py` | CORRECTION A: новый публичный метод `record_risk_phase_view_failure(signal, reason, detail)` — append диагностической `order_not_created(POSITION_VIEW_*)` ЕДИНСТВЕННЫМ писателем журнала (движком); закрытый словарь причин; audit-only |
| `virtual_execution/dictionaries.py` | CORRECTION A: новый кортеж `POSITION_VIEW_REASONS` — ПОДМНОЖЕСТВО ратифицированного `EXECUTION_REASON_CODES` (НИ ОДНОГО нового значения — N-20) |
| `…/SAMSUNG_V4_STAGE_H7_5/IMPLEMENTATION/PUBLIC_API_REFERENCE.md` | Документация: §3.4 дополнен контрактом fill_evidence (CORRECTION B); новый §3.7 `record_risk_phase_view_failure`; §4 — единообразный typed маппинг источника; §5 — контракт WindowEventAnchors; §7 — fail-closed risk-фаза |

Добавлено (3):

| Файл | Суть |
|---|---|
| `virtual_execution/tests/test_position_view_fail_closed.py` | 16 тестов CORRECTION A (ТЗ §4.3 — полный обязательный набор) |
| `virtual_execution/tests/test_correction_b_contract.py` | 8 тестов CORRECTION B (контракты WindowEventAnchors и fill_evidence) |
| `CORRECTION_AUDIT_REPORT.md` | настоящий отчёт |

Обновлено (2): `IMPLEMENTATION_REPORT.md`, `IMPLEMENTATION_CHANGELOG.md`, `SHA256_MANIFEST.txt` (пересчитан).

НИ ОДИН защищённый компонент не изменён: `runtime_orchestration/` (H5), H3, `decision_engine/` (H6), `decision_stream/` (H7.0), `signal_interpretation/` (H7.1), `risk_gate/` (H7.2.5), `virtual_position/` (H7.3.1), `audit_ledger/` (H7.4), `verification/h7_5_gate2_pre/`, все принятые stage suites — `git status --short` содержит ТОЛЬКО перечисленные выше файлы. ED-1…ED-31 не переоткрывались.

## 4. Исправленная семантика (CORRECTION A — fail-closed Position View)

### 4.1. `_open_positions_count(signal, rid) -> int` (переработан)

Возвращает ПОДТВЕРЖДЁННОЕ количество открытых позиций для RiskContext (PD-16):

| Ситуация | Исход |
|---|---|
| Валидный FLAT-view (position_id/direction/remaining_qty == None) | **0** — «истинное значение» (RISK_GATE_INTEGRATION_CONTRACT §2; не блокируется) |
| Валидный OPEN-view (direction ∈ {LONG, SHORT}; remaining_qty != None) | **1** |
| `position_view(rid) == None` | `PositionStateSourceUnavailable(POSITION_VIEW_UNAVAILABLE)` |
| Объект не `PositionView` / статус вне {FLAT, OPEN} / нарушен FLAT/OPEN-инвариант | `PositionStateSourceUnavailable(POSITION_VIEW_INVALID)` |
| `view.stream_epoch != epoch_floor` / `epoch_floor != signal.stream_epoch` / эпоха `confirmed_watermark != signal.stream_epoch` | `PositionStateSourceUnavailable(POSITION_VIEW_STALE)` (§4.7.5-зеркало) |
| Исключение view-производящих чтений (в т.ч. v1 cut >1 слота [ФАКТ manager.py:1747-1751]) | `PositionStateSourceUnavailable(POSITION_VIEW_AMBIGUOUS)` |
| Исключение геттеров источника | `PositionStateSourceUnavailable(POSITION_VIEW_UNAVAILABLE)` |

0 возвращается ТОЛЬКО при валидном FLAT-view. Ошибка чтения принципиально не может принять вид значения — исключение прерывает построение RiskContext до `gate.check`.

### 4.2. `_risk_phase` (порядок фазы)

```
blocked-rid (audit-only, без чтения) → fail-closed чтение Position View
  → отказ: _position_view_failure() → НЕТ вызова Risk Gate (никакого
    фиктивного 0), НЕТ ордера/филла, диагностическая запись
    order_not_created(POSITION_VIEW_*, stage=risk_context_position_view)
    через движок; второй ПОДРЯД отказ того же rid (без успешного чтения
    между ними) = «систематический отказ» §4.7.7 → fail-closed halt
    доставки (EXECUTION_BLOCKED-семантика; ED-26) до владельческого
    разбора; успешное чтение сбрасывает счётчик
  → успех: RiskContext c ПОДТВЕРЖДЁННЫМИ counts → gate.check →
    process_allowed_decision (движок сам fail-closed на снимке — §4.7.7)
```

### 4.3. `VpmPositionStateSource` (единый канал ED-21)

Все публичные чтения источника теперь typed fail-closed (ранее только `position_view`): `portfolio_freshness` → AMBIGUOUS при структурном отказе; `is_applied`/`transition_for`/`confirmed_watermark`/`applied_watermark`/`reset_version_anchor`/`epoch_floor` → UNAVAILABLE («источник недоступен/исключение», §4.7.7 строка 5). Исходное исключение сохраняется цепочкой `__cause__` (диагностируемость без потери причины). Чтение composition root'а идёт РОВНО через источник (`self._position_source`), не через сырой VPM.

### 4.4. Диагностическая запись — единственный писатель журнала

Запись appended движком через новый публичный `ExecutionEngine.record_risk_phase_view_failure(signal, reason, detail)` (закрытый словарь `POSITION_VIEW_REASONS`; валидация входа; audit-only — ноль мутаций реестров/автомата). Composition root НИКОГДА не пишет в журнал напрямую — дисциплина «единственный писатель — движок» сохранена.

### 4.5. Проверенный call graph (ТЗ §4.2 — весь, не одна строка)

| Компонент | Состояние после коррекции |
|---|---|
| `_open_positions_count` | fail-closed (§4.1) — был fail-open |
| Risk Context construction | строится ТОЛЬКО из подтверждённого чтения; при отказе НЕ строится вовсе |
| `gate.check` | при отказе чтения НЕ вызывается (никакого фиктивного 0) |
| `process_allowed_decision` | без изменений; сам fail-closed: `PositionStateSourceUnavailable` → `order_not_created(POSITION_VIEW_*)` + запись EJ (существующее поведение §4.7.7, покрыто тестами) |
| `_capture_snapshot` | без изменений; typed (view None → UNAVAILABLE; freshness-форма → INVALID; epoch-сверки → STALE; сырые исключения → UNAVAILABLE) — покрыто новыми тестами движкового слоя |
| `PositionView / PositionSnapshot` | structural envelope-валидация добавлена в glue-счётчик; `PositionView` — публичный тип H7.3.1 (конструктор fail-closed [ФАКТ model.py:605-641]) |
| `_safe_position_view` (fallback движка) | проверен: возвращает None при отказе, НО оба потребителя fail-closed — pre-flight → EVALUATION_ERROR (halt); dedup-кандидат → «пустой кандидат» → `ExecutionStateError`. Fail-open-пути НЕТ |
| `VpmPositionStateSource` | единообразный typed маппинг всех чтений (§4.3) |
| `gather_joint_fill_evidence` / `detect_reset_window` | проверены: исключения → консервативные False/True (fail-closed исходы протокола), подмены значений НЕТ |
| RecoverySession / EXG | не затронуты; `epoch_floor`/`applied_watermark` отказы → `pass`-ветки → консервативные результаты (без изменений) |

## 5. CORRECTION B1 — WindowEventAnchors vs BarEvidence (сопоставление)

**Все места использования:** `pricing.py` (определение), `engine.py` (сигнатура `fill_outstanding_orders`, isinstance-гейт, отмены), `composition.py` (`_build_window_event`), `__init__.py` (экспорт), `tests/` (window/fail-closed корпуса), `IMPLEMENTATION/PUBLIC_API_REFERENCE.md` + `COMPLIANCE_MATRIX.md` (документация).

**Вердикт: внутренний вспомогательный тип гейта окна (ED-27), публичный по сигнатуре движка; blueprint НЕ нарушает — ОСТАВЛЕН и задокументирован.**

| Критерий (ТЗ §5.1) | BarEvidence (ED-23) | WindowEventAnchors |
|---|---|---|
| Поля | РОВНО P §1.4.1: якоря + `bar{open,high,low,close,volume}` | РОВНО те же якоря БЕЗ bar-payload |
| OHLC | полный, verbatim payload ИСХОДНОГО RuntimeEvent | НЕТ (ни одного OHLC-поля — тест `test_anchors_carry_no_ohlc_fields`) |
| Может дать ExecutionPrice | ДА (единственный путь: provider → NEXT_BAR_OPEN) | НЕТ принципиально: provider отвергает anchors-only evidence → `PriceEvidenceUnavailable(INVALID_STRUCTURE)` (тест `test_provider_rejects_anchors_only_evidence`) |
| Роль в протоколе | доказательство цены квалифицирующего BAR_CLOSED | гейт окна: (а) не-баровое accepted-событие НЕ квалифицирует → cancel-before-advance (ED-27); (б) «голый» BAR_CLOSED anchor → отмена по ED-8 (P §1.4.2 п.6) |
| Обход валидации BarEvidence | — | НЕТ: движок вызывает provider ТОЛЬКО при `isinstance(window_event, BarEvidence)`; provider повторно валидирует структуру (P §1.4.2 п.1); конструктор BarEvidence валидирует при сборке |
| Причинная связь с сигналом | сохраняется: anchors == квалифицирующее событие; price↔signal через `validate_execution_price_causality` (публичная, [ФАКТ pricing.py:360]) | не применима (цена из anchors не строится) |
| Нормативное основание | EXECUTION_PRICE_POLICY §1.4 (ED-23, ратифицирован) | EVENT_ORDERING §5.7/ED-27 (окно разрешается РОВНО следующим accepted-событием; не-квалификация → штатное истечение ДО advance); EXECUTION_PRICE_POLICY §1.4.2 п.6 («голый» anchor) |
| Семантика ExecutionPrice | не изменена | не изменена (ни одного нового поля/причины/пути цены) |

Существующие тесты путей anchors: `test_execution_window.py::TestBareAnchorHandoff` (голый anchor → PRICE_EVIDENCE_UNAVAILABLE/INVALID_STRUCTURE), `TestWindowIsolation` (tick по X отменяет только X); новые: `TestWindowEventAnchorsContract` (4 теста).

## 6. CORRECTION B2 — on_reset(fill_evidence): contract review

**Вердикт: параметр blueprint НЕ противоречит, внутренне необходим, публичный контракт RESET НЕ меняет — ОСТАВЛЕН со строгой документированной семантикой (PUBLIC_API_REFERENCE §3.4) и тестами.**

| Вопрос (ТЗ §5.2) | Ответ с обоснованием |
|---|---|
| 1. Утверждённая сигнатура/семантика RESET | R §5.1: Шаг 2 `engine.on_reset(notice)` — отмена ВСЕХ PENDING old-epoch ордеров причиной RESET; Шаг 3 — append служебных записей (reset_cancelled; fill_voided ТОЛЬКО по верифицированной неприменённости §6; fill_applied(recovery) для Outcome 1); Шаг 4 — glue `vpm.on_reset(notice)`; Шаг 5 — verify; Шаг 6 — fail-closed |
| 2. Зачем добавлен fill_evidence | Шаг 3 обязан выполняться ДО vpm.on_reset (R §5.2 INV-10: «Решение о филле CREATED-без-ack — ВСЕГДА через протокол трёх исходов §6 ДО vpm.on_reset»). Протокол трёх исходов требует СОВМЕСТНОГО доказательства (реестры И PositionJournal); движок НЕ имеет доступа к PositionJournal по конструкции (PositionStateSource без журнала — ED-21/ARCH §4.7.1(г)); доказательство собирает glue из публичных API (R §6.2/§6.7 шаги 1-2) и передаёт его движку. Без параметра Шаг 3 внутри on_reset невозможен |
| 3. Меняет ли публичный контракт RESET | НЕТ: keyword-only, умолчание None; blueprint-форма `on_reset(notice)` валидна (тест `test_blueprint_call_form_without_kwargs`; существующие `test_repeated_notice_noop`); позиционная передача невозможна (тест `test_fill_evidence_is_keyword_only`); порядок шагов 2→3→(glue 4)→5 сохранён по конструкции; RESET по-прежнему не очищает журнал, отменяет PENDING причиной RESET, сводная запись обязательна |
| 4. Альтернативный путь подтверждения Fill | НЕТ: разрешение — РОВНО `resolve_incomplete_fill` (утверждённая реализация трёх исходов ED-25, шести-состояная классификация R §6.2); доказательство проходит identity-сверку с реестрами движка — чужое/подменённое доказательство → `ExecutionInputError`, RESET приостановлен (тест `test_identity_mismatched_evidence_fail_closed`) |
| 5. Обход обязательной последовательности Recovery/RESET | НЕТ: отсутствие доказательства для незавершённого филла → `ExecutionStateError` («RESET приостановлен… Outcome-инспекции»), сводной записи НЕТ (RK1: повторная доставка с доказательством разрешена — существующий тест `test_reset_without_evidence_suspended_fail_closed` + порядок сохранён) |
| 6. Ретроспективное применение Fill после RESET | НЕВОЗМОЖНО: движок в on_reset НИКОГДА не мутирует VPM (нет вызовов apply/advance/on_reset VPM); Outcome 1 → `fill_applied(recovery)` = ack СУЩЕСТВУЮЩЕГО верифицированного перехода (R §5.1 Шаг 3 — «fill_applied (recovery) — для Outcome 1»); K2a (E2) → ack ТОЛЬКО после успешного glue `vpm.recover()` + перепроверки движком (INV-21; ED-30); тест `test_no_retrospective_vpm_application_in_on_reset`: PJ transition-записей не появляется, fill_applied не фабрикуется, филл VOIDED, ордер заморожен FILLED |
| Существенное покрытие | `test_reset_protocol.py` (Outcome 2 + RK1), `test_recovery.py` (K2a/E2), НОВЫЙ `test_correction_b_contract.py::TestOnResetFillEvidenceContract` (4 теста: blueprint-форма; keyword-only; identity-сверка fail-closed; ноль ретроспективных применений) |

Альтернатива «удалить fill_evidence и разложить Шаги 2-3 на отдельные публичные вызовы» отвергнута: она либо нарушает порядок §5.1 (сводная reset_cancelled appended бы ДО Outcome-инспекции), либо требовала бы НОВОГО публичного API разбиения RESET (большее отклонение от blueprint, чем kw-only optional параметр).

## 7. Python 3.11.6 — статус

**Окружение проверки:** Linux-песочница GLM; Python 3.11.6 собран из ОФИЦИАЛЬНОГО исходника `Python-3.11.6.tgz` (python.org, HTTPS); целостность исходника верифицирована GPG-подписью релиза: `Good signature from "Pablo Galindo Salgado <pablogsal@gmail.com>"` (ключ `A035 C8C1 9219 BA82 1ECE A86B 64E6 28F8 D684 696D`, subkey `CFDC A245 B104 3CF2 A5F9 7865 FFE8 7404 168B D847`); SHA-256 tarball: `c049bf317e877cbf9fce8c3af902436774ecef5249a29d10984ca3a37f7f4736`.

**СТАТУС: PASS — фактически выполнено на Python 3.11.6** (не подменено проверкой на 3.12).

| № (ТЗ §6.1) | Проверка | Результат |
|---|---|---|
| 1 | `python --version` | `Python 3.11.6` (`/home/z/my-project/work/py3116/python311/bin/python3.11 -V`) |
| 2 | Импорт всех модулей `virtual_execution` | PASS: `import virtual_execution` → `1.0.0`, 50 exports; пакет импортирует stdlib + РОВНО ED-19 whitelist (validators/decision_stream/signal_interpretation/risk_gate/virtual_position) — AST-проверка: `NON_WHITELIST_IMPORTS: NONE` |
| 3 | Полный запуск H7.5 tests (1-й) | PASS: `188 passed in 2.35s` |
| 4 | Повторный запуск H7.5 tests (2-й) | PASS: `188 passed in 2.40s` |
| 5 | Детерминированность | PASS: полный корпус → `engine.journal.digest()` двух независимых прогонов идентичны (`c5f9398b…` == `c5f9398b…`); плюс внутрисюитные детерминизм-тесты (TOBL-PI-1/2, `TestDeterminism`) зелёные |
| 6 | Отсутствие новых внешних зависимостей | PASS: production-код — только stdlib + принятые пакеты (AST-проверка выше); pytest — dev-зависимость тестов, в production не импортируется; НИ ОДНОГО нового стороннего пакета |
| 7 | Синтаксическая совместимость с 3.11 | PASS: `python3.11 -m compileall virtual_execution/` → OK; `py_compile` каждого изменённого файла → OK |

Метрики запусков (ТЗ §6.2 — никакой фиктивности):

| Поле | Запуск на 3.11.6 (1-й) | Запуск на 3.11.6 (2-й) |
|---|---|---|
| Python version | 3.11.6 | 3.11.6 |
| pytest version | 9.2.0 | 9.2.0 |
| Фактическая команда | `python3.11 -m pytest -q virtual_execution/tests` (cwd = корень репозитория) | та же |
| passed | 188 | 188 |
| failed | 0 | 0 |
| skipped | 0 | 0 |
| exit code | 0 | 0 |
| дата запуска | 2026-12-06 | 2026-12-06 |
| ограничения окружения | Linux-песочница (не PowerShell); H2/H3-поставки присутствуют в репозитории; сборка 3.11.6 выполнена в песочнице, бинарник НЕ поставляется в ZIP | те же |

Локальная проверка владельцем (PowerShell, Python 3.11.6) — если среда владельца отличается:

```powershell
python --version                              # ожидается Python 3.11.6
python -m pytest --version
cd C:\path\to\Samsung-V4-CORE
python -m pytest -q virtual_execution/tests   # ожидается: 188 passed
python -m pytest -q virtual_execution/tests   # повторный запуск: 188 passed
python -m compileall -q virtual_execution     # без вывода = синтаксис OK
```

Справочно — эталонные прогоны на Python 3.12.16 (среда разработки GLM): `python -m pytest -q virtual_execution/tests` → `188 passed in 2.28s`; повторно → `188 passed in 2.15s` (2026-12-06; exit 0).

## 8. Результаты всех тестов H7.5 (после коррекции)

Состав: 164 теста IMPLEMENTATION V1 (БЕЗ ИЗМЕНЕНИЙ — ни один старый тест не модифицирован; ТЗ §7) + 16 новых CORRECTION A + 8 новых CORRECTION B = **188**.

| Файл | Тестов | Примечание |
|---|---|---|
| test_foundation.py | 37 | без изменений |
| test_execution_config.py | 8 | без изменений |
| test_bar_evidence.py | 16 | без изменений |
| test_execution_price.py | 9 | без изменений |
| test_order_lifecycle.py | 15 | без изменений |
| test_fill_handoff.py | 8 | без изменений |
| test_execution_window.py | 11 | без изменений |
| test_reset_protocol.py | 8 | без изменений |
| test_recovery.py | 12 | без изменений |
| test_execution_journal.py | 20 | без изменений |
| test_engine_integration.py | 8 | без изменений |
| test_fail_closed.py | 12 | без изменений |
| **test_position_view_fail_closed.py** | **16** | НОВЫЙ (CORRECTION A) |
| **test_correction_b_contract.py** | **8** | НОВЫЙ (CORRECTION B) |
| **ИТОГО** | **188** | |

Покрытие обязательных сценариев ТЗ §4.3 — `test_position_view_fail_closed.py`:

| Обязательный сценарий | Тест |
|---|---|
| валидный пустой Position View → подтверждённый 0 | `TestConfirmedCounts::test_valid_empty_view_confirmed_zero_not_blocked` |
| валидный Position View с одной позицией → 1 | `TestConfirmedCounts::test_valid_open_view_confirmed_one` |
| VPM unavailable → fail-closed | `TestFailClosedOnReadFailures::test_vpm_unavailable_fail_closed` (+ движковый слой `TestEngineLayerFailClosed::test_engine_unavailable_position_view_order_not_created`) |
| VPM ambiguous → fail-closed | `test_vpm_ambiguous_fail_closed` (+ `test_engine_ambiguous_position_view_order_not_created`) |
| stale view → fail-closed | `test_stale_view_fail_closed` (+ `test_engine_stale_position_view_order_not_created`) |
| invalid view → fail-closed | `test_invalid_view_fail_closed_wrong_envelope`, `test_invalid_view_fail_closed_closed_status` (+ `test_engine_invalid_freshness_order_not_created`) |
| неожиданное исключение VPM → fail-closed | `test_unexpected_vpm_exception_fail_closed` |
| Risk Gate НЕ получает подставленный 0 | во ВСЕХ отказных тестах: `factory.contexts == []` (гейт не вызван вовсе); в успешных — подтверждённые 0/1 |
| НЕТ VirtualOrder/VirtualFill при отказе | `_assert_no_order_fill` в каждом отказном тесте (реестры пусты; EJ без order_created/fill_created/fill_applied; PJ без transition) |
| ExecutionJournal — корректная диагностическая запись | `TestDiagnosticRecordContract` (closed reason; stage; risk_gate_invoked=False; verify_record/verify_continuity; движок — единственный писатель) |
| корректный нулевой view НЕ блокируется | `test_valid_empty_view_confirmed_zero_not_blocked` (ордер создан) + `test_success_between_failures_resets_counter` |

Дополнительно: `test_second_consecutive_failure_halts_delivery` (систематический отказ → halt; никакого скрытого автоповтора — последующий run() отказывает).

## 9. Регрессия (отдельные stage suites; никакой монолитной команды)

Команды выполнялись РАЗДЕЛЬНО из корня репозитория (HEAD `768b0ae`), обеими версиями Python. Ни одна стадия не объявлена зелёной без запуска.

| Suite | Команда | Python 3.12.16 | Python 3.11.6 |
|---|---|---|---|
| H7.5 (тестируемый слой) | `python -m pytest -q virtual_execution/tests` | **188 passed** (2.28s) | **188 passed** (2.35s) |
| H7.3.1 VPM | `python -m pytest -q virtual_position/tests` | **207 passed** (2.31s) | **207 passed** (2.48s) |
| H7.2.5 Risk Gate | `python -m pytest -q risk_gate/tests` | **93 passed** (1.04s) | **93 passed** (1.06s) |
| H7.1 | `python -m pytest -q signal_interpretation/tests` | **53 passed** (0.68s) | **53 passed** (0.63s) |
| H7.0 | `python -m pytest -q decision_stream/tests` | **62 passed** (0.93s) | **62 passed** (0.87s) |
| H6 | `python -m pytest -q decision_engine/tests` | **180 passed** (11.66s) | **180 passed** (7.07s) |
| H5 | `python -m pytest -q runtime_orchestration/tests` | **85 passed** (1.01s) | **85 passed** (1.02s) |
| H3 | `python -m pytest -q Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME` | **150 passed** (1.63s) | **150 passed** (1.76s) |
| H2 | `python -m pytest -q Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED` | **159 passed, 1 skipped** (0.89s) | **159 passed, 1 skipped** (0.91s) |

Все прогоны 2026-12-06, exit code 0. Skipped H2 — пред-существующий (не связан с коррекцией; присутствовал и в V1-отчёте). Дата/версии зафиксированы честно; неподтверждённые стадии НЕ заявляются.

## 10. Остаточные ограничения

1. **Систематический отказ** (§4.7.7 «систематический отказ → EXECUTION_BLOCKED») реализован на glue-уровне как ДВА подряд отказа чтения одного rid без успешного чтения между ними → fail-closed halt доставки. Порог «2» — операционализация v1 (иная кардинальность требует отдельного решения владельца).
2. **Причина неожиданного исключения view-производящих чтений** — POSITION_VIEW_AMBIGUOUS (единый v1-код «view не может быть произведён однозначно», унаследованный маппинг V1-докстринга); геттеры — UNAVAILABLE (§4.7.7 строка 5). Более тонкая разведение причин потребовало бы расширения закрытого словаря (N-20 — только решение владельца).
3. **Multi-slot selector** по-прежнему не реализуется (U-9 DEFERRED; ED-28/U-9): >1 открытых слотов → fail-closed AMBIGUOUS, произвольный слот НЕ выбирается.
4. **ED-29 deferred-пути** (re-delivery ResetNotice; реконструкция E4 через vpm.recover()) не реализованы — как и ратифицировано (Outcome 3 — единственное поведение v1).
5. **GATE-9 POST** не объявляется пройденным: финальная интеграционная приёмка — отдельное решение владельца (EVENT_ORDERING §5.7.2). Настоящая поставка — коррекция для повторного аудита, НЕ принятие H7.5.
6. **PowerShell-проверка владельца** на его среде Python 3.11.6 — рекомендуется по командам §7 (песочница GLM не является средой владельца; точные команды выданы).
7. Binary `python3.11.6`, собранный в песочнице, в ZIP НЕ включается (только доказательства проверок).

## 11. Намеренно НЕ изменялось

* **Защищённые компоненты** — ноль изменений: `runtime_orchestration/` (H5), H3 Strategy Runtime, `decision_engine/` (H6), `decision_stream/` (H7.0), `signal_interpretation/` (H7.1), `risk_gate/` (H7.2.5), `virtual_position/` (H7.3.1), `audit_ledger/` (H7.4), `verification/h7_5_gate2_pre/`, все принятые stage suites. Обход публичных API через приватные поля НЕ добавлялся (единственное задокументированное тестовое исключение `_register_slot_identity` — прецедент V1, в production-коде отсутствует).
* **ED-1…ED-31** — не переоткрывались; DEFERRED-альтернативы (ED-29, U-8, U-9, U-10) не реализовывались.
* **Существующие 164 теста** — ни один не изменён и не удалён (ТЗ §7 «Не менять старые тесты»).
* **`WindowEventAnchors`** — оставлен как есть (внутренний вспомогательный тип гейта окна; blueprint не нарушает — §5 отчёта); семантика ExecutionPrice не тронута (ни одного нового поля/причины/пути цены).
* **`fill_evidence` в `on_reset`** — оставлен (контракт не меняет; внутренняя необходимость доказана — §6 отчёта); VPM ради совместимости НЕ менялся.
* **Публичные API движка** — единственное добавление: диагностический `record_risk_phase_view_failure` (необходим для дисциплины «единственный писатель журнала»; сигнатуры существующих методов не изменялись; вызов `process_allowed_decision`/`fill_outstanding_orders`/`on_reset`/`confirm_fill_applied`/`resolve_incomplete_fill`/`recover()` полностью обратно совместим).
* **Политики/правила/пороги Risk Gate** — не тронуты (риск-решения остаются доменом H7.2.5; H7.5 только честно поставляет данные или отказывается поставлять).
* **Закрытые словари** — ратифицированные значения не расширялись (POSITION_VIEW_REASONS — подмножество существующих причин).

---

**Финальные условия ТЗ §10:** fail-open Position View устранён (§4); подтверждённый 0 отличён от unavailable (§4.1); Risk Gate не получает фиктивный 0 (§4.2, тесты §8); WindowEventAnchors проверен против blueprint (§5); fill_evidence проверен против RESET-контракта (§6); Python 3.11.6 — PASS, фактически выполнен (§7); новые тесты покрывают все исправления (§8); защищённые компоненты не изменены (§3/§11); SHA256 manifest соответствует фактическим файлам (пересчитан; `sha256sum -c SHA256_MANIFEST.txt`); отчёт не содержит фиктивных PASS (каждый статус подтверждён фактической командой и датой).
