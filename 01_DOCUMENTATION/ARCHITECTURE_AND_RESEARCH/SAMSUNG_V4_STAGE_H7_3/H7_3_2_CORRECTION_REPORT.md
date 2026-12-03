# SAMSUNG V4 — STAGE H.7.3.2
# H7_3_2_CORRECTION_REPORT — ПРОТОКОЛ УСТРАНЕНИЯ ТРЁХ БЛОКЕРОВ

**Дата:** 2026-12-02 (стадия H.7.3.2 — Critical Architecture
Corrections & Cross-Document Consistency Audit; DOCUMENTATION ONLY /
ARCHITECTURE ONLY — только документы; ноль кода, ноль тестов).
**База:** `5f91686a47f54b006c650aa6037394a83c6bfebe` (H.7.3.1;
проверено: = 1237f7e + ровно 23 файла H.7.3.1 — поставка H.7.3.1,
загруженная владельцем).
> **АННОТАЦИЯ H.7.3.3:** документ — ИСТОРИЧЕСКИЙ протокол коррекций H.7.3.2; решения и итоги сохраняют силу. Механика двух пунктов ПРЕВЗОЙДЕНА редакцией H.7.3.3 (актуальные редакции имеют приоритет): (1) CORRECTION-1 — baseline новой эпохи: вместо формулы H.7.3.2 «epoch_baseline_version = ResetNotice.state_version_after − 1, первый advance = A» принята якорная модель H.7.3.3 «reset_version_anchor = A; первое обычное событие эпохи == A+2» (обязательный initialize() потребляет A+1; доказано — H7_3_3_RESET_VERSION_TRACE.md); (2) CORRECTION-3 — поле fees_paid разделено на accrued_entry_fee (непогашенная) и fees_paid_total (историческая сумма). Полный протокол — H7_3_3_CORRECTION_REPORT.md.

**Назначение:** протокол устранения трёх блокирующих противоречий,
выявленных владельцем в H.7.3.1, с каскадными правками и полной
кросс-документальной сверкой (последняя —
`H7_3_2_CROSS_DOCUMENT_AUDIT.md`). Решения PD-1…PD-20 НЕ пересмотрены
(§7 ТЗ) — исправлена только РЕАЛИЗАЦИЯ (соответствие —
`H7_3_2_OWNER_DECISION_RESOLUTION.md`).

---

## 0. Сводка

| Блокер | Проблема H.7.3.1 | Решение H.7.3.2 | Статус |
|---|---|---|---|
| №1 (PD-20) | Watermark после RESET → (epoch_after, 0); первый advance обязан быть «1» — противоречит монотонному state_version H.3 (после RESET первая версия может быть 154) → ложный GAP_DETECTED | Baseline-модель: epoch_baseline_version = ResetNotice.state_version_after − 1 (публичный якорь DC-2 из DispatchOutcome H.3); watermark'и → (epoch_after, baseline); первый advance = baseline+1; BASELINE_UNRESOLVED (fail-closed) при api-RESET без якоря; смежность эпох +1 | **УСТРАНЁН** |
| №2 (PD-6/PD-20) | Валидация цены: state_version ≥ S.version_after И ≤ confirmed_after_S; подтверждение S происходило ПОСЛЕ apply, а apply требовал валидной цены → цикл | Цена валидируется ТОЛЬКО по публичным якорям сигнала (DC-5): эпоха, decision-связь, state_version ≥ S.state_version_after, price_source_policy {SAME_EVENT_LATER_POINT, LATER_EVENT} — согласованность с event-якорями; watermark'и из проверки цены УДАЛЕНЫ; advance-only протокол (advance(S) ДО контекста; applied продвигается apply()) | **УСТРАНЁН** |
| №3 (PD-8/PD-14) | realized = gross − exit_fee: entry_fee не входила в realized/period_pnl (только в fees_paid); period_pnl ≠ полный результат | Accrued-модель: OPENED начисляет accrued_entry_fee (без realized); CLOSED: realized = gross − accrued_entry_fee − exit_fee (обе комиссии РОВНО один раз; погашение accrued → инвариант CLOSED ⇒ accrued == 0); period_pnl = Σ CLOSED-delta; числовые примеры A–E | **УСТРАНЁН** |

## 1. Блокер №1 — Watermark и RESET (PD-20)

### 1.1. Диагноз

EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md (H.7.3.1, §2/§7): «оба
watermark'а сбрасываются при RESET: новая эпоха начинается с
watermark = (epoch_after, 0)» и «каждый advance обязан удовлетворять
v == confirmed+1». Фактическая семантика H.3 [ФАКТ instance.py:504,
576, 375-381, 575-596]: state_version монотонен +1 на КАЖДОЕ событие
БЕЗ обнуления; RESET: version = old+1, epoch = old_epoch+1. Пример:
эпоха 1 закончилась на version 153; RESET → version 154, эпоха 2;
первое событие эпохи 2 → version 155. Протокол H.7.3.1 после сброса
confirmed=(epoch2, 0) ожидал бы advance с v == 1 → реальный v == 155
→ ложный GAP_DETECTED (fail-closed на штатной последовательности).

Примечание: H.7.3.1 §7 содержал примечание о «сквозной монотонности»,
но без опорной точки (baseline) и с противоречащим основным §2/§5
правилом «confirmed+1» — противоречие внутри документа; зафиксировано
как блокер.

### 1.2. Решение (baseline-модель; см. EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md §1, редакция H.7.3.2)

1. **Источник baseline — существующий публичный контракт** (H.3 НЕ
   менялся, DC-2 НЕ менялся): `ResetNotice.state_version_after:
   Optional[int]` [ФАКТ notices.py:108-115] заполняется Reader'ом из
   DispatchOutcome H.3 [ФАКТ reader.py:961-968]; H.3 reset несёт
   new_version = old+1 [ФАКТ instance.py:576] ⇒
   `epoch_baseline_version = notice.state_version_after − 1`
   (версия последнего события старой эпохи; event- и api-RESET
   одинаково).
2. on_reset(): watermark'и → (epoch_after, baseline); applied → None;
   первый advance новой эпохи обязан быть baseline+1; далее —
   confirmed+1. Монотонность H.3 полностью сохранена (после baseline
   153 первый advance — 154, НЕ 1).
   [H.7.3.3: данная формула (baseline = A−1, первый advance = A) —
   ИСТОРИЧЕСКАЯ механика H.7.3.2, ПРЕВЗОЙДЕНА якорной моделью
   CORRECTION-1: первый обычный advance новой эпохи == A+2 — см.
   H7_3_3_RESET_VERSION_TRACE.md.]
3. **Смежность эпох:** stream_epoch_after обязан быть
   confirmed.epoch + 1 (H.3 инкрементирует строго на 1); «перепрыгивание»
   и устаревшие RESET → EPOCH_MISMATCH. RESET не обходит контроль
   последовательности: события старой эпохи отклоняются; сплошность
   новой эпохи — от baseline; baseline — только из доверенного якоря.
4. **Api-RESET без state_version_after** (nullable by contract):
   BASELINE_UNRESOLVED — экземпляр заблокирован (advance/apply →
   PositionStateError) до RESET с якорем или recover. VPM никогда не
   угадывает baseline. Недостающая зависимость зафиксирована явно:
   glue-контуру рекомендуется передавать фактическую H.3-версию в
   api-ResetNotice (поле уже существует; данные есть в DispatchOutcome
   [ФАКТ instance.py:386-389]).
5. **Replay:** recover() восстанавливает watermark'и И
   epoch_baseline_version каждой эпохи из on_reset-записей журнала
   (бит-в-бит; N-23). [H.7.3.3: поле epoch_baseline_version
   превзойдено reset_version_anchor = ResetNotice.state_version_after
   (якорная модель CORRECTION-1) — см. H7_3_3_RESET_VERSION_TRACE.md.]
6. **Идемпотентность подтверждений:** повторная доставка advance
   (v ≤ confirmed) — no-op (защита от дублей доставки без ложных
   ошибок); GAP — только при v > confirmed+1 (реальный пропуск).

### 1.3. Каскадные правки (Блокер №1)

| Документ | Правка |
|---|---|
| EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md | §0 (факты H.3), §1 (baseline-модель; инварианты), §2-§3 (advance-only), §5 (F-2/F-3/F-4/F-9), §6, §8, §9 |
| DATA_CONTRACTS_H7_3.md | §7.2 freshness (+epoch_baseline_version [H.7.3.3: заменено reset_version_anchor]); §4.2 watermark_after; §8/§9 (+BASELINE_UNRESOLVED); §10 |
| PUBLIC_API_AND_DEPENDENCIES.md | §3 (advance-only; on_reset baseline [H.7.3.3: якорь-модель A+2]; прежний читатель эпохи [H.7.3.3: переименован в reset_version_anchor()]; BASELINE_UNRESOLVED), §5-§6 |
| POSITION_LIFECYCLE_MODEL.md | §2 (ситуации 10/12/13), §3 (стражи 0/3), §4, §6 |
| IDEMPOTENCY_REPLAY_AND_RESET.md | §2 (№7/№10/№16), §3, §4 (baseline-восстановление), §5 (S-матрица 11 сценариев RESET/replay ТЗ §8) |
| RISK_CONTEXT_DATA_PROVIDER.md | §2 (свежесть с baseline) |
| ARCHITECTURE_H7_3.md | §2/§5/§7/§9/§10 |
| AUDIT_AND_EVENT_MODEL.md | §4 (protocol_violation-причины; reset_observation с якорем) |
| ACCOUNTING_AND_PNL_MODEL.md | — (без изменений по этому блокеру) |
| VIRTUAL_EXECUTION_AND_PRICE_MODEL.md | §5 (порядок: baseline-модель) |
| SAFETY_AND_SECURITY_REVIEW.md | §3 (угрозы «ложный GAP после RESET»/«обход через RESET») |
| DOWNSTREAM_INTEGRATION.md | §2 (advance-only; рекомендация api-якоря) |
| IMPLEMENTATION_ROADMAP.md | группа F (baseline-тесты) |

## 2. Блокер №2 — Циклическая зависимость ExecutionPrice (PD-6/PD-20)

### 2.1. Диагноз

EXECUTION_PRICE_PROVENANCE_CONTRACT.md (H.7.3.1, §3 п.3):
`execution_price.state_version ≥ S.state_version_after` И
`≤ confirmed_watermark_after_S`. Но подтверждение S планировалось
ПОСЛЕ apply (confirm_transition_applied — шаг 8), а apply требовал
валидной цены ⇒ цена не может быть валидна до подтверждения S, а
подтверждение не наступает до apply с валидной ценой — замкнутый
круг. Дополнительно «confirmed_after_S» не имел корректного
определения для цены будущего события (next-bar-open легален, но
опережает подтверждённый префикс).

### 2.2. Решение (см. EXECUTION_PRICE_PROVENANCE_CONTRACT.md §3;
EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md §3-§4, редакции H.7.3.2)

1. **Разделение четырёх независимых понятий** (§4.2 ТЗ): A)
   подтверждение предшествующего префикса — advance; B) происхождение
   и причинная валидность цены — по якорям СИГНАЛА; C) подтверждение
   текущего сигнала — advance(S) до контекста; D) подтверждение
   применения перехода — applied_watermark внутри apply(). Никакой
   цикличности.
2. **Валидация цены (B) — только по публичным якорям DC-5:** эпоха ==
   S.epoch; signal_decision_sha256 == S.decision_sha256;
   state_version ≥ S.state_version_after (не-раньше-сигнала; верхней
   границы НЕТ — будущая цена легальна через LATER_EVENT);
   price_source_policy {SAME_EVENT_LATER_POINT: те же event_id/
   sequence_number, что у сигнала; LATER_EVENT: строго позже в той
   же эпохе} — согласованная заявленная причинность. Иное →
   PRICE_CAUSALITY_REJECTED. Watermark'и из проверки УДАЛЕНЫ.
3. **Канонический конвейер 10 шагов** (§4.3 ТЗ): получить событие →
   интерпретировать → advance(S) (подтверждение префикса) → контекст
   (только при полноте) → Risk Gate → получить цену от provider →
   проверить причинность → apply → [advance(S) уже выполнен шагом 3]
   → watermark'и согласованы. Подтверждение события S выполняется ДО
   контекста (advance НЕ является позиционным применением — оно
   подтверждает ОБРАБОТКУ СОБЫТИЯ конвейером; позиционный переход S
   применяется только после вердикта — PD-20 «не применять до
   Risk Gate evaluation» соблюдён: применение = apply, не advance).
4. **API:** confirm_transition_applied() УДАЛЁН (advance-only);
   applied_watermark продвигается apply() после успешного перехода;
   инвариант applied ≤ confirmed.
5. **Look-ahead (§4.4 ТЗ):** все запреты из ТЗ зафиксированы;
   future-цена (next-bar-open/next-tick) — только LATER_EVENT от
   provider/H.7.5 с явной причинностью; H.7.3 цену не выбирает.
6. **Отсутствие валидной цены** — диагностический отказ без изменения
   позиции и без занятия state-changing slot; повтор допустим; никаких
   fallback.

### 2.3. Каскадные правки (Блокер №2)

| Документ | Правка |
|---|---|
| EXECUTION_PRICE_PROVENANCE_CONTRACT.md | §2.1 (+price_source_policy), §2.3 (identity), §3 (переписана: без watermark), §9 |
| EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md | §3 (10 шагов), §4 (причинность без watermark), §5 (F-10), §8-§9 |
| DATA_CONTRACTS_H7_3.md | §5 (сводка цены), §9 (+PRICE_SOURCE_POLICY_VALUES, PRICE_CAUSALITY_REJECTED), §10 |
| PUBLIC_API_AND_DEPENDENCIES.md | §3 (advance-only сигнатуры; apply-префикс-страж confirmed == (S.epoch, S.version_after)), §7 |
| POSITION_LIFECYCLE_MODEL.md | §3 (стражи 3/5 — цена без watermark), §2 (ситуация 9) |
| VIRTUAL_EXECUTION_AND_PRICE_MODEL.md | §4 (переписан), §5, §10 |
| ARCHITECTURE_H7_3.md | §5 (сценарий), §6, §10 |
| RISK_CONTEXT_DATA_PROVIDER.md | §2 (цена от watermark'ов не зависит) |
| IDEMPOTENCY_REPLAY_AND_RESET.md | §1.3 (идемпотентность advance), §2 |
| SAFETY_AND_SECURITY_REVIEW.md | §3 (look-ahead; watermark-независимость), §6 |
| DOWNSTREAM_INTEGRATION.md | §2 (price_source_policy; provider-обязательства) |
| IMPLEMENTATION_ROADMAP.md | группы C/F/G (регресс-тесты цикличности) |

## 3. Блокер №3 — Комиссии и реализованный PnL (PD-8/PD-14)

### 3.1. Диагноз

ACCOUNTING_AND_PNL_MODEL.md (H.7.3.1, §2): `delta = gross −
exit_fee_amount`; при этом fees_policy содержит entry_fee_amount, а
fees_paid = entry + exit. Следствие: entry fee НЕ входила ни в
realized_pnl вхождения, ни в period_pnl (Σ CLOSED-delta) — итоговый
реализованный результат занижен на entry fee; period_pnl не
соответствовал полному финансовому результату закрытых сделок.

### 3.2. Решение — accrued-модель v1.2 (см. ACCOUNTING_AND_PNL_MODEL.md §2/§11, редакция H.7.3.2)

Выбор способа учёта entry fee (§5.2 ТЗ): **аккумулирование на
позиции до CLOSED** — минимальное детерминированное решение,
совместимое со всеми требованиями:

1. OPENED: fees_amount = entry_fee_amount; на вхождении начисляется
   `accrued_entry_fee`; realized_pnl_delta = None (OPENED — не
   торговый результат; ложного результата нет).
2. CLOSED: fees_amount = exit_fee_amount; realized_pnl_delta = gross
   − accrued_entry_fee − exit_fee_amount (ОБЕ комиссии, РОВНО один
   раз); accrued_entry_fee погашается → 0 (инвариант
   DATA_CONTRACTS §3: status=CLOSED ⇒ accrued == 0 — двойное
   вычитание структурно невозможно; повторное CLOSED исключено
   state-registry + терминальностью).
3. period_pnl = Σ CLOSED-delta — точно соответствует CLOSED-результатам.
4. Replay восстанавливает те же значения (оба перехода в журнале;
   фиксированный порядок; N-23).
5. RESET_CLEARING: fees_amount=None, delta=None; НЕ-погашенный
   accrued — sunk cost (фиксируется в pre-reset снимке; НЕ
   реализуется) — фиктивных комиссий/PnL нет.
6. Явная комиссия 0 допустима; отсутствие обязательного поля ≠ 0 →
   PositionConfigError; никаких скрытых ставок/автотарифов.
7. unrealized (диагностика): (mark − entry) × qty × d − accrued −
   exit_fee (оценка «закрыть сейчас»).

### 3.3. Числовые примеры (обязательные; §5.3 ТЗ; вычислены кодом,
scripts/h732_fee_examples.py; assertions пройдены)

| Сценарий | entry | exit | entry_fee | exit_fee | gross | realized (= period_pnl Δ) | streak |
|---|---|---|---|---|---|---|---|
| A LONG прибыль (qty 10) | 100 | 110 | 2 | 3 | +100 | **+95** | WIN → 0 |
| B LONG убыток (qty 10) | 100 | 95 | 2 | 3 | −50 | **−55** | LOSS → +1 |
| C SHORT прибыль (qty 10) | 100 | 90 | 2 | 3 | +100 | **+95** | WIN → 0 |
| D нулевые комиссии (qty 10, LONG 100→110) | 100 | 110 | 0 | 0 | +100 | **+100** | WIN → 0 |
| E RESET при открытой (LONG 10 @100; accrued 2) | 100 | — | 2 | — | — | **None** (без фиктивной цены/PnL; period_pnl Δ=0; streak без изменений; pnl_unresolved=true; accrued 2 — sunk cost в снимке) | unchanged |

Полные таблицы каждого сценария (включая unrealized) —
ACCOUNTING_AND_PNL_MODEL.md §11.

### 3.4. Каскадные правки (Блокер №3)

| Документ | Правка |
|---|---|
| ACCOUNTING_AND_PNL_MODEL.md | §1-§2 (accrued-модель), §3 (unrealized с комиссиями), §11 (примеры A–E) |
| DATA_CONTRACTS_H7_3.md | §3 (accrued_entry_fee), §4.1-§4.2 (fees_amount/realized-правила; before/after с accrued), §10 |
| VIRTUAL_POSITION_MODEL.md | §5 (fee-модель), §8 (двойной счёт исключён) |
| POSITION_LIFECYCLE_MODEL.md | §2 (ситуации 1/5), §3 (страж 7), §6 |
| PUBLIC_API_AND_DEPENDENCIES.md | §3 (apply: OPENED/CLOSED fee-семантика) |
| RISK_CONTEXT_DATA_PROVIDER.md | §3.5 (period_pnl с обеими комиссиями) |
| IDEMPOTENCY_REPLAY_AND_RESET.md | §3 (double fee accounting), §5.2 (sunk cost в снимке) |
| ARCHITECTURE_H7_3.md | §4 (fees_policy), §7 (accrued в состоянии), §10 |
| AUDIT_AND_EVENT_MODEL.md | §1 (CLOSED с обеими комиссиями), §3 (before/after с accrued), §4 (RESET-снимок) |
| VIRTUAL_EXECUTION_AND_PRICE_MODEL.md | §9 (fee-модель) |
| SAFETY_AND_SECURITY_REVIEW.md | §3 (двойной учёт комиссий), §6 (тесты A–E) |
| IMPLEMENTATION_ROADMAP.md | группа B/D (fee-тесты; сценарии A–E) |

## 4. Метод проверки корректности

1. Факты кода базы (H.3/H.5/H.6/H.7.0/H.7.1/H.7.2.3) проверены
   grep/sed по файлам (координаты в тексте документов; [ФАКТ]-метки).
2. Числовые примеры A–E вычислены Python-скриптом с assertions
   (scripts/h732_fee_examples.py — сохранён в рабочем каталоге
   исполнителя; в поставку ZIP не входит, т.к. не документ H7.3).
3. Кросс-документальная сверка 25 .md-документов (26 файлов с manifest) — H7_3_2_CROSS_DOCUMENT_AUDIT.md
   (таблица проверок с доказательствами; все PASS подтверждены
   фактическими сканами).
4. RESET/replay-сценарии §8 ТЗ — матрица S-1…S-11
   (IDEMPOTENCY_REPLAY_AND_RESET.md §5.3) с вердиктами по каждому
   запрет-критерию.

## 5. Оставшиеся неоднозначности

| # | Пункт | Статус |
|---|---|---|
| 1 | Api-RESET без state_version_after: VPM корректно блокируется (BASELINE_UNRESOLVED, fail-closed), но полный автоматический recovery требует, чтобы glue передавал якорь в api-ResetNotice (поле существует [ФАКТ]; данные есть [ФАКТ]) | Зафиксировано как обязательство glue (DOWNSTREAM §2.4); контракт DC-2 не меняется; НЕ блокер архитектуры VPM |
| 2 | SAME_EVENT_LATER_POINT: политика «не использовать close, участвующий в предикатах сигнала» — вне контракта VPM (provider-домен) | Зафиксировано явно (provenance-контракт §3.4): VPM фиксирует метку, владелец аудирует provider |
| 3 | PRICE_STALE-семантика H.7.3.1 удалена (была привязана к watermark-верхней границе);freshness-контроль самой цены — через state_version ≥ signal.state_version_after + event-якоря | Словарь обновлён (PRICE_CAUSALITY_REJECTED); противоречий нет |

Другие нерешённые противоречия не обнаружены (H7_3_2_CROSS_DOCUMENT_AUDIT).
BLOCKER-позиции: отсутствуют.
