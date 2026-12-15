# HE-P16 R1 — GAP-AUD-01 RESEARCH (Phase G)

**Вопрос задания:** можно ли усилить witness для non-BAR событий без изменения защищённого H.3; какие типы событий затрагиваются; полное ли это усиление; какие риски остаются.
**Вердикт R1:** **ДА — GAP-AUD-01 закрываем БЕЗ изменения H.3, и усиление является ПОЛНЫМ для всех типов событий, достигающих контура.** Реализация — будущая F1-owned коррекция (файл защищён → требуется решение владельца); в R1 не реализуется (задание §9). H.3 не изменён.

---

## 1. Текущее состояние (проверено по коду)

`_verify_runtime_witness` (`carrier_integration.py:1175-1322`), вызывается для КАЖДОГО accepted-события (`observe_accepted`: BAR_CLOSED — с `bar_payload=True` :1114, non-BAR — `bar_payload=False` :1135):

* **(1)-(2) для всех событий:** связка ПЯТИ журнальных полей `last_event` (event_id/event_type/event_time/sequence_number/source — формируются `RuntimeState.with_committed_event`, state.py) + `events_processed == sequence_number` (свежесть курсора);
* **(3) только BAR_CLOSED:** `last_bar` committed-состояния == `payload["bar"]` по всем пяти OHLCV-полям;
* для non-BAR payload-сравнение НЕ выполняется — задокументировано как GAP-AUD-01 (OPEN / KNOWN LIMITATION, `HE_P16_STAGE_F1_GAP_REGISTER.md`).

Атака, не ловимая сегодня: подмена payload non-BAR события при совпадающих пяти журнальных полях (certification их проверяет — payload в trace не входит, честная граница H.3).

## 2. Гипотеза last_price — проверка по коду (все 10 пунктов задания)

| # | Вопрос | Факт | Доказательство (файл:строка) |
|---|---|---|---|
| 1 | Семантика MARKET_DATA_UPDATE | нормализованное intrabar-событие; payload — РОВНО `{"price"}` (закрытая схема ключей) | `events.py:87` `MARKET_DATA_UPDATE_PAYLOAD_KEYS = frozenset({"price"})`; `_PAYLOAD_SCHEMAS` :92-99 |
| 2 | Семантика last_price | «цена последнего обработанного MDU» — поле RuntimeState | `instance.py:494-496` |
| 3 | Источник значения | `float(event.payload["price"])` — из payload того же события | `instance.py:494` |
| 4 | Момент обновления | при коммите события N (`with_committed_event(... last_price=last_price)`), т.е. к моменту `observe_accepted` state.last_price == цена ИМЕННО наблюдаемого MDU | `instance.py:494-519` (коммит №1 :519); зеркально в контуре `carrier_integration.py:1147-1149,1157` |
| 5 | Связь с committed state | last_price входит в committed-состояние H.3 и контура; `state_payload()` — публичный read-only снапшот | `instance.py:790-795` (`deep_freeze(self._state.payload())`) |
| 6 | Доступность для всех non-BAR типов | state_payload доступен после каждого коммита; last_price обновляется ТОЛЬКО MDU (для остальных — переносится) | `instance.py:494-496` (`else state.last_price`) |
| 7 | Возможные расхождения | при подмене price у наблюдаемого события: witness last_price (заккоммиченный) != float(наблюдаемый price) → расхождение обнаруживается | логика (1)-(3) witness, переносимая на price |
| 8 | Возможность ложного подтверждения | value-equality: `float(True)=1.0`, `5 == 5.0` — семантика РАВНАЯ существующей BAR_CLOSED-проверке (dict-equality тоже value-based: `{"close": 5} == {"close": 5.0}` — True); подмена «того же числового значения другим типом» не детектируется — ОДИНАКОВОЕ ограничение у существующего witness | согласованность семантики — свойство, не новый риск |
| 9 | Совместимость с H.3 контрактом | **ни одна строка H.3 не меняется**: witness читает `state_payload()` — существующий публичный API; изменение ТОЛЬКО в F1-owned `carrier_integration.py` (файл в 28-файловом защищённом baseline → метод SHA до/после + письменное разрешение владельца, прецедент Stage E C01 §7) | структура witness :1175-1322 |
| 10 | Read-only проверка | да: сравнение двух уже существующих значений в момент witness'а | — |

## 3. Полнота усиления: разбор всех типов событий

Контур получает только `kind == "event"` accepted-события (reset отказывается — `CONTOUR_RESET_NOT_SUPPORTED`, `carrier_integration.py:1038-1046`). Полный enum `RuntimeEventType` (events.py:72-80):

| Тип | Payload (закрытая схема) | Достигает witness? | Покрытие сейчас | Покрытие с усилением |
|---|---|---|---|---|
| BAR_CLOSED | `{"bar"}` (5 OHLCV) | да | **полное** (проверка (3) last_bar) | полное (без изменений) |
| MARKET_DATA_UPDATE | `{"price"}` | да | только (1)-(2) — **GAP-AUD-01** | **ПОЛНОЕ**: весь payload (единственное поле price) == committed last_price |
| SESSION_STARTED | `{}` (пусто) | да | (1)-(2); payload пуст — **подменять нечего** → (1)-(2) уже полное покрытие | полное (без изменений) |
| SESSION_ENDED | `{}` | да | то же | полное |
| RESET_REQUESTED | `{}` | **НЕТ** (typed refusal до witness) | — (недостижимо) | — (недостижимо) |

**Вывод:** после добавления MDU-проверки `state_payload()["last_price"] == float(event.payload["price"])` **каждый** тип события, достигающий witness'а, получает полное payload-покрытие. Оценка red team «частичное усиление» (D-F1-1) была консервативной: благодаря закрытым payload-схемам усиление **полно**. Остаточная непроверяемая поверхность среди событий контура — **нулевая** (за пределами заявленной модели доверия: произвольный контроль процесса — слой 3, вне модели, как и для существующего witness).

## 4. Модель будущего исправления (спецификация; НЕ реализуется в R1)

```python
# _verify_runtime_witness, ветка bar_payload=False (проект):
if event.event_type is RuntimeEventType.MARKET_DATA_UPDATE:
    witness_last_price = witness.get("last_price")       # из state_payload()
    if not isinstance(witness_last_price, float) or isinstance(witness_last_price, bool):
        raise _fail("PARITY_RUNTIME_WITNESS_MISMATCH",
                    "MDU witness: committed last_price отсутствует/невалиден ...")
    if float(event.payload["price"]) != witness_last_price:
        raise _fail("PARITY_RUNTIME_WITNESS_MISMATCH",
                    "расходится с committed last_price экземпляра: "
                    f"наблюдаемый {event.payload['price']!r} != заккоммиченный "
                    f"{witness_last_price!r} (GAP-AUD-01 закрытие; fail-closed)")
```

* класс отказа — существующий `PARITY_RUNTIME_WITNESS_MISMATCH` (закрытый словарь кодов не расширяется);
* порядок проверок: (1)-(2) как сейчас → MDU-проверка → (для BAR_CLOSED без изменений) (3);
* отказ до построения наблюдения и до коммита контура (fail-closed, как существующий witness);
* тесты будущего исправления: подмена price при совпадающих 5 полях → отказ; корректный MDU → pass; SESSION_* → без price-проверки; BAR_CLOSED → без изменения; value-equality (int 5 vs float 5.0) → pass (семантика согласована); недостижимость false-FLAT.
* SHA-протокол: baseline `carrier_integration.py` до/после; обновление API map (36 кодов — D-F1-3) в том же docs-этапе.

## 5. Ответы на итоговые вопросы задания (§9)

* **Можно ли усилить witness без изменения H.3?** ДА — доказано по коду (используется только `state_payload()`).
* **Какие типы затрагиваются?** Только MARKET_DATA_UPDATE (условие `is MARKET_DATA_UPDATE`); SESSION_*/BAR_CLOSED/RESET не изменяются.
* **Какие останутся непроверенными?** После усиления — ни один тип среди достигающих контура; вне контура (отклонённые события, reset) witness и не применяется.
* **Полное или частичное?** **Полное** (закрытые payload-схемы: у MDU единственное поле входит в committed state; у SESSION_* payload пуст).
* **Какие риски остаются?** (а) изменение защищённого F1-файла — требует owner approval и SHA-протокола; (б) value-equality семантика (не type-sensitive) — идентична существующей BAR_CLOSED-проверке, не новый риск; (в) witness по-прежнему не криптография и не защищает от произвольного контроля процесса (граница модели доверия L-3 — сохраняется); (г) перекалибровка API map/докстрингов (D-F1-3) — docs-этап.

## 6. Совместная связь с F3

Секция payload parity будущего F3-харнесса: limitation «non-BAR payload не ловится» сокращается до нуля после принятия владельцем MDU-усиления (OD-RT-2); до принятия — limitation GAP-AUD-01 остаётся задокументированным (accepted_limitations_applied).
