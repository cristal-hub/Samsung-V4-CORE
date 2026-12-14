# HE-P16 STAGE F1 — CORRECTION 03R — IMPLEMENTATION REPORT
## Trusted Payload Parity — Remediation of Correction 03 (runtime witness, authoritative journal, identity, zero-compare)

Дата: 2026-12-14. Статус: поставка Correction 03R для ручной проверки
владельцем. ZIP распаковывается непосредственно в корень репозитория
(без wrapper-папки). Commit/push/PR не выполнялись (не имею права);
репозиторий оставлен на HEAD
`0ccbfe98859cfc7f4a2941e2ca37f8cb779affff` без изменений истории.

---

## 1. Исходная точка и подтверждённый базис

| Параметр | Значение |
| --- | --- |
| Репозиторий | cristal-hub/Samsung-V4-CORE, ветка main |
| Ожидаемый HEAD | `0ccbfe98859cfc7f4a2941e2ca37f8cb779affff` |
| Фактический HEAD после fetch | `0ccbfe9…` — СОВПАДАЕТ |
| Состав коммита 0ccbfe9 | ТОЛЬКО добавление `HE_P16_STAGE_F1_CORRECTION_04_DISCREPANCY_STOP_REPORT.md` в review-inbox (рабочие файлы не затронуты) |
| Рабочее дерево до работ | чистое: 0 modified, 0 untracked (остатки прошлых сессий владельцем убраны) |
| Рабочий `carrier_integration.py` | Correction 02 (1168 строк, sha256 `034fb54a…`, 0 маркеров C03) — подтверждено побитово |
| Поставка C03 в review-inbox | 12/12 OK по `HE_P16_STAGE_F1_CORRECTION_03_SHA256_MANIFEST.txt` |
| Protected SHA baseline | 26/26 PASS до начала работ |
| Python | 3.12.16 (CPython, Clang 23.1.3). Python 3.11 в песочнице ОТСУТСТВУЕТ — тесты выполнены на 3.12.16; 3.11-only синтаксис не используется |
| Материалы | `HE_P16_STAGE_F1_CORRECTION_03_DISCREPANCY_STOP_REPORT.md` в review-inbox ОТСУТСТВУЕТ (задание: «если присутствует»; зафиксировано, на анализ не влияет) |

Примечание об окружающей среде тестирования: копия поставки C03,
применённая на изолированной форензик-копии репозитория (без `.git`),
даёт 1 отказ `test_hep12_s2_filesystem_safety` — ТЕСТ требует наличия
`.git` в инвентаре корня; это артефакт копии, не дефект C03 (на чистом
дереве 15/15 passed).

## 2. Что было обнаружено (форензика PHASE B)

Воспроизведением координированных PoC независимого аудита на рабочем
C02-дереве подтверждены ВСЕ ВОСЕМЬ обходов (BYPASS, VERIFIED
достигается штатными средствами Python):

| ID | Суть | Статус на C03 (воспроизведено) |
| --- | --- | --- |
| B-1 | поддельное наблюдение публичным конструктором | закрыт (PARITY_TRUST_TOKEN_INVALID / TypeError) |
| B-2 | мутация слотов / `object.__setattr__` | закрыт детекцией (охрана `__setattr__` + пересчёт дайджеста → `PARITY_INTEGRITY_MISMATCH`); сама запись через `object.__setattr__` технически проходит молча |
| B-3 | мутация элемента живого журнала | закрыт (охрана + дайджест) |
| B-4 | подмена журнала: `carrier._parity = (…)`; внешний `parity_records` не сверяется с авторитетным журналом | **ОСТАТОЧНЫЙ** |
| B-5 | прямой `observe_accepted` с событием той же trace-identity и другим payload + реальный outcome → подделка в журнале контура; runtime `last_bar` показывает расхождение, корреляция не сверяет | **ОСТАТОЧНЫЙ (главный)** |
| B-6 | genuine-лента другого прогона (та же identity-строки) → VERIFIED | **частично остаточный** |
| B-7 | сертификаты чужого контура → VERIFIED | закрыт для РАЗНЫХ identity-строк (provenance 2c/2d); прямой проверки сертификат↔контур не было |
| B-8 | пустой DELIVERED-отчёт + пустые ленты → VERIFIED, `parity_fields_compared=0` | **ОСТАТОЧНЫЙ** |

Дополнительно собственным анализом обнаружены поверхности, не
закрытые C03: (а) `object.__new__(AcceptedBarParity)` в ленте ронял
корреляцию «сырым» `AttributeError` из `__repr__`/property (вне
закрытого словаря причин); (б) фабрика `_accepted_bar_parity` не
типопроверяла аргументы (рекомендация аудита T2.5/Q5); (в)
certification-слоя недостаточно для не-барных событий — подмена
не-барного observe (чужой outcome того же sequence_number) не
детектировалась в момент наблюдения.

## 3. Что изменено

Все изменения — ТОЛЬКО в собственной поверхности Stage F1
(`historical_engine/carrier_integration.py`, F1-тесты, документация).
Защищённые файлы не тронуты: 26/26 byte-identical до и после
(см. `HE_P16_STAGE_F1_CORRECTION_03R_PROTECTED_SHA_AUDIT.txt`).

### 3.1 RUNTIME WITNESS (закрытие B-5 — главный дефект)

Новый приватный метод `BarProgressionCarrierRuntime._verify_runtime_witness`:

* `observe_accepted` для BAR_CLOSED: ПОСЛЕ успешной сертификации и ДО
  снятия наблюдения committed-состояние ПРИВЯЗАННОГО экземпляра
  (публичный `state_payload()`) обязано доказать:
  1. состояние существует (`last_event` присутствует);
  2. последний коммит экземпляра — ИМЕННО наблюдаемое событие:
     `last_event.event_id == event.event_id` И
     `last_event.sequence_number == event.sequence_number` И
     `events_processed == event.sequence_number`;
  3. `last_bar` committed-состояния == `payload["bar"]` по ВСЕМ ПЯТИ
     OHLCV-полям.
  Любое нарушение — typed refusal `PARITY_RUNTIME_WITNESS_MISMATCH`
  с точной причиной (поле + оба значения); наблюдение НЕ строится,
  состояние контура побитово не изменяется.
* Для НЕ-барных событий witness обязателен в объёме (1)–(2) (bind
  курсора/last_event), (3) не применяется — закрывает подмену
  не-барного observe (находка self-review).
* Корреляция: при непустом живом журнале ПОСЛЕДНЕЕ наблюдение ленты
  сверяется с `last_bar` НОСИТЕЛЯ и с `last_bar` ЖИВОГО экземпляра
  (два независимых свидетельства) —
  `CORRELATION_LAST_BAR_WITNESS_MISMATCH`.

Доказуемая цепочка: `Runtime processed event A → committed witness A →
certified observation A`; цепочка `processed A → caller-supplied B →
certified observation B` отказывается даже при побитово совпадающей
trace-identity. Честная граница зафиксирована в докстринге и в
`…_TRUST_MODEL.md`: witness доказывает равенство payload последнего
фактического коммита и наблюдаемого события (свежесть — по
last_event); это детерминированная архитектурная связка внутри
процесса, НЕ криптографическое доказательство, НЕ защита от слоя 3.

### 3.2 АВТОРИТЕТНЫЙ ЖУРНАЛ (закрытие B-4)

* Единственный источник истины parity-журнала объявлен явно: живая
  лента контура (`carrier.parity_log`).
* Охрана `__setattr__` контура: обычное присваивание ЛЮБОГО из 11
  защищённых полей (`_parity`, `_certificates`, `_state`, `_document`,
  `_instance`, `_runtime_instance_id`, `_execution_run_id`,
  `_instrument_id`, `_stream_epoch`, `_anchor`, `_block_instance_id`)
  отказывает (AttributeError). Внутренние записи — только
  `object.__setattr__` в контролируемых точках (сборка,
  транзакционный коммит, строгий restore).
* Соответствие лент: явно переданный `parity_records` обязан
  СООТВЕТСТВОВАТЬ живому журналу хвостом — последние
  `len(parity_log)` позиций совпадают позиционно по identity объекта
  (`is`) ИЛИ бит-в-бит по `as_dict()` (содержимо+дайджест) — иначе
  `CORRELATION_PARITY_JOURNAL_MISMATCH`. Внешняя последовательность
  не может стать источником данных вместо реального журнала.
* Честные границы: обход слоя 3 (`object.__setattr__`) технически
  возможен — обнаруживается проверками подлинности/соответствия;
  подмена живого журнала содержимо-идентичной лентой (genuine-объекты
  того же контура в правильном порядке) семантически эквивалентна
  истине и не «отлавливается» — задокументировано (это не обход:
  содержимое идентично).

### 3.3 IDENTITY СЕРТИФИКАТОВ (закрытие B-7)

Каждый сертификат переданной ленты сверяется со всеми ЧЕТЫРЬМЯ
identity-полями контура (`runtime_instance_id`, `execution_run_id`,
`instrument_id`, `stream_epoch`) по КАЖДОЙ позиции ДО остальных сверок
— расхождение: `CORRELATION_CERTIFICATE_CARRIER_MISMATCH`. Чужой
genuine-сертификат отвергается даже при побитово совпадающих
event_id (детерминированная схема event_id не является доказательством
происхождения).

### 3.4 НОЛЬ СРАВНЕНИЙ (закрытие B-8)

Пустой сравниваемый объём (нет BAR_CLOSED-записей данного инструмента,
в т.ч. пустой отчёт и отчёт только с не-барными записями) — typed
refusal `CORRELATION_NO_PARITY_COMPARISON`. VERIFIED при нуле
фактических сравнений невозможен. Выбран typed refusal (предпочтение
задания); вариант NOT_APPLICABLE не использован. Существующих тестов,
утверждающих VERIFIED при нуле сравнений, в дереве не было (PoC был
скриптом аудита) — переработка не потребовалась.

### 3.5 HARDENING (находки self-review/red-team)

* Фабрика `_accepted_bar_parity` типопроверяет аргументы:
  `SINK_EVENT_NOT_RUNTIME_EVENT` / `SINK_OUTCOME_SHAPE_INVALID`
  (закрытие рекомендации T2.5/Q5; повышение стоимости обхода).
* Defensive-валидация payload выделена в
  `_validated_parity_bar_values` (семантика `PARITY_PAYLOAD_INVALID`
  без изменений; defensive-тесты C02 адаптированы документированно).
* Чтения шага привязки и маркера/дайджеста в корреляции
  getattr-устойчивы: `object.__new__`-объекты и подклассы получают
  typed refusal (`CORRELATION_PARITY_COVERAGE_MISMATCH` /
  `PARITY_OBSERVATION_UNTRUSTED`), а не случайный AttributeError.
* Точная проверка типа (`type(observation) is AcceptedBarParity`)
  закрывает подмену свойств подклассом (наследование).
* Сообщения отказа не используют `repr` объекта (может быть
  несобираемым для обходных объектов).

### 3.6 Новый закрытый набор reason codes (31 → 36)

`PARITY_RUNTIME_WITNESS_MISMATCH`,
`CORRELATION_LAST_BAR_WITNESS_MISMATCH`,
`CORRELATION_CERTIFICATE_CARRIER_MISMATCH`,
`CORRELATION_PARITY_JOURNAL_MISMATCH`,
`CORRELATION_NO_PARITY_COMPARISON`. Прежние 31 код без изменений.

## 4. Архитектура до/после

```
ДО (Correction 03):                      ПОСЛЕ (Correction 03R):
observe_accepted                         observe_accepted
  ├─ типовые гварды                         ├─ типовые гварды
  ├─ identity/epoch/cursor                  ├─ identity/epoch/cursor
  ├─ certification (trace-bind)             ├─ certification (trace-bind)
  └─ observation = f(event, outcome)        ├─ RUNTIME WITNESS (state_payload:
     └─ в ленту контура                            last_event/событие + cursor
                                                    + last_bar == payload)
                                               ├─ observation = f(event, outcome)
                                               └─ в ленту контура
correlate_delivery_report                correlate_delivery_report
  ├─ отчёт/counts/run/epoch                ├─ отчёт/counts/run/epoch
  ├─ длина лент                            ├─ НОЛЬ СРАВНЕНИЙ → refusal (НОВОЕ)
  ├─ по позиции: тип+id-привязка           ├─ identity КАЖДОГО сертификата
  ├─ 03: токен+дайджест+provenance         │   против контура (НОВОЕ)
  └─ OHLCV record==observation             ├─ длина лент
                                           ├─ по позиции: тип+id-привязка
                                           ├─ 03: токен+дайджест+provenance
                                           │      (+точный тип, getattr-hardened)
                                           ├─ OHLCV record==observation
                                           ├─ ХВОСТ == живой журнал (НОВОЕ)
                                           ├─ WITNESS последнего бара:
                                           │   носитель + живой экземпляр (НОВОЕ)
                                           └─ progression
```

## 5. Сохранённые решения владельца

* **OD-F1-C01-01, вариант A** — не пересматривался: crash-window
  допустим; strict restore fail-closed (зеркало курсора) без
  изменений; witness совместим (в рестарте событие окна доставляется
  заново и наблюдается с СВЕЖИМ witness'ом; доказано тестом
  `test_c03r_multi_segment_restart_with_witness_verified` и матрицей
  restore). Никаких auto-repair/auto-catch-up/silent restore.
* **F0-OD-B** — монополия producer'а соблюдена; 03R расширяет
  проверки ПОСЛЕ сертификации, контракт producer'а не изменён.
* **F0-OD-C (C1)** — parity по-прежнему постфактум на завершённом
  DeliveryReport; объём сверок расширен, in-flight источник не введён.
* **F0-OD-A** — PositionContextWiring не реализован (F2).
* Граница доверия: CertifiedAcceptedEvent и witness —
  детерминированные архитектурные границы, НЕ криптография; секреты/
  случайность/внешние сервисы не введены (digest — sha256 канонического
  содержимого, отпечаток самосогласованности).

## 6. Изменённые/добавленные файлы

| Файл | Тип | Основание |
| --- | --- | --- |
| `historical_engine/carrier_integration.py` | изменён | реализация 3.1–3.5 (базис — повторно проверенная архитектура C03) |
| `historical_engine/tests/test_stage_f1_carrier_runtime.py` | изменён | закрытый словарь 31→36 (документировано на месте) |
| `historical_engine/tests/test_stage_f1_correction02_payload_parity.py` | изменён | адаптация `_capture` под гварды фабрики/выделенную валидацию (документировано на месте; смысл defensive-тестов сохранён) |
| `historical_engine/tests/test_stage_f1_import_boundaries.py` | изменён | allowlist + hashlib/json (наследование C03; детерминированные stdlib-примитивы дайджеста) |
| `historical_engine/tests/test_stage_f1_correction03_trusted_parity.py` | перенесён из поставки C03 (повторно проверен) | архитектура C03 без изменений; 37 тестов зелёные на 03R |
| `historical_engine/tests/test_stage_f1_correction03r_trusted_parity.py` | НОВЫЙ | 31 тест 03R (witness/журнал/identity/ноль-сравнений/hardening/мульти-сегмент) |
| корневые документы `HE_P16_STAGE_F1_CORRECTION_03R_*` | НОВЫЕ | §11 задания |

Старые assertions не ослаблялись: ни один тест C01/C02 не удалён и не
смягчён (полный набор 754 historical_engine тестов зелёный); словарь
причин только расширялся; объём сверок только расширялся.

## 7. Ограничения и что сознательно не реализовано

* Полная персистентность parity-журнала в durable-снапшоте (V5 аудита)
  — ЗАЩИЩЁННАЯ зона (Stage E StateDocument); зафиксировано как GAP
  (см. `…_REMAINING_GAPS.md`, Q9).
* Payload-witness для «исторической» головы мульти-сегментной ленты —
  невозможно без расширения живого состояния; голова покрыта
  сертификацией (trace), provenance-привязкой, самоподтверждением и
  (для хвоста) соответствием живому журналу.
* Совпадение содержимого при совпадающих identity-строках
  (детерминированный event_id, генератор runtime_instance_id) не
  опровергается — перенос содержимо-идентичной ленты между прогонами
  проходит и семантически эквивалентен истине; расходящиеся данные
  отказываются (RT-24/RT-13). Честно задокументировано.
* Защита от слоя 3 (полный контроль процесса) НЕ заявляется.
