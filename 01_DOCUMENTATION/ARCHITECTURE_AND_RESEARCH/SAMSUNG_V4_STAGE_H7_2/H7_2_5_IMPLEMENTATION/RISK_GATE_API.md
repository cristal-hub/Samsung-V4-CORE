# SAMSUNG V4 — STAGE H.7.2.5
# RISK_GATE_API — ФАКТИЧЕСКИЙ ПУБЛИЧНЫЙ API ПАКЕТА risk_gate/

**Дата:** 2026-12-03.
**Назначение:** документация ФАКТИЧЕСКИ реализованного публичного API
пакета `risk_gate/` (не желаемой архитектуры). Имена и семантика —
утверждённые документы H.7.2 (редакция H.7.2.4: RQ-1…RQ-12 и V-5 —
APPROVED; V-11=ACCEPT); сигнатуры соответствуют
`PUBLIC_API_AND_DEPENDENCIES.md` §4.
**Базовый commit:** `7a87c20a38487e64d8191eacaeffcfe5cb855b76`.

---

## 1. Экспорт пакета (`risk_gate/__init__.py`, `__all__`)

Экспорт — дословно через `__init__.py` (прецедент
`signal_interpretation/__init__.py`); никаких скрытых экспортов.
Bootstrap: `import decision_engine`, `import decision_stream`,
`import signal_interpretation` до собственных импортов (подключение
корней H.2/H.3 к `sys.path` — принятый паттерн).

| Категория | Имена |
|---|---|
| Компонент | `RiskGate` |
| Контракты | `RiskVerdict` (DC-6), `RiskProfile`, `ConstraintSpec`, `RiskContext`, `RiskJournal` |
| Реестры/словари | `RISK_CONSTRAINT_GROUPS`, `RISK_CONTEXT_SECTIONS`, `VERDICT_STATUS_VALUES`, `RISK_REASON_CODES`, `VERDICT_IDENTITY_PAYLOAD_FIELDS`, `ROUTABLE_SIGNAL_KINDS`, `ALLOWED_RECORD_KINDS`, `AUDIT_ONLY_RECORD_KINDS` |
| Константы групп | `MAX_ACTIVE_POSITIONS`, `MAX_POSITIONS_PER_INSTRUMENT`, `MAX_INSTRUMENT_EXPOSURE`, `MAX_TOTAL_EXPOSURE`, `MIN_PERIOD_PNL`, `MAX_CONSECUTIVE_LOSSES` |
| Константы разделов | `PORTFOLIO_POSITIONS`, `INSTRUMENT_EXPOSURE`, `TOTAL_EXPOSURE`, `CUMULATIVE_RESULT`, `CONSECUTIVE_LOSSES` |
| Константы статусов | `VERDICT_PERMITTED`, `VERDICT_BLOCKED`, `VERDICT_INDETERMINATE`, `VERDICT_ERROR` |
| Константы причин | `RISK_ALLOWED`, `RISK_POLICY_ABSENT`, `RISK_POLICY_DENIED`, `RISK_LIMIT_EXCEEDED`, `RISK_STATE_UNAVAILABLE`, `RISK_INTEGRITY_VIOLATION`, `RISK_INTERNAL_ERROR` |
| Константы kind журнала | `RECORD_KIND_VERDICT`, `RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION`, `RECORD_KIND_RESET`, `RECORD_KIND_RESET_REPEAT`, `RECORD_KIND_RISK_GATE_EVALUATION_ERROR` |
| Identity/валидация | `profile_identity_payload`, `context_identity_payload`, `validate_context_structure` |
| Ошибки | `RiskGateError`, `RiskGateConfigError`, `RiskGateInputError`, `RiskGateStateError`, `RiskGateEvaluationError` |

Версия пакета: `risk_gate.__version__ == "1.0.0"`.

## 2. Класс `RiskGate` (`risk_gate/gate.py`)

Инфраструктурный компонент-гейт (имя утверждено, V-11=ACCEPT).
Конструктор БЕЗ параметров: настраиваемых торговых параметров нет;
пороги приходят ТОЛЬКО с `RiskProfile` владельца.

```python
class RiskGate:
    def __init__(self) -> None: ...

    # --- регистрация политики -------------------------------------------
    def set_profile(self, runtime_instance_id: str,
                    profile: RiskProfile) -> None: ...
    def profile_for(self, runtime_instance_id: str) -> Optional[RiskProfile]: ...

    # --- основная проверка ----------------------------------------------
    def check(self, signal: SignalRecord,
              context: Optional[RiskContext] = None, *,
              processing_timestamp: Optional[str] = None) -> RiskVerdict: ...

    # --- RESET (DC-2) -----------------------------------------------------
    def apply_reset(self, notice: ResetNotice, *,
                    processing_timestamp: Optional[str] = None) -> None: ...

    # --- чтение состояния (диагностика/тесты) -----------------------------
    def is_processed(self, runtime_instance_id: str,
                     signal_sha256: str) -> bool: ...
    def verdict_for(self, runtime_instance_id: str,
                    signal_sha256: str) -> Optional[RiskVerdict]: ...
    def epoch_floor(self, runtime_instance_id: str) -> Optional[int]: ...
    def state_snapshot(self) -> Mapping[str, Any]: ...

    @property
    def journal(self) -> RiskJournal: ...
```

### 2.1. `set_profile(runtime_instance_id, profile) -> None`

* Регистрация/замена профиля экземпляра (scope — `runtime_instance_id`,
  RQ-8 A; один активный профиль на экземпляр, RQ-7 A).
* Некорректный вход (не-`RiskProfile`, пустой/не-строковый rid) —
  `RiskGateConfigError` ДО любых мутаций; состояние не изменяется;
  запись журнала НЕ пишется.
* Правило смены (RQ-9 A — APPROVED): профиль с ИНЫМ
  `risk_policy_sha256` регистрируется ТОЛЬКО при пустом реестре
  идемпотентности текущей эпохи (граница RESET / до первого сигнала);
  иначе — `RiskGateStateError`, состояние не изменяется, запись
  журнала НЕ пишется. Повторная регистрация того же профиля
  (совпадение sha) — идемпотентный no-op.
* Профиль не валидируется повторно при регистрации: контракт
  `RiskProfile` самоверифицируется в КОНСТРУКТОРЕ (fail-closed; профиль
  с произвольным sha не существует), поэтому некорректный профиль не
  может быть подан в `check()`.

### 2.2. `check(signal, context=None, *, processing_timestamp=None) -> RiskVerdict`

Конвейер `ARCHITECTURE_H7_2.md` §4; канонический порядок —
`H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md` §2 (обязателен и одинаков
для всех реализаций). Вход: DC-5 `SignalRecord` (H.7.1), опциональный
`RiskContext`, опциональная метка владельца `processing_timestamp`
(V-9=B: не-identity поле записи журнала; Risk Gate часы не читает).

Канонические шаги:

1. Типовая валидация входа: не-`SignalRecord` → `RiskGateInputError`
   (ноль побочных эффектов). Контекст на шаге 1 НЕ анализируется.
2. Протокол маршрутизации: только `ENTRY_SIGNAL`/`EXIT_SIGNAL`;
   `NO_SIGNAL`/`ERROR_SIGNAL` → `RiskGateInputError` (ноль побочных
   эффектов; Risk Gate для них не вызывается — матрица H.6.2 §5).
3. Guard-ы состояния (S-3/N-14): (a) `signal.stream_epoch < floor`
   экземпляра → `RiskGateStateError`; (b) финальный вердикт для
   `signal_sha256` уже существует → `RiskGateStateError` (ERROR-исходы
   слот НЕ занимают — повтор после исправления контекста возможен).
4. Класс A — структурная проверка ПЕРЕДАННОГО RiskContext
   (`validate_context_structure`), для ЛЮБОГО переданного контекста
   независимо от signal_kind и наличия профиля: нарушение →
   `RiskGateInputError`; вердикт НЕ создаётся, запись журнала НЕ
   пишется, реестр НЕ мутирует.
5. Класс B — связка и свежесть (только для контекста, прошедшего
   класс A; выполняется ДО развилки по signal_kind и ДО проверки
   наличия профиля): `runtime_instance_id`/`execution_run_id`/
   `instrument_id` == полям DC-5; предикат F-1 — СТРОГОЕ равенство
   `context.stream_epoch == signal.stream_epoch` И
   `context.state_version == signal.state_version_after` (RQ-5 A).
   Нарушение → возвращаемый `RiskVerdict` `verdict_status=ERROR`,
   `reason_code=RISK_INTEGRITY_VIOLATION`, `allowed=False`:
   audit-only запись kind=`risk_gate_integrity_violation`; реестр
   идемпотентности НЕ занимает.
6. Развилка по signal_kind: `EXIT_SIGNAL` — integrity-only
   pass-through: риск-группы НЕ оцениваются (путь EXIT физически не
   содержит сравнений с лимитами входа); финальный `PERMITTED` /
   `RISK_ALLOWED`, `evaluation_complete=True`;
   `risk_context_sha256=None` при отсутствии контекста (фиктивный хеш
   запрещён), реальный хеш при переданном; `not_applicable_groups` =
   полный реестр шести групп. `ENTRY_SIGNAL` → шаг 7.
7. ENTRY: профиль отсутствует → финальный `BLOCKED` /
   `RISK_POLICY_ABSENT` (`evaluation_complete=False`,
   `risk_policy_*=None`); регистрируется как финальный.
   Профиль есть → шаг 8.
8. ENTRY: оценка ВКЛЮЧЁННЫХ групп в каноническом порядке (lex по коду
   группы): раздел группы не объявлен (или контекст не передан) →
   финальный `INDETERMINATE` / `RISK_STATE_UNAVAILABLE`
   (`not_evaluated_groups`, `evaluation_complete=False`; отсутствующие
   данные НИКОГДА не интерпретируются как ноль — RQ-3/RQ-6);
   `observed >= limit` (MAX_*) или `observed < limit`
   (MIN_PERIOD_PNL) → финальный `BLOCKED` / `RISK_LIMIT_EXCEEDED`
   (`triggered_constraints` = {group_code, observed, limit}, lex);
   все включённые группы пройдены → финальный `PERMITTED` /
   `RISK_ALLOWED`. Единственная полнота-семантика: ХОТЯ БЫ ОДНА
   недостоверная включённая группа → INDETERMINATE
   (`triggered_constraints` пуст).
9. Мутации (только после успешной оценки): финальный вердикт —
   реестр `signal_sha256 → verdict_sha256` + запись kind=`verdict`
   (payload = `RiskVerdict.as_dict()`); ERROR-исход класса B —
   реестр НЕ изменяется + audit-only запись; класс A — ни вердикта,
   ни записи, ни мутаций. Порядок фиксации: audit-запись ПЕРЕД
   реестром (audit-first; «реестр без аудита» исключён).

Возврат: DC-6 `RiskVerdict` (frozen, self-verifying identity) — для
финальных исходов и ERROR-исхода класса B; класс A прерывается
исключением.

Согласование сигнатуры с документацией: в утверждённом скелете §4
`PUBLIC_API_AND_DEPENDENCIES.md` параметр `context` показан без
значения по умолчанию; реализация задаёт `context=None` по умолчанию —
прямое следствие утверждённого правила «context опционален; `check(
signal, context=None)` легален» (RQ-1/RQ-3, редакция H.7.2.1; §8 того
же документа демонстрирует вызов `gate.check(signal, context, …)`).
Позиционно-именованная передача `context` и keyword-only
`processing_timestamp` соответствуют скелету дословно.

### 2.3. `apply_reset(notice, *, processing_timestamp=None) -> None`

* DC-2 `ResetNotice` (decision_stream H.7.0). Не-`ResetNotice` →
  `RiskGateInputError`.
* Устаревший/внеочередной RESET (`stream_epoch_after < floor`) →
  `RiskGateStateError`; состояние не изменяется; записи нет.
* Повтор того же `(runtime_instance_id, stream_epoch_after)` —
  идемпотентный no-op + audit-only запись kind=`reset_repeat`
  (payload: `ResetNotice.as_dict()` + `observation="repeat_noop"`).
* Применение: очистка реестра идемпотентности и установка floor
  ТОЛЬКО указанного rid; журнал сохраняется (append-only — S-11);
  ранее выданные вердикты не аннулируются; профиль НЕ удаляется
  (после RESET — окно законной смены профиля до первого сигнала
  новой эпохи, RQ-9); запись kind=`reset` (payload: `ResetNotice
  .as_dict()` + `cleared_signals`); другие экземпляры не затрагиваются
  (S-5).

### 2.4. Чтение состояния

* `is_processed(rid, signal_sha256)` — есть ли ФИНАЛЬНЫЙ вердикт в
  пределах текущей эпохи (после RESET — False).
* `verdict_for(rid, signal_sha256)` — зарегистрированный ФИНАЛЬНЫЙ
  вердикт или None; ERROR-исходы и диагностики — ТОЛЬКО через журнал
  (FAIL_CLOSED §4).
* `epoch_floor(rid)` — floor эпохи (None — RESET не наблюдался).
* `state_snapshot()` — детерминированный JSON-снимок (instances:
  processed sha→verdict_sha256, epoch_floor, applied_resets,
  risk_policy_sha256; journal_count; journal_digest) — прецедент
  state_snapshot H.7.1.
* `journal` — свойство, возвращает `RiskJournal` (append-only).

## 3. Контракты данных (frozen dataclass + `as_dict()`, самоверификация)

### 3.1. `RiskProfile` (`risk_gate/policy.py`)

Поля: `risk_policy_sha256` (hex64, canonical), `profile_id`
(непустой), `risk_policy_version` (непустой), `constraints`
(Mapping group_code → `ConstraintSpec`; НЕ пустой — RQ-2 A;
ключи ⊆ `RISK_CONSTRAINT_GROUPS`). `ConstraintSpec`:
`enabled: bool` (строго), `limit` (конечное число, bool/NaN/±Infinity
запрещены; счётные группы — int ≥ 0; экспозиции — конечные ≥ 0;
MIN_PERIOD_PNL — любое конечное). Нарушения → `RiskGateConfigError`
при конструировании. `risk_policy_sha256` = canonical_sha256
(payload всех полей, кроме самого sha) — верифицируется
конструктором (fail-closed; профиль с произвольным sha не
существует). `as_dict()` — плоский JSON-словарь.

### 3.2. `RiskContext` (`risk_gate/context.py`)

Поля identity/происхождения: `risk_context_sha256` (hex64,
canonical), `risk_context_version`, `context_id`,
`runtime_instance_id`, `execution_run_id`, `instrument_id` (непустые
строки), `stream_epoch` (int ≥ 1), `state_version` (int), `state_sha256`
(hex64 или None). Разделы: `provided_sections` — tuple кодов ЗАКРЫТОГО
реестра `RISK_CONTEXT_SECTIONS` (lex, без дубликатов);
`active_positions_count`/`instrument_positions_count`/`consecutive_losses`
(int ≥ 0 или None), `instrument_exposure`/`total_exposure` (конечные
≥ 0 или None), `period_pnl` (конечное число или None; может быть
отрицательным). NaN/±Infinity запрещены везде. Двусторонняя
согласованность: объявлен раздел, поле None → InputError; поле ≠ None,
раздел не объявлен → InputError; код вне реестра → InputError.
`risk_context_sha256` = canonical_sha256(payload всех полей, кроме
самого sha) — верифицируется конструктором. Конструктор выполняет
СТРУКТУРНУЮ валидацию КЛАССА A; deep-freeze (READ ONLY DATA).
Связка/свежесть относительно сигнала (класс B) — зона `RiskGate.check()`
(шаг 5), не конструктора.

`validate_context_structure(context)` — публичная функция класса A
(переиспользуется конвейером `check()` как канонический шаг 4).

### 3.3. `RiskVerdict` (DC-6; `risk_gate/verdict.py`)

Поля (полный перечень — `DATA_CONTRACTS_H7_2.md` §2.1): родословная
`signal_sha256`/`decision_sha256`/`decision_config_sha256` + блок
события (`event_id`, `event_type`, `sequence_number`, `stream_epoch`,
`state_version_after`) + `runtime_instance_id`/`execution_run_id`/
`instrument_id` + `signal_kind` (verbatim DC-5) + пара
`risk_policy_version`/`risk_policy_sha256` (оба None или оба не-None)
+ `risk_context_sha256` (None ⇔ контекст не передан; фиктивный хеш
запрещён) + `verdict_status`/`allowed`/`reason_code` +
`triggered_constraints` (Mapping {group_code, observed, limit}, lex) +
`not_evaluated_groups` / `not_applicable_groups` (lex, без дубликатов)
+ `evaluation_complete`. `verdict_sha256` = canonical_sha256(identity
payload всех полей, кроме самого sha). Нарушение любого правила
§2.3 (1–13) → `RiskGateEvaluationError` (дефект сборки одного
элемента; вердикт не существует). Инварианты: `allowed` ⇔ PERMITTED;
PERMITTED ⇒ `RISK_ALLOWED` и `evaluation_complete=True`; EXIT —
только PERMITTED/ERROR, `not_applicable_groups` = полный реестр;
INDETERMINATE — только ENTRY, непустой `not_evaluated_groups`;
ERROR ⇒ `RISK_INTEGRITY_VIOLATION` и `evaluation_complete=False`;
непустой `triggered_constraints` ⇒ BLOCKED/RISK_LIMIT_EXCEEDED;
пересечения групп запрещены; `processing_timestamp` в вердикте НЕ
существует (V-9=B).

## 4. `RiskJournal` (`risk_gate/journal.py`)

Append-only журнал проверок (единственный писатель — RiskGate).
API — точное зеркало `SignalJournal` H.7.1:
`all_records()`, `journal_for(rid)`, `count()`, `count_for(rid)`,
`digest()`, `digest_for(rid)`; `append(*, kind, runtime_instance_id,
payload, processing_timestamp=None)` — внутренняя операция RiskGate
(внешний код потребляет журнал только через методы чтения).

Закрытые kind записей (ровно пять):

| kind | Содержимое | Статус |
|---|---|---|
| `verdict` | полный `RiskVerdict.as_dict()` | единственный не-audit-only: фактическая выдача ФИНАЛЬНОГО вердикта |
| `risk_gate_integrity_violation` | полный `RiskVerdict.as_dict()` (ERROR) + `integrity_violation` {mismatched_binding_fields, stream_epoch_equal, state_version_equal} | audit-only (класс B) |
| `reset` | `ResetNotice.as_dict()` + `cleared_signals` | audit-only |
| `reset_repeat` | `ResetNotice.as_dict()` + `observation="repeat_noop"` | audit-only |
| `risk_gate_evaluation_error` | {phase, runtime_instance_id, error_class, detail} | audit-only |

`record_sha256` = canonical_sha256(identity-части: record_index/kind/
runtime_instance_id/payload); `processing_timestamp` — не-identity
поле записи, исключён из record_sha256 и digest'ов (V-9=B). Записи
deep-frozen; RESET журнал не очищает; для одного `signal_sha256` —
не более одной записи kind=`verdict` в пределах (rid, эпоха);
несколько ERROR-диагностик одного сигнала допустимы.

## 5. Иерархия ошибок (`risk_gate/errors.py`, зеркало P-23)

```
RiskGateError(Exception)
 ├─ RiskGateConfigError      — при конструировании RiskProfile/
 │                             ConstraintSpec (типы, NaN/±Infinity,
 │                             неизвестная группа, ПУСТОЙ constraints,
 │                             хеш не совпал) и при регистрации
 │                             (set_profile: не-RiskProfile, пустой rid).
 │                             Состояние не изменяется; записи нет.
 ├─ RiskGateInputError       — некорректный вход check()/apply_reset():
 │                             не тот тип объекта; NO_SIGNAL/
 │                             ERROR_SIGNAL в check(); класс A
 │                             (структурно некорректный RiskContext);
 │                             недопустимая processing_timestamp.
 │                             Вердикта нет; записи нет; реестр не
 │                             мутирует. Не приостанавливает обработку.
 ├─ RiskGateStateError       — расстройка состояния: повтор
 │                             signal_sha256 с финальным вердиктом;
 │                             запись старой эпохи (stream_epoch <
 │                             floor); устаревший/внеочередной RESET;
 │                             смена профиля при непустом реестре
 │                             эпохи (RQ-9). Состояние не изменяется;
 │                             записи нет; собственной приостановки
 │                             нет (V-12=A; RQ-10).
 └─ RiskGateEvaluationError  — внутренний дефект оценки/сборки ОДНОГО
                               элемента (нарушение инвариантов §2.3,
                               неожиданное исключение конвейера):
                               audit-only запись
                               kind=risk_gate_evaluation_error;
                               вердикта нет; реестр не мутирует;
                               StateError НЕ маскируется; цепочка
                               raise … from exc сохраняется.
```

## 6. Зависимости (фактические)

| Пакет | Используется | Публичность |
|---|---|---|
| `signal_interpretation/` (H.7.1) | `SignalRecord` (DC-5); константы `SIGNAL_KIND_ENTRY_SIGNAL`, `SIGNAL_KIND_EXIT_SIGNAL` | публичный API |
| `decision_stream/` (H.7.0) | `ResetNotice` (DC-2) | публичный API |
| `decision_engine/` (H.6) | только bootstrap-пути | публичный API |
| `validators/` (H.2) | `canonical_sha256`, `deep_freeze`, `jsonable_copy` | принятый публичный примитив |
| stdlib | `math`, `re`, `dataclasses`, `types`, `typing` | — |

Запрещённые зависимости отсутствуют (проверено AST-гейтом — группа I
`risk_gate/tests/test_i_ast_security.py`): нет I/O/сети/файлов/часов/
случайности/потоков/async; нет импортов `virtual_position`/
`virtual_execution`/`audit_ledger` (RQ-11); нет приватных обращений к
принятым компонентам; нет сторонних зависимостей; нет обратных
импортов risk_gate из принятых пакетов.

## 7. Канонический сценарий потребления (glue-оркестрация владельца)

```python
gate = risk_gate.RiskGate()
gate.set_profile(rid, owner_profile)                 # данные владельца
for item in stream:                                  # поток H.7.0
    if isinstance(item, decision_stream.ResetNotice):
        interpreter.apply_reset(item); gate.apply_reset(item)
    elif isinstance(item, decision_stream.DecisionEvent):
        signal = interpreter.interpret(item)
        if signal.signal_kind in ("ENTRY_SIGNAL", "EXIT_SIGNAL"):
            context = build_owner_context(signal)    # glue: RiskContext
                                                     # ИЛИ None (EXIT)
            verdict = gate.check(signal, context,
                                 processing_timestamp=owner_ts)  # опц.
            if verdict.allowed:                      # fail-closed;
                                                     # PERMITTED — только
                                                     # разрешение передачи
                ...                                  # H.7.3 (будущее)
        else:
            pass  # NO_SIGNAL/ERROR_SIGNAL: домен Audit Ledger (V-12=A)
```

Ни один шаг не требует приватных API; повторный прогон по журналу
воспроизводит вердикты и digest (детерминизм — группа H тестов).
