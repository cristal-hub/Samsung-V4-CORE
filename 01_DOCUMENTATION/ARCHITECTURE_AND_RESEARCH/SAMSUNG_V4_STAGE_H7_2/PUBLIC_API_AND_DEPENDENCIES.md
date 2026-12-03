# SAMSUNG V4 — STAGE H.7.2 (РЕДАКЦИЯ H.7.2.4.2)
# PUBLIC_API_AND_DEPENDENCIES — ПУБЛИЧНЫЙ API И ЗАВИСИМОСТИ
# (ИМЕНА И СЕМАНТИКА API УТВЕРЖДЕНЫ — H.7.2.4; РЕАЛИЗАЦИЯ НЕ ВЫПОЛНЕНА)

**Дата:** 2026-12-02 (редакция H.7.2.1 — `context` в `check()` стал
опциональным, зафиксировано правило смены профиля, добавлен
kind-константа integrity-записи журнала; перечень —
`CHANGE_REPORT.md` §2). **Статус:** имена и семантика API УТВЕРЖДЕНЫ владельцем (V-11=ACCEPT;
RQ-1…RQ-12 — APPROVED, H.7.2.4); точные сигнатуры и состав модулей —
предмет БУДУЩЕЙ реализации по ОТДЕЛЬНОМУ implementation SOW
владельца (реализация Risk Gate ЕЩЁ НЕ ВЫПОЛНЕНА). Имя пакета
`risk_gate/` УТВЕРЖДЕНО (V-11=ACCEPT, H.6.2.1). Все ссылки [ФАКТ]
проверены по фактическому коду.

---

## 1. Состав пакета `risk_gate/` [ПРОЕКТ БУДУЩЕЙ РЕАЛИЗАЦИИ — имена утверждены (V-11=ACCEPT, H.6.2.1); компонент ЕЩЁ НЕ РЕАЛИЗОВАН; состав модулей фиксируется в утверждённой архитектуре и ОТДЕЛЬНОМ implementation SOW владельца]

```
risk_gate/
    __init__.py      — публичный API, bootstrap принятых путей, ограничители
    gate.py          — RiskGate: конвейер check(), реестры, apply_reset()
    policy.py        — RiskProfile + RISK_CONSTRAINT_GROUPS + валидация
    context.py       — RiskContext + RISK_CONTEXT_SECTIONS + валидация
    verdict.py       — DC-6 RiskVerdict + VERDICT_STATUS_VALUES +
                       RISK_REASON_CODES + инварианты сборки
    journal.py       — RiskJournal: append-only, record kinds
    errors.py        — иерархия ошибок RiskGate*
    tests/           — матрица A–F (только на стадии РЕАЛИЗАЦИИ)
```

## 2. Почему самостоятельный пакет (§11 ТЗ)

1. Имя `risk_gate/` утверждено владельцем среди downstream-пакетов
   (V-11=ACCEPT: decision_stream/, signal_interpretation/, **risk_gate/**,
   virtual_position/, virtual_execution/, audit_ledger/) — альтернатива
   «не отдельный пакет» переоткрывала бы принятое решение.
2. Прецедент V-8=A: Reader оформлен отдельным самостоятельным
   package по тем же причинам — воспроизводимость, тестопригодность,
   единая идемпотентность, изоляция.
3. Монолитизация («gate внутри interpreter»/«gate внутри glue»)
   запрещена принципом разделения функций N-1 [ФАКТ документа
   DOWNSTREAM_ARCHITECTURE.md §1 H.6.2].
4. Одна стадия = один новый пакет в корне репозитория [ФАКТ
   IMPLEMENTATION_ROADMAP.md §1 H.6.2].

## 3. Публичные имена [УТВЕРЖДЕНЫ — V-11=ACCEPT, H.6.2.1; РЕАЛИЗАЦИЯ НЕ ВЫПОЛНЕНА]

| Имя | Род | Назначение |
|---|---|---|
| `RiskGate` | класс | компонент-гейт (единственный исполнитель проверок) |
| `RiskProfile` | frozen dataclass | политика риска (§3 DATA_CONTRACTS_H7_2) |
| `RiskContext` | frozen dataclass | контекст риска (§5 DATA_CONTRACTS_H7_2) |
| `RiskVerdict` | frozen dataclass | DC-6 (§2 DATA_CONTRACTS_H7_2) |
| `RiskJournal` | класс | append-only журнал (§6 FAIL_CLOSED_AND_STATE_MODEL) |
| `RISK_CONSTRAINT_GROUPS` | tuple | закрытый реестр групп ограничений |
| `RISK_CONTEXT_SECTIONS` | tuple | закрытый реестр разделов контекста |
| `VERDICT_STATUS_VALUES` | tuple | закрытый словарь статусов |
| `RISK_REASON_CODES` | tuple | закрытый словарь причин |
| `RISK_ALLOWED` … `RISK_INTERNAL_ERROR` | str-константы | члены словаря причин |
| `MAX_ACTIVE_POSITIONS`, `MAX_POSITIONS_PER_INSTRUMENT`, `MAX_INSTRUMENT_EXPOSURE`, `MAX_TOTAL_EXPOSURE`, `MIN_PERIOD_PNL`, `MAX_CONSECUTIVE_LOSSES` | str-константы | члены реестра групп |
| `PORTFOLIO_POSITIONS`, `INSTRUMENT_EXPOSURE`, `TOTAL_EXPOSURE`, `CUMULATIVE_RESULT`, `CONSECUTIVE_LOSSES` | str-константы | члены реестра разделов |
| `RECORD_KIND_VERDICT`, `RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION`, `RECORD_KIND_RESET`, `RECORD_KIND_RESET_REPEAT`, `RECORD_KIND_RISK_GATE_EVALUATION_ERROR`, `ALLOWED_RECORD_KINDS`, `AUDIT_ONLY_RECORD_KINDS` | константы | закрытые kind записей журнала (5 kinds; integrity-запись — редакция H.7.2.1) |
| `RiskGateError`, `RiskGateConfigError`, `RiskGateInputError`, `RiskGateStateError`, `RiskGateEvaluationError` | исключения | иерархия ошибок |

Экспорт — дословно через `__init__.py` (прецедент
signal_interpretation/__init__.py [ФАКТ]); никаких скрытых
экспортов.

## 4. API RiskGate [СЕМАНТИКА УТВЕРЖДЕНА — H.7.2.4; ТОЧНЫЕ СИГНАТУРЫ — ПРЕДМЕТ БУДУЩЕЙ РЕАЛИЗАЦИИ ПО SOW ВЛАДЕЛЬЦА]

```python
class RiskGate:
    def __init__(self) -> None:
        """Без параметров: настраиваемых торговых параметров H.7.2
        не содержит (прецедент SignalInterpreter.__init__ [ФАКТ];
        пороги приходят ТОЛЬКО с RiskProfile владельца)."""

    # --- регистрация политики ------------------------------------------
    def set_profile(self, runtime_instance_id: str,
                    profile: RiskProfile) -> None:
        """Регистрация/замена профиля экземпляра. Некорректный
        профиль — RiskGateConfigError ДО любых мутаций. Правило
        смены (RQ-9 A — APPROVED): профиль с ИНЫМ risk_policy_sha256
        регистрируется только при пустом реестре идемпотентности
        текущей эпохи (граница RESET / до первого сигнала); иначе —
        RiskGateStateError, состояние не изменяется. Повторная
        регистрация того же профиля (совпадение sha) — no-op."""

    def profile_for(self, runtime_instance_id: str) -> Optional[RiskProfile]:
        """Зарегистрированный профиль экземпляра (или None)."""

    # --- основная проверка ----------------------------------------------
    def check(self, signal: SignalRecord,
              context: Optional[RiskContext], *,
              processing_timestamp: Optional[str] = None) -> RiskVerdict:
        """Конвейер §4 ARCHITECTURE_H7_2.md. context опционален
        (редакция H.7.2.1): для EXIT не требуется (integrity-only
        pass-through, RQ-1); для ENTRY с включёнными группами
        отсутствие контекста/разделов → INDETERMINATE (RQ-3/RQ-6);
        переданный контекст проходит связку и предикат свежести
        F-1 (строгое равенство, RQ-5). Fail-closed: отказ до
        успешной оценки не мутирует состояние. Повтор
        signal_sha256 с финальным вердиктом — RiskGateStateError
        (ERROR-исходы реестр не занимают — повтор после исправления
        контекста возможен). processing_timestamp — метка владельца
        (V-9=B): не-identity поле записи журнала; Risk Gate часы
        не читает."""

    # --- RESET ------------------------------------------------------------
    def apply_reset(self, notice: ResetNotice, *,
                    processing_timestamp: Optional[str] = None) -> None:
        """DC-2: очистка реестра идемпотентности и floor ТОЛЬКО
        указанного rid; журнал сохраняется; повтор — no-op +
        audit-запись; устаревший — RiskGateStateError."""

    # --- чтение состояния (диагностика/тесты) -----------------------------
    def is_processed(self, runtime_instance_id: str,
                     signal_sha256: str) -> bool: ...
    def verdict_for(self, runtime_instance_id: str,
                    signal_sha256: str) -> Optional[RiskVerdict]: ...
    def epoch_floor(self, runtime_instance_id: str) -> Optional[int]: ...
    def state_snapshot(self) -> Mapping[str, Any]:
        """Детерминированный JSON-снимок (прецедент
        state_snapshot H.7.1 [ФАКТ])."""

    @property
    def journal(self) -> RiskJournal: ...
```

API RiskJournal — точное зеркало SignalJournal [ФАКТ,
signal_interpretation/journal.py]: `append()` (только внутренне),
`all_records()`, `journal_for(rid)`, `count()`, `count_for(rid)`,
`digest()`, `digest_for(rid)`.

Контракты `RiskProfile`/`RiskContext`/`RiskVerdict` — frozen
dataclass с `__post_init__`-валидацией и `as_dict()`;
`risk_policy_sha256`/`risk_context_sha256`/`verdict_sha256`
вычисляются и верифицируются конструктором (fail-closed; прецедент
DC-5 SignalRecord [ФАКТ, signal_interpretation/model.py:238-246]).

## 5. Иерархия ошибок (зеркало P-23; S-8)

```
RiskGateError(Exception)
 ├─ RiskGateConfigError        — при КОНСТРУИРОВАНИИ/регистрации:
 │                               некорректный RiskProfile (типы,
 │                               NaN/Infinity, неизвестная группа,
 │                               хеш не совпал)
 ├─ RiskGateInputError         — некорректный вход check()/apply_reset():
 │                               не тот тип объекта, NO_SIGNAL/
 │                               ERROR_SIGNAL в check(), пустые
 │                               идентификаторы, NaN/Infinity в
 │                               контексте, противоречивые разделы,
 │                               недопустимая processing_timestamp.
 │                               НЕ приостанавливает обработку
 │                               (ошибка вызывающего кода;
 │                               прецедент ReaderInputError/
 │                               InterpreterInputError [ФАКТ])
 ├─ RiskGateStateError         — расстройка состояния: повтор
 │                               signal_sha256 с финальным вердиктом,
 │                               запись старой эпохи, устаревший/
 │                               внеочередной RESET, смена профиля
 │                               при непустом реестре эпохи (RQ-9).
 │                               Состояние НЕ изменяется; собственной
 │                               приостановки НЕТ (V-12=A); решение
 │                               владельцу (прецедент
 │                               InterpreterStateError [ФАКТ])
 └─ RiskGateEvaluationError    — внутренний дефект оценки ОДНОГО
                                 элемента: audit-only запись
                                 kind=`risk_gate_evaluation_error`
                                 в журнале; независимые последующие
                                 элементы продолжают обрабатываться;
                                 StateError НЕ маскируется (запрет —
                                 прецедент коррекций H.6.1.1–H.6.1.3
                                 [ФАКТ]); цепочка raise … from exc
                                 сохраняется
```

Правила (наследуются, [ФАКТ] errors.py H.7.0/H.7.1): fail-closed без
скрытых подмен; информативные сообщения с контекстом; корректное
разделение Config/Input/State/Evaluation.

## 6. Зависимости и их направления

### 6.1. Разрешённые импорты `risk_gate/`

| Пакет | Что используется | Публичность |
|---|---|---|
| `signal_interpretation/` | `SignalRecord` (DC-5) — вход; маркеры NOT_TRADING_LOGIC-комментария не импортируются | публичный API [ФАКТ __init__.py] |
| `decision_stream/` | `ResetNotice` (DC-2) | публичный API [ФАКТ __init__.py] |
| `decision_engine/` | ТОЛЬКО bootstrap-пути (уже выполнены signal_interpretation) и — при необходимости — закрытые таксономии через публичные экспорты (прецедент H.7.1: DecisionKind/статусы частей [ФАКТ]); приватных полей нет | публичный API [ФАКТ __init__.py] |
| `validators` (H.2) | `canonical_sha256`, `deep_freeze`, `jsonable_copy` | принятый публичный примитив [ФАКТ] |

### 6.2. Запрещённые зависимости (проверяются AST-гейтом группы F)

| Запрет | Основание |
|---|---|
| импорты `virtual_position/`, `virtual_execution/`, `audit_ledger/` | этих пакетов не существует; Risk Gate не знает о будущих слоях; контекст — через явный RiskContext (§4.3 ТЗ) |
| обратные импорты: любой принятый пакет импортирует `risk_gate/` | S-12: направление строго downstream → принятые; AST-тест в decision_engine/decision_stream/signal_interpretation подтверждает отсутствие упоминаний |
| приватные поля/функции принятых компонентов (имена с `_`) | прецедент запрета [ФАКТ, H6_SOURCE_CONTRACT_MAP.md §6] |
| любой I/O: open/os.path/Path/socket/subprocess/requests/csv/pickle | §12 ТЗ; AST-гейт |
| системное время: datetime/now/time.time | V-9=B; S-9; AST-гейт |
| случайность: random/secrets | S-9; AST-гейт |
| потоки/asyncio/multiprocessing | прецедент запретов H.5/H.6 [ФАКТ] |
| брокерские SDK/LIVE/sandbox/FORCE_TRADE | §12 ТЗ; AST-гейт |
| вычисления торговых величин (цены, размеры, индикаторы) | §3/§12 ТЗ |

### 6.3. Bootstrap-паттерн

`risk_gate/__init__.py` повторяет принятый bootstrap: сначала
`import decision_engine`, `import decision_stream`,
`import signal_interpretation` (подключение корней H.2/H.3 к
sys.path — прецедент [ФАКТ, decision_engine/__init__.py,
decision_stream/__init__.py, signal_interpretation/__init__.py]),
затем собственные импорты (noqa: E402).

## 7. Обязательства по не-вмешательству (§11/§16 ТЗ)

1. Публичные API H.7.0 (`decision_stream/`) и H.7.1
   (`signal_interpretation/`) не меняются — ни сигнатуры, ни
   `__all__`, ни семантика.
2. Risk Gate не вызывает `DecisionEngine.decide()`, Reader и Signal
   Interpreter — потребляет только их результаты (§4 ТЗ).
3. Risk Gate не регистрирует себя в чужих компонентах и не
   требует изменений у них.
4. Если реализации потребуется уточнение существующего контракта —
   предложение фиксируется в документах H.7.2 (OPEN_DECISIONS),
   исходный контракт не редактируется (§16 ТЗ).

## 8. Совместимость потребления (для glue-оркестрации владельца)

Канонический вызов (зеркало потока DOWNSTREAM_ARCHITECTURE.md §3
H.6.2 [ФАКТ документа]):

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
                                                     # ИЛИ None: для EXIT
                                                     # контекст не обязателен
                                                     # (RQ-1); для ENTRY —
                                                     # обязателен динамически (RQ-3)
            verdict = gate.check(signal, context,
                                 processing_timestamp=owner_ts)  # опц.
            if verdict.allowed:                      # fail-closed;
                                                     # PERMITTED — только
                                                     # разрешение передачи,
                                                     # не позиция/сделка
                position_manager.apply(signal, verdict)  # H.7.3 (будущее)
        else:
            pass  # NO_SIGNAL/ERROR_SIGNAL: фиксирует Audit Ledger (V-12=A)
```

Ни один шаг не требует приватных API; переключение на JOURNAL-replay
не меняет вызовов (детерминизм вердиктов воспроизводит поток).
