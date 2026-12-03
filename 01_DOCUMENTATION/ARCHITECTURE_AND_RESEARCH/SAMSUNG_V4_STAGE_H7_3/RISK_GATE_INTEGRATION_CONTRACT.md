# SAMSUNG V4 — STAGE H.7.3
# RISK_GATE_INTEGRATION_CONTRACT — ПУБЛИЧНЫЙ КОНТРАКТ ДАННЫХ VPM ↔ RISK GATE

**Дата:** 2026-12-03. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**Первоисточник контракта:** утверждённая спецификация H.7.2
(`DATA_CONTRACTS_H7_2.md` §5; `RISK_CONTEXT_MODEL.md`;
`H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md`; RQ-1…RQ-12 — APPROVED,
H.7.2.4). Реализация `risk_gate/` (H.7.2.5, коммит `ac95359`) —
СПРАВОЧНАЯ, находится на предварительной проверке владельцем;
соответствие ей проверено (§10) и не является источником
окончательно принятых деталей.
**Решения:** PD-16 (внешний glue-адаптер RiskContext), PD-20
(advance-first), PD-10 (scope экспозиции), PD-14 (period/streak),
RQ-4/RQ-5/RQ-6/RQ-11/RQ-12 — приняты как действующие.
**Ратификация (H.7.3.2):** NQ-2 — OPTION A (реализация
`risk_gate/` — ТОЛЬКО технический reference; нормативный источник —
утверждённая спецификация H.7.2; H.7.2.5 — предварительный статус
владельца) и NQ-6 — OPTION A (RiskContext-адаптер — внешний
owner-glue; PD-16 не меняется; направление
virtual_position/ → risk_gate/; обратная и циклическая зависимость
запрещены). Нормативная запись —
NQ_OWNER_DECISION_RATIFICATION_20261203.md; нормативный статус
источников — §11.
**Запрет задания:** не изменять существующие контракты Risk Gate
ради удобства VPM — соблюдён: настоящий контракт ТОЛЬКО читает
публичный API `risk_gate/` и фиксирует обязанности H.7.3.
**Коррекция H.7.3.5 (2026-12-03):** владелец утвердил новую
семантику PD-10 — GROSS NON-NEGATIVE EXPOSURE (§2, строки
INSTRUMENT_EXPOSURE/TOTAL_EXPOSURE); H7.2 и RiskContext НЕ
изменялись. Локальная проверка владельца H7.2.5 зафиксирована
(H7_2_5_LOCAL_VERIFICATION_RECORD_20261203.md:
LOCAL_VERIFICATION_PASSED — OWNER REVIEWED; гейт NQ-9 выполнен,
запуск SOW — отдельное решение владельца). Нормативная запись —
H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md.

---

## 1. Разделение ответственности

| Роль | Кто | Что делает |
|---|---|---|
| сопровождение состояния позиции | VPM (H.7.3) | FSM, переходы (вкл. учёт комиссий), журналы, идемпотентность, агрегаты, водяные знаки + якорь эпохи (PD-20) |
| предоставление read-only снимка | VPM (`PortfolioView` / `PositionView`) | детерминированные снимки со свежестью и полнотой; None ≠ 0 |
| построение RiskContext | ВНЕШНИЙ glue/оркестрационный адаптер (PD-16) | строит `risk_gate.RiskContext` из PortfolioView + ReferencePrice ПОД КАЖДЫЙ сигнал; только после подтверждения префикса |
| вызов Risk Gate | glue | `RiskGate.check(signal, context) -> RiskVerdict` ПОСЛЕ построения контекста и ДО apply |
| верификация контекста | Risk Gate (неизменно) | класс A (структура), класс B (связка/свежесть F-1), класс C (отсутствие данных → INDETERMINATE) |

VPM НЕ строит RiskContext (PD-16); отдельный компонент-адаптер в
H.7.3 НЕ создаётся — адаптер принадлежит owner-glue
(DOWNSTREAM_INTEGRATION_H7_3 §4.1, §6). Это сохраняет Risk Gate
«чистым» потребителем данных: risk_gate/ по-прежнему не знает о
virtual_position/ (AI-11; RQ-11; AST-гейт H.7.2 группа F).

**Ратификация NQ-6 (H.7.3.2, OPTION A):** владелец подтвердил —
адаптер остаётся ВНЕШНИМ компонентом owner-glue/orchestration; НЕ
переносится внутрь VPM; PD-16 НЕ меняется; НЕ становится частью
`risk_gate/`; циклические зависимости НЕ создаются. Контракт
адаптера будет ЯВНО описан в будущем implementation SOW H.7.3
(SOW НЕ запущен — LOCAL_ACCEPTANCE_GATE_SATISFIED —
IMPLEMENTATION_SOW_NOT_AUTHORIZED, H.7.3.5). Направление
зависимости:
`virtual_position/ → risk_gate/`; Risk Gate НЕ импортирует Virtual
Position Manager; VPM НЕ подменяет Risk Gate и НЕ реализует его
проверки самостоятельно.

## 2. Какие данные Risk Gate действительно получает от VPM

Risk Gate потребляет РОВНО шесть наблюдаемых полей RiskContext
(закрытый реестр `RISK_CONTEXT_SECTIONS`, `risk_gate/context.py`;
`DATA_CONTRACTS_H7_2.md` §5.1). Полный, без сокращений маппинг
«группа → источник в H.7.3»:

| Раздел RiskContext | Поле | Тип в RiskContext | Источник в VPM | Правило вычисления | Доступность v1 |
|---|---|---|---|---|---|
| `PORTFOLIO_POSITIONS` | `active_positions_count` | int ≥ 0 \| — (обязателен при объявлении раздела) | len(OPEN-вхождений) слотов экземпляра | v1 ∈ {0, 1} (PD-2); 0 при FLAT — ИСТИННОЕ значение; после RESET — 0 (CLEARED) | всегда доступно |
| `PORTFOLIO_POSITIONS` | `instrument_positions_count` | int ≥ 0 | len(OPEN-вхождений) по instrument_id в пределах rid | v1 == active_positions_count (кросс-экземплярный счёт вне v1, PD-10) | всегда доступно |
| `INSTRUMENT_EXPOSURE` | `instrument_exposure` | конечное ≥ 0 \| None | VPM (qty) + ReferencePrice (mark) | remaining_qty × mark — GROSS NON-NEGATIVE EXPOSURE (PD-10 в редакции H.7.3.5 — H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md; знак направления НЕ участвует; LONG и SHORT дают положительную валовую экспозицию; взаимозачёт LONG/SHORT запрещён; историческая формула со sign(direction) — SUPERSEDED); ТОЛЬКО с валидным mark, иначе None + причина полноты (PD-10/PD-15); FLAT ⇒ 0 при подтверждении; после RESET — 0 | с валидным mark |
| `TOTAL_EXPOSURE` | `total_exposure` | конечное ≥ 0 \| None | VPM | Σ instrument_exposure (GROSS, каждая ≥ 0; взаимозачёт исключён) по инструментам ЭКЗЕМПЛЯРА (scope = runtime_instance_id, PD-10); несовместимые единицы → None + UNITS_INCOMPATIBLE (PD-12) | instance-scope, валидные mark/units |
| `CUMULATIVE_RESULT` | `period_pnl` | конечное число (может быть < 0) | VPM | Σ realized_pnl_delta CLOSED-переходов ТЕКУЩЕЙ эпохи (period = stream_epoch, PD-14); каждая delta включает ОБЕ комиссии (gross − accrued_entry_fee − exit_fee_amount); RESET_CLEARING исключён; unrealized исключён (PD-9); новая эпоха начинается с 0 (0 — истинное значение) | всегда доступно |
| `CONSECUTIVE_LOSSES` | `consecutive_losses` | int ≥ 0 | VPM | правила PD-14: LOSS (delta<0) → +1; WIN (delta>0) → 0; BREAKEVEN (delta==0) → без изменений; RESET_CLEARING → без изменений; epoch-scoped; после RESET — 0 | всегда доступно |

Вне шести групп: `unrealized_pnl` — ТОЛЬКО диагностическое поле
PortfolioView (PD-9; schema Risk Gate НЕ расширяется).

Дополнительно RiskContext несёт identity/провенанс, за которые
отвечает адаптер (не VPM): `risk_context_version`, `context_id`,
`runtime_instance_id`, `execution_run_id`, `instrument_id`,
`stream_epoch`, `state_version`, `state_sha256` (hex64 | None),
`provided_sections` (tuple, lex-порядок, без дубликатов) и
самоверифицируемый `risk_context_sha256`.

## 3. Единственный канал передачи: PortfolioView

Единственный публичный канал данных VPM для адаптера —
`portfolio_view(rid, *, mark: ReferencePrice | None = None)`
(см. `PUBLIC_API_PROPOSAL.md` §2). Снимок содержит:

* шесть значений шести групп (значение ИЛИ None + причина);
* `freshness`: {stream_epoch, confirmed_watermark:
  (epoch, version) | "OPEN", applied_watermark: (epoch, version) |
  None, reset_version_anchor: int | None, reset_seen: bool};
* `completeness`: закрытый словарь причин
  {MARK_NOT_PROVIDED, MARK_STALE, MARK_EPOCH_MISMATCH,
  UNITS_INCOMPATIBLE, NO_OPEN_POSITION, PNL_UNRESOLVED_PRESENT}.

Инвариант: значение ЛИБО достоверно вычислено, ЛИБО None с
причиной; никогда «ноль вместо отсутствия данных» (AI-13; V-5
APPROVED). `period_pnl` / `consecutive_losses` определены всегда;
CLEARED-вхождения (pnl_unresolved) не влияют на них, но отражаются
в completeness (PNL_UNRESOLVED_PRESENT).

## 4. Свежесть (F-1) и протокол advance-first

Предикат F-1 (RQ-5 A; STRICT — не ослабляется никогда):

```
context.stream_epoch == signal.stream_epoch AND
context.state_version == signal.state_version_after
```

Протокол glue (PD-20; канонические шаги 3–5):

1. glue подтверждает событие: `vpm.advance(rid, S.stream_epoch,
   S.state_version_after)` — ДО построения контекста (единственный
   канал подтверждения; повтор — идемпотентный no-op; первое
   событие новой эпохи == A+2 РОВНО в сценарии A; сценарий B — K+1
   от восстановленного watermark при K == J и гейте
   RECOVERY_CONSISTENCY).
2. glue проверяет: `vpm.confirmed_watermark(rid) ==
   (S.stream_epoch, S.state_version_after)` РОВНО. Нарушение →
   glue-нарушение протокола; контекст НЕ строится.
3. адаптер строит RiskContext ПОД ЭТОТ СИГНАЛ: якоря контекста =
   якоря сигнала (F-1); снимок VPM отражает состояние БЕЗ перехода
   текущего сигнала (сигнал ещё не применён).
4. glue вызывает `RiskGate.check(signal, context)`.

Запрещено: «батчный» контекст, разделяемый между сигналами с разными
якорями; присвоение контексту state_version сигнала без
подтверждённого префикса; ослабление F-1 до «>=» или временных
допусков; подмена отсутствующих значений нулями для «полноты».

## 5. Runtime binding и идентичность

Адаптер обязан заполнить identity-поля контекста ИЗ СИГНАЛА:
`runtime_instance_id`, `execution_run_id`, `instrument_id` — и
якоря `stream_epoch`/`state_version` (F-1). Risk Gate на шаге
класса B проверяет связку identity + F-1; нарушение структурно
валидного контекста → вердикт ERROR /
`RISK_INTEGRITY_VIOLATION` (audit-only; слот реестра НЕ занимается;
повтор после исправления контекста разрешён). VPM дополнительно
проверяет связку ПАРЫ (signal, verdict) при apply — guard 2.

## 6. Отсутствие данных и INDETERMINATE

Правила (RQ-3/RQ-6/RQ-12; V-5 APPROVED):

* `context=None` — легально (никогда не «mismatch»).
* Раздел не объявлен в `provided_sections`, хотя включённая группа
  профиля его требует (например, MAX_TOTAL_EXPOSURE требует
  `TOTAL_EXPOSURE`) → финальный вердикт INDETERMINATE /
  `RISK_STATE_UNAVAILABLE` (класс C). INDETERMINATE — ФИНАЛЬНЫЙ
  вердикт и ЗАНИМАЕТ слот идемпотентности (RQ-6 A): повторная
  обработка сигнала в текущей эпохе запрещена даже после появления
  данных.
* Missing data НИКОГДА не подменяется нулём, «пустой позицией» или
  «нулевым риском» (AI-13). В частности, `active_positions_count=0`
  при FLAT — ИСТИННОЕ подтверждённое значение, а не подмена.
* Отказ адаптера строить контекст (нарушение префикса/чужая эпоха/
  BASELINE_UNRESOLVED/неполное восстановление) → разделы не
  объявлены → Risk Gate вернёт INDETERMINATE (класс C), а не
  «фиктивно свежий» контекст; причина уходит в диагностику glue.
* Режим acceptance testing: явное отключение отдельных групп в
  RiskProfile (enabled=False) — единственный документированный
  механизм работы без части данных; отражается в
  risk_policy_sha256 и аудите (RQ-12 A).

## 7. Обработка вердиктов Risk Gate в H.7.3

| Вердикт | Что делает glue | Что делает VPM |
|---|---|---|
| PERMITTED / RISK_ALLOWED (allowed=True, evaluation_complete=True) | передаёт пару (DC-5, DC-6) + ExecutionPrice в apply() | применяет переход (guards 0–9); EXIT: решение о закрытии — домен VPM (DC-7) |
| BLOCKED / RISK_POLICY_ABSENT (ENTRY без профиля) | НЕ вызывает apply; фиксирует отказ в аудите (Ledger) | никаких действий; применить allowed=False нельзя (guard 3 → PositionStateError) |
| BLOCKED / RISK_LIMIT_EXCEEDED | НЕ вызывает apply; аудирует | никаких действий |
| INDETERMINATE / RISK_STATE_UNAVAILABLE | НЕ вызывает apply; аудирует; слот ЗАНЯТ (RQ-6) — сигнал этой эпохи не может быть переоценён | никаких действий; позиция не меняется |
| ERROR / RISK_INTEGRITY_VIOLATION (класс B) | НЕ вызывает apply; исправляет контекст; повтор НА КЛАССЕ B возможен (слот свободен) | никаких действий |

Важно: `allowed=True` для EXIT — ТОЛЬКО разрешение передать
EXIT-кандидата дальше (integrity-only pass-through; RQ-1 A); НЕ
команда закрытия позиции. Решение о закрытии/уменьшении —
исключительный домен VPM (DC-7; DOWNSTREAM_INTEGRATION_H7_3 §1).

## 8. Исключение обхода Risk Gate

Обход невозможен структурно: (а) apply() требует РОВНО пару
(DC-5, DC-6) с верифицируемой связкой signal_sha256 и
`allowed=True` (guards 1–3) — применить «сырой» сигнал без вердикта
нельзя по сигнатуре API; (б) повторная подача того же signal_sha256
в RiskGate.check() → RiskGateStateError — вердикт нельзя «добрать»
для уже проверенного сигнала; (в) VPM не вызывает check() сам и не
содержит копий риск-групп — переоценка невозможна; (г) диагностические
пути (EXECUTION_PRICE_REJECTED и т.п.) не создают позиций; (д) risk_gate
не импортирует virtual_position (AST-гейт), поэтому «обратного
канала» влияния на вердикты не существует.

## 9. Запреты H.7.3 в отношении Risk Gate

Не вызывать `check()` (домен glue) и тем более — для
NO_SIGNAL/ERROR_SIGNAL (это RiskGateInputError на стороне Risk Gate;
VPM эти kind не получает вовсе); не «перезапрашивать» вердикт по
обработанному signal_sha256; не мутировать RiskProfile/RiskContext;
не читать приватные поля risk_gate/; не предлагать изменений
контрактов Risk Gate в этой стадии (если уточнение потребуется —
оно фиксируется предложением в ТЗ реализации H.7.3, а не правкой
принятых документов H.7.2).

## 10. Соответствие утверждённой спецификации H.7.2 и реализации H.7.2.5

Проверка (по `risk_gate/gate.py`, `context.py`, `verdict.py`,
`journal.py`, `RISK_GATE_API.md`):

| Контрактная точка H.7.2 (спецификация) | Реализация H.7.2.5 | Вывод для H.7.3 |
|---|---|---|
| `check(signal, context) -> RiskVerdict`; context опционален | `gate.py:294-296` (`context: Optional[RiskContext] = None`) | сигнатура подтверждена; glue может не иметь контекста → класс C |
| 9 канонических шагов конвейера; класс A → RiskGateInputError без вердикта/записи/мутации | `gate.py:312-451` | подтверждено |
| класс B → ERROR/RISK_INTEGRITY_VIOLATION, audit-only, без слота; выполняется ДО ветки signal_kind и ДО проверки профиля | `gate.py:392-429, 455-493` | подтверждено (EXIT тоже не свободен от класса A/B) |
| EXIT: integrity-only pass-through, PERMITTED/RISK_ALLOWED, группы не оцениваются, BLOCKED/INDETERMINATE для EXIT не существуют | `gate.py:497-518` | подтверждено |
| ENTRY без профиля → BLOCKED/RISK_POLICY_ABSENT (финальный, занимает слот) | `gate.py:533-544` | подтверждено |
| INDETERMINATE/RISK_STATE_UNAVAILABLE при отсутствующем обязательном разделе; финальный, занимает слот (RQ-6) | `gate.py:554-574` | подтверждено |
| BLOCKED/RISK_LIMIT_EXCEEDED: `observed >= limit` (MAX_*), `observed < limit` (MIN_PERIOD_PNL); triggered_constraints в lex-порядке | `gate.py:576-609` | подтверждено |
| F-1 строгое равенство на шаге 5 конвейера (не в конструкторе контекста) | `gate.py:470-472`; `context.py:46-52` | подтверждено |
| GROUP_REQUIRED_SECTIONS ↔ 6 полей (GROUP_OBSERVED_FIELDS) | `policy.py:89-107` | маппинг §2 подтверждён 1:1 |
| RESET: `apply_reset(notice)`; журнал не очищается; профиль не удаляется; окно смены профиля — пустой реестр эпохи (RQ-9) | `gate.py:721-777` | подтверждено |
| ROUTABLE_SIGNAL_KINDS = {ENTRY_SIGNAL, EXIT_SIGNAL}; NO_SIGNAL/ERROR_SIGNAL → RiskGateInputError | `gate.py:324-331` | подтверждено (SIGNAL_INTEGRATION_CONTRACT §4–§5) |

**Вывод:** расхождений между утверждённой спецификацией H.7.2 и
реализацией H.7.2.5 в точках, существенных для H.7.3, НЕ
обнаружено; интеграционный контракт H.7.3 может опираться на
публичный API `risk_gate/` как на справочный при сохранении
первоисточником утверждённую спецификацию (статус H.7.2.5 —
предварительная проверка владельцем; принятие — за владельцем).

---

## 11. Нормативный статус источников (ратификация NQ-2, H.7.3.2)

Ратифицировано владельцем (NQ_OWNER_DECISION_RATIFICATION_20261203.md,
NQ-2 — OPTION A — IMPLEMENTATION AS REFERENCE):

1. **Нормативный источник** — утверждённая архитектурная
   спецификация H.7.2 (`DATA_CONTRACTS_H7_2.md`,
   `RISK_CONTEXT_MODEL.md`,
   `H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md`, RQ-1…RQ-12 —
   APPROVED, H.7.2.4).
2. **Технический reference** — реализация `risk_gate/` (H.7.2.5):
   может использоваться при проектировании VPM; код НЕ становится
   автоматически новым нормативным контрактом; обнаруженные в коде
   особенности НЕ превращаются автоматически в требования H.7.3.
3. **Статус H.7.2.5** — локальная проверка владельца ВЫПОЛНЕНА
   и зафиксирована (H7_2_5_LOCAL_VERIFICATION_RECORD_20261203.md:
   LOCAL_VERIFICATION_PASSED — OWNER REVIEWED, 2026-12-03;
   историческая формулировка «предварительная проверка, локальная
   приёмка не выполнена» — редакция до H.7.3.5, сохранена как
   историческая). Формальное разрешение на реализацию H.7.3 этим
   статусом НЕ подменяется: запуск implementation SOW — отдельное
   явное решение владельца (LOCAL_ACCEPTANCE_GATE_SATISFIED —
   IMPLEMENTATION_SOW_NOT_AUTHORIZED); H.7.2.5 НЕ объявляется
   owner-accepted ни настоящим контрактом, ни правкой H.7.3.5.
4. **Расхождения** между спецификацией и реализацией разрешаются
   В ПОЛЬЗУ утверждённой спецификации до отдельного решения
   владельца. Проверка соответствия §10 — справочный аудит, НЕ
   замена спецификации и НЕ основание считать реализацию
   нормативной.
5. Зависимости: `virtual_position/ → risk_gate/` (одностороннее);
   Risk Gate НЕ импортирует H.7.3/VPM (RQ-11; AST-гейт);
   циклические зависимости исключены; VPM НЕ дублирует и НЕ
   подменяет проверки Risk Gate (§8).
