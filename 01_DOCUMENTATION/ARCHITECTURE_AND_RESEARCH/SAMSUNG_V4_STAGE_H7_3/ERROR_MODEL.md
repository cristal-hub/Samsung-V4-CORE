# SAMSUNG V4 — STAGE H.7.3
# ERROR_MODEL — КЛАССЫ ОШИБОК И FAIL-CLOSED ПОВЕДЕНИЕ

**Дата:** 2026-12-03. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**Принцип:** зеркала классов A/B/C Risk Gate (H.7.2.2 редакция);
канон fail-closed V-5 APPROVED: неизвестные/отсутствующие/неполные
данные никогда не становятся разрешением; никаких скрытых
пермиссивных дефолтов.

---

## 1. Иерархия ошибок

```
PositionError(Exception)                     — базовый класс H.7.3
 ├─ PositionConfigError                      — политика/конфигурация
 ├─ PositionInputError                       — структурный ввод (класс A)
 ├─ PositionStateError                       — протокол/состояние
 └─ PositionEvaluationError                  — изолированный дефект сборки
```

Иерархия — зеркало P-23 (H.6) и иерархии risk_gate
(RiskGateError → Config/Input/State/Evaluation); НОВЫЕ классы
вверх по стеку не вводятся; исключения принятых пакетов
(ReaderInputError, InterpreterInputError, RiskGateInputError,
InvalidLifecycleTransition и т.п.) пробрасываются как есть, без
маскировки.

| Класс | Когда | Побочные эффекты | Журнал | Повтор |
|---|---|---|---|---|
| `PositionConfigError` | неполная/некорректная PositionOperationPolicy (вкл. ОБЯЗАТЕЛЬНЫЕ fees-суммы — их отсутствие ≠ 0, PD-8); недопустимые значения; смена position_config_sha256 при непустом state-реестре (PD-17) | состояние не меняется; реестры не занимаются | НЕТ записи (дефект конфигурации — до конвейера) | после исправления политики владельцем |
| `PositionInputError` | структурно неверный вход apply/advance/on_reset (класс A): типы/поля, self-хеши, RESET неизвестного rid, пустые идентификаторы, неверный processing_timestamp | НОЛЬ побочных эффектов (никакого вердиктоподобного исхода, никакой записи, никакой мутации) | НЕТ записи (класс A — без аудита, зеркально RQ-1 A) | да — это ошибка caller'а |
| `PositionStateError` | протокол/состояние: apply при allowed=False (DC-7 протокол); рассинхрон пары (guard 2); PREFIX_NOT_CONFIRMED; дубликат state-changing решения (PD-17); EPOCH_MISMATCH; GAP_DETECTED; BASELINE_UNRESOLVED; UNRECOVERED-операции; stale RESET; WATERMARK_INCONSISTENT; CONFLICTING_RESET; RECOVERY_CONSISTENCY_UNPROVEN | состояние НЕ меняется (все проверки до мутаций); реестры/журнал/floor не тронуты | ДА — protocol_violation (reason из закрытого словаря) при протокольных причинах | НЕ повторять без устранения причины; слой экземпляра приостановлен до RESET (P-24) |
| `PositionEvaluationError` | дефект сборки ОДНОГО элемента (инварианты DATA_CONTRACTS §4.2 нарушены сборщиком) | изолировано: не маскирует, не «чинит», не мутирует | ДА — position_evaluation_error (audit-only) | обработка независимых последующих элементов продолжается (прецедент DECISION_ERROR/P-24) |

## 2. Классификация по классам задания (4.H)

### 2.1 Структурные ошибки (класс A)

Вход структурно некорректен. Поведение: исключение
`PositionInputError` ДО любых эффектов; никакой записи журнала;
никаких реестров; НИКАКОГО диагностического перехода. Отличие от
ERROR-исхода Risk Gate: класс A — не вердикт и не аудит-факт
(зеркально RQ-1 A: «не производит verdict; не пишет journal; не
трогает idempotency registry»). Повтор: разрешён после исправления
caller'а. Внешнее вмешательство: не требуется.

### 2.2 Ошибки идентичности и привязки

`verdict.signal_sha256 ≠ signal.signal_sha256`,
`verdict.signal_kind ≠ signal.signal_kind`,
`execution_price.signal_decision_sha256 ≠ signal.decision_sha256`,
несовпадение identity-полей пары. Поведение:
`PositionStateError` (зеркало P-23 — «частично согласованной пары
не существует»); состояние не меняется; журналирование
protocol_violation; повтор — только после поставки корректной пары;
внешнее вмешательство: диагностика glue.

### 2.3 Устаревшие / чужие данные

а) контекст/цена чужой эпохи (`stream_epoch` mismatch) →
EPOCH_MISMATCH (StateError) или диагностический
PRICE_EPOCH_MISMATCH (для цены — как цена перехода); б) цена,
сформированная ДО сигнала (`state_version < signal.state_version_after`)
→ диагностический `EXECUTION_PRICE_REJECTED` с причиной
PRICE_CAUSALITY_REJECTED (переход отклонён; состояние не меняется;
слот НЕ занят; повтор разрешён после получения корректной цены);
в) stale RESET (эпоха < floor) → PositionStateError. Никаких
«приближений» и никакого принятия устаревшего.

### 2.4 Конфликт состояния

Дубликат применённого решения (PD-17); ENTRY при OPEN (не конфликт,
а диагностический no-op PD-2); CONFLICTING_RESET (повтор RESET той
же эпохи с другим якорем); конфликт watermarks (applied > confirmed —
F-7, невозможно по построению, но контролируется пост-инвариантом).
Поведение: PositionStateError (кроме PD-2/PD-18-но-опов); журнал
protocol_violation/диагностика; вмешательство владельца.

### 2.5 Повторные события

Повтор advance — идемпотентный no-op (F-2); повтор state-changing
решения → PositionStateError (не переход!); повтор диагностики →
diag-дедуп no-op; повтор RESET → no-op + observation. Ни один
повтор не мутирует позицию.

### 2.6 Ошибки обработки

а) недоступные данные владельца (направление/количество/цена) →
диагностические исходы `POSITION_DATA_UNAVAILABLE` /
`EXECUTION_PRICE_REJECTED` (frozen диагностический переход +
запись журнала kind=transition; слот не занят; повтор разрешён
после появления данных; состояние не меняется); б) неподдерживаемые
операции → `UNSUPPORTED_OPERATION` (PD-5); в) дефект сборки →
PositionEvaluationError (audit-only, изолированный).

### 2.7 Ошибки восстановления

Журнал отсутствует/повреждён/с дырами → recover() →
PositionStateError; статус UNRECOVERED (все операции запрещены до
полного восстановления); несоответствие K/J → гейт BLOCK /
RECOVERY_CONSISTENCY_UNPROVEN — доставка запрещена; автоподгонка
watermarks запрещена (I-7); снятие блокировки — внешний RESET или
новое полное согласованное восстановление (решение владельца).

## 3. Диагностические исходы vs исключения

Диагностический исход — это ЗАФИКСИРОВАННЫЙ, аудируемый, frozen
`PositionTransition` (kind из 8-значного словаря), возвращаемый
apply() НОРМАЛЬНО (не исключение): EXECUTION_PRICE_REJECTED,
POSITION_DATA_UNAVAILABLE, UNSUPPORTED_OPERATION,
ENTRY_IGNORED_POSITION_OPEN, EXIT_IGNORED_NO_POSITION. Свойства:
before_state == after_state; qty_delta=None; price=None; слот
state-реестра НЕ занимается; diag-дедуп предотвращает дубли строк.
Исключение — нарушение протокола/структуры: НИКАКОГО перехода.

## 4. Закрытые словари причин

* `POSITION_DATA_UNAVAILABLE_REASONS` = {PRICE_UNAVAILABLE,
  PRICE_STALE, PRICE_EPOCH_MISMATCH, PRICE_SIGNAL_MISMATCH,
  PRICE_CAUSALITY_REJECTED, PRICE_VALIDATION_FAILED,
  PRICE_PRECISION_MISMATCH, DIRECTION_UNAVAILABLE,
  QUANTITY_UNAVAILABLE, MARK_UNAVAILABLE} (PD-15).
* `UNSUPPORTED_OPERATION_REASONS` = {PARTIAL_CLOSE_UNSUPPORTED,
  INCREASE_UNSUPPORTED, PARTIAL_EXECUTION_UNSUPPORTED,
  QUANTITY_DISTRIBUTION_UNSUPPORTED} (PD-5).
* `PROTOCOL_VIOLATION_REASONS` = {GAP_DETECTED, OUT_OF_ORDER,
  EPOCH_MISMATCH, BASELINE_UNRESOLVED, PREFIX_NOT_CONFIRMED,
  WATERMARK_INCONSISTENT, CONFLICTING_RESET,
  RECOVERY_CONSISTENCY_UNPROVEN} (PD-20; дополнения H.7.3.4).
* `PORTFOLIO_VIEW_COMPLETENESS_REASONS` = {MARK_NOT_PROVIDED,
  MARK_STALE, MARK_EPOCH_MISMATCH, UNITS_INCOMPATIBLE,
  NO_OPEN_POSITION, PNL_UNRESOLVED_PRESENT}.

Расширение любого словаря — отдельное решение владельца (закрытые
реестры, fail-closed §6.4 ТЗ-прецедент H.7.2).

## 5. Приостановка слоя и её снятие

* Собственная приостановка VPM — ТОЛЬКО по нарушениям протокола
  (PositionStateError с GAP/EPOCH_MISMATCH/BASELINE_UNRESOLVED и
  т.п.): слой экземпляра приостановлен до RESET (P-24).
* VPM НЕ приостанавливается от: ERROR_SIGNAL (V-12=A),
  диагностических исходов, вердиктов BLOCKED/INDETERMINATE, ошибок
  Risk Gate классов A/B (их семантика — у Risk Gate/glue).
  Зеркало RQ-10: никаких собственных счётчиков отказов и
  автоматических блокировок.
* Снятие приостановки: ТОЛЬКО внешний RESET владельца
  (ResetNotice) или полное согласованное восстановление
  (RECOVERY_CONSISTENCY_PASSED). Скрытых «автовосстановлений» нет.

## 6. Аудит и изменённость состояния — сводная матрица

| Ситуация | Состояние позиции | Водяные знаки | Реестры | Журнал | Повтор разрешён |
|---|---|---|---|---|---|
| класс A (структура) | нет | нет | нет | нет | да |
| диагностический исход | нет | confirmed — да, applied — нет | diag-дедуп да | да (transition) | да |
| PositionInputError | нет | нет | нет | нет | да |
| PositionStateError | нет | нет | нет | да (protocol_violation) | до RESET — нет |
| PositionEvaluationError | нет (элемент не собран) | нет | нет | да (audit-only) | да (следующий элемент) |
| успешный state-changing | ДА | confirmed+applied да | state-реестр да | да (transition) | нет (PositionStateError) |
| advance no-op | нет | нет | нет | нет | — |
| RESET (новый) | CLEARED при OPEN | confirmed:="OPEN", applied:=None | очищены (этот rid) | да (reset_observation + RESET_CLEARING при OPEN) | — |
| RESET (повтор) | нет | нет | нет | да (reset_observation, audit-only) | — |
| recover() дефект журнала | нет | нет | нет | нет (UNRECOVERED) | после ремонта журнала/RESET |
| гейт UNPROVEN | нет | нет | нет | да (protocol_violation) | после устранения/RESET |

Инвариант матрицы: после ЛЮБОЙ ошибки состояние строго согласовано
(I-1…I-4); «частичной мутации» не существует; аудируемость каждой
строки таблицы — обязательная часть приёмочных тестов группы G
(IMPLEMENTATION_ROADMAP §2).
