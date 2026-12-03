# SAMSUNG V4 — STAGE H.7.3.2
# H7_3_2_CROSS_DOCUMENT_AUDIT — ПОЛНЫЙ КРОСС-ДОКУМЕНТАЛЬНЫЙ АУДИТ

**Дата:** 2026-12-02 (стадия H.7.3.2 — Critical Architecture
Corrections & Cross-Document Consistency Audit; DOCUMENTATION ONLY).
**База:** `5f91686a47f54b006c650aa6037394a83c6bfebe` (H.7.3.1).

> **АННОТАЦИЯ H.7.3.3:** аудит отражает состояние пакета НА МОМЕНТ H.7.3.2 (историческая редакция). Актуальный аудит редакции H.7.3.3 — H7_3_3_CROSS_DOCUMENT_AUDIT.md; механика baseline (CORRECTION-1) и fees_paid (CORRECTION-3) обновлена в H.7.3.3.

**Объект:** все 26 файлов каталога
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_3/`
(22 обновлённых .md-документа H.7.3.1 → H.7.3.2 + 3 новых документа
H.7.3.2 + перегенерированный manifest).
**Метод:** каждый инвариант проверен фактическим сканом текста всех
документов (grep-паттерны по ключевым терминам/формулам/сигнатурам)
после внесения всех правок; «PASS» присваивается только при
фактическом совпадении формулировок во ВСЕХ затронутых документах.
Результаты сканов — §2 (журнал проверок); коррекции —
H7_3_2_CORRECTION_REPORT.md.

---

## 1. Итоговая таблица аудита (§9 ТЗ)

| Проверка | Документы | Результат | Доказательство |
|---|---|---|---|
| RESET/watermark (Блокер №1) | EVENT_ORDERING §0-§1/§5-§6; DATA_CONTRACTS §4.2/§7.2/§9; PUBLIC_API §3; LIFECYCLE §2/§4; IDEMPOTENCY §4-§5; RCP §2; ARCHITECTURE §5/§10; EXECUTION_MODEL §5; DOWNSTREAM §2; AUDIT §4; SAFETY §3; ROADMAP F | **PASS** | (1) baseline-модель единообразна: «epoch_baseline_version = ResetNotice.state_version_after − 1», «первый advance = baseline+1», «(epoch_after, baseline)» — во всех 10 документах; (2) ни один документ не содержит H.7.3.1-правила «watermark = (epoch_after, 0)» как действующего (ссылки на старую редакцию — только в таблицах отличий с пометкой H.7.3.1); (3) монотонность H.3 подтверждена фактами [ФАКТ instance.py:504,576,375-381]; (4) BASELINE_UNRESOLVED определён в PROTOCOL §1.4/§5 F-4, DATA_CONTRACTS §9, PUBLIC_API §5, LIFECYCLE §2 п.12, IDEMPOTENCY §2 №16; (5) смежность эпох «+1» — PROTOCOL §1.3.5/F-3, IDEMPOTENCY №15 |
| ExecutionPrice causality (Блокер №2) | PRICE_PROVENANCE §2-§3/§9; EVENT_ORDERING §3-§4/§5 F-10; DATA_CONTRACTS §5/§9; PUBLIC_API §3/§7; LIFECYCLE §3 (стражи 3/5); EXECUTION_MODEL §4-§5/§10; ARCHITECTURE §5-§6; RCP §2; IDEMPOTENCY §1.3; SAFETY §3/§6; DOWNSTREAM §2; ROADMAP C/G | **PASS** | (1) формула причинности единообразна: «stream_epoch == S.stream_epoch» + «signal_decision_sha256 == S.decision_sha256» + «state_version ≥ signal.state_version_after» + «price_source_policy {SAME_EVENT_LATER_POINT, LATER_EVENT}» — во всех документах, описывающих валидацию цены; (2) НИ ОДИН документ не содержит H.7.3.1-условия «state_version ≤ confirmed_watermark» как действующего (grep «confirmed_watermark_after» — только в таблицах отличий H.7.3.1); (3) четыре независимых понятия A/B/C/D — PROTOCOL §3, PRICE §3 (заголовок «БЕЗ watermark-зависимости»); (4) цикличность отсутствует: apply требует только «confirmed == (S.epoch, S.version_after)» (advance до контекста), цена — только якоря сигнала; (5) confirm_transition_applied отсутствует во всех сигнатурах (grep по 25 файлам — только в §9-таблицах отличий) |
| Fees/PnL (Блокер №3) | ACCOUNTING §1-§2/§11; DATA_CONTRACTS §3-§4/§10; POSITION_MODEL §5/§8; LIFECYCLE §2/§3/§6; PUBLIC_API §3; RCP §3.5; IDEMPOTENCY §3/§5.2; ARCHITECTURE §4/§7/§10; AUDIT §1/§3/§4; EXECUTION_MODEL §9; SAFETY §3/§6; ROADMAP B/D | **PASS** | (1) формула «realized = gross − accrued_entry_fee − exit_fee_amount» едина во всех документах; (2) accrued-механика: «начисление при OPENED», «погашение при CLOSED», инвариант «CLOSED ⇒ accrued == 0» — DATA_CONTRACTS §3/§4.2, POSITION_MODEL §5, LIFECYCLE §6, ACCOUNTING §2; (3) H.7.3.1-формула «delta = gross − exit_fee_amount» не существует как действующая (grep — только в таблицах отличий); (4) примеры A–E со значениями (+95/−55/+95/+100/None) — ACCOUNTING §11; вычислены кодом с assertions; (5) period_pnl ≡ Σ CLOSED-delta — ACCOUNTING §4.1, RCP §3.5, DATA_CONTRACTS §7.2 |
| Replay | IDEMPOTENCY §4 (7 пунктов); PROTOCOL §1.3.6/§7; ACCOUNTING §2 п.6; DATA_CONTRACTS §8; AUDIT §3; PUBLIC_API §3 (recover); ROADMAP D/F | **PASS** | recover() восстанавливает: state-changing переходы + агрегаты + ОБА watermark'а + epoch_baseline_version всех эпох (из on_reset-записей) + оба реестра; дефект журнала → UNRECOVERED; replay мультиэпох; бит-в-бит (N-23); матрица S-1…S-11 покрывает все 10 сценариев §8 ТЗ с запрет-критериями |
| Risk Gate F-1 | PROTOCOL §3.1/§5/§8; RCP §2/§3; ARCHITECTURE §8; DOWNSTREAM §1; PUBLIC_API §6.3; SAFETY §3; MATRIX PD-20; COMPATIBILITY §3 | **PASS** | F-1 — строгое равенство «context.stream_epoch == signal.stream_epoch И context.state_version == signal.state_version_after» [ФАКТ DATA_CONTRACTS_H7_2 §F-1]; контекст строится только при подтверждённом префиксе (advance(S) до контекста); «не ослаблен — усилен предусловием»; H.7.2.3-документы не изменялись (git-сверка §3 COMPATIBILITY) |
| PD-1…PD-20 | MATRIX §1-§2; H7_3_2_OWNER_DECISION_RESOLUTION (по каждому PD); H7_3_1_OWNER_DECISIONS (аннотация H.7.3.2); все тематические документы | **PASS** | все 20 — RESOLVED; ни одно не пересмотрено по существу (§7 ТЗ); 6 реализаций уточнены (PD-6/8/13/14/15/17/20 — см. RESOLUTION); взаимных противоречий между PD нет (тройка блокеров устранена внутри семантики решений); grep-сверка ключевых формулировок каждого PD по всем документам |
| Public API consistency | PUBLIC_API §3/§7; PROTOCOL §1-§3/§5; LIFECYCLE §3; DATA_CONTRACTS §4-§8; PRICE_PROVENANCE §2 | **PASS** | сигнатуры advance/apply/on_reset/recover едины; advance-only (confirm_transition_applied удалён везде); epoch_baseline()-ридер; стражи 0–9 идентичны в LIFECYCLE §3 и PUBLIC_API §3 (порядок и исходы); retryable/fail-closed классификация — PUBLIC_API §5 = SAFETY §4 = ARCHITECTURE §9 |
| Protected files | COMPATIBILITY §1-§2; CHANGE_REPORT §5 | **PASS** | git-сверка: 0 из 505 файлов базы вне H7.3 изменено; ZIP содержит только 26 файлов H7.3; H2/H3/H5/H6/H7.0/H7.1/H7.2 не менялись; DC-1…DC-6 не менялись (ResetNotice.state_version_after — существующее поле) |

## 2. Журнал фактических проверок (сканы после всех правок)

| # | Скан (паттерн → ожидание) | Результат |
|---|---|---|
| 1 | «epoch_baseline» во всех файлах → присутствует в 10+ docs, определение едино | PASS |
| 2 | «(epoch_after, 0)» как действующее правило → отсутствует (только в таблицах отличий с меткой H.7.3.1) | PASS |
| 3 | «confirmed_watermark_after» в правилах цены → отсутствует как действующее (таблицы отличий) | PASS |
| 4 | «confirm_transition_applied» → отсутствует в сигнатурах (таблицы отличий) | PASS |
| 5 | «accrued_entry_fee» → в 12 docs; инвариант CLOSED ⇒ 0 | PASS |
| 6 | «gross − exit_fee» (H.7.3.1-формула без accrued) → отсутствует как действующая | PASS |
| 7 | «price_source_policy» + оба значения словаря → в 8 docs | PASS |
| 8 | «BASELINE_UNRESOLVED» → PROTOCOL/DATA_CONTRACTS/PUBLIC_API/LIFECYCLE/IDEMPOTENCY/SAFETY/ROADMAP | PASS |
| 9 | «PRICE_CAUSALITY_REJECTED» → PRICE/DATA_CONTRACTS/LIFECYCLE/EXECUTION/ROADMAP | PASS |
| 10 | 8 kinds + 4 статуса {FLAT, OPEN, CLOSED, CLEARED} → единый словарь | PASS |
| 11 | «FORBIDDEN_PRICE_FALLBACKS»/«FORBIDDEN_QUANTITY_SOURCES» → закрытые словари без реализаций | PASS |
| 12 | «owner-mapping»/OWNER_MAPPING → только явный mapping; LONG_ONLY отсутствует как действующий | PASS |
| 13 | «pnl_unresolved» → True только CLEARED; вне streak/period_pnl | PASS |
| 14 | Сценарии A–E со значениями +95/−55/+95/+100 → ACCOUNTING §11; sync с CORRECTION_REPORT §3.3 | PASS |
| 15 | «per-event»/advance-only → PROTOCOL/ARCHITECTURE/PUBLIC_API/DOWNSTREAM/RCP | PASS |
| 16 | F-1 формулировка → строгое равенство, не ослаблено (RCP/PROTOCOL/COMPATIBILITY) | PASS |
| 17 | Позиционные H.7.3.1-упоминания «стадия H.7.3.1» в заголовках обновлённых документов → заменены на H.7.3.2 в 20 обновлённых; H7_3_1_OWNER_DECISIONS/OPEN_DECISIONS сохраняют H.7.3.1-шапку с аннотацией H.7.3.2 (архивная роль) | PASS |
| 18 | Идемпотентность advance (повтор — no-op) → PROTOCOL F-2, IDEMPOTENCY §1.3, PUBLIC_API §3 | PASS |
| 19 | «applied ≤ confirmed» → инвариант во всех протокольных разделах | PASS |
| 20 | Число файлов: 26 (22 обновлённых .md + 3 новых .md + manifest); в manifest — 25 записей (manifest исключён) | PASS |

## 3. Проверка инвариантов §6 ТЗ (список 20)

| Инвариант | Вердикт | Основание |
|---|---|---|
| PD-1…PD-20 не противоречат друг другу | PASS | RESOLUTION (по каждому PD); блокеры устранены внутри семантики |
| Одна активная позиция на slot | PASS | PD-2; kinds; LIFECYCLE §1 (инвариант slot) |
| Нет пирамидинга | PASS | PD-2; UNSUPPORTED_OPERATION (INCREASE_UNSUPPORTED) |
| Нет частичных закрытий | PASS | PD-5; EXIT закрывает весь остаток |
| EXIT закрывает всю позицию | PASS | CLOSED: remaining → 0; инвариант §4.2 |
| RESET не создаёт фиктивный PnL | PASS | RESET_CLEARING: price/fees/delta=None; Scenario E |
| Position ID не повторяется после RESET | PASS | PD-1: epoch в payload + терминальность + новый seq |
| Хеши имеют согласованную родословную | PASS | N-15-цепочка + execution_price_sha256 (+price_source_policy в identity) |
| State-changing и diagnostic idempotency разделены | PASS | Два реестра (PD-17) + идемпотентность advance |
| Risk Gate остаётся неизменным | PASS | git-сверка; H.7.2-документы не тронуты |
| F-1 H7.2.3 строго соблюдается | PASS | Не ослаблен; усилен предусловием префикса |
| Missing не подменяется нулём | PASS | None+причина везде; PD-15; примеры |
| Нет автоматического ценового fallback | PASS | FORBIDDEN_PRICE_FALLBACKS; PD-6 |
| Нет look-ahead | PASS | state_version ≥ signal.version_after; price_source_policy; §4.4 ТЗ-запреты |
| Нет двойного учёта комиссий | PASS | accrued-модель; инвариант CLOSED ⇒ accrued == 0; примеры A–E |
| Period PnL и streak согласованы | PASS | period_pnl ≡ Σ CLOSED-delta; streak-словарь исходов |
| Replay восстанавливает те же результаты | PASS | IDEMPOTENCY §4; N-23; S-матрица |
| Watermark не перескакивает через пропуски | PASS | Сплошность (confirmed+1; GAP при v > confirmed+1); от baseline после RESET |
| После RESET совместимость с монотонным state_version H.3 | PASS | Baseline-модель (Блокер №1); факты H.3 |
| Публичные API/сигнатуры совпадают во всех документах | PASS | Скан-17/18; §1 «Public API consistency» |
| Ошибки retryable/fail-closed определены однозначно | PASS | PUBLIC_API §5 = SAFETY §4 = ARCHITECTURE §9 = LIFECYCLE §2 |

## 4. Дополнительные проверенные соответствия

1. Словари kinds/статусов/причин — DATA_CONTRACTS §9 = все
   потребители (единственный источник; расширение — решение
   владельца).
2. «Кто что вызывает» (9 вопросов §4.6 ТЗ H.7.3.0) — PUBLIC_API
   §6.3 = ARCHITECTURE §5 = PROTOCOL §2-§3 = DOWNSTREAM §2.
3. RESET/replay-сценарии §8 ТЗ H.7.3.2 — S-матрица (11 сценариев) с
   запрет-критериями; ни один сценарий не приводит к запрещённым
   исходам (IDEMPOTENCY §5.3).
4. Числовой контроль: примеры A–E вычислены кодом (assertions);
   значения в ACCOUNTING §11 = CORRECTION_REPORT §3.3 (sync).
5. Manifest: 25 записей; хеши соответствуют фактическому содержимому
   (sha256sum --check — 25/25 OK); сам manifest исключён.

## 5. Вердикт аудита

**PASS** — все три блокера устранены; противоречий между 25
.md-документами не обнаружено; инварианты §6 ТЗ выполнены; PASS-статусы
подтверждены фактическими сканами (§2). Оставшиеся неоднозначности
(3 позиции, все — обязательства glue/provider, вне архитектуры VPM) —
H7_3_2_CORRECTION_REPORT §5.
