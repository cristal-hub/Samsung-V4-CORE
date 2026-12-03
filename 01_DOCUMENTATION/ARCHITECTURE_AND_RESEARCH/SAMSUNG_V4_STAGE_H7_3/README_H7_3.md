# SAMSUNG V4 — STAGE H.7.3.3
# README — VIRTUAL POSITION MANAGER: TARGETED CRITICAL CORRECTIONS & PROTOCOL CONSISTENCY VERIFICATION (RESEARCH ONLY)

**Дата:** 2026-12-02 (стадия H.7.3.3 — Targeted Critical Corrections &
Protocol Consistency Verification: после независимой проверки H.7.3.2
выполнены четыре адресных коррекции — CORRECTION-1 (baseline новой
эпохи подтверждён фактическим поведением H.3/H.5: первое обычное
событие эпохи == ResetNotice.state_version_after + 2), CORRECTION-2
(единый канонический порядок advance/context/Risk Gate/apply + матрица
12 сценариев), CORRECTION-3 (разделение accrued_entry_fee /
fees_paid_total / exit_fee_amount), CORRECTION-4 (пересчёт количества
документов манифеста); полный кросс-документальный аудит 30
.md-документов; решения PD-1…PD-20 сохранены).
**Стадия:** H.7.3 — Virtual Position Manager (VPM) — архитектура
H.7.3.3, DOCUMENTATION ONLY / RESEARCH ONLY.
**Тип стадии:** RESEARCH ONLY / ARCHITECTURE ONLY. Реализация кода
запрещена. В поставке — ТОЛЬКО документы (ноль файлов кода, ноль
тестов).
**База поставки:** коммит `b90e2f79d41c9dc7e6d95ddc282854a5f90b43c8`
(проверено: = 5f91686 + ровно 26 файлов H.7.3.2 — поставка H.7.3.2,
загруженная владельцем; других изменений нет).
**Архитектурная основа (проверена по фактическому коду, [ФАКТ]):**
H.6.2+H.6.2.1, H.5, H.6, H.7.0, H.7.1, H.7.2.3. Пакет `risk_gate/`
ещё не реализован [ФАКТ] — реализация H.7.3 стартует после H.7.2.

## 0. Статус решений и коррекций

**Все PD-1…PD-20 — RESOLVED и СОХРАНЕНЫ** (H.7.3.2/H.7.3.3 не
пересматривают решения — см. `H7_3_2_OWNER_DECISION_RESOLUTION.md`
(историческая) и `H7_3_3_CORRECTION_REPORT.md`). Итог четырёх
коррекций H.7.3.3:

1. **CORRECTION-1 (PD-20, baseline новой эпохи):** якорная модель —
   `reset_version_anchor = ResetNotice.state_version_after` (версия
   САМОГО СБРОСА); первое ОБЫЧНОЕ событие новой эпохи ==
   **state_version_after + 2** РОВНО — доказано фактическим кодом
   H.3/H.5 (RESET→initialize — единственный выход; initialize
   потребляет ещё +1 при сохранении эпохи), тестами принятых стадий
   (test_b_lifecycle.py, test_f_event_loop.py) и динамической
   трассировкой (`H7_3_3_RESET_VERSION_TRACE.md`); подтверждено как
   "OPEN" до первого события; для начальной эпохи — first-observation
   с нижней границей v ≥ 2 (зависимость bootstrap задокументирована);
   BASELINE_UNRESOLVED (fail-closed) сохранён; смежность эпох +1.
2. **CORRECTION-2 (единый порядок advance/context/apply):**
   advance(S) ДО построения контекста; confirmed ==
   (S.stream_epoch, S.state_version_after) РОВНО везде; applied
   продвигается ТОЛЬКО успешным state-changing apply, ровно один
   раз; advance — единственный канал подтверждения; повтор —
   идемпотентный no-op; матрица 12 сценариев
   (`H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX.md`).
3. **CORRECTION-3 (fees):** три раздельных понятия —
   `accrued_entry_fee` (непогашенная, ожидает закрытия),
   `fees_paid_total` (ИСТОРИЧЕСКАЯ сумма, монотонна; при
   RESET_CLEARING сохраняется без повторного начисления и двойного
   списания; восстанавливается recover() бит-в-бит) и
   `exit_fee_amount` (конкретного перехода); CLOSED ⇒ accrued == 0 И
   fees_paid_total == entry+exit И realized == gross −
   fees_paid_total; примеры A–E с checkpoints
   (`H7_3_3_FEES_ACCOUNTING_VERIFICATION.md`).
4. **CORRECTION-4 (manifest):** пересчёт количества документов —
   30 .md + manifest = 31 файл; манифест — 30 записей; заголовок
   синхронизирован (устранено расхождение H.7.3.2 «24» vs 25).

Главный принцип: никаких скрытых решений, неявных fallback,
автоматических предположений о цене/направлении/количестве/свежести;
недостаток данных → явный fail-closed отказ с диагностируемой
причиной; если публичные контракты не дают доказуемого ответа — это
фиксируется как архитектурная зависимость, а не маскируется новой
формулой.

## 1. Что такое Virtual Position Manager (и что НЕ)

VPM — виртуальный конечный автомат позиции + детерминированный учёт
+ поставщик состояния для RiskContext-адаптера. Он: применяет пару
(DC-5, DC-6) только при allowed=True с обязательной ExecutionPrice;
ведёт append-only журнал переходов; считает realized PnL/exposure по
явным данным; поставляет снимки шести групп H.7.2.3; идемпотентен
по decision_sha256; обрабатывает RESET через RESET_CLEARING без
фиктивного PnL.

VPM НЕ: генерирует сигналы; считает индикаторы; принимает стратег-
решения; меняет вердикты; исполняет брокерски; строит RiskContext
(PD-16); пишет DC-9 (H.7.4); выбирает цену (PD-6); создаёт ордера
(N-12 — H.7.5); поддерживает partial close/пирамидинг (PD-2/PD-5);
конвертирует валюты (PD-12); агрегирует кросс-экземплярно (PD-10).

## 2. Состав поставки (31 файл: 30 .md + manifest)

```
01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_3/
    README_H7_3.md                          — этот файл (обновлён H.7.3.2)
    ARCHITECTURE_H7_3.md                    — компоненты, конвейер, ошибки (обновлён)
    DATA_CONTRACTS_H7_3.md                  — контракты DC-7/VP-1..VP-6, словари (обновлён)
    VIRTUAL_POSITION_MODEL.md               — поля/identity/fees (обновлён)
    POSITION_LIFECYCLE_MODEL.md             — FSM; стражи 0–9 (обновлён)
    VIRTUAL_EXECUTION_AND_PRICE_MODEL.md    — цена без fallback; причинность (обновлён)
    ACCOUNTING_AND_PNL_MODEL.md             — accrued-модель; примеры A–E (обновлён)
    RISK_CONTEXT_DATA_PROVIDER.md           — шесть групп; свежесть (обновлён)
    IDEMPOTENCY_REPLAY_AND_RESET.md         — два реестра; baseline; S-матрица (обновлён)
    AUDIT_AND_EVENT_MODEL.md                — журнал; ancestry (обновлён)
    PUBLIC_API_AND_DEPENDENCIES.md          — advance-only API (обновлён)
    DOWNSTREAM_INTEGRATION.md               — границы H7.2.3/H7.4/H7.5/H7.6 (обновлён)
    OPEN_DECISIONS.md                       — архив аналитики (аннотация H.7.3.2)
    OWNER_DECISION_MATRIX.md                — PD RESOLVED (обновлён)
    IMPLEMENTATION_ROADMAP.md               — план; группы A–G (обновлён)
    SAFETY_AND_SECURITY_REVIEW.md           — fail-closed механизмы (обновлён)
    COMPATIBILITY_AND_PROTECTED_FILES.md    — защищённые файлы (обновлён)
    ARCHITECTURE_REVIEW_REPORT.md           — итоговый аудит (обновлён)
    CHANGE_REPORT.md                        — изменения H.7.3.2 (обновлён)
    H7_3_1_OWNER_DECISIONS.md               — протокол H.7.3.1 (аннотация H.7.3.2)
    EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md— якорная модель A+2; advance-only (обновлён)
    EXECUTION_PRICE_PROVENANCE_CONTRACT.md  — причинность по якорям сигнала (обновлён)
    H7_3_2_CORRECTION_REPORT.md             — ИСТОРИЧЕСКИЙ протокол H.7.3.2 (аннотация H.7.3.3)
    H7_3_2_CROSS_DOCUMENT_AUDIT.md          — ИСТОРИЧЕСКИЙ аудит H.7.3.2 (аннотация H.7.3.3)
    H7_3_2_OWNER_DECISION_RESOLUTION.md     — ИСТОРИЧЕСКОЕ соответствие решений (аннотация)
    H7_3_3_CORRECTION_REPORT.md             — НОВЫЙ: протокол коррекций CORRECTION-1…4
    H7_3_3_CROSS_DOCUMENT_AUDIT.md          — НОВЫЙ: полный аудит 30 .md-документов
    H7_3_3_RESET_VERSION_TRACE.md           — НОВЫЙ: фактическая трассировка версий/эпох
    H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX.md — НОВЫЙ: матрица 12 сценариев протокола
    H7_3_3_FEES_ACCOUNTING_VERIFICATION.md  — НОВЫЙ: проверка модели комиссий
    SHA256_MANIFEST.txt                     — 30 записей (manifest исключён)
```

## 3. Порядок чтения

1. Этот README (статус и границы).
2. `H7_3_3_CORRECTION_REPORT.md` (что и почему исправлено — главная
   точка входа H.7.3.3) → `H7_3_3_RESET_VERSION_TRACE.md` (доказательства
   CORRECTION-1) → `H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX.md` (CORRECTION-2)
   → `H7_3_3_FEES_ACCOUNTING_VERIFICATION.md` (CORRECTION-3).
3. `H7_3_2_OWNER_DECISION_RESOLUTION.md` (сохранение решений) →
   `OWNER_DECISION_MATRIX.md` → `H7_3_1_OWNER_DECISIONS.md`
   (первоначальные формулировки).
4. `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md` +
   `EXECUTION_PRICE_PROVENANCE_CONTRACT.md` (исправленные контракты).
5. `ACCOUNTING_AND_PNL_MODEL.md` (fee-модель v1.3 + примеры A–E).
6. `ARCHITECTURE_H7_3.md` → `DATA_CONTRACTS_H7_3.md` → модели
   (POSITION/LIFECYCLE/EXECUTION) → RCP/IDEMPOTENCY/AUDIT.
7. `PUBLIC_API_AND_DEPENDENCIES.md`, `DOWNSTREAM_INTEGRATION.md`.
8. `H7_3_3_CROSS_DOCUMENT_AUDIT.md` (сверка всех инвариантов).
9. ROADMAP / SAFETY / COMPATIBILITY / OWNER_DECISION_MATRIX /
   ARCHITECTURE_REVIEW_REPORT / CHANGE_REPORT; архивы — OPEN_DECISIONS,
   H7_3_1_OWNER_DECISIONS, H7_3_2_* (аннотированные исторические).

## 4. Статус и границы

* Архитектура — [ФИНАЛИЗИРОВАНА: PD-1…PD-20 RESOLVED + коррекции
  H.7.3.2/H.7.3.3 выполнены]; все 30 документов описывают одну
  архитектуру H.7.3.3 (проверка — H7_3_3_CROSS_DOCUMENT_AUDIT.md;
  вердикт PASS).
* Изменённые файлы вне каталога H7.3: **0** (CHANGE_REPORT §5);
  код/тесты/секреты: отсутствуют; H2/H3/H5/H6/H7.0/H7.1/H7.2 не
  менялись; DC-1…DC-6 не менялись.
* Прецеденты [ФАКТ] ссылаются на код баз 1237f7e/5f91686/b90e2f79.
* Оставшиеся зависимости (обязательства glue/provider, вне VPM) —
  H7_3_3_CORRECTION_REPORT §5: (1) правило A+2 опирается на
  публичные контракты жизненного цикла H.3/H.5 (переопределение —
  только при их изменении владельцем); (2) bootstrap-версия эпохи 1
  (first-observation, нижняя граница v ≥ 2); (3) api-ResetNotice-якорь
  версии; (4) provider-политика same-event цен; (5) будущие стадии
  (H.7.4/H.7.5/H.7.6).
* Данная поставка — архитектурная редакция для последующей
  независимой проверки владельцем (не «принятая» и не «протестированная
  локально» стадия).
