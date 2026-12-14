# F1_03R1_ARCHITECTURE_INVARIANTS.md
# STAGE F1 — CORRECTION 03R1 — АРХИТЕКТУРНЫЕ ИНВАРИАНТЫ (независимая проверка)

Метод: чтение кода review-поставки 03R1 + защищённых файлов H.3/H.2 +
исполнение независимых adversarial-кейсов и delivery-наборов
(03R/03/02/C01 + red-team 65). Инварианты не принимаются по отчётам
GLM — каждый подтверждён точкой кода и/или фактически исполненной
проверкой.

---

## B-1: закрытое происхождение AcceptedBarParity — СОБЛЮДЕН

* Конструктор закрыт приватным токеном `_ParityTrustToken` (review,
  строки 183–192, 419–460): identity-проверка `trust is not
  _PARITY_TRUST_TOKEN` → `PARITY_TRUST_TOKEN_INVALID`. Класс не
  экспортируется в `__all__`.
* Независимо исполнено: F04 — конструирование без токена и со свежим
  `object()` → отказ обоих вариантов. Red-team поставки RT-11/RT-12
  (5 вариантов токенов) — DETECTED.
* Полное provenance из шести identity-полей собирается ТОЛЬКО из
  реальных RuntimeEvent/DispatchOutcome в `_accepted_bar_parity`;
  defensive-валидация `_validated_parity_provenance` (строки 345–376).
* Самоподтверждение: `_parity_integrity_sha256` — детерминированный
  sha256 канонического JSON всех полей (строки 384–417).

## B-2: целостность наблюдения — СОБЛЮДЕН

* Иммутабельность: `__slots__` без `__dict__`, `__setattr__`/`__delattr__`
  отказывают (строки 511–524); read-only свойства.
* Корреляция ПЕРЕСЧИТЫВАЕТ дайджест при каждой сверке (код raise-точки
  PARITY_INTEGRITY_MISMATCH, строки ~1830–1840) — ин-плейс мутация
  любого поля, включая object.__setattr__, обнаруживается.
* Red-team RT-16/RT-17/RT-18/RT-19 (мутации, TOCTOU, slot-descriptor
  обход) — DETECTED; delivery-набор 03R (31 тест) зелёный.

## B-3: защита живого parity journal — СОБЛЮДЕН

* `_CARRIER_PROTECTED_ATTRS` (строки 791–795) включает `_parity`,
  `_certificates`, `_state`, `_document`, `_instance` + 6 identity-полей:
  обычное присваивание отказывает (`__setattr__`, строки 827–835).
  Независимо исполнено F06 (5 ключевых полей) + RT-23 (все 11).
* Слой 3 (object.__setattr__) — задокументированная честная граница;
  обнаруживается на корреляции (RT-20/RT-21/RT-22 — DETECTED).

## B-4: соответствие carrier и parity journal — СОБЛЮДЕН

* Авторитетный журнал: `correlate_delivery_report` требует, чтобы
  явно переданный `parity_records` совпадал хвостом с живым
  `carrier.parity_log` (те же объекты или бит-в-бит содержимое+дайджест)
  — `CORRELATION_PARITY_JOURNAL_MISMATCH` (докстринг строки 1557–1577).
* «Историческая» голова конкатенации — только через
  provenance-привязку подлинности каждой позиции; произвольные
  восстановленные данные не доверяются (`restore_trusted_parity`:
  schema + пересчёт дайджеста — `PARITY_RESTORE_*`).
* Red-team RT-24/RT-27/RT-28 (внешняя лента/элемент/пустая лента),
  RT-43/RT-44 (serialization tamper) — DETECTED.

## B-5: runtime witness — СОБЛЮДЕН (предмет поставки)

* Witness обязателен для ЛЮБОГО события (BAR — строки 1101–1108,
  non-BAR — 1121–1127) и выполняется ДО коммита контура.
* Полная 5-полевая связка last_event + events_processed (строки
  1246–1270); для BAR — 5 OHLCV last_bar (1271–1296).
* Независимо исполнено 28 негативных/позитивных кейсов witness-домена
  (A/B/C/D/F/G) — 0 обходов в scope; корреляция дополнительно сверяет
  последнее наблюдение с last_bar носителя И живого экземпляра
  (`CORRELATION_LAST_BAR_WITNESS_MISMATCH`, RT-10 — DETECTED).
* Новая остаточная граница (payload non-BAR) — AUD-IND-01, вне
  заявленного scope B-5 для журналов/сертификатов; зарегистрирована.

## B-6: correlation и multi-segment — СОБЛЮДЕН

* Multi-segment: конкатенация лент сегментов по сериализованным формам
  через `restore_trusted_parity` (schema+digest); «голова» без живого
  payload-witness — задокументированная граница (GAP-F1-C03R-04).
* Red-team RT-35…RT-40 (genuine restart, head mutation, swap,
  duplicate, delete, foreign head) — DETECTED/CONTROL_OK;
  delivery multi_segment/restore-наборы зелёные; независимый C05
  (restart parity, лента [3,4,5,6], побитовый паритет) — PASSED.
* Внешние ленты/эпохи/инструменты: RT-53/RT-54 — DETECTED.

## B-7: привязка сертификатов к carrier — СОБЛЮДЕН

* Каждый сертификат корреляции сверяется со всеми четырьмя
  identity-полями контура — `CORRELATION_CERTIFICATE_CARRIER_MISMATCH`
  (RT-29…RT-32: весь журнал/одна позиция/смешанный/все-чужие —
  DETECTED). Независимо: F03 (чужой outcome на observe) — REFUSED
  сертификацией.

## B-8: отсутствие ложного VERIFIED без реального parity comparison — СОБЛЮДЕН

* Ноль фактических сравнений (нет BAR-записей инструмента) — typed
  refusal `CORRELATION_NO_PARITY_COMPARISON` (докстринг строки
  1589–1593; raise-точка в коде подтверждена).
* Red-team RT-33/RT-34 (пустой DELIVERED-отчёт; только non-BAR записи)
  — DETECTED. Независимо: F05 (корреляция без отчёта) — REFUSED.

## Дополнительные инварианты (задание §7)

| Инвариант | Проверка | Статус |
|---|---|---|
| multi-segment | RT-35…RT-40 + delivery 03R multi_segment_restart + C05 | СОБЛЮДЕН |
| strict restore | restore-матрица delivery (RT-41/RT-42, CONTOUR_RESTORE_CURSOR_MISMATCH; строки 1370–1396) + C01-набор | СОБЛЮДЕН |
| serialization tamper | RT-43/RT-44/RT-45/RT-48 (as_dict/pickle/deepcopy) | СОБЛЮДЕН |
| crash-window (Option A, решение владельца OD-F1-C01-01) | C01-тесты: два раздельных коммита, окно не атомарно, рестарт — экземпляр ПЕРВЫМ, зеркальный курсор; автоматического восстановления НЕТ (D12/C05) | СОБЛЮДЕН (семантика Option A не изменена) |
| отсутствие автоматического восстановления/догоняющего продвижения | D12 (после reset — refusal, без «догона»); RT-09 (ручное завершение окна — штатный путь); код observe/restore без catch/fallback/repair | СОБЛЮДЕН |
| Stage E семантика не изменена | `exit_contracts/carriers/bar_progression.py` — protected SHA MATCH; gaps разрешены (§6.8.2); контур не доходит до gap-пути (fail-closed на наблюдении, строка 1059–1091); комментарии кода ссылаются на неизменный носитель | СОБЛЮДЕН |
| торры/LIVE/broker | scan review-копии: только safety-декларация в шапке; брокерских/live/order вызовов нет | СОБЛЮДЕН |

## Расширения scope НЕ обнаружено

Diff 03R → 03R1: только `_verify_runtime_witness` (расширение цикла
сравнения с 2 до 5 полей) + новый тест-файл + документы. Причина-словарь
(36), публичный API, порядок слоёв, семантика Stage E/H.3 — без
изменений. Архитектурные решения владельца (Option A, OD-10, границы
слоя 3, честные границы witness) сохранены.
