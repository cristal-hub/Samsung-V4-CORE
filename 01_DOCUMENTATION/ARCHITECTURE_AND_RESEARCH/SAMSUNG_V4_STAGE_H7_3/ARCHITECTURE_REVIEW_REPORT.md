# SAMSUNG V4 — STAGE H.7.3.0
# ARCHITECTURE_REVIEW_REPORT — ОТЧЁТ АРХИТЕКТУРНОГО АУДИТА (ПРЕДЛОЖЕНИЕ)

**Дата:** 2026-12-02 (стадия H.7.3.0 — Architecture Discovery & Design).
**База:** `b5463a92d3b50c8c38d1e6d19ecf79c6c3864d5e` (H.7.2.3).
**Тип:** отчёт о фактических проверках, выполненных при подготовке
архитектурного пакета H.7.3.0; каждая проверка выполнена фактически
по коду/документам базы; там, где проверка невозможна, это указано
прямо (без «PASS» для невыполненных проверок).

---

## 1. Объём изученного (факт)

* Полное чтение: `DATA_CONTRACTS.md` (§1–§12) и
  `DOWNSTREAM_ARCHITECTURE.md` (§1–§9) H.6.2; полный каталог H.7.2
  (20 файлов, включая H.7.2.3) — изучен при подготовке H.7.2.3 и
  перепроверен по ключевым разделам; целевые чтения H.7.0/H.7.1/H.5/
  H.3/H.6/Stage A: README, модели, reader/notices/events/state/
  instance/manager/decision_model/dispatcher/event_loop/bar_source/
  run_registry/lifecycle_controller/persistence (файловые ссылки в
  тексте пакета).
* Проверка коммитов: `b5463a92` — обязательная ссылка; предки
  266179a/3762af4 — предшествующие поставки H.7.2.2/H.7.2.3;
  различие `b5463a92` против H.7.2.2-состояния — только добавление
  4 файлов H.7.2.3 [ФАКТ git diff 266179a..3762af4].

## 2. Ключевые выводы discovery (факты, на которых стоит дизайн)

1. **Пробел цены/количества/стороны** [ФАКТ]: DecisionResult не
   содержит price/qty/side; единственные публичные ценовые источники
   — H.3 `state_payload().last_price/last_bar`; бар-прогоны не
   заполняют last_price. → MarketDataView + PD-3/PD-4/PD-6.
2. **DC-7 — заготовка, не контракт** [ФАКТ документа]: количественные
   поля nullable до политик [V-2/V-3/V-4], состав transition_kind
   [ОТКРЫТО V-6], position_id [ОТКРЫТО V-1] → детализация
   DATA_CONTRACTS_H7_3 + PD-1…PD-20 без переоткрытия V-*.
3. **Граница PERMITTED** [ФАКТ H.7.2]: allowed=True — разрешение
   передачи, не приказ; EXIT — integrity-only; переоценка запрещена →
   протокол apply() (§3 POSITION_LIFECYCLE).
4. **RiskContext строит glue** [ФАКТ RQ-4 A]: VPM — поставщик
   состояния; адаптер — glue/отдельное решение (PD-16).
5. **RESET-правила (а)(б)(в) DC-2 обязательны для всех downstream**
   [ФАКТ] → модель VPM-RESET (IDEMPOTENCY §5) зеркалирует RiskGate.
6. **Ордера — только H.7.5** [ФАКТ N-12] → DIRECT-режим v1 + шов
   FILL (DOWNSTREAM_INTEGRATION §4).
7. **Кросс-экземплярный портфель отложен (V-10)** [ФАКТ] →
   instance-scope v1 (PD-10).

## 3. Матрица перекрёстной согласованности (§16 задачи)

| # | Upstream контракт/факт | Документ H.7.3 (раздел) | Результат согласованности |
|---|---|---|---|
| 1 | H.5 lifecycle: только владелец; downstream не вызывает lifecycle [ФАКТ lifecycle_controller] | ARCHITECTURE §3.1; PUBLIC_API §2 | СОГЛАСОВАНО — VPM не вызывает H.3/H.5 |
| 2 | H.5 порядок T-1, exactly-one-outcome, без буферизации R-1 [ФАКТ event_loop] | ARCHITECTURE §5; PRICE §2/§4 | СОГЛАСОВАНО — потоковый порядок принят; next-bar-open отклонён в v1 |
| 3 | H.5/H.3 RESET: epoch+1, OutOfOrderEvent, реестры не трогаются downstream [ФАКТ] | IDEMPOTENCY §5; LIFECYCLE §7 | СОГЛАСОВАНО — floor-страж, N-14 ключи |
| 4 | H.6: Q-6 таксономия; decision_sha256 identity; P-19 дедуп [ФАКТ decision_model] | DATA_CONTRACTS §2; IDEMPOTENCY §1 | СОГЛАСОВАНО — decision_sha256 ключ слоя; результат H.6 не читается |
| 5 | H.6 P-23/P-24 модель ошибок [ФАКТ errors.py] | ARCHITECTURE §9; PUBLIC_API §5 | СОГЛАСОВАНО — зеркало (Config/Input/State/Evaluation) |
| 6 | H.7.0 DC-1…DC-4: типы, идемпотентность Reader, ResetNotice поля [ФАКТ notices.py:108-115] | ARCHITECTURE §3.1; IDEMPOTENCY §5.3 | СОГЛАСОВАНО — VPM не получает DC-3/DC-4; ResetNotice — единственный управляющий элемент |
| 7 | H.7.1 DC-5: signal_kind словарь (V-11), Q-7 инвариант, NO/ERROR — без вердиктов [ФАКТ] | LIFECYCLE §3 шаг 1; IDEMPOTENCY §1 | СОГЛАСОВАНО — VPM принимает только ENTRY/EXIT; NO/ERROR → протокол |
| 8 | H.7.2 DC-6: allowed ⇔ PERMITTED; signal_kind verbatim (§2.3.13); EXIT pass-through (§2.3.11); RISK_POLICY_ABSENT только ENTRY [ФАКТ H.7.2.3] | ARCHITECTURE §1; LIFECYCLE §3 шаг 2-3 | СОГЛАСОВАНО — протокол apply() зеркалирует; переоценки нет |
| 9 | H.7.2 F-1 строгое равенство (RQ-5; сохранено H.7.2.3) [ФАКТ] | RCP §2; DATA_CONTRACTS §5 | СОГЛАСОВАНО — MarketDataView/снимки несут якоря; адаптер проверяет |
| 10 | H.7.2 классы A/B/C/D и журнал ERROR-исходов (audit-only) [ФАКТ H.7.2.3] | ARCHITECTURE §9; LIFECYCLE §3 | СОГЛАСОВАНО — зеркала: InputError без записей; data_violation audit-only без реестра |
| 11 | H.7.2 RISK_CONTEXT_SECTIONS/поля шести групп [ФАКТ DATA_CONTRACTS_H7_2 §5.1] | RCP §3 | СОГЛАСОВАНО — поля/имена точно перенесены; честность доступности (PD-10/PD-14) |
| 12 | H.7.2 RQ-4 A: контекст строит glue; прямое чтение Risk Gate запрещено [ФАКТ] | RCP §1; DOWNSTREAM §6 | СОГЛАСОВАНО — VPM не строит RiskContext |
| 13 | H.6.2 DC-7: identity-зеркало, родословная, «ровно один раз», RESET_CLEARING, allowed=False → ошибка состояния, цена только из данных владельца [ФАКТ документа] | DATA_CONTRACTS §2-§4; LIFECYCLE; ACCOUNTING | СОГЛАСОВАНО — детализация без противоречий; отличия только внутри помеченного [ОТКРЫТО V-6] состава (PD-2/PD-15/PD-17) |
| 14 | H.6.2 DC-8/N-12: order-like только H.7.5; fail-closed активация [ФАКТ] | DOWNSTREAM §4; PRICE §1/§5 | СОГЛАСОВАНО — DIRECT v1; VPM не создаёт ордеров |
| 15 | H.6.2 DC-9/N-10: единый аудит — Ledger; сверка digest [ФАКТ] | AUDIT §5-§6 | СОГЛАСОВАНО — VPM только предоставляет журнал/digest |
| 16 | H.6.2 V-9=B: event time + processing timestamp вне identity [ПРИНЯТО] | DATA_CONTRACTS §8; AUDIT §2 | СОГЛАСОВАНО — оба поля не-identity |
| 17 | H.6.2 N-15 родословная; N-22 config_sha256; N-20 fail-closed; N-23 детерминизм [ПРЕДЛОЖЕНИЕ-прецеденты] | DATA_CONTRACTS §2; ARCHITECTURE §4 | СОГЛАСОВАНО |
| 18 | H.6.2 V-10: кросс-экземпляр не встраивается [ФАКТ] | RCP §3.4; DOWNSTREAM §7 | СОГЛАСОВАНО — instance-scope v1 (PD-10) |
| 19 | H.2/H.3: отсутствие currency/units/side/qty [ФАКТ grep] | POSITION_MODEL §3-§4; ACCOUNTING §6 | СОГЛАСОВАНО — пробелы превращены в PD-3/PD-12, не в допущения |
| 20 | Stage A: не потребляется H.2+ кроме конфигурации [ФАКТ compat-документ] | COMPATIBILITY §3 | СОГЛАСОВАНО |

## 4. Внутренняя согласованность пакета (проверено сканом)

1. Единая последовательность стражей apply(): ARCHITECTURE §9 ↔
   POSITION_LIFECYCLE §3 ↔ PUBLIC_API §3 (docstring) — один порядок,
   одинаковые исходы.
2. Словари: DATA_CONTRACTS §4.1/§9 ↔ AUDIT §1-§2 ↔ LIFECYCLE §2 —
   имена kinds/статусов/причин совпадают (7 kinds v1; 4 журнальных
   kind).
3. PD-ссылки: все ссылки PD-1…PD-20 в документах соответствуют
   матрице (PD-17 — идемпотентность; PD-20 — watermark; PD-18 —
   EXIT-связь; PD-19 — аудит-модель).
4. Ни один документ не присваивает VPM запретённые функции (скан
   «создаёт/вызывает check()/брокер/ордер» — только в запретах).
5. «PERMITTED ≠ приказ» отражено в ARCHITECTURE §1, DOWNSTREAM §1,
   LIFECYCLE §3 — единая формулировка.
6. RESET-поведение: IDEMPOTENCY §5 ↔ LIFECYCLE §7 ↔ DATA_CONTRACTS
   §10 — согласовано (RESET_CLEARING/очистка/журнал).

## 5. Обнаруженные пробелы upstream (документированы, не изобретены)

| Пробел | Как отражён |
|---|---|
| нет side/direction | PD-3 (upstream изменение — только будущая коррекционная стадия) |
| нет quantity/sizing | PD-4 (V-2) |
| нет цены в DC-5/DC-6 | MarketDataView (PD-6/V-3) |
| last_price=None в бар-прогонах | базис CURRENT_BAR_CLOSE (PD-6) |
| нет delivery block-выходов H.2 (close_fraction) | PD-5 ограничение |
| нет валют/единиц | PD-12 |
| нет кросс-экземплярного агрегата | V-10/PD-10 |
| реализация H.7.2 отсутствует | ROADMAP §1 предусловие |

## 6. Проверки, НЕ выполнявшиеся (указано прямо)

Динамические тестовые прогоны (реализация запрещена); проверка
будущей реализации Risk Gate/H.7.4/H.7.5 (стадий ещё нет);
commit/push в GitHub (запрещены); оценка производительности
(вне архитектурной стадии).

## 7. Заключение

Архитектура H.7.3.0: (а) не противоречит ни одному проверенному
upstream-контракту (матрица §3 — 20/20 согласовано); (б) все
нерешаемые из контрактов вопросы вынесены в PD-1…PD-20 со статусом
PENDING_OWNER_DECISION; (в) ни одно решение владельца верхнего
потока (V-1…V-12, RQ-1…RQ-12) не переоткрыто и не присвоено;
(г) запрещённая функциональность отсутствует на уровне архитектуры
(не «выключена» — не существует). Реализация H.7.3 НЕ активируется
до утверждений OWNER_DECISION_MATRIX и ТЗ владельца.
