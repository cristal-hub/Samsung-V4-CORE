# SAMSUNG V4 — STAGE H.7.3
# PREEXISTING_H7_3_RECONCILIATION — СВЕРКА С СУЩЕСТВУЮЩИМ НАБОРОМ H.7.3.4.2.1

**Дата:** 2026-12-03.
**Назначение дополнительного документа:** задание H.7.3 предписывает
создать каталог `SAMSUNG_V4_STAGE_H7_3/` с 17 обязательными
документами и запрещает перезапись действующих документов. Изучение
репозитория показало, что каталог уже содержит ратифицированный
владельцем набор документации той же стадии (37 файлов, PD-1…PD-20
RESOLVED, «READY FOR OWNER REVIEW»). Этот документ фиксирует
фактическое состояние, соотношение двух наборов по существу,
точные коллизии имён и не маскирует обнаруженное. Он НЕ является
архитектурным контрактом и НЕ изменяет ни один документ обоих
наборов.

---

## 1. Факты о существующем наборе [ФАКТ репозитория]

* Расположение: `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/
  SAMSUNG_V4_STAGE_H7_3/` — 37 файлов (36 .md + SHA256_MANIFEST.txt).
* Линия редакций: H.7.3 (исходная архитектура) → H.7.3.1
  (`H7_3_1_OWNER_DECISIONS.md`, PD-1…PD-20 RESOLVED) → H.7.3.2
  (устранение трёх блокеров реализации) → H.7.3.3 (CORRECTION-1…4:
  якорная модель A+2, advance-only, fees-модель v1.3, манифест) →
  H.7.3.4 (snapshot/restore, RECOVERY_CONSISTENCY C-1…C-10, R1…R16)
  → H.7.3.4.1 → H.7.3.4.2 → H.7.3.4.2.1 (финальная полировка).
* Загрузка владельцем: коммиты `5f91686` (09:12), `b90e2f7` (11:03),
  `b8d7314` (12:03), `0d31d47` (12:39), `2994634` (13:08),
  `d9aa32e` (13:35), `d251e39` (14:11), `7dbea0a` (14:24) — все
  2026-12-03.
* Архитектурная база набора (по его собственному README): H.6.2 +
  H.6.2.1, H.5, H.6, H.7.0, H.7.1, **H.7.2.3**; «Пакет risk_gate/
  ещё не реализован [ФАКТ]». Набор создан ДО ратификации H.7.2.4
  (коммит `e292b8d` 15:14) и ДО появления `risk_gate/`
  (коммит `ac95359` 18:11).
* Ключевые документы набора: `README_H7_3.md`, `ARCHITECTURE_H7_3.md`,
  `DATA_CONTRACTS_H7_3.md`, `VIRTUAL_POSITION_MODEL.md`,
  `POSITION_LIFECYCLE_MODEL.md`, `RISK_CONTEXT_DATA_PROVIDER.md`,
  `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md`,
  `EXECUTION_PRICE_PROVENANCE_CONTRACT.md`,
  `ACCOUNTING_AND_PNL_MODEL.md`, `IDEMPOTENCY_REPLAY_AND_RESET.md`,
  `AUDIT_AND_EVENT_MODEL.md`, `PUBLIC_API_AND_DEPENDENCIES.md`,
  `DOWNSTREAM_INTEGRATION.md`, `OWNER_DECISION_MATRIX.md`,
  `SAFETY_AND_SECURITY_REVIEW.md`,
  `COMPATIBILITY_AND_PROTECTED_FILES.md` и др.

## 2. Соотношение по существу — таблица согласованности

Настоящий пакет (17 документов задания) построен НА ОСНОВЕ
ратифицированных решений и НЕ противоречит им. Каждое обязательное
направление задания (A–H) имеет в существующем наборе
ратифицированное покрытие; настоящее задание добавляет НОВЫЕ
артефакты и новую гранулярность:

| Требование задания H.7.3 | Покрытие в наборе H.7.3.4.2.1 | Документ настоящего пакета | Отличие настоящего пакета |
|---|---|---|---|
| 4.A Domain Model | VIRTUAL_POSITION_MODEL.md | VIRTUAL_POSITION_DOMAIN_MODEL.md | явно выделены отличия от сигнала/решения, области уникальности ID |
| 4.B Lifecycle | POSITION_LIFECYCLE_MODEL.md | VIRTUAL_POSITION_LIFECYCLE.md | обоснование каждого статуса/перехода; защита от повторного открытия вынесена отдельным разделом |
| 4.C Risk Gate Integration | RISK_CONTEXT_DATA_PROVIDER.md (построен на спецификации H.7.2.3 без реализации) | RISK_GATE_INTEGRATION_CONTRACT.md | АКТУАЛИЗАЦИЯ под фактическую реализацию H.7.2.5: точные сигнатуры check()/apply_reset(), классы A/B/C, INDETERMINATE-слот, EXIT pass-through, RQ-6/RQ-12 следствия для glue; статус «реализация под предварительной проверкой» |
| 4.D Signal Integration | распределено (DOWNSTREAM_INTEGRATION.md, ARCHITECTURE §3) | SIGNAL_INTEGRATION_CONTRACT.md | отдельный контракт по всем 4 signal_kind |
| 4.E Accounting | ACCOUNTING_AND_PNL_MODEL.md | ACCOUNTING_MODEL.md | сжатая форма с явными «открытыми решениями» по источникам данных |
| 4.F Event Processing & Idempotency | EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md + IDEMPOTENCY_REPLAY_AND_RESET.md | EVENT_PROCESSING_AND_IDEMPOTENCY.md | объединение в один документ задания |
| 4.G RESET & Recovery | IDEMPOTENCY_REPLAY_AND_RESET.md §5 + H7_3_4_* | RESET_AND_RECOVERY.md | объединение; совместимость с RESET-семантикой H.5–H.7.1 показана явно |
| 4.H Errors & Fail-Closed | PUBLIC_API §5 + SAFETY_AND_SECURITY_REVIEW.md | ERROR_MODEL.md | классификация по классам задания с поведением/аудитом/повтором |
| 5. Owner Decision Matrix | OWNER_DECISION_MATRIX.md (PD-1…PD-20 RESOLVED) | OWNER_DECISION_MATRIX.md | PD-1…PD-20 — ADOPTED; ДОБАВЛЕНЫ новые решения NQ-1…NQ-9 (в т.ч. решение о двух наборах документации и статусе H.7.2.5) |
| 6. Обязательные документы | иная гранулярность (37 файлов) | 17 обязательных + 1 дополнительный | новая структура задания; TRACEABILITY_MATRIX и THREAT_AND_FAILURE_ANALYSIS — НОВЫЕ артефакты |
| 9. Проверка качества | H7_3_4_CROSS_DOCUMENT_AUDIT.md | TRACEABILITY_MATRIX.md + ARCHITECTURE_CHANGELOG.md | направление зависимостей, ссылки, отсутствие кода |

## 3. Точная коллизия имён (4 файла)

При распаковке ZIP настоящего задания в корень репозитория будут
перезаписаны 4 действующих файла. Их текущие SHA-256 (для контроля
восстановления из git — коммиты `d251e39`/`7dbea0a`):

| Файл | SHA-256 текущей редакции |
|---|---|
| `ARCHITECTURE_H7_3.md` | `541d10f280f1853c5a4d8e5851ffc7d4e9f39f2ee297c027eddd12f78555fe97` |
| `OWNER_DECISION_MATRIX.md` | `86122334c25259c630b157e42a443874d0b42c568604ef9e6250433a0f455ab1` |
| `IMPLEMENTATION_ROADMAP.md` | `78c7aaa2da33a2c8ca62b06a10ac696b23f0397aeda7496b34c1514eef667a7a` |
| `SHA256_MANIFEST.txt` | `985ce39808ca337cab6a302f449bd034e0eec885dc2d37e3abbc9e839d35c2ae` |

Остальные 13 документов настоящего пакета имеют имена, НЕ
совпадающие ни с одним из 37 файлов набора (README.md ≠
README_H7_3.md; VIRTUAL_POSITION_DOMAIN_MODEL.md ≠
VIRTUAL_POSITION_MODEL.md; RISK_GATE_INTEGRATION_CONTRACT.md ≠
RISK_CONTEXT_DATA_PROVIDER.md и т.д.), и добавляются без
перезаписи.

## 4. Варианты решения владельцем (OWNER DECISION REQUIRED)

| Вариант | Содержание | Последствия |
|---|---|---|
| V-A: настоящий пакет — ЗАМЕНА | распаковать поверх; старый набор остаётся в git-истории | один набор документации в структуре задания; утеря «плоской» доступности аннотированных исторических протоколов H.7.3.2–H.7.3.4 (восстановимы из git) |
| V-B: СЛИЯНИЕ | сохранить существующий набор как канонический; добавить из настоящего пакета только новые артефакты (TRACEABILITY_MATRIX, THREAT_AND_FAILURE_ANALYSIS, SIGNAL_INTEGRATION_CONTRACT, ERROR_MODEL и пр.) и NOT перезаписывать 4 файла | два набора с разной гранулярностью; требуется единый индекс; риск расхождения редакций при будущих коррекциях |
| V-C: СОСУЩЕСТВОВАНИЕ | распаковать в каталог без перезаписи (переименовать 4 коллизии вручную) | оба набора доступны; имена настоящего пакета перестают соответствовать заданию |
| V-D: ОТЛОЖИТЬ | не распаковывать до отдельного решения | поставка остаётся ZIP-артефактом |

**Рекомендация архитектуры настоящего пакета:** V-B (слияние) —
сохраняет ратифицированные редакции четырёх перезаписываемых файлов
и ратифицированные исторические протоколы, добавляя новые артефакты
без разрушения существующей линии коррекций; окончательное решение —
за владельцем (NQ-1 в OWNER_DECISION_MATRIX.md).

## 5. Что настоящий пакет НЕ делает

* Не изменяет и не аннотирует файлы существующего набора.
* Не пересматривает решения PD-1…PD-20 (все приняты как RESOLVED).
* Не изменяет H.7.2 (включая `risk_gate/`), H.5–H.7.1, H.2/H.3.
* Не создаёт каталог/файлы вне `01_DOCUMENTATION/
  ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_3/`.
