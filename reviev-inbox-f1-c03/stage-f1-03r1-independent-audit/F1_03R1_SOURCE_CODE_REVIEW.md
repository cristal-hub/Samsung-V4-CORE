# F1_03R1_SOURCE_CODE_REVIEW.md
# STAGE F1 — CORRECTION 03R1 — ИСХОДНЫЙ КОД-РЕВЬЮ (независимый аудит)

Объект: `reviev-inbox-f1-c03/historical_engine/carrier_integration.py`
(SHA256 `04e378d9…e845`). База сравнения: активный корень
`historical_engine/carrier_integration.py` @HEAD `0bba1d59`
(SHA256 `034fb54a…9df8`, состояние Correction 02) и Correction 03
(`SAMSUNG_V4_CORE_STAGE_F1_CORRECTION_03_TRUSTED_PARITY/historical_engine/carrier_integration.py`).
Все ссылки на строки — review-копия 03R1, если не указано иное.

---

## 1. Главный предмет аудита: `_verify_runtime_witness` (строки 1167–1296)

### 1.1 Пять полей last_event — ПОДТВЕРЖДЕНО

Единый цикл (строки 1246–1262) сравнивает ВСЕ ПЯТЬ журнальных полей
для ЛЮБОГО наблюдаемого события (BAR и non-BAR):

```python
for field, event_value in (
        ("event_id", event.event_id),
        ("event_type", event.event_type.value),
        ("event_time", event.event_time),
        ("sequence_number", event.sequence_number),
        ("source", event.source)):
    witness_value = last_event.get(field)
    if witness_value != event_value:
        raise _fail("PARITY_RUNTIME_WITNESS_MISMATCH", ...)
```

Каждое расхождение — typed refusal с именем поля и обоими значениями.
Дополнительно `events_processed == event.sequence_number`
(строки 1263–1270) — witness «свежий» и принадлежит именно этому
событию.

### 1.2 Связка с реальным H.3 — ПОДТВЕРЖДЕНО

* Источник witness: `self._instance.state_payload()`
  (instance.py:790–794) → `deep_freeze(self._state.payload())` —
  read-only замороженная копия ЖИВОГО committed-состояния привязанного
  экземпляра; caller-supplied состояние не принимается.
* Формирование last_event: `RuntimeState.with_committed_event`
  (state.py:200–206) создаёт РОВНО пять полей
  (`event_id`, `event_type` = `event.event_type.value`,
  `event_time`, `sequence_number`, `source`) — witness сравнивает
  с теми же пятью.
* Типы и представления (проверено чтением events.py/state.py):
  - `event_type`: `RuntimeEventType(str, enum.Enum)`;
    `event.event_type.value` — строка; в last_event хранится `.value`
    (строка) → сравнение str↔str, канонично;
  - `event_time`: строка ISO-UTC (events.py:200; валидация
    `require_iso_utc`) → str↔str;
  - `event_id`, `source`: непустые строки <=128 (events.py:282–292) →
    str↔str;
  - `sequence_number`: int >= 1, bool запрещён (events.py:282–287) →
    int↔int;
  - `jsonable_copy` (H.2 validators/immutability.py:177–193) пропускает
    скаляры без преобразований — сравнение не искажается.
* Преобразований/нормализации/округления в witness НЕТ; никаких
  default/fallback: отсутствующее поле даёт `last_event.get(field) is None`
  ≠ не-None значению события → отказ (RuntimeEvent не допускает None в
  этих полях — путь «None == None» недостижим через штатный API).

### 1.3 Поведение при отсутствующих/повреждённых данных — ПОДТВЕРЖДЕНО (fail-closed)

| Случай | Строки | Поведение |
|---|---|---|
| `state_payload() is None` | 1221–1227 | refusal `PARITY_RUNTIME_WITNESS_MISMATCH` («не имеет committed-состояния») |
| `last_event` отсутствует / None | 1228–1234 | refusal («committed-состояние без last_event») |
| `last_event` не Mapping | 1229 | refusal (isinstance-гвард) |
| Отсутствует одно поле | 1252 | `get()` → None ≠ значение → refusal с именем поля (независимо проверено D03) |
| Неверный тип поля | — | `!=` на несовпадающих типах → refusal (D04) |
| Неверный sequence / курсор | 1263–1270 | refusal по `events_processed` (D07b) |
| BAR: `last_bar` отсутствует | 1273–1280 | refusal («BAR_CLOSED не коммитился») |
| BAR: payload не Mapping | 1282–1287 | `event_bar=None` → поля ≠ → refusal |

Независимые кейсы D01–D06 (включая fault-injection реального
RuntimeState через dataclasses.replace) — все отказали typed refusal.

### 1.4 Порядок проверки относительно коммита — ПОДТВЕРЖДЕНО

* BAR-ветка (строки 1096–1120): сертификация (1099) → witness
  (1108) → parity-наблюдение (1116) → advance носителя (1119) →
  атомарный commit `with_committed_event` (1142–1150) →
  integrity_check (1151) → транзакционная подмена внутренних ссылок
  через object.__setattr__ (1156–1162). Witness выполняется ДО любого
  изменения состояния контура.
* Non-BAR-ветка (1121–1127): witness (1127) до того же коммита.
* При отказе witness'а наблюдение не строится, коммит не выполняется,
  `_state`/`_document`/`_certificates`/`_parity` не изменяются
  (подтверждено побитово во всех негативах).
* Сертификат в BAR-ветке создаётся до witness'а, но хранится в
  локальной переменной; при отказе witness'а не попадает в ленту
  (запись ленты — только после коммита, строки 1158–1162).

### 1.5 BAR-проверка не ослаблена — ПОДТВЕРЖДЕНО

* Пять OHLCV-проверок `last_bar` ↔ `payload["bar"]` (строки 1271–1296):
  точное `!=`, RAW-значения, без допусков/нормализации; `_PARITY_FIELDS`
  (строка 316) = `("open","high","low","close","volume")`.
* Порядок усилен, не ослаблен: 5-полевая связка last_event выполняется
  ДО last_bar-проверки (строго надстройка).
* Сертификация (`certify_accepted_bar_closed`) и parity-наблюдение
  (`_accepted_bar_parity`) без изменений относительно 03/03R.
* Альтернативных источников исполнения нет: в H.3 не существует
  MARK_PRICE/другого типа бара — `RuntimeEventType` содержит только
  MARKET_DATA_UPDATE/BAR_CLOSED/SESSION_STARTED/SESSION_ENDED/
  RESET_REQUESTED (events.py:72–81); `observe_accepted` — единственная
  точка наблюдения, альтернативного пути в коде нет.

### 1.6 Защита от подмены объекта/полей — ПОДТВЕРЖДЕНО (в рамках модели)

* `_CARRIER_PROTECTED_ATTRS` (строки 791–795): `_instance`, `_state`,
  `_document`, `_certificates`, `_parity` и др. — обычное присваивание
  отказывает (`__setattr__`, строки 827–835); внутренние записи — только
  object.__setattr__ в контролируемых точках. Проверено F06.
* Слой 3 (object.__setattr__ извне) — задокументированная честная
  граница (не заявляется как защита), обнаруживается на корреляции
  проверками подлинности/соответствия (заголовок модуля, строки 784–790).

## 2. Отличия review-копии от активной реализации (03R1 vs C02-корень)

Diff 1167 строк: активный корень — состояние Correction 02 (witness
отсутствует вовсе; нет hashlib/json, токена доверия, provenance,
restore_trusted_parity, авторитетного журнала). Correction 03 → 03R →
03R1 живут только в review-поставке. Перепутывания копий нет:
* root == C02 baseline `034fb54a…` == blob HEAD (проверено git show);
* review == `04e378d9…` == заявленный SHA поставки.

## 3. Дефект 03R → исправление 03R1 (независимая верификация)

* В Correction 03 (SAMSUNG_V4_CORE_STAGE_F1_CORRECTION_03_TRUSTED_PARITY)
  `_verify_runtime_witness` отсутствует — witness появился в 03R.
* Утверждаемый дефект 03R (проверка только event_id+sequence_number)
  соответствует заголовку нового теста поставки (строки 1–20) и
  docstring'у 03R1 («Correction 03R проверяла только
  event_id+sequence_number», строки 1235–1245). Артефакт 03R-версии
  функции в репозитории не сохранён (03R-ZIP недоступен) — дефект
  верифицирован по документации поставки + докстрингу; само
  ИСПРАВЛЕНИЕ верифицировано независимо по коду и 41 атаке.

## 4. Прочие замечания по коду

* Причина-словарь не расширялся (36 кодов; строки 254–284) — контракт
  стабилен; тест поставки утверждает длину 36.
* Отказ продуцирует точную причину (имя поля, оба значения) —
  диагностируемость сохранена.
* Производительность: 5 скалярных сравнений + 1 сравнение курсора —
  O(1) без аллокаций (заявление поставки подтверждено чтением кода).

## 5. Вывод раздела

Исходный код реализует заявленное исправление полностью и корректно;
fail-closed и транзакционность соблюдены; BAR-контур не ослаблен.
Найденные замечания — см. F1_03R1_FINDINGS_AND_RISKS.md
(AUD-IND-01 MEDIUM — вне scope witness'а, AUD-IND-02 LOW — docstring).
