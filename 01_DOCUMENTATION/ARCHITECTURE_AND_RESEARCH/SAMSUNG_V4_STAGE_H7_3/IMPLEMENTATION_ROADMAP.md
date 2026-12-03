# SAMSUNG V4 — STAGE H.7.3
# IMPLEMENTATION_ROADMAP — ПЛАН РЕАЛИЗАЦИИ virtual_position/ (ПРЕДЛОЖЕНИЕ)

**Дата:** 2026-12-03. ARCHITECTURE ONLY / DOCUMENTATION ONLY —
настоящий документ ПРЕДЛАГАЕТ план для будущего ТЗ реализации
владельца; НИКАКОЙ код в этой стадии не создаётся.

---

## 1. Предпосылки (обязательные)

1. OWNER REVIEW настоящего архитектурного пакета + решение NQ-1
   (канонический набор документации) + NQ-2 (статус H.7.2.5 как
   справочной базы docking).
2. Принятие владельцем реализации `risk_gate/` (H.7.2.5) — либо
   явное решение о docking только к спецификации (NQ-2 вариант b).
3. ТЗ реализации владельца: состав тестов, критерии приёмки,
   конфигурация провайдеров (NQ-5), состав glue-зон (NQ-6).
4. Готовность upstream: H.5/H.6/H.7.0/H.7.1 приняты; контракт
   H.7.2 утверждён.

## 2. Порядок реализации (группы A–G)

| Группа | Содержание | Опирается на |
|---|---|---|
| A. errors + dictionaries | errors.py, закрытые словари; юнит-тесты словарей (закрытость, lex-порядок) | ERROR_MODEL §1, §4 |
| B. policy | policy.py (PositionOperationPolicy + валидация + position_config_sha256); тесты: полная/неполная политика (обязательные fees), смена при непустом реестре | PUBLIC_API §3; PD-8/PD-17 |
| C. pricing | pricing.py: ExecutionPrice/ReferencePrice/MarketDataView; причинность по якорям; price_source_policy; precision; тесты: SAME_EVENT_LATER_POINT/LATER_EVENT, look-ahead-отказы, forbidden fallbacks недостижимы | ACCOUNTING §3/§8; PD-6/PD-7 |
| D. model + journal | model.py (VirtualPosition/PositionTransition/views-типы), journal.py (append-only, record_sha256, digest); тесты: инварианты сборки, закрытость kinds, дайджесты | DOMAIN_MODEL §8; EVENT_PROCESSING §8 |
| E. state_machine | FSM + guards 0–9; тесты: все 8 kinds, 14 ситуаций, ветвление ENTRY/EXIT × FLAT/OPEN, повторные доставки | LIFECYCLE §1–§5 |
| F. manager (фасад) | advance/apply/on_reset/recover + view-методы; водяные знаки; якорная модель (A+2/K+1/bootstrap); два реестра; RESET; replay бит-в-бит; snapshot/restore сценарий B + гейт C-1…C-10 (glue-исполнение тестируется на публичных API) | EVENT_PROCESSING; RESET_AND_RECOVERY |
| G. границы и безопасность | AST-гейты: запрещённые импорты (decision_engine в собственных модулях, runtime_orchestration, H.3, сети, файловой системы, datetime.now/random в identity), отсутствие RiskContext-построения, отсутствие DC-9-записи; регрессия принятых стадий | ARCHITECTURE §5, §7 |

Docking-зона glue (реализуется ВНЕ пакета, тестируется
интеграционно): advance-first цикл, RiskContext-адаптер (PD-16),
provider ExecutionPrice/ReferencePrice (NQ-5), RECOVERY_CONSISTENCY
gate, bootstrap/api-якоря (NQ-3/NQ-4).

## 3. Критерии приёмки (предложение)

1. Все группы A–G зелёные; регрессия принятых стадий без изменений
   (исторические базисы: H.2: 159 passed/1 skipped; H.3: 150;
   H.5: 85; H.6: 180; H.7.0: 62; H.7.1: 53; H.7.2.5: пакеты
   тестов risk_gate — перепроверяются в актуальной среде).
2. PD-1…PD-20 → тесты трассируемы (по PD-таблице OWNER_DECISION_MATRIX §1).
3. Fee-модель v1.3: числовые сценарии A–E воспроизводятся точно.
4. Advance/apply матрица 12 сценариев — точно; S-1…S-16 и
   R1…R18 — точно; 14-шаговый restore-трасс — точно.
5. Детерминизм: повтор воспроизводит журнал/дайджесты бит-в-бит.
6. AST-аудит запретной функциональности — чист.
7. Ноль изменений защищённых файлов (сверка по COMPATIBILITY-
   политике).

## 4. Точки расширения (будущие стадии — без ломки v1)

| Точка | Стадия | Механизм аддитивности |
|---|---|---|
| частичное закрытие/пирамидинг | будущая (решение владельца) | расширение закрытых словарей + новые kinds + политика распределения |
| FILL-режим (VirtualOrder/VirtualFill) | H.7.5 | шов apply: transition от fill; idempotency fill_sha256; DIRECT остаётся дефолтом |
| Ledger (DC-9) | H.7.4 | чтение публичных записей/digest; VPM без изменений |
| персистентность/snapshot | H.7.6 | адаптеры поверх публичных API; write-once + content_sha256 |
| кросс-экземплярная экспозиция | будущее | отдельный агрегатор; RiskContext-адаптер_owner |
| новые периоды PnL (wall-clock) | будущее | расширение period_policy; PD-14 остаётся v1-дефолтом |

## 5. Оценка рисков реализации

| Риск | Смягчение |
|---|---|
| рассинхрон glue-протокола (advance-first) с реальностью | канонические 10 шагов в ТЗ; интеграционные тесты docking-зоны |
| INDETERMINATE-слоты при неполном provisioning | NQ-6 контракт адаптера; мониторинг completeness-причин; RQ-12 acceptance-отключение групп — только явно и с аудитом |
| bootstrap/api-якоря | NQ-3/NQ-4 обязательства glue |
| зависимость от фактов H.3-жизненного цикла (A+2) | правило перепроверяется той же методологией при любом изменении H.3 (зафиксировано как архитектурная зависимость) |
| двойной набор документации H.7.3 | решение NQ-1 ДО начала реализации |
