# HE-P16 — STAGE E — CORRECTION 01

# FULL IDENTITY BINDING / CALLER CERTIFICATION / IDEMPOTENCY — CORRECTION REPORT

**Task ID:** HE-P16-STAGE-E-CORRECTION-01 (Phase 2 of the consolidated recovery & correction task)
**Repository:** `cristal-hub/Samsung-V4-CORE`, branch `main`
**Baseline (обязательный, новый):** `523d99995794e7bd970d0d33030879db83969690` ("Add files via upload", 2026-12-14) — `origin/main` = `9d61f176953b884ae342787e0f21d6f664119b17` + применённая и принятая поставка Phase 1 (Stage D Recovery 01). Ancestry: `523d999^ = 9d61f17^*`-цепочка (`9d61f17^ = e27d38b`, `e27d38b^ = 3ff33265`), линейная, без переписывания [FACT: `git rev-parse`, `git log`]
**Phase 1 в baseline подтверждена:** три файла Stage D в `523d999` byte-identical к принятому `3ff33265` (`c91d4688…`, `eb594c6c…`, `10fdc0d8…`); `HE_P16_STAGE_D_RECOVERY_REPORT.md` присутствует с SHA `83bfc8cf…` — совпадает с переданной поставкой [FACT]
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / без broker/network / без активации исполнения / без изменения торговой семантики
**Изменённые файлы (allowlist, ровно 3):** `exit_contracts/carriers/bar_progression.py`, `exit_contracts/carriers/__init__.py`, `exit_contracts/tests/test_bar_progression.py`
**НЕ изменены (из allowlist, byte-identical к baseline):** `exit_contracts/state_document.py`, `exit_contracts/tests/test_state_document.py` — TC-3 публичная поверхность, внешняя четырёхполевая схема, порядок проверок и Stage B `__all__` не тронуты [FACT: SHA `59a35434…` / `4370e765…` совпадают с baseline]
**Новый файл (ровно 1):** этот отчёт
**Статус:** реализация завершена, полный протокол зелёный; **Stage E не объявляется принятым самостоятельно** — поставка передана на независимый аудит. Stage F/G не начаты; OD-3 не решался; commit/push/PR/merge не выполнялись.

---

## 1. Резюме

Исправлена существующая Stage E реализация (не параллельная версия). Устранены дефекты поставки Task E-01:

1. **Полная identity-привязка носителя (§3.A ТЗ).** Payload носителя дополнен строгим блоком `carrier_identity` {runtime_instance_id, execution_run_id, instrument_id, stream_epoch} — вместе с block_instance_id и opened_event_anchor носитель теперь привязан ко всей требуемой identity. `advance` требует точного совпадения identity события с носителем; `restore` требует точного совпадения всех expected_* полей. Продолжение состояния другого runtime, execution run, инструмента или эпохи — типизированный отказ. bool не принимается вместо int; отсутствующие/лишние поля — отказ; значения по умолчанию отсутствуют BY DESIGN. TC-3 внешняя схема НЕ изменена — identity живёт в строго валидируемом payload носителя.
2. **Caller certification для BAR_CLOSED (§3.B ТЗ).** Устранён старый API `advance(document, *, event_id, sequence_number, event_type)`, принимавший произвольные аргументы. Теперь `advance(document, *, event: CertifiedAcceptedEvent)` принимает ТОЛЬКО иммутабельный строго типизированный объект принятого события (event_id, event_type, sequence_number, runtime_instance_id, execution_run_id, instrument_id, stream_epoch, обязательный acceptance_status). Инкремент возможен ТОЛЬКО при: acceptance_status == `CALLER_ACCEPTANCE_STATUS_ACCEPTED`, полном identity-совпадении, event_type == BAR_CLOSED и корректном каузальном порядке. Граница доверия задокументирована честно: это контракт доверия между слоями, а НЕ криптографическое доказательство принятия.
3. **Идемпотентность (§3.C ТЗ).** Точный повтор последнего применённого события (тот же event_id + sequence + identity + accepted + BAR_CLOSED) — идемпотентный NO-OP: возвращается ТОТ ЖЕ документ, progression_count не растёт. Конфликтующий повтор (тот же ID, другой sequence; тот же ID+sequence, чужая identity), старый дубликат, out-of-order — типизированные отказы. Sequence gaps разрешены.
4. **Счётчик (§3.D ТЗ).** progression_count стартует с нуля, инкремент строго +1 за новый qualifying BAR_CLOSED; разность sequence нигде не вычисляется (AST-запрет сохранён и усилен); restore не пересчитывает счётчик.
5. **Stream epoch (§3.E ТЗ).** Хранится в carrier_identity; несовпадение на advance/restore — отказ; после явного RESET публичной инфраструктуры H.3 (with_reset, epoch+1) носитель новой эпохи отказывает событиям старой; скрытого reset у carrier нет.
6. **TC-3 и OD-10 (§3.F ТЗ).** Сохранены полностью: четырёхполевая схема, публичный API Stage B, порядок version → identity → schema, строгий restore, запрет миграций/repair/defaults/silent reset, запрет второго внутреннего SHA-256. `state_document.py` byte-identical.

Версия формата поднята **`bar_progression_state_v1` → `bar_progression_state_v2`**: payload-схема расширена (identity-блок), старый API заменён; по OD-10 любые другие версии (включая v1 поставки Task E-01) — типизированный отказ БЕЗ миграции. Промышленных данных в формате v1 не существует (Stage F/G не начинались), несовместимость ни на что не влияет.

## 2. Baseline и среда (проверены перед началом)

| Пункт | Значение |
|---|---|
| origin/main после fetch | `523d99995794e7bd970d0d33030879db83969690` [FACT] |
| Рабочее дерево перед изменениями | чистое (0 modified, 0 untracked) [FACT: `git status --porcelain`] |
| Stage D Correction 01 в базе | byte-identical к `3ff33265` [FACT: SHA трёх файлов] |
| Python / pytest | 3.12.16 / 9.0.2 [FACT] |
| ОС | Linux 5.10.134 x86_64 [FACT] |
| Tracked files в baseline | 1 059 [FACT] |

---

## 3. Поставляемое

### 3.1. `exit_contracts/carriers/bar_progression.py` (переработан)

Публичная поверхность (экспортируется через `carriers/__init__.py`, `__all__` из 8 имён):

| Имя | Статус | Назначение |
|---|---|---|
| `BAR_PROGRESSION_STATE_SCHEMA_VERSION` | изменено | `"bar_progression_state_v2"` (TC-3 version gate: только точная константа) |
| `CALLER_ACCEPTANCE_STATUS_ACCEPTED` | **новое** | `"accepted"` — единственный допустимый статус certification |
| `EVENT_TYPE_BAR_CLOSED` | без изменений | `"BAR_CLOSED"` |
| `CertifiedAcceptedEvent` | **новое** | иммутабельный объект принятого события (§4.2) |
| `BarProgressionIdentity` | **новое** | иммутабельный identity-блок носителя (4 поля) |
| `BarProgressionAnchor` | без изменений | якорь события входа {event_id, sequence_number} |
| `BarProgressionState` | расширено | + runtime_instance_id, execution_run_id, instrument_id, stream_epoch |
| `BarProgressionCodec` | переработано | build_initial / advance / persist / restore (§4.3–§4.6) |

**Payload-схема носителя v2 (строгая, ровно 5 ключей):** `carrier_identity` (ровно 4 ключа), `progression_count` (int ≥ 0), `last_bar_event_id` (None/строка), `last_bar_sequence_number` (None/int ≥ 1), `opened_event_anchor` (ровно 2 ключа). Незнакомые/недостающие ключи на любом уровне — отказ; bool не принимается вместо int; консистентность нулевого состояния (count == 0 ⇔ last_* == None).

**Изменение Stage E API — осознанное и санкционированное ТЗ (§4.B: «Заменить текущую схему передачи произвольных аргументов»):** старый `advance(document, *, event_id, sequence_number, event_type)` удалён. Поверхность Stage B (StateDocument/StateDocumentCodec, `state_document.py`, корневой `__init__.py` exit_contracts) — byte-identical; Stage D/B/C файлы не тронуты.

### 3.2. `CertifiedAcceptedEvent` — контракт доверия (честная формулировка)

Объект — замороженный dataclass с валидацией структуры в `__post_init__` (непустые строки; int ≥ 1; bool запрещён; `acceptance_status` — обязательное поле БЕЗ значения по умолчанию: certification не может быть подставлена молча).

**Что это:** явная граница ответственности — доверенный вызывающий слой (historical event driver / runtime) строит объект ТОЛЬКО после фактического принятия события и подтверждения его квалификации; carrier проверяет структуру, точные типы, полный identity-набор, статус и event_type.

**Чем это НЕ является:** криптографическим доказательством факта принятия. Обычный Python-объект технически может быть построен любым кодом — это контракт доверия между слоями, задокументированный в заголовке модуля и docstring класса. Также честно: carrier НЕ является HistoricalEventDriver — не читает historical dataset, не подключается к брокеру, не устанавливает сам факт доставки события, не валидирует provenance DeliveryReport. Запрещённые импорты (historical_engine, strategy_runtime, exit_glue, VPM, decision_engine, virtual_*, audit_ledger, execution_audit_glue) отсутствуют — проверено AST-тестами (§5, группа G).

### 3.3. `build_initial` — полная identity при рождении носителя

```
build_initial(*, block_instance_id, runtime_instance_id, execution_run_id,
              instrument_id, stream_epoch, opened_event_anchor) -> StateDocument
```
Все identity-аргументы обязательны; дефект любого — StateDocumentInvalidError.

### 3.4. `advance(document, *, event: CertifiedAcceptedEvent)` — порядок проверок

1. Документ семейства v2, payload по схеме (иначе VersionError/InvalidError).
2. `event` — РОВНО `CertifiedAcceptedEvent` (dict/None/произвольные поля — InvalidError; duck-typing запрещён).
3. `acceptance_status == "accepted"` (rejected/pending/произвольный — InvalidError).
4. `event_type == "BAR_CLOSED"` (не-барные сертифицированные события НИКОГДА не двигают прогрессию, §6.8.4).
5. Полная identity-привязка: runtime_instance_id, execution_run_id, instrument_id, stream_epoch события == carrier_identity носителя (иначе StateDocumentIdentityError).
6. Идемпотентность/каузальность:
   - `event_id == last_bar_event_id` и `sequence_number == last_bar_sequence_number` → **NO-OP** (возвращается тот же объект);
   - `event_id == last_bar_event_id`, другой sequence → InvalidError;
   - другой event_id при `sequence_number <= last_bar_sequence_number` → InvalidError (out-of-order / старый дубликат);
7. Успех: НОВЫЙ StateDocument, progression_count + 1, last_bar_* — provenance.

Порядок «status → event_type → identity → idempotency» машинно закреплён тестами; при любом отказе документ не изменяется.

### 3.5. `restore` — строгий restore с полной identity-привязкой

```
restore(raw, *, expected_block_instance_id, expected_runtime_instance_id,
        expected_execution_run_id, expected_instrument_id,
        expected_stream_epoch, expected_opened_event_anchor) -> BarProgressionState
```
Порядок: (1) `StateDocumentCodec.load` — version gate → block identity → schema (порядок TC-3 не изменён); (2) строгая payload-схема v2; (3) точное совпадение ВСЕХ expected_* identity-полей + якоря — любое несовпадение → StateDocumentIdentityError. Все аргументы обязательны; reset-fallback невозможен; частичное восстановление запрещено.

### 3.6. `persist` / H.3

`persist(document)` — как в Task E-01 (deep-frozen JSON-safe форма), precheck семейства. Целостность storage/snapshot — исключительно envelope-механика H.3 (tamper → StateIntegrityError); второго внутреннего хеша НЕТ. Явный reset — только публичный `with_reset` H.3 (epoch+1); carrier не содержит reset-пути.

### 3.7. Размещение carriers/

Подпакет `exit_contracts/carriers/` сохранён (решение Task E-01 не пересматривалось): Stage B surface-pin корня пакета не нарушен (тест зелёный без изменений), направление импортов — абсолютные self-package (прецедент providers/), циклов нет (AST-аудит), реэкспортов ровно 8 имён, отдельный `carriers/__init__.py` включён в AST-аудит импортов. Второй корневой копии BarProgression НЕ существует.

---

## 4. Матрица тестирования Correction 01 (`test_bar_progression.py`, 84 теста; +36 к поставке E-01)

| Группа ТЗ §6 | Тесты (ID) | Что доказывает | Результат |
|---|---|---|---|
| A. TC-3 lifecycle | `test_state_document.py` S-13…S-16 + sd_* (37) | persist/load round-trip; immutability; JSON safety; version/identity/schema refusal; порядок version→identity→schema (c01_b1…b6); no migration; no reset fallback | PASS (файл и модуль byte-identical) |
| B. Identity | `test_c01_a_advance_foreign_identity_field_refused` (×4), `test_c01_a_advance_foreign_epoch_refused_explicit`, `test_c01_a_restore_foreign_identity_field_refused` (×4), `test_s17_build_initial_refuses_defective_identity` (×19), `test_s22_restore_refuses_payload_schema_violations` (×28, вкл. 11 identity-мутаций), `test_s22_restore_refuses_foreign_block_identity`, `test_s22_restore_refuses_foreign_anchor` | несовпадение КАЖДОГО identity-поля на advance/restore → typed refusal; отсутствие/лишние ключи; bool-as-int; пустые строки | PASS |
| C. Caller certification | `test_c01_b_*` (6) | valid accepted BAR_CLOSED → инкремент; rejected/чужой статус → отказ; non-BAR_CLOSED → отказ; malformed certification (dict/None/str) → отказ; mismatched identity → IdentityError; certification не подставляется молча (обязательное поле, TypeError); иммутабельность объекта | PASS |
| D. Idempotency | `test_c01_c_*` (7) + `test_s20_defective_event_arguments_refused` | точный повтор → no-op (тот же объект, счётчик не растёт; повтор no-op — снова no-op); persist-форма после no-op идентична; тот же ID другой sequence → отказ; тот же ID+seq чужая identity → отказ; старый дубликат → отказ; out-of-order → отказ; sequence gap → разрешён; отсутствие мутации при 6 видах отказов | PASS |
| E. Counter independence | `test_s21_*` (4) | старт с нуля; строго +1; дельта sequence ≠ счётчик (сценарий 8≠3); огромные sequence не меняют инкремент; restore не пересчитывает (298≠3); AST: нет вычитания с sequence-операндами, инкремент — литерал 1 | PASS |
| F. Persistence / H.3 | `test_s22_restore_*`, `test_s23_*` (4) | restore round-trip с полной identity; версии v0/v1/v3 → VersionError (v1 — формат до коррекции, отказ без миграции); РЕАЛЬНЫЙ H.3 round-trip (RuntimeState → build_snapshot_envelope → validate → rebuild → restore): побитово равный payload/state_sha256, полная identity; tamper счётчика И identity-блока → StateIntegrityError; чужая identity/эпоха поверх реального snapshot → отказ; детерминированный replay → идентичная persist-форма; идемпотентность после H.3 restore; explicit RESET (epoch+1) → новая эпоха инкрементируется штатно, события старой эпохи → отказ | PASS |
| G. Architecture | `test_stage_e_ast_*` (9) + `test_stage_e_no_second_state_engine_and_no_inner_hash`, `test_s24_format_is_convention_neutral_od3_unresolved` | AST-allowlist импортов 3 модулей (включая carriers/__init__.py); запрещённые корни (strategy_runtime, historical_engine, exit_glue, decision_engine/VPM, virtual_*, audit_ledger, execution_audit_glue, hashlib, subprocess, socket, random); брокер/сетевые токены (скан всего исходника); нет второго state engine; нет внутреннего payload-хеша; OD-3-нейтральность (скан кода без docstring) | PASS |

Уровни доказательств (честная маркировка): `[NEW-UNIT]` — контрактные тесты формата; `[INTEGRATION-RuntimeState]` — реальные публичные API H.3 (`with_committed_event`, `build_snapshot_envelope`, `validate_snapshot_envelope`, `rebuild_state_from_payload`, `with_reset`; state.py:180/221/356/431/600). **Полноценный RuntimeInstance-стенд и production composition root НЕ задействованы** — как и в поставке E-01; RuntimeInstance делегирует ровно в те же публичные функции (instance.py:674/688) [FACT]. Смешения уровней нет.

---

## 5. Регрессия и доказательства

**Среда:** Python 3.12.16, pytest 9.0.2, Linux 5.10.134 x86_64. Каждый набор — отдельной командой `python -m pytest <pkg> -q` из корня репозитория (conftest-изоляция соблюдена; наборы не объединялись). Полные логи сохранены (23 набора + 5 изолированных прогонов).

### 5.1. Полный протокол после Correction 01 (baseline `523d999` + allowlist)

| Набор | Результат | Exit | Δ к baseline `523d999` (то же множество) |
|---|---|---|---|
| `exit_contracts/tests` | **445 passed** | 0 | **+36** (84 vs 48 тестов носителя; TC-3 файлы без изменений) |
| `exit_glue/tests` (Stage C+D) | 85 passed | 0 | 0 |
| `historical_engine/tests` | 553 passed | 0 | 0 |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | 159 passed, 1 skipped | 0 | 0 |
| `Samsung_V4_STAGE_H3/.../tests` | 150 passed | 0 | 0 |
| `audit_ledger/tests` | 145 passed | 0 | 0 |
| `candidate/tests` | collection error (pre-existing, §6.1) | 4 | 0 (идентичен baseline) |
| `decision_engine/tests` | 180 passed | 0 | 0 |
| `decision_stream/tests` | 62 passed | 0 | 0 |
| `execution_audit_glue/tests` | 54 passed, 3 warnings (pre-existing) | 0 | 0 |
| `risk_gate/tests` | 93 passed | 0 | 0 |
| `runtime_orchestration/tests` | 85 passed | 0 | 0 |
| `signal_interpretation/tests` | 53 passed | 0 | 0 |
| `virtual_execution/tests` | 312 passed | 0 | 0 |
| `virtual_position/tests` | 207 passed | 0 | 0 |
| `verification/h7_5_gate2_pre/tests` | 89 passed | 0 | 0 |
| `verification/h7_6_r2` | 108 passed, 9 skipped | 0 | 0 |
| `verification/h7_6_r3` | 259 passed, 11 skipped | 0 | 0 |
| `verification/h7_6_r4` | 218 passed, 5 skipped | 0 | 0 |
| `verification/h7_6_r5` | 128 passed, 7 skipped | 0 | 0 |
| `verification/h7_6_r6` | 106 passed, 2 skipped | 0 | 0 |
| `verification/h7_6_r7` | 82 passed, 1 skipped | 0 | 0 |
| `verification/h7_6_r8` | 39 passed | 0 | 0 |
| **Итого (23 набора)** | **3 612 passed + 36 skipped + 0 failed**; 1 collection error (pre-existing) | | **+36 passed, +35 skipped→36** |

Изолированные прогоны (для прямой сверки): `test_import_boundaries.py` 35 passed; `test_bar_progression.py` 84 passed; `test_state_document.py` 37 passed (byte-identical файл); `test_historical_context_provider.py` 53 passed; `test_historical_context_wiring.py` 62 passed (Stage D Correction 01 adversarial A–J зелёные).

### 5.2. Сопоставление с baseline и с отчётом Task E-01 (без смешивания множеств)

- **К baseline `523d999`** (содержимое = 9d61f17 + принятая Phase 1; для непересекающихся пакетов совпадает с состоянием 9d61f17, проверено Phase 1): все наборы, кроме `exit_contracts/tests`, — идентичные числа. Единственная дельта: `exit_contracts/tests` 409 → **445** (+36 — ровно новые тесты носителя), exit 0.
- **С отчётом Task E-01:** его таблица (14 наборов, база `3ff33265`) даёт те же per-suite числа для всех общих наборов. Внимание аудитору: итог «3 527 passed + 1 skipped» в отчёте E-01 не равен сумме его собственной таблицы (2 547) — расхождение зафиксировано здесь как наблюдение к предыдущей поставке; настоящая отчётность приводит только per-suite числа и сумму РОВНО перечисленных наборов (23 набора здесь — большее множество, чем 14 в E-01; числа НЕ смешиваются).
- Skips документированы, не скрыты: 1 × H.2 (standalone-паранойя детерминизма, pre-existing); 9+11+5+7+2+1 в verification/h7_6_r2…r7 (pre-existing gating); xfail отсутствуют. Warnings: 3 × PytestUnknownMarkWarning (`h75_impl`, pre-existing косметика).

---

## 6. Ограничения, интерпретации, блокеры (полный перечень)

1. **Pre-existing collection error `candidate/tests`:** 5 тестовых файлов импортируют `import main`, файла `main.py` в tracked-дереве нет [FACT: `git ls-tree`]; воспроизводится на нетронутом baseline `523d999`; к Correction 01 отношения не имеет (файлы `candidate/` защищены). Не исправлялся.
2. **Pre-existing skip/warnings** — §5.2; поведение идентично baseline.
3. **Уровень H.3-интеграции:** RuntimeState + публичные snapshot/restore API. RuntimeInstance-стенд и production composition root не строились (зона Stage F/G); делегирование RuntimeInstance → state.py подтверждено чтением кода, но НЕ прогоном — заявление об интеграции ограничено уровнем RuntimeState.
4. **Breaking change Stage E API** — санкционирован ТЗ §4.B; старые вызовы `advance(document, event_id=…, sequence_number=…, event_type=…)` и документы формата v1 отказываются типизированно (VersionError/InvalidError). Внутри репозитория вызовов старого API нет — `advance` носителя используется только его тестами [FACT: `rg "BarProgressionCodec.advance" exit_contracts/`]. Stage D/B/C API не изменены.
5. **Caller certification — контракт доверия, не криптография** (§3.2); семантическая подделка структурно-корректного payload объектом, минуя advance, форматом не обнаруживается (осознанное следствие ратифицированной архитектуры: integrity на envelope H.3, второй хеш запрещён; поставка E-01, ограничение №4 — сохранено).
6. **OD-3 остаётся unresolved** — входной бар, начало счёта, qualifying-определения, max_bars, time_exit, session boundaries — форматом не задаются (AST-тест нейтральности); носитель хранит только явно переданную квалифицированную прогрессию.
7. **Изменение существующих тестов носителя** (test_bar_progression.py переработан 48 → 84): часть тестов E-01 (S-17…S-24) адаптирована к новой API/схеме; тексты, закреплявшие отказ на точном повторе, заменены на идемпотентную семантику (требование §4.C ТЗ). Ни один тест вне allowlist не изменён/не удалён.
8. Stage D/B/C, historical_engine, H.2/H.3/H.5, VPM, Decision Engine, decision_stream, signal interpretation, risk gate, virtual execution, audit ledger, execution audit glue, runtime orchestration, конфигурация, стратегия, broker/network-модули — **byte-identical к baseline** [FACT: §7]. Stage F/G не начаты; Exit Block Executor не реализовывался; OD-3 не решался; commit/push/PR/merge не выполнялись.

---

## 7. SHA-256 и неизменность вне allowlist

Метод: sha256sum всех 1 059 tracked-файлов baseline (blob-содержимое HEAD `523d999`) против рабочего дерева после изменений; diff манифестов → **changed == ровно 3 файла allowlist; added == 0; deleted == 0; untracked == 0 (до добавления этого отчёта)**.

| Файл | Статус | SHA-256 (после) |
|---|---|---|
| `exit_contracts/carriers/bar_progression.py` | MODIFIED | `b955e9af2cc67d0a63c199be970d1fa9ceb0289d4b1bb0d3de58557dd6959e7e` |
| `exit_contracts/carriers/__init__.py` | MODIFIED | `38dd4aed6fbf3d711f66078686ef7cc41c081d4962a516e644140aca69181506` |
| `exit_contracts/tests/test_bar_progression.py` | MODIFIED | `17aaee3b35939e3fc618942cf83df327a99cdd9ea18a983bc51609c5370b45a8` |
| `exit_contracts/state_document.py` | UNCHANGED (byte-identical) | `59a35434972eeabfbe4d8c1203f30268f3a7704d212a6317f09a06a856acee9b` |
| `exit_contracts/tests/test_state_document.py` | UNCHANGED (byte-identical) | `4370e7651a15ff2e457c3a895b4aeff945fd28865c621aedaa2a496f13d9747c` |

Остальные 1 056 tracked-файлов — byte-identical к baseline (включая Stage D/B/C, historical_engine, H.2/H.3, все защищённые зоны). Полные манифесты и логи прилагаются к поставке в `HE_P16_STAGE_E_CORRECTION_01_EVIDENCE/`: `BASELINE_SHA256_MANIFEST_523d999.txt`, `POST_CHANGE_SHA256_MANIFEST.txt`, `MANIFEST_DIFF.txt`, `ARCHIVE_VS_WORKTREE.txt` (побайтовое сравнение всех 37 записей ZIP с рабочим деревом — ALL MATCH), `REGRESSION_LOGS/` (полные логи pytest), `EVIDENCE_README.txt` (методика). Собственный SHA этого отчёта фиксируется в сопроводительном ответе (само-хеш недостижим).

---

## 8. STOP GATE

Phase 2 завершена. После поставки: Stage F/G НЕ начинались; Exit Block Executor не реализовывался; OD-3 не решался; торговая семантика не менялась; Historical Engine не менялся; production composition roots не подключались; broker/live execution не добавлялись; принятая Stage D не менялась. **Останавливаюсь и жду независимого аудита владельца.**
