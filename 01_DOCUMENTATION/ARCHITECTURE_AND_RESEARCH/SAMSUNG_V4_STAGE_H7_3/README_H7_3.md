# SAMSUNG V4 — STAGE H.7.3.1
# README — VIRTUAL POSITION MANAGER: ARCHITECTURE DECISION RESOLUTION & CONSISTENCY FINALIZATION (RESEARCH ONLY)

**Дата:** 2026-12-02 (стадия H.7.3.1 — Architecture Decision
Resolution & Consistency Finalization: решения владельца PD-1…PD-20
получены как обязательные и внедрены во ВСЕ документы пакета;
устранены противоречия H.7.3.0; архитектура финализирована для
передачи следующему этапу реализации).
**Стадия:** H.7.3 — Virtual Position Manager (VPM) — архитектура
H.7.3.1, DOCUMENTATION ONLY / RESEARCH ONLY.
**Тип стадии:** RESEARCH ONLY / ARCHITECTURE ONLY. Реализация кода
запрещена. В поставке — ТОЛЬКО документы (ноль файлов кода, ноль
тестов).
**База поставки:** коммит `1237f7e62176250809e82dee9fe887dfb92bdfdd`
(= H.7.2.3 `b5463a92` + ровно 20 файлов H.7.3.0; проверено: других
изменений в дереве нет).
**Архитектурная основа (проверена по фактическому коду, [ФАКТ]):**
H.6.2+H.6.2.1 (DC-5…DC-9; N-1…N-24; S-1…S-12), H.5
(`runtime_orchestration/`), H.6 (`decision_engine/`), H.7.0
(`decision_stream/`), H.7.1 (`signal_interpretation/`), H.7.2.3
(архитектура Risk Gate; DC-6, F-1, классы A/B, канонический порядок).
Пакет `risk_gate/` ещё не реализован [ФАКТ] — реализация H.7.3
стартует после H.7.2.

## 0. Статус решений

**Все PD-1…PD-20 — RESOLVED** (решения владельца получены стадией
H.7.3.1 как обязательные; формулировки — OWNER_DECISION_MATRIX.md;
протокол внедрения — H7_3_1_OWNER_DECISIONS.md). Открытые решения
V-1…V-7/V-10 (H.6.2) закрыты в части H.7.3 соответствующими PD.
Главный принцип: никаких скрытых решений, неявных fallback, автоматических
предположений о цене/направлении/количестве/свежести; недостаток
данных → явный отказ fail-closed с диагностируемой причиной.

Ключевые финальные решения (полный перечень — матрица):

* **PD-1:** position_id = canonical_sha256({rid, run, instrument,
  definition_sha256, profile_hash, epoch, seq}) — детерминированно,
  RESET-устойчиво.
* **PD-2/PD-5:** одна активная позиция на slot; ENTRY@OPEN →
  ENTRY_IGNORED_POSITION_OPEN; EXIT закрывает всё; INCREASED/DECREASED
  — UNSUPPORTED_IN_V1.
* **PD-3/PD-4:** направление — только OWNER_MAPPING {LONG, SHORT};
  количество — только явная конфигурация (FORBIDDEN_QUANTITY_SOURCES
  запрещают volume/баланс/%капитала/ATR/…).
* **PD-6:** DIRECT + обязательная ExecutionPrice (OWNER_EXPLICIT) от
  доверенного provider; все авто-выборы и fallback цен запрещены;
  look-ahead контролируется причинной валидацией.
* **PD-11:** RESET без фиктивного закрытия: RESET_CLEARING → статус
  CLEARED; pnl_unresolved=true; вне win/loss статистики.
* **PD-17:** два реестра: state-registry (apply-once; повтор →
  PositionStateError) + diagnostic dedup (без журнальных дублей).
* **PD-20:** строгая per-event advancement model (advance/confirm;
  два watermark'а; сплошной префикс); F-1 H.7.2.3 НЕ ослабляется —
  контекст строится только при подтверждённом префиксе.

## 1. Что такое Virtual Position Manager (и что НЕ)

VPM — виртуальный конечный автомат позиции + детерминированный учёт
+ поставщик состояния для RiskContext-адаптера. Он: применяет пару
(DC-5, DC-6) только при allowed=True с обязательной ExecutionPrice;
ведётappend-only журнал переходов; считает realized PnL/exposure по
явным данным; поставляет снимки шести групп H.7.2.3; идемпотентен
по decision_sha256; обрабатывает RESET через RESET_CLEARING без
фиктивного PnL.

VPM НЕ: генерирует сигналы; считает индикаторы; принимает стратег-
решения; меняет вердикты; исполняет брокерски; строит RiskContext
(PD-16 — внешний glue-адаптер); пишет DC-9 (H.7.4); выбирает цену
(PD-6 — доверенный provider); создаёт ордера (N-12 — H.7.5);
поддерживает partial close/пирамидинг (PD-2/PD-5); конвертирует
валюты (PD-12); агрегирует кросс-экземплярно (PD-10).

## 2. Состав поставки (23 файла)

```
01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_3/
    README_H7_3.md                          — этот файл (обновлён H.7.3.1)
    ARCHITECTURE_H7_3.md                    — компоненты, конвейер, сценарий, ошибки (обновлён)
    DATA_CONTRACTS_H7_3.md                  — контракты DC-7/VP-1..VP-6, словари (обновлён)
    VIRTUAL_POSITION_MODEL.md               — поля/identity/направление/qty (обновлён)
    POSITION_LIFECYCLE_MODEL.md             — FSM FLAT/OPEN/CLOSED/CLEARED; стражи 0–9 (обновлён)
    VIRTUAL_EXECUTION_AND_PRICE_MODEL.md    — четыре типа цен; без fallback (обновлён)
    ACCOUNTING_AND_PNL_MODEL.md             — realized/streak/period/exposure (обновлён)
    RISK_CONTEXT_DATA_PROVIDER.md           — карта шести групп; PD-20-свежесть (обновлён)
    IDEMPOTENCY_REPLAY_AND_RESET.md         — два реестра; recovery; RESET (обновлён)
    AUDIT_AND_EVENT_MODEL.md                — журнал; ancestry; hashes (обновлён)
    PUBLIC_API_AND_DEPENDENCIES.md          — API advance/confirm/recover; роли (обновлён)
    DOWNSTREAM_INTEGRATION.md               — границы H7.2.3/H7.4/H7.5/H7.6 (обновлён)
    OPEN_DECISIONS.md                       — архив аналитики PD (обновлён)
    OWNER_DECISION_MATRIX.md                — PD-1…PD-20 RESOLVED (обновлён)
    IMPLEMENTATION_ROADMAP.md               — план по финальной архитектуре (обновлён)
    SAFETY_AND_SECURITY_REVIEW.md           — fail-closed механизмы PD (обновлён)
    COMPATIBILITY_AND_PROTECTED_FILES.md    — защищённые файлы; совместимость (обновлён)
    ARCHITECTURE_REVIEW_REPORT.md           — итоговый аудит; вердикт (обновлён)
    CHANGE_REPORT.md                        — состав изменений H.7.3.1 (обновлён)
    H7_3_1_OWNER_DECISIONS.md               — НОВЫЙ: протокол разрешения PD-1…PD-20
    EXECUTION_PRICE_PROVENANCE_CONTRACT.md  — НОВЫЙ: контракт цены исполнения (PD-6/7/8)
    EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md— НОВЫЙ: протокол порядка/свежести (PD-20)
    SHA256_MANIFEST.txt                     — 22 записи (manifest исключён)
```

## 3. Порядок чтения

1. Этот README (статус и границы).
2. `H7_3_1_OWNER_DECISIONS.md` (решения и их внедрение — главная
   точка входа H.7.3.1).
3. `OWNER_DECISION_MATRIX.md` (формальные вердикты RESOLVED).
4. `ARCHITECTURE_H7_3.md` → `DATA_CONTRACTS_H7_3.md` (компоненты и
   контракты).
5. `EXECUTION_PRICE_PROVENANCE_CONTRACT.md` +
   `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md` (два критических
   контракта PD-6/PD-20).
6. `VIRTUAL_POSITION_MODEL.md`, `POSITION_LIFECYCLE_MODEL.md`,
   `VIRTUAL_EXECUTION_AND_PRICE_MODEL.md`, `ACCOUNTING_AND_PNL_MODEL.md`
   (модели).
7. `RISK_CONTEXT_DATA_PROVIDER.md`, `IDEMPOTENCY_REPLAY_AND_RESET.md`,
   `AUDIT_AND_EVENT_MODEL.md` (границы данных/надёжности/аудита).
8. `PUBLIC_API_AND_DEPENDENCIES.md`, `DOWNSTREAM_INTEGRATION.md`
   (интерфейс и швы).
9. `IMPLEMENTATION_ROADMAP.md`, `SAFETY_AND_SECURITY_REVIEW.md`,
   `COMPATIBILITY_AND_PROTECTED_FILES.md`,
   `ARCHITECTURE_REVIEW_REPORT.md`, `CHANGE_REPORT.md`,
   `OPEN_DECISIONS.md` (архив аналитики H.7.3.0).

## 4. Статус и границы

* Архитектура — [ФИНАЛИЗИРОВАНА РЕШЕНИЯМИ ВЛАДЕЛЬЦА PD-1…PD-20];
  все документы описывают одну архитектуру H.7.3.1 (проверка —
  ARCHITECTURE_REVIEW_REPORT).
* Изменённые файлы вне каталога H7.3: **0** (CHANGE_REPORT §5);
  код/тесты/секреты: отсутствуют.
* Прецеденты [ФАКТ] ссылаются на код базы 1237f7e (файловые
  координаты — в тексте документов).
* BLOCKER-позиции: отсутствуют (все противоречия разрешены в
  пределах H.7.3 без изменения принятых контрактов).
