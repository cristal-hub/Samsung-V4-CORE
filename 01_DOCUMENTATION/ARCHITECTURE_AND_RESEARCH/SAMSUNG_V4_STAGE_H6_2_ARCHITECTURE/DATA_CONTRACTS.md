# SAMSUNG V4 — STAGE H.6.2
# DATA_CONTRACTS — КОНТРАКТЫ ДАННЫХ МЕЖДУ СЛОЯМИ

**Дата:** 2026-12-02. **Обновление:** H.6.2.1 (2026-12-02) —
зафиксированы решения владельца V-8=A, V-9=B, V-12=A, V-11=ACCEPT
(`OWNER_DECISIONS_H6_2_1.md`).
**База:** HEAD `93e8f10b7bc334817949759887819b0b9b6bcc82`.
**Статус:** контракты DC-1…DC-9 — **[ПРЕДЛОЖЕНИЕ]**; поля и правила
утверждаются в ТЗ соответствующих стадий. УТВЕРЖДЕНЫ владельцем
(H.6.2.1): имена компонентов/пакетов и Signal Dictionary signal_kind
(V-11=ACCEPT); форма потребления — Reader отдельным самостоятельным
package (V-8=A); политика времени — event time и processing
timestamp как отдельные не-identity поля (V-9=B); политика
DECISION_ERROR downstream — фиксация в Audit без автоматической
приостановки (V-12=A). Всё, что помечено **[ФАКТ]**, подтверждено
кодом принятых этапов.

---

## 1. Общие конвенции (наследуются от принятых этапов)

| Конвенция | Источник | Статус |
|---|---|---|
| Глубокая иммутабельность всех выданных объектов | H.2 `validators/immutability.py`; H.3 execution_trace; H.6 deep-freeze результатов | [ПРИНЯТО] |
| `canonical_json` / `canonical_sha256` (sort_keys, allow_nan=False) для identity записей | H.2 `validators/canonical.py:75-93` | [ФАКТ] |
| Значения — безопасный JSON (NaN/Infinity запрещены) | `validate_json_value` | [ФАКТ] |
| Закрытые словари причин (никакого свободного текста в машиночитаемых полях) | H.5 REASON_CODES; H.6 DECISION_REASON_CODES | [ПРИНЯТО] |
| Время — только из данных события (`event_time`, ISO-8601 UTC); системное время не входит в вычислительные поля | H.6 (запрет datetime.now в ядре) | [ПРИНЯТО] |
| Processing timestamp — отдельное НЕ-identity поле на границах I/O (аудит/экспорт); в identity-хеши записей не входит | решение владельца V-9=B (H.6.2.1) | [ПРИНЯТО ВЛАДЕЛЬЦЕМ] |
| Ноль I/O/сети/случайности/потоков в вычислительном ядре | H.5/H.6 AST-гейты | [ПРИНЯТО] |
| `<layer>_config_sha256` для identity конфигурации слоя | прецедент `decision_config_sha256` [ФАКТ, decision_config.py:138-170] | [ПРЕДЛОЖЕНИЕ N-22] |

## 2. Что Decision Engine УЖЕ предоставляет [ФАКТ]

### 2.1. DecisionResult — 17 полей (decision_model.py:281-328)

`decision` (6 значений закрытой таксономии Q-6); `reasons` (закрытые
наборы по категориям); `entry_part` (status PASSED/BLOCKED/
INDETERMINATE/NOT_EVALUATED + причины); `exit_part` (status
FIRED/NOT_FIRED/INDETERMINATE/NOT_EVALUATED + fired_rules +
primary_rule по Q-4); `score`, `threshold` (конечные float|None);
`conditions_trace` (объединённая трасса entry-условий и exit-правил,
H.6.1.2); `decision_sha256` (canonical, без системного времени);
привязка к событию: `runtime_instance_id`, `execution_run_id`,
`instrument_id`, `event_id`, `event_type`, `sequence_number`,
`stream_epoch`, `state_version_after`; `decision_config_sha256`.

### 2.2. DecisionJournal — 4 вида append-only записей
(decision_journal.py:37-134; чтение 183-205)

| kind | Несёт identity прогона? | Содержимое |
|---|---|---|
| decision (`kind=result.decision`) | ДА — через `result` (полный as_dict) | результат целиком |
| `reset` | частично: только `runtime_instance_id` (+ stream_epoch_after) | решение отсутствует |
| `delivery_failure` | частично: только `runtime_instance_id` | reason_code из ЗАКРЫТОГО словаря H.5 |
| `cadence_not_selected` | частично: только `runtime_instance_id` | причина CADENCE_NOT_SELECTED |

**Наблюдаемый пробел [ФАКТ → G-13]:** сервисные записи (reset /
delivery_failure / cadence_not_selected) НЕ содержат
`execution_run_id`/`instrument_id` — downstream обязан разрешать
identity через привязку `runtime_instance_id → instance/RunSpec`,
которую предоставляет glue-код владельца (или Reader, стадия H.7.0).

### 2.3. Прочие готовые механизмы

* `DecisionState.snapshot()` — детерминированный снимок состояния
  решений (prev/seen_events/suspended) [ФАКТ, decision_state.py:177-193];
* `DecisionJournal.digest()` / `digest_for()` — digest журнала
  [ФАКТ, decision_journal.py:199-205];
* свойства движка: `profile_hash`, `config_hash`, `definition_sha256`,
  `decision_config_sha256`, `condition_keys`, `normalized_params`
  [ФАКТ, decision_engine.py:210-254];
* дедуп: H.3 DuplicateEvent (проверка №7) → H.6 P-19 (реестр
  (instance, epoch, event_id) + приостановка) → append-only журнал
  [ФАКТ].

### 2.4. Чего следующему слою НЕ хватает (→ контракты DC)

| Не хватает | Контракт |
|---|---|
| типизированного потока потребления (решение/RESET/сбой доставки/приостановка) | DC-1…DC-4 |
| интерпретированного сигнала с собственной identity | DC-5 |
| вердикта риска | DC-6 |
| модели виртуальной позиции и транзишнов | DC-7 |
| модели виртуального ордера/исполнения | DC-8 |
| единого аудит-конверта | DC-9 |
| identity-полей в сервисных записях журнала (см. 2.2) | покрывается DC-1 через Reader |

## 3. DC-1 — DecisionEvent (конверт решения для downstream)

| Атрибут | Значение |
|---|---|
| Источник | Decision Stream Reader (H.7.0) из `DecisionEngine.decide()` результата и/или записи `decision` DecisionJournal |
| Потребитель | Signal Interpreter; Audit Ledger (все слои получают через Reader) |
| Формат | frozen dataclass + `as_dict()` (JSON-безопасный) |

Обязательные поля:

| Поле | Тип | Примечание |
|---|---|---|
| `decision_sha256` | str hex64 | первичный ключ идемпотентности [ФАКТ — вычисляется H.6] |
| `runtime_instance_id` | str | |
| `execution_run_id` | str | из result |
| `instrument_id` | str | из result |
| `event_id` | str | |
| `event_type` | str | закрытый набор H.3 |
| `sequence_number` | int ≥ 1 | |
| `stream_epoch` | int ≥ 1 | |
| `state_version_after` | int | ТОЛЬКО из DispatchOutcome [ФАКТ, P-20] |
| `decision` | str | 6 значений Q-6 |
| `result` | Mapping | полный `DecisionResult.as_dict()` — без дублирования полей в конверте |
| `decision_config_sha256` | str | identity конфигурации решений |
| `source` | str | `INLINE` (из decide()) или `JOURNAL` (replay) — диагностика, не влияет на identity |

Правила валидации: все идентификаторы непустые строки; hex64 —
regex; согласованность `result.*` и полей конверта (Reader
перекрёстно проверяет; расхождение — ошибка состояния Reader'а,
зеркало P-23 fail-closed).

Идемпотентность: `(слой-потребитель, decision_sha256)` — выдача
DecisionEvent с тем же `decision_sha256` тому же потребителю
запрещена (Reader хранит реестр выданных; повтор — ошибка состояния
Reader'а + приостановка, прецедент P-19).

Обработка ошибок: некорректный результат (нарушение закрытых наборов
Q-6) невозможен от H.6 [ФАКТ — fail-closed сборка]; Reader
перепроверяет структурно и при расхождении фиксирует
READER_STATE_ERROR (свой StateError), НЕ маскируя в
DecisionEvent.

Отсутствие данных: `decide()` вернул None (RESET/каденция) —
DecisionEvent НЕ создаётся; создаются DC-2 / запись cadence
(раздел DC-4).

Повторное событие: невозможность на уровне H.3/H.6 [ФАКТ]; защита
глубины — реестр Reader'а (см. выше).

RESET: при ResetNotice Reader обязан очистить реестр выданных
`decision_sha256` ТОЛЬКО для этого runtime_instance_id (новый поток
событий; audit-история сохраняется).

## 4. DC-2 — ResetNotice (уведомление о сбросе)

| Атрибут | Значение |
|---|---|
| Источник | Reader из DispatchOutcome(kind="reset") / записи `reset` журнала H.6 |
| Потребитель | ВСЕ stateful слои downstream (Interpreter, Risk Gate, Position Manager, Ledger) |
| Формат | frozen dataclass |

Обязательные поля: `runtime_instance_id`; `trigger` (`"event"` |
`"api"` [ФАКТ, ResetSignal.decision_input.py:40]); `stream_epoch_after`
(НОВАЯ эпоха [ФАКТ, instance.py:543-599]); `state_version_after`;
`event_id`, `sequence_number` (nullable для trigger="api");
`execution_run_id`, `instrument_id` — РАЗРЕШАЮТСЯ Reader'ом через
привязку instance (закрывает пробел 2.2) [ПРЕДЛОЖЕНИЕ].

Правила валидации: `stream_epoch_after == event.stream_epoch + 1`
для trigger="event" [ФАКТ — та же проверка в H.6,
decision_engine.py:619-623]; trigger из закрытого набора.

Идемпотентность: повторная выдача ResetNotice того же
`(runtime_instance_id, stream_epoch_after)` запрещена (реестр
Reader'а).

Обработка ошибок: ResetNotice с неизвестной связкой
runtime_instance_id — READER_INPUT_ERROR (слой не угадывает
identity).

Отсутствие данных: state_version_after может быть None (trigger="api")
— поле явно nullable, отказ подмены.

Повторное событие: повтор RESET того же события структурно исключён
(дедуп H.3/H.6) [ФАКТ].

RESET-правила downstream: каждый слой обязан (а) удалить ВСЁ
мутабельное состояние экземпляра, включая реестры идемпотентности
этого экземпляра; (б) сохранить append-only аудит; (в) ключи нового
состояния включают stream_epoch_after (N-14) — записи старой эпохи
недостижимы структурно.

## 5. DC-3 — SuspensionNotice (уведомление о приостановке)

| Атрибут | Значение |
|---|---|
| Источник | Reader: перехват DecisionStateError от `decide()` и/или `engine.state.is_suspended(rid)` [ФАКТ, decision_engine.py:466-471, decision_state.py:159-175] |
| Потребитель | все слои: СТОП обработки решений экземпляра; Ledger — запись аудита |
| Формат | frozen dataclass |

Поля: `runtime_instance_id`; `reason` (строка причины приостановки из
DecisionState [ФАКТ]); `origin` (`DECIDE_RAISED` | `STATE_FLAG`);
`event_id`/`stream_epoch` nullable (если приостановка возникла на
конкретном событии).

Поведение: downstream НЕ выполняет НИКАКИХ действий по решениям
экземпляра до ResetNotice; обработка ДРУГИХ экземпляров продолжается
(изоляция P-24 [ФАКТ — susp isolation по ключу]); повторные
SuspensionNotice с той же причиной — идемпотентный no-op с фиксацией
факта в аудите Reader'а.

Восстановление: ТОЛЬКО внешний сброс владельца — decide(kind="reset")
→ `DecisionState.on_reset` снимает приостановку [ФАКТ,
decision_state.py:143-157]; downstream узнаёт об этом по ResetNotice.

Запрет: downstream НЕ вызывает `DecisionState.clear_suspension()`
самостоятельно (прецедент «приостановка снимается внешним сбросом
владельца» P-24 [ПРИНЯТО]).

## 6. DC-4 — DeliveryFailureNotice и фиксация cadence

| Атрибут | Значение |
|---|---|
| Источник | записи `delivery_failure` журнала H.6 [ФАКТ, decision_journal.py:107-134]; записи `cadence_not_selected` [ФАКТ, 64-81] |
| Потребитель | Audit Ledger (аудит-только);НИКАКИЕ торговые слои не получают эти элементы |
| Формат | frozen dataclass |

Поля DeliveryFailureNotice: event_id/event_type/sequence_number/
stream_epoch (nullable); `runtime_instance_id` (nullable — при
NO_INSTANCE_FOR_KEY адресат не разрешён [ФАКТ, dispatcher.py:64-87]);
`reason_code` — ТОЛЬКО закрытый словарь H.5 {OK, H3_REJECTED,
NO_INSTANCE_FOR_KEY, NO_ACTIVE_TARGET, AMBIGUOUS_TARGET} [ФАКТ];
`error`.

Правило смешивания словарей: коды доставки H.5 НИКОГДА не попадают
в словари причин downstream (прецедент разделения словарей H.6
[ПРИНЯТО, decision_journal.py:113-118]).

CADENCE_NOT_SELECTED: не «сигнал отсутствия решения», а штатная
фиксация каденции Q-5; в торговые слои не попадает, в аудит
попадает [ПРИНЯТО Q-5].

Отсутствие данных: элементы создаются только при фактической записи
в журнале; Reader не синтезирует фиктивные сбои.

## 7. DC-5 — SignalRecord (интерпретированный сигнал)

| Атрибут | Значение |
|---|---|
| Источник | Signal Interpreter (H.7.1), вход DC-1 |
| Потребитель | Risk Gate; Audit Ledger |
| Формат | frozen dataclass + as_dict() |

Обязательные поля:

| Поле | Тип | Примечание |
|---|---|---|
| `signal_sha256` | str hex64 | `canonical_sha256(payload)`, payload включает ВСЕ поля ниже |
| `decision_sha256` | str | родословная (N-15) |
| `interpretation_policy_version` | str | версия политики интерпретации; входит в signal_sha256 |
| `runtime_instance_id`, `execution_run_id`, `instrument_id` | str | наследуются |
| `event_id`, `event_type`, `sequence_number`, `stream_epoch`, `state_version_after` | как в DC-1 | родословная до исходного события |
| `signal_kind` | str | закрытый набор: `ENTRY_SIGNAL` \| `EXIT_SIGNAL` \| `NO_SIGNAL` \| `ERROR_SIGNAL` — СЛОВАРЬ УТВЕРЖДЁН владельцем (V-11=ACCEPT, H.6.2.1) |
| `entry_status` / `exit_status` | str | статусы частей DecisionResult [ФАКТ] |
| `score`, `threshold` | float\|None | без изменений из результата |
| `strength_basis` | Mapping\|None | ТОЛЬКО производные от score/threshold (например delta), без новых торговых вычислений |
| `decision_config_sha256` | str | |

Правила валидации: `signal_kind=ENTRY_SIGNAL` возможен только при
`decision ∈ {ENTRY_CANDIDATE}`; `EXIT_SIGNAL` — только при
`decision ∈ {EXIT_CANDIDATE}`; NO_SIGNAL — NO_DECISION/ENTRY_REJECTED/
EXIT_REJECTED; ERROR_SIGNAL — DECISION_ERROR; соответствие
проверяется при сборке (fail-closed, прецедент build_decision_result).

Идемпотентность: один DecisionResult → один SignalRecord; ключ
`decision_sha256` (интерпретация детерминированная, поэтому
signal_sha256 для того же результата и той же политики — одинаков).

Ошибки: нарушение соответствия kind ↔ decision — INTERPRETER_STATE_ERROR.

Отсутствие данных: entry/exit части NOT_EVALUATED → соответствующие
поля статусов переносятся как есть; strength_basis=None.

Повторное событие: невозможен (idempotency по decision_sha256).

RESET: очистка реестра сигналов экземпляра (audit сохраняется).

## 8. DC-6 — RiskVerdict (вердикт риска)

| Атрибут | Значение |
|---|---|
| Источник | Risk Gate (H.7.2), входы DC-5 + read-only просмотр состояния позиции |
| Потребитель | Virtual Position Manager; Audit Ledger |
| Формат | frozen dataclass |

Поля: `verdict_sha256`; `signal_sha256` (родословная);
`decision_sha256`; `decision_config_sha256`; `risk_policy_version`
(строка владельца); `allowed` (bool); `reason_code` — ЗАКРЫТЫЙ
словарь `{RISK_POLICY_ABSENT, RISK_POLICY_DENIED,
RISK_LIMIT_EXCEEDED, RISK_STATE_UNAVAILABLE, RISK_ALLOWED}`
(состав — [ОТКРЫТО V-5], начальный набор — предложение);
`details` (Mapping, JSON-безопасный, без свободного текста в
машиночитаемых полях).

Правила: `allowed=True` ⇔ `reason_code=RISK_ALLOWED`;
политика не задана → allowed=False, reason=RISK_POLICY_ABSENT
(fail-closed; подтверждение умолчания — [ОТКРЫТО V-5]); каждый
вердикт записывается в append-only журнал слоя риска.

Идемпотентность: повторная проверка того же signal_sha256 при той же
политике → тот же verdict (детерминизм); повторное ПРИМЕНЕНИЕ
вердикта к позиции запрещено на слое позиции (DC-7).

RESET: очистка счётчиков/лимитов экземпляра; журнал сохраняется.

## 9. DC-7 — VirtualPosition и PositionTransition

| Атрибут | Значение |
|---|---|
| Источник | Virtual Position Manager (H.7.3); входы DC-5 + DC-6.allowed |
| Потребитель | Virtual Execution Engine (опционально, H.7.5); Audit Ledger; Risk Gate (read-only) |
| Формат | frozen dataclass + append-only журнал транзишнов |

Identity позиции [ПРЕДЛОЖЕНИЕ, зеркалирует H.3 — ФАКТ
manager.py:193-207]: `position_key = (execution_run_id, instrument_id,
definition_sha256, profile_hash)`; итоговое имя position_id —
[ОТКРЫТО V-1].

Поля PositionTransition: `transition_sha256`; `position_key`-поля;
`decision_sha256` → `signal_sha256` → `verdict_sha256` (полная
родословная N-15); `stream_epoch`, `event_id`, `state_version_after`;
`transition_kind` — ЗАКРЫТЫЙ набор `{OPENED, INCREASED, DECREASED,
CLOSED, REJECTED_SIGNAL_WITHOUT_POSITION, REJECTED_DUPLICATE}`
(состав — [ОТКРЫТО V-6]); количественные поля (qty, price, fees) —
ЗАПОЛНЯЮТСЯ ТОЛЬКО из данных владельца (параметры профиля/политика
[V-2/V-3/V-4]); базовый контракт оставляет их nullable с явным
требованием политики до активации слоя.

Правила: транзишн применяется ровно один раз на decision_sha256
(реестр применённых — идемпотентность слоя); EXIT_SIGNAL при
отсутствующей позиции — не ошибка, а фиксируемая диагностическая
категория [ОТКРЫТО V-6]; ENTRY при открытой позиции — политика
владельца (pyramid/ignore/reject) [ОТКРЫТО V-6].

Ошибки: попытка применить вердикт с allowed=False — ошибка
СОСТОЯНИЯ слоя (нарушение протокола), не транзишн.

RESET: позиция экземпляра закрывается служебной записью
RESET_CLEARING (аудит сохраняется), состояние — FLAT.

Отсутствие данных: цена события отсутствует в DecisionResult
[ФАКТ — результат H.6 не содержит цен]; цена для количественных
полей берётся из источника владельца (RuntimeState.last_price через
state_payload [ФАКТ, instance.py:790-794] / политика [V-3]) — до
решения V-3 слой не активируется.

## 10. DC-8 — VirtualOrder и VirtualFill (стадия H.7.5, опциональная)

| Атрибут | Значение |
|---|---|
| Источник | Virtual Execution Engine; активен ТОЛЬКО при явном разрешении [N-12] |
| Потребитель | Virtual Position Manager (fills); Audit Ledger |
| Формат | frozen dataclass |

Поля VirtualOrder: `order_sha256`; родословная (verdict_sha256 →
signal_sha256 → decision_sha256); `side` (закрытый набор);
`quantity_basis` (данные владельца [V-2]); `order_policy_version`;
`created_event_binding` (event_id/epoch/state_version).
Поля VirtualFill: `fill_sha256`; `order_sha256`; цена — по политике
владельца [ОТКРЫТО V-3]; время — по принятой политике V-9=B
(отдельное не-identity поле); без них fill не собирается
(fail-closed).

Правила: ни один другой слой не создаёт ордероподобные объекты
(N-12); порядок «заказ → fill» детерминирован политикой; fill
применяется к позиции ровно один раз.

Ошибки/отсутствие данных: политика исполнения не задана → слой
не активируется, причина EXECUTION_NOT_PERMITTED в аудите.
RESET: отмена незавершённых виртуальных ордеров экземпляра
служебной записью (аудит сохраняется).

## 11. DC-9 — AuditRecord (единый аудит-конверт)

| Атрибут | Значение |
|---|---|
| Источник | Audit Ledger (H.7.4) — единственный записывающий в общий аудит |
| Потребитель | владелец (экспорт/инспекция); будущие отчётные стадии |
| Формат | frozen Mapping, append-only |

Поля: `audit_index` (монотонный int в рамках прогона);
`layer` (закрытый набор: DECISION_STREAM/SIGNAL/RISK/POSITION/
EXECUTION/LEDGER); `record_kind`; `record_sha256` (identity записи
слоя); `decision_sha256` (если применимо); `runtime_instance_id`;
`event_id`/`stream_epoch` (если применимо); `payload` (полная запись
слоя); `run_identity` (execution_run_id + run_spec-хеши [ФАКТ,
run_registry.py:109-127]); `time_policy` — метки времени по принятой
политике V-9=B (H.6.2.1): event time и processing timestamp как
отдельные поля, не входящие в identity-хеши; `prev_audit_sha256` —
цепочка хешей (tamper-evident).

Правила: запись только append; сверка с digest'ами журналов слоёв
(`DecisionJournal.digest()` [ФАКТ] + digest'ы downstream-журналов)
— периодическая и по требованию; расхождение digest — аудит-инцидент,
не молчаливая поправка.

## 12. Сводная таблица контрактов

| ID | Источник → Потребитель | Ключ идемпотентности | RESET |
|---|---|---|---|
| DC-1 | Reader → все | decision_sha256 | очистка реестра экземпляра |
| DC-2 | H.6/H.5 → все | (rid, stream_epoch_after) | сам является RESET-сигналом |
| DC-3 | H.6 → все | (rid, reason) | снимается только ResetNotice |
| DC-4 | журнал H.6 → Ledger | запись журнала | не применимо (audit) |
| DC-5 | Interpreter → Risk | decision_sha256 | очистка реестра сигналов |
| DC-6 | Risk → Position | signal_sha256 | очистка счётчиков |
| DC-7 | Position → Ledger/Exec | decision_sha256 | RESET_CLEARING |
| DC-8 | Execution → Position/Ledger | order_sha256 | отмена незавершённых |
| DC-9 | Ledger → владелец | audit_index + цепочка хешей | audit не очищается |
