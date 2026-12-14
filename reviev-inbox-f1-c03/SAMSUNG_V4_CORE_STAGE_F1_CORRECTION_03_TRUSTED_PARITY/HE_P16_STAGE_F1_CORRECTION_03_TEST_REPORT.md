# HE-P16 STAGE F1 — CORRECTION 03 — TEST REPORT
## Протокол тестирования доверенного payload parity

База: HEAD b9767608d2e960d94ebd41c0d22230d59da863f3. Python 3.12.16,
pytest -q, Linux. Команда запуска новых наборов и per-package регрессии:
`bash scripts-подход из протокола F0 §4.6` — каждый набор запускался
РАЗДЕЛЬНО (коллизия basename test-модулей H2/H3). Фактический вывод
сохранён в HE_P16_STAGE_F1_CORRECTION_03_REGRESSION_LOG.txt.

---

## 1. Новый набор Correction 03

`historical_engine/tests/test_stage_f1_correction03_trusted_parity.py`
— **37 passed / 0 failed / 0 skipped**.

### 1.1 Маппинг на обязательные негативы ТЗ §9 (20 случаев)

| # ТЗ | Случай | Тест | Ожидаемый конкретный отказ |
| --- | --- | --- | --- |
| 1 | Присвоение публичного поля open | `test_c03_public_field_assignment_refused` (7 полей: 5 OHLCV + event_id + sequence) | AttributeError; наблюдение бит-в-бит исходное |
| 2 | Присвоение внутреннего поля _open | `test_c03_internal_field_assignment_refused` (_open, _event_id) | AttributeError |
| 3 | Присвоение КАЖДОГО другого OHLCV-поля через внутренний атрибут | `test_c03_internal_ohlcv_mutation_detected_by_correlation` (параметризовано high/low/close/volume/open через object.__setattr__) | `PARITY_INTEGRITY_MISMATCH` в корреляции; VERIFIED недостижим |
| 4 | Изменение backing storage | `test_c03_backing_storage_absent_and_new_attributes_refused` (vars → TypeError; новый атрибут/удаление/несуществующий слот → AttributeError) | AttributeError/TypeError |
| 5 | Создание произвольного AcceptedBarParity с совпадающими event_id/sequence | `test_c03_public_construction_refused` (без токена → TypeError; None/строка/СВЕЖИЙ экземпляр приватного класса → отказ) | `PARITY_TRUST_TOKEN_INVALID` |
| 6 | Передача поддельного объекта через parity_records | `test_c03_forged_foreign_object_via_parity_records_refused` | `CORRELATION_PARITY_COVERAGE_MISMATCH` |
| 7 | Объект правильного типа, но с другим OHLCV (все ID согласованы) | `test_c03_right_type_with_matching_ids_but_wrong_ohlcv_detected` | `PARITY_INTEGRITY_MISMATCH` |
| 8 | Перестановка двух наблюдений | `test_c03_swap_two_observations_refused` | `CORRELATION_PARITY_COVERAGE_MISMATCH` |
| 9 | Дублирование наблюдения | `test_c03_duplicated_observation_refused` | `CORRELATION_PARITY_COVERAGE_MISMATCH` |
| 10 | Удаление одного наблюдения | `test_c03_removed_observation_refused` | `CORRELATION_PARITY_COVERAGE_MISMATCH` |
| 11 | Подмена между разными инструментами | `test_c03_cross_instrument_substitution_refused` (РЕАЛЬНЫЙ двухинструментальный прогон) | `CORRELATION_PARITY_COVERAGE_MISMATCH` (+ позитивный контроль обоих контуров) |
| 12 | Подмена между разными stream_epoch | `test_c03_cross_stream_epoch_substitution_refused` (РЕАЛЬНЫЙ прогон эпохи 2: reset→initialize→activate) | `CORRELATION_PARITY_COVERAGE_MISMATCH` (оба направления + позитивный контроль) |
| 13 | Подмена между разными execution_run_id | `test_c03_cross_execution_run_substitution_refused` (РЕАЛЬНЫЙ второй прогон с иным run id) | `CORRELATION_PARITY_COVERAGE_MISMATCH` |
| 14 | Повторное использование наблюдения из другого прогона | `test_c03_cross_execution_run_substitution_refused` (точечная замена позиции + полная подмена лент) | `CORRELATION_PARITY_COVERAGE_MISMATCH` |
| 15 | Подмена наблюдения после восстановления | `test_c03_restore_refuses_tampered_serialization` (подмена OHLCV и provenance полей сериализованной формы) | `PARITY_RESTORE_INTEGRITY_MISMATCH`; схема/версия/ключи/не-hex → `PARITY_RESTORE_SHAPE_INVALID` |
| 16 | Наблюдение с некорректными OHLCV | `test_c03_observation_with_invalid_ohlcv_refused` (bool/NaN/±Inf/строка) | `PARITY_INTEGRITY_MISMATCH` |
| 17 | Подмена одного поля при сохранении всех идентификаторов | `test_c03_single_field_substitution_with_matching_ids_refused` | `PARITY_INTEGRITY_MISMATCH` |
| 18 | Пустая лента при наличии сертификатов | `test_c03_empty_tape_with_certificates_refused` | `CORRELATION_PARITY_COVERAGE_MISMATCH` |
| 19 | Полная корректная лента после штатного прогона | `test_c03_positive_full_tape_after_real_run_verified` (+ provenance == сертификату == контуру по 6 полям; дайджест пересчитан) | `payload_parity="VERIFIED"`; сводка детерминирована |
| 20 | Корректная корреляция после мульти-сегментного restore | `test_c03_multi_segment_restore_with_serialized_tape_verified` (сериализованный сегмент 1 + живой сегмент 2) | `VERIFIED`; подменённая форма → `PARITY_RESTORE_INTEGRITY_MISMATCH`; подмена volume записи сегмента → `CORRELATION_PAYLOAD_MISMATCH` |

### 1.2 Дополнительные тесты (сверх списка ТЗ)

| Тест | Что доказывает |
| --- | --- |
| `test_c03_provenance_tampering_detected_even_with_matching_ohlcv` | Дайджест покрывает provenance (не только OHLCV) |
| `test_c03_restore_refuses_non_mapping_and_invalid_values` | Restore fail-closed: не-Mapping, bool/NaN/±Inf/строка, bool sequence |
| `test_c03_observation_exists_only_after_accepted_event` | Отказное событие (чужой инструмент, H3_REJECTED) не создаёт ни сертификата, ни наблюдения; typed refusal `SINK_OUTCOME_SHAPE_INVALID` |
| `test_c03_progression_state_matches_certificates` | §10: progression state соответствует ленте (count/last_bar) |

Все негативные тесты проверяют ИМЕННО невозможность получить VERIFIED:
каждый фиксирует конкретный reason_code из закрытого словаря
(не «любое исключение»), а негативы по наблюдениям имеют позитивные
контроли (подлинная лента того же прогона — VERIFIED).

## 2. Адаптации существующих F1-тестов (минимальные, задокументированы)

| Файл | Адаптация | Сохранность смысла |
| --- | --- | --- |
| test_stage_f1_correction02_payload_parity.py | helper `_capture`: + provenance-атрибуты SimpleNamespace + SyntheticOutcome (фабрика усилена — полное provenance из реальных объектов); заголовок файла дополнен пометкой адаптации | 31/31 тест C02 проходят без изменения asserts; defensive-слой PARITY_PAYLOAD_INVALID сохранён |
| test_stage_f1_import_boundaries.py | allowlist carrier_integration: + hashlib, json (stdlib, детерминированы) с комментарием-обоснованием | Все остальные правила AST-теста без изменений |
| test_stage_f1_carrier_runtime.py | Закрытый словарь 25 → 31 (прецедент C02: 22 → 25) | Проверка отказа на неизвестном коде сохранена |

## 3. Полный per-package регрессионный прогон (фактические числа)

```
historical_engine/tests:                                     723 passed  (686 baseline + 37 новых)
Samsung_V4_STAGE_H3/.../tests:                               150 passed
Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests:               159 passed, 1 skipped
exit_contracts/tests:                                        445 passed
exit_glue/tests:                                             85 passed
runtime_orchestration/tests:                                 85 passed
virtual_execution/tests:                                     312 passed
virtual_position/tests:                                      207 passed
decision_engine/tests:                                       180 passed
decision_stream/tests:                                       62 passed
signal_interpretation/tests:                                 53 passed
risk_gate/tests:                                             93 passed
audit_ledger/tests:                                          1 failed, 144 passed   (см. §4)
execution_audit_glue/tests:                                  54 passed, 3 warnings
verification/h7_5_gate2_pre/tests:                           89 passed
verification/h7_6_r2:                                        108 passed, 9 skipped
verification/h7_6_r3:                                        259 passed, 11 skipped
verification/h7_6_r4:                                        218 passed, 5 skipped
verification/h7_6_r5:                                        128 passed, 7 skipped
verification/h7_6_r6:                                        106 passed, 2 skipped
verification/h7_6_r7:                                        82 passed, 1 skipped
verification/h7_6_r8:                                        39 passed
--------------------------------------------------------------------------------------------
ИТОГО:                                                       3820 passed / 36 skipped / 1 failed
```

Примечание: Correction 02 сообщала 3745 passed / 36 skipped (отчёт
GLM, не независимо подтверждён владельцем); количество skipped (36)
совпадает с фактическим прогоном этой поставки. Разница passed
объясняется составом наборов и новыми тестами; фактические числа
поставки Correction 03 — выше, без округлений.

## 4. Единственный отказ регрессии — ПРЕДСУЩЕСТВУЮЩИЙ (не от Correction 03)

`audit_ledger/tests/test_group_g_boundaries_ast.py::
test_G6_package_composition` — AST-тест состава пакетов
audit_ledger (AssertionError на наборе имён модулей пакета).

Доказательство предсуществования: `git stash` (все изменения
Correction 03 сняты) → тот же тест на ЧИСТОМ baseline
b9767608 — **1 failed** (идентично); `git stash pop` — изменения
возвращены. Тест выходит за периметр поставки (пакет audit_ledger не
изменялся ни одним файлом — см. SHA256_MANIFEST). Фиксируется владельцу
как отдельное наблюдение базовой линии, НЕ как регрессия Correction 03.

## 5. Что НЕ запускалось

* `candidate/tests` — НЕ входит в протокол regression suite
  Correction 02 (в его REGRESSION_LOG отсутствует); прямой запуск
  даёт `ModuleNotFoundError: No module named 'main'` (legacy-набор
  предыдущих стадий, собственный способ запуска). Зафиксировано
  честно: не запускался как часть регрессии этой поставки.
* Никакие тесты не были пропущены выборочно из стандартных наборов:
  каждый набор запускался целиком (`pytest -q`), фактические строки
  вывода — в REGRESSION_LOG.

## 6. Соответствие критериям ТЗ §16

| Критерий | Подтверждение |
| --- | --- |
| Штатный путь создания доказан | §1.1 п.19, `test_c03_positive_full_tape_after_real_run_verified`, `test_c03_observation_exists_only_after_accepted_event` |
| Поддельное наблюдение не проходит | T1/T5/T6/T7 (§1.1) |
| Мутация невозможна/обнаруживается | T2/T3/T4/T5 + дайджест |
| Перестановка/повторное использование/неполнота | T8–T10, T13/T14 |
| Restore работает | T15/T16/T20 (сериализованная лента сегмента 1) |
| Все 5 OHLCV проверяются | Сохранено C02 + позитив 19 (5×5 сравнений) |
| VERIFIED только после полной проверки | Инвариант вердикта (THREAT_MATRIX §3) |
| Защищённые byte-identical | 26/26 PASS (SHA256_MANIFEST) |
| Регрессия без новых ошибок | §3–§4 (единственный отказ предсуществующий) |
