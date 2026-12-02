# SAMSUNG V4 — STAGE H.7.3.0
# IMPLEMENTATION_ROADMAP — ПЛАН РЕАЛИЗАЦИИ ПОСЛЕ УТВЕРЖДЕНИЯ (ПРЕДЛОЖЕНИЕ)

**Дата:** 2026-12-02 (стадия H.7.3.0 — Architecture Discovery & Design).
**База:** `b5463a92d3b50c8c38d1e6d19ecf79c6c3864d5e` (H.7.2.3).
**Статус:** [ПРЕДЛОЖЕНИЕ] — план АКТИВИРУЕТСЯ только после: (1)
заполнения владельцем `OWNER_DECISION_MATRIX.md` (PD-1…PD-20,
блокирующий список §2) и снятия связанных V-1/V-2/V-3/V-4/V-6/V-7/V-10;
(2) реализации H.7.2 Risk Gate (`risk_gate/` — пакет в репозитории
ещё отсутствует [ФАКТ состава]); (3) отдельного ТЗ владельца на
реализацию H.7.3 (прецедент ТЗ-модели стадий). RESEARCH ONLY /
ARCHITECTURE ONLY — в этой поставке НОЛЬ кода.

---

## 1. Предусловия реализации (порядок обязателен)

1. Архитектурный пакет H.7.3.0 принят владельцем (настоящая поставка).
2. Решения PD-1…PD-20 утверждены (блокирующие — OWNER_DECISION_MATRIX
   §2); связанные V-x сняты в реестре владельца.
3. Реализован и принят H.7.2 Risk Gate (зависимость по публичному
   RiskVerdict — PUBLIC_API §2); реализация H.7.2 сама ждёт решения
   RQ-1…RQ-12 H.7.2 и V-5.
4. ТЗ реализации H.7.3 от владельца (состав тестов, критерии приёмки,
   границы).
5. Прогон полного регресса принятых стадий (эталон последней
   известной метки: H.7.1 = 53 passed, H.7.0 = 62 passed, H.6 = 180
   passed, H.2 = 159 passed + 1 skipped, H.3 = 150 passed, H.5 = 85
   passed [ФАКТ TEST_RESULTS H.7.1.1]; актуальные метки — по
   TEST_RESULTS текущего репозитория на момент ТЗ).

## 2. Порядок работ (компоненты — ARCHITECTURE §2)

| Шаг | Содержание | Зависит от |
|---|---|---|
| 1 | `errors.py` + словари (model.py константы) | PD-2/PD-15/PD-17 (состав kinds) |
| 2 | `policy.py` PositionOperationPolicy + валидация + position_config_sha256 | PD-3/PD-4/PD-6/PD-7/PD-8/PD-11/PD-12 |
| 3 | `model.py` контракты (VirtualPosition, PositionTransition, MarketDataView, Views) + canonical-хеши | PD-1 |
| 4 | `journal.py` PositionJournal (зеркало ReaderJournal [ФАКТ]) | PD-19 |
| 5 | `state_machine.py` FSM + стражи apply() (POSITION_LIFECYCLE §3) | PD-2/PD-5/PD-14/PD-15/PD-17/PD-18 |
| 6 | `manager.py` фасад (apply/on_reset/реестры/floor) | все выше + PD-17 |
| 7 | `views.py` PortfolioView builder + freshness/completeness | PD-9/PD-10/PD-14/PD-16/PD-20 |
| 8 | интеграционная стыковка с glue (MarketDataView, адаптер RiskContext — вне пакета) | PD-16 |
| 9 | тесты (группы A–F ниже) + регресс принятых стадий | всё |

## 3. Матрица тестов (план)

| Группа | Сценарии | Закрывает |
|---|---|---|
| **A. Протокол и маршрутизация** | apply() только при allowed=True (иначе PositionStateError — протокол DC-7 [ФАКТ]); signal_kind ∈ {ENTRY, EXIT} (NO/ERROR — InputError); связка пары (signal_sha256/decision_sha256/identity-поля/signal_kind) — невязка → StateError; self-hash верификация DC-5/DC-6 | §3 POSITION_LIFECYCLE; DC-7 |
| **B. Жизненный цикл** | ENTRY@FLAT → OPENED; ENTRY@OPEN → политика PD-2 (diag-ignore/INCREASED); EXIT@OPEN → CLOSED (v1 полный остаток); EXIT@FLAT → REJECTED_SIGNAL_WITHOUT_POSITION (V-6); частичное закрытие PD-5 (Σ-инвариант закрытий == opened_qty); повтор решения → StateError (PD-17) | §2 POSITION_LIFECYCLE; словарь kinds |
| **C. Данные владельца** | view-связка (epoch/state_version) — невязка → position_data_violation, повтор после исправления; недоступная цена → POSITION_DATA_UNAVAILABLE (никогда не 0); политика неполна → PositionConfigError; смена политики при непустом реестре | PD-6/PD-8/PD-15/PD-17; §5-§6 VIRTUAL_EXECUTION_AND_PRICE |
| **D. Учёт и детерминизм** | avg-cost инварианты; realized == Σ delta; period_pnl == Σ закрытых эпохи; пересчёт из журнала бит-в-бит; одинаковый вход → бит-в-бит транзишны/хеши (N-23); replay-восстановление из журнала | ACCOUNTING §2/§8; IDEMPOTENCY §4 |
| **E. Идемпотентность/RESET/изоляция** | RESET при OPEN → RESET_CLEARING→FLAT (PD-11); RESET при FLAT → только observation; реестры/floor очищены; история сохранена (digest стабилен); устаревший RESET → StateError; повтор → no-op+audit; старая эпоха → StateError; изоляция экземпляров (обработка других продолжается) | IDEMPOTENCY §5; DC-2 правила (а)(б)(в) |
| **F. Границы/безопасность** | AST-гейты: отсутствие импортов decision_engine/runtime_orchestration/сети/файлов/времени в identity-путях; отсутствие order-like объектов (N-12); отсутствие RiskContext-конструирования; отсутствие записи DC-9; запреты §12 задачи | PUBLIC_API §6; SAFETY §2 |

## 4. Критерии приёмки (предварительные)

1. Все блокирующие PD утверждены и отражены в политике-фикстурах.
2. Группы A–F зелёные; полный регресс принятых стадий без изменений
   (защищённые пакеты не затронуты — PREVIOUS_STAGES_IMMUTABILITY-
   протокол по прецеденту H.7.0/H.7.1).
3. Детерминизм: повторный прогон по одному потоку → бит-в-бит журнал
   и digest (N-23).
4. Сверка с RiskContext-адаптером: F-1-протокол (свежесть/полнота)
   подтверждён на контрольных сценариях (включая stale-mark → раздел
   не объявлен → INDETERMINATE Risk Gate).
5. Отсутствие запрещённой функциональности (SAFETY §2) — проверено
   листингом/AST.

## 5. Оценка объёма (ориентир, не обязательство)

Зеркало масштаба H.7.0/H.7.1 (пакеты ~1.5–2.5 тыс. строк кода + тесты):
VPM по составу сопоставим с decision_stream (reader/journal/errors);
объём тестов — сопоставим с H.7.0 (62 passed) с учётом групп A–F.
Точная оценка — в ТЗ реализации.

## 6. Что НЕ входит в H.7.3 реализацию

Реализация Risk Gate (H.7.2), Audit Ledger (H.7.4), Virtual Execution
Engine (H.7.5), персистентные адаптеры (H.7.6), адаптер RiskContext
(по PD-16 — glue или отдельная будущая стадия), кросс-экземплярный
агрегатор (V-10/PD-10), любые брокерские/сетевые компоненты.
