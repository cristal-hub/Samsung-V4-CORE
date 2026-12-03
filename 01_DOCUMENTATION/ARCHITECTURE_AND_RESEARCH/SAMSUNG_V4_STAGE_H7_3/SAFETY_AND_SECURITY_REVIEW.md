# SAMSUNG V4 — STAGE H.7.3.3
# SAFETY_AND_SECURITY_REVIEW — ОБЗОР БЕЗОПАСНОСТИ И ЗАЩИТНЫХ МЕХАНИЗМОВ

**Дата:** 2026-12-02 (редакция H.7.3.3 — Targeted Critical Corrections
& Protocol Consistency Verification; DOCUMENTATION ONLY).
**База:** `b90e2f79d41c9dc7e6d95ddc282854a5f90b43c8` (H.7.3.2).
**Статус:** реализует РЕШЁННЫЕ решения владельца PD-1…PD-20 с
коррекциями H.7.3.2 (Блокеры №1/№2/№3). Зеркало роли
SAFETY_AND_SECURITY_REVIEW H.7.2.3 и принципов SAFETY_AND_STATE_MODEL
H.6.2 (S-1…S-12, VIRTUAL EXECUTION ONLY, READ ONLY DATA, P-23/P-24).

---

## 1. Режим стадии и окружение

* **VIRTUAL EXECUTION ONLY** — VPM работает исключительно в
  виртуальной/исследовательской среде; реального брокера,
  песочницы-ордеров, реальных денег НЕ существует на уровне
  архитектуры (не «флаг выключен», а отсутствие функциональности и
  её интерфейсов).
* READ ONLY DATA / RESEARCH ONLY / ARCHITECTURE ONLY (стадия —
  только документы).
* Однопроцессная, однопоточная, детерминированная топология [ФАКТ
  §6 DOWNSTREAM_ARCHITECTURE]; запрет I/O, сети, часов, случайности,
  потоков в ядре [ФАКТ конвенций/AST-гейты].

## 2. Явные не-цели

| Категория | Статус в архитектуре H.7.3.2 |
|---|---|
| генерация торговых сигналов | ЗАПРЕЩЕНА — домен H.2/H.3/H.6 |
| расчёт индикаторов | ЗАПРЕЩЕН — домен H.2/H.6 |
| entry/exit стратегические решения | ЗАПРЕЩЕНЫ — VPM применяет решения, не принимает |
| оптимизация порогов/параметров | ЗАПРЕЩЕНА |
| изменение решений Risk Gate | ЗАПРЕЩЕНО — apply только при allowed=True (протокол DC-7 [ФАКТ]) |
| broker execution / реальные или sandbox-ордера | ОТСУТСТВУЮТ — интерфейсов нет; N-12: order-like только H.7.5 |
| подключение к T-Invest/любому брокеру, сеть | ОТСУТСТВУЕТ — нет импортов и I/O-точек |
| исторические загрузки данных | ЗАПРЕЩЕНЫ — данные только через VP-1/VP-5/VP-6 от glue |
| backtesting-движок | НЕ входит |
| position sizing как расчёт | ЗАПРЕЩЁН — только явные значения (PD-4); FORBIDDEN_QUANTITY_SOURCES |
| частичное закрытие / пирамидинг | ЗАПРЕЩЕНЫ в v1 (PD-2/PD-5); явное отклонение |
| slippage-моделирование | ЗАПРЕЩЕНО (PD-8) — только provenance |
| конвертация валют | ЗАПРЕЩЕНА (PD-12) |
| RiskContext-конструирование | НЕ входит (PD-16 — внешний glue-адаптер) |
| единый аудит-конверт DC-9 | НЕ пишется VPM (PD-19; домен H.7.4) |
| кросс-экземплярное агрегирование | НЕ входит (PD-10) |

## 3. Защитные механизмы (fail-closed везде)

| Угроза | Механизм | Решение |
|---|---|---|
| применение неразрешённого кандидата | обязательное allowed=True; иначе PositionStateError [ФАКТ DC-7] | — |
| подмена сигнала/вердикта | связка-проверка + self-hash верификация DC-5/DC-6 (защита глубины) | — |
| **фальсификация/подмена цены** | цена ТОЛЬКО ExecutionPrice от доверенного provider: связка с сигналом, причинная валидация ПО ЯКОРЯМ СИГНАЛА (эпоха; decision-связь; state_version ≥ signal.state_version_after; price_source_policy-согласованность SAME_EVENT_LATER_POINT/LATER_EVENT), identity-хеш; все fallback запрещены (FORBIDDEN_PRICE_FALLBACKS) | PD-6/7/15 (Блокер №2) |
| **look-ahead** | цена «до сигнала» невозможна (state_version ≥ signal.state_version_after); same-event цена — только через заявленную политику SAME_EVENT_LATER_POINT; future-цена — только LATER_EVENT с явной причинностью; MARK_PRICE как execution запрещён | PD-6 (Блокер №2) |
| скрытый sizing | только явные значения; FORBIDDEN_QUANTITY_SOURCES; AST/тест-группа G | PD-4 |
| двойное открытие/закрытие/реализация | state-registry; терминальность CLOSED/CLEARED | PD-17 |
| **двойной учёт комиссий** | разделены accrued_entry_fee (непогашенная), fees_paid_total (историческая сумма, монотонна) и exit_fee_amount; начисление РОВНО один раз (OPENED), вычет РОВНО один раз (CLOSED; CLOSED ⇒ accrued==0 И fees_paid_total==entry+exit); повторное CLOSED невозможно; RESET_CLEARING сохраняет accrued/fees_paid_total без двойного списания | PD-8 (CORRECTION-3) |
| журнальные дубли диагностики | diagnostic dedup-реестр | PD-17 |
| «воскрешение» позиции после RESET | CLEARED терминален; epoch в position_id; epoch-страж; реестры очищены, журнал сохранён | PD-1/11 |
| применение старой эпохи | epoch-страж (EPOCH_MISMATCH); N-14 | — |
| **ложный GAP после RESET / обход последовательности через RESET** | якорная модель (CORRECTION-1): reset_version_anchor = ResetNotice.state_version_after; первое обычное событие эпохи == A+2 РОВНО ТОЛЬКО в сценарии A (обычный RESET; обязательный initialize потребляет A+1 — доказано кодом/тестами/трассировкой H7_3_3_RESET_VERSION_TRACE); сценарий B (snapshot/restore после событий) — следующее событие == K+1 от ВОССТАНОВЛЕННОГО watermark (K == J строго; J≠K → fail-closed без автоподгонки; RECOVERY_CONSISTENCY gate — H.7.3.4); смежность эпох +1; confirmed:="OPEN" до первого события; BASELINE_UNRESOLVED при отсутствии якоря (fail-closed) | PD-20 (CORRECTION-1 + H.7.3.4) |
| **ложная свежесть RiskContext** | advance-only протокол (CORRECTION-2): подтверждение события ДО контекста; контекст ТОЛЬКО при confirmed == (S.epoch, S.version_after) РОВНО; F-1 H7.2.3 НЕ ослаблен; applied ≤ confirmed; applied двигается только успешным state-changing переходом | PD-20 (CORRECTION-2) |
| **фиктивный PnL при RESET** | RESET_CLEARING без цены/комиссии/PnL (None, не ноль); pnl_unresolved=True; pre-reset снимок (вкл. accrued_entry_fee — sunk cost); вне win/loss статистики | PD-11 (Блокер №3) |
| молчаливое искажение данных | «отсутствие ≠ 0» во всех снимках (completeness); NaN/±Infinity запрещены; None ≠ 0 для fees (отсутствие поля → ConfigError) | PD-8/9/10/15 |
| несанкционированное изменение политики | frozen; position_config_sha256 в identity; смена при непустом реестре → ConfigError | PD-17 |
| тихое повреждение журнала | append-only; record_sha256/transition_sha256; digest-сверка Ledger (DC-9 [ФАКТ]) | PD-19 |
| «притворное» состояние после рестарта | UNRECOVERED до полного recover(); replay восстанавливает watermark'и + baseline всех эпох; дефект журнала → fail-closed | PD-13 (Блокер №1) |
| утечка состояния между экземплярами | изоляция per (rid, epoch); slots — 4-составный ключ H.3 [ФАКТ] | — |
| приватные поля соседних слоёв | запрещены (S-12); только публичные API | — |

## 4. Модель отказов и восстановление

* Отказ-исключение (стражи 0–6) — НОЛЬ побочных эффектов.
* Диагностические исходы — только журнальные записи (через diag
  dedup); состояние не меняется; повтор после исправления допустим
  (retryable — PUBLIC_API §5).
* PositionStateError приостанавливает слой экземпляра до ResetNotice
  (P-24); BASELINE_UNRESOLVED — до RESET с якорем/recover; другие
  экземпляры продолжаются (изоляция).
* PositionEvaluationError — изоляция одного элемента; маскирование
  запрещено (прецедент H.6.1.x [ПРИНЯТО]).
* Recovery: детерминированный replay; дыры подтверждений не
  «додумываются».

## 5. Приватность и целостность данных

* Секреты/токены: VPM не имеет доступа (нет I/O/окружения).
* Журналы — только контракты DC-5/DC-6/DC-7 + provenance (закрытые
  словари; без свободного текста в машиночитаемых полях).
* Целостность: canonical_json-хеши без processing timestamp
  (V-9=B); тампер-цепочка конвейера — Ledger (DC-9 [ФАКТ]); VPM
  глобальных цепочек не создаёт (PD-19).

## 6. Проверки безопасности будущей реализации (план; ROADMAP группа G)

1. AST-гейт запрещённых импортов/вызовов/механизмов
   (FORBIDDEN_PRICE_FALLBACKS/QUANTITY_SOURCES; order-like;
   RiskContext-конструирование; DC-9-записи; watermark-зависимость
   цены — Блокер №2-регресс).
2. Тест «нет побочных эффектов при отказе» для каждого шага стражей.
3. Тест «RESET не стирает историю и не создаёт фиктивный PnL»
   (Scenario E).
4. Тест «воскрешение невозможно» (старая эпоха/повтор/терминальность).
5. Тест «missing ≠ 0» на всех снимках и отказах.
6. Тесты PD-20-протокола: все failure cases F-1…F-10; якорная модель
   (первое событие после RESET == A+2; BASELINE_UNRESOLVED; смежность
   эпох; начальная эпоха v ≥ 2); «контекст не строится без точного
   confirmed == S-якоря»; advance-идемпотентность (CORRECTION-1/2).
7. Тесты fee-модели (CORRECTION-3): сценарии A–E с checkpoints
   fees_paid_total (до открытия/после OPENED/после CLOSED/после
   RESET_CLEARING/после recover()); инвариант CLOSED ⇒
   fees_paid_total == entry+exit И realized == gross −
   fees_paid_total; инвариант CLEARED ⇒ accrued == fees_paid_total ==
   entry (сохранены); period_pnl == Σ CLOSED-delta; replay бит-в-бит.
8. Листинг-аудит отсутствия брокерных/order-like сущностей.
