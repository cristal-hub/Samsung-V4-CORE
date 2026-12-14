# HE-P16 STAGE F1 — README ДЛЯ ВЛАДЕЛЬЦА
# Поставка Stage F1 (event certification + bar progression integration) +
# CORRECTION 01 (аудит трёх замечаний) + CORRECTION 02 (решение A + payload parity)

**Статус:** ВЫПОЛНЕНО И ПРОВЕРЕНО. Коммит/пуш/PR/merge НЕ выполнялись (по ТЗ) — файлы
кладутся владельцем в репозиторий вручную.

**История HEAD:**

| Этап | HEAD на момент выполнения |
|---|---|
| Stage F1 (поставка) | `a747ab68dcf0587df845b9db629cc23011b76a26` (baseline, историческое) |
| Correction 01 | тот же baseline `a747ab68…` (не менялся) |
| Correction 01 (загрузка владельцем) | коммиты `2b43e6874c944352d2596aa849b66298591c4e3c` + `237f82df03a3c8516d63807ad1766741adfdf70e` |
| Correction 02 (проверка и поставка) | `237f82df03a3c8516d63807ad1766741adfdf70e` (проверен fetch'ем перед началом; совпадает с заданием) |

## Correction 02 — кратко (полное: HE_P16_STAGE_F1_CORRECTION_02_REPORT.md)

1. **Решение владельца OD-F1-C01-01 — ACCEPTED, ВАРИАНТ A** — неатомарность
   двух коммитов принята как граница F1; атомарность нигде не заявляется;
   crash-window — fail-closed; авто-repair/догоняющее продвижение/молчаливое
   принятие доказаны отсутствующими (6 новых тестов DA-01…DA-06).
2. **Payload parity — ДОКАЗАНА И РЕАЛИЗОВАНА** (была заявлена без механизма —
   GAP-F1-C01-02 RESOLVED): `AcceptedBarParity` + сравнение ВСЕХ ПЯТИ
   OHLCV-полей в `correlate_delivery_report` (строго, без округления/допусков);
   31 новый тест (`test_stage_f1_correction02_payload_parity.py`).
3. **HEAD metadata**: исторические baseline SHA помечены историческим
   контекстом; актуальные значения — в документах Correction 02.
4. **Регрессия:** 3745 passed + 36 skipped + 0 failed (22 набора) +
   candidate 549/35/9 (пре-существующее, РОВНО как F0/C01).
5. **Защищённые файлы:** 26/26 byte-identical до и после.

## Состав поставки (9 файлов, все НОВЫЕ; ни один существующий файл не изменён)

```
historical_engine/event_certification.py                     # доверенный producer (F0-OD-B)
historical_engine/carrier_integration.py                     # контур носителя + sink HE-2 + корреляция (F0-OD-C/C1)
historical_engine/tests/stage_f1_fixtures.py                 # детерминированные фабрики [FIXTURE]
historical_engine/tests/test_stage_f1_import_boundaries.py   # 16 тестов: AST-границы + монополия producer'а
historical_engine/tests/test_stage_f1_certification.py       # 20 тестов: связка DispatchOutcome<->RuntimeEvent + adversarial
historical_engine/tests/test_stage_f1_carrier_runtime.py     # 16 тестов: атомарность/согласованность
historical_engine/tests/test_stage_f1_restore_tampering.py   # 15 тестов: строгий restore + tampering
historical_engine/tests/test_stage_f1_delivery_correlation.py# 17 тестов: пропуски/лишние/identity/останов
historical_engine/tests/test_stage_f1_driver_end_to_end.py   # 3 теста: полная цепочка §15, детерминизм, рестарт
HE_P16_STAGE_F1_IMPLEMENTATION_REPORT.md                     # отчёт реализации (карта цепочки, границы, решения)
HE_P16_STAGE_F1_TEST_MATRIX.md                               # выполненная матрица T-01..T-12 + новые гейты
HE_P16_STAGE_F1_REGRESSION_LOG.txt                           # полный per-package regression (3699+36)
HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt                    # аудит защищённых файлов: 26 PASS / 0 FAIL
HE_P16_STAGE_F1_SHA256_MANIFEST.txt                          # SHA-256 всех файлов поставки
README.md                                                    # этот файл
```

## Как проверить владельцу (воспроизведение)

```
# 1. Хэши поставки
sha256sum -c HE_P16_STAGE_F1_SHA256_MANIFEST.txt            # из корня распакованной поставки

# 2. Аудит защищённых файлов против baseline (пути — от корня репозитория)
#    (список/хэши baseline — work/f1_audit/baseline_sha256.txt из рабочей копии)

# 3. Только F1-набор
python -m pytest historical_engine/tests/test_stage_f1_import_boundaries.py \
  historical_engine/tests/test_stage_f1_certification.py \
  historical_engine/tests/test_stage_f1_carrier_runtime.py \
  historical_engine/tests/test_stage_f1_restore_tampering.py \
  historical_engine/tests/test_stage_f1_delivery_correlation.py \
  historical_engine/tests/test_stage_f1_driver_end_to_end.py -q
# ожидание: 87 passed

# 3a. Correction 02 (новые наборы)
python -m pytest historical_engine/tests/test_stage_f1_correction02_payload_parity.py \
  historical_engine/tests/test_stage_f1_correction02_decision_a.py -q
# ожидание: 37 passed

# 4. Полный per-package regression (наборы запускаются РАЗДЕЛЬНО; см. REGRESSION_LOG)
# ожидание суммарно: 3745 passed, 36 skipped, 0 failed (см. C02_REGRESSION_LOG)
# candidate — отдельно документированным обходом: 549 passed / 35 skipped / 9 failed (пре-существующее)
```

## Ответы на шесть спец-пунктов аудита

Кратко — здесь; подробно с именами тестов — `HE_P16_STAGE_F1_IMPLEMENTATION_REPORT.md` §4.

1. **Связка DispatchOutcome ↔ RuntimeEvent**: producer требует РОВНО ОДНУ запись
   append-only журнала экземпляра с ПОЛНЫМ набором журнальных полей
   (event_id, sequence, event_type, event_time, source, epoch, state_version_after ==
   outcome.state_version_after) — исход привязан к ТЕМ ЖЕ САМЫМ событием, а не к
   «похожей записи»; рукотворный исход без записи и подмены event_time/source — отказ.
2. **Producer не обходится**: токен конструирования сертификата в production-коде
   всей поставки существует ТОЛЬКО в producer'е (AST-скан 12 пакетов); импорт/вызов —
   только в carrier_integration; альтернативных фабрик нет (статически и динамически).
3. **Атомарность/согласованность**: каждый принятый event коммитится ОДНИМ
   with_committed_event вместе с persisted-формой носителя; после каждого события
   blocks == строгий restore == лента; любой отказ observe оставляет состояние
   побитово тем же; курсор контура зеркалит реальный экземпляр.
4. **Strict restore и tampering**: штамп H.2 (state/identity tamper → StateIntegrityError),
   статус/identity/эпоха/якорь — точные равенства; пере-штампованная подмена курсора
   ловится зеркалом курсора живого экземпляра; пере-штампованная подмена счётчика
   носителя (честная граница) ловится пост-фактум корреляцией; частичный restore невозможен.
5. **Корреляция**: пропуски («пропущенные сертификаты»), лишние («лишние»), run/epoch,
   позиционные event_id/sequence/instrument/epoch/event_type, STOPPED-отчёты
   (подмена и РЕАЛЬНО остановленный прогон), несогласованные счётчики, расхождение
   носителя с лентой — все случаи дают типизированный отказ; позитивный случай
   (1 и 2 инструмента) — CORRELATED с побитовым совпадением ленты и записей отчёта.
6. **Защищённые файлы**: 26 PASS / 0 FAIL против baseline SHA-256; git: 0 модификаций
   отслеживаемых файлов, HEAD неизменен.

## Честные границы (не выдавать за большее; дополнено Correction 02)

* Контур держит СОБСТВЕННЫЙ RuntimeState (один block_instance_id); живое состояние
  экземпляра не модифицируется; PositionContextWiring не подключён (F2);
* атомарность пары коммитов runtime↔carrier НЕ обеспечена и НЕ заявляется
  (OD-F1-C01-01 ACCEPTED вариант A); атомарность — только ВНУТРИ контура;
  crash-window — допустимая граница (fail-closed restore; без авто-repair);
* certification — контракт доверия, НЕ криптография (граница задокументирована
  в producer'е и тестах; сужена технически: монополия + AST + перекрёстная сверка);
* лента сертификации и лента parity-наблюдений после restore начинаются заново
  (сегменты конкатенируются для корреляции логического прогона;
  без явных parity-наблюдений корреляция fail-closed);
* payload parity покрывает сертификационный объём producer'а (BAR_CLOSED
  данного инструмента; non-BAR события вне parity);
* DeliveryRecord не несёт runtime_instance_id — поуровневая сверка по run-level
  execution_run_id отчёта;
* будущий durable persistence обязан сохранять пару (RuntimeInstance,
  carrier state) одной согласованной durable-записью (требование решения A).

## Безопасность

READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS /
NO REAL MONEY / NO BROKER EXECUTION. Только stdlib + принятые публичные API;
детерминизм (без wall-clock/случайности/сети); никаких изменений стратегии,
порогов, фильтров, защищённых поверхностей.
