# HE-P17 — DETERMINISM REPORT (воспроизводимость, §10)

**База:** ea4aff79. Интерпретатор: 3.12.16 (цель задания 3.11 — NOT RUN, недоступен в среде; факт фиксирует и runner).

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
