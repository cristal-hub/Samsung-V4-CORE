# SAMSUNG-V4-CORE — STAGE F / SF-1 — ОТЧЁТ РЕАЛИЗАЦИИ
## Интеграция PositionContext (TC-1)

Дата: 2026-12-16 (UTC+8). Режим: READ ONLY / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION.

---

## 0. Базовая линия (фактическая, проверена перед изменениями)

* Фактический HEAD `main`: **`89a889326a039e1c5e8e75aae0942ab4a1e93222`**
  («Finalize Stage F documentation correction history») — HEAD origin/main после
  `git fetch` (обновлялась только remote-tracking-ссылка; история и ветки не изменялись).
* Коммит из задания **`ac9a410ce7213e42a526599f115b08bd2ef8deee` в репозитории
  отсутствует**: `git ls-remote origin` показывает единственную ветку `main`
  @ `89a8893`; объект отсутствует во всех локальных refs и в dangling-объектах
  (`git fsck`). В соответствии с требованием «проверь фактический HEAD, не
  откатывай к старому baseline» работа ведётся от фактического HEAD `89a8893`.
  На нём: спецификация `Samsung_V4_CORE_Stage_F_Task01_Historical_Engine_Spec_v1.1.md`
  присутствует; рабочая копия бит-в-бит совпадает с принятым 28-файловым
  SHA-манифестом (`r1_2_protected_audit.py:22-51`): **28/28 OK** (см. §4).
* Рабочая ветка при старте была `r1_3_baseline` (устаревшая, -45..-52 коммитов);
  выполнен `git checkout -f main` + `git merge --ff-only origin/main`
  (только перемещение указателя ветки вперёд, без rewrite'ов истории).
  Устаревшие локальные правки `scripts/run_regression.py` /
  `scripts/tests/test_run_regression.py` (контент-дифф прошлой сессии, старше
  апстримных коммитов владельца по H7.6 R5) сняты checkout'ом; backup сохранён
  вне репозитория (`/home/z/my-project/work/sf1_baseline_backup/`).

---

## 1. Изменённые файлы (ровно allowlist F0-OD-A / D-F2-6)

| Файл | Статус | Объём диффа |
|---|---|---|
| `virtual_execution/composition.py` | изменён (разрешено) | +174/-3 (из них ~50 строк кода; остальное — докстринги/комментарии в стиле репозитория) |
| `historical_engine/virtual_integration.py` | изменён (разрешено) | +16/-0 (14 строк внутри `build()`, 2 аргумента конструктора композиции) |
| `historical_engine/tests/test_stage_f2_position_context_integration.py` | НОВЫЙ (разрешено; единственный новый файл реализации SF-1) | 13 тестов (8 обязательных + 5 adversarial) |

Больше НИ ОДНОГО файла не изменено и не добавлено: `git status` — 2 modified
(оба из allowlist) + 1 untracked (тестовый файл). `git diff --check` — чисто.
Диффы: `sf1_diff_composition.diff`, `sf1_diff_virtual_integration.diff`.

Примечание к объёму: оценка досье «~10-15 строк» относилась к ядру A1.
Дифф дополнительно содержит три РАТИФИЦИРОВАННЫХ обязательных элемента:
типированный отказ batch+S-B (Q-6/D-F2-5), S-A bootstrap-запись (Q-6 «S-A в
batch допустим» + D-F2-2 «на bootstrap None → MISSING (тот же исход)») и
fail-closed гейт недоступности S-B-маркера (T-F2-SB2).

---

## 2. Реализация и точка вызова provisioning

### 2.1. `virtual_execution/composition.py`

1. **Конструктор**: два новых keyword-only параметра —
   `position_context_wiring: Optional[Any] = None` и
   `dispatch_target_resolver: Optional[Any] = None` (duck-typed; прецедент —
   существующие duck-typed зависимости конструктора). `None` = бит-в-бит
   прежнее поведение (T-F2-NOOP).
2. **`run()`**: при `mode="batch_post_pass"` И wiring И resolver заданы —
   типированный отказ `ExecutionStateError("POSITION_WIRING_SB_MODE_UNSUPPORTED: …")`
   ДО инициализации отчёта и ДО `loop.run` (никакого частичного прогона).
   `batch + S-A` (wiring без resolver) не отказывается (Q-6); `wiring=None`
   режим не меняет вовсе.
3. **`_run_interleaved()`**: захват S-B-маркера РОВНО в той же итерации,
   ДО `loop.run([event])` — новый метод `_capture_position_context_marker`:
   штатный read-only `EventDispatcher.targets_for(event)` (H.5 не изменяется);
   при `len(targets) != 1` → маркер `None` (0 → DispatchError, >1 →
   AmbiguousDispatchError в H.5 — provisioning не выполняется); состояние
   читается публичным `state_payload()` H.3 через существующий
   `instance_resolver`; значения фиксируются в момент захвата
   (`_PositionContextAnchorState` — неизменяемая пара, коммит N якорь не
   меняет). Маркер передаётся ПАРАМЕТРОМ в `_walk_event` (не mutable-поле).
4. **`_walk_event()` — шаг 1b** (между decision intake и FILL-фазой; порядок
   ключей `…, decision_input, decision, position_context, …` — D-F2-1):
   * `outcome.kind == "reset"` → ВСЕГДА явная запись
     `{"status": "NOT_APPLICABLE", "reason_code": "RESET_EVENT_NO_PROVISIONING",
     "reset_skipped": True}` (OD-RT-1; никакого молчаливого пропуска);
   * `accepted and kind == "event"` → `_provision_position_context` (ровно
     один раз за walk — никакого повторного provisioning'а);
   * не-accepted исходы (delivery_failure) → ни provisioning'а, ни записи;
   * `wiring=None` → блок не выполняется вовсе.
5. **`_provision_position_context()`**: режим S-B — anchor = захваченный
   H.3-маркер (при `None` у ПРИНЯТОГО события — fail-closed
   `ExecutionStateError` без provisioning'а: гейт T-F2-SB2; диагностическая
   метка сообщения `POSITION_WIRING_SB_MARKER_UNAVAILABLE` — см. §6(4));
   режим S-A — anchor из `vpm.confirmed_watermark(rid)` точки вызова; при
   `None` (bootstrap/пост-reset) — composition-запись штатного MISSING с
   `reason="STATE_WATERMARK_UNAVAILABLE"` (существующий reason-код
   провайдера) и `bootstrap_window: true` (OD-RT-3-A; FLAT не подставляется;
   вызов wiring невозможен — якоря не существует). Вызов — СУЩЕСТВУЮЩИЙ
   публичный `wiring.provision(identity=<RuntimeInstance H.3>, state,
   event)`; конверт возвращается wired-исходом отдельным каналом —
   BlockExecutionContext v1 не затрагивается; в `record` попадает
   `dataclasses.asdict(provenance)` + `bootstrap_window` (нет подтверждённого
   состояния позиции в момент provisioning'а — чтение `confirmed_watermark`).
   Никаких мутаций VPM; никаких новых импортов кроме stdlib `dataclasses`.

### 2.2. `historical_engine/virtual_integration.py`

В `VirtualIntegrationBuilder.build()` — после регистрации slot-identity и
ДО сборки `ExecutionConfig` (исполнение остаётся жёстко выключенным):
`position_context_wiring = PositionContextWiring(VpmPositionReadFacade(vpm))`
— штатная сборка СУЩЕСТВУЮЩЕГО exit_glue-компонента из существующих данных
прогона (никакого дублирующего provider'а/wiring'а). Композиции переданы
`position_context_wiring=…` и `dispatch_target_resolver=dispatcher`
(диспетчер создаётся в этом же методе штатно, `:584-586`). Import exit_glue
выполняется на уровне `build()` — это сохраняет line-pinned свидетельства
HE-P15 (E-82 `:160-163`, E-83 `:206-240`) нетронутыми.

### 2.3. Не изменено (подтверждение границ)

* `EXECUTION_DISABLED = True` (`virtual_integration.py:160-163`) — без
  изменений; `ExecutionConfig.execution_enabled=False` — без изменений;
  порядок HE-1 → HE-3 → HE-2 → HE-4 — без изменений.
* TC-2 provisioning (`historical_engine/context_integration.py`) — не тронут.
* `exit_glue/position_context_wiring.py`, `exit_glue/historical_context_wiring.py`,
  `exit_contracts/*`, `runtime_orchestration/*`, `virtual_position/*`,
  торговая математика, пороги, SL/TP — без изменений.
* `VirtualRunConfig` / `VirtualIntegration` / публичные результаты — без
  изменений (новых полей нет).

---

## 3. Результаты проверок (фактические числа)

| Проверка | Результат |
|---|---|
| Новый тест-файл (целиком) | **13 passed** (T-F2-BST/RST/SB1/SB2/SB3/IDX/KEY/NOOP + adversarial ×5) |
| Suite `historical_engine` | **831 passed, 0 failed** (baseline 818 + 13 новых; floor 818 не менялся) |
| `virtual_execution/tests` | **312 passed, 0 failed** (floor 312) |
| `exit_contracts/tests` | **445 passed, 0 failed** (floor 445) |
| `exit_glue/tests` | **85 passed, 0 failed** (floor 85) |
| `runtime_orchestration/tests` | **85 passed, 0 failed** |
| `virtual_position/tests` | **207 passed, 0 failed** |
| AST/import boundary (`test_stage_f1_import_boundaries.py`, `test_safety.py`, `test_j_safety_ast.py`, `exit_contracts test_import_boundaries`, `test_fail_closed` AST, `test_he3` T11/T12) | зелёные (в составе прогонов выше) |
| HE-P15 T2 evidence registry (line-pins) | **41 passed** (позиция E-82 `:160-163` сохранена) |
| `git diff --check` | чисто |
| Полный diff vs allowlist | ровно 2 изменённых + 1 новый файл; `changed_forbidden=[]` |
| Полный семиминутный regression | НЕ перезапускался (пройден владельцем на коммите; SF-4 — Windows Regression #6) |

Замечание о среде: при смешении тестовых каталогов разных пакетов в ОДНОМ
pytest-процессе воспроизводится **предсуществующий** артефакт репозитория:
`from conftest import …` в тестах исторического движка резолвится в чужой
`virtual_execution/tests/conftest.py` (коллизия имён conftest; обе стороны
коллизии существовали на HEAD). Официальный regression запускает suites
раздельно — в этом режиме все счётчики выше зелёные. К SF-1 артефакт не
относится (мои изменения его не создают и не усугубляют).

---

## 4. SHA-протокол 28 защищённых файлов

Манифест: `HE_P16_R1_SHA256_MANIFEST.txt` §2 / `r1_2_protected_audit.py:22-51`.

* **До изменений**: 28/28 SHA-256 совпадают с принятым манифестом
  (`sf1_sha_before.json`; сверка выполнена побайтово).
* **После изменений**: `changed_allowed = [composition.py, virtual_integration.py]`
  (ровно allowlist F0-OD-A), `changed_forbidden = []`, **26/26 остальных
  защищённых файлов бит-в-бит идентичны** (`sf1_sha_after.json`, verdict=OK).
* Baseline manifest не перезаписывался; сравнение до/после — отдельные
  артефакты вне репозитория.

---

## 5. Подтверждение `wiring=None` no-op

Два уровня доказательства:

1. **Внутри теста T-F2-NOOP** (13 тестов): две полные сборки HE-3 на одном
   наборе — с wiring и с white-box отключением (`_position_context_wiring = None`,
   `_dispatch_target_resolver = None`): DeliveryReport/статусы/счётчики,
   digest'ы всех журналов слоёв, audit-chain — идентичны; в записях событий
   без wiring ключ `position_context` отсутствует; ядро записей (все ключи,
   кроме добавленного) и `wm_trace` — бит-в-бит равны.
2. **Внешняя проба до/после** (скрипт вне репозитория, фикстуры идентичны
   regression): полный HE-3 прогон ДО правок зафиксирован
   (`sf1_probe_before.json`, digest `42322a55…`, детерминирован — повтор дал
   тот же digest). После правок: (а) прогон с wiring — все поля пробы,
   КРОМЕ добавленных ключей `position_context`, бит-в-бит равны baseline;
   (б) прогон с wiring=None (`sf1_probe_after_nowiring.json`) — **бит-в-бит
   равен pre-SF-1 baseline** (единственное различие — служебный флаг самой
   пробы `nowiring_mode`). Ядро протокола (orders/fills/позиции/аудит)
   не затронуто; provisioning аддитивен.

---

## 6. Наблюдения (без исправлений; вне allowlist)

1. **Причина bootstrap-MISSING**: досье F2 (§2.4) ожидало на первом событии
   `STATE_WATERMARK_UNAVAILABLE`; фактически провайдер возвращает
   `POSITION_VIEW_UNAVAILABLE` — до первого advance VPM-экземпляр ещё не
   создан (`register_slot_identity` регистрирует только SlotIdentity;
   `_InstanceState` создаётся лениво при первом advance). Обе ветки —
   штатный MISSING (никогда FLAT); OD-RT-3-A выполнена (маркер
   `bootstrap_window` определяется композицией по `confirmed_watermark is
   None` — ратифицированному определению «нет подтверждённого состояния»).
   После RESET (POST-RESET-WINDOW) причина действительно
   `STATE_WATERMARK_UNAVAILABLE` — покрыто T-F2-RST.
2. **Предсуществующая коллизия conftest** между тестовыми каталогами
   (см. §3) — кандидат в будущий docs/test micro-stage владельца.
3. **S-A bootstrap-запись** формируется композиционным уровнем (зеркало
   provenance wiring'а + существующий reason-код `STATE_WATERMARK_UNAVAILABLE`);
   вызов wiring в bootstrap S-A невозможен конструктивно. Это прямое
   следствие ратифицированных Q-6 («S-A в batch допустим») + D-F2-2
   («bootstrap None → MISSING (тот же исход)»).
4. **Диагностическая метка** `POSITION_WIRING_SB_MARKER_UNAVAILABLE` —
   защитный инвариант для «принятое событие в S-B без маркера» (конструктивно
   недостижимо: dispatch отказывает раньше walk'а); введена КАК ТЕКСТ
   сообщения исключения, НЕ как новый reason-код в каком-либо закрытом
   словаре; prod-путь не достигает её. Если владелец предпочтёт иной текст —
   правка одной строки в пределах того же allowlist.
5. Коммит `ac9a410…` из задания на remote отсутствует (см. §0) — требуется
   сверка владельцем (локальный коммит не был опубликован либо хеш отличен).

---

## 7. Публикация

Изменения выполнены в рабочей копии `main` @ `89a8893` в sandbox-окружении.
**Commit не создавался и не публиковался**: у исполнителя нет авторизованных
прав push в `cristal-hub/Samsung-V4-CORE`, и публикация защищённых диффов
требует владельческого решения. Пакет передачи: два дифф-файла + новый
тест-файл + SHA-протокол + пробы (артефакты вне репозитория). После
публикации владельцем будет доступен commit SHA/ссылка.

---

## 8. Критерий завершения

Все обязательные тесты (8) и adversarial-сценарии (5) зелёные; SHA-ограничения
выполнены (26/26 бит-в-бит, 2 разрешённых файла, 1 новый тест-файл);
`git diff --check` чист; полный diff строго в allowlist; `wiring=None` доказан
бит-в-бит на двух уровнях; границы EXECUTION_DISABLED и торговой логики не
затронуты. **SF-1 = PASS** (в границах шага; полный PASS Stage F по-прежнему
ограничен отложенным Q-3 — NOT_COLLECTED-разделы SF-2, §10.3 спецификации).
