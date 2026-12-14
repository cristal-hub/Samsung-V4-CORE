# HE-P16 STAGE F1 — CORRECTION 03R — TRUST MODEL
## Trusted Payload Parity: producer, certified event, runtime witness, carrier, authoritative journal, observation, delivery report, restore

Дата: 2026-12-14. Документ фиксирует модель доверия Correction 03R
наследуя и сужая модель Correction 03 (trusted observation) и
Correction 02 (payload parity). Честные границы обязательны: заявляется
ровно то, что обеспечивает архитектура.

---

## 1. Три слоя модели угроз

* **Слой 1 — случайная модификация** (ошибки интеграции, неверный
  порядок вызовов). Защищается полностью: properties, `__slots__`,
  isinstance/точный тип, typed refusal, охрана `__setattr__`.
* **Слой 2 — подмена через штатный публичный API** (корректное
  использование конструкторов/методов/параметров, но сфабрикованные
  данные). Защищается структурно: закрытая сборка наблюдения (приватный
  токен), runtime witness, авторитетный журнал с соответствием хвоста,
  identity-сверки, дайджест самоподтверждения, ноль-сравнений refusal.
  Требование 03R: ВСЕ обходы B-1…B-8, воспроизводимые без намеренного
  выхода в приватные имена, закрыты (доказательство: red-team 57 кейсов,
  0 BYPASS).
* **Слой 3 — произвольный код с полным контролем процесса** (import
  приватных примитивов модуля, `object.__setattr__` на любых полях,
  monkeypatch, подмена `_state` экземпляра). НЕ заявляется как
  защищённая зона. Часть атак слоя 3 ОБНАРУЖИВАЕТСЯ (дайджест,
  точный тип, хвост журнала, witness — см. red-team RT-15/RT-21/RT-22/
  RT-46/RT-47), что повышает стоимость, но не является гарантией.

## 2. Участники и их доверенные роли

| Участник | Доверенная роль | Чем доказывает |
| --- | --- | --- |
| `RuntimeInstance` (H.3) | единственный исполнитель событий; источник истины «что фактически обработано» | append-only `execution_trace` (журнальные поля) + committed `state_payload()` (`last_event`, `events_processed`, `last_bar`) |
| `certify_accepted_bar_closed` (producer, F0-OD-B) | единственный сборщик `CertifiedAcceptedEvent` ПОСЛЕ успешного `DispatchOutcome` | полная trace-связка (7 журнальных полей, ровно одна запись) |
| `CertifiedProgressionSink` | единственный штатный путь «loop.run → observe» | синглтон-батч, исход ровно один, адресат привязан |
| `BarProgressionCarrierRuntime` | владелец АВТОРИТЕТНОГО parity-журнала и ленты сертификации | охрана защищённых полей; транзакционный коммит; строгий restore |
| `_accepted_bar_parity` + `_PARITY_TRUST_TOKEN` | единственный сборщик `AcceptedBarParity`; закрытая сборка | приватный токен (identity-проверка); гварды реальных типов; full provenance из реальных объектов |
| `AcceptedBarParity` | доверенное наблюдение payload принятого события | дайджест `integrity_sha256` (пересчитывается при каждой сверке); охрана `__setattr__`; `__slots__` без `__dict__` |
| `restore_trusted_parity` | легальное восстановление сериализованных наблюдений | схема + пересчёт дайджеста |
| `correlate_delivery_report` | постфактум верификатор (F0-OD-C, C1) | полный набор сверок (ниже) |

## 3. Цепочка доверия payload (B-5)

```
H.3 process_event(event A) ──коммит──> committed state:
     last_event = A (event_id/seq/…), last_bar = dict(A.payload["bar"])
                          │
certify (trace-bind A: 7 journal fields, ровно одна запись)
                          │
RUNTIME WITNESS (03R): last_event.event_id == A.event_id ∧
     last_event.seq == A.seq ∧ events_processed == A.seq ∧
     last_bar OHLCV == A.payload["bar"] OHLCV     ← иначе REFUSAL
                          │
observation(A) [токен, provenance(event,outcome), digest]
                          │
carrier commit (транзакционный) → journal += observation(A)
                          │
correlate: OHLCV(report.record) == observation ∧
     tail == live journal ∧ last observation == last_bar(carrier)
     == last_bar(instance) ∧ progression == tape
                          │
VERIFIED (zero comparisons impossible)
```

Разорвать цепочку «processed A → observation B» штатными средствами
слоя 1–2 невозможно: (а) одинаковые журнальные поля — проходит
certification, но (3) witness отказывает по payload; (б) другое
событие — отказывает (2) по last_event или certification (TRACE);
(в) подмена уже в журнале — хвост/witness/дайджест на корреляции.

## 4. Identity binding (полный набор)

* observe: instrument, stream_epoch, sequence continuity, outcome
  instance; witness: last_event(event_id+seq), events_processed;
* сертификация: outcome↔instance (rti), event↔instance (instrument,
  run), outcome↔event (epoch, state_version), trace 7 полей;
* correlation per position: certificate↔record (5 полей),
  observation↔certificate (6 provenance), observation↔carrier (4),
  certificate↔carrier (4 — НОВОЕ 03R), report↔carrier (run+epoch).

## 5. Допустимые и недопустимые границы доверия

**Допустимо заявлять (после 03R):**
1. наблюдение payload не может быть создано или подменено через
   штатный публичный API (слои 1–2);
2. переданная лента обязана соответствовать живому авторитетному
   журналу хвостом; сертификаты — identity контура; ноль сравнений —
   отказ; VERIFIED только после фактических сравнений всех полей всех
   позиций;
3. последний бар доказан двумя независимыми свидетельствами
   (носитель + живой экземпляр); observe обязан быть немедленным
   (witness свежести);
4. всё, что проходит корреляцию, СОДЕРЖАТЕЛЬНО идентично подлинному
   потоку (любая дивергенция содержимого отказывается).

**Недопустимо заявлять:**
1. защита от произвольного кода процесса (слой 3) — технически
   невозможна в Python; часть Layer-3 атак детектируется (повышение
   стоимости), но не гарантируется;
2. «криптографическая подлинность»/«tamper-proof» — дайджест не имеет
   секрета и является отпечатком самосогласованности содержимого;
3. payload-witness для «исторической» головы мульти-сегментной ленты
   (живое состояние хранит только последний бар); голова покрыта
   trace-сертификацией, provenance, дайджестом и позиционной
   привязкой;
4. доказательство ПРОИСХОЖДЕНИЯ независимо от содержимого при
   совпадающих identity-строках: детерминированный event_id и
   перезапускаемый генератор runtime_instance_id означают, что
   содержимо-идентичная лента другого прогона неотличима и проходит
   (семантически эквивалентна истине); расходящиеся данные
   отказываются (RT-24). Полное решение — durable-персистентность
   parity-журнала (GAP, вне зоны 03R).

## 6. Restore и мульти-сегмент (OPTION A)

Строгий restore без изменений (OD-10): validate envelope → identity →
rebuild → epoch → зеркало курсора (CONTOUR_RESTORE_CURSOR_MISMATCH) →
строгий restore носителя → документ бит-в-бит; ленты начинаются заново.
Witness совместим с рестартом: повторно доставленное событие окна
наблюдается с свежим witness'ом (коммит экземпляра непосредственно
перед observe). Мульти-сегментная корреляция: владелец конкатенирует
genuine ленты; хвост обязан совпасть с живым журналом последнего
сегмента; голова — позиционными привязками. Crash-window семантика
без изменений; никаких auto-repair/догоняющих восстановлений.

## 7. Детерминизм

Никакой случайности, секретов, wall-clock, сети. Дайджест — sha256
канонического JSON (sort_keys, allow_nan=False) фиксированных полей.
Все новые проверки — чистые функции значений и identity объектов.
Повторные прогоны дают побитово одинаковые сводки (RT-50, тесты C02/
C03 детерминизма).
