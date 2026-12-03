# SAMSUNG V4 — STAGE H.7.2 (РЕДАКЦИЯ H.7.2.3)
# ARCHITECTURE_REVIEW_REPORT — ОТЧЁТ АРХИТЕКТУРНОГО АУДИТА

**Дата:** 2026-12-02 (редакция H.7.2.3 — добавлен §10: аудит
синхронизации канонического порядка оценки; редакция H.7.2.2 —
добавлен §9: аудит
корректировки границы валидации RiskContext; редакция H.7.2.1 —
добавлен §8: аудит редакции H.7.2, обнаруженные противоречия и их
устранение; перечень — `CHANGE_REPORT.md` §10/§8/§2). **Тип:** отчёт о
фактических проверках, выполненных при подготовке пакета H.7.2
(§18 ТЗ), его корректировке H.7.2.1 (§11 ТЗ H.7.2.1), уточнении
H.7.2.2 (RiskContext Validation Boundary Clarification) и
синхронизации H.7.2.3 (Canonical Evaluation Precedence). Каждая
проверка выполнена фактически; там, где проверка невозможна, это
указано прямо (без записи «PASS» для не выполненных проверок).

---

## 1. Проверка всех использованных ссылок на существующие API
(§18.1 ТЗ) — ВЫПОЛНЕНА

Каждая ссылка [ФАКТ] в документах пакета проверена чтением
фактического кода репозитория (база — состояние после принятия
H.7.1.1):

| Ссылка | Файл / место | Что подтверждено |
|---|---|---|
| DC-1 DecisionEvent | `decision_stream/events.py` (весь файл; поля 107-119, cross-check 149-176) | поля конверта, перекрёстная сверка result, source INLINE/JOURNAL, Q-6 таксономия |
| DC-2 ResetNotice | `decision_stream/notices.py` (98-166) | поля; trigger {event, api}; ключ идемпотентности (runtime_instance_id, stream_epoch_after); execution_run_id/instrument_id обязательны |
| DC-3/DC-4 | `decision_stream/notices.py` (169-288) | SuspensionNotice (origin {DECIDE_RAISED, STATE_FLAG}); DeliveryFailureNotice (reason_code — закрытый словарь H.5) |
| Публичный API decision_stream | `decision_stream/__init__.py` (экспорт 79-117) | DecisionStreamReader, InstanceBinding, DC-1…DC-4, ReaderJournal, ReaderError*, закрытые наборы |
| DC-5 SignalRecord | `signal_interpretation/model.py` (153-273) | 18 полей; identity payload (65-83); fail-closed верификация signal_sha256 (238-246); strength_basis=None для v1 |
| Политика интерпретации v1 | `signal_interpretation/policy.py` (118-125; 168-255) | закрытая таблица 6→4; инвариант Q-7 (EXIT_REJECTED + EXIT_INDETERMINATE — коррекция H.7.1.1) в коде |
| SignalInterpreter | `signal_interpretation/interpreter.py` (122-262; 407-462) | interpret(): порядок проверок, floor эпохи, идемпотентность decision_sha256, apply_reset(): repeat no-op + reset_repeat |
| SignalJournal | `signal_interpretation/journal.py` (57-171) | kind {signal, reset, reset_repeat, interpreter_evaluation_error}; record_sha256 без processing_timestamp; digest()/digest_for() |
| Иерархия ошибок H.7.1 | `signal_interpretation/errors.py` (34-103) | Error→Config/Input/State/Evaluation; семантика каждого класса |
| build_decision_result | `decision_engine/decision_model.py` (341-478) | инварианты Q-6/P-25/J-04/Q-7; DECISION_REASON_CODES (79-100); CATEGORY_REASON_SETS (104-115) |
| Публичный API decision_engine | `decision_engine/__init__.py` (91-212) | экспорт DecisionKind/EntryPartStatus/ExitPartStatus/статусов, bootstrap-паттерн |
| validators H.2 | `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators/canonical.py` (75-93), `immutability.py` (161-177) | canonical_json/canonical_sha256 (sort_keys, allow_nan=False); deep_freeze/jsonable_copy |
| H.3 RuntimeState | `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/state.py` (108-176), `instance.py` (790-800) | payload(): state_version/event_stream_epoch/last_price/…; state_payload()/state_sha256() — источники RiskContext |
| Публичный API signal_interpretation | `signal_interpretation/__init__.py` (41-119) | полный экспорт; границы пакета |
| Документация H.6.2 | `DATA_CONTRACTS.md` §7-§12; `DOWNSTREAM_ARCHITECTURE.md` §2/§4.3/§7; `SAFETY_AND_STATE_MODEL.md` §1-§6; `IMPLEMENTATION_ROADMAP.md` H.7.2; `OPEN_DECISIONS.md` V-1…V-12; `OWNER_DECISIONS_H6_2_1.md` | DC-6 предложение; N-7; S-1…S-12; V-5 открыт; V-8/V-9/V-11/V-12 финальные |
| Документация H.7.0/H.7.1 | README_H7_1.md §1-§10; TEST_RESULTS.md H.7.1.1 | состав принятых стадий; эталоны 53/62/180/159+1sk/150/85 |
| Отсутствие virtual_position/ | фактический обход корня репозитория | пакета нет — портфельных данных в системе нет [ФАКТ] |

Итог: ни одной ссылки на несуществующий API; все [ФАКТ]-ссылки
пакета воспроизводимы по указанным файлам.

## 2. Проверка согласованности контрактов между документами
(§18.2 ТЗ) — ВЫПОЛНЕНА

Метод: контрольный список имён/кодов проскансирован по всем 15
файлам (точный поиск вхождений):

| Элемент | Документы-источники | Результат сверки |
|---|---|---|
| `verdict_status` {PERMITTED, BLOCKED, INDETERMINATE, ERROR} | DATA_CONTRACTS §4.3; ARCHITECTURE §4/§5; FAIL_CLOSED §2; README §3; OPEN_DECISIONS RQ-6 | одинаковый состав и семантика во всех вхождениях |
| `RISK_REASON_CODES` (7 кодов) | DATA_CONTRACTS §4.2; ARCHITECTURE §4-5; FAIL_CLOSED §2-3; README §3; PUBLIC_API §3; SAFETY §4 | состав идентичен; RISK_POLICY_DENIED помечен «резерв v1» везде; RISK_INTERNAL_ERROR — «только диагностика журнала» везде |
| `RISK_CONSTRAINT_GROUPS` (6 групп) | DATA_CONTRACTS §4.1; RISK_POLICY_MODEL §2; RISK_CONTEXT_MODEL §2; ARCHITECTURE §6; IMPLEMENTATION_ROADMAP §3-B; OPEN_DECISIONS RQ-2/RQ-12 | идентичны коды, требуемые разделы, семантики сравнения (MAX_* vs MIN_PERIOD_PNL) |
| `RISK_CONTEXT_SECTIONS` (5 разделов) | DATA_CONTRACTS §5.1; RISK_CONTEXT_MODEL §2-3; RISK_POLICY_MODEL §2 | идентичны |
| ключ идемпотентности `signal_sha256` | ARCHITECTURE §7; DATA_CONTRACTS §7; FAIL_CLOSED §4; DOWNSTREAM §3 | единый ключ; согласован с DATA_CONTRACTS §12 H.6.2 |
| предикат свежести F-1 | RISK_CONTEXT_MODEL §5; ARCHITECTURE §4.6b; OPEN_DECISIONS RQ-5; DATA_CONTRACTS §5.3 | единая формулировка: epoch ==, state_version == (строгое равенство — обновлено редакцией H.7.2.1; в H.7.2 был «>=» — устранён look-ahead) |
| полная родословная вердикта | DATA_CONTRACTS §2.1; DOWNSTREAM §2; FAIL_CLOSED §8 (S-4) | единый состав полей |
| kind записей Risk Journal (5) | DATA_CONTRACTS §6.2; FAIL_CLOSED §6; PUBLIC_API §3 | идентичны: verdict / risk_gate_integrity_violation / reset / reset_repeat / risk_gate_evaluation_error (integrity-kind добавлен редакцией H.7.2.1) |
| матрица применимости Signal × Profile × Context | FAIL_CLOSED §3.1; ARCHITECTURE §4/§6; DATA_CONTRACTS §5.3; OWNER_DECISION_MATRIX RQ-1/RQ-3 | единые исходы для всех комбинаций (редакция H.7.2.1) |
| судьба реестра по исходам | FAIL_CLOSED §4; DATA_CONTRACTS §7; ARCHITECTURE §7; OWNER_DECISION_MATRIX RQ-6 | единая: финальные вердикты регистрируются, ERROR-исход — нет (редакция H.7.2.1) |
| API RiskGate (set_profile/profile_for/check/apply_reset/is_processed/verdict_for/epoch_floor/state_snapshot/journal) | PUBLIC_API §4; ARCHITECTURE §4; IMPLEMENTATION_ROADMAP §2 | единый состав |
| решения V-8/V-9/V-11/V-12 | README §0; ARCHITECTURE §9; COMPATIBILITY §3; DOWNSTREAM; OPEN_DECISIONS (шапка) | дословно согласованы с OWNER_DECISIONS_H6_2_1.md |

Противоречий между документами в редакции H.7.2.1 не обнаружено
(повторный скан — §8.3). Редакция H.7.2 содержала противоречия,
перечисленные в §8.1 — устранены корректировками §8.2.

## 3. Проверка отсутствия противоречий с H.6.2.1 (§18.3 ТЗ) —
ВЫПОЛНЕНА

| Решение | Проверка | Результат |
|---|---|---|
| V-8=A (Reader — отдельный package) | пакет `risk_gate/` оформлен аналогично самостоятельным package | согласовано |
| V-9=B (время — не-identity поля) | ни один identity-хеш H.7.2 не содержит времени; processing_timestamp — только журнал | согласовано |
| V-11=ACCEPT (имена/словарь) | имена `risk_gate/`/`RiskGate`; Signal Dictionary не расширяется; имена всех downstream-пакетов не пересматриваются | согласовано |
| V-12=A (DECISION_ERROR — audit-only) | ERROR_SIGNAL не маршрутизируется в check(); собственной приостановки нет; семантика DecisionStateError не тронута | согласовано |
| V-5 (APPROVED — H.7.2.4, 2026-12-03) | ратифицировано владельцем (протокол — OWNER_DECISIONS_RATIFICATION_H7_2_4.md); RQ-2/RQ-3/RQ-10 — APPROVED | согласовано |
| V-1/V-2/V-3/V-4/V-6/V-7/V-10 | не затрагиваются H.7.2; явные ссылки в DOWNSTREAM §5 | согласовано |

## 4. Проверка отсутствия изменений защищённых файлов (§18.4 ТЗ) —
ВЫПОЛНЕНА

Метод и результаты — `COMPATIBILITY_AND_PROTECTED_FILES.md` §2:
снимок SHA-256 481 защищённого файла до начала работ и после
завершения — побайтово идентичны (0 изменений, 0 добавлений,
0 удалений). Повторная проверка — при сборке ZIP
(`CHANGE_REPORT.md` §4).

## 5. Обнаруженные расхождения «документация ↔ код» (§2 ТЗ:
зафиксировать, не исправлять самостоятельно)

1. **Расхождений DC-1/DC-2/DC-5 ↔ код не найдено**: поля и правила
   DATA_CONTRACTS.md §3/§4/§7 соответствуют фактическому коду
   events.py/notices.py/model.py (включая коррекции H.7.0.1 и
   H.7.1.1 — инвариант Q-7 присутствует в policy.py).
2. **Наблюдение (не расхождение, а разрыв эпох документов):**
   DATA_CONTRACTS.md §8 (DC-6) и IMPLEMENTATION_ROADMAP.md H.7.2
   описывают H.7.2 в терминах, предшествовавших реализации
   H.7.0/H.7.1 (например, «risk_gate.check(signal, position_view)»
   в потоке §3 DOWNSTREAM_ARCHITECTURE.md и вход «read-only просмотр
   состояния позиции» в ROADMAP). Фактическая реализованная цепочка
   даёт Risk Gate вход (DC-5 + внешний RiskContext), а не ссылку
   на view позиции. Настоящий пакет фиксирует это как ПРОЕКТНОЕ
   УТОЧНЕНИЕ H.7.2 (не как правку принятых документов — §16 ТЗ):
   обоснование — позиций ещё не существует [ФАКТ], контракт
   RiskContext устраняет скрытую зависимость от будущего H.7.3.
   Отражено: ARCHITECTURE §3.1, RISK_CONTEXT_MODEL §1/§8, RQ-4.
3. **Наблюдение:** DC-6 §8 H.6.2 не определяет различения
   BLOCKED/INDETERMINATE/ERROR (только allowed+reason_code) — ТЗ
   H.7.2 §7 требует разведения; пакет вводит `verdict_status` как
   развитие DC-6 (дельта задокументирована DATA_CONTRACTS_H7_2
   §2.4; утверждение — за владельцем).
4. **Наблюдение:** SAFETY_AND_STATE_MODEL.md §5 H.6.2 фиксирует
   «Risk … не вызывается» для NO_SIGNAL/DECISION_ERROR-путей;
   фактический код H.7.1 это гарантирует (NO_SIGNAL/ERROR_SIGNAL
   выдаются Interpreter'ом); пакет добавляет защиту глубины в
   протоколе check() (RiskGateInputError) — дополнение, не
   противоречие.

## 6. Ограничения проверок (что проверить было НЕвозможно)

1. Тестовые прогоны NOT performed: поставка — только документы;
   pytest-прогонов в этой стадии нет (реализация запрещена). —
   Указано прямо: проверки §18.1–§18.4 выполнены статически
   (чтение кода/документов/хеширование), динамических прогонов не
   было.
2. Сверка с удалённым репозиторием GitHub не выполнялась
   (запрещено: VIRTUAL EXECUTION ONLY, no commit/push).
3. Поведение реализации не может быть проверено до её выполнения
   (следующая стадия по ТЗ владельца).

## 7. Итог архитектурного аудита

* Пакет согласован внутренне (§2) и с принятыми решениями H.6.2.1
  (§3); ссылки [ФАКТ] воспроизводимы (§1); защищённые файлы не
  изменены (§4); расхождения задокументированы без правок
  принятых документов (§5); ограничения проверок указаны (§6);
  редакция H.7.2.1 устраняет противоречия первоначальной редакции
  и повторно проверяет согласованность (§8).
* Пакет готов к независимой проверке владельцем; реализация
  H.7.2 возможна только после заполнения владельцем
  `OWNER_DECISION_MATRIX.md` (RQ-1…RQ-12) и отдельного ТЗ
  (`IMPLEMENTATION_ROADMAP.md` §1).

## 8. Редакция H.7.2.1 — аудит корректировок (§11 ТЗ H.7.2.1)

### 8.1. Обнаруженные противоречия редакции H.7.2 (устранены)

| № | Противоречие | Где было | Как устранено |
|---|---|---|---|
| 1 | «EXIT не проходит ENTRY-ограничения» + «EXIT без профиля разрешать» + «RISK_POLICY_ABSENT = BLOCKED» одновременно | ARCHITECTURE §5.2; DATA_CONTRACTS §4.2; FAIL_CLOSED §2/§3 | RISK_POLICY_ABSENT — только ENTRY (инвариант DC-6 §2.3.3); EXIT без профиля — integrity-only pass-through (RQ-1 A — APPROVED, H.7.2.4) |
| 2 | PERMITTED требует evaluation_complete=True vs «EXIT pass-through с evaluation_complete=False» | DATA_CONTRACTS §2.1; ARCHITECTURE §5.2; OPEN_DECISIONS RQ-1(a) | evaluation_complete определён как «все ПРИМЕНИМЫЕ проверки»; EXIT pass-through → PERMITTED + evaluation_complete=True (инвариант §2.3.2) |
| 3 | risk_context_sha256 объявлен обязательным (не-null) при EXIT без контекста | DATA_CONTRACTS §2.1 | поле nullable: None ⇔ контекст не передавался; фиктивный SHA-256 запрещён (§2.3.8) |
| 4 | Контекст обязателен в check() («InputError») против «отсутствие RiskContext не блокирует EXIT» | ARCHITECTURE §4.1; FAIL_CLOSED §3 | context=None легален; применимость — матрица FAIL_CLOSED §3.1 (Signal × Profile × Context) |
| 5 | Предикат F-1 «state_version >= state_version_after» допускает look-ahead | ARCHITECTURE §4.6b; DATA_CONTRACTS §5.3; RISK_CONTEXT_MODEL §5; OPEN_DECISIONS RQ-5 | строгое равенство (RQ-5 A — APPROVED, H.7.2.4); варианты A/B/C с критериями — OWNER_DECISION_MATRIX RQ-5 |
| 6 | Инвариант «не более одной записи kind=verdict на signal_sha256» нарушался: ERROR-исходы писались kind=verdict + повтор после исправления давал второй verdict | FAIL_CLOSED §3/§4; DATA_CONTRACTS §6.2 | ERROR-исход — НЕ финальный: audit-only kind=`risk_gate_integrity_violation`; реестр не занимает; инвариант «не более одной РЕЕСТРОВОЙ записи» восстановлен |
| 7 | Внутренняя несогласованность FAIL_CLOSED: «отсутствующий RiskProfile → реестр без изменений» против §4 «BLOCKED (policy-absent) → РЕГИСТРИРУЕТСЯ» | FAIL_CLOSED §3 vs §4 | BLOCKED/RISK_POLICY_ABSENT — финальный вердикт, РЕГИСТРИРУЕТСЯ (§3/§4 согласованы) |
| 8 | Не определено различение NOT_APPLICABLE / NOT_EVALUATED | весь пакет | определения — FAIL_CLOSED §2.1; описания полей DC-6 §2.1; инварианты §2.3.10–12 |
| 9 | EXIT-вердикт не самодостаточен (нет signal_kind: EXIT/ENTRY различим только по контексту профиля) | DATA_CONTRACTS §2.1 | добавлен `signal_kind` (verbatim из DC-5; инварианты §2.3.11–13; маршрутизация H.7.3) |
| 10 | Повтор после INDETERMINATE (может ли сигнал быть переигран) не был сведён с ERROR-моделью | DATA_CONTRACTS §7; FAIL_CLOSED §4 | единая судьба реестра для 8 классов исходов — FAIL_CLOSED §4 (таблица); INDETERMINATE — финальный (RQ-6 A), ERROR — нет |
| 11 | Периодическая неопределённость «что происходит с EXIT при некорректном переданном контексте» | ARCHITECTURE §4/§6 | строгое поведение: ERROR-исход RISK_INTEGRITY_VIOLATION (отказ по целостности, не по лимиту; Class B — структурно валидный, но чужой/несвежий; Class A → RiskGateInputError без вердикта; RQ-1 A — APPROVED, H.7.2.4) — ARCHITECTURE §5.5/§6 |

### 8.2. Перечень корректирующих правок (все — внутри каталога H.7.2)

DATA_CONTRACTS_H7_2 (§2.1/§2.3/§2.4/§4.2/§5.3/§6.2/§7/§8);
ARCHITECTURE_H7_2 (§1/§4/§5.2/§5.5/§6/§7/§8);
FAIL_CLOSED_AND_STATE_MODEL (§1/§2/§2.1/§3/§3.1/§4/§5/§6/§7/§9);
RISK_CONTEXT_MODEL (шапка/§3/§5/§5.1/§8); RISK_POLICY_MODEL
(шапка/§1.2/§4/§5/§6); PUBLIC_API_AND_DEPENDENCIES (шапка/§3/§4/§5/
§8); DOWNSTREAM_INTEGRATION_H7_3 (шапка/§1/§3/§4/§6);
OPEN_DECISIONS (шапка/RQ-1/RQ-2/RQ-4/RQ-5/RQ-6/RQ-7…RQ-12/сводная
таблица); IMPLEMENTATION_ROADMAP (шапка/§1/§2/§3/§4);
SAFETY_AND_SECURITY_REVIEW (шапка/§4/§6); README_H7_2 (шапка/§1/§2/
§3/§6); COMPATIBILITY_AND_PROTECTED_FILES (шапка/§1/§2/§4);
ARCHITECTURE_REVIEW_REPORT (этот документ). Создан новый документ
OWNER_DECISION_MATRIX.md. Содержание правок — `CHANGE_REPORT.md` §2.

### 8.3. Повторно выполненные проверки редакции H.7.2.1

1. Проверены все 15 документов предыдущей поставки H.7.2
   (полное чтение) — противоречия §8.1 подтверждены по тексту и
   устранены; ни один документ не изменён «ради формальности».
2. Контрольный скан согласованности имён/кодов
   (RiskVerdict/RiskProfile/RiskContext/RiskJournal,
   VERDICT_STATUS_VALUES, RISK_REASON_CODES, RISK_CONSTRAINT_GROUPS,
   RISK_CONTEXT_SECTIONS, evaluation_complete, allowed,
   triggered_constraints, not_evaluated_groups,
   not_applicable_groups, risk_gate_integrity_violation) по всем 16
   файлам — расхождений нет.
3. Скан EXIT-семантики во всех документах — единая модель
   (integrity-only pass-through; исходы ⊆ {PERMITTED, ERROR};
   контекст/профиль не обязательны; не команда исполнения).
4. Скан RiskContext/F-1 — строгое равенство во всех вхождениях;
   None-ность risk_context_sha256 без фиктивных хешей.
5. Проверка RQ-1…RQ-12 — каждый вопрос имеет варианты, плюсы/минусы,
   последствия API/H.7.3, рекомендацию, поле решения владельца и
   статус (OWNER_DECISION_MATRIX.md) — состояние на момент аудита
   H.7.2.1: PROPOSED/ОЖИДАЕТ РЕШЕНИЯ ВЛАДЕЛЬЦА; редакцией H.7.2.4
   все решения ратифицированы владельцем (APPROVED).
6. Проверка идемпотентности/RESET — судьба реестра для PERMITTED/
   BLOCKED/INDETERMINATE/ERROR/InputError/StateError/ConfigError/
   EvaluationError согласована; «не более одной РЕЕСТРОВОЙ записи»
   совместима с повторной проверкой ERROR; RESET сохраняет журнал;
   повторное использование сигнала старой эпохи исключено.
7. Защищённые компоненты — повторная сверка SHA-256 (§4 и
   COMPATIBILITY §2): 481/481 OK.
8. SHA256_MANIFEST.txt — пересчитан для 15 документов поставки
   (после финализации текстов; протокол — CHANGE_REPORT §4).
9. НЕ выполнялись (указано прямо): динамические тестовые прогоны
   (реализация запрещена); сверка с GitHub (запрещена);
   побайтовая сверка защищённых файлов выполнялась по
   SHA-256-снимку (481 файл) — эквивалентна побайтовой идентичности
   для зафиксированного множества путей; git diff не использовался.

## 9. Редакция H.7.2.2 — аудит корректировки границы валидации
RiskContext (RiskContext Validation Boundary Clarification)

### 9.1. Обнаруженная неоднозначность (устранена решением владельца)

Постановка ТЗ H.7.2.2: FAIL_CLOSED_AND_STATE_MODEL.md §3 и §3.1
рисковали классифицировать структурно некорректные RiskContext-объекты
и несоответствие «контекст ↔ сигнал» как ОДИН отказ. Эти две
границы отказа различны и документируются раздельно. Конкретные
проявления в редакции H.7.2.1:

| № | Неоднозначность | Где было | Суть риска |
|---|---|---|---|
| 1 | Строка матрицы «EXIT \| любой \| некорректный (чужой/несвежий/противоречивый)» объединяла структурную некорректность объекта и несвязку/несвежесть в один ERROR-исход | FAIL_CLOSED §3.1 | противоречила §3 того же документа («противоречивые данные → RiskGateInputError, без записи») |
| 2 | Словарь ERROR-статуса упоминал «противоречивый» контекст как причину ERROR | FAIL_CLOSED §2; DATA_CONTRACTS §4.2/§6.2 | двойное толкование: один и тот же дефект описан и как «ошибка входных данных без вердикта» (§3), и как ERROR-исход с записью журнала |
| 3 | «Чужой/устаревший/противоречивый ПЕРЕДАННЫЙ контекст» — один сценарий ERROR | ARCHITECTURE §5.5 | то же смешение |
| 4 | Для EXIT «согласованность разделов/значений — ошибки → ERROR-исход» | ARCHITECTURE §6 | противоречила классификации «разделы/значения → RiskGateInputError» (FAIL_CLOSED §3; RISK_POLICY_MODEL §2) |
| 5 | Формулировка «некорректный ПЕРЕДАННЫЙ контекст для EXIT → ERROR» | OPEN_DECISIONS RQ-1 (дополнение варианта (a)) | не различала структурную некорректность и несвязку/несвежесть |

### 9.2. Каноническая классификация (утверждена владельцем, H.7.2.2)

* **A — структурная (внутренняя) некорректность RiskContext**:
  нарушение объектом СОБСТВЕННОГО контракта данных независимо от
  сигнала (неверные типы/отсутствующие обязательные структурные
  поля; недопустимые/противоречивые объявления provided_sections;
  несогласованность объявленных разделов и значений; NaN/Infinity;
  недопустимые собственные идентификаторы/искажённый хеш;
  внутренне противоречивые данные). → `RiskGateInputError`
  (СУЩЕСТВУЮЩИЙ класс; новый НЕ вводится) на конструировании/
  десериализации или на границе валидации входа Risk Gate (по
  документированному API); вердикт НЕ создаётся, запись журнала НЕ
  пишется, идемпотентность НЕ регистрируется и НЕ мутирует; это НЕ
  ERROR/RISK_INTEGRITY_VIOLATION и НЕ INDETERMINATE.
* **B — несвязка/несвежесть (signal-binding/freshness mismatch)**:
  СТРУКТУРНО ВАЛИДНЫЙ контекст, чьи валидные поля противоречат
  идентичности/свежести сигнала (runtime_instance_id/
  execution_run_id/instrument_id/stream_epoch; state_version ≠
  state_version_after). → RiskVerdict verdict_status=ERROR,
  RISK_INTEGRITY_VIOLATION (audit-only нарушение целостности, НЕ
  финальное риск-решение); запись kind=`risk_gate_integrity_violation`;
  реестр финальных вердиктов НЕ занимает; исправленный, корректно
  связанный контекст может быть оценён позже для того же сигнала
  (действующие правила идемпотентности).
* **C — отсутствующие данные контекста для ENTRY** (сохранено
  H.7.2.1): включённые группы требуют контекст/разделы, которых
  нет → INDETERMINATE — финальный вердикт, регистрируется по
  действующим правилам; подстановка нуля/пустой экспозиции/«нет
  позиций» запрещена; отсутствие обязательных данных оценки НЕ
  превращается в RiskGateInputError только потому, что контекст
  отсутствует.
* **D — EXIT без RiskContext** (сохранено H.7.2.1): context=None
  валиден; EXIT выполняет проверку идентичности/происхождения DC-5
  и применимые целостностные проверки; ENTRY-группы НЕ оцениваются;
  с валидным SignalRecord и без контекста — PERMITTED integrity-only
  pass-through; фиктивные policy/context-хеши запрещены (nullable-
  контракт). EXIT с переданным контекстом: класс A →
  `RiskGateInputError`; класс B → ERROR/RISK_INTEGRITY_VIOLATION;
  валидный и корректно связанный → действующий EXIT-контракт.
  Освобождение EXIT от ENTRY-риск-групп не освобождает переданный
  контекст от его собственного структурного контракта.

Решающая таблица A/B/C/D с явным указанием точки валидации и судьбы
вердикта/журнала/реестра для каждого класса — FAIL_CLOSED §3.2
(новая); матрица §3.1 согласована с ней.

### 9.3. Перечень корректирующих правок H.7.2.2 (все — внутри
каталога H.7.2)

FAIL_CLOSED_AND_STATE_MODEL (шапка/§2/§3/§3.1/§3.2-новый/§4/§6/§7);
DATA_CONTRACTS_H7_2 (шапка/§2.3 п.5/§4.2/§5.2/§5.3/§6.2);
RISK_CONTEXT_MODEL (шапка/§4/§5/§7); ARCHITECTURE_H7_2 (шапка/§4
шаги 1 и 6/§5.5/§6); OPEN_DECISIONS (RQ-1 — уточнение дополнения
варианта (a) без изменения вариантов/рекомендации/поля решения/
статуса); ARCHITECTURE_REVIEW_REPORT (этот документ); CHANGE_REPORT
(§7–§9); SHA256_MANIFEST.txt (пересчитан). Содержание правок —
`CHANGE_REPORT.md` §8.

### 9.4. Повторно выполненные проверки редакции H.7.2.2

1. Полное чтение всех 16 файлов пакета — неоднозначности §9.1
   подтверждены по тексту и устранены; ни один документ не изменён
   «ради формальности».
2. Скан формулировок «противоречивый/некорректный контекст» по всем
   документам — после правок каждая формулировка относится либо к
   классу A (RiskGateInputError), либо к классу B (ERROR), либо
   историческая (описание устранённого смешения).
3. Сверка решающей таблицы FAIL_CLOSED §3.2 с DATA_CONTRACTS §5.2/
   §5.3, RISK_CONTEXT_MODEL §4/§7, ARCHITECTURE §4/§5.5/§6 —
   единая классификация A/B/C/D во всех документах.
4. Сверка с ограничениями ТЗ H.7.2.2: варианты/рекомендации/поля
   решений/статусы RQ-1…RQ-12 НЕ изменены; OWNER_DECISION_MATRIX.md
   не модифицирован (байт-в-байт — CHANGE_REPORT §9); сохранены:
   строгое равенство F-1 (RQ-5, редакция H.7.2.1), правила
   доступности данных (RQ-3/RQ-12), судьба реестра всех восьми
   классов исходов (RQ-6), семантика EXIT без контекста (RQ-1 A —
   RQ-1 A — APPROVED, H.7.2.4).
5. НЕ выполнялись (указано прямо): динамические тестовые прогоны
   (реализация запрещена); сверка с GitHub (запрещена).

## 10. Редакция H.7.2.3 — аудит синхронизации канонического порядка

### 10.1. Обнаруженное противоречие (устранено синхронизацией)

В состоянии H.7.2.2 (базовый коммит
`266179a1eed2e79ede2184099ac6d51c586be261`) порядок «проверка
переданного RiskContext против проверки наличия RiskProfile» был
задан противоречиво:

* `ARCHITECTURE_H7_2.md` §4: резолв профиля — шаг 5, целостность
  переданного контекста (класс B) — шаг 6, т.е. профиль
  рассматривался ДО проверки привязки/свежести контекста;
* `FAIL_CLOSED_AND_STATE_MODEL.md` §3.1: строка
  `ENTRY | нет | любой (передан или None)` задавала
  `BLOCKED / RISK_POLICY_ABSENT` с примечанием «переданный контекст
  при этом не оценивается»;
* при этом `ARCHITECTURE_H7_2.md` §4 step 6 (в терминах
  `DATA_CONTRACTS_H7_2.md` §5.3 и `RISK_CONTEXT_MODEL.md` §4/§7)
  требовал проверять каждый переданный структурно валидный контекст
  на связку/свежесть.

Следствие: при ENTRY без профиля и переданном чужом/несвежем, но
структурно валидном контексте документы давали взаимоисключающие
исходы — `BLOCKED / RISK_POLICY_ABSENT` (финальный, регистрируется)
против `ERROR / RISK_INTEGRITY_VIOLATION` (audit-only, слот
свободен).

### 10.2. Каноническое решение (редакция H.7.2.3)

Нормативный порядок зафиксирован в
`H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md` (§2 — последовательность,
§3 — таблица исходов): класс A (шаг 4) → класс B (шаг 5) → развилка
по signal_kind (шаг 6) → проверка наличия RiskProfile для ENTRY
(шаг 7) → оценка включённых групп (шаг 8) → мутации состояния
(шаг 9). Отсутствие RiskProfile никогда не bypass-ит проверку
целостности переданного контекста; класс B приоритетнее
`RISK_POLICY_ABSENT`; EXIT — integrity-only pass-through при любом
состоянии профиля, но переданный контекст проходит A и B.
Строгое равенство F-1 (`stream_epoch`, `state_version`) сохранено
без ослабления.

### 10.3. Синхронизированные документы H.7.2.3 (фактический перечень)

| Документ | Синхронизация |
|---|---|
| `ARCHITECTURE_H7_2.md` | §4 переставлен в канонический порядок (классы A/B до развилки и до резолва профиля; класс A — канонический шаг 4); §5.5 (шаг 4), §7 (шаг 5a) — перекрёстные ссылки |
| `FAIL_CLOSED_AND_STATE_MODEL.md` | §3.1 — строка ENTRY/нет/«любой» разделена на 4 строки по судьбе контекста; формулировка «не оценивается» удалена; §3.2 — правило приоритета A→B→ветвление→профиль, шаги классов B/C/D приведены к канонической нумерации |
| `DATA_CONTRACTS_H7_2.md` | §5.2/§5.3 — шаги конвейера канонической нумерации; §5.3 — явное «класс B до проверки наличия профиля» |
| `RISK_CONTEXT_MODEL.md` | §4/§7 — порядок границ, «для любого переданного контекста независимо от наличия профиля», «context=None — не mismatch» |
| `RISK_POLICY_MODEL.md` | §1 — принцип 6: отсутствие профиля не отменяет A/B переданного контекста |
| `README_H7_2.md` | шапка, состав поставки (20 файлов), порядок чтения |
| `IMPLEMENTATION_ROADMAP.md` | группа A матрицы тестов — канонический порядок и ссылка на контрольные сценарии |
| `COMPATIBILITY_AND_PROTECTED_FILES.md` | §1 — состав поставки H.7.2.3; §2 — сверка защищённых файлов на базе 266179a |
| `CHANGE_REPORT.md` | §10 — отчёт редакции H.7.2.3 |
| `H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md` | §6 — синхронизации отмечены выполненными |
| `H7_2_3_CHANGE_REPORT.md`, `H7_2_3_INTEGRATION_PATCH_MAP.md`, `SHA256_MANIFEST.txt`, `SHA256_MANIFEST_H7_2_3.txt` | приведены в соответствие полной поставке |

### 10.4. Проверено и НЕ изменено

* `OWNER_DECISION_MATRIX.md` — противоречий с утверждённой
  классификацией A/B/C/D и каноническим порядком НЕ обнаружено:
  RQ-1 регулирует только EXIT-семантику, RQ-5 (строгое равенство)
  соблюдён, RQ-3/RQ-6 (INDETERMINATE, регистрация) соблюдены.
  Файл НЕ модифицирован (байт-в-байт — `CHANGE_REPORT.md` §10);
  новое решение владельца не изобреталось.
* `OPEN_DECISIONS.md`, `PUBLIC_API_AND_DEPENDENCIES.md`,
  `DOWNSTREAM_INTEGRATION_H7_3.md`, `SAFETY_AND_SECURITY_REVIEW.md` —
  просканированы: противоречащих каноническому порядку
  формулировок не обнаружено; файлы не изменялись.
* RQ-1…RQ-12, DC-5/DC-6, словари статусов/причин, идемпотентность,
  журнал, RESET, классы A/B/C/D как таковые — без изменений.

### 10.5. Повторно выполненные проверки редакции H.7.2.3

1. Скан всех 20 файлов пакета на формулировки о порядке
   «контекст/профиль»: ни одна формулировка не ставит проверку
   наличия профиля раньше классов A/B; утверждение «переданный
   контекст не оценивается» удалено (осталось только в исторических
   описаниях устранённого противоречия).
2. Сверка шагов конвейера: `ARCHITECTURE_H7_2.md` §4,
   `FAIL_CLOSED_AND_STATE_MODEL.md` §3.2, `DATA_CONTRACTS_H7_2.md`
   §5.2/§5.3, `RISK_CONTEXT_MODEL.md` §4/§7 и
   `H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md` §2 используют одну и
   ту же последовательность и нумерацию.
3. Сверка таблицы исходов (канонический документ §3) с матрицей
   §3.1: исходы, журнал и реестр совпадают построчно.
4. Сверка с базой 266179a: изменённые файлы — только из перечня
   §10.3; `OWNER_DECISION_MATRIX.md`, `PUBLIC_API_AND_DEPENDENCIES.md`,
   `DOWNSTREAM_INTEGRATION_H7_3.md`, `SAFETY_AND_SECURITY_REVIEW.md`
   байт-в-байт идентичны базе.
5. НЕ выполнялись (указано прямо): динамические тестовые прогоны
   (реализация запрещена); commit/push в GitHub (запрещены).
