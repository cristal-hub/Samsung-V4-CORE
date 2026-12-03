# SAMSUNG V4 — STAGE H.7.3
# SIGNAL_INTEGRATION_CONTRACT — ОБРАБОТКА СИГНАЛОВ В H.7.3

**Дата:** 2026-12-03. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**Источники:** закрытый Signal Dictionary (V-11=ACCEPT;
`signal_interpretation/policy.py: SIGNAL_KIND_VALUES = (ENTRY_SIGNAL,
EXIT_SIGNAL, NO_SIGNAL, ERROR_SIGNAL)`); DC-5 `SignalRecord`
(H.7.1, 18 полей); `ROUTABLE_SIGNAL_KINDS = (ENTRY_SIGNAL,
EXIT_SIGNAL)` (risk_gate, H.7.2.5 справочно); правила V-12=A.
**Главный принцип:** ENTRY_SIGNAL и EXIT_SIGNAL — КАНДИДАТЫ, а не
разрешения на действие. Virtual Position не трактует сам факт
появления сигнала как разрешение на открытие или закрытие позиции.

---

## 1. Маршрутизация четырёх signal_kind

```
DC-1 DecisionEvent (H.7.0)
   │  Signal Interpreter (H.7.1, policy v1)
   ▼
DC-5 SignalRecord (signal_kind)
   │
   ├─ ENTRY_SIGNAL ──▶ glue: advance(S) → контекст → RiskGate.check → пара(DC-5,DC-6) → VPM.apply
   ├─ EXIT_SIGNAL  ──▶ glue: advance(S) → контекст → RiskGate.check → пара(DC-5,DC-6) → VPM.apply
   ├─ NO_SIGNAL    ──▶ glue: advance(S) ТОЛЬКО (подтверждение события); check() НЕ вызывается;
   │                   VPM.apply НЕ вызывается; торговой семантики нет
   └─ ERROR_SIGNAL ──▶ glue: advance(S) ТОЛЬКО; check() НЕ вызывается; VPM.apply НЕ вызывается;
                       диагностика/аудит; автоматической приостановки НЕТ (V-12=A)
```

Обоснование: Risk Gate протоколом исключает NO_SIGNAL/ERROR_SIGNAL
из маршрутизации (`ROUTABLE_SIGNAL_KINDS`; подача их в check() —
RiskGateInputError — защита глубины). VPM не получает их вовсе:
его структурная валидация (guard 1) допускает signal_kind ∈
{ENTRY_SIGNAL, EXIT_SIGNAL} — зеркальная защита. NO_SIGNAL/
ERROR_SIGNAL при этом ОБЯЗАТЕЛЬНО подтверждаются glue через
advance() — событие потока подтверждается независимо от наличия
сигнала (иначе последующие события получили бы GAP).

## 2. ENTRY_SIGNAL — путь кандидата до применения

1. Появление ENTRY_SIGNAL НЕ меняет состояние позиции.
2. glue: advance(S) — подтверждение события.
3. glue/адаптер: построение RiskContext (только при подтверждённом
   префиксе; F-1).
4. RiskGate.check → DC-6 (PERMITTED/BLOCKED/INDETERMINATE/ERROR —
   см. RISK_GATE_INTEGRATION_CONTRACT §7).
5. Только при `allowed=True` И связке signal_sha256: glue получает
   ExecutionPrice у доверенного provider и вызывает
   `vpm.apply(signal, verdict, execution_price)`.
6. VPM: guards 0–9; FLAT → OPENED (создание позиции);
   OPEN → диагностический no-op `ENTRY_IGNORED_POSITION_OPEN`
   (PD-2 — без пирамидинга/усреднения); данные недоступны →
   `POSITION_DATA_UNAVAILABLE` (повтор разрешён).

Т.о. ENTRY_SIGNAL + PERMITTED — всё ещё НЕ «открытая позиция»: без
валидной цены переход не собирается (EXECUTION_PRICE_REJECTED),
без доступных направления/количества — POSITION_DATA_UNAVAILABLE.
Позиция открывается ТОЛЬКО фактом успешного state-changing
перехода OPENED.

## 3. EXIT_SIGNAL — путь кандидата до применения

1. Появление EXIT_SIGNAL НЕ меняет состояние позиции.
2. Risk Gate для EXIT — integrity-only pass-through (RQ-1 A):
   группы риска не оцениваются; профиль не требуется; контекст не
   требуется; PERMITTED/RISK_ALLOWED означает ТОЛЬКО «EXIT-кандидат
   может быть передан дальше». BLOCKED/INDETERMINATE для EXIT не
   существуют; класс A (контекст передан и структурно некорректен)
   → RiskGateInputError; класс B (чужой/несвежий контекст) →
   ERROR/RISK_INTEGRITY_VIOLATION (audit-only, слот свободен).
3. `allowed=True` EXIT — НЕ команда закрытия позиции (AI-1).
4. glue: advance(S) до контекста (как для ENTRY); apply с
   ExecutionPrice.
5. VPM: guards 0–9; OPEN → CLOSED (полное закрытие, PD-5; realized
   РОВНО ОДИН РАЗ); FLAT → диагностический no-op
   `EXIT_IGNORED_NO_POSITION` (PD-18) — V-6-семантика: записываемая
   диагностическая категория, не ошибка.

EXIT ассоциируется с ЕДИНСТВЕННОЙ активной позицией слота (PD-18);
DC-5 при этом не изменяется (нет position-полей в сигнале — и
изменять их запрещено).

## 4. NO_SIGNAL

* Создаётся из NO_DECISION / ENTRY_REJECTED / EXIT_REJECTED.
* Торговых действий НЕТ; в Risk Gate не подаётся (RiskGateInputError
  с его стороны — защита глубины); в VPM не подаётся.
* Событие потока ПОДТВЕРЖДАЕТСЯ glue через advance() — watermarks
  движутся и при отсутствии сигналов (иначе последующие сигналы
  получили бы ложный GAP).
* Аудит: факт интерпретации существует в SignalJournal H.7.1;
  VPM записи не создаёт.

## 5. ERROR_SIGNAL

* Создаётся ТОЛЬКО из DECISION_ERROR (V-12=A: DECISION_ERROR
  аудируется; автоматической приостановки downstream-компонентов
  нет).
* Не является торговым сигналом; в Risk Gate не подаётся; в VPM не
  подаётся.
* VPM НЕ приостанавливается из-за ERROR_SIGNAL (зеркало RQ-10:
  приостановку инициирует владелец; собственная приостановка VPM —
  только по собственным нарушениям протокола: GAP/EPOCH_MISMATCH/
  BASELINE_UNRESOLVED и т.п.).
* Событие подтверждается glue через advance().

## 6. Запрет трактовки сигнала как разрешения

Механизмы, делающие запрет структурным (а не дисциплинарным):

| Механизм | Где |
|---|---|
| apply() принимает ТОЛЬКО пару (DC-5, DC-6) — сигнатура не допускает «сигнал без вердикта» | PUBLIC_API_PROPOSAL §2 |
| guard 3: `verdict.allowed == True` иначе PositionStateError | VIRTUAL_POSITION_LIFECYCLE §3 |
| guard 2: связка verdict.signal_sha256 == signal.signal_sha256 (нельзя применить «чужой» вердикт) | там же |
| VPM не имеет копий риск-групп — «переоценить/заменить вердикт» нечем | ARCHITECTURE §6 |
| ENTRY/EXIT при несоответствующем состоянии слота — диагностические no-op, не действия | VIRTUAL_POSITION_LIFECYCLE §2 |
| PERMITTED ≠ создание позиции — инвариант AI-1 всех слоёв | ARCHITECTURE §4 |

## 7. Связка пары и маршрутизация по signal_kind

* glue потребляет пару (DC-5, DC-6), связанную по `signal_sha256`
  (ключ DC-6 [ФАКТ DATA_CONTRACTS_H7_2 §12]).
* Маршрутизация ENTRY/EXIT — по `verdict.signal_kind` (поле DC-6;
  повторное чтение DC-5 для определения типа не требуется; значения
  совпадают с `signal.signal_kind` — инвариант DATA_CONTRACTS_H7_2
  §2.3.13).
* VPM дополнительно проверяет совпадение signal_kind пары (guard 2)
  — защита глубины против рассинхронизации.
* SignalRecord остаётся frozen: ни один слой не мутирует его;
  родословная собирается только ЧТЕНИЕМ полей.
