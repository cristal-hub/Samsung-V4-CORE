# SAMSUNG V4 — H7.4 / H7.5 PHASE 1
# EXECUTION_LAYER_CONTRACT — контракт будущего слоя EXECUTION для H7.4

**Дата:** 2026-12-07. ARCHITECTURE ONLY. **База:** `f706678f…` (main; код
поведенчески идентичен 546c326).
**Статус:** РАТИФИЦИРОВАНО владельцем (OWNER_DECISION_MATRIX.md §2,
OWNER_RATIFICATION_RECORD.md; ссылки EI-n). Включение EXECUTION — только
будущая поэтапная активация после отдельного ТЗ (EI-PRE-3) и acceptance gate:
EI-ACT = A НЕ является разрешением активировать EXECUTION сейчас.
Никакое «включение EXECUTION одной строкой» невозможно: фактическая
поверхность касания — 15 точек в 6 файлах ядра H7.4 (перечислены ниже).

---

## 1. Предусловие приёмки — уже выполнено H7.5 ([ФАКТ])

Требование DOWNSTREAM_INTEGRATION §4 п.2 (`…/SAMSUNG_V4_STAGE_H7_4/DOWNSTREAM_INTEGRATION.md:147-151`):
«слой-журнал H.7.5 становится ЧЕТВЁРТЫМ+1 источником — при условии per-record
identity-хеша (record_sha256) и digest()/digest_for()». H7.5 выполняет его
заранее и документирует (`virtual_execution/journal.py:17-19`; ARCHITECTURE_H7_5
§8.3 `…/SAMSUNG_V4_STAGE_H7_5/ARCHITECTURE_H7_5.md`, раздел «Публичный API
журнала (удовлетворяет будущему требованию H.7.4)»):

| Требование H7.4 | Реализация H7.5 | Место |
|---|---|---|
| per-record record_sha256 | 6-полевая композиция, `record_sha256_of(base)` | `virtual_execution/journal.py:92-100`; `identity.py:142-144` |
| `digest()` | canonical_sha256 списка identity-форм | `virtual_execution/journal.py:144-148` |
| `digest_for(rid)` | то же по записям экземпляра | `virtual_execution/journal.py:150-154` |
| протокол JournalDigestSource | all_records/journal_for/count/count_for/last_record/verify_record/verify_digest/verify_continuity/rebuild_payload | `virtual_execution/journal.py:110-196` |

Следовательно digest-only резервный путь (OD-10-прецедент для H.6) для EXECUTION
**не требуется**: записи несут per-record identity и подлежат полному
verbatim-ингесту.

## 2. Точки расширения H7.4 (полный реестр)

Легенда «Решение владельца» → ID в OWNER_DECISION_MATRIX.md.

### 2.1 Словари (`audit_ledger/dictionaries.py`)

| Компонент | Текущее поведение | Требуемое расширение | Риск | Решение владельца |
|---|---|---|---|---|
| `SOURCE_LAYERS` (L53-58) | РОВНО {DECISION_STREAM, SIGNAL, RISK, POSITION}; EXECUTION — «резерв H.7.5, v1 fail-closed — AL-TF-19» | добавить `LAYER_EXECUTION` 5-м элементом | расширение закрытого словаря (N-20); меняет состав `is_source_layer()` | **EI-1** |
| `V1_ENABLED_LAYERS` (L163-169) | РОВНО 5 слоёв без EXECUTION; `AuditOperationPolicy.__post_init__` ЖЁСТКО требует `set(layers) == set(V1_ENABLED_LAYERS)` (`model.py:320-324`) | новая v2-политика, включающая EXECUTION; ЛИБО v2-константа `V2_ENABLED_LAYERS` рядом | **это НЕ правка одной строки**: конструктор политики отвергнет любой набор вне константы; нужна ратификация новой версии конфигурации (audit_policy_version) | **EI-2** |
| `LAYER_RECORD_KINDS[LAYER_EXECUTION]` (L214) | пустой кортеж `()` | заполнить РОВНО 11 kind из `EXECUTION_RECORD_KINDS` (`virtual_execution/dictionaries.py:44-56`) дословно | расхождение kind-наборов между H7.4 и H7.5 → AuditInputError на легальных записях; копирование с переименованием запрещено | **EI-3** |
| `LAYER_STRUCTURAL_PROFILE` (L309-314) | записи ТОЛЬКО для 4 слоёв; для EXECUTION — `KeyError` в `validate_layer_record` (`model.py:447`) | добавить `LAYER_EXECUTION: STRUCTURAL_PROFILE_SIX_FIELD` (обоснование — IDENTITY_AND_DIGEST_COMPATIBILITY §3: состав записи EJ == `SIX_FIELD_REQUIRED_FIELDS`) | неправильный профиль → ложные AuditInputError на валидных записях | **EI-4** |
| `LAYER_SOURCE_COMPOSITION` (L327-332) | записи только для 4 слоёв | `LAYER_EXECUTION: SOURCE_SIX_FIELD` (композиция EJ совпадает дословно — identity.py:69-76) | неверная композиция → MISMATCH-инциденты на корректных записях | **EI-5** |
| `LAYER_DIGEST_COMPOSITION` (L344-349) | записи только для 4 слоёв | `LAYER_EXECUTION: DIGEST_POSITION_SIX_FIELD` (EJ digest — явная 6-полевая форма без record_sha256 — journal.py:144-148) | неверная композиция → ложные MISMATCH_DIGEST | **EI-6** |
| `ANCHOR_EXTRACTION` (L249-296) | 27 per-(layer,kind) записей; для EXECUTION — нет; `extract_anchors` сделает KeyError (`model.py:513`) | 11 новых ключей `(EXECUTION, kind)`; извлекаемые якоря — только payload-ключи ВЕРХНЕГО уровня (ограничение текущего API `extract_anchors` — `model.py:504-536`); детальный разбор — EXECUTION_RECORD_MAPPING §3-4 | большинство kind не несят якоря на верхнем уровне payload → честный None (инвариант None ≠ 0, `model.py:509-511`); вложенные якоря (order_sha256 в payload.order) требуют НОВОЙ семантики извлечения — отдельное расширение API | **EI-7** (таблица) + **EI-8** (вложенные пути, опционально) |

### 2.2 Модель (`audit_ledger/model.py`)

| Компонент | Текущее поведение | Требуемое расширение | Риск | Решение владельца |
|---|---|---|---|---|
| `AuditRecord.__post_init__` — ветка EXECUTION (L614-618) | `layer == EXECUTION` → безусловный fail-closed «слой зарезервирован H.7.5; в v1 AuditRecord слоя EXECUTION не конструируется» | убрать/заменить ветку: EXECUTION-записи требуют hex64 `record_sha256` как остальные слои (ветка уйдёт в общий `elif not is_hex64(...)` L619-622) | изменение fail-closed конструктора DC-9; затрагивает защищённый путь валидации | **EI-9** |
| `validate_layer_record` (L431-468) | структурная валидация по профилю слоя | работает без изменений ПОСЛЕ EI-4 (проверки source/event_time общие для SIX_FIELD, `model.py:456-467`) | нет | не требуется (следствие EI-4) |
| `recompute_source_record_sha256` (L471-501) | композиция по `LAYER_SOURCE_COMPOSITION[layer]` | работает без изменений ПОСЛЕ EI-5 | нет | не требуется (следствие EI-5) |
| `extract_anchors` (L504-536) | плоские payload-ключи, честный None, валидация типов | работает без изменений ПОСЛЕ EI-7 (stream_epoch EJ — int ✓, decision_sha256 — hex64 ✓) | нет для плоских якорей; вложенные пути — EI-8 | следствие EI-7/EI-8 |
| `AuditOperationPolicy` v1-гейт (L320-324) | отвергает любой enabled_layers ≠ V1 | новая версия политики (см. EI-2); frozen-контракт и `audit_config_sha256` остаются | смена конфигурации при непустом журнале запрещена (OD-14, `ledger.py:188-207`) — активация EXECUTION в существующей chain невозможна, требуется НОВАЯ chain | **EI-10** |

### 2.3 Ledger (`audit_ledger/ledger.py`)

| Компонент | Текущее поведение | Требуемое расширение | Риск | Решение владельца |
|---|---|---|---|---|
| `_validate_observe_layer` (L343-365) | `layer == EXECUTION` → AuditInputError «резерв H.7.5 — в v1 fail-closed (DOWNSTREAM_INTEGRATION §4; AL-TF-19)» | убрать запрет; оставить общую проверку disabled-слоя (L361-364) | снятие fail-closed барьера; включение контролируется политикой EI-2/EI-10 | **EI-11** |
| `observe()`/`observe_many()` (L385-427) | канал записи chain; «порядок — T-1 glue» (L387) | без изменений кода; новое значение layer | поведение подтверждается тестами интеграции | не требуется |
| дедупликация (L456-461) | ключ `(layer, record_sha256)`; повтор → no-op с возвратом существующей записи | без изменений кода; новый слой добавляет новые ключи, коллизий нет (record_sha256 EJ вычисляется по композиции EJ) | нет | не требуется |
| `reconcile()` (L563-683) | атрибуция источника → доингест → count → digest | без изменений кода ПОСЛЕ EI-12 (атрибуция по имени класса) | нет | не требуется |
| `audit_summary()` (L910-945) | счётчики по layer/kind/rid из chain | без изменений кода; EXECUTION появится в `by_layer`/`by_record_kind` автоматически | нет | не требуется |

### 2.4 Журнал Ledger'а и атрибуция (`audit_ledger/journal.py`, `audit_ledger/reconcile.py`)

| Компонент | Текущее поведение | Требуемое расширение | Риск | Решение владельца |
|---|---|---|---|---|
| `AuditJournal.append` — kind-гейт (journal.py:95-103) | kind проверяется против ОБЪЕДИНЁННОГО набора kind всех слоёв (`LAYER_RECORD_KINDS`) | объединённый набор автоматически расширится после EI-3 | нет (расширение union — следствие EI-3); но факт фиксируется: union растёт на 11 значений | следствие EI-3 |
| `REAL_JOURNAL_CLASS_NAMES` (reconcile.py:47-52) | РОВНО 4 имени реальных журналов; «расширение реестра (новый слой) — отдельное решение владельца (N-20)» | добавить `"ExecutionJournal": LAYER_EXECUTION` | без записи reconcile(EXECUTION-журнал) неатрибутируем → AuditInputError (`reconcile.py:156-162`); структурная классификация по записям (L163-177) тоже НЕ сработает для части kind (reset_cancelled/recovery_ack не имеют уникального профиля) | **EI-12** |
| структурная классификация `_classify_record` (reconcile.py:94-117) | fallback для источников вне реестра имён | НЕ предлагается для EXECUTION: ряд kind (recovery_ack, execution_evaluation_error) имеет four-field-подобный вид без source/event_time и неоднозначен | ложная атрибуция (AL-TF-04) | явный отказ: атрибуция ТОЛЬКО по имени класса (EI-12) |

### 2.5 Публичная поверхность API

| Компонент | Текущее поведение | Требуемое расширение | Риск | Решение владельца |
|---|---|---|---|---|
| `audit_ledger.__all__` (__init__.py:152-220) | константы/функции v1 | без изменений: новые значения — внутри существующих констант (AUDIT_LAYERS и т.д.), новых имён экспорта не требуется | нет | не требуется |
| публичные классы/методы Ledger | observe/observe_many/reconcile/audit_summary/verify_chain/checkpoint/recover | без изменений сигнатур | изменение сигнатур = нарушение ограничения ТЗ | запрещено |
| публичный API H7.5 | virtual_execution/__init__.py:122-156 | БЕЗ ИЗМЕНЕНИЙ: Ledger потребляет только существующие `ExecutionJournal`-методы и `all_records()` записи | нет | запрещено менять |

## 3. Последовательность активации (эскиз после ратификации)

1. EI-1/EI-3/EI-4/EI-5/EI-6/EI-7/EI-12 — значения словарей/реестров (данные, не
   логика); EI-9/EI-11 — снятие двух fail-closed веток; EI-2/EI-10 — новая
   версия политики (`audit_policy_version` v2, enabled_layers с EXECUTION).
2. Активация ТОЛЬКО на новой chain: смена конфигурации при непустом журнале
   запрещена (`ledger.py:188-207`, OD-14); существующие chain продолжают жить
   со старой политикой (ELI-совместимость verify_chain по бит-в-бит
   run_identity — `ledger.py:262-269` — не затрагивается).
3. Glue начинает доставлять verbatim-записи EJ в T-1-порядке
   (T1_ORDERING_ANALYSIS.md) и периодически вызывает `reconcile(ej)`.

## 4. Доказательство: расширение НЕ меняет identity и digest принятых слоёв

Инвариант формулируется для каждой точки касания:

1. **Все расширения — ДОБАВЛЕНИЯ новых ключей в per-layer отображения,
   индексированные именем слоя** (`LAYER_RECORD_KINDS`,
   `LAYER_STRUCTURAL_PROFILE`, `LAYER_SOURCE_COMPOSITION`,
   `LAYER_DIGEST_COMPOSITION`, `ANCHOR_EXTRACTION`, `REAL_JOURNAL_CLASS_NAMES`).
   Существующие ключи `DECISION_STREAM/SIGNAL/RISK/POSITION` не удаляются и не
   переозначиваются → поведение `validate_layer_record`,
   `recompute_source_record_sha256`, `record_identity_for_digest`,
   `expected_layer_digest`, `infer_source_layer` для принятых слоёв
   побитово неизменно.
2. **Канонические формулы не затрагиваются:** P-ID/`compute_audit_sha256`
   (`model.py:60-83`), композиции источников (`model.py:471-501`), digest
   источников (`reconcile.py:55-91`), genesis (`ledger.py:145-154`),
   `ledger_operation_id` (`dictionaries.py:419-431`) не содержат ветвлений по
   новому слою и не получают новых ветвей.
3. **Дедуп-ключ** `(layer, record_sha256)` (`ledger.py:456-461`): новый слой
   добавляет ключи с новым первым компонентом; пересечение с ключами принятых
   слоёв пусто по построению. Дедуп-семантика повторов (no-op, возврат
   существующей AuditRecord) не меняется.
4. **Union kind-наборов** `AuditJournal.append` (`journal.py:95-103`) —
   надмножество: прежние kind остаются в наборе; валидация прежних записей не
   меняется. (Union расширяется ТОЛЬКО после EI-3 — до этого ингест
   EXECUTION-kind невозможен.)
5. **audit_sha256 записей chain принятых слоёв** не пересчитывается задним
   числом: extend-only chain (append-only, `journal.py:12-14` AuditJournal);
   `verify_chain` (`ledger.py:962-1040`) проверяет те же 5 свойств независимо
   от числа слоёв.
6. **H7.5 не меняется вовсе:** EJ уже несёт все контрактные поля; композиции
   H7.5 (`identity.py:36-76`) не импортируют и не знают H7.4 (ED-19,
   `virtual_execution/__init__.py:25-26`).

Вывод: ни один identity/digest-контракт принятых слоёв (H7.0/H7.1/H7.2.5/
H7.3.1) не затрагивается; PD-19 («каждый слой владеет собственными хешами»)
сохраняется — Ledger по-прежнему только ПЕРЕСЧИТЫВАЕТ доставленный
record_sha256 по композиции источника и не становится владельцем внутренних
хешей H7.5 (order/fill/price/transition sha остаются зоной H7.5).

## 5. Явно НЕ входит в контракт

- Включение EXECUTION в H7.4 v1 (EI-2/EI-10 — только новая версия политики на
  новой chain; решение владельца).
- Активация H7.4 EXECUTION recording в glue (поверх ратифицированного контракта).
- Работающий адаптер/интеграционный код (настоящая фаза — только архитектура).
- Долговременное хранение (H7.6 — отдельная будущая стадия; DOWNSTREAM §5).
- Изменение API/сигнатур любого из двух пакетов (запрещено ТЗ §2 п.12).
