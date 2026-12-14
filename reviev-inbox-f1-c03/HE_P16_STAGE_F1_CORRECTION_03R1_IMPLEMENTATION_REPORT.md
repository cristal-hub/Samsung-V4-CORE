# HE-P16 STAGE F1 — CORRECTION 03R.1 — IMPLEMENTATION REPORT
## Targeted Runtime Witness Hardening — полная связка пяти журнальных полей last_event

Дата: 2026-12-14. Статус: точечная коррекция Correction 03R (без
расширения архитектурного scope). Поставка 03R.1 существует ТОЛЬКО в
ZIP/review-поставке; рабочий корень репозитория и защищённые стадии не
изменялись. Commit/push/PR не выполнялись.

---

## 1. Исходная точка

| Параметр | Значение |
| --- | --- |
| Репозиторий | cristal-hub/Samsung-V4-CORE, ветка main |
| Ожидаемый HEAD | `0ba675fd9a1f0a9777db3e45af2a093a9da3de61` |
| Фактический HEAD после fetch | `0ba675f…` — СОВПАДАЕТ (расхождение отсутствует, STOP не требуется) |
| Состав коммита 0ba675f | ТОЛЬКО добавление поставки Correction 03R в `reviev-inbox-f1-c03/` (17 файлов поставки + манифест); рабочие файлы корня не затронуты |
| Рабочий `historical_engine/carrier_integration.py` в корне | Correction 02 (`034fb54a…`, 1168 строк) — НЕ менялся; 03R.1 его не редактирует (§1 задания) |
| Поставка Correction 03R в inbox | манифест 17/17 OK (бит-в-бит) |
| Protected SHA baseline | 26/26 PASS до изменения |
| Python | 3.12.16 (Python 3.11 в песочнице отсутствует; честно зафиксировано — на 3.11 тесты НЕ запускались) |
| Базис 03R.1 | поставка 03R применена в review-копии; baseline-регрессия воспроизведена: 754 passed |

## 2. Дефект Correction 03R (подтверждён изучением исходников)

`_verify_runtime_witness` (Correction 03R) сверяла `last_event` только
по **двум** полям: `event_id` и `sequence_number`. При этом
authoritative `RuntimeState.with_committed_event()` (H.3,
`strategy_runtime/state.py`) формирует `last_event` из **пяти** полей:

1. `event_id` — из `event.event_id`;
2. `event_type` — из `event.event_type.value`;
3. `event_time` — из `event.event_time`;
4. `sequence_number` — из `event.sequence_number`;
5. `source` — из `event.source`.

Следствие: событие-подмена B с совпадающими event_id/sequence_number,
но подменённым `event_type`, `event_time` или `source` проходила
witness нераспознанной. Для НЕ-БАРНЫХ событий сертификация не
вызывается (контракт §6.8.4), поэтому witness — единственный слой
связки «переданное событие ↔ фактически обработанное»; неполнота
сверки была существенной именно там. Для BAR_CLOSED неполнота
компенсировалась проверкой `last_bar == payload["bar"]` (5 OHLCV), но
связка журнальных полей оставалась частичной и там.

## 3. Исправление (точно указанные места)

Файл: `historical_engine/carrier_integration.py`
(в review-поставке), метод `BarProgressionCarrierRuntime._verify_runtime_witness`:

1. **Блок связки last_event (ЕДИНСТВЕННОЕ смысловое изменение)**:
   прежняя проверка двух полей заменена полным перебором ПЯТИ полей:

   | Поле `RuntimeEvent` | Поле `last_event` |
   |---|---|
   | `event.event_id` | `event_id` |
   | `event.event_type.value` | `event_type` |
   | `event.event_time` | `event_time` |
   | `event.sequence_number` | `sequence_number` |
   | `event.source` | `source` |

   Любое расхождение любого поля — typed refusal
   `PARITY_RUNTIME_WITNESS_MISMATCH` (существующий reason code,
   контракт не менялся) с именем поля и обоими значениями. Связка
   применяется к ЛЮБОМУ наблюдаемому событию (не-барному и барному):
   для баров она строго усиливает прежнюю двух-полевую связку,
   проверка `last_bar == payload["bar"]` (5 OHLCV) сохранена без
   ухудшения и выполняется после неё.

2. **Docstring метода** — обновлён (пункт (2): пять полей; пометка
   Correction 03R.1).

3. Сохранены без изменений: проверка `events_processed ==
   sequence_number` (курсор), отказ при отсутствии/повреждённом
   witness (`state_payload() is None`, `last_event` не Mapping),
   fail-closed поведение, транзакционность observe (отказ не меняет
   состояние/журнал/сертификаты).

НЕ изменено: H.3 (`state.py` `with_committed_event`/`payload` —
побитово идентичны baseline), Stage E, Stage D/B, Composition,
`exit_contracts/carriers/bar_progression.py`, стратегическая логика,
существующие reason codes (словарь 36 без изменений), все прежние
контракты observe/correlation/restore.

Исправление использует ТОЛЬКО публичный runtime witness
(`state_payload()`); модификация защищённого H.3 не потребовалась —
STOP-условие не активировано.

## 4. Новые adversarial-тесты

Новый файл
`historical_engine/tests/test_stage_f1_correction03r1_nonbar_witness.py`
(12 тестов): RT-01 (event_type), RT-02 (event_time), RT-03 (source),
RT-04 (positive control), RT-05 (field-by-field матрица всех пяти
полей: event_id/event_type/event_time/source в явных кейсах +
sequence_number через сценарий «легитимный коммит, затем та же
identity с sequence+1» — непрерывность проходит, witness отказывает),
RT-06 (missing last_event после штатного reset(); инкарнация с тем же
детерминированным rti без единого коммита — outcome-арбитраж между
инкарнациями отказан), RT-07 (cursor/continuity + stale witness при
полностью подлинной идентичности), regression guard (BAR_CLOSED
проверка payload не ухудшена). Каждая атака: реальный RuntimeInstance,
реальная обработка через штатный loop, настоящий DispatchOutcome,
подмена ровно одного поля, typed refusal + побитовая неизменность
состояния (state_sha256 + обе ленты).

Все атаки проходят через штатную публичную границу
`observe_accepted`; внутренние объекты не подменяются; H.3 не
модифицируется (RT-06 использует публичный `reset()` и детерминизм
генератора identity — допустимые тестовые средства).

## 5. Регрессия и доказательства

* Full per-package regression (та же методология, что 03R): все наборы
  зелёные; historical_engine **766 passed** (754 + 12 новых); audit_ledger
  G6 (1 failed) и candidate collection (ModuleNotFoundError)
  воспроизведены на ЧИСТОМ `0ba675fd` (git stash) — предсуществующие,
  не вызваны 03R.1. Подробности: `…_03R1_TEST_REPORT.md`,
  `…_03R1_REGRESSION_LOG.txt`.
* Red-team: 65 кейсов — 56 DETECTED, 8 CONTROL_OK, 1 DOCUMENTED,
  **0 BYPASS** (`…_03R1_RED_TEAM_REPORT.md`, генерирован из фактического
  JSON).
* Protected SHA: 26/26 до и после (`…_03R1_PROTECTED_SHA_AUDIT.txt`).
* ZIP распакован в чистый клон `0ba675fd`: **766 passed** — поставка
  самодостаточна (root-extractable поверх исходного состояния корня).

## 6. Историчность базы

Документы Correction 03R сохранены владельцем в
`reviev-inbox-f1-c03/` без изменений и остаются исторической базой:
03R.1 НЕ переписывает историю 03R — дефект (частичная связка
last_event) зафиксирован как неполнота реализации 03R, обнаруженная
после поставки 03R, исправленная точечно в 03R.1.
