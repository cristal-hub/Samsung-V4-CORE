# HE-P16 STAGE F1 — CORRECTION 03R — ACCEPTANCE MATRIX
## Требование → реализация → тест → результат → статус

Дата: 2026-12-14. Все «Результат» подтверждены фактическими прогонами
(finaльный per-package лог + red-team JSON). Файл реализации =
`historical_engine/carrier_integration.py`, если не указано иное.

---

## 1. Обязательные обходы B-1…B-8

| # | Требование | Реализация | Тест | Red-team | Результат | Статус |
|---|---|---|---|---|---|---|
| B-1 | публичное создание доверенного observation невозможно; typed refusal; обходы через наследование/фабрики/повторное использование закрыты | `PARITY_TRUST_TOKEN_INVALID` (identity-токен); гварды фабрики; точный тип в корреляции | `test_c03_public_construction_refused` (C03), `test_c03r_factory_requires_real_types`, `test_c03r_subclass_property_shadowing_refused` | RT-11, RT-12, RT-13, RT-14, RT-51 | TypeError/UNTRUSTED на всех путях; VERIFIED для подделки недостижим | **ЗАКРЫТ** |
| B-2 | фактическая неизменяемость критичных данных (все пути: присваивание, object.__setattr__, слоты, вложенности, мутация до/после/между) | охрана `__setattr__`/`__delattr__`; slots без dict; дайджест пересчитывается при каждой сверке | `test_c03_public_field_assignment_refused`, `test_c03_internal_field_assignment_refused`, `test_c03_internal_ohlcv_mutation_detected_by_correlation`, `test_c03_backing_storage_absent…` | RT-16, RT-17, RT-18, RT-19, RT-48 | запись отказывает ИЛИ детектируется дайджестом; состояние побитово неизменно | **ЗАКРЫТ** |
| B-3 | мутация принятого observation внутри carrier обнаруживается; integrity привязан к фактическому содержимому журнала | дайджест по всем полям (включая provenance); correlation(None) читает живую ленту и пересчитывает | `test_c03_right_type_with_matching_ids_but_wrong_ohlcv_detected`, `test_c03_provenance_tampering_detected…` | RT-20, RT-36 | PARITY_INTEGRITY_MISMATCH; VERIFIED недостижим | **ЗАКРЫТ** |
| B-4 | один источник истины; защита carrier от замены журнала; отсутствие обхода через атрибуты; соответствие внешнего parity_records авторитетному журналу; typed refusal при расхождении; все варианты после restore | авторитетный журнал = `parity_log`; охрана 11 защищённых полей; хвост-соответствие (identity/as_dict); `CORRELATION_PARITY_JOURNAL_MISMATCH` | `test_c03r_carrier_journal_direct_assignment_refused`, `test_c03r_external_tape_diverging_from_live_journal_refused`, `test_c03r_journal_correspondence_same_content_passes` | RT-21, RT-22, RT-23, RT-24, RT-27, RT-28 | подмена/перестановка/чужое — отказ; после restore — корректно (пустой хвост → позиционные привязки) | **ЗАКРЫТ** |
| B-5 | доказательство соответствия «runtime processed A → committed witness A → certified observation A»; отказ «processed A → caller B → observation B» при совпадающей trace-identity; минимальная матрица 14 сценариев; точная причина каждого отказа | `_verify_runtime_witness` (observe, bar+non-bar) + корреляционный witness (носитель + живой экземпляр); `PARITY_RUNTIME_WITNESS_MISMATCH`, `CORRELATION_LAST_BAR_WITNESS_MISMATCH` | `test_c03r_witness_genuine_observe_accepted`, `…_refuses_substituted_payload_same_trace_identity`, `…_catches_each_single_ohlcv_field` (5 полей), `…_refuses_stale_witness…`, `…_refuses_without_committed_event`, `…_refuses_substituted…`, `test_c03r_correlation_witness_refuses_detached_last_observation`, `…_refuses_when_instance_diverged`, `test_c03r_non_bar_substitution_refused_by_witness` | RT-01…RT-10, RT-57 | все 14 сценариев матрицы B-5 покрыты (ACCEPT/REFUSE с точными кодами); honest boundary зафиксирована (равенство payload+событие, не подпись) | **ЗАКРЫТ (реальный runtime witness)** |
| B-6 | перенос журнала между execution runs; согласование rti/run/instrument/epoch по ВСЕМ записям; event_id не считается доказательством | provenance 6 полей на позицию + cert↔carrier identity + хвост журнала + witness; дивергентные данные отказываются | `test_c03_cross_execution_run_substitution_refused` (C03), `test_c03r_external_tape_diverging_from_live_journal_refused` | RT-24, RT-25, RT-26 (DOCUMENTED идентичные данные), RT-53 | разные данные → отказ; идентичные данные → содержимо эквивалентны (документированная граница) | **ЗАКРЫТ** (с честной границей GAP-F1-C03R-02) |
| B-7 | identity каждого сертификата vs carrier (4 поля, все позиции, сегменты, происхождение); чужой genuine сертификат отвергается; один/весь/смешанный журналы | pre-loop per-position cert↔carrier (4 поля); `CORRELATION_CERTIFICATE_CARRIER_MISMATCH` | `test_c03r_foreign_certificate_whole_log_refused`, `…_single_and_mixed_refused` | RT-29, RT-30, RT-31, RT-32 | все три формы подстановки отказаны по позиции+полю | **ЗАКРЫТ** |
| B-8 | VERIFIED только после фактических сравнений; ноль сравнений ≠ успех; typed refusal; матрица ноль/частично/полностью | `CORRELATION_NO_PARITY_COMPARISON` (typed refusal; NOT_APPLICABLE не используется) | `test_c03r_zero_comparison_empty_report_refused`, `…_non_bar_records_refused`, `…_full_comparison_positive_control` | RT-33, RT-34 | ноль → refusal; частичный объём (не-барные) → refusal; полный → VERIFIED | **ЗАКРЫТ** |

## 2. Multi-segment / persistence / strict restore (§5 задания)

| Сценарий | Тест | Red-team | Статус |
|---|---|---|---|
| 1-2. один/два корректных сегмента | `test_c02_parity_multi_segment_restart_correlated`, `test_c03_multi_segment_restore_with_serialized_tape_verified`, `test_c03r_multi_segment_restart_with_witness_verified` | RT-35 | PASS |
| 3. несколько сегментов | те же (2 сегмента = общий случай конкатенации; n>2 — та же операция владельца) | — | PASS |
| 4. пустой сегмент | restore-сценарий C02 (пустая лента после restore + явная конкатенация) | RT-25 (пустой журнал) | PASS |
| 5-8. чужой/другого run/instance/инструмента/эпохи сегмент | `test_c03_cross_instrument/epoch/run…` | RT-27, RT-40, RT-53, RT-54 | PASS (отказ) |
| 9. перестановка сегментов | `test_c03_swap_two_observations_refused` | RT-37, RT-55 | PASS (отказ) |
| 10. дублирование | `test_c03_duplicated_observation_refused` | RT-38 | PASS (отказ) |
| 11. удаление | `test_c03_removed_observation_refused` | RT-39 | PASS (отказ) |
| 12. изменение содержимого сегмента | `test_c03r_multi_segment_head_mutation_refused` | RT-36 | PASS (отказ) |
| 13. подмена последнего сегмента | witness последнего бара + хвост | RT-10, RT-24 | PASS (отказ) |
| 14. неполное восстановление | C01 (CURSOR_MISMATCH) | RT-41 | PASS |
| 15. рассогласование после crash-window | `test_da05…` (C02), C01 | RT-41 | PASS |
| 16. restore с корректным witness | `test_c03r_restore_fail_closed_matrix` (4) | RT-35 | PASS |
| 17. restore с отсутствующим witness | `test_c03r_witness_refuses_without_committed_event` | RT-05 | PASS (отказ) |
| 18. restore с неверным witness | stale/чужое событие | RT-04 | PASS (отказ) |
| 19. повторный restore | `test_c03r_restore_fail_closed_matrix` (1) | RT-42 | PASS |
| 20. продолжение после отказа restore | та же матрица (3) | RT-42 | PASS (fail-closed) |

## 3. Owner decisions и защищённые контракты

| Требование | Доказательство | Статус |
|---|---|---|
| OD-F1-C01-01 OPTION A сохранён (crash-window, без auto-repair) | RT-09, RT-35, restore-матрица; код observe/restore без изменений семантики | PASS |
| F0-OD-B монополия producer'а | AST-тест импорт-границ зелёный; certify без изменений | PASS |
| F0-OD-C постфактум-сверка | correlate не зависит от in-flight состояния (только завершённый отчёт + живые ленты) | PASS |
| F0-OD-A (F2 отложен) | wiring/composition не изменены | PASS |
| Protected SHA 26/26 | `…_PROTECTED_SHA_AUDIT.txt` (до+после) | PASS |
| Import boundaries | AST-тест зелёный (allowlist: +hashlib/json наследование C03) | PASS |
| Детерминизм | RT-50; сводки побитово равны; без random/secrets/time/network | PASS |

## 4. Артефакты и процессы

| Требование | Артефакт | Статус |
|---|---|---|
| Self-review завершён | `…_SELF_REVIEW.md` (4 находки устранены) | PASS |
| Red-team ≥40 кейсов | `…_RED_TEAM_REPORT.md` (57 кейсов, 0 BYPASS) | PASS |
| Remediation loop | находки dev-цикла устранены до финала; финальный полный прогон после последнего изменения | PASS |
| Все отчёты | 10 документов + regression log + manifest | PASS |
| Полный pytest | 3843 passed / 36 skipped / 1 предсуществующий failed (доказан на stash) | PASS |
| Новые тесты | 31 passed (03R) + 37 (C03, перенесён) | PASS |
| ZIP root-extractable | `SAMSUNG_V4_CORE_STAGE_F1_CORRECTION_03R_TRUSTED_PARITY.zip`, манифест соответствует содержимому | PASS |

## 5. ИТОГ

Все 20 условий приёмки §12 задания выполнены → статус:
**READY FOR INDEPENDENT AUDIT** (внутренний red-team выполнен тем же
исполнителем, что и код — независимая сертификация НЕ заявляется).
