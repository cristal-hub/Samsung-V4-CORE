# SAMSUNG V4 — STAGE H.7.3.2
# README — VIRTUAL POSITION MANAGER: CRITICAL ARCHITECTURE CORRECTIONS & CONSISTENCY AUDIT (RESEARCH ONLY)

**Дата:** 2026-12-02 (стадия H.7.3.2 — Critical Architecture
Corrections & Cross-Document Consistency Audit: устранены три
блокирующих противоречия H.7.3.1 — watermark/RESET, циклическая
зависимость ExecutionPrice, учёт entry fee в realized PnL/period_pnl;
проведён полный кросс-документальный аудит 25 .md-документов; решения
PD-1…PD-20 сохранены).
**Стадия:** H.7.3 — Virtual Position Manager (VPM) — архитектура
H.7.3.2, DOCUMENTATION ONLY / RESEARCH ONLY.
**Тип стадии:** RESEARCH ONLY / ARCHITECTURE ONLY. Реализация кода
запрещена. В поставке — ТОЛЬКО документы (ноль файлов кода, ноль
тестов).
**База поставки:** коммит `5f91686a47f54b006c650aa6037394a83c6bfebe`
(проверено: = 1237f7e + ровно 23 файла H.7.3.1 — поставка H.7.3.1,
загруженная владельцем; других изменений нет).
**Архитектурная основа (проверена по фактическому коду, [ФАКТ]):**
H.6.2+H.6.2.1, H.5, H.6, H.7.0, H.7.1, H.7.2.3. Пакет `risk_gate/`
ещё не реализован [ФАКТ] — реализация H.7.3 стартует после H.7.2.

## 0. Статус решений и коррекций

**Все PD-1…PD-20 — RESOLVED и СОХРАНЕНЫ** (H.7.3.2 не пересматривала
решения — см. `H7_3_2_OWNER_DECISION_RESOLUTION.md`). Устранены три
блокера РЕАЛИЗАЦИИ:

1. **Блокер №1 (PD-20, watermark/RESET):** baseline-модель —
   `epoch_baseline_version = ResetNotice.state_version_after − 1`
   (существующий публичный якорь DC-2/H.3); после RESET первый
   advance = baseline+1 (НЕ 1); монотонность H.3 state_version
   сохранена; BASELINE_UNRESOLVED (fail-closed) для api-RESET без
   якоря; смежность эпох +1.
2. **Блокер №2 (PD-6/PD-20, цикл цена↔watermark):** причинность
   ExecutionPrice проверяется ТОЛЬКО по публичным якорям сигнала
   (DC-5) + объявленной provider-ом `price_source_policy`
   {SAME_EVENT_LATER_POINT, LATER_EVENT}; watermark'и из проверки
   цены удалены; advance-only протокол (advance(S) до контекста;
   applied продвигается apply()); confirm_transition_applied удалён.
3. **Блокер №3 (PD-8/PD-14, комиссии):** accrued-модель — entry fee
   начисляется на позицию при OPENED и вычитается РОВНО один раз в
   CLOSED (realized = gross − accrued_entry_fee − exit_fee);
   period_pnl ≡ Σ CLOSED-delta; числовые примеры A–E.

Главный принцип: никаких скрытых решений, неявных fallback,
автоматических предположений о цене/направлении/количестве/свежести;
недостаток данных → явный fail-closed отказ с диагностируемой
причиной.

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

## 2. Состав поставки (26 файлов)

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
    EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md— baseline-модель; advance-only (обновлён)
    EXECUTION_PRICE_PROVENANCE_CONTRACT.md  — причинность по якорям сигнала (обновлён)
    H7_3_2_CORRECTION_REPORT.md             — НОВЫЙ: протокол трёх блокеров
    H7_3_2_CROSS_DOCUMENT_AUDIT.md          — НОВЫЙ: полный аудит 25 .md-документов
    H7_3_2_OWNER_DECISION_RESOLUTION.md     — НОВЫЙ: сохранение PD-1…PD-20
    SHA256_MANIFEST.txt                     — 25 записей (manifest исключён)
```

## 3. Порядок чтения

1. Этот README (статус и границы).
2. `H7_3_2_CORRECTION_REPORT.md` (что и почему исправлено — главная
   точка входа H.7.3.2).
3. `H7_3_2_OWNER_DECISION_RESOLUTION.md` (сохранение решений) →
   `OWNER_DECISION_MATRIX.md` → `H7_3_1_OWNER_DECISIONS.md`
   (первоначальные формулировки).
4. `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md` +
   `EXECUTION_PRICE_PROVENANCE_CONTRACT.md` (два исправленных
   контракта).
5. `ACCOUNTING_AND_PNL_MODEL.md` (fee-модель + примеры A–E).
6. `ARCHITECTURE_H7_3.md` → `DATA_CONTRACTS_H7_3.md` → модели
   (POSITION/LIFECYCLE/EXECUTION) → RCP/IDEMPOTENCY/AUDIT.
7. `PUBLIC_API_AND_DEPENDENCIES.md`, `DOWNSTREAM_INTEGRATION.md`.
8. `H7_3_2_CROSS_DOCUMENT_AUDIT.md` (сверка всех инвариантов).
9. ROADMAP / SAFETY / COMPATIBILITY / ARCHITECTURE_REVIEW_REPORT /
   CHANGE_REPORT / OPEN_DECISIONS (архив).

## 4. Статус и границы

* Архитектура — [ФИНАЛИЗИРОВАНА: PD-1…PD-20 RESOLVED + три блокера
  устранены]; все 25 документов описывают одну архитектуру H.7.3.2
  (проверка — H7_3_2_CROSS_DOCUMENT_AUDIT.md; вердикт PASS).
* Изменённые файлы вне каталога H7.3: **0** (CHANGE_REPORT §5);
  код/тесты/секреты: отсутствуют; H2/H3/H5/H6/H7.0/H7.1/H7.2 не
  менялись; DC-1…DC-6 не менялись.
* Прецеденты [ФАКТ] ссылаются на код базы 5f91686.
* Оставшиеся зависимости (обязательства glue/provider, вне VPM) —
  H7_3_2_CORRECTION_REPORT §5: (1) api-ResetNotice-якорь версии;
  (2) provider-политика same-event цен; (3) см. также будущие
  стадии (H.7.4/H.7.5/H.7.6).
* Данная поставка — архитектурная редакция для последующей
  независимой проверки владельцем (не «принятая» и не «протестированная
  локально» стадия).
