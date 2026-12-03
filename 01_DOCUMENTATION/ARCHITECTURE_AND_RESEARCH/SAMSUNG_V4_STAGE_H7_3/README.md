# SAMSUNG V4 — STAGE H.7.3
# README — VIRTUAL POSITION ARCHITECTURE (FULL ARCHITECTURE PACKAGE)

**Дата:** 2026-12-03.
**Тип стадии:** ARCHITECTURE ONLY / DOCUMENTATION ONLY. Реализация
Python-кода запрещена. В поставке — ТОЛЬКО документы (ноль файлов кода,
ноль тестов, ноль исполняемых артефактов).
**Статус поставки:** READY FOR OWNER REVIEW (см. §5; окончательное
принятие — исключительная компетенция владельца проекта).
**Статус Risk Gate:** реализация H.7.2.5 (`risk_gate/`) присутствует в
репозитории и находится на ПРЕДВАРИТЕЛЬНОЙ проверке владельцем
(коммит `ac95359`; историческая формулировка статуса — до
H.7.3.5: локальная проверка владельца ВЫПОЛНЕНА и зафиксирована
в H7_2_5_LOCAL_VERIFICATION_RECORD_20261203.md —
LOCAL_VERIFICATION_PASSED — OWNER REVIEWED; формальное разрешение
на реализацию H.7.3 этим статусом НЕ подменяется). Архитектура H.7.3 в этом пакете опирается на
УТВЕРЖДЁННУЮ спецификацию H.7.2 (`DATA_CONTRACTS_H7_2.md`,
`RISK_CONTEXT_MODEL.md`, `H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md`,
решения RQ-1…RQ-12 — APPROVED, H.7.2.4) и использует фактическую
реализацию `risk_gate/` ТОЛЬКО как справочную (не как источник
окончательно принятых деталей).
**Правка поставки — H.7.3.1 COLLISION CORRECTION (редакция
SUPPLEMENT_20261203):** первая поставка этого пакета была загружена
владельцем коммитом `c8c475f` и ПЕРЕЗАПИСАЛА четыре ратифицированных
файла набора H.7.3.4.2.1. Настоящая исправленная поставка
(SAMSUNG_V4_STAGE_H7_3_1_COLLISION_CORRECTION.zip) выполнена по
прямому указанию владельца и НЕ перезаписывает ни один действующий
файл: четыре исходных файла восстановлены ПОБАЙТНО из родительского
коммита `ac95359` (SHA-256 совпадают с ратифицированными значениями —
§0 п. 1); новые редакции трёх документов вынесены в файлы SUPPLEMENT
(ARCHITECTURE_H7_3_SUPPLEMENT_20261203.md,
OWNER_DECISION_MATRIX_SUPPLEMENT_20261203.md,
IMPLEMENTATION_ROADMAP_SUPPLEMENT_20261203.md) без изменения
содержания; остальные новые документы сохранены; SHA256_MANIFEST.txt
НЕ перезаписывается — для новых документов дополнения создан
отдельный SHA256_MANIFEST_H7_3_SUPPLEMENT_20261203.txt (SHA-256
пересчитаны после окончательного редактирования).
**Исходный набор H.7.3.4.2.1 сохранён; новые документы являются
ДОПОЛНЕНИЯМИ и предложениями владельцу, а НЕ автоматической заменой
ранее ратифицированной архитектуры; PD-1…PD-20 НЕ переутверждаются
автоматически; NQ-1…NQ-9 требуют ОТДЕЛЬНОГО решения владельца; ни
один новый документ не объявляется канонической заменой без решения
владельца.**
*Пометка H.7.3.2.1 — README STATUS CONSISTENCY CORRECTION
(2026-12-03): жирная формулировка выше — ИСТОРИЧЕСКАЯ (редакция
H.7.3.1). Фраза «NQ-1…NQ-9 требуют ОТДЕЛЬНОГО решения владельца»
действовала ТОЛЬКО до ратификации H.7.3.2 и более НЕ описывает
текущий статус решений (актуальный статус — следующий абзац,
§5–§6 настоящего README и
NQ_OWNER_DECISION_RATIFICATION_20261203.md). Остальные утверждения
этого абзаца (исходный набор сохранён; supplement-документы —
дополнения, а НЕ автоматическая замена; PD-1…PD-20 НЕ
переутверждаются автоматически) остаются действующими и
подтверждены H.7.3.2.*
**Правка H.7.3.2 — OWNER DECISION RATIFICATION (2026-12-03):**
владелец ратифицировал NQ-1…NQ-9 (нормативная запись —
NQ_OWNER_DECISION_RATIFICATION_20261203.md; статусы —
OWNER_DECISION_MATRIX_SUPPLEMENT_20261203.md §5): NQ-1…NQ-8 —
APPROVED (NQ-1 — OPTION B — MERGE; NQ-2…NQ-8 — OPTION A),
NQ-9 — DEFERRED (DEFERRED_PENDING_H7_2_5_OWNER_LOCAL_ACCEPTANCE).
Документация консолидирована (NQ-1): 57 файлов = исходный
ратифицированный набор H.7.3.4.2.1 (38) + supplement-пакет (19).
Добавлен раздел DOCUMENT AUTHORITY AND NAVIGATION (§6). Реализация
`virtual_position/` НЕ начата и ратификацией не разрешается.
Защищённые файлы H.7.3.1 и исходный набор 38 файлов — без
изменений.
**Правка H.7.3.5 — PD10 GROSS EXPOSURE + H7.2.5 LOCAL
VERIFICATION RECORD (2026-12-03):** владелец утвердил новую
семантику PD-10 для H7.3 v1 — GROSS NON-NEGATIVE EXPOSURE
(`instrument_exposure = remaining_qty × mark`; `total_exposure =
Σ instrument_exposure`; без знака направления; взаимозачёт
LONG/SHORT запрещён; направление сохранено в PnL-модели; старая
формула со sign(direction) — SUPERSEDED). Противоречие с
контрактом H.7.2 RiskContext (конечное ≥ 0 | None) устранено;
нормативная запись —
H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md. Локальная проверка
владельца H7.2.5 зафиксирована
(H7_2_5_LOCAL_VERIFICATION_RECORD_20261203.md: 782 passed,
1 skipped — LOCAL_VERIFICATION_PASSED — OWNER REVIEWED).
Условие NQ-9 выполнено: LOCAL_ACCEPTANCE_GATE_SATISFIED —
IMPLEMENTATION_SOW_NOT_AUTHORIZED (запуск SOW — отдельное
решение владельца; реализация virtual_position/ не начинается).
Состав каталога: 61 файл = исходный ратифицированный набор (38)
+ supplement-пакет (23). Защищённые файлы и исходный набор
38 файлов — без изменений; старые манифесты не перезаписывались.

---

## 0. УВЕДОМЛЕНИЕ О СОСТОЯНИИ РЕПОЗИТОРИЯ — HISTORICAL REPOSITORY DISCOVERY AND COLLISION NOTICE (ИСТОРИЧЕСКИЙ РАЗДЕЛ)

**СТАТУС РАЗДЕЛА — ИСТОРИЧЕСКИЙ (пометка H.7.3.2.1, 2026-12-03).**
Заголовок «OWNER DECISION REQUIRED» заменён правкой H.7.3.2.1 на
«HISTORICAL REPOSITORY DISCOVERY AND COLLISION NOTICE»; раздел
сохранён как история обнаружения первоначальной коллизии четырёх
файлов и её исправления (исторические факты НЕ удаляются, история
НЕ переписывается). Пункты 1–3 ниже отражают состояние на момент
ПЕРВОНАЧАЛЬНОЙ поставки H.7.3 (база main, HEAD `ac95359`) — ДО
правки H.7.3.1 и ДО ратификации H.7.3.2; пункт 4 описывает
состояние после правки H.7.3.1 и содержит исторические
формулировки (помечены inline). АКТУАЛЬНЫЙ статус поставки и
решений владельца — §5 и §6 настоящего README и
NQ_OWNER_DECISION_RATIFICATION_20261203.md. Ни одна формулировка
этого раздела — включая исторические «Решение о соотношении двух
наборов — за владельцем», «Решение о каноническом соотношении
двух наборов (NQ-1) остаётся за владельцем» и «NQ-1…NQ-9 требуют
ОТДЕЛЬНОГО решения владельца» — НЕ означает, что NQ-1…NQ-9 ещё
ожидают решения: NQ-1…NQ-8 — APPROVED (H.7.3.2), NQ-9 —
DEFERRED_PENDING_H7_2_5_OWNER_LOCAL_ACCEPTANCE.

Настоящая поставка готовилась по заданию владельца «спроектировать
архитектуру virtual_position/» в каталог
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_3/`.
При изучении репозитория (база main, HEAD `ac95359` от 2026-12-03
18:11 +0300) обнаружено, что этот каталог **уже содержит**
ратифицированный владельцем архитектурный набор той же стадии
H.7.3 — «Virtual Position Manager (VPM)», линия H.7.3.1 → H.7.3.2 →
H.7.3.3 → H.7.3.4 → H.7.3.4.1 → H.7.3.4.2 → H.7.3.4.2.1 (37 файлов,
PD-1…PD-20 RESOLVED, статус «READY FOR OWNER REVIEW»), загруженный
владельцем коммитами `5f91686…7dbea0a` 2026-12-03 09:12–14:24, —
ТО ЕСТЬ ДО ратификации H.7.2.4 (коммит `e292b8d`, 15:14) и до
появления реализации `risk_gate/` (коммит `ac95359`, 18:11).

Следствия, зафиксированные без маскировки:

1. **Коллизия имён.** Из 17 обязательных документов настоящего
   задания 4 совпадают по имени с существующими действующими
   документами и при распаковке ZIP в корень репозитория будут их
   ПЕРЕЗАПИСЫВАТЬ (оригиналы восстановимы из git-истории):

   | Файл | Текущий SHA-256 (ратифицированная редакция H.7.3.4.2.1) |
   |---|---|
   | `ARCHITECTURE_H7_3.md` | `541d10f280f1853c5a4d8e5851ffc7d4e9f39f2ee297c027eddd12f78555fe97` |
   | `OWNER_DECISION_MATRIX.md` | `86122334c25259c630b157e42a443874d0b42c568604ef9e6250433a0f455ab1` |
   | `IMPLEMENTATION_ROADMAP.md` | `78c7aaa2da33a2c8ca62b06a10ac696b23f0397aeda7496b34c1514eef667a7a` |
   | `SHA256_MANIFEST.txt` | `985ce39808ca337cab6a302f449bd034e0eec885dc2d37e3abbc9e839d35c2ae` |

2. **Решение о соотношении двух наборов — за владельцем** (варианты:
   принять настоящий пакет как замену; провести сверку и слить;
   архивировать один из наборов). Полный анализ соотношения —
   `PREEXISTING_H7_3_RECONCILIATION.md` (дополнительный документ,
   назначение объяснено в §2).

3. **По существу архитектуры противоречия НЕТ.** Настоящий пакет
   СОГЛАСОВАН с ратифицированными решениями владельца PD-1…PD-20
   (приняты как действующие owner decisions, см.
   `OWNER_DECISION_MATRIX.md` §1) и с утверждённой спецификацией
   H.7.2; новое содержание — переработка в структуру настоящего
   задания (17 обязательных документов, включая новые артефакты
   TRACEABILITY_MATRIX и THREAT_AND_FAILURE_ANALYSIS) плюс
   актуализация интеграционного анализа Risk Gate под ФАКТИЧЕСКУЮ
   реализацию H.7.2.5 (ратифицированный набор был построен, когда
   `risk_gate/` отсутствовал — «[ФАКТ] Пакет risk_gate/ ещё не
   реализован», README_H7_3.md §«Архитектурная основа»).

4. **Статус после правки H.7.3.1 (COLLISION CORRECTION).** Первая
   поставка (коммит владельца `c8c475f`) перезаписала 4 файла;
   настоящий исправленный ZIP устраняет это: четыре файла включены
   в него ТОЛЬКО в исходных ратифицированных редакциях (побайтное
   восстановление из `ac95359`; совпадение SHA-256 с таблицей п. 1
   проверено пересчётом), а новые редакции вынесены в файлы
   SUPPLEMENT с новыми именами (ни одно имя не конфликтует с
   исходным набором). Пункты 1–3 выше сохранены как историческое
   описание первой поставки. Решение о каноническом соотношении
   двух наборов (NQ-1) остаётся за владельцем; настоящая правка
   его не подменяет. [Пометка H.7.3.2.1: эта фраза —
   ИСТОРИЧЕСКАЯ, действовала до ратификации H.7.3.2; решено
   владельцем — NQ-1 OPTION B — MERGE (APPROVED); нормативная
   запись — NQ_OWNER_DECISION_RATIFICATION_20261203.md §1;
   актуальный статус — §5–§6 настоящего README.]

---

## 1. Что такое Virtual Position (и что НЕ)

Virtual Position — исключительно исследовательская модель
виртуального состояния позиции системы Samsung V4
(READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY; NO LIVE
ORDERS / NO REAL MONEY). Компонент `virtual_position/` (H.7.3,
имя утверждено владельцем — V-11=ACCEPT, H.6.2.1) — «Virtual
Position Manager (VPM)»: детерминированный конечный автомат
виртуальной позиции + детерминированный учёт + поставщик
read-only снимков состояния для RiskContext-адаптера.

VPM ДЕЛАЕТ: применяет пару (DC-5 SignalRecord, DC-6 RiskVerdict)
ТОЛЬКО при `verdict.allowed=True` с обязательной валидированной
ExecutionPrice (DIRECT v1); ведёт append-only журнал переходов;
ведёт идемпотентность; обрабатывает RESET служебной записью
RESET_CLEARING без фиктивного PnL; вычисляет realized PnL и
экспозицию ТОЛЬКО из данных владельца; предоставляет снимки шести
групп H.7.2 для glue-адаптера RiskContext.

VPM НЕ ДЕЛАЕТ: не генерирует сигналы; не считает индикаторы; не
принимает стратегических решений; не переоценивает риск; не меняет
вердикты; не исполняет брокерски; не строит RiskContext (PD-16);
не пишет DC-9 (H.7.4); не выбирает цену (PD-6); не создаёт ордера
(N-12 — H.7.5); не поддерживает partial close/пирамидинг (PD-2/PD-5);
не конвертирует валюты (PD-12); не агрегирует кросс-экземплярно
(PD-10); не выполняет backtest; не загружает исторические данные;
не добавляет сетевого взаимодействия. Концепция Force Trade в
проекте отсутствует.

## 2. Состав документации H.7.3 после консолидации H.7.3.2 и коррекции H.7.3.5 (61 файл)

Каталог содержит ЕДИНУЮ консолидированную документацию стадии
(NQ-1 — OPTION B — MERGE, ратифицировано H.7.3.2): исходный
ратифицированный набор + supplement-пакет. Навигация по полномочиям
документов — §6.

**(a) Исходный ратифицированный набор H.7.3.4.2.1 — 38 файлов**
(37 .md + SHA256_MANIFEST.txt; перечень и хеши — в самом манифесте):
нормативное ядро архитектуры VPM, протоколы коррекций
H.7.3.1–H.7.3.4.2.1 (исторические материалы) и четыре файла,
восстановленные побайтно в H.7.3.1 (`ARCHITECTURE_H7_3.md`,
`OWNER_DECISION_MATRIX.md`, `IMPLEMENTATION_ROADMAP.md`,
`SHA256_MANIFEST.txt`) — НЕ изменяются.

**(b) Supplement-пакет (структура задания H.7.3 + коррекция
H.7.3.5) — 23 файла:**

```
README.md                              — этот файл: обзор; уведомление §0;
                                         DOCUMENT AUTHORITY AND NAVIGATION (§6)
ARCHITECTURE_H7_3_SUPPLEMENT_20261203.md — мастер-документ структуры задания
VIRTUAL_POSITION_DOMAIN_MODEL.md       — доменная модель
VIRTUAL_POSITION_LIFECYCLE.md          — FSM статусов, guards 0–9
RISK_GATE_INTEGRATION_CONTRACT.md      — контракт данных VPM ↔ Risk Gate;
                                         §11 — нормативный статус источников
                                         (NQ-2), §1 — ратификация NQ-6
SIGNAL_INTEGRATION_CONTRACT.md         — контракт 4 signal_kind
ACCOUNTING_MODEL.md                    — модель учёта
EVENT_PROCESSING_AND_IDEMPOTENCY.md    — протоколы событий и идемпотентности
                                         (PD-20; bootstrap/api-якоря)
RESET_AND_RECOVERY.md                  — RESET/recovery (RQ-9; CONFLICTING_RESET)
ERROR_MODEL.md                         — классификация ошибок
PUBLIC_API_PROPOSAL.md                 — предложение публичного API
OWNER_DECISION_MATRIX_SUPPLEMENT_20261203.md — PD-1…PD-20 перечислены БЕЗ
                                         переутверждения; NQ-1…NQ-9
                                         (§5 — ратификация H.7.3.2)
NQ_OWNER_DECISION_RATIFICATION_20261203.md — НОРМАТИВНАЯ запись
                                         ратификации NQ-1…NQ-9 (H.7.3.2)
TRACEABILITY_MATRIX.md                 — трассируемость (§2.а — строки NQ)
THREAT_AND_FAILURE_ANALYSIS.md         — угрозы/отказы
IMPLEMENTATION_ROADMAP_SUPPLEMENT_20261203.md — план реализации;
                                         §1 — ратифицированная
                                         последовательность запуска
                                         (NQ-9 DEFERRED —
                                         историческое; H.7.3.5:
                                         гейт выполнен, SOW не
                                         авторизован)
ARCHITECTURE_CHANGELOG.md              — изменения (§5 — правка H.7.3.2)
PREEXISTING_H7_3_RECONCILIATION.md     — сверка с исходным набором
                                         (историческое описание)
SHA256_MANIFEST_H7_3_SUPPLEMENT_20261203.txt — манифест supplement-пакета
                                         (18 записей .md; сам исключён;
                                         историческая редакция H.7.3.2)
H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md — НОРМАТИВНАЯ запись
                                         решения владельца: PD-10
                                         GROSS NON-NEGATIVE
                                         EXPOSURE (H.7.3.5)
H7_2_5_LOCAL_VERIFICATION_RECORD_20261203.md — фиксация локальной
                                         проверки владельца H7.2.5
                                         (782 passed, 1 skipped;
                                         H.7.3.5)
H7_3_5_CROSS_DOCUMENT_AUDIT.md         — сквозной аудит
                                         согласованности (H.7.3.5)
SHA256_MANIFEST_H7_3_5_PD10_ACCEPTANCE.txt — манифест хешей
                                         новых/изменённых файлов
                                         H.7.3.5 (сам исключён)
```

Все supplement-документы — ДОПОЛНЕНИЯ и уточнения к исходному
набору; ни один не заменяет исходный документ автоматически (NQ-1).
Ратифицированная матрица решений владельца: PD-1…PD-20 —
OWNER_DECISION_MATRIX.md (исходный набор); NQ-1…NQ-9 —
NQ_OWNER_DECISION_RATIFICATION_20261203.md +
OWNER_DECISION_MATRIX_SUPPLEMENT_20261203.md §5.

## 3. Порядок чтения

(Порядок чтения supplement-пакета; исходный ратифицированный набор
H.7.3.4.2.1 читается по своему README_H7_3.md. Новые редакции трёх
коллидирующих документов первой поставки читаются в файлах
SUPPLEMENT.)

1. Этот README (статус, уведомление §0, навигация §6).
2. `NQ_OWNER_DECISION_RATIFICATION_20261203.md` — ратифицированные
   решения NQ-1…NQ-9 (нормативный статус).
3. `PREEXISTING_H7_3_RECONCILIATION.md` — соотношение с уже
   находящимся в репозитории набором H.7.3.4.2.1.
4. `ARCHITECTURE_H7_3_SUPPLEMENT_20261203.md` →
   `VIRTUAL_POSITION_DOMAIN_MODEL.md` →
   `VIRTUAL_POSITION_LIFECYCLE.md` (ядро архитектуры — дополнение).
5. `RISK_GATE_INTEGRATION_CONTRACT.md` +
   `SIGNAL_INTEGRATION_CONTRACT.md` (интеграционные контракты).
6. `ACCOUNTING_MODEL.md` + `EVENT_PROCESSING_AND_IDEMPOTENCY.md` +
   `RESET_AND_RECOVERY.md` + `ERROR_MODEL.md` (модели состояния,
   протоколов и отказов).
7. `PUBLIC_API_PROPOSAL.md` →
   `OWNER_DECISION_MATRIX_SUPPLEMENT_20261203.md` (§5) →
   `TRACEABILITY_MATRIX.md` → `THREAT_AND_FAILURE_ANALYSIS.md` →
   `IMPLEMENTATION_ROADMAP_SUPPLEMENT_20261203.md` →
   `ARCHITECTURE_CHANGELOG.md`.
8. `H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md` (решение
   владельца PD-10, H.7.3.5) +
   `H7_2_5_LOCAL_VERIFICATION_RECORD_20261203.md` (локальная
   проверка H7.2.5) + `H7_3_5_CROSS_DOCUMENT_AUDIT.md` (сквозной
   аудит H.7.3.5).

## 4. Главный принцип

Никаких скрытых решений, неявных fallback, автоматических
предположений о цене/направлении/количестве/свежести; недостаток
данных → явный fail-closed отказ с диагностируемой причиной; если
публичные контракты не дают доказуемого ответа — это фиксируется как
архитектурная зависимость или OWNER DECISION REQUIRED, а не
маскируется новой формулой. PERMITTED (для любого signal_kind)
означает ТОЛЬКО «кандидат прошёл применимые проверки Risk Gate и
может быть передан следующему инфраструктурному слою» — НЕ создание
позиции, НЕ исполнение сделки, НЕ команда закрытия.

## 5. Статус и границы поставки

* Архитектура согласована с: принятыми стадиями H.2/H.3/H.5/H.6/
  H.7.0/H.7.1 (только публичные API); утверждённой спецификацией
  H.7.2 (пост-коррекционной редакцией); ратифицированными решениями
  владельца PD-1…PD-20 (H.7.3.1) и RQ-1…RQ-12 (H.7.2.4); V-1…V-12
  (H.6.2.1). Перечисление PD-1…PD-20 в
  OWNER_DECISION_MATRIX_SUPPLEMENT_20261203.md НЕ переутверждает их
  автоматически: их статус определяется исходным ратифицированным
  набором H.7.3.4.2.1. NQ-1…NQ-8 ратифицированы владельцем
  (H.7.3.2); NQ-9 — DEFERRED
  (DEFERRED_PENDING_H7_2_5_OWNER_LOCAL_ACCEPTANCE) [историческая
  формулировка H.7.3.2; актуальный статус NQ-9 — H.7.3.5:
  LOCAL_ACCEPTANCE_GATE_SATISFIED —
  IMPLEMENTATION_SOW_NOT_AUTHORIZED, см. ниже].
* Реализация `risk_gate/` (H.7.2.5) использована как СПРАВОЧНАЯ:
  соответствие ей проверено и зафиксировано
  (RISK_GATE_INTEGRATION_CONTRACT.md §10), но окончательное принятие
  реализации остаётся за владельцем; архитектура H.7.3 опирается на
  утверждённую спецификацию H.7.2. Локальная проверка владельца
  ВЫПОЛНЕНА (H.7.3.5: H7_2_5_LOCAL_VERIFICATION_RECORD_20261203.md
  — LOCAL_VERIFICATION_PASSED — OWNER REVIEWED; 782 passed,
  1 skipped); формальное разрешение на реализацию H.7.3 этим
  статусом НЕ подменяется.
* Изменяемые файлы вне каталога H.7.3: НЕТ. Изменения H.2/H.3/H.5/
  H.6/H.7.0/H.7.1/H.7.2 и `risk_gate/`: НЕТ. Код/тесты/секреты/.env:
  ОТСУТСТВУЮТ.
* Исходный набор H.7.3.4.2.1 сохранён (38 файлов: 37 .md +
  SHA256_MANIFEST.txt): 34 файла настоящим ZIP не затрагиваются,
  4 файла включены в ИСХОДНЫХ ратифицированных редакциях (побайтное
  восстановление из `ac95359`, проверка SHA-256 — §0 п. 1 и
  ARCHITECTURE_CHANGELOG.md §4). Ни один новый документ не
  объявляется канонической заменой без решения владельца.
  В H.7.3.2 подтверждено: защищённые файлы и исходный набор
  38 файлов не изменялись.
* Локальное тестирование реализации и окончательная приёмка кода
  НЕ выполнялись и НЕ заявляются (реализация `virtual_position/`
  не начата). Статус: **READY FOR OWNER REVIEW**.
  Решения NQ-1…NQ-9 ратифицированы (H.7.3.2): NQ-1…NQ-8 —
  APPROVED; NQ-9 — гейт локальной приёмки H7.2.5 ВЫПОЛНЕН
  (H.7.3.5: LOCAL_ACCEPTANCE_GATE_SATISFIED —
  IMPLEMENTATION_SOW_NOT_AUTHORIZED; запуск implementation SOW —
  ОТДЕЛЬНОЕ решение владельца; исторический статус
  DEFERRED_PENDING_H7_2_5_OWNER_LOCAL_ACCEPTANCE сохранён как
  исторический); PD-1…PD-20 автоматически не переутверждаются;
  PD-10 — семантика экспозиции обновлена владельцем (H.7.3.5,
  GROSS NON-NEGATIVE EXPOSURE —
  H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md).


## 6. DOCUMENT AUTHORITY AND NAVIGATION (NQ-1, H.7.3.2)

Канонический источник истины — ОДИН: исходный ратифицированный
набор H.7.3 (линия H.7.3.1 → H.7.3.4.2.1). Supplement-документы НЕ
заменяют исходные документы автоматически; нормативная сила
supplement-документов возникает ТОЛЬКО из явных решений владельца
(NQ_OWNER_DECISION_RATIFICATION_20261203.md).

### 6.1 Исходные нормативные документы (канонический источник)

* Набор H.7.3.4.2.1 — 38 файлов (37 .md + SHA256_MANIFEST.txt;
  перечень и хеши — SHA256_MANIFEST.txt).
* Нормативное ядро архитектуры: `README_H7_3.md`;
  `ARCHITECTURE_H7_3.md`; `DATA_CONTRACTS_H7_3.md`;
  `VIRTUAL_POSITION_MODEL.md`; `POSITION_LIFECYCLE_MODEL.md`;
  `RISK_CONTEXT_DATA_PROVIDER.md`;
  `EXECUTION_PRICE_PROVENANCE_CONTRACT.md`;
  `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md`;
  `ACCOUNTING_AND_PNL_MODEL.md`; `IDEMPOTENCY_REPLAY_AND_RESET.md`;
  `AUDIT_AND_EVENT_MODEL.md`; `PUBLIC_API_AND_DEPENDENCIES.md`;
  `DOWNSTREAM_INTEGRATION.md`; `OWNER_DECISION_MATRIX.md`
  (PD-1…PD-20); `IMPLEMENTATION_ROADMAP.md`;
  `COMPATIBILITY_AND_PROTECTED_FILES.md`;
  `SAFETY_AND_SECURITY_REVIEW.md`.
* Четыре файла, восстановленные побайтно в H.7.3.1, — НЕЗЫБЛЕМЫ:
  `ARCHITECTURE_H7_3.md`, `OWNER_DECISION_MATRIX.md`,
  `IMPLEMENTATION_ROADMAP.md`, `SHA256_MANIFEST.txt`.

### 6.2 Supplement-документы (дополнения и уточнения; НЕ замены)

* Структура задания H.7.3: этот README;
  `ARCHITECTURE_H7_3_SUPPLEMENT_20261203.md`;
  `VIRTUAL_POSITION_DOMAIN_MODEL.md`; `VIRTUAL_POSITION_LIFECYCLE.md`;
  `RISK_GATE_INTEGRATION_CONTRACT.md`;
  `SIGNAL_INTEGRATION_CONTRACT.md`; `ACCOUNTING_MODEL.md`;
  `EVENT_PROCESSING_AND_IDEMPOTENCY.md`; `RESET_AND_RECOVERY.md`;
  `ERROR_MODEL.md`; `PUBLIC_API_PROPOSAL.md`;
  `TRACEABILITY_MATRIX.md`; `THREAT_AND_FAILURE_ANALYSIS.md`;
  `IMPLEMENTATION_ROADMAP_SUPPLEMENT_20261203.md`;
  `ARCHITECTURE_CHANGELOG.md`.
* Ратификация решений: `OWNER_DECISION_MATRIX_SUPPLEMENT_20261203.md`
  (PD-1…PD-20 перечислены без переутверждения; NQ-1…NQ-9 — §5);
  `NQ_OWNER_DECISION_RATIFICATION_20261203.md` (нормативная запись
  ратификации).
* Сверка наборов (история): `PREEXISTING_H7_3_RECONCILIATION.md`.
* Манифест supplement-пакета:
  `SHA256_MANIFEST_H7_3_SUPPLEMENT_20261203.txt` (18 записей .md;
  сам исключён; историческая редакция H.7.3.2 — текущие хеши
  изменённых в H.7.3.5 файлов — манифест H.7.3.5).
* Коррекция H.7.3.5 (PD-10 GROSS; локальная проверка H7.2.5):
  `H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md` (нормативная
  запись решения владельца);
  `H7_2_5_LOCAL_VERIFICATION_RECORD_20261203.md` (фиксация
  результатов локальной проверки);
  `H7_3_5_CROSS_DOCUMENT_AUDIT.md` (сквозной аудит);
  `SHA256_MANIFEST_H7_3_5_PD10_ACCEPTANCE.txt` (текущие хеши
  новых/изменённых файлов H.7.3.5; сам исключён).

### 6.3 Исторические материалы (не являются действующими контрактами)

* Отчёты коррекций исходного набора: `H7_3_1_OWNER_DECISIONS.md`,
  `H7_3_2_*`, `H7_3_3_*`, `H7_3_4_*` (CORRECTION_REPORTS,
  CROSS_DOCUMENT_AUDITS, матрицы восстановления), `OPEN_DECISIONS.md`,
  `ARCHITECTURE_REVIEW_REPORT.md`, `CHANGE_REPORT.md` — история
  принятия решений; действующие формулировки — в нормативном ядре
  (6.1).

### 6.4 Актуальная матрица owner decisions

* PD-1…PD-20 — `OWNER_DECISION_MATRIX.md` (ратифицированы H.7.3.1;
  действуют; НЕ переутверждаются автоматически).
* RQ-1…RQ-12 — H.7.2.4 (`OWNER_DECISIONS_RATIFICATION_H7_2_4.md`,
  каталог H.7.2).
* V-1…V-12 — H.6.2.1.
* NQ-1…NQ-8 — APPROVED (H.7.3.2;
  `NQ_OWNER_DECISION_RATIFICATION_20261203.md` §1–§9);
  NQ-9 — гейт локальной приёмки ВЫПОЛНЕН (H.7.3.5:
  LOCAL_ACCEPTANCE_GATE_SATISFIED —
  IMPLEMENTATION_SOW_NOT_AUTHORIZED); исторический статус
  DEFERRED_PENDING_H7_2_5_OWNER_LOCAL_ACCEPTANCE (§10) сохранён
  как исторический; запуск SOW — отдельное решение владельца.
* PD-10 (H.7.3.5) — GROSS NON-NEGATIVE EXPOSURE
  (`H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md`); остальные
  PD-1…PD-20 — без изменений, без переоткрытия.

### 6.5 Статус H.7.2.5 и путь к implementation SOW

* `risk_gate/` (H.7.2.5) — технический reference (NQ-2 —
  OPTION A); локальная проверка владельца ВЫПОЛНЕНА
  (H7_2_5_LOCAL_VERIFICATION_RECORD_20261203.md —
  LOCAL_VERIFICATION_PASSED — OWNER REVIEWED; историческая
  формулировка «предварительная проверка, приёмка не выполнена» —
  до H.7.3.5); нормативный источник — утверждённая спецификация
  H.7.2 (RISK_GATE_INTEGRATION_CONTRACT §11).
* implementation SOW H.7.3 — НЕ начат
  (IMPLEMENTATION_SOW_NOT_AUTHORIZED). Условие NQ-9 — локальная
  приёмка H.7.2.5 — ВЫПОЛНЕНО (H.7.3.5); запуск SOW — ОТДЕЛЬНОЕ
  явное решение владельца; реализация `virtual_position/` —
  только после отдельного разрешения владельца
  (IMPLEMENTATION_ROADMAP_SUPPLEMENT_20261203.md §1). Будущий SOW
  появится как новый документ владельца в каталоге H.7.3; имя и
  форма — за владельцем.
