# HE-P16 STAGE F1 — CORRECTION 03 — TRUST MODEL
## Доверенная модель payload parity-наблюдения (trusted observation)

Статус: поставка Correction 03 для проверки владельцем. База: HEAD
b9767608d2e960d94ebd41c0d22230d59da863f3 (Stage F1 Correction 02).
Решение OD-F1-C01-01 (вариант A, неатомарность двух коммитов) не
изменено.

---

## 1. Якорь доверия

Единственный якорь модели: **наблюдение payload создаётся только
после фактического принятия конкретного события реальным runtime**.
Путь доверенного создания — ровно один:

```
RuntimeEvent (frozen, payload deep-frozen H.3)
  → SequentialEventLoop.run → EventDispatcher.dispatch
  → RuntimeInstance.process_event  (коммит экземпляра; append-only trace)
  → DispatchOutcome (accepted=True, reason_code="OK", kind="event")
  → CertifiedProgressionSink.__call__  (P-7: ровно один исход;
       instance привязан к контуру — SINK_UNBOUND_INSTANCE)
  → BarProgressionCarrierRuntime.observe_accepted
       → certify_accepted_bar_closed (доверенный producer, F0-OD-B:
            перекрёстная сверка с append-only execution_trace
            экземпляра — сертификат не существует без доказанного
            принятия)
       → _accepted_bar_parity(event, outcome)   ← ЕДИНСТВЕННАЯ точка
            сборки parity-наблюдения
  → параллельная лента carrier._parity (1:1 с certification_log)
```

Альтернативных источников не существует: ни DeliveryReport, ни
caller-supplied значения, ни JSON-суррогаты не принимаются.

## 2. Пять механизмов подлинности

### 2.1 Закрытая сборка (closed trusted factory)

* Конструктор `AcceptedBarParity.__init__` требует обязательный
  аргумент `trust` — приватный токен доверия модуля
  (`_ParityTrustToken`, единственный экземпляр `_PARITY_TRUST_TOKEN`;
  имя класса не экспортируется, `__all__` его не содержит).
* Проверка **identity** (`trust is not _PARITY_TRUST_TOKEN`): свежий
  экземпляр приватного класса токеном НЕ является.
* Любое внешнее конструирование — typed refusal
  `PARITY_TRUST_TOKEN_INVALID` (частично валидного объекта не
  существует). Через штатный публичный API объект «с правильными
  цифрами» создать невозможно.

### 2.2 Полное provenance из реальных объектов

Наблюдение несёт ШЕСТЬ identity-полей, взятых ТОЛЬКО из объектов
доверенного пути:

| Поле | Источник |
| --- | --- |
| event_id | RuntimeEvent (обработанное runtime событие) |
| sequence_number | RuntimeEvent |
| runtime_instance_id | DispatchOutcome (создан диспетчером из реального коммита) |
| execution_run_id | RuntimeEvent (перекрёстно сверен с экземпляром на сертификации) |
| instrument_id | RuntimeEvent (перекрёстно сверен) |
| stream_epoch | RuntimeEvent (перекрёстно сверен с outcome.stream_epoch_after) |

Ни одно поле не поставляется вызывающим кодом; валидация типов —
defensive-глубина (`PARITY_PROVENANCE_INVALID`).

### 2.3 Самоподтверждение (self-integrity digest)

* При сборке вычисляется `integrity_sha256` = sha256 канонического
  JSON (`sort_keys`, компактные разделители, `allow_nan=False`) payload
  {schema_version, все 6 provenance, все 5 OHLCV}.
* `correlate_delivery_report` ПЕРЕСЧИТЫВАЕТ дайджест по текущему
  содержимому каждого наблюдения и обязан получить записанное
  значение: ин-плейс мутация ЛЮБОГО поля (включая обход охраны
  `__setattr__` через `object.__setattr__`) делает дайджест
  несовпадающим → `PARITY_INTEGRITY_MISMATCH`.
* Содержимое, некорректное для канонизации (NaN/±Inf после подмены), —
  тоже typed refusal `PARITY_INTEGRITY_MISMATCH` (никакого «случайного»
  ValueError вне закрытого словаря причин).

### 2.4 Иммутабельность (слоями)

1. `__slots__` без `__dict__`/`__weakref__` — backing storage как
   отдельного изменяемого объекта НЕ существует; добавление атрибутов
   невозможно.
2. `__setattr__`/`__delattr__` отказывают (AttributeError) для ЛЮБОГО
   имени — публичного и внутреннего.
3. Свойства read-only; значения — иммутабельные скаляры
   иммутабельного объекта.
4. Слой 3 не обходит `object.__setattr__` — но такая запись МОЛЧА
   обнаруживается дайджестом (2.3) при первой же корреляции.
   Формулировка ТЗ §16 выполнена точно: «изменение внутренних полей
   невозможно в рамках установленной модели доверия ЛИБО надёжно
   обнаруживается».

### 2.5 Полная привязка при корреляции

Для каждой позиции (позиционное 1:1 с лентой сертификации):

* (шаг 1, C02) тип + event_id + sequence_number ==
  сертификат позиции — иначе
  `CORRELATION_PARITY_COVERAGE_MISMATCH`;
* (2a, C03) доверенное происхождение: приватный токен — иначе
  `PARITY_OBSERVATION_UNTRUSTED`;
* (2b, C03) самоподтверждение: дайджест — иначе
  `PARITY_INTEGRITY_MISMATCH`;
* (2c, C03) provenance == сертификату по ВСЕМ шести полям — иначе
  `CORRELATION_PARITY_COVERAGE_MISMATCH` (наблюдение другого
  инструмента/потока/экземпляра/прогона отвергается даже при
  совпадающих event_id/sequence);
* (2d, C03) provenance == identity КОНТУРА (defense in depth от
  подменённой ленты сертификатов) — иначе
  `CORRELATION_PARITY_COVERAGE_MISMATCH`;
* (шаг 3, C02) все пять OHLCV == записи DeliveryReport — строго,
  без округления/допусков — иначе `CORRELATION_PAYLOAD_MISMATCH`.

`payload_parity="VERIFIED"` возвращается ТОЛЬКО после фактического
прохождения всех шагов всех позиций.

## 3. Сериализация и мульти-сегментный рестарт

* Лента наблюдений — сегментная семантика как у certification_log:
  строгий restore контура начинает ленту заново; владелец
  конкатенирует ленты сегментов.
* После рестарта процесса прежние объекты Python НЕ требуются:
  сегменты передаются сериализованной формой `as_dict()` (schema
  `accepted_bar_parity_v1`: schema_version + 6 provenance + 5 OHLCV +
  integrity_sha256).
* Восстановление — ТОЛЬКО `restore_trusted_parity(mapping)`:
  (1) структура — ровно ожидаемый набор ключей, версия схемы, строгие
  типы, hex64-дайджест (`PARITY_RESTORE_SHAPE_INVALID`);
  (2) самоподтверждение — дайджест пересчитывается по содержимому
  (`PARITY_RESTORE_INTEGRITY_MISMATCH`);
  (3) результат — полноценное доверенное наблюдение (собрано фабричным
  путём), которое корреляция всё равно дополнительно сверяет с
  сертификатом позиции и записью отчёта. Произвольные восстановленные
  данные БЕЗ проверки не доверяются (ТЗ §8.E).

## 4. Честные границы модели (не заявляется большее)

1. **Приватные примитивы вне модели.** Защита действует в рамках
   ШТАТНОГО публичного API. Код, целенаправленно импортирующий
   приватные имена модуля (`_PARITY_TRUST_TOKEN`,
   `_accepted_bar_parity`, `_parity_integrity_sha256`), находится вне
   модели доверия. Это та же честная граница, что у сертификации
   producer'а (event_certification.py: «подделанный DispatchOutcome,
   побитово повторяющий реальный коммит, неотличим»). Дайджест —
   отпечаток самосогласованности, НЕ подпись: секрета не существует и
   никакая криптографическая гарантия не заявляется (ТЗ §8.F).
2. **Полностью смоделированный контур.** Код, который запускает
   СОБСТВЕННЫЙ runtime на собственных данных и строит из него
   сертификаты и наблюдения, производит подлинные (для его прогона)
   свидетельства — это свойство системы, а не уязвимость: паритет
   доказывает «OHLCV отчёта == payload принятого события», а не
   «данные честны» (честность данных — HE-1 dataset_sha256).
3. **Два отдельных коммита** (OD-F1-C01-01, вариант A): окно между
   коммитом экземпляра и коммитом контура неатомарно; обнаружение
   рассогласования durable-пары — fail-closed строгого restore
   (`CONTOUR_RESTORE_CURSOR_MISMATCH`). Correction 03 это решение не
   меняет.
4. **Сертификат не переносит payload** (контракт записи trace H.3):
   содержательная сторона доказывается parity-сравнением корреляции
   (Correction 02/03), identity-сторона — сертификацией.

## 5. Что изменилось в наблюдаемых контрактах

| Элемент | Correction 02 | Correction 03 |
| --- | --- | --- |
| Конструктор AcceptedBarParity | публичный (произвольные объекты) | закрыт приватным токеном (`PARITY_TRUST_TOKEN_INVALID`) |
| Поля наблюдения | event_id, sequence_number, 5 OHLCV | + runtime_instance_id, execution_run_id, instrument_id, stream_epoch, integrity_sha256 |
| Мутация внутренних полей | возможна (слоты без охраны) | публично/приватно — AttributeError; обход `object.__setattr__` — обнаруживается дайджестом |
| Проверка наблюдения в корреляции | тип + event_id/sequence | + токен, + дайджест, + provenance==сертификат (6), + provenance==контур |
| Восстановление | отсутствовало | `restore_trusted_parity` (схема + дайджест) |
| Сводка | payload_parity/… | + parity_provenance_fields, parity_trust_model="trusted_observation_v1" |
| Закрытый словарь причин | 25 кодов | 31 код (+6 parity-trust) |
