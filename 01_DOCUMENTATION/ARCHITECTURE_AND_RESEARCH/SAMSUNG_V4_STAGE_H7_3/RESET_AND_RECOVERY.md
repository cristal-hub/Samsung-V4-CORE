# SAMSUNG V4 — STAGE H.7.3
# RESET_AND_RECOVERY — RESET, ОЧИСТКА И ВОССТАНОВЛЕНИЕ

**Дата:** 2026-12-03. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**Решения:** PD-11 (RESET при открытой позиции), PD-13
(персистентность/восстановление), PD-20 (якорная модель) — RESOLVED,
приняты как действующие; протоколы H.7.3.4 (сценарий B, гейт
RECOVERY_CONSISTENCY C-1…C-10, матрицы S-1…S-16 / R1…R18) — приняты.
**Обязательство задания:** не менять семантику RESET существующих
компонентов (H.5, H.6, H.7.0, H.7.1, H.7.2) — соблюдено: H.7.3
потребляет DC-2 ResetNotice как есть.

---

## 1. Семантика RESET: контракт DC-2 (не изменяется)

DC-2 `ResetNotice` (H.7.0) — единственный элемент управления VPM.
Обязанности downstream-слоёв при RESET, установленные
`DATA_CONTRACTS_H7_2.md` §4 / DC-2(а)(б)(в):

* **(а)** удалить ВСЁ мутабельное состояние экземпляра, включая
  реестры идемпотентности;
* **(б)** сохранить append-only аудит;
* **(в)** ключи нового состояния включают `stream_epoch_after`
  (N-14 — записи старой эпохи структурно недостижимы).

Поля DC-2: `runtime_instance_id`; `trigger ∈ {event, api}`;
`stream_epoch_after` (НОВАЯ эпоха; для trigger=event ==
event.stream_epoch + 1); `state_version_after: Optional[int]`;
`event_id`, `sequence_number` (nullable только для trigger=api);
`execution_run_id`, `instrument_id` (резолвятся Reader'ом через
binding владельца). Ключ идемпотентности RESET —
`(runtime_instance_id, stream_epoch_after)`.

## 2. Что очищается и что сохраняется в VPM

| Категория | При RESET | Обоснование |
|---|---|---|
| state-реестр (rid, epoch, decision_sha256) | ОЧИЩАЕТСЯ (только этот rid) | DC-2(а) |
| диагностический дедуп-реестр | ОЧИЩАЕТСЯ (только этот rid) | DC-2(а) |
| счётчики (period_pnl, streak) | ОЧИЩАЮТСЯ (новая эпоха с нуля) | PD-14 |
| состояние слота (OPEN-вхождение) | RESET_CLEARING → CLEARED; слот → FLAT | PD-11 |
| confirmed_watermark | := "OPEN" (эпоха открыта, событий не подтверждено) | PD-20/CORRECTION-1 |
| applied_watermark | := None | CORRECTION-2 |
| reset_version_anchor | := notice.state_version_after (None → BASELINE_UNRESOLVED) | PD-20/CORRECTION-1 |
| PositionJournal | СОХРАНЯЕТСЯ ПОЛНОСТЬЮ (append-only) | DC-2(б) |
| терминальные CLOSED-вхождения в истории | СОХРАНЯЮТСЯ | история эпох |
| accrued_entry_fee / fees_paid_total CLEARED-вхождения | СОХРАНЯЮТСЯ (в pre-reset снимке) | PD-11/CORRECTION-3 |
| позиции ДРУГИХ экземпляров | НЕ ЗАТРАГИВАЮТСЯ | S-5 изоляция |
| записи журналов других слоёв | вне зоны VPM | границы |

## 3. Открытые виртуальные позиции при RESET: RESET_CLEARING (PD-11)

* Никакого «фиктивного закрытия»: НЕ создаётся цена, комиссии,
  realized PnL (`exit_price=None`, `fees_amount=None`,
  `realized_pnl_delta=None`, `pnl_unresolved=True`).
* Вхождение → CLEARED (терминальный статус); слот → FLAT.
* Pre-reset снимок (включая accrued_entry_fee — sunk cost и
  fees_paid_total — историческая сумма) фиксируется в payload
  перехода RESET_CLEARING НАВСЕГДА.
* period_pnl/streak новой эпохи не наследуют CLEARED-результат
  (вне win/loss-статистики); sticky-остатки отсутствуют.
* Синтетический ключ идемпотентности RESET_CLEARING:
  `canonical_sha256({rid, epoch_after, "reset_clearing"})`.

## 4. Предотвращение случайного повторного создания позиции после RESET

1. epoch-guard: события старой эпохи отклоняются
   (S-3/N-14) — «старый» ENTRY не может открыть позицию в новой
   эпохе.
2. Новые ключи включают stream_epoch_after (DC-2(в)): реестры новой
   эпохи пусты, но записи старой эпохи структурно недостижимы.
3. Терминальность вхождений: CLEARED/CLOSED не переоткрываются;
   новое открытие — новое вхождение (новый seq/id, PD-1).
4. Правило первого события новой эпохи == A+2 (сценарий A) —
   advance-гейт; попытка «перепрыгнуть» или повторить старые версии
   → GAP/EPOCH_MISMATCH.
5. RESET-идемпотентность (rid, stream_epoch_after): повтор того же
   RESET — no-op + observation; RESET той же эпохи с другим якорем —
   CONFLICTING_RESET (fail-closed).

## 5. Требуется ли восстановление из журнала

Да — при рестарте процесса. Модель v1 (PD-13): in-memory +
append-only журнал; восстановление ТОЛЬКО детерминированным
replay'ем; snapshot-восстановление ядра — H.7.6. До успешного
recover() — статус UNRECOVERED: apply/advance → PositionStateError;
контексты не строятся; «притворное» состояние невозможно.

## 6. recover(): восстановление из СОБСТВЕННОГО журнала

1. Последовательное применение записей по record_index:
   state-changing переходы (с ПОВТОРНОЙ верификацией
   transition_sha256/record_sha256 и инвариантов) восстанавливают
   состояния слотов (вкл. accrued_entry_fee/fees_paid_total),
   агрегаты, ОБА водяных знака и reset_version_anchor КАЖДОЙ эпохи
   (из on_reset-записей), state-реестр; диагностические записи →
   diag-дедуп; RESET-записи → переключение эпохи.
2. Подтверждённые OPENED/CLOSED/RESET_CLEARING НЕ пере-применяются
   (state-реестр + терминальность).
3. ОБА водяных знака восстанавливаются НЕЗАВИСИМО
   (приравнивание applied←confirmed ЗАПРЕЩЕНО; они различны:
   e.g. confirmed=(2,10), applied=(2,8)).
4. Восстановление ТОЛЬКО из СВОЕГО append-only PositionJournal:
   H.3-snapshot НЕ является источником/доказательством восстановления
   VPM; H.3 execution_trace() НЕ заменяет PositionJournal (I-6).
5. Дефект журнала (дыра record_index / несовпадение хеша) →
   PositionStateError; UNRECOVERED (fail-closed; никакого частичного
   восстановления, никакой «догадки»).
6. Успех → статус RECOVERED (или RECOVERED_EMPTY для пустого
   журнала) + запись position_recovery_completed (с digest-якорем).
7. РЕЗЮМЕ СТАТУСОВ: RECOVERED/RECOVERED_EMPTY (VPM восстановлен) ≠
   RECOVERY_CONSISTENCY_PASSED (гейт пройден — право обрабатывать
   события).

## 7. Сценарий B: snapshot/restore после событий новой эпохи

Каноническая последовательность (H.7.3.4, ред. 3; 14 шагов — сводка):

1. RESET принят → якорь A; 2. новая эпоха (adjacency +1); VPM
on_reset: confirmed:="OPEN", applied:=None, anchor A; 3.
initialize() — обязательный шаг (state_version A+1); 4. события
эпохи: первое == A+2, затем +1 (до точки восстановления K); 5. H.3
snapshot на версии K; 6. целевой H.3 RuntimeInstance →
initialize() (CREATED → INITIALIZED); 7. restore_snapshot():
версия K восстановлена ДОСЛОВНО; статус ОСТАЁТСЯ INITIALIZED —
restore НЕ активирует; 8. identity (8 полей) и K верифицированы;
9. ЯВНЫЙ start() (INITIALIZED → ACTIVE; эквивалент H.5
activate()); 10. статус ACTIVE подтверждён (иначе событие
отклоняется — N1); 11. VPM восстанавливает СВОЁ состояние
ИСКЛЮЧИТЕЛЬНО из СВОЕГО журнала: recover() → RECOVERED; 12.
confirmed/applied восстановлены РАЗДЕЛЬНО; 13. гейт
RECOVERY_CONSISTENCY: identity; epoch; **state_version K == J РОВНО**
(восстановленная версия H.3 == версия confirmed-watermark VPM);
watermarks согласованы; оба восстановления полны; нет
дыр/конфликтных RESET/незавершённых операций →
RECOVERY_CONSISTENCY_PASSED; 14. ТОЛЬКО после успеха гейта
следующее обычное событие == **K+1** (НЕ A+2); дубликат K — no-op;
K+2 → GAP_DETECTED.

Негативные случаи: N1 событие после restore до start() →
InvalidLifecycleTransition; N2 повторный start() → отказ; N3 start
пропущен → fail-closed (R17); N4 start() из неподдерживаемого
статуса → контролируемый отказ, статус неизменен (R18).

## 8. Гейт RECOVERY_CONSISTENCY (C-1…C-10)

Исполняется GLUE на публичных API обеих сторон (обязательство
glue/владельца; не является публичным методом VPM):

| # | Условие |
|---|---|
| C-1 | runtime_instance_id совпадает (H.3 snapshot ↔ VPM слот) |
| C-2 | execution_run_id и instrument_id совпадают |
| C-3 | definition/profile identity согласованы |
| C-4 | stream_epoch совпадает |
| C-5 | **восстановленная state_version H.3 == версия confirmed-watermark VPM — ТОЧНОЕ РАВЕНСТВО (K == J)** |
| C-6 | recover() завершён (RECOVERED); журнал полон |
| C-7 | restore H.3 завершён без ошибок; экземпляр приведён в ACTIVE ЯВНЫМ start()/activate() |
| C-8 | нет пропущенных/неподтверждённых событий в эпохе |
| C-9 | нет конфликтных RESET (якорь/эпоха согласованы с цепочкой notice) |
| C-10 | нет незавершённой операции, способной изменить позицию, отсутствующей в журнале |

Правила K/J: K == J → продолжение (следующее событие K+1);
K > J → BLOCK (автопереход VPM к K ЗАПРЕЩЁН — подтверждения
J+1..K потеряны); K < J → BLOCK (автооткат ЗАПРЕЩЁН — snapshot
устарел); противоречие/недоступность данных →
RECOVERY_CONSISTENCY_UNPROVEN (fail-closed; доставка запрещена).
Блокировка снимается ТОЛЬКО внешним RESET или новым полным
согласованным восстановлением. Гейт ничего не восстанавливает и не
выполняет скрытых жизненных транзиций.

## 9. Исключение потери истории

* Журналы append-only и НИКОГДА не очищаются ни RESET, ни
  восстановлением (DC-2(б); PD-13).
* digest()/digest_for(rid) позволяют проверить полноту; дыры
  record_index → fail-closed (S-8/S-10), а не «пропуск с молча».
* Мульти-эпохальный replay: журнал содержит все эпохи; каждая
  on_reset-запись переключает эпоху (якорь/водяные знаки), каждый
  переход применяется в своей эпохе; финальное состояние ==
  до-рестартное бит-в-бит (S-7).
* Полная потеря журнала → UNRECOVERED навсегда (до внешнего
  решения владельца); полу-восстановление невозможно.

## 10. Совместимость с RESET-семантикой принятых стадий (НЕ изменяется)

| Слой | RESET-семантика (принята) | Действие H.7.3 |
|---|---|---|
| H.5 | никакой автоматической транзиции; восстановление — явная цепочка reinitialize()→activate() (R-5) | glue выполняет цепочку ДО первого события; VPM ожидает advance |
| H.6 | on_reset(rid) + journal.append_reset; приостановка снимается RESET | VPM не вмешивается |
| H.7.0 | очистка реестров/курсоров экземпляра; epoch_floor = stream_epoch_after; журнал сохраняется | VPM потребляет DC-2 как есть |
| H.7.1 | apply_reset(notice): очистка реестра интерпретации; floor; reset_repeat no-op | VPM не вмешивается |
| H.7.2 | apply_reset(notice): очистка реестра вердиктов + floor; журнал сохраняется; профиль не удаляется (окно смены — RQ-9) | VPM не вмешивается |
| H.7.3 | (этот документ) | — |

Согласование якорной модели с H.5 R-5: после RESET glue обязан
выполнить reinitialize()+activate() ДО первого события (это
потребляет A+1 и объясняет A+2 первого события — сценарий A).
Изменение H.3-жизненного цикла владельцем потребует ПЕРЕОПРЕДЕЛЕНИЯ
правила A+2 той же методологией (трасса + тесты) — зафиксировано
как архитектурная зависимость, не как правка H.7.3.
