# SAMSUNG V4 — STAGE H7.3.1 IMPLEMENTATION
# H7_3_1_CORRECTIVE_ADDENDUM — CORRECTIVE INTEGRITY & RECOVERY PATCH

**Дата:** 2026-12-04.
**Тип:** CORRECTIVE PATCH (точечная корректировка реализации H7.3 Virtual
Position Manager) по ТЗ владельца «GLM TASK — SAMSUNG V4 H7.3.1 /
Corrective Integrity & Recovery Patch» (2026-12-04).
**База:** main `c9970b8f0064f7b503f3c571c43c2a942c60e412`
(Samsung-V4-CORE; = H7.3.5 architecture correction
`272c2202fa29e80c63c9c8998bfaeaff37167bfe` + H7.3 implementation
delivery; база верифицирована перед работой: 4 защищённых файла —
побитово по ратифицированным SHA-256; 34 записи
`IMPLEMENTATION/SHA256_MANIFEST.txt` — побитово; 179 тестов VPM —
passed).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY;
без broker/network/LIVE ORDERS/реальных счетов; H2/H3/H5/H6/H7.0/H7.1/
H7.2/Stage A не изменялись; H7.3 не переписывался; защищённые
архитектурные документы не изменялись.
**Статус решений:** все три решения настоящего аддендума — ПРЯМО
зафиксированные решения владельца в ТЗ H7.3.1 (§2.2, §3.1/§3.2, §4.1);
нормативная архитектура H7.3 вне этих решений не менялась; исходные
нормативные документы стадии (включая четыре защищённых файла)
НЕ редактировались — согласование зафиксировано здесь.

---

## 1. Решение №1 — JOURNALED ADVANCE CONFIRMATION (`advance_confirmation`)

### 1.1. Дефект (устранён)

Реализация H7.3 (`manager.advance()`) обновляла confirmed watermark в
оперативном состоянии, но не сохраняла journal-запись о подтверждённом
продвижении, если сигнал не приводил к переходу позиции (NO_SIGNAL,
ERROR_SIGNAL, иные допустимые advance-события без позиционного
перехода). `recover()` восстанавливал confirmed watermark только из
position transitions и RESET-записей — подтверждённое продвижение без
перехода терялось, и после перезапуска корректное продолжение
последовательности отклонялось по C-5 (K == J не достигалось).
Это было задокументировано как отклонение ADDED-3 + ограничение
LIMIT-1 (IMPLEMENTATION_CONFORMANCE_MATRIX §3 ред. 2026-12-03).

### 1.2. Зафиксированное архитектурное решение (ТЗ H7.3.1 §2.2)

В закрытый словарь `POSITION_JOURNAL_KINDS` (DATA_CONTRACTS_H7_3 §8)
решением владельца добавлен вид записи:

```
advance_confirmation
```

Это **protocol/watermark record**, а НЕ position transition и НЕ
accounting event. Назначение — сохранить факт принятого подтверждённого
продвижения VPM по последовательности событий и позволить восстановить
подтверждённый watermark после перезапуска, в том числе когда за
соответствующим сигналом не последовало изменения виртуальной позиции.

Запись `advance_confirmation`:

- не открывает позицию;
- не закрывает позицию;
- не изменяет количество или направление позиции;
- не создаёт PnL;
- не создаёт комиссию;
- не является ENTRY или EXIT;
- не подменяет собой DecisionEvent или подтверждение H3;
- не может самостоятельно создавать новый bootstrap anchor.

Канонический состав словаря (ред. H7.3.1):

```
POSITION_JOURNAL_KINDS = ("transition", "advance_confirmation",
    "position_data_violation", "position_evaluation_error",
    "position_reset_observation", "protocol_violation",
    "position_recovery_completed")
```

Источник записи — `PROTOCOL` (JOURNAL_SOURCES без изменений, 5
значений). Расширение закрытого словаря — отдельное решение владельца
(ERROR_MODEL §4), выполненное настоящим аддендумом.

### 1.3. Схема записи (существующая watermark-модель VPM; DATA_CONTRACTS §4.2)

Поле записи | Значение
---|---
`record_index` | монотонный сквозной (штатная модель VP-3)
`kind` | `advance_confirmation`
`source` | `PROTOCOL`
`runtime_instance_id` | непустая строка — runtime instance identity (штатное поле записи; None НЕ используется)
`event_time` | `None` (advance не несёт event_time; V-9=B)
`payload` | `{stream_epoch: int ≥ 1; state_version: int ≥ 1; watermark_after: {applied: [epoch, version] | None, confirmed: [epoch, version], reset_version_anchor: int | None}}` — ПОСЛЕ продвижения
`record_sha256` | canonical {record_index, kind, source, runtime_instance_id, event_time, payload} (V-9=B; processing_timestamp вне хеша)
`processing_timestamp` | `None` (advance не принимает метку по PUBLIC_API §3; V-9=B)

Поля `stream_epoch` и `state_version` — подтверждённые epoch/sequence;
`watermark_after.reset_version_anchor` — bootstrap anchor / identity
эпохи в существующей модели (None для bootstrap-эпохи без сброса);
`watermark_after.applied` — applied watermark (advance его НЕ двигает;
фиксируется для бит-в-бит независимого восстановления). Никаких новых
альтернативных источников истины не вводится: запись живёт в том же
append-only PositionJournal и восстанавливается штатным replay'ем.

### 1.4. Правила записи в advance() (ТЗ H7.3.1 §2.3)

1. Запись создаётся при КАЖДОМ успешно принятом advance, который
   продвигает confirmed watermark: bootstrap/сценарий A (первое
   подтверждение эпохи; v == A+2 РОВНО при reset_seen, иначе нижняя
   граница v ≥ 2) и последовательные подтверждения (v == confirmed+1).
2. Повтор/отставание (v ≤ confirmed, та же эпоха) — идемпотентный no-op
   БЕЗ записи (F-2; повторная доставка идентичного подтверждения
   обрабатывается идемпотентно).
3. GAP-класс (v > confirmed+1; v ≠ A+2 на открытии) отклоняется ДО
   записи: advance_confirmation не создаётся; журналируется
   protocol_violation (как прежде). Продвижение watermark за пределы
   подтверждённого upstream-потока невозможно; sequence/anchor, не
   подтверждённые доверенным upstream-контрактом, не принимаются.
4. Действующие правила freshness/ordering/idempotency/RESET сохранены
   без изменений; семантика NO_SIGNAL и ERROR_SIGNAL не изменена:
   отсутствие позиционного перехода остаётся отсутствием позиционного
   перехода (SIGNAL_INTEGRATION_CONTRACT §4/§5: glue подтверждает
   событие advance() ТОЛЬКО; check()/apply() не вызываются).
   Замечание к SIGNAL_INTEGRATION §4 «VPM записи не создаёт»: это
   положение относится к отсутствию ПОЗИЦИОННОЙ/сигнальной записи VPM
   для NO_SIGNAL; `advance_confirmation` — протокольная watermark-запись
   позиционной семантики не имеет.
5. Атомарность (ТЗ §2.4): СНАЧАЛА успешная append-запись в журнал,
   ТОЛЬКО ПОТОМ фиксация нового confirmed watermark в оперативном
   состоянии (append-before-state). Отказ append → watermark НЕ
   считается подтверждённо продвинутым, состояние не мутирует.
6. Нельзя молча переписывать или удалять ранее записанные journal
   entries — журнал append-only, как прежде (VP-3; DC-2(б)).

### 1.5. Восстановление (ТЗ H7.3.1 §2.5)

`recover()` восстанавливает confirmed watermark из ВСЕХ нормативно
допустимых источников, включая `advance_confirmation` (EVENT_ORDERING
§1.3.6: «recover() восстанавливает … из журнала (reset-наблюдения несут
якорь; подтверждения обычных событий — journaled advance-записи)»;
инвариант I-5 «watermark'и/якорь восстановимы из журнала бит-в-бит»).
Replay-правила записи (fail-closed):

- `runtime_instance_id` записи обязателен (None → дефект журнала,
  UNRECOVERED);
- строгая схема payload: ровно {stream_epoch, state_version,
  watermark_after} (избыточный/неполный payload → дефект журнала —
  зеркало TypeError-поведения replay переходов; S-10/TF-10);
- самосогласованность: watermark_after.confirmed == [stream_epoch,
  state_version] РОВНО (рассинхрон → конфликтующее подтверждение →
  fail-closed);
- непрерывность эпохи: epoch записи == восстановленной epoch
  экземпляра (чужая/переставленная запись → fail-closed);
- непрерывность версии — зеркало live-правил advance(): первое
  подтверждение эпохи — v == A+2 (reset_seen) либо v ≥ 2 (bootstrap);
  далее v == confirmed+1; дубль/конфликт ключа (epoch, version) →
  fail-closed;
- applied/reset_version_anchor записи обязаны совпадать с
  восстановленным replay-состоянием (advance их не двигает; порча/
  перестановка записей не «додумывается» — PD-13/I-7);
- фиксация confirmed/applied/anchor — только после всех проверок;
  оба watermark'а восстанавливаются НЕЗАВИСИМО (приравнивание
  applied←confirmed запрещено — R11, без изменений).

После recovery повторное проигрывание всех ранее подтверждённых событий
от bootstrap anchor ради восстановления watermark НЕ требуется.
Отклонения ADDED-3 и LIMIT-1 (ред. 2026-12-03) устранены: окна
подтверждений без журнальных записей больше не существуют; гейт
RECOVERY_CONSISTENCY C-5 (K == J РОВНО) достижим после любой смеси
position transitions и NO_SIGNAL-подтверждений. Формулировка
EVENT_ORDERING §1.3.6 и S-6 («journaled advance-записи») теперь
выполняется дословно; противоречие, зафиксированное в
IMPLEMENTATION_DELIVERY_REPORT §«Открытые пункты для владельца»,
закрыто решением владельца.

## 2. Решение №2 — НЕУТВЕРЖДЁННЫЕ ПУБЛИЧНЫЕ API (ТЗ H7.3.1 §3)

### 2.1. set_policy() — удалён (закрытие ADDED-1)

Публичный метод `VirtualPositionManager.set_policy(policy)` НЕ входит в
утверждённый PUBLIC_API (PUBLIC_API_AND_DEPENDENCIES §3 его не
перечисляет) и удалён из реализации H7.3.1. Альтернативный публичный
метод с аналогичной функциональностью не создаётся; неявное изменение
активной policy в обход утверждённого жизненного цикла невозможно:

- policy фиксируется при конструировании manager'а (frozen dataclass;
  приватное хранение); публичного канала мутации НЕТ;
- position_config_sha256 постоянен для времени жизни manager'а и
  переносится КАЖДЫМ переходом (PD-17; N-22);
- правила PD-17 («смена position_config_sha256 при непустом
  state-реестре запрещена») и NQ-8 (окно после подтверждённого RESET
  при пустом реестре) исполняются на уровне владельца: смена
  конфигурации — КОНСТРУИРОВАНИЕ нового manager'а с новой политикой в
  окне пустого реестра (восстановление — recover() из собственного
  журнала; direction/quantity восстанавливаемых вхождений обязаны
  резолвиться — иначе fail-closed);
- внутренний механизм смены конфигурации VPM не требуется: ни одна
  внутренняя операция policy не мутирует;
- правила RESET и policy binding сохранены без изменений.

### 2.2. Публичный параметр конструктора slots — удалён (закрытие ADDED-2)

Публичная сигнатура конструктора приведена РОВНО к утверждённой
(PUBLIC_API_AND_DEPENDENCIES §3):

```python
def __init__(self, *, policy: PositionOperationPolicy,
             journal: PositionJournal | None = None) -> None
```

Параметр `slots` удалён; альтернативный публичный параметр не введён.
Внутренняя потребность конфигурации слотов (PD-1 требует
definition_sha256/profile_hash в payload position_id; DC-5 эти поля не
несёт [ФАКТ signal_interpretation/model.py]) обслуживается ВНУТРЕННИМ
механизмом `manager._register_slot_identity(runtime_instance_id,
identity)` — внутренней деталью реализации, не расширяющей публичный
контракт:

- повторная регистрация того же rid с идентичной identity —
  идемпотентный no-op; с отличающейся identity → PositionConfigError
  (никакой тихой подмены);
- незарегистрированный rid при операциях → PositionInputError
  (fail-closed; никакого вывода identity из данных) — без изменений;
- обязательные ограничения runtime instance isolation и position
  ownership сохранены.

Объект-контракт `SlotIdentity` (model.py) остаётся экспортом пакета
(данные владельца для внутреннего механизма; объект контрактов — не
метод API). Тесты обновлены так, чтобы проверять именно утверждённый
контракт (группа H2), а не случайно закреплять дополнительные API.

## 3. Решение №3 — ПУСТОЙ РЕЕСТР И runtime_instance_id=None (ТЗ H7.3.1 §4)

Реализация H7.3 создавала `position_recovery_completed` с
`runtime_instance_id=None` при восстановлении пустого журнала
(отклонение ADDED-4). Это конфликтовало с семантикой DATA_CONTRACTS §8
(«None только для безынстансных дефектов сборки»). Решение владельца
(ТЗ §4.1), реализованное в H7.3.1:

- если journal пуст и достоверный `runtime_instance_id` ещё не
  существует: recovery возвращает корректное пустое начальное состояние
  (RECOVERED_EMPTY; instances == {}), БЕЗ добавления
  `position_recovery_completed`;
- runtime identity не придумывается и не генерируется;
- фиктивная journal-запись ради «завершения» recovery не создаётся;
- `None` остаётся зарезервированным согласно нормативному контракту и
  не становится допустимой идентичностью пустого реестра;
- для НЕпустого журнала completion-записи создаются ТОЛЬКО для
  достоверных runtime_instance_id записей журнала (per-rid, sorted);
  ни одна completion-запись не несёт None;
- повреждённый/некорректный журнал (подмена payload, запись
  advance_confirmation без runtime identity) обрабатывается fail-closed
  → UNRECOVERED (PositionStateError).

Отклонение ADDED-4 (ред. 2026-12-03) закрыто.

## 4. Сводное состояние отклонений ADDED-1…ADDED-4 / LIMIT-1

| ID (ред. 2026-12-03) | Содержание | Статус H7.3.1 |
|---|---|---|
| ADDED-1 | Публичный `set_policy(policy)` | ЗАКРЫТО: не ратифицировано владельцем — УДАЛЕНО (§2.1 настоящего аддендума) |
| ADDED-2 | Публичный параметр конструктора `slots` | ЗАКРЫТО: не ратифицировано владельцем — УДАЛЕНО; слоты — внутренний механизм (§2.2) |
| ADDED-3 | Подтверждения advance() НЕ журналировались | ЗАКРЫТО решением владельца: введён journal-kind `advance_confirmation`; протокол §1.3.6/S-6 выполняется дословно (§1) |
| LIMIT-1 | Окна подтверждений без журнальных записей → C-5 недостижим | УСТРАНЕНО следствием решения ADDED-3 (§1.5) |
| ADDED-4 | completion-запись пустого журнала с runtime_instance_id=None | ЗАКРЫТО решением владельца: None-запись не создаётся (§3) |

Отклонений-дополнений публичного API в H7.3.1 НЕ осталось: публичная
поверхность VirtualPositionManager — 1:1 по PUBLIC_API_AND_DEPENDENCIES
§3 (единственное расширение — закрытый словарь POSITION_JOURNAL_KINDS,
выполненное отдельным решением владельца в рамках ТЗ H7.3.1 §2.2).

## 5. Согласование с нормативными документами (без их изменения)

| Документ | Положение | Состояние после H7.3.1 |
|---|---|---|
| EVENT_ORDERING_AND_FRESHNESS_PROTOCOL §1.3.6, S-6, I-5 | «подтверждения обычных событий — journaled advance-записи»; watermark восстановим из журнала бит-в-бит | ВЫПОЛНЯЕТСЯ ДОСЛОВНО (запись advance_confirmation; §1) |
| EVENT_ORDERING §5 F-1/F-2 | GAP → protocol_violation, слой приостановлен; повтор → no-op без записи | БЕЗ ИЗМЕНЕНИЙ (запись — только для валидного подтверждения) |
| SIGNAL_INTEGRATION_CONTRACT §4/§5 | NO_SIGNAL/ERROR_SIGNAL: advance() ТОЛЬКО; в VPM не подаются; позиционного перехода нет | БЕЗ ИЗМЕНЕНИЙ (§1.4.4); «VPM записи не создаёт» уточнено в §1.4.4 настоящего аддендума |
| PUBLIC_API_AND_DEPENDENCIES §3 | сигнатуры конструктора и методов | РОВНО 1:1 (set_policy/slots удалены; §2) |
| DATA_CONTRACTS_H7_3 §8 | закрытый словарь kinds (6 значений, ред. ратифицированная) | Словарь расширен решением владельца до 7 значений (+advance_confirmation); схема записи — §1.3 настоящего аддендума; сам §8 не редактировался |
| DATA_CONTRACTS_H7_3 §8 (runtime_instance_id) | «None только для безынстансных дефектов сборки» | ВЫПОЛНЯЕТСЯ ДОСЛОВНО (§3) |
| RESET_AND_RECOVERY §6 | recover(): replay; ОБА watermark'а НЕЗАВИСИМО; success → RECOVERED + completion-запись | Дополнено источником advance_confirmation; пустой журнал — без completion-записи (§1.5, §3) |
| H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL §2/§4 (C-5 K==J) | точное равенство восстановленных версий | ДОСТИЖИМО после любой смеси transitions + NO_SIGNAL (дефект устранён; §1.1) |
| IDEMPOTENCY_REPLAY_AND_RESET §5 / H7_3_4_RECOVERY_SCENARIO_MATRIX R1…R18 | идемпотентность/повторы после recovery | БЕЗ ИЗМЕНЕНИЙ (повтор идентичного подтверждения — no-op; конфликт — fail-closed) |
| ERROR_MODEL §4 / DATA_CONTRACTS §9 | расширение закрытых словарей — отдельное решение владельца | Выполнено настоящим аддендумом (решение владельца ТЗ §2.2) |

## 6. Изменённые/новые файлы corrective patch

Новые (4):
- `virtual_position/tests/test_group_h1_advance_confirmation.py` (16 тестов);
- `virtual_position/tests/test_group_h2_public_api_contract.py` (6 тестов);
- `virtual_position/tests/test_group_h3_recovery_identity.py` (6 тестов);
- `01_DOCUMENTATION/.../IMPLEMENTATION/H7_3_1_CORRECTIVE_ADDENDUM.md` (этот документ).

Изменённые (23):
- `virtual_position/manager.py` — журналирование advance; recover()/replay advance_confirmation; конструктор без slots; внутренний `_register_slot_identity`; удаление set_policy; пустой журнал без None-completion;
- `virtual_position/dictionaries.py` — JOURNAL_KIND_ADVANCE_CONFIRMATION + состав POSITION_JOURNAL_KINDS;
- `virtual_position/tests/conftest.py`, `virtual_position/tests/vpm_test_helpers.py` — фабрика make_manager (внутренняя регистрация слотов);
- `virtual_position/tests/test_group_a_dictionaries_errors.py` (A5 — 7 kinds), `test_group_b_policy.py` (B10–B12 — утверждённый контракт), `test_group_c_pricing.py`, `test_group_d_model_journal.py`, `test_group_e_state_machine.py`, `test_group_f_manager_protocols.py`, `test_group_f2_accounting_pd10.py`, `test_group_f3_reset_recovery.py`, `test_group_g2_audit_determinism.py` — call-sites конструктора без публичного slots;
- документы IMPLEMENTATION/: IMPLEMENTATION_ARCHITECTURE.md; IMPLEMENTATION_CONFORMANCE_MATRIX.md; IMPLEMENTATION_DELIVERY_REPORT.md (§17); IMPLEMENTATION_TEST_REPORT.md (§2, §7); PUBLIC_API_IMPLEMENTATION_REFERENCE.md; RESET_RECOVERY_IMPLEMENTATION_REPORT.md; SAFETY_AND_BOUNDARY_AUDIT.md (§6); TEST_COVERAGE_MATRIX.md; PD_TRACEABILITY_MATRIX.md; SHA256_MANIFEST.txt (перегенерирован, ред. H7.3.1).

Намеренно НЕ изменялись:
- четыре защищённых архитектурных документа (побитовая сверка до и
  после работы): ARCHITECTURE_H7_3.md; OWNER_DECISION_MATRIX.md;
  IMPLEMENTATION_ROADMAP.md; SHA256_MANIFEST.txt каталога H7.3;
- все прочие нормативные документы стадии H7.3 (в т.ч.
  EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md, SIGNAL_INTEGRATION_CONTRACT.md,
  DATA_CONTRACTS_H7_3.md, RESET_AND_RECOVERY.md,
  H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md, PUBLIC_API_AND_
  DEPENDENCIES.md, SHA256_MANIFEST_H7_3_SUPPLEMENT_20261203.txt,
  SHA256_MANIFEST_H7_3_5_PD10_ACCEPTANCE.txt) — согласование выполнено
  настоящим аддендумом (§5), без правки ратифицированных текстов;
- ACCOUNTING_IMPLEMENTATION_REPORT.md, INTEGRATION_DOCKING_CONTRACT.md
  (accounting-модель и docking-обязательства glue не изменились);
- ядро H7.3 вне corrective scope: errors.py, policy.py, pricing.py,
  model.py, journal.py, state_machine.py, views.py, canonical.py,
  __init__.py (без изменений — публикация новых видов записей идёт
  через словарь dictionaries.py);
- все компоненты вне H7.3: H2/H3/H5/H6/H7.0/H7.1/H7.2/Stage A,
  candidate/ — НИ ОДНОЙ правки.

Полный перечень с SHA-256 — `IMPLEMENTATION/SHA256_MANIFEST.txt`
(ред. H7.3.1; 38 файлов) и отчёт поставки corrective patch
(IMPLEMENTATION_DELIVERY_REPORT §17).
