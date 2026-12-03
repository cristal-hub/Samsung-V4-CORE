# SAMSUNG V4 — STAGE H.7.3.3
# H7_3_3_CORRECTION_REPORT — ПРОТОКОЛ АДРЕСНЫХ КОРРЕКЦИЙ (CORRECTION-1…4)

**Дата:** 2026-12-02 (стадия H.7.3.3 — Targeted Critical Corrections &
Protocol Consistency Verification; DOCUMENTATION ONLY / ARCHITECTURE
ONLY — только документы; ноль кода, ноль тестов).
**База:** `b90e2f79d41c9dc7e6d95ddc282854a5f90b43c8` (H.7.3.2;
проверено: = 5f91686 + ровно 26 файлов H.7.3.2 — поставка H.7.3.2,
загруженная владельцем).
> **АННОТАЦИЯ H.7.3.4:** документ — ИСТОРИЧЕСКИЙ протокол коррекций H.7.3.3. УТОЧНЕНИЕ (CORRECTION-1 H.7.3.4): правило A+2 §1.2 ограничено сценарием A (обычный RESET без snapshot-восстановления); для сценария B (snapshot после событий новой эпохи) действует правило восстановленного watermark (K+1) с гейтом RECOVERY_CONSISTENCY — H7_3_4_CORRECTION_REPORT.md и H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md.

**Назначение:** протокол четырёх адресных коррекций после независимой
проверки H.7.3.2, с каскадными правками и полным кросс-документальным
аудитом (`H7_3_3_CROSS_DOCUMENT_AUDIT.md`). Решения PD-1…PD-20 НЕ
пересмотрены; DC-1…DC-6, Risk Gate H7.2.3 и все защищённые стадии не
изменялись.

---

## 0. Сводка

| Коррекция | Проблема H.7.3.2 | Решение H.7.3.3 | Статус |
|---|---|---|---|
| CORRECTION-1 | Baseline новой эпохи: «epoch_baseline_version = ResetNotice.state_version_after − 1, первый advance = A» — НЕВЕРНО: версия A потреблена самим сбросом; после RESET обязан выполняться initialize(), потребляющий ЕЩЁ одну версию (A+1, эпоха сохраняется) → первое обычное событие эпохи = A+2; кроме того, первое событие свежего bootstrap = 2 (не 1) | Якорная модель: reset_version_anchor = A = ResetNotice.state_version_after; первое событие эпохи == A+2 РОВНО — ДОКАЗАНО фактическим кодом H.3/H.5, тестами принятых стадий и динамической трассировкой (H7_3_3_RESET_VERSION_TRACE); confirmed := "OPEN" до первого события; для начальной эпохи — first-observation с нижней границей v ≥ 2 (зависимость bootstrap задокументирована); BASELINE_UNRESOLVED сохранён | **УСТРАНЕНА** |
| CORRECTION-2 | Расхождение предусловий confirmed watermark между PROTOCOL («≥», «−1»-формы) и PUBLIC_API (точное равенство) | Единый канонический порядок 10 шагов: advance(S) ДО контекста; confirmed == (S.epoch, S.version_after) РОВНО везде; applied продвигается ТОЛЬКО успешным state-changing apply, ровно один раз; advance — единственный канал подтверждения; повтор — no-op; полная матрица 12 сценариев (H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX) | **УСТРАНЕНА** |
| CORRECTION-3 | Противоречие: «fees_paid = accrued_entry_fee + exit_fee_amount» при «CLOSED ⇒ accrued_entry_fee == 0» — entry fee исчезала из накопленной суммы при закрытии | Разделены три понятия: accrued_entry_fee (НЕПОГАШЕННАЯ, ожидает закрытия), fees_paid_total (ИСТОРИЧЕСКАЯ сумма, монотонна: +entry при OPENED, +exit при CLOSED; сохраняется при RESET_CLEARING без повторного начисления и двойного списания; восстанавливается recover() бит-в-бит), exit_fee_amount (конкретного перехода); field fees_paid удалён; инварианты OPEN/CLOSED/CLEARED; примеры A–E с checkpoints (H7_3_3_FEES_ACCOUNTING_VERIFICATION) | **УСТРАНЕНА** |
| CORRECTION-4 | Заголовок SHA256_MANIFEST.txt H.7.3.2 заявлял «24 documents» при 25 записях/25 .md-файлах | Пересчитано: в поставке H.7.3.3 30 .md-документов + manifest = 31 файл; манифест — 30 записей (сам не включает себя); заголовок манифеста и все связанные отчёты синхронизированы | **УСТРАНЕНА** |

## 1. CORRECTION-1 — RESET / H3 state_version / epoch baseline

### 1.1. Исследование фактической реализации (ТЗ §2, пункты 1-3)

Выполнено по реальному коду (не по названиям методов); координаты и
полная таблица переходов — `H7_3_3_RESET_VERSION_TRACE.md` §2-§4.
Ключевые факты:

1. process_event — только в ACTIVE (instance.py:405-407).
2. initialize() из RESET: version = prev+1, ЭПОХА СОХРАНЯЕТСЯ
   (instance.py:307-311; docstring «RESET — поток сохраняется»).
3. RESET (api и RESET_REQUESTED): version → prev+1 (якорь A),
   epoch → +1, статус RESET (instance.py:379-390, 575-596).
4. ЕДИНСТВЕННЫЙ выход из RESET — initialize() (lifecycle.py:33-34,
   70-71; docstring «продолжение — initialize() + start()»);
   H.5 R-5: RESET → reinitialize() → INITIALIZED → activate() →
   ACTIVE (lifecycle_controller.py:35-36); ReinitializeResult несёт
   state_version_after = A+1 (публичный якорь glue, lifecycle_controller.py:55-69).
5. Тесты принятых стадий прямо утверждают цепочку:
   test_b_lifecycle.py:88-152 (init=1, событие=2, reset=3,
   initialize=4, первое событие=5); test_f_event_loop.py:393-398
   (reinit.state_version_after == pre_reset+2).
6. restore_snapshot заменяет состояние VERBATIM (без потребления
   версии); снапшоты статуса RESET запрещены; снапшот этой же эпохи
   может иметь версию только A+1 → арифметику первого события не
   меняет; снапшот чужой эпохи ловится проверкой эпохи.

### 1.2. Решение

**Правило baseline (детерминированное, доказанное):** первое
ОБЫЧНОЕ событие новой эпохи несёт state_version_after == A + 2,
где A = ResetNotice.state_version_after. Версии A (сброс) и A+1
(обязательный initialize) DecisionEvent не порождают →
[H.7.3.4: правило действует ТОЛЬКО для сценария A — обычный RESET
без snapshot-восстановления; для сценария B действует K+1 от
восстановленного watermark — H7_3_4_CROSS_RECOVERY_CONSISTENCY_
PROTOCOL]
DecisionEvent-цепочка эпохи начинается с A+2. VPM НЕ принимает
«первую наблюдённую версию» в пост-reset эпохах; отсутствие якоря
(api-ResetNotice с None) → BASELINE_UNRESOLVED (fail-closed).
Начальная эпоха: first-observation с нижней границей v ≥ 2; точное
значение зависит от bootstrap владельца (свежий init → 2; restore →
snapshot_version+1) — зафиксировано как архитектурная зависимость
(TRACE §5.2), не замаскировано формулой. Монотонность H.3, строгий
per-event advancement, обнаружение пропусков/повторов, защита от
устаревших событий, детерминированный replay — сохранены.

### 1.3. Каскадные правки

EVENT_ORDERING (§0/§1/§5/§6/§9); PUBLIC_API (advance/on_reset/
reset_version_anchor()); DATA_CONTRACTS (§7.2 freshness; §4.2
watermark_after; §10); IDEMPOTENCY (§2/§4/§5); RCP (§2); ARCHITECTURE
(§2/§5/§7/§10); DOWNSTREAM (§2.1/§2.4); SAFETY (§3/§6); ROADMAP
(группа F); MATRIX (PD-20); COMPATIBILITY (§2/§3); AUDIT (§4);
EXECUTION_MODEL (§5); POSITION_MODEL (§1); LIFECYCLE (§2/§6).

## 2. CORRECTION-2 — advance / RiskContext / apply

### 2.1. Диагноз

PROTOCOL H.7.3.2 §3.1 использовал «confirmed ≥ (S.epoch,
S.version_after − 1)» при advance-first-порядке, а PUBLIC_API — точное
равенство «confirmed == (S.epoch, S.version_after)». Разные предусловия
в разных документах = неоднозначный порядок.

### 2.2. Решение

Единый канонический порядок (10 шагов — EVENT_ORDERING §3;
проверяемая матрица — H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX):
1) SignalRecord → 2) структурная валидация → 3) advance(S) (первое
событие эпохи == A+2 [H.7.3.4: только сценарий A]; далее +1; повтор —
no-op) → 4) confirmed ==
(S.epoch, S.version_after) РОВНО → 5) RiskContext строго F-1 → Risk
Gate → 6) allowed=False — без позиционного изменения → 7) allowed=True
— цена+стражи → 8) apply() → 9) applied продвигается ТОЛЬКО успешным
state-changing переходом (ровно один раз; диагностические исходы не
двигают) → 10) watermark'и согласованы. Все «≥»/«−1»-формы удалены из
всех документов пакета; двойное продвижение одного события исключено
(повтор advance — no-op; повтор apply — state-registry); ошибка apply
до мутации — ноль побочных эффектов; после успешного перехода —
audit-only изоляция дефекта сборки.

## 3. CORRECTION-3 — fees / accrued_entry_fee / fees_paid_total

### 3.1. Диагноз

H.7.3.2 одновременно задавал «fees_paid = accrued_entry_fee +
exit_fee_amount» и «CLOSED ⇒ accrued_entry_fee == 0»: при закрытии
entry fee исчезала из накопленной суммы (формула DATA_CONTRACTS §3
давала fees_paid == exit при CLOSED, противореча ACCOUNTING §2
«fees_paid == entry + exit»).

### 3.2. Решение — три раздельных понятия (модель v1.3)

| Понятие | Семантика | Движение |
|---|---|---|
| `accrued_entry_fee` | НЕПОГАШЕННАЯ entry fee, ожидающая включения в результат закрытия | OPENED: := entry_fee; CLOSED: вычитается из realized РОВНО ОДИН раз, → 0; RESET_CLEARING: СОХРАНЯЕТСЯ (неразрешённый остаток, pre-reset снимок) |
| `fees_paid_total` | ИСТОРИЧЕСКАЯ сумма фактически начисленных комиссий за весь жизненный цикл вхождения (монотонна) | OPENED: +entry_fee; CLOSED: +exit_fee_amount (== entry+exit — СОХРАНЯЕТ ОБЕ); RESET_CLEARING: БЕЗ ИЗМЕНЕНИЙ (entry fee УЖЕ учтена при OPENED — без повторного начисления и без двойного списания); recover(): восстанавливается из журнала бит-в-бит |
| `exit_fee_amount` | комиссия конкретного закрывающего перехода | fees_amount CLOSED-перехода |

Прежнее накопительное поле H.7.3.2 удалено из всех документов и заменено парой accrued_entry_fee / fees_paid_total. Инварианты: OPEN ⇒
accrued == fees_paid_total == entry_fee; CLOSED ⇒ accrued == 0 И
fees_paid_total == entry+exit И realized == gross − fees_paid_total;
CLEARED ⇒ accrued == fees_paid_total == entry (сохранены,
нереализованы). Нулевая комиссия легальна (явный 0); отсутствующая
≠ 0 → PositionConfigError; повторные OPENED/CLOSED/RESET исключены
(state-registry/терминальность/dedup). Примеры A–E с checkpoints
fees_paid_total (до открытия / после OPENED / после CLOSED / после
RESET_CLEARING / после recover()) — ACCOUNTING §11 и
H7_3_3_FEES_ACCOUNTING_VERIFICATION (вычислено кодом, assertions
пройдены: A +95/2→5, B −55/2→5, C +95/2→5, D +100/0→0, E —
retained 2/2).

### 3.3. Каскадные правки

ACCOUNTING (§1/§2/§11); DATA_CONTRACTS (§3/§4/§7.1/§8/§10);
VIRTUAL_POSITION_MODEL (§1/§5/§8); POSITION_LIFECYCLE (§2/§6);
PUBLIC_API (apply docstring); AUDIT (§1/§3/§4); IDEMPOTENCY (§3/§4/§5);
ARCHITECTURE (§7/§10); EXECUTION_MODEL (§9); SAFETY (§3/§6); ROADMAP
(B/D/F); MATRIX (PD-8/PD-13/PD-14).

## 4. CORRECTION-4 — SHA256 manifest / document count

1. Факт H.7.3.2: заголовок манифеста заявлял «24 documents» при 25
   записях и 25 .md-файлах в каталоге (расхождение подтверждено на
   базе b90e2f79).
2. H.7.3.3: пересчитано фактически — 30 .md-документов в каталоге
   (25 обновлённых + 5 новых) + SHA256_MANIFEST.txt = 31 файл; манифест
   содержит 30 записей и НЕ включает себя; все пути — относительно
   корня репозитория; заголовок манифеста синхронизирован («30
   documents … 30 entries»); CHANGE_REPORT/README синхронизированы.
3. Проверка: sha256sum --check → 30/30 OK; отсутствие пропущенных и
   лишних файлов проверено листингом ZIP (CHANGE_REPORT §5).

## 5. Оставшиеся неоднозначности и зависимости (честная фиксация)

| # | Пункт | Статус |
|---|---|---|
| 1 | Правило «первое событие эпохи == A+2» опирается на публичные контракты принятых стадий (таблица переходов H.3, семантика initialize, R-5 H.5). При будущем ИЗМЕНЕНИИ жизненного цикла H.3 владельцем правило подлежит переопределению по той же методике (трассировка+тесты) — в границах H.7.3.3 H.3 не менялся | Архитектурная зависимость, задокументирована (TRACE §5.5) |
| 2 | Bootstrap-версия первого события эпохи 1 (свежий init → 2; restore из snapshot → snapshot_version+1) не выводится из downstream-контрактов | Зависимость: first-observation с нижней границей v ≥ 2; окно опирается на T-1-гарантию glue; рекомендация glue фиксировать bootstrap-версию для аудита |
| 3 | api-ResetNotice без state_version_after | BASELINE_UNRESOLVED (fail-closed); обязательство glue передавать якорь (данные есть в DispatchOutcome; поле DC-2 существует) |
| 4 | restore_snapshot чужой эпохи после сброса меняет эпоху в обход notice | EPOCH_MISMATCH (fail-closed); путь вне протокола — решение владельца |
| 5 | PRICE_STALE-семантика удалена ещё в H.7.3.2; freshness цены — только якоря сигнала | Без изменений (противоречий не обнаружено) |

Других противоречий не обнаружено (H7_3_3_CROSS_DOCUMENT_AUDIT).
BLOCKER-позиции: отсутствуют.
