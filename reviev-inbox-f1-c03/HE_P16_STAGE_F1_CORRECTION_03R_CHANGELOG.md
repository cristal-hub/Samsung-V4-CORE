# HE-P16 STAGE F1 — CORRECTION 03R — CHANGELOG
## Полный список изменений и причина каждого

Дата: 2026-12-14. Базис: рабочее дерево C02 на HEAD
`0ccbfe98859cfc7f4a2941e2ca37f8cb779affff`; архитектура Correction 03
(review-inbox) принята как проверенная основа после повторной проверки
(полный набор её тестов зелёный на изолированной копии; собственные
PoC B-1…B-8 воспроизведены для установления фактического статуса).

---

## historical_engine/carrier_integration.py

| # | Изменение | Причина |
|---|---|---|
| 1 | Шапка модуля: блок «CORRECTION 03R» (e–к) — witness, авторитетный журнал, identity сертификатов, ноль сравнений, фабрика | §11.1 задания: документация на месте; честные границы |
| 2 | `CARRIER_INTEGRATION_REASON_CODES` +5 кодов: `PARITY_RUNTIME_WITNESS_MISMATCH`, `CORRELATION_LAST_BAR_WITNESS_MISMATCH`, `CORRELATION_CERTIFICATE_CARRIER_MISMATCH`, `CORRELATION_PARITY_JOURNAL_MISMATCH`, `CORRELATION_NO_PARITY_COMPARISON` (31→36) | §6.1 задания: каждый новый отказ — стабильный reason code; закрытый словарь, прежние коды не менялись |
| 3 | Defensive-валидация payload выделена в `_validated_parity_bar_values(event_id, payload)` (семантика `PARITY_PAYLOAD_INVALID` прежняя) | разделение defensive-слоя и типовых гвардов; сохранение defensive-тестов C02 при усилении фабрики (Q5) |
| 4 | `_accepted_bar_parity`: гварды `isinstance(event, RuntimeEvent)` / `isinstance(outcome, DispatchOutcome)` (`SINK_EVENT_NOT_RUNTIME_EVENT` / `SINK_OUTCOME_SHAPE_INVALID`) | рекомендация аудита T2.5/Q5; повышение стоимости обхода; наблюдение строится только из реальных объектов |
| 5 | Новый `BarProgressionCarrierRuntime.__setattr__`-гвард: 11 защищённых полей отказывают обычное присваивание; внутренние записи переведены на `object.__setattr__` (init, транзакционный коммит observe, строгий restore) | закрытие B-4 «защита carrier от произвольной замены журнала»; слой 1–2; честная граница слоя 3 задокументирована |
| 6 | Новый `_verify_runtime_witness(event, *, bar_payload)`: committed-состояние экземпляра обязано подтвердить обработку ИМЕННО этого события (last_event/cursor) и (BAR_CLOSED) равенство `last_bar` ↔ payload по 5 OHLCV; отказ `PARITY_RUNTIME_WITNESS_MISMATCH` | закрытие B-5 (главный дефект): связка «runtime processed A → observation A»; исключение «processed A → observation B» при совпадающей trace-identity |
| 7 | `observe_accepted`: witness вызывается для BAR_CLOSED после сертификации до снятия наблюдения; для не-барных — перед коммитом (bar_payload=False) | порядок слоёв отказа (trace-bind → payload-bind); self-review: подмена не-барного observe |
| 8 | `correlate_delivery_report`: (а) refusal `CORRELATION_NO_PARITY_COMPARISON` при пустом сравниваемом объёме; (б) pre-loop per-position cert↔carrier identity (4 поля) → `CORRELATION_CERTIFICATE_CARRIER_MISMATCH`; (в) хвост-соответствие явного `parity_records` живому журналу → `CORRELATION_PARITY_JOURNAL_MISMATCH`; (г) witness последнего бара против носителя и живого экземпляра → `CORRELATION_LAST_BAR_WITNESS_MISMATCH` | закрытие B-8, B-7, B-4, B-5/B-6 (корреляционная сторона) |
| 9 | Шаг привязки корреляции: getattr-устойчивые чтения event_id/sequence; сообщение без `repr` объекта | self-review: обходные объекты (object.__new__) — typed refusal вместо случайного AttributeError |
| 10 | Шаг 2a: точная проверка `type(observation) is AcceptedBarParity` + getattr-устойчивое чтение `_trust` | закрытие подмены свойств через наследование; B-1 матрица |
| 11 | Шаг 2b: getattr-устойчивое чтение `_integrity_sha256` | тот же класс обходов |
| 12 | Сводка: `parity_journal_source`, `parity_journal_tail_verified`, `parity_runtime_witness` (детерминированные диагностические поля) | §11.8: проверяемость модели доверия; не влияют на исход |

## historical_engine/tests/test_stage_f1_carrier_runtime.py

| # | Изменение | Причина |
|---|---|---|
| 13 | `test_f1_reason_codes_closed_dictionary`: 31→36 + перечень новых кодов 03R | закрытый словарь расширен; assertion документа «состав словаря» обновлён с документацией на месте (единственное изменение этого файла) |

## historical_engine/tests/test_stage_f1_correction02_payload_parity.py

| # | Изменение | Причина |
|---|---|---|
| 14 | `_capture`: вызывает `_validated_parity_bar_values` вместо фабрики (документировано на месте) | фабрика теперь требует реальные типы; defensive-смысл тестов (PARITY_PAYLOAD_INVALID на malformed payload) сохранён |
| 15 | `test_c02_parity_capture_positive_returns_raw_values`: позитив собирается из РЕАЛЬНЫХ RuntimeEvent+DispatchOutcome; добавлены проверки provenance | соответствие гвардам фабрики; усиление позитивного контроля |

## historical_engine/tests/test_stage_f1_import_boundaries.py

| # | Изменение | Причина |
|---|---|---|
| 16 | Allowlist + `hashlib`, `json` (наследование C03, документировано в файле) | дайджест самоподтверждения — детерминированные stdlib-примитивы; запрещённые модули не добавлялись |

## historical_engine/tests/test_stage_f1_correction03_trusted_parity.py

| # | Изменение | Причина |
|---|---|---|
| 17 | Перенесён из поставки C03 БЕЗ изменений | архитектура C03 принята как базис 03R после повторной проверки (§27 тестов зелёных на 03R); рабочий C02-дерев не содержал файл |

## historical_engine/tests/test_stage_f1_correction03r_trusted_parity.py

| # | Изменение | Причина |
|---|---|---|
| 18 | НОВЫЙ файл: 31 тест — witness (позитив/подмена/5 полей/stale/reset/не-бар/слои), корреляционный witness, B-4 (гвард, внешняя лента, идентичное содержимое), B-7 (весь/один/смешанный), B-8 (пустой/не-барный/полный), hardening (фабрика/object.__new__/подкласс/pickle/посторонние атрибуты), мульти-сегмент (контроль/голова), restore-матрица | §6 задания: регрессионные и adversarial-тесты с точными reason codes |

## Корневые документы (НОВЫЕ)

| Файл | Назначение |
|---|---|
| `HE_P16_STAGE_F1_CORRECTION_03R_IMPLEMENTATION_REPORT.md` | §11.1 |
| `HE_P16_STAGE_F1_CORRECTION_03R_TEST_REPORT.md` | §11.2 |
| `HE_P16_STAGE_F1_CORRECTION_03R_TRUST_MODEL.md` | §11.3 |
| `HE_P16_STAGE_F1_CORRECTION_03R_RED_TEAM_REPORT.md` | §11.4 (57 кейсов, генерирован из фактического JSON) |
| `HE_P16_STAGE_F1_CORRECTION_03R_SELF_REVIEW.md` | §11.5 |
| `HE_P16_STAGE_F1_CORRECTION_03R_PROTECTED_SHA_AUDIT.txt` | §11.6 (до+после) |
| `HE_P16_STAGE_F1_CORRECTION_03R_SHA256_MANIFEST.txt` | §11.7 (манифест поставки) |
| `HE_P16_STAGE_F1_CORRECTION_03R_ACCEPTANCE_MATRIX.md` | §11.8 |
| `HE_P16_STAGE_F1_CORRECTION_03R_REMAINING_GAPS.md` | §11.9 |
| `HE_P16_STAGE_F1_CORRECTION_03R_CHANGELOG.md` | §11.10 (этот файл) |
| `HE_P16_STAGE_F1_CORRECTION_03R_REGRESSION_LOG.txt` | фактический журнал финального per-package прогона |

## HE_P16_STAGE_F1_GAP_REGISTER.md

| # | Изменение | Причина |
|---|---|---|
| 19 | Аддитивная запись: GAP-F1-C02-01 → RESOLVED (Correction 03, наследуется 03R) + новые GAP-F1-C03R-01…04 (durable-журнал, происхождение при идентичных данных, слой 3, голова-witness) | §11 задания: обновление gap register в разрешённой зоне; без редактирования принятых решений |

## НЕ изменено (сознательно)

* `HE_P16_STAGE_F1_OWNER_DECISION_REGISTER.md` — 03R не создаёт новых
  решений владельца; принятые решения (OD-F1-C01-01 A, F0-OD-B/C/A)
  сохранены без правок.
* Все защищённые файлы (26), `event_certification.py`,
  `event_driver.py`, Stage E carrier, H.2/H.3, composition, wiring,
  runtime_orchestration — побитно идентичны baseline (26/26 PASS).
* Ни один существующий тест не удалён и не ослаблен.
