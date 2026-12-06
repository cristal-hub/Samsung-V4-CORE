# SAMSUNG V4 — STAGE H.7.5 (PHASE 1.12: FINAL RATIFICATION STATUS SYNCHRONIZATION)
# EXECUTION_PRICE_POLICY — КОНТРАКТ ДОКАЗАТЕЛЬСТВ ЦЕНЫ И ПОЛИТИКА NEXT_BAR_OPEN

**Дата:** 2026-12-05 (пакет PHASE 1.7). ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `9d7bcaf5157138501e4fa41b1310ea340427e7fc` (main; родитель
`d7056498…` — интеграция PHASE 1.6; дед `d7056498…` → `9d7bcaf…` =
только 8 файлов пакета PHASE 1.6; все [ФАКТ] действительны без
переинспекции; ключевые [ФАКТ] пере-верифицированы на `9d7bcaf…`).
**Статус:** авторитетный ценовой контракт — ПРИНЯТЫЙ
`EXECUTION_PRICE_PROVENANCE_CONTRACT.md` (H.7.3.3; PD-6/PD-7/PD-8)
[ФАКТ] — НЕ изменяется и не переопределяется. Настоящий документ (ED-6/ED-7/ED-8 — OWNER-RATIFIED PHASE 1.7;
`OWNER_DECISION_MATRIX.md` §2) специфицирует ТОЛЬКО сторону H.7.5:
provider-контракт доказательств цены для филлов и v1-модель
NEXT_BAR_OPEN. **PHASE 1.7: superseded —** ED-1…ED-31
ратифицированы; NEXT_BAR_OPEN ратифицирован (ED-7); конвенция
price_time ратифицирована (ED-24: EVENT_TIME_ABSENT_DECLARED).
Историческая формулировка «[ПРЕДЛОЖЕНИЕ/PROPOSED
ED-6/ED-7/ED-8]; ED-7/ED-24 остаются [ВОПРОС ВЛАДЕЛЬЦУ /
OWNER DECISION REQUIRED]» superseded. **PHASE 1.1:** добавлен §1.4 — иммутабельный
handoff bar-доказательств glue→provider (BarEvidence; ED-23);
§7 уточнён корректной семантикой времён (шести понятий) и более НЕ
приписывает event_time роли «времени закрытия бара» без решения
владельца. **PHASE 1.2 (CORRECTIONS A/B):** (а) элигибильность бара
пере-скоуплена политикой ОКНА ИСПОЛНЕНИЯ ([ПРЕДЛОЖЕНИЕ ED-27];
EVENT_ORDERING §1.3): T — РОВНО следующее accepted-событие после S;
ожидание произвольно позднего qualifying-бара [БЛОКИРОВАНО] (§2.2);
(б) устранено противоречие ED-7/ED-24: ED-7 более НЕ содержит
price_time-решения — поле price_time/time_policy подчинено ИСКЛЮЧИТЕЛЬНО
ED-24/U-14 (§2.3, §7.3 — явное последствие нератификации).
**PHASE 1.3 (CORRECTION A — скоуп инструмента):** BarEvidence несёт
РОВНО ОДИН instrument_id [ФАКТ events.py:197-199] — один BAR_CLOSED
является допустимым баром РОВНО для ордера СВОЕГО инструмента;
скоуп окна ED-27 — rid (watermark VPM без измерения инструмента
[ФАКТ manager.py:432-433/1709-1719]) ⇒ следующий accepted-событие
ЧУЖОГО инструмента штатно отменяет PENDING-ордер
(EXECUTION_WINDOW_EXPIRED), один BAR_CLOSED может квалифицировать НЕ
БОЛЕЕ ОДНОГО ордера (≤1 outstanding на rid — E §1.4; ED-28 [ВОПРОС
ВЛАДЕЛЬЦУ]; INV-19/INV-20).
Все [ФАКТ] — по базлайну `d4c3f05…`.
**Метки (легенда пакета — полная в ARCHITECTURE_H7_5.md):** [ФАКТ] ≡ [UPSTREAM FACT]; [ПРЕДЛОЖЕНИЕ] ≡ [PROPOSED]; [ВОПРОС ВЛАДЕЛЬЦУ] ≡ [OWNER DECISION REQUIRED]; [БЛОКИРОВАНО] ≡ [BLOCKED]; [ОТЛОЖЕНО] ≡ [DEFERRED].
**PHASE 1.7 (OWNER RATIFICATION & FINAL ARCHITECTURE CONSISTENCY):
ED-1…ED-31 ратифицированы владельцем (делегированное техническое
решение от 2026-12-05). Правки настоящего документа: **(ED-8/U-5,
§1.3)** — РАТИФИЦИРОВАНО: РОВНО ОДИН вызов price provider на допустимое
событие; повторные попытки ЗАПРЕЩЕНЫ (ноль retries); ЯВНЫЙ отказ
provider (PriceEvidenceUnavailable) → отмена ордера без fallback;
НЕОЖИДАННОЕ исключение provider → execution_evaluation_error +
fail-closed блокировка; автоматического retry НЕТ; прежняя
опциональность «in-bar retry» СНЯТА. **(ED-24/U-14, §2.3/§7)** —
РАТИФИЦИРОВАНО EVENT_TIME_ABSENT_DECLARED:
`ExecutionPrice.price_time = None`; `time_policy =
EVENT_TIME_ABSENT_DECLARED`; `RuntimeEvent.event_time` остаётся
исходной меткой события и НЕ трактуется как время открытия бара,
закрытия бара или фактического исполнения; КОНСТРУИРОВАНИЕ
отсутствующих временных меток ЗАПРЕЩЕНО; `price_time` и `time_policy`
входят в identity ExecutionPrice; `price_policy_version` фиксирует
этот выбор. Прежний статус «[ВОПРОС ВЛАДЕЛЬЦУ]» и последствие
нератификации (§7.3 — fill-фаза нереализуема) СНЯТЫ. **(ED-6/ED-7/
ED-23/ED-27/ED-28)** — ратифицированы (skip-политика; NEXT_BAR_OPEN;
BarEvidence; окно; один instrument_id на rid). Исторические
PHASE 1.1–1.3 блоки сохранены как история.

**PHASE 1.12 (FINAL RATIFICATION STATUS SYNCHRONIZATION):**
исключительно документальная синхронизация статусов — устранены
сохранившиеся метки «[ПРЕДЛОЖЕНИЕ]/[ВОПРОС ВЛАДЕЛЬЦУ]» в действующих
нормативных разделах настоящего документа, противоречащие
ратификации ED-1…ED-31 владельцем (PHASE 1.7;
OWNER_DECISION_MATRIX.md §2). Новые технические решения НЕ
принимаются; семантика ED-1…ED-31 не меняется; принятый контракт
EXECUTION_PRICE_PROVENANCE_CONTRACT.md не затронут. Правки
настоящего документа: §Статус (ED-6/ED-7/ED-8 ратифицированы; ED-24
ратифицирован — исторические обороты superseded); §1.4 (метка
ED-23); §2.2 (метка ED-27). Исторические блоки PHASE 1.1–1.11
сохранены как история.

---

## 1. Доверенный provider-контракт (ED-6)

### 1.1. Кто поставляет цену

Цену перехода не выбирает ни VPM (PD-6 [ФАКТ]), ни сам движок
автономно. Доказательства цены поставляет ЯВНО доверенный
orchestration/execution-price provider — glue-контур владельца
[ФАКТ `EXECUTION_PRICE_PROVENANCE_CONTRACT.md` §2: «Конструируется
ДОВЕРЕННЫМ orchestration/execution-price provider (glue-контур
владельца)»]. Доверие ЯВНО и верифицируемо:

1. `price.source` (непустая метка provider) обязан состоять в
   РЕЕСТРЕ ДОВЕРЕННЫХ ИСТОЧНИКОВ — `policy.price_policy.provider_versions`
   принятого объекта `PositionOperationPolicy`; проверка — публичный
   метод `provider_registered(source)` [ФАКТ policy.py:611-613].
   Единственный реестр доверия — тот же объект политики, что передан
   VPM (композиция; никакого конкурирующего реестра движок не ведёт).
2. `price_basis == OWNER_EXPLICIT` — единственный допустимый базис
   перехода v1 [ФАКТ контракт §2.1/§5; PRICE_BASIS_VALUES].
3. `price_source_policy == LATER_EVENT` для ВСЕХ филлов (§3);
   `SAME_EVENT_LATER_POINT` в FILL-режиме недопустим (§3.4).
4. Объект цены — РОВНО принятый тип `ExecutionPrice`
   (`virtual_position/pricing.py`) с верифицированным
   `execution_price_sha256` [ФАКТ контракт §2.2 п.9].

### 1.2. Форма provider-интерфейса (проект; ED-1 + PHASE 1.1 ED-23)

```
class PriceEvidenceProvider (протокол, реализуемый glue):
    def price_for(self, *, order: VirtualOrder,
                  bar_evidence: BarEvidence   # §1.4 — иммутабельные
                  ) -> ExecutionPrice | PriceEvidenceUnavailable
                                              # доказательства бара
```

**[PHASE 1.1 — ED-23]:** параметр `bar_anchor` PHASE 1 (event_id/
sequence_number/stream_epoch/state_version/event_time) ЗАМЕНЁН на
`bar_evidence` — anchor НЕ содержит OHLC и не позволяет NEXT_BAR_OPEN
собрать цену (§7 задания PHASE 1.1). «Голый» anchor без payload —
отказ provider'а (§1.4 п.6); фабрикация значения ЗАПРЕЩЕНА.

* Успех — готовый валидный `ExecutionPrice` (движок всё равно
  выполняет полный pre-flight — доверие не отменяет валидацию).
* Отказ — типизированный `PriceEvidenceUnavailable` с причиной из
  закрытого словаря {UNAVAILABLE, INVALID_STRUCTURE, INVALID_ANCHORS};
  НИКОГДА не «цена-заглушка», ноль или last-known (§5).
* Вызов provider — внедрённая доверенная зависимость (композиция);
  ядро движка остаётся без I/O (N-20 [ФАКТ]).

### 1.3. Повторные вызовы provider (РАТИФИЦИРОВАНО ED-8/U-5 — PHASE 1.7: НОЛЬ повторных вызовов)

**Норма v1 (ратифицирована):** РОВНО ОДИН детерминированная оценка
provider на допустимое событие; **повторные попытки ЗАПРЕЩЕНЫ
(ноль retries).** Явный отказ provider (типизированный
`PriceEvidenceUnavailable`) приводит к отмене ордера БЕЗ fallback
(§4). НЕОЖИДАННОЕ исключение provider (любое иное нарушение/сбой,
не выраженное типизированным отказом) — `execution_evaluation_error`
(журнальная запись) и fail-closed блокировка исполнения экземпляра;
автоматического retry НЕТ (владелец). Прежняя формулировка PHASE 1.1
(«право in-bar retry — операционная политика владельца/glue; движок её
не навязывает и не запрещает») СНЯТА ратификацией: ни движок, ни glue
не выполняют повторных вызовов provider на том же допустимом событии;
фиксация исхода — по РОВНО ОДНОМУ возврату provider. Повторный вызов
provider в recovery НЕ существует по построению — цена берётся
ИСКЛЮЧИТЕЛЬНО из recovery_inputs fill_created (ED-22; §3.2/§8 R-документа;
M2b — запрет «повторный вызов provider»).

### 1.4. Иммутабельный handoff bar-доказательств — BarEvidence (CORRECTION D; ED-23)

**[РАТИФИЦИРОВАНО ED-23 — PHASE 1.7; историческая метка «[ПРЕДЛОЖЕНИЕ / PROPOSED ED-23]» superseded].** NEXT_BAR_OPEN требует фактическое
значение `open` бара; event-anchor (event_id/sequence_number/epoch/
state_version/event_time) сам OHLC НЕ несёт [§7 задания PHASE 1.1].
Источник payload'а — ИСХОДНОЕ событие RuntimeEvent, которое glue сам
передал в `event_loop.run([event])` [ФАКТ event_loop.py:198]; payload
публичен: `RuntimeEvent.payload` deep-frozen, BAR_CLOSED payload-схема
РОВНО {"bar"} [ФАКТ events.py:75-92], ключи bar РОВНО {open, high,
low, close, volume} [ФАКТ events.py:92], строгая валидация
validate_bar_payload (OHLC-геометрия; неизвестные ключи запрещены)
[ФАКТ events.py:102-131]; state_version_after поставляет DispatchOutcome
[ФАКТ dispatcher.py:64-75 — None ⟺ «доставка не состоялась»].

#### 1.4.1. Контракт BarEvidence (frozen Mapping; строит glue)

```
BarEvidence (frozen; ровно эти поля):
  event_id            str — verbatim RuntimeEvent.event_id
  event_type          "BAR_CLOSED" — verbatim RuntimeEventType.value
  instrument_id       str — verbatim
  execution_run_id    str — verbatim (привязка прогона [ФАКТ H.3.1])
  stream_epoch        int — verbatim
  sequence_number     int — verbatim
  event_time          str ISO-8601 — verbatim (data-carried метка)
  source              str — identity ИСТОЧНИКА данных [ФАКТ events.py:11]
  state_version_after int — из DispatchOutcome (accepted-исход;
                            None запрещён в evidence)
  bar                 frozen Mapping {open, high, low, close, volume}
                            — РОВНО payload элемента bar [ФАКТ
                            events.py:92]; никакие другие ключи
```

Привязка payload к event-identity — ПО КОНСТРУКЦИИ: payload является
частью того же frozen RuntimeEvent; glue НЕ может собрать evidence из
чужого payload'а без нарушения своей обязанности честной композиции;
движок и provider дополнительно верифицируют согласованность (п.5).
H7.5-ядро НЕ импортирует H3-типы (RuntimeEvent — тип H.3; evidence —
нейтральный frozen Mapping; BOUNDARIES §1.2: strategy_runtime не
импортируется).

#### 1.4.2. Верификация provider'ом (все шаги обязательны)

1. Структура: все поля §1.4.1 присутствуют и типизированы; bar-ключи
   РОВНО {open, high, low, close, volume}; значения конечные,
   open/high/low/close > 0, volume ≥ 0, OHLC-геометрия (те же правила,
   что [ФАКТ events.py:102-131]); нарушение →
   PriceEvidenceUnavailable(INVALID_STRUCTURE).
2. Элигибильность против ордера: event_type == BAR_CLOSED;
   stream_epoch == order.stream_epoch (та же эпоха);
   sequence_number > order.eligible_bar_binding.after_sequence_number
   (строго после сигнала); instrument_id/execution_run_id == ордеру;
   state_version_after — целое (accepted [ФАКТ dispatcher.py:71]).
   Нарушение → PriceEvidenceUnavailable(INVALID_ANCHORS).
   **PHASE 1.3 (Correction A):** BarEvidence несёт РОВНО ОДИН
   instrument_id [ФАКТ events.py:197-199] — evidence чужого инструмента
   НЕВАЛИДНА для ордера (INVALID_ANCHORS); один BAR_CLOSED может
   квалифицировать НЕ БОЛЕЕ ОДНОГО ордера (≤1 outstanding на rid —
   E §1.4; ED-28 — РАТИФИЦИРОВАН PHASE 1.7).
   **PHASE 1.2 (ED-27):** проверка ОКНА (T — ровно следующее
   accepted-событие после S; confirmed == S-якоря) — НЕ входит в
   provider-контракт: provider не имеет доступа к watermark'ам VPM;
   окно проверяется ДВИЖКОМ в гейте шага 2.0 конвейера ДО вызова
   provider (EVENT_ORDERING §3.1); provider проверяет только якорную
   согласованность evidence↔ордер.
3. Цена — РОВНО `bar["open"]`; без округления (PD-7 [ФАКТ]);
   high/low/close/volume НЕ используются и НЕ копируются в
   доказательства (§5 п.3).
4. Форма возврата: ExecutionPrice с якорями события-источника
   (stream_epoch/state_version/event_id/sequence_number == BarEvidence;
   signal_decision_sha256 == ИСХОДНОГО сигнала ордера;
   price_source_policy == LATER_EVENT) — далее движок выполняет
   ПОЛНЫЙ pre-flight §3 (в т.ч. публичную
   validate_execution_price_causality [ФАКТ pricing.py:360] и
   сверку якорей п.5) — совпадение якорей цены с якорями
   квалифицированного бара и есть доказательство «цена из ТОГО ЖЕ
   бара»; расхождение → PRICE_EVIDENCE_INVALID → отмена ордера.
5. Отсутствующий/дефектный payload: ключ bar отсутствует / ключ open
   отсутствует или невалиден →
   PriceEvidenceUnavailable(INVALID_STRUCTURE); H.3 сам режет
   невалидные события на входе [ФАКТ events.py from_mapping],
   provider защищается дополнительно —
   никакого выдумывания OHLC (AL-6/N-20-зеркало [ФАКТ]).
6. «Голый» anchor без bar-payload (нарушение handoff) —
   PriceEvidenceUnavailable(INVALID_STRUCTURE); движок журналирует
   отказ; ордер отменяется по ED-8 (никакого fallback).
7. Устаревшие/чужие-эпохи/несовпадающие данные: stream_epoch !=
   order.stream_epoch → INVALID_ANCHORS; sequence_number ≤ binding →
   INVALID_ANCHORS; state_version_after отсутствует → INVALID_ANCHORS
   (событие не-accepted — не допустимый бар [ФАКТ dispatcher]).
   Расширение словаря причин {UNAVAILABLE, INVALID_STRUCTURE,
   INVALID_ANCHORS} — только решение владельца (N-20) — не требуется
   для v1.

#### 1.4.3. Полнота публичного контракта (BLOCKED-оценка)

Принятые публичные контракты H.3/H.5 ДОСТАВЛЯЮТ всё необходимое glue:
RuntimeEvent.payload (public frozen) + DispatchOutcome.state_version_
after [ФАКТ]; собственная реализация handoff — обязанность glue-композиции.
**БЛОКИРОВАНО НЕТ.** Что НЕ существует в принятых контрактах и потому
не используется: per-bar intra-bar метки (§7); доступ payload'а из
H.7.5-ядра (ядро получает только frozen Mapping через provider).

## 2. Доказательства цены для BAR_CLOSED (ED-6/ED-7)

### 2.1. Факты H.3 [ФАКТ]

* Закрытый набор событий: {MARKET_DATA_UPDATE, BAR_CLOSED,
  SESSION_STARTED, SESSION_ENDED, RESET_REQUESTED} [ФАКТ
  `Samsung_V4_STAGE_H3/.../strategy_runtime/events.py:72-79`].
* `BAR_CLOSED` — «событие закрытия бара (основной шаг исполнения)»
  [ФАКТ events.py:19]; payload-схема РОВНО {"bar"} [ФАКТ
  events.py:88]; ключи элемента bar РОВНО {open, high, low, close,
  volume} [ФАКТ events.py:92].
* `MARKET_DATA_UPDATE` несёт {"price"} (тик/котировка) [ФАКТ
  events.py:18/87].
* `last_price` заполняется только MARKET_DATA_UPDATE; в бар-прогонах
  None [ФАКТ `VIRTUAL_EXECUTION_AND_PRICE_MODEL.md` §3].

### 2.2. Модель v1 — NEXT_BAR_OPEN (ED-7; элигибильность — ED-27, PHASE 1.2)

**Определение.** Цена исполнения филла сигнала S — значение
`open` из payload события T, где T — РОВНО СЛЕДУЮЩЕЕ accepted-событие
после S, при условии что оно квалифицирует как допустимый бар ордера
(РАТИФИЦИРОВАНО ED-27 — PHASE 1.7; историческая метка «[ПРЕДЛОЖЕНИЕ ED-27]» superseded; обоснование — EVENT_ORDERING §1.3: промежуточное
accepted-событие необратимо сдвигает confirmed watermark, apply(S)
после этого невозможен guard 3 [ФАКТ manager.py:645-679]):

```
допустимый бар T для ордера O ⇔
  (1) T.event_type == BAR_CLOSED                          [ФАКТ словарь H.3]
  (2) T.stream_epoch == S.stream_epoch                    (та же эпоха)
  (3) T.sequence_number > S.sequence_number               (строго после)
  (4) исход доставки T — accepted (kind="event", accepted=True;
      state_version_after существует — якорь цены)
  (5) T — РОВНО СЛЕДУЮЩЕЕ accepted-событие после S в T-1-порядке
      потока rid (ОКНО ИСПОЛНЕНИЯ ED-27; enforcement — гейт окна
      шага 2.0 конвейера: confirmed_watermark(rid) == (S.epoch,
      S.state_version_after) РОВНО до fill_created/cancel).
      Если следующее accepted-событие НЕ квалифицирует по (1)-(4) —
      ордер отменяется ДО advance этого события
      (EXECUTION_WINDOW_EXPIRED). ОЖИДАНИЕ более позднего
      qualifying-бара — [БЛОКИРОВАНО] для H7.5 v1: watermark уходит
      за якорь S (PD-20 подтверждает каждое accepted-событие), guard 3
      отвергает позднейший apply(S); никакой очереди, молча ждущей
      через сдвиги watermark, не существует.
      **PHASE 1.3 (Correction A — скоуп rid):** следующий
      accepted-событие ЧУЖОГО инструмента НЕ квалифицирует (4′:
      instrument_id == ордеру) — ордер штатно отменяется на нём;
      один BAR_CLOSED (РОВНО один instrument_id [ФАКТ
      events.py:197-199]) может квалифицировать НЕ БОЛЕЕ ОДНОГО
      ордера; два outstanding-ордера разных инструментов одного rid
      невозможны (E §1.4 — доказательство; ED-28 — РАТИФИЦИРОВАН PHASE 1.7).
      **PHASE 1.3 (Correction B — разграничение):**
      EXECUTION_WINDOW_EXPIRED — ТОЛЬКО при ОТКРЫТОМ окне
      (confirmed == S-якоря РОВНО); УЖЕ ЗАКРЫТОЕ окно
      (confirmed != S-якоря у PENDING — INV-17b-нарушение) — НЕ отмена:
      fail-closed execution_blocked (INV-20; E §3.1 шаг 2.0-б).
```

Движок при обработке события E квалифицирует его по (1)-(4) против
`eligible_bar_binding` ордера {event_kind: "BAR_CLOSED",
stream_epoch, after_sequence_number == S.sequence_number}; условие (5)
— протокольный инвариант окна (INV-17a/17b; EVENT_ORDERING §1.2),
не поле binding'а (shape identity ордера не меняется).

**Невалидная последовательность (пример задания PHASE 1.2 §3.2):**
S → advance(S) → order → U1 → advance(U1) → U2 → advance(U2) →
T → Fill(S,T) → apply(S) — НЕВАЛИДНА: в момент apply confirmed ==
(U2.epoch, U2.state_version_after) ≠ (S.epoch, S.state_version_after)
→ guard 3 PREFIX_NOT_CONFIRMED [ФАКТ manager.py:645-679]. По политике
ED-27 ордер отменяется на U1 до advance(U1), и T ничего не заполняет.

**Соответствие принятому контракту — конфликтов НЕТ:**

* `price_source_policy=LATER_EVENT` прямо легализует «next-bar-open /
  next-tick — домен provider / H.7.5» [ФАКТ
  `EXECUTION_PRICE_PROVENANCE_CONTRACT.md` §3.4 п.4 и §9 строка 2;
  `VIRTUAL_EXECUTION_AND_PRICE_MODEL.md` §4 «Допустимый будущий
  механизм: H.7.5/provider предоставляет next-bar-open/next-tick с
  подтверждаемой причинностью»].
* Валидация VPM: `sequence_number > S.sequence_number` И
  `state_version > S.state_version_after` И равенство эпох [ФАКТ
  контракт §3.4 п.4 LATER_EVENT] — выполняются по построению (2)(3)
  + state_version_after(T) > state_version_after(S) [ФАКТ
  монотонность H.3, EVENT_ORDERING §0.1].
* Look-ahead отсутствует: open бара T становится доступен вместе с
  событием T (бар закрыт); никакие данные ПОСЛЕ T не используются.
  Запрет «CURRENT_CANDLE_CLOSE сигнальной свечи» не нарушается:
  цена берётся не из сигнальной свечи [ФАКТ контракт §3 п.5].
* «BAR_CLOSED — основной шаг исполнения» — формулировка самого H.3
  [ФАКТ events.py:19].

### 2.3. Поле цены: маппинг evidence → ExecutionPrice

| Поле ExecutionPrice | Значение для NEXT_BAR_OPEN | Правило |
|---|---|---|
| `price` | `bar["open"]` payload события T | float > 0, конечное; bool запрещён [ФАКТ контракт §2.2 п.1]; PD-7: без округления движком |
| `price_basis` | OWNER_EXPLICIT | [ФАКТ] |
| `source` | метка доверенного provider (реестр политики) | [ФАКТ §1.1] |
| `price_time` | **None — РАТИФИЦИРОВАНО ED-24/U-14 (PHASE 1.7): вариант EVENT_TIME_ABSENT_DECLARED**; `event_time` события T остаётся исходной меткой события (data-carried) и НЕ трактуется как время открытия/закрытия бара или фактического исполнения; конструирование отсутствующих меток ЗАПРЕЩЕНО; price_time входит в identity цены; price_policy_version фиксирует выбор | [РАТИФИЦИРОВАНО ED-24 — PHASE 1.7] (историческая постановка — P §7.1-§7.2) |
| `time_policy` | **EVENT_TIME_ABSENT_DECLARED** — ратифицированный вариант (PHASE 1.7) | закрытый словарь PD-6 [ФАКТ]; выбор — ED-24 РАТИФИЦИРОВАН |
| `stream_epoch` | T.stream_epoch == S.stream_epoch | [ФАКТ контракт §3 п.1] |
| `state_version` | T.state_version_after | > S.state_version_after [ФАКТ §3 п.3] |
| `event_id`, `sequence_number` | T.event_id, T.sequence_number | якоря события-источника цены |
| `signal_decision_sha256` | S.decision_sha256 (ИСХОДНОГО сигнала ордера) | [ФАКТ контракт §3 п.2] |
| `price_source_policy` | LATER_EVENT | [ФАКТ §3.4] |
| `causality_token` | детерминированная метка provider, напр. canonical_sha256({provider_version, event_id, sequence_number, state_version}) | [ФАКТ контракт §2.1] |
| `slippage` / `normalization` | provenance provider (applied/method/version) или {applied: False,...} | PD-8/PD-7 [ФАКТ]; VPM не применяет slippage |
| `execution_price_sha256` | canonical identity §2.3 контракта | пересчитывается и сверяется [ФАКТ] |

### 2.4. Тики (MARKET_DATA_UPDATE) — вне v1

Тиковое исполнение исключено из v1: принятые контракты не определяют
тиковую модель исполнения для H.7.5 (домен provider/H.7.5 по PD-6 —
заполнен настоящим пакетом только бар-моделью); VIRTUAL_EXECUTION §5
[ФАКТ] прямо оставляет режим источнику. Расширение на тики —
отдельное решение владельца (аддитивное: ELIGIBLE_PRICE_EVENT_KINDS
расширяется решением; N-20).

## 3. Причинность и валидация (pre-flight; ED-20)

Порядок валидации цены ДО fill_created (все шаги — fail-closed,
нулевые эффекты):

1. **Структура** — §2.2 принятого контракта (9 правил) [ФАКТ];
   `execution_price_sha256` пересчитан и совпал [ФАКТ п.9].
2. **Доверие** — `provider_registered(price.source)` [ФАКТ
   policy.py:611-613]; basis == OWNER_EXPLICIT.
3. **Заявленная политика** — price_source_policy == LATER_EVENT для
   филлов (§3.4 ниже).
4. **Причинность по якорям ИСХОДНОГО сигнала S** — та же публичная
   функция, которой валидирует VPM:
   `validate_execution_price_causality(price, signal_S, policy=policy)`
   [ФАКТ pricing.py:360; manager.py guard 5]. Проверяются: равенство
   эпох; signal_decision_sha256 == S.decision_sha256;
   state_version ≥ S.state_version_after (не-раньше-сигнала;
   верхняя граница отсутствует [ФАКТ контракт §3 п.3]); согласованность
   LATER_EVENT с event-якорями. Использование ПУБЛИЧНОЙ функции
   гарантирует совпадение исходов pre-flight и apply (две реализации
   одних правил запрещены).
5. **Элигибильность binding'а** — price.event_id/sequence_number ==
   якорям квалифицированного бара T (§2.2 (1)-(4)); цена другого
   события → PRICE_EVIDENCE_INVALID. (Проверка ОКНА ИСПОЛНЕНИЯ —
   отдельный гейт ДВИЖКА шага 2.0 КОНВЕЙЕРА до вызова provider и до
   pre-flight — EVENT_ORDERING §3.1; она решает элигибильность ОРДЕРА
   на этом событии, а НЕ валидность цены.)

Валидация цены (пп. 1-5) НИКОГДА не зависит от watermark'ов VPM
(Блокер №2 H.7.3.2 [ФАКТ контракт §3 принцип]) — только от якорей
сигнала. Гейт окна (ED-27) — НЕ валидация цены: это протокольный
шаг слоя H7.5, решающий, может ли ордер быть исполнен НА ДАННОМ
событии (до сдвига watermark'а), и не входящий в ценовой контракт.
Разделение обязанностей: causality/структура/доверие — ценовой
pre-flight (watermark-независимый); окно — конвейерный гейт
(watermark-зависимый по построению).

### 3.4. SAME_EVENT_LATER_POINT vs LATER_EVENT (ARCH §12.3 доп. сценарии)

| Политика | Определение [ФАКТ контракт §3.4] | Статус в FILL-режиме v1 |
|---|---|---|
| SAME_EVENT_LATER_POINT | цена из ТОГО ЖЕ события, что породила сигнал (event_id/sequence_number == S-якорей) | НЕ используется филлами: цена филла обязана быть якорена событием T (строго после S) — SAME_EVENT-цена не проходит pre-flight п.5 → PRICE_EVIDENCE_INVALID → отмена ордера. SAME_EVENT-семантика остаётся валидной для DIRECT-режима (domain provider/glue) — не отменяется настоящим пакетом |
| LATER_EVENT | цена из СТРОГО последующего события той же эпохи (seq > S.seq; state_version > S.state_version_after) | ЕДИНСТВЕННАЯ политика филлов v1 (NEXT_BAR_OPEN) |

## 4. Отсутствующая/невалидная цена (ED-8; ARCH §12.3 доп. сценарии)

| Ситуация | Исход | Запись |
|---|---|---|
| Следующее accepted-событие не является допустимым баром (не-бар / чужой инструмент / чужая эпоха) | **(пере-формулировано PHASE 1.2, ED-27; скоуп уточнён PHASE 1.3, Correction A/B)** ордер PENDING→CANCELLED (EXECUTION_WINDOW_EXPIRED) ДО advance этого события — ТОЛЬКО при ОТКРЫТОМ окне (confirmed == S-якоря РОВНО; один BAR_CLOSED несёт РОВНО один instrument_id — чужой инструмент не квалифицирует); УЖЕ ЗАКРЫТОЕ окно (confirmed != S-якоря у PENDING — INV-17b-нарушение) — НЕ отмена: fail-closed execution_blocked (INV-20; E §3.1 шаг 2.0-б); ожидание более позднего бара [БЛОКИРОВАНО] | order_cancelled / execution_blocked |
| Поток событий завершился/более не доставляется при открытом окне | ордер остаётся PENDING (сроков нет — wall-clock домена не существует [ФАКТ PD-14]); при возобновлении потока первое же accepted-событие разрешает окно (fill или cancel, ED-27) | НЕТ (order_created уже был) |
| Provider вернул отказ на допустимом баре | ордер PENDING→CANCELLED (PRICE_EVIDENCE_UNAVAILABLE) ДО advance | order_cancelled |
| Цена не прошла pre-flight (структура/доверие/причинность/элигибильность) | ордер PENDING→CANCELLED (PRICE_EVIDENCE_INVALID) ДО advance | order_cancelled |
| Событие допустимого бара не принято (не-accepted исход) | НЕ является допустимым баром и НЕ двигает watermark → окно НЕ закрывается; следующее accepted-событие разрешает ордер (fill или cancel, ED-27) | НЕТ |

**Никогда:** fallback к следующему бару после отказа цены (исполнение
«первого ВАЛИДНОГО» бара после отказа — скрытая замена согласованной
цены); fallback к close/high/low того же бара; last-known/previous-
candle/zero/previous-operation; MARK_PRICE как переход; значения из
MarketDataView. Отмена — ЯВНАЯ, с причиной из закрытого словаря;
повтор сигнала невозможен (decision уже занят ордером) — позиция
просто не открывается/не закрывается этим решением; состояние VPM не
меняется. Это соответствует §6.5 задания («never a fallback») и
строже PD-15 DIRECT-режима (там retry разрешён [ФАКТ]) — различие
режимов зафиксировано как осознанное свойство FILL-режима (ED-8).

## 5. Запрещённые механизмы (полное наследование)

`FORBIDDEN_PRICE_FALLBACKS` = {LAST_KNOWN_PRICE, PREVIOUS_CANDLE_CLOSE,
CURRENT_CANDLE_CLOSE, ARBITRARY_MARKET_DATA_VIEW, ZERO_PRICE,
PREVIOUS_OPERATION_PRICE} [ФАКТ контракт §5] — запрещены РЕШЕНИЕМ
PD-6; реализация H.7.5 обязана не содержать ни одного (проверка —
группа тестов ROADMAP). Дополнительно запрещено в H.7.5:

1. подмена допустимого бара другим баром после отказа цены (§4);
2. округление/квантование цены движком (PD-7: ROUNDING_POLICY=NONE —
   [ФАКТ]; нормализация — только upstream с provenance-отражением в
   `normalization`);
3. конструирование «средних»/агрегированных цен из OHLC элемента бара
   (цена филла — РОВНО open; high/low/close/volume элемента движком
   не используются и не копируются в доказательства);
4. применение slippage (только provenance-поле; PD-8 [ФАКТ]);
5. кэширование/переиспользование цены одного ордера для другого
   (каждый филл — собственное доказательство с собственным
   execution_price_sha256);
6. повторное использование causality_token между ордерами (токен
   детерминирован якорями конкретного события T и сигнала S).

## 6. Согласование с VPM-валидацией (double-check, не double-authority)

VPM ПОВТОРНО валидирует цену при apply() (guard 5 [ФАКТ]) — это
авторитетная валидация. Pre-flight движка — та же публичная функция,
те же правила: при честном протоколе исходы совпадают
(предсказуемость). Расхождение возможНО только при: (а) изменении
ИСХОДНОГО сигнала между pre-flight и apply (невозможно — frozen);
(б) дефекте glue (подмена объекта); (в) состоянии гонки вне
однопоточной модели (исключена конвенциями [ФАКТ]). Любое фактическое
расхождение — протокольное нарушение → `execution_blocked`
(fail-closed; Outcome 3 R §6.5 / ARCH §12.3 доп. сценарии).

## 7. price_time: ратифицированная семантика EVENT_TIME_ABSENT_DECLARED (ED-24/U-14; PHASE 1.7; ED-7 скоуплен PHASE 1.2 — только происхождение цены)

**[РАТИФИЦИРОВАНО — PHASE 1.7].** Ратифицированная конвенция price_time
(делегированное техническое решение владельца от 2026-12-05;
детализация выбора — OWNER §0 PHASE 1.7-блок): bar-элемент H.3 не несёт
intra-bar timestamp: ключи РОВНО {open, high, low, close, volume} [ФАКТ
events.py:92]; event_time — data-carried ISO-8601 метка события с правилом
монотонности (не-убывание; равенство допускается — MARKET_DATA_UPDATE
и BAR_CLOSED одного шага могут нести одну метку) [ФАКТ events.py:
110-113]; принятые конвенции определяют event_time ТОЛЬКО как «время
из данных события» [ФАКТ DATA_CONTRACTS.md §1 строка «Время — только
из данных события»] и НЕ привязывают его ни к открытию, ни к закрытию
бара. Историческая PHASE 1-формулировка «event_time — время ЗАКРЫТИЯ
бара [ФАКТ конвенций]» — ПРЕУВЕЛИЧЕНИЕ, снята корректировкой PHASE 1.1
(ниже).

### 7.1. Различение шести временных понятий (обязательная таблица)

| # | Понятие | Носитель/источник | Контрактный статус |
|---|---|---|---|
| 1 | Bar event time | `RuntimeEvent.event_time` события BAR_CLOSED (data-carried метка потока) | [ФАКТ] поле существует; семантика (open/close/availability) НЕ определена принятыми контрактами |
| 2 | Bar opening time | мгновение формирования `bar.open` | НЕ представимо в принятых контрактах (нет intra-bar метки [ФАКТ BAR_KEYS]) — НЕ выводимо, фабрикация запрещена |
| 3 | Bar closing time | мгновение закрытия бара | НЕ представимо в принятых контрактах как отдельное поле; связь с event_time НЕ зафиксирована принятыми контрактами |
| 4 | Price observation time | мгновение, когда provider взял значение open | домен provider; в evidence не представимо иначе как через (1)/(5) |
| 5 | Execution-price time | `ExecutionPrice.price_time` + `time_policy` (декларация provider) | [ФАКТ контракт §2.1/§2.2 п.4]; содержательный смысл переданной метки — решение владельца (ED-24) |
| 6 | Processing timestamp | не-identity метка владельца на границе журнальной записи | [ФАКТ V-9=B; вне identity] |

Следствие (§8 задания PHASE 1.1): event_time события BAR_CLOSED НЕ
может автоматически трактоваться ни как метка открытия, ни как метка
закрытия бара. В v1 verifiable — только факт: «значение open вошло в
данные вместе с событием T» (look-ahead отсутствует — P §2.2).

### 7.2. Оценка предложенных альтернатив (PHASE 1.7: выбор СОВЕРШЁН и ратифицирован)

**Ратифицированный вариант (ED-24/U-14; PHASE 1.7):**
**EVENT_TIME_ABSENT_DECLARED** (price_time = None) — честная декларация
отсутствия intra-bar метки; структурно поддержан принятым контрактом
[ФАКТ контракт §2.1 п.4; pricing.py:145-151]. Ратифицированные свойства:

* `ExecutionPrice.price_time = None`; `time_policy =
  EVENT_TIME_ABSENT_DECLARED`;
* `RuntimeEvent.event_time` остаётся ИСХОДНОЙ меткой события и НЕ
  трактуется как время открытия бара, закрытия бара или фактического
  исполнения;
* КОНСТРУИРОВАНИЕ отсутствующих временных меток ЗАПРЕЩЕНО
  (никакой фабрикации intra-bar меток из event_time или иных данных);
* `price_time` и `time_policy` входят в identity ExecutionPrice
  (execution_price_sha256 [ФАКТ контракт §2.3]);
* `price_policy_version` фиксирует этот выбор (смена варианта = другая
  price_policy_version; смешения прогонов нет).
* Альтернатива EVENT_TIME_PROVIDED (price_time = event_time события T)
  — НЕ выбрана; её содержательная семантика не ратифицирована; она
  остаётся структурно доступной только как будущее owner-решение с
  новой price_policy_version (не смешивается с прогонами v1).
* Любая третья конвенция (например «время закрытия бара из данных
  владельца») — возможна ТОЛЬКО как будущее owner-решение с
  provenance в BarEvidence/провайдере; движком не конструируется.

Identity цены детерминирована (price_time входит в
execution_price_sha256 [ФАКТ контракт §2.3]; processing_timestamp вне
identity — V-9=B).

### 7.3. Последствие нератификации — СНЯТО ратификацией PHASE 1.7 (историческая постановка §4.3 задания PHASE 1.2)

**[PHASE 1.7: блок сохранён как история; действующая норма — §7.2
выше].** Историческое последствие нератифицированной price-time
семантики («provider не может собрать контрактно-полный ExecutionPrice
→ fill_created не создаётся → fill-фаза нереализуема; блокер группы E
U-14») **СНЯТО ратификацией ED-24 (PHASE 1.7)**: вариант
EVENT_TIME_ABSENT_DECLARED ратифицирован, поле имеет ратифицированное
наполнение (`price_time = None`; `time_policy =
EVENT_TIME_ABSENT_DECLARED`), контрактно-полный ExecutionPrice
собираем, fill-фаза реализуема (после ТЗ реализации). Что остаётся
неизменным: все НЕ-временные части ценового контракта (структура,
доверие, причинность, якоря, окно ED-27, запреты fallback) —
определены и тестируемы; смена варианта владельцем в будущем = другая
price_policy_version; смешения прогонов нет (§7.2).
