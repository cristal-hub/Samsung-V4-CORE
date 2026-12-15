# HE-P17 — DETERMINISM REPORT (воспроизводимость, §10)

**ОБНОВЛЕНО R1:** база поставки в main — `3d8b3e6f0db377e0f0c7a8ab97cf65651eb56c5c`. Результаты воспроизводимости сохранены; добавлено §6 — качество сравнения (категориальная разметка §13 задания R1). Результаты прежней серии получены на базе ea4aff79; после R1-исправлений тестов детерминизм переподтверждён исполнением D1–D5 (полный regression PASS ×2).

## 1. Полный набор входов, влияющих на результат

| Вход | Владелец | Детерминизм |
|---|---|---|
| Исторические данные | CSV файлы (sha256 в manifest) | content-hash |
| Идентификаторы событий | InMemoryBarSource: sha256(instrument_id|run_id|epoch)+seq | детерминирован |
| Sequence | 1..N источника | детерминирован |
| Временные метки | данные (parse_event_time) | из данных |
| Конфигурация | VirtualRunConfig (frozen; run_spec_sha256 бит-в-бит для инструментов) | каноническая |
| Версии компонентов | assembler_version, config_hash, passport_sha256 (RunIdentity) | фиксируются |
| Версия контрактов | schema_version (dataset/result/audit policy sha256) | фиксируются |
| Параметры виртуального исполнения | ExecutionConfig (config_sha256), PositionOperationPolicy | канонические |
| Начальное состояние | новая сборка на прогон; ledger RECOVERED_EMPTY | явное |
| Порядок обработки | план (parse_event_time, FIGI); G-1/G-2 merge | детерминирован |

Недетерминированных входов в business-результат НЕ существует (D5: закрытый набор полей DeliveryReport; result без wall-clock полей).

## 2. Серия независимых запусков (фактические прогоны)

Полный production-pipeline (2 инструмента × 12 баров = 24 события; run_id=run_hep17_e2e_01) через VirtualHistoryRunner + finalize_audit + HE-4 collect:

| Серия | Условие | Сравнение | Результат |
|---|---|---|---|
| 3 последовательных запуска (repeat=3, один процесс, НОВЫЕ сборки) | /home/z/my-project/work/hep17_det/run1 | payload результата (canonical) | IDENTICAL (bit-in-bit) |
| 2 запуска после нового создания процесса | run2 (новый process) | snapshot.json | BYTE-IDENTICAL (sha256 9e2301a47e1a1309…) |
| 2 запуска, одинаковые данные в РАЗНЫХ временных каталогах | run3 (другой каталог, новый process) | snapshot.json | BYTE-IDENTICAL |
| Перестановка порядка spec'ов инструментов | тест D3 | dataset_sha256 + DeliveryReport | IDENTICAL |
| Пересбор результата без перезапуска pipeline | тест D4 | result_sha256 | IDENTICAL |

Сравненные величины (в snapshot): количество принятых/доставленных событий (24/24), порядок событий (DeliveryReport.events), счётчики обработанных, orders/fills (0/0 — audit-only), состояния позиций (FLAT×2), итоговый результат (HistoricalRunResult payload), Audit Ledger (chain_count=144, chain VERIFIED, checkpoint audit_sha256), provenance (RunIdentity, dataset_sha256), контрольные хеши (result_sha256, journal digests всех 5 слоёв, decision journal digest, coordinator watermark/state).

Результат: **идентичны бит-в-бит во всех сериях** (VERIFIED; evidence: reproducibility_manifest.json — sha256 трёх snapshot равны).

## 3. Допустимые недетерминированные поля

- В business-результате их нет. Тест D5: закрытый состав полей DeliveryReport (16 полей, все — данные/статусы/исторические метки); канонический result не содержит wall-clock (проверка запрещённых имён в payload).
- Диагностическое время выполнения существует ТОЛЬКО вне business-результата: duration в JSON-отчёте regression runner (отчёт прогона, не результат движка); run_timestamp'ы регрессии. Они отделены и НЕ удалялись ради хешей (никаких правок runner — он protected).
- created_at_utc параметров (FIXED_CREATED_AT) — фиксируемое владельцем поле профиля, входит в identity байт-в-бит; в тестах зафиксировано константой.

## 4. Reproducibility manifest

`evidence/reproducibility_manifest.json` (schema he_p17_reproducibility_manifest_v1): base HEAD (== ea4aff79, флаг совпадения), версии (Python факт/цель), состав новых файлов, SHA-256 всех артефактов (snapshots run1/run2/run3, failure injection, perf, baseline/run1/run2 regressions) и сводка вердиктов детерминизма.

## 5. Тестовое закрепление

TEST-VERIFIED: historical_engine/tests/test_hep17_determinism.py (D1..D5, 5 тестов — в regression suite). Граница: Windows-специфичных недетерминизмов в историческом движке нет (чистый Python + stdlib; OS-независимые операции); проверка на Windows — NOT RUN (платформа недоступна, по аналогии с R1.4 acceptance границей).

## 6. Качество сравнения (добавлено R1, §13 задания): категориальная разметка

Что именно сравнивается в тестах детерминизма (каждая категория — отдельная строка; НИ ОДНО бизнес-поле не исключено из сравнения):

| Категория (§13) | Что сравнивается | Тест | Как |
|---|---|---|---|
| Business output | DeliveryReport (все 16 полей, включая счётчики/статусы) и полный канонический result payload | D1 (dataclasses.asdict(report)), D2 (result_payload + json.dumps sort_keys) | полное равенство структур |
| Event ordering | DeliveryReport.events — порядок записей (event_time, sequence, FIGI tie-break) входит в равенство asdict(report) | D1/D3 | полное равенство (порядок — часть структуры) |
| Provenance | dataset_sha256, RunIdentity-поля (definition_sha256/profile_hash/config_hash/passport_sha256/…) внутри result payload | D2/D5 + S20 | равенство хешей/полей |
| Audit chain | chain count, checkpoint audit_sha256, дайджесты всех 5 layer-журналов | D1 (checkpoint_audit_sha256, journal_digests) | бит-в-бит хеши |
| Execution state | execution_statistics внутри result payload (orders_created=0/fills=0 — audit-only), journal digest EXECUTION-слоя | D1/D2 | равенство; отдельные fills-объекты в контуре не создаются (G02) — детерминизм VirtualFill/VirtualPosition в историческом прогоне НЕ заявляется (NOT APPLICABLE) |
| Diagnostic timestamps | в business-результате отсутствуют (D5 — закрытый набор 16 полей + запрет имён wall_clock/system_time/created_at_utc/timestamp_utc/processing_wall в result payload) | D5 | отсутствие проверяется, а не исключение из сравнения |
| Runtime metrics | duration/память — ТОЛЬКО в JSON-отчёте regression runner (вне business-результата, вне движка) | — (не сравниваются с движком) | отделены документированно; из хешей ничего не исключалось |

Правила §13 соблюдены:
- бизнес-поля НЕ исключались из хеша ради совпадения (result_sha256 = canonical_sha256(payload БЕЗ самого поля result_sha256) — это контракт ATD-9, поле хеша по определению не входит в само себя; проверено D4 независимым пересчётом);
- реальные различия НЕ нормализуются: сравнения — полное структурное равенство (==), без нормализаций/фильтраций полей;
- исключённых полей нет ни в одном тесте D1–D5 (кроме самого поля result_sha256 при пересчёте формулы — контракт, документировано);
- детерминизм ДОКАЗАН для audit-only pipeline исторического контура: объекты VirtualFill/VirtualPosition apply в историческом прогоне не создаются (G02), поэтому детерминизм fills НЕ заявляется;
- результат прежней серии (snapshot 9e2301a47e1a1309…, VERIFIED) относится к audit-only pipeline — именно так и интерпретируется.
