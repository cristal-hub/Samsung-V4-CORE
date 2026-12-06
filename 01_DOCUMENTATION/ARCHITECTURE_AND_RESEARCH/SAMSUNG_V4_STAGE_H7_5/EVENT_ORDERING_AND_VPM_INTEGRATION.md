# SAMSUNG V4 — STAGE H.7.5 (PHASE 1.12: FINAL RATIFICATION STATUS SYNCHRONIZATION)
# EVENT_ORDERING_AND_VPM_INTEGRATION — ПОРЯДОК СОБЫТИЙ S/T, WATERMARK VPM, ГИПОТЕЗА H5

**Дата:** 2026-12-05 (базовый пакет PHASE 1.7; пакет PHASE 1.8).
ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `e7e2fc5e8915464db9acd83f92666831a31ae57e` (main; родитель
`9d7bcaf5…` — интеграция владельцем пакета PHASE 1.7; дед
`d7056498…` — интеграция PHASE 1.6; правнук `d7056498…` →
`9d7bcaf…` = только 8 файлов пакета PHASE 1.6, ни один принятый файл
не изменён — все [ФАКТ] действительны без переинспекции; ключевые
[ФАКТ] настоящего документа (manager.py/journal.py/events.py/
dispatcher.py/bar_source.py/event_loop.py) пере-верифицированы на
`9d7bcaf…`).
**Статус:** протокол PD-20 (advance-only; CORRECTION-2) и все
watermark-контракты VPM — [ФАКТ] и НЕ ослабляются. FILL-режим
(ED-15 — РАТИФИЦИРОВАН PHASE 1.7; историческая метка
«[ПРЕДЛОЖЕНИЕ/PROPOSED ED-15]» superseded) — надстройка glue-протокола. Гипотеза H5
singleton-run (§5) — ЯВНО ГИПОТЕЗА, НЕ принятый факт; **(PHASE 1.8 —
разделение гейтов §5 ТЗ) ЖЁСТКИЙ PRE-IMPLEMENTATION GATE:**
реализация НЕ стартует без выполнения доказательных обязательств
§5.7.1 (TOBL-H5-1…9 — Pre-implementation proof; только существующие
публичные API; без H7.5-движка/журнала), провал ЛЮБОГО из них —
**[БЛОКИРОВАНО]** эскалация владельцу; **POST-IMPLEMENTATION
INTEGRATION GATE** §5.7.2 (TOBL-PI-1…4) выполняется ТОЛЬКО ПОСЛЕ
реализации H7.5 и является обязательным гейтом интеграционной приёмки,
НЕ prerequisite старта реализации; предложение изменить принятое
поведение H5 КАК «автоматическое решение» ЗАПРЕЩЕНО (§9 задания
PHASE 1.1).
**PHASE 1.1:** шаг 2/2b — bar_evidence (ED-23; P §1.4) и позиционный
handoff через PositionStateSource (ED-21; ARCH §4.7); §5.7 дополнен
TOBL-H5-7/8 (частичная доставка батча; детерминированный replay);
§9 дополнен сценариями E-T17…E-T22.
**PHASE 1.2 (CORRECTION A — событийный порядок и watermark VPM):**
устранено противоречие PHASE 1.1 между «первым ДОПУСТИМЫМ баром строго
после S» и обязательством PD-20 подтверждать КАЖДОЕ processed
accepted-событие advance(): промежуточное accepted-событие U сдвигает
confirmed watermark ЗАЯКОРЬ S, после чего apply(S) структурно невозможен
(guard 3 PREFIX_NOT_CONFIRMED [ФАКТ manager.py:645-679]). Введена
политика ОКНА ИСПОЛНЕНИЯ — [ПРЕДЛОЖЕНИЕ ED-27] (§1.3): событие
исполнения T обязано быть РОВНО следующим accepted-событием после S;
не-квалифицирующее следующее accepted-событие отменяет ордер ДО его
advance (новая причина EXECUTION_WINDOW_EXPIRED); ОЖИДАНИЕ
ПРОИЗВОЛЬНО ПОЗДНЕГО BAR_CLOSED — **[БЛОКИРОВАНО]** для H7.5 v1.
Канонический конвейер дополнен гейтом окна (шаг 2.0) и полной
watermark-трассировкой (§3.1.1); TOBL-гейт расширен до TOBL-H5-1…9
(§5.7-§5.8 — переоценка против политики окна); §9 дополнен E-T23.
Все [ФАКТ] — по базлайну `44c1bf7…` (дерево принятых файлов идентично
`b111f384…`/`9045939…`).
**PHASE 1.3 (CORRECTIONS A/B — мульти-инструментальность, закрытое
окно):** (а) устранено противоречие ED-27/§6.2/LIFECYCLE §5.6:
watermark VPM НЕ имеет измерения инструмента (advance(rid, epoch,
version) [ФАКТ manager.py:432-433]; confirmed/applied ключуются ТОЛЬКО
rid [ФАКТ manager.py:1709-1719]) ⇒ окно исполнения ED-27 действует в
скоупе rid: НЕ БОЛЕЕ ОДНОГО outstanding-ордера на rid (ЛЮБОГО
инструмента); два PENDING-ордера разных инструментов одного rid
невозможны (§1.4 — доказательство); один BAR_CLOSED несёт РОВНО ОДИН
instrument_id [ФАКТ events.py:197-199] и может квалифицировать НЕ
БОЛЕЕ ОДНОГО ордера — прежнее утверждение §6.2 «несколько ордеров
разных инструментов могут квалифицировать один бар» СНЯТО (§6.2
пере-формулирован; E-T5 переписан); мульти-инструментальный FILL в
рамках одного rid — [БЛОКИРОВАНО] при неизменяемом watermark-контракте
(вариант B §1.4); единственный валидный путь — композиционный контракт
«один инструмент на runtime_instance_id» ([ПРЕДЛОЖЕНИЕ ED-28;
ВОПРОС ВЛАДЕЛЬЦУ / OWNER DECISION REQUIRED]; §1.4 — без молчаливого
выбора владельцем); (б) разграничены ШТАТНОЕ истечение окна и УЖЕ
ЗАКРЫТОЕ окно: если confirmed != S-якоря в момент разрешения
PENDING-ордера, ордер пережил advance — нарушение INV-17b, дефект
протокола → execution_blocked (сохранение доказательств; владелец);
НИКАКОГО fill, НИКАКОЙ ретроспективной отмены с причиной
EXECUTION_WINDOW_EXPIRED — «отмена до advance» была бы ложью
(§3.1 шаг 2.0 пере-формулирован; §8; LIFECYCLE §4/§6; ARCHITECTURE
§12.5 сц.6-7; INV-20).
**PHASE 1.4 (VPM RECOVERY CORRECTIONS):** (а) канонический конвейер
§3 НЕ изменён (fill-before-advance, окно, PD-20 — без исключений);
(б) verify-лист якорей §3.3 дополнен обязательным предусловием для
состояния E2 (переход только в PJ — окно append-before-state VPM):
верификация якорей И append fill_applied выполняются РОВНО ПОСЛЕ
успешной реконструкции операционного состояния VPM публичным
`vpm.recover()` (РОВНО ОДИН проход на recovery-сессию; glue-шаг;
R §6.7 — ED-30; INV-21; ARCH §12.5 сц.18-24); (в) §9 дополнен
интеграционными тестами E-T24 (K2a-реконструкция), E-T25
(M6a recover()-альтернатива) и E-T26 (номенклатура/кардинальность
восстановления); все [ФАКТ] — по базлайну `102c9c39…`.
**PHASE 1.5 (RECOVERY API PRECISION AND SESSION BOUNDARIES):** (а)
§3.3 — для состояния E2 уточнён ТОЧНЫЙ API PJ-верификации [ФАКТ
journal.py:161-195, пере-верифицировано на `102c9c39…`]:
`verify_continuity()` — БЕЗ аргументов, непрерывность record_index
ВСЕГО PositionJournal (проверка непрерывности произвольной выборки
НЕ поддерживается); `verify_record(record)` — валидация record_sha256
ОДНОЙ записи; нормативная последовательность (R §6.7 шаг 2):
публичная выборка `all_records()`/`journal_for(rid)` →
verify_continuity() всего PJ → verify_record(record) найденных
записей → количество кандидатов + полная identity-связка с FILLED-
ордером; (б) recovery-сессия формально определена (R §3.3.1; ED-31
[ПРЕДЛОЖЕНИЕ]): РОВНО ОДИН глобальный `vpm.recover()` на сессию,
сессия — от остановки доставки до допустимого исхода КАЖДОГО
незавершённого ордера; (в) §9 дополнен E-T27 (API-точность
verify_continuity/verify_record; границы recovery-сессии; E1/E6 при
неудачном VPM-recovery).
**PHASE 1.6 (E2/E4 RECOVERY SESSION CONSISTENCY):** (а) триггер
РОВНО ОДНОГО глобального `vpm.recover()` recovery-сессии уточнён —
РОВНО детекция состояния E2; детекция ТОЛЬКО E4 проход НЕ авторизует
(E4 — Outcome 3 EXECUTION_BLOCKED по умолчанию, ED-29; R §3.3.1
шаги 6-7; R §6.2 строка E4; §7.5); (б) смешанная сессия E2+E4:
E2-запущенный глобальный проход технически replay-ит записи
E4-экземпляров БЕЗ авторизации разрешения E4; recovery_status ==
RECOVERED — статус replay-механики VPM, НЕ доказательство
согласованности КАЖДОГО runtime_instance_id [ФАКТ manager.py:274-279]
и НЕ основание исходов E4; (в) порядок recovery-сессии — РОВНО
ДВЕНАДЦАТЬ шагов (R §3.3.1, расширен из девяти PHASE 1.5); (г) §9
дополнен E-T28 (раздельная авторизация E2/E4; смешанная сессия;
RECOVERED ≠ доказательство согласованности).
**Метки (легенда пакета — полная в ARCHITECTURE_H7_5.md):** [ФАКТ] ≡ [UPSTREAM FACT]; [ПРЕДЛОЖЕНИЕ] ≡ [PROPOSED]; [ВОПРОС ВЛАДЕЛЬЦУ] ≡ [OWNER DECISION REQUIRED]; [БЛОКИРОВАНО] ≡ [BLOCKED]; [ОТЛОЖЕНО] ≡ [DEFERRED].
**PHASE 1.7 (OWNER RATIFICATION & FINAL ARCHITECTURE CONSISTENCY):
ратифицированы ED-1…ED-31 (делегированное техническое решение
владельца от 2026-12-05). Для настоящего документа ключевые следствия:
(а) ED-15/ED-27 РАТИФИЦИРОВАНЫ — политика ОКНА ИСПОЛНЕНИЯ
(исполнение только на следующем accepted-событии;
не-квалифицирующее следующее accepted-событие → cancel-before-advance
при открытом окне; уже закрытое окно → EXECUTION_BLOCKED, не
ретроспективная отмена) — действующая норма; ED-28 РАТИФИЦИРОВАН —
один instrument_id на runtime_instance_id; мульти-инструментальный
FILL внутри одного rid ЗАПРЕЩЁН; multi-slot selector не входит в v1;
>1 открытых слотов → fail-closed POSITION_VIEW_AMBIGUOUS
(произвольный слот НЕ выбирается; U-9 DEFERRED); ED-17 РАТИФИЦИРОВАН
(U-6) — приостановка H6 запрещает новые решения и новые ордера,
но уже созданные ордера продолжают действовать, VPM advance по
принятым событиям продолжается (не путать с неактивным lifecycle H3);
ED-23/ED-24 РАТИФИЦИРОВАНЫ (EVENT_TIME_ABSENT_DECLARED — P §7).
**(§7 ТЗ — H5 TOBL гейт пере-собран без круговой зависимости):**
§5.7 пере-структурирован в §5.7.1 (Pre-implementation proof —
НЕ требует H7.5 VirtualExecutionEngine или его ExecutionJournal:
H5 dispatch order/outcomes; H3 state_version/execution_trace;
H6 align/build_input/DecisionResult; существующие downstream журналы;
RESET, delivery failure, multi-instance, partial-prefix; окно VPM
fill-before-advance/cancel-before-advance в НЕЗАВИСИМОМ тестовом
harness на публичных API) и §5.7.2 (Post-implementation integration
proof — фактический H7.5 ExecutionJournal, фактический VPM
PositionJournal, фактический fill-before-advance, фактический
RESET/recovery, фактическое равенство ожидаемым результатам);
§5.7.3 — ЯВНАЯ failure-semantics альтернативы run(batch)-post-pass
(H5 уже обработал весь батч до downstream post-pass — НЕЛЬЗЯ
утверждать, что H3 остановился на событии ошибки glue). НИ ОДИН TOBL
не помечается PASSED без реального выполнения тестов; singleton-run
equivalence остаётся жёстким гейтом при использовании этого режима;
при провале H5 не меняется и неподтверждённый fallback автоматически
не включается; при провале обязательного H5-гейта группы
FILL/integration остаются BLOCKED до отдельного решения владельца.
**PHASE 1.8 (FINAL EXG / ED-19 / IMPLEMENTATION GATE CONSISTENCY):
устранение последних междокументных противоречий PHASE 1.7.** Фаза —
ТОЛЬКО документация. Обязательные правки настоящего документа:
**(§5 ТЗ)** §5.7 явно разведён на ДВА гейта (ранее заголовок «ЖЁСТКИЙ
ГЕЙТ: реализация НЕ стартует без них» мог прочитываться как
требование ВСЕХ обязательств — вкл. TOBL-PI — до реализации):
PRE-IMPLEMENTATION GATE = ТОЛЬКО §5.7.1 (TOBL-H5-1…9): до реализации,
только существующие публичные API, без H7.5-движка/EJ; провал
блокирует СТАРТ FILL/integration-реализации; H5 не меняется
автоматически; POST-IMPLEMENTATION INTEGRATION GATE = ТОЛЬКО
§5.7.2 (TOBL-PI-1…4): только после реализации; фактические EJ/PJ;
НЕ prerequisite старта реализации; обязательный гейт интеграционной
приёмки (ROADMAP GATE-9 POST; GATE-2 PRE). НИ ОДНОЙ формулировки,
по которой TOBL-PI-1…4 должны пройти до создания самого H7.5, в
пакете не осталось; ни один TOBL не PASSED без реальных тестов;
**(§4 ТЗ PHASE 1.8)** TOBL-PI-3 синхронизирован с уточнённой
семантикой R §4.1 (SESSION_PASSED возможен при ожидаемом
E4 EXECUTION_BLOCKED — EXG-5(B)). Исторические блоки PHASE 1.1–1.7
сохранены как история.

**PHASE 1.12 (FINAL RATIFICATION STATUS SYNCHRONIZATION):**
исключительно документальная синхронизация статусов — устранены
сохранившиеся метки «[ПРЕДЛОЖЕНИЕ]/[ВОПРОС ВЛАДЕЛЬЦУ]» в действующих
нормативных разделах настоящего документа, противоречащие
ратификации ED-1…ED-31 владельцем (PHASE 1.7;
OWNER_DECISION_MATRIX.md §2). Новые технические решения НЕ
принимаются; семантика ED-1…ED-31 не меняется; определения GATE-2
PRE/GATE-9 POST не затронуты; U-2 остаётся ОТКРЫТЫМ до фактического
прохождения GATE-2 PRE. Исторические блоки заголовка и
superseded-примечания §1.4/E-T25/E-T28 не переписывались. Правки
настоящего документа: §1.2 (метка ED-28); §1.4 F-A3 (ED-23); §3.3
(примечание PHASE 1.5 — ED-31); §9 E-T27/E-T28 (ED-31). Исторические
блоки PHASE 1.1–1.11 сохранены как история.

---

## 1. Модель S/T и инвариант fill-before-advance

### 1.1. Определения

* **S (сигнальное событие)** — событие, чья обработка породила
  DecisionEvent D_S → SignalRecord S_rec → RiskVerdict V_S →
  VirtualOrder O. Якоря S: (stream_epoch, state_version_after,
  event_id, sequence_number) [ФАКТ DC-5].
* **T (событие исполнения)** — РОВНО СЛЕДУЮЩЕЕ accepted-событие после
  S в T-1-порядке потока rid, ПРИ УСЛОВИИ что оно квалифицирует как
  допустимый бар ордера (BAR_CLOSED, та же эпоха, seq строго после S,
  инструмент/прогон ордера — P §2.2); поставщик цены филла.
  **PHASE 1.2 (ED-27):** если следующее accepted-событие после S НЕ
  квалифицирует — ордер отменяется ДО advance этого события
  (EXECUTION_WINDOW_EXPIRED); ожидание более позднего qualifying-бара
  невозможно: промежуточные accepted-события сдвигают watermark
  (§1.3); отложенное исполнение — [БЛОКИРОВАНО] v1.

### 1.2. Инвариант fill-before-advance (INV-4) и инварианты окна (INV-17)

[ФАКТ precondition] `vpm.apply()` требует
`confirmed == (signal.stream_epoch, signal.state_version_after)` РОВНО
(guard 3; нарушение → PositionStateError PREFIX_NOT_CONFIRMED +
protocol_violation [ФАКТ manager.py:645-679]).

Следствие для филла, основанного на T: применение филла к ИСХОДНОМУ
сигналу S_rec/V_S должно произойти ДО advance(T); после успешного
apply(S) glue подтверждает T (advance(T)); только затем обрабатывается
текущий сигнал события T. Точная последовательность — §3.

**[PHASE 1.2 — INV-17, окно исполнения (ED-27)]** — два дополняющих
инварианта, делающих fill-before-advance РЕАЛИЗУЕМЫМ при произвольном
потоке событий:

* **INV-17a (окно = одно accepted-событие):** ордер, созданный из
  сигнала S, разрешается (fill или cancel) ДО advance первого
  accepted-события, следующего за S; ни одно accepted-событие не
  подтверждается advance() при открытом окне PENDING-ордера того же
  экземпляра. Enforcement: гейт окна шага 2.0 конвейера (§3.1) —
  публичная проверка `confirmed_watermark(rid) ==
  (S.stream_epoch, S.state_version_after)` ДО fill_created/cancel;
  структурный бэкстоп — guard 3 [ФАКТ].
* **INV-17b (пост-advance корректность):** после advance(E) НЕ
  существует PENDING-ордера, чей signal-якорь != confirmed watermark
  экземпляра. Нарушение (детекция на любом шаге) = дефект glue →
  execution_blocked (fail-closed; E §8); штатно невозможно по
  построению (гейт 2.0). **PHASE 1.3 (INV-20-зеркало):** такое
  нарушение — УЖЕ ЗАКРЫТОЕ окно — НЕ является штатным истечением:
  никакой отмены с причиной EXECUTION_WINDOW_EXPIRED задним числом,
  никакого fill, никакой ретро-починки — только execution_blocked с
  сохранением доказательств и разрешением владельца (§3.1 шаг 2.0-б;
  §8; ARCHITECTURE §12.5 сц.7; INV-20).

**Скоуп окна (PHASE 1.3):** watermark VPM НЕ имеет измерения
инструмента: confirmed/applied ключуются ТОЛЬКО rid [ФАКТ
manager.py:432-433/1709-1719]; событие несёт РОВНО ОДИН instrument_id
[ФАКТ events.py:197-199]. Следствие: окно ED-27 действует НА ВЕСЬ rid
— при любом потоке, содержащем события разных инструментов, НЕ БОЛЕЕ
ОДНОГО PENDING-ордера на rid в любой момент времени (доказательство —
§1.4); формулировка «≤1 outstanding на (rid, instrument_id)»
(LIFECYCLE §5 п.6 в редакции PHASE 1.2) — ослабленное следствие,
заменена более сильным «≤1 outstanding на rid» (ED-5 пере-формулирован;
ED-28 — композиционный контракт, РАТИФИЦИРОВАН PHASE 1.7;
историческая метка «[ВОПРОС ВЛАДЕЛЬЦУ]» superseded).

Не-accepted исходы доставки (H3_REJECTED / NO_INSTANCE_FOR_KEY /
NO_ACTIVE_TARGET / AMBIGUOUS_TARGET), DeliveryFailureNotice и
не-событийные уведомления НЕ двигают watermark (нет
state_version_after — подтверждать нечего [ФАКТ PD-20]) и окно НЕ
закрывают: окно потребляется ТОЛЬКО accepted-событиями.

[ФАКТ] повтор `advance(v ≤ confirmed)` — идемпотентный no-op;
`advance(v > confirmed+1)` → GAP_DETECTED; чужая эпоха →
EPOCH_MISMATCH [ФАКТ manager.py advance docstring]. Эти правила —
структурный бэкстоп порядка.

### 1.3. PHASE 1.2 CORRECTION A: анализ последовательности с промежуточными событиями (обязательный анализ §3.2-§3.3 задания)

**Анализируемая последовательность (пример задания):**

```
S → VPM.advance(S) → create order → U1 → VPM.advance(U1)
  → U2 → VPM.advance(U2) → T → Fill(S,T) → VPM.apply(S, …)
```

где S — сигнальное событие; U1, U2 — промежуточные accepted-события
(например MARKET_DATA_UPDATE); T — первый элигибильный BAR_CLOSED.

**Вердикт: ПОСЛЕДОВАТЕЛЬНОСТЬ НЕВАЛИДНА.** Побитовая трассировка
watermark'а [ФАКТ]:

| Момент | confirmed watermark (rid) | Обоснование |
|---|---|---|
| после advance(S) | (S.epoch, S.state_version_after) | PD-20 [ФАКТ] |
| после advance(U1) | (U1.epoch, U1.state_version_after) | PD-20: КАЖДОЕ processed событие подтверждается [ФАКТ EVENT_ORDERING_AND_FRESHNESS_PROTOCOL §3 таблица: «подтверждает КАЖДОЕ обработанное обычное событие через advance()»] |
| после advance(U2) | (U2.epoch, U2.state_version_after) | то же |
| в момент VPM.apply(S,…) | (U2.epoch, U2.state_version_after) ≠ (S.epoch, S.state_version_after) | guard 3: точное равенство обязательно → PositionStateError PREFIX_NOT_CONFIRMED + protocol_violation в PJ [ФАКТ manager.py:645-679] |

Иными словами: ЛЮБОЕ промежуточное accepted-событие между S и T,
обработанное по обязательному протоколу PD-20, необратимо сдвигает
confirmed watermark ЗАКЯКОРЬ S; позднейший apply(S) не проходит guard 3.
Формулировка PHASE 1.1 «первый допустимый бар строго после S»
(неявно допускавшая промежуточные не-баровые события, ср. прежний
E-T6) — НЕСОВМЕСТИМА с принятым watermark-контрактом и снимается
настоящей корректировкой.

**Обязательная оценка политик (§3.3 задания):**

| Вариант | Содержание | Совместимость с [ФАКТ] VPM | Вердикт |
|---|---|---|---|
| A | Первое accepted-событие после S обязано быть событием исполнения; если нет — отмена/истечение ордера ДО advance этого события | ДА: окно разрешается до сдвига watermark; apply либо выполняется в окне (guard 3 пройден), либо никогда не требуется; никакой очереди/буфера | ВАЛИДНА — принята за основу [РАТИФИЦИРОВАНО ED-27 — PHASE 1.7] |
| B | Событие исполнения — только конкретное немедленно-следующее событие, со строгими проверками kind/causality | ДА: это binding-форма того же окна (BAR_CLOSED + инструмент + эпоха + seq > after_seq + accepted + якорная причинность P §3); без правила отмены A — неполна (что происходит при не-квалификации?) | ВАЛИДНА — сливается с A в единую политику [РАТИФИЦИРОВАНО ED-27 — PHASE 1.7] |
| C-1 | Не advance'ить промежуточные события до филла (заморозка подтверждений) | НЕТ: нарушает PD-20 (advance — обязательное подтверждение КАЖДОГО processed события [ФАКТ]); следующий advance → GAP_DETECTED [ФАКТ] | ОТВЕРГНУТА |
| C-2 | Буферизация исходов в glue с задержкой advance до прихода T | НЕТ: это и есть «очередь, молча ждущая через сдвиги watermark» — прямо запрещена заданием; нарушает PD-20 и R-1-зеркало (ноль буферизации событий glue — §5.6 п.5) | ОТВЕРГНУТА |
| C-3 | Пере-анкорировка филла на «текущий» сигнал/решение по позиции watermark'а | НЕТ: меняет decision identity перехода (lineage ордера↔решения; PD-17 state-registry по decision) | ОТВЕРГНУТА |
| C-4 | Ретроактивное применение через реконструкцию watermark-состояния VPM | НЕТ: приватные структуры VPM; переписывание применённой истории; S-12/N-10-запреты [ФАКТ] | ОТВЕРГНУТА |

**Обязательное объявление (§3.3 задания):** политика «ожидать
произвольно поздний BAR_CLOSED» (отложенное исполнение через
промежуточные accepted-события) — **[БЛОКИРОВАНО / BLOCKED] для H7.5
v1**: ни один вариант, не изобретающий deferred-fill-возможность в
VPM (запрещено: VPM не изменяется), не совместим с guard 3 + PD-20.
Единственная валидная детерминированная политика — ОКНО ИСПОЛНЕНИЯ
(A+B — РАТИФИЦИРОВАНО ED-27, PHASE 1.7):

1. Окно ордера O(S) = ровно одно accepted-событие — первое после S.
2. В этом слоте ордер разрешается: fill+apply (если событие
   квалифицирует и цена/pre-flight прошли) ЛИБО cancel ДО advance
   (EXECUTION_WINDOW_EXPIRED / PRICE_EVIDENCE_*).
3. Не-accepted исходы окно не потребляют (§1.2); RESET-событие
   разрешает ордер по RESET-протоколу (R §5 — отмена PENDING до
   vpm.on_reset).
4. Следствие (честно): в потоке со тиками (MARKET_DATA_UPDATE между
   бар) ордер, созданный на закрытии бара, будет отменён на первом
   же промежуточном тике; филлы возможны только когда следующее
   accepted-событие экземпляра — квалифицирующий BAR_CLOSED того же
   инструмента/эпохи (например, бар-ориентированный поток экземпляра
   — операционный выбор владельца, не изменение контрактов).
   Ратификация ED-27 обязательна (U-17).

### 1.4. PHASE 1.3 CORRECTION A: мульти-инструментальный анализ (обязательный анализ §3 задания PHASE 1.3)

**Трассировка скоупа watermark'а и идентичности события [ФАКТ]:**

| Факт | Содержание | Ссылка [ФАКТ] |
|---|---|---|
| F-A1 | watermark VPM не имеет измерения инструмента: `advance(runtime_instance_id, stream_epoch, state_version)` — РОВНО три аргумента; confirmed/applied ключуются ТОЛЬКО по rid | manager.py:432-433; :1709-1719 |
| F-A2 | событие H3 несёт РОВНО ОДИН instrument_id (обязательное поле RuntimeEvent); BAR_CLOSED payload — один бар {open, high, low, close, volume} этого инструмента | events.py:197-199; :88-92 |
| F-A3 | BarEvidence несёт РОВНО один instrument_id (verbatim события) | ED-23; P §1.4.1 [РАТИФИЦИРОВАНО ED-23 — PHASE 1.7] |
| F-A4 | VPM slot-ключ ВКЛЮЧАЕТ instrument_id (rid, run, instrument, definition, profile) — слоты РАЗНЫХ инструментов одного rid физически возможны, НО watermark у них ОБЩИЙ (F-A1) | manager.py:319-326 |
| F-A5 | register_slot_identity регистрирует РОВНО ОДНУ identity на rid | manager.py:228-260 |
| F-A6 | position_view(rid) при >1 открытых слотах → PositionInputError («v1 view требует селектор») | manager.py:1737-1749 |
| F-A7 | H5-диспетчер адресует событие экземплярам по (instrument_id, execution_run_id) | dispatcher.py:9-19 |
| F-A8 | InMemoryBarSource — РОВНО один источник на инструмент; несколько источников объединяются владельцем в батч для run() | bar_source.py:37-38 |
| F-A9 | merge-порядок M(h) интерливит события разных инструментов в ОДИН глобальный порядок потока | event_loop.py:100-121 |

**Анализируемая интерлив-последовательность (пример задания):
`S_A → BAR_CLOSED_B → BAR_CLOSED_A`** (один rid; два инструмента A и B;
S_A — сигнал по инструменту A, породивший ордер O_A):

| Момент | confirmed watermark (rid) | Состояние ордера O_A | Обоснование |
|---|---|---|---|
| после S_A (accepted; ордер создан) | (S_A.epoch, S_A.state_version_after) | PENDING; окно открыто | ED-27; INV-17a |
| BAR_CLOSED_B (accepted; НЕ квалифицирует O_A: чужой instrument_id — F-A2/F-A3) | ещё (S_A.epoch, S_A.ver) | РАЗРЕШАЕТСЯ В ЭТОМ СЛОТЕ: ШТАТНОЕ истечение окна → order_cancelled(EXECUTION_WINDOW_EXPIRED) ДО advance(B) | ED-27: следующее accepted-событие не квалифицирует |
| после advance(BAR_CLOSED_B) | (B.epoch, B.state_version_after) | CANCELLED (терминальное) | окно потреблено; apply(S_A) с этого момента структурно невозможен (guard 3) [ФАКТ] |
| BAR_CLOSED_A (accepted) | (B.epoch, B.ver) → (A.epoch, A.ver) после advance | ордера нет; BAR_CLOSED_A может породить НОВЫЙ сигнал S_A2 (свой якорь) с НОВЫМ окном | PD-20; шаги 5-11 конвейера |

**Вердикт: старый ордер O_A НЕ переживает BAR_CLOSED_B; BAR_CLOSED_A
НЕ заполняет O_A ни в какой точке.**

**Два outstanding-ордера (инструменты A и B) под одним rid —
доказательство невозможности:** ордер создаётся ТОЛЬКО шагом 11
конвейера из сигнала события E (шаг 6-9), а шаг 2.0 ТОГО ЖЕ цикла
разрешает ВСЕ PENDING-ордера rid ДО шагов 5-11 (fill или cancel ДО
advance(E)). Следовательно в любой момент между циклами событий у rid
НЕ БОЛЕЕ ОДНОГО PENDING-ордера; второй ордер (инструмента B) мог бы
возникнуть только из события, которое уже потребило окно первого
(инструмента A) — противоречие. Кардинальность «≤1 outstanding на
(rid, instrument_id)» (LIFECYCLE §5 п.6, PHASE 1.2) никогда не
достигает ограничения по инструменту — сильнейшее действующее
ограничение: **«≤1 outstanding на rid»** (ED-5 пере-формулирован).

**Один BAR_CLOSED может квалифицировать НЕ БОЛЕЕ ОДНОГО ордера:**
квалификация требует совпадения instrument_id ордера с РОВНО ОДНИМ
instrument_id события (F-A2/F-A3); совместно с «≤1 outstanding на rid»
максимально возможное число заполняемых одним BAR_CLOSED ордеров = 1.

**Обязательная оценка архитектурных исходов (§3 задания PHASE 1.3):**

| Вариант | Содержание | Совместимость с [ФАКТ] VPM | Вердикт |
|---|---|---|---|
| A | H7.5 v1 поддерживает ТОЛЬКО один инструмент на runtime_instance_id (композиционный/изоляционный контракт) | ДА: watermark per rid (F-A1); H5-диспетчер адресует по (instrument, run) (F-A7); бар-источник — один на инструмент (F-A8); портфель = НЕСКОЛЬКО rid (по одному на инструмент), каждый со своим watermark'ом и своим окном; мульти-инструментальность достигается КОМПОЗИЦИЕЙ на уровне выше, без изменения VPM | **ВАЛИДЕН — РАТИФИЦИРОВАН PHASE 1.7 (ED-28; U-18 RESOLVED): действующий композиционный контракт — один instrument_id на runtime_instance_id; мульти-инструментальный FILL внутри одного rid ЗАПРЕЩЁН; multi-slot selector не входит в v1 (U-9 DEFERRED); >1 открытых слотов → движок НЕ выбирает произвольный слот — fail-closed POSITION_VIEW_AMBIGUOUS/EXECUTION_BLOCKED до вмешательства** |
| B | Мульти-инструментальный FILL-режим в рамках ОДНОГО rid | НЕТ: потребовал бы пер-инструментных watermark'ов (изобретение новой способности VPM — запрещено) ИЛИ ослабления guard 3 (точное равенство confirmed==S-якоря [ФАКТ manager.py:661-679]) ИЛИ очереди, молча ждущей через сдвиги watermark (запрещено заданием PHASE 1.2 §3.3); ED-27-окно дополнительно закрывает любой второй ордер на первом же accepted-событии (§1.4) | **[БЛОКИРОВАНО / BLOCKED]** при неизменяемом текущем watermark-контракте VPM |
| C | Иной дизайн, совместимый с публичными API без пер-инструментных watermark'ов | Эквивалентен A: любой дизайн, дающий каждому инструменту собственное окно/apply-якорь, требует отдельного watermark'а, т.е. отдельного (rid, VPM-экземпляра) на инструмент — это и есть A, выраженный через композицию менеджеров; НИКАКОГО нового вида совместимости сверх A не существует | ПОГЛОЩЁН вариантом A (отдельной третьей архитектуры не существует) |

**Явное ограничение (не молчать):** мульти-инструментальная поддержка
исполнения в рамках одного rid НЕ заявляется только потому, что VPM
имеет несколько position-слотов (F-A4/F-A6: слоты ≠ watermark'ы;
>1 открытых слотов режется position_view). РЕШЕНИЕ ВЛАДЕЛЬЦА
ОБЯЗАТЕЛЬНО: ратифицировать ли композиционный контракт ED-28 (вариант
A) для v1; вариант B [БЛОКИРОВАНО]; отдельного варианта C нет.
До ратификации ED-28 все протокольные формулировки пакета читаются в
скоупе «один инструмент на rid» как [ПРЕДЛОЖЕНИЕ], не как принятый
факт. **(PHASE 1.8 — superseded-метка к историческому обороту выше:
«РЕШЕНИЕ ВЛАДЕЛЬЦА ОБЯЗАТЕЛЬНО» и «до ратификации» — формулировки
PHASE 1.3; ED-28 РАТИФИЦИРОВАН PHASE 1.7 (OWNER §2/§3.7), скоуп
«один инструмент на rid» — действующая норма; содержание анализа не
меняется.)**

## 2. Watermark-контракты VPM (не изменяются)

| Контракт | Содержание | Ссылка [ФАКТ] |
|---|---|---|
| advance — единственный канал подтверждения | до контекста; для ЛЮБОГО обработанного обычного события | EVENT_ORDERING §3 шаг 3; CORRECTION-2 |
| открытие эпохи (сценарий A) | первое событие == A+2 РОВНО; A = ResetNotice.state_version_after | EVENT_ORDERING §1.3 (доказано H7_3_3_RESET_VERSION_TRACE) |
| сценарий B (после snapshot/restore) | следующее событие == K+1 от восстановленного watermark; только после start()+RECOVERY_CONSISTENCY gate | EVENT_ORDERING §1.3.9 |
| bootstrap эпохи 1 | first-observation, нижняя граница v ≥ 2 | EVENT_ORDERING §1.3.8 |
| applied продвигается | ТОЛЬКО успешным state-changing переходом, ровно один раз, внутри apply | EVENT_ORDERING §3 шаг 9 |
| F-1 (Risk Gate) | context.epoch == signal.stream_epoch И context.state_version == signal.state_version_after СТРОГО | [ФАКТ DATA_CONTRACTS_H7_2 §F-1] |
| диагностика/отказ apply | applied НЕ двигают; событие уже подтверждено advance | EVENT_ORDERING §3 |

H.7.5 не добавляет и не изменяет ни одного watermark-правила: все
подтверждения выполняет glue существующим `advance()`; H.7.5 читает
watermark'ы через публичные `confirmed_watermark(rid)`/
`applied_watermark(rid)` [ФАКТ manager.py:1709-1719].

## 3. Канонический FILL-конвейер (ED-15)

### 3.1. Последовательность на одно событие (accepted, kind="event")

Пер-событийный цикл glue в FILL-режиме (однопоточный; события в
T-1-порядке — §5). **PHASE 1.2:** добавлен гейт окна (шаг 2.0,
ED-27 — РАТИФИЦИРОВАН PHASE 1.7) и watermark-трассировка (§3.1.1):

```
 Шаг 0  [H5] event_loop.run([E]) → DispatchOutcome (§5; singleton-вызов)
        [H3] state update E выполняется ВНУТРИ dispatch (payload→
        state_version_after; событие принято или отклонено)
 Шаг 1  [H6] adapter.build_input(E, outcome) → decide(inp) → result_E | None
        (reset-исход → RESET-протокол R §5; fill-фаза/шаги 5-7 на
        reset-событии не выполняются)

 --- FILL-ФАЗА (до advance!; окно INV-17a) ---
 Шаг 2  engine.fill_outstanding_orders(rid, bar_evidence(E), provider,
        state_source):
  2.0   ГЕЙТ ОКНА (ED-27; пере-формулирован PHASE 1.3): для КАЖДОГО
        PENDING-ордера O экземпляра rid (в порядке создания —
        record_index; НЕ БОЛЕЕ ОДНОГО PENDING на rid — §1.4), РОВНО в
        таком порядке:
        (2.0-а) E квалифицирует O (BAR_CLOSED; инструмент/прогон
              ордера; та же эпоха; seq > after_seq; accepted)?
              НЕТ → ШТАТНОЕ истечение окна — допустимо ТОЛЬКО при
              ОТКРЫТОМ окне: confirmed_watermark(rid) ==
              (S_O.epoch, S_O.state_version_after) РОВНО [публичная
              проверка; advance(E) ещё НЕ выполнен] → append
              order_cancelled (reason=EXECUTION_WINDOW_EXPIRED;
              PENDING→CANCELLED) ДО advance(E); fill-путь не
              выполняется. ДА → шаг 2a-2c.
        (2.0-б) ОКНО УЖЕ ЗАКРЫТО (confirmed_watermark(rid) !=
              (S_O.epoch, S_O.state_version_after) в момент
              разрешения ордера): PENDING-ордер пережил advance —
              нарушение INV-17b, ДЕФЕКТ протокола (glue/K1-аномалия),
              НЕ штатное истечение: НИКАКОГО fill (guard 3 всё равно
              отвергнет apply [ФАКТ manager.py:661-679]); НИКАКОЙ
              ретроспективной отмены с причиной
              EXECUTION_WINDOW_EXPIRED («отмена до advance» была бы
              ЛОЖЬЮ — требуемая до-advance-возможность уже упущена);
              append execution_blocked (+ execution_protocol_
              violation; payload: order_sha256, якоря S_O, текущий
              confirmed_watermark(rid), причина PROTOCOL_VIOLATION);
              ордер ЗАМОРАЖИВАЕТСЯ в PENDING; исполнение экземпляра
              блокируется до разрешения владельца (§8;
              ARCHITECTURE §12.5 сц.7; INV-20).
        (2.0-в) квалифицирует, но provider/pre-flight отказал →
              order_cancelled (PRICE_EVIDENCE_*) ДО advance(E) (ED-8).
   2a   provider.price_for(O, bar_evidence(E)) → ExecutionPrice | отказ
        [PHASE 1.1 ED-23: evidence несёт payload {bar: OHLCV}; P §1.4]
   2b   pre-flight (LIFECYCLE §6: структура; pair-binding; is_applied()
        == False [через PositionStateSource — ED-21; ARCH §4.7];
        элигибильность + ОКНО (§1.2 INV-17a); СВЕЖИЙ снимок позиции
        (PositionSnapshot); quantity-сверка; причинность цены публичной
        validate_execution_price_causality)
   2c   append fill_created (ордер PENDING→FILLED; append-before-state)
        → возврат fill-обязательства glue
 Шаг 3  glue: vpm.apply(S_rec_исходный, V_исходный, execution_price)
        — confirmed всё ещё == (S.epoch, S.state_version_after) РОВНО
        (advance(E) ещё НЕ выполнен) → guard 3 выполнен
        → VPM append-ит собственный PositionTransition
        (OPENED/CLOSED; applied := якорь S внутри apply [ФАКТ шаг 9])
 Шаг 4  engine.confirm_fill_applied(fill_sha256, transition):
        верификация якорей (§3.3) → append fill_applied
        (ордер FILLED→APPLIED)

 --- ОБРАБОТКА ТЕКУЩЕГО СОБЫТИЯ (PD-20 без изменений) ---
 Шаг 5  reader.consume(event=E, outcome, result_E, engine) → элемент
        потока (0 или 1) [ФАКТ consume:558-586]
 Шаг 6  если DecisionEvent D_E: interpreter.interpret(D_E) → S_rec_E
 Шаг 7  glue: vpm.advance(rid, E.stream_epoch, E.state_version_after)
        — ЕДИНСТВЕННОЕ подтверждение события E (PD-20 шаг 3;
        после fill-фазы → fill-before-advance И окно INV-17a выполнены)
 Шаг 8  glue: проверка confirmed == (E.epoch, E.state_version_after)
        РОВНО (PD-20 шаг 4)
 Шаг 9  adapter: build RiskContext (F-1 СТРОГО; контекст видит
        post-fill состояние позиции — филлы шага 2 уже применены)
        risk_gate.check(S_rec_E, context) → V_E
 Шаг 10 V_E.allowed == False → позиционных действий нет (PD-20 шаг 6)
 Шаг 11 V_E.allowed == True:
        engine.process_allowed_decision(S_rec_E, V_E):
        - execution_enabled=False → order_not_created
          (EXECUTION_NOT_PERMITTED; audit-only; ED-18)
        - ENTRY при OPEN / EXIT при FLAT / outstanding-ордер слота /
          недоступное количество/направление → order_not_created
          (закрытые причины; LIFECYCLE §6/§7)
        - иначе → append order_created (ордер PENDING;
          eligible_bar_binding = {BAR_CLOSED, epoch, after_seq =
          S_rec_E.sequence_number}; окно исполнения INV-17a открыто —
          разрешается на СЛЕДУЮЩЕМ accepted-событии, ED-27)
 Шаг 12 наблюдения аудита (glue; будущее — §11 ARCHITECTURE)
```

#### 3.1.1. Полная watermark-трассировка канонического конвейера (§3.4 задания PHASE 1.2)

Точная относительная позиция КАЖДОЙ операции к watermark'у VPM
(канонический случай: событие E = T — квалифицирующий бар ордера O(S);
confirmed до шага 0 == (S.epoch, S.state_version_after)):

| Шаг | Операция | confirmed до | confirmed после | applied после | Комментарий |
|---|---|---|---|---|---|
| 0 | доставка события E в run([E]); H3 state update; H5 dispatch | (S.epoch, S.ver) | (S.epoch, S.ver) | без изменений | watermark НЕ двигается диспетчеризацией; двигает ТОЛЬКО advance [ФАКТ PD-20] |
| 1 | decision construction: build_input(E,outcome) → decide(E) | (S.epoch, S.ver) | (S.epoch, S.ver) | — | чтения позиционно-якорены [ФАКТ decision_input.py:260-290] |
| 2.0 | гейт окна: квалификация события; ШТАТНОЕ истечение (EXECUTION_WINDOW_EXPIRED) ТОЛЬКО при открытом окне; закрытое окно → execution_blocked (НЕ cancel; шаг 2.0-б) | (S.epoch, S.ver) | (S.epoch, S.ver) | — | публичное чтение confirmed_watermark(rid) [ФАКТ manager.py:1709-1713]; cancel/blocked-ветки НЕ двигают watermark |
| 2a | price evidence acquisition: provider.price_for(O, BarEvidence(E)) | (S.epoch, S.ver) | (S.epoch, S.ver) | — | якоря цены == якоря E; без VPM-взаимодействия |
| 2b/2c | pre-flight; append fill_created (PENDING→FILLED) | (S.epoch, S.ver) | (S.epoch, S.ver) | — | append-before-state EJ; watermark не трогается филлом |
| 3 | VPM apply(S_rec, V, price) | (S.epoch, S.ver) — РОВНО ⇒ guard 3 пройден | (S.epoch, S.ver) | (S.epoch, S.ver) — РОВНО | ЕДИНСТВЕННАЯ точка сдвига applied; переход appended в PJ до мутации [ФАКТ apply docstring] |
| 4 | confirm_fill_applied → append fill_applied (FILLED→APPLIED) | (S.epoch, S.ver) | (S.epoch, S.ver) | (S.epoch, S.ver) | верификация якорей §3.3; watermark не двигается |
| 5-6 | Reader consume; SignalRecord создания события E | (S.epoch, S.ver) | (S.epoch, S.ver) | — | fill-фаза не создаёт элементов потока [ФАКТ consume docstring] |
| 7 | VPM advance(rid, E.epoch, E.ver) | (S.epoch, S.ver) | (E.epoch, E.ver) | (S.epoch, S.ver) | ЕДИНСТВЕННОЕ подтверждение E; выполняется ПОСЛЕ разрешения окна |
| 8 | проверка confirmed == (E.epoch, E.ver) РОВНО | (E.epoch, E.ver) | (E.epoch, E.ver) | — | PD-20 шаг 4 [ФАКТ] |
| 9 | RiskContext build + risk_gate.check(S_rec_E, …) | (E.epoch, E.ver) | (E.epoch, E.ver) | — | F-1 СТРОГО: контекст == якоря E; видит post-fill позицию |
| 10-11 | process_allowed_decision(S_rec_E, V_E) → order_created (новый ордер PENDING; окно открыто) | (E.epoch, E.ver) | (E.epoch, E.ver) | — | новый ордер разрешается на следующем accepted-событии (INV-17a) |
| 12 | аудит-наблюдения; следующий сигнал события E обрабатывается; следующий цикл начинается с шага 0 уже для события E+1 | (E.epoch, E.ver) | — | — | последующая обработка сигнала — шаги 5-11 того же цикла |

Инвариант трассировки: между шагами 0 и 7 confirmed НЕИЗМЕНЕН
(== якоря S); сдвиг confirmed — ровно один, в шаге 7; сдвиг applied —
ровно один, в шаге 3; cancel-ветка шага 2.0 не двигает ни один
watermark.

RESET-события (outcome.kind == "reset" / ResetNotice) обрабатываются
по RESET-протоколу (`RECOVERY_AND_RESET_PROTOCOL.md` §5) — fill-фаза
на reset-событии НЕ выполняется.

### 3.2. Соответствие PD-20 (доказательство нерасшения)

| Правило PD-20 [ФАКТ] | Сохранение в FILL-конвейере |
|---|---|
| подтверждение КАЖДОГО processed обычного события через advance | шаг 7 выполняется для КАЖДОГО accepted-события; fill-фаза/окно разрешаются ДО advance (шаг 2) — ни одно событие не остаётся неподтверждённым |
| advance ДО Risk Gate evaluation (шаг 3 → шаг 5) | шаг 7 перед шагом 9 — выполнено |
| confirmed == S-якоря РОВНО перед apply (шаг 4) | шаг 3 выполняется до шага 7 — инвариант INV-4 |
| ровно одно подтверждение на событие; повтор — no-op | шаг 7 один; fill-фаза не подтверждает события (применяет СТАРЫЙ сигнал) |
| applied — только внутри успешного apply (шаг 9 PD-20) | шаг 3 — штатный apply; ничего другого applied не двигает |
| F-1 строгое равенство контекста | шаг 9 после шага 7 — равенство выполнено по построению |
| glue получает ExecutionPrice от доверенного provider (PD-20 шаг 7) | шаг 2a — тот же домен доверия (EXECUTION_PRICE_POLICY §1) |
| порядок элементов потока Reader = порядок журнала H.6 = порядок доставки H.5 (T-1) | §4 — consume не перемещается |

Канонический 10-шаговый DIRECT-конвейер PD-20 не модифицируется:
FILL-конвейер — надстройка glue (гейт окна и шаги 2-4 вставлены до
шага 3 PD-20 для события T; шаг 7 PD-20 для сигнала S выполняется
в шаге 3 конвейера как apply исходного сигнала). Документ PD-20 не
изменяется.

### 3.3. Верификация якорей confirm_fill_applied (полный список; §6.8 задания)

Перед append fill_applied сравниваются ВСЕ доступные якоря:

| Якорь | Источник сравнения |
|---|---|
| runtime_instance_id | transition.runtime_instance_id == order.runtime_instance_id |
| execution_run_id | transition.execution_run_id == order.execution_run_id |
| decision_sha256 | transition.decision_sha256 == order.decision_sha256 |
| signal_sha256 | transition.signal_sha256 == order.signal_sha256 |
| verdict identity | transition.verdict_sha256 == order.verdict_sha256 |
| stream_epoch | transition.stream_epoch == order.stream_epoch |
| state_version | transition.state_version_after == order.state_version_after |
| event anchors | transition.event_id == S.event_id; sequence_number == S.sequence_number |
| execution_price_sha256 | transition.execution_price_sha256 == fill.execution_price.execution_price_sha256 |
| transition kind | OPENED (ENTRY-ордер) / CLOSED (EXIT-ордер) |
| transition identity | transition_sha256 присутствует; position_id согласован (OPENED → новый, CLOSED → закрываемый) |
| watermark | applied_watermark(rid) == (S.epoch, S.state_version_after) после apply |

Любое расхождение → ExecutionStateError + `execution_blocked`
(fail-closed; R §6.5 Outcome 3). Предварительный фильтр —
`is_applied(rid, decision_sha256)` [ФАКТ]: True до confirm → конфликт
применения (протокол); False после успешного apply → дефект glue.
**PHASE 1.4 (ED-30; R §6.7; INV-21):** если состояние — E2 (переход
ТОЛЬКО в PJ; is_applied()==False/transition_for()==None — окно
append-before-state VPM [ФАКТ manager.py:995-1008/1058-1068]), то
верификация якорей по настоящему листу И append fill_applied
выполняются РОВНО ПОСЛЕ успешной реконструкции операционного
состояния VPM публичным `vpm.recover()` (РОВНО ОДИН проход на
recovery-сессию — R §3.3; glue-шаг) И повторной верификации
(recovery_status == RECOVERED; is_applied==True;
transition_for identity-равен PJ-записи; applied_watermark ==
(S.epoch, S.state_version_after)). Matching PJ-переход — НЕОБХОДИМОЕ,
но НЕ достаточное условие ack; отказ реконструкции → Outcome 3
(R §9 п.15). При E3 (реестры полны) — штатный лист без реконструкции.
**PHASE 1.5 (ED-31 — РАТИФИЦИРОВАН PHASE 1.7; историческая метка «[ПРЕДЛОЖЕНИЕ]» superseded):** PJ-верификация ДО реконструкции —
точный API (R §6.7 шаг 2): публичная выборка `all_records()`/
`journal_for(rid)` → `verify_continuity()` ВСЕГО PositionJournal
(БЕЗ аргументов; проверка непрерывности выборки НЕ поддерживается
[ФАКТ journal.py:186-195]) → `verify_record(record)` каждой найденной
записи [ФАКТ journal.py:161-172] → количество кандидатов (РОВНО ОДНА
запись перехода) + полная identity-связка с FILLED-ордером; recovery-
сессия — РОВНО ОДИН глобальный `vpm.recover()` на формально
определённую сессию (R §3.3.1).

## 4. Интеграция Reader (H.7.0)

* `reader.consume()` вызывается glue РОВНО на фактических вызовах
  decide() [ФАКТ consume docstring:558-586]; fill-фаза НЕ создаёт
  элементов потока Reader'а — порядок элементов DC-1/DC-2/DC-3/DC-4
  и их привязка к решениям не меняются.
* Порядок элементов потока = порядок записей журнала H.6 = порядок
  доставки H.5 (T-1) [ФАКТ DOWNSTREAM §3 инварианты] — сохранён
  (fill-фаза находится МЕЖДУ decide(E) и consume(E), не между
  элементами потока).
* ResetNotice обрабатывается glue по RESET-протоколу ДО любых
  событий новой эпохи [ФАКТ DOWNSTREAM §2 п.4 H.7.3.4].
* SuspensionNotice: glue прекращает действия по РЕШЕНИЯМ экземпляра
  (DC-3 [ФАКТ]); взаимодействие с уже созданными ордерами — §7.
* DeliveryFailureNotice: audit-only; fill-фаза/ордера не затрагиваются
  (ARCH §12.3 доп. сценарии).

## 5. Гипотеза H5 singleton-run (оценка; §6.6 задания)

### 5.1. Формулировка гипотезы

H5 `SequentialEventLoop.run(events)` обрабатывает ПОЛНЫЙ батч и не
имеет callback/interleaving-хука [ФАКТ event_loop.py:198-293: батч —
неизменяемый снимок; шаг 3 — последовательный dispatch без точек
входа; никаких lifecycle-переходов; R-1 — ничего не хранится между
вызовами run()]. ГИПОТЕЗА: pre-слияние детерминированной
последовательности событий и пособытийные вызовы `run([e])`
сохраняют ВСЕ семантики H5.

### 5.2. Факты, на которых построена оценка [ФАКТ]

1. `deterministic_stream_merge(events)` — ПУБЛИЧНАЯ чистая функция
   H.5 (event_loop.py:124-178; экспортируется) — РОВНО тот алгоритм
   T-1, который run() применяет к снимку (event_loop.py:230-232).
2. run() для singleton-батча: merge одного события == само событие;
   dispatch единственного события; РОВНО один исход.
3. H6-адаптер: `align(batch, result)` сам пере-вычисляет порядок
   через `deterministic_stream_merge` [ФАКТ decision_input.py:142-181]
   и требует пары (событие, исход) 1:1.
4. `build_input` читает execution_trace H.3 курсором, ЗАЯКОРЕННЫМ на
   (event_id, stream_epoch, state_version_after) — позиционно, а не
   по «живому» состоянию [ФАКТ decision_input.py:260-290]; никакой
   downstream-модуль не читает state_payload (проверено grep по
   decision_engine/decision_stream/signal_interpretation/risk_gate/
   virtual_position — единственное упоминание: docstring
   virtual_position/pricing.py:298, glue-источник).

### 5.3. Аргументы эквивалентности (не доказательство — план доказательства)

* **Порядок dispatch**: если glue вычисляет порядок РОВНО публичной
  `deterministic_stream_merge(batch)` и вызывает run([e]) в этом
  порядке, то порядок dispatch == порядку run(batch) (та же чистая
  функция над тем же множеством; singleton-merge тождественен).
* **Исходы H.3/H.5**: события доставляются диспетчеру в том же
  порядке; H.3 не хранит состояния МЕЖДУ событиями, зависящего от
  границ батча (state эволюционирует пер-событие) → эволюция
  состояния и исходы (в т.ч. дедуп, H3_REJECTED, state_version_after)
  идентичны.
* **Результат run()**: EventLoopResult пер-вызова агрегируется glue
  (processed_count = Σ; failed_count = Σ; has_failures; outcomes в
  порядке) — контрактные поля восстанавливаются точно.
* **H6**: build_input позиционно-якорен (5.2.4) → DecisionInput
  идентичен в обоих режимах; курсор чтения per-instance вперёд —
  порядок чтения сохранён.
* **exactly-one-outcome-per-event** [ФАКТ] сохраняется пер-вызов;
  повторных доставок/вторых исходов не существует (P-7/T-2 [ФАКТ]).

### 5.4. Возможные семантические различия (честный список)

| # | Различие | Оценка |
|---|---|---|
| D1 | Момент обработки downstream: run(batch) диспетчирует ВЕСЬ батч ДО первого decide; interleaved — decide(S) ДО dispatch(T) | Для H.3/H.6 различия НЕТ (чтения позиционно-якорены; downstream не пишет H.3). Различие наблюдаемо ТОЛЬКО для «живых» наблюдателей состояния H.3 (их в принятых слоях нет) |
| D2 | Окно отказа: исключение downstream после run(batch) оставляет H.3 продвинутым на весь батч; interleaved останавливает dispatch на текущем событии | Реально; требует явной fail-closed политики glue (§5.6 п.3) |
| D3 | Окно api-RESET: interleaved допускает api-сброс владельца МЕЖДУ событиями батча (H.3 в середине батча); run(batch) диспетчирует батч атомарно | Реально; политика glue: api-RESET обрабатывается ТОЛЬКО на границах батчей (§5.6 п.4); сброс в середине — fail-closed останов |
| D4 | Агрегат EventLoopResult: N singleton-результатов вместо одного | Форма, не семантика; glue агрегирует (5.3) |
| D5 | Ошибочный порядок при отказе glue использовать merge-функцию | Риск реализации; смягчение: обязательный запрет ре-имплементации порядка (§5.6 п.1) + интеграционный тест vs run(batch)-базлайн |

### 5.5. Поведение при RESET и отказах доставки

* RESET (event-triggered): ResetNotice — элемент потока; в
  interleaved-режиме обрабатывается на СВОЁМ событии (до событий
  новой эпохи) — идентично run(batch)-режиму; pending-ордера
  отменяются по RESET-протоколу (R §5).
* api-RESET: вне потока событий; только границы батчей (D3).
* Отказы доставки (T-2/T-2.1 [ФАКТ]): пер-событийные ветки
  AMBIGUOUS_TARGET/NO_INSTANCE_FOR_KEY/NO_ACTIVE_TARGET — семантика
  веток не зависит от размера батча; исход — РОВНО один DispatchOutcome.

### 5.6. Обязательства glue при singleton-run (ED-16)

1. Порядок — ТОЛЬКО публичная `deterministic_stream_merge(batch)`;
   ре-имплементация порядка glue ЗАПРЕЩЕНА.
2. Всякое событие батча должно быть dispatch-нуто (никаких пропусков
   без исхода — зеркально «каждое событие батча даёт исход» [ФАКТ]).
3. Отказ/исключение downstream → немедленный fail-closed останов
   цикла (никаких дальнейших run()-вызовов до вмешательства
   владельца; состояние H.3 «заморожено» на текущей точке — честная
   точка восстановления).
4. api-RESET — только на границах батчей; обнаруженный mid-batch
   сброс → fail-closed останов.
5. Ноль буферизации событий glue между событиями (зеркало R-1;
   pending-ордера H.7.5 — НЕ буферизация событий: это собственные
   объекты слоя, события не задерживаются и не ретранслируются —
   различие зафиксировано явно против формулировки «буферизация
   событий между батчами запрещена» [ФАКТ DOWNSTREAM §6]).

### 5.7. Доказательные обязательства (PHASE 1.8: РОВНО ДВА ГЕЙТА — PRE-IMPLEMENTATION GATE §5.7.1 блокирует СТАРТ реализации; POST-IMPLEMENTATION INTEGRATION GATE §5.7.2 обязателен для интеграционной приёмки ПОСЛЕ реализации; ни один TOBL не PASSED без реального выполнения тестов; PHASE 1.7 — пере-собран БЕЗ круговой зависимости)

**PHASE 1.8 (§5 ТЗ PHASE 1.8 — ЯВНОЕ разделение гейтов; устраняет
возможное прочтение заголовка PHASE 1.6/1.7 «ЖЁСТКИЙ ГЕЙТ:
реализация НЕ стартует без них» как требования ВСЕХ обязательств
§5.7 до реализации):**

| Гейт | Обязательства | Когда выполняется | Требует H7.5-движка/EJ? | Что блокирует при провале |
|---|---|---|---|---|
| **PRE-IMPLEMENTATION GATE (ROADMAP GATE-2 PRE)** | ТОЛЬКО §5.7.1 — TOBL-H5-1…9 | ДО реализации H7.5 | НЕТ — только существующие публичные API принятых пакетов (независимый harness) | НАЧАЛО FILL/integration-реализации (группы BLOCKED до отдельного решения владельца — B-2); H5 НЕ меняется автоматически |
| **POST-IMPLEMENTATION INTEGRATION GATE (ROADMAP GATE-9 POST)** | ТОЛЬКО §5.7.2 — TOBL-PI-1…4 | ТОЛЬКО ПОСЛЕ реализации H7.5, перед финальной интеграционной приёмкой | ДА — фактические ExecutionJournal и PositionJournal | ФИНАЛЬНУЮ ИНТЕГРАЦИОННУЮ ПРИЁМКУ; НЕ является prerequisite для НАЧАЛА реализации |

Никакая формулировка настоящего раздела НЕ требует прохождения
TOBL-PI-1…4 до создания самого H7.5. U-2 остаётся открытым до
фактического выполнения Pre-implementation proof. Ни один TOBL не
помечается PASSED без реального выполнения тестов (в любой из двух
фаз).

**PHASE 1.7 (§7 ТЗ):** прежний единый перечень пере-разделён на ДВЕ
фазы доказательства: Pre-implementation proof НЕ должен требовать
готового H7.5 VirtualExecutionEngine или его ExecutionJournal — иначе
возникала бы круговая зависимость (доказательство, необходимое для
старта реализации, требовало бы самой реализации); Post-implementation
integration proof требует фактических журналов и выполняется
интеграционной группой H. Ни один TOBL не помечается PASSED без
реального выполнения тестов (в любой из двух фаз).

#### 5.7.1. Pre-implementation proof (НЕ требует H7.5-движка/журнала)

Выполняется на независимом тестовом harness ТОЛЬКО на публичных API
принятых пакетов (H5/H3/H6/H7.0/H7.1/H7.2.5/H7.3.1): H5 dispatch
order/outcomes; H3 state_version/execution_trace; H6
align/build_input/DecisionResult; существующие downstream журналы
(SignalJournal/RiskJournal/PositionJournal/AuditJournal); RESET,
delivery failure, multi-instance и partial-prefix случаи; окно VPM
fill-before-advance/cancel-before-advance — через harness-драйвер,
выполняющий протокол РОВНО публичными вызовами (apply/advance/
on_reset/confirmed_watermark), БЕЗ H7.5 ExecutionEngine и БЕЗ его
ExecutionJournal.

| ID | Обязательство | Критерий |
|---|---|---|
| TOBL-H5-1 | Эквивалентность порядка: run(B) vs interleaved run([e_i]) на корпусах 1-3 потоков/1-3 экземпляров | кортежи DispatchOutcome побитово равны |
| TOBL-H5-2 | Эквивалентность H.3-эволюции: state_version/дедуп/trace | state_payload/trace идентичны после обоих режимов |
| TOBL-H5-3 | Эквивалентность H.6: DecisionResult/journal | побитово равны |
| TOBL-H5-4 (пере-скоуплен PHASE 1.7) | Эквивалентность downstream-журналов ПРИНЯТЫХ слоёв (интерпретация/риск/позиция — SignalJournal/RiskJournal/PositionJournal) | существующие downstream-журналы побитово равны (с точностью до processing_timestamp вне identity); Journal слоя ИСПОЛНЕНИЯ (H7.5 EJ) НЕ требуется — его equivalence переносится в Post-implementation proof (§5.7.2, TOBL-PI-1) |
| TOBL-H5-5 | Отказ-ветки: H3_REJECTED/AMBIGUOUS/NO_INSTANCE в обоих режимах | исходы и последующее поведение равны |
| TOBL-H5-6 | RESET внутри/на границе батча | контракт §5.5 выполнен |
| TOBL-H5-7 (PHASE 1.1) | Частичная доставка батча: останов/отказ ПОСЛЕ доставки подмножества батча в interleaved-режиме; продолжение/восстановление | состояние и последующие исходы идентичны run(batch)-базлайну с тем же подмножеством; никаких скрытых догоняющих доставок |
| TOBL-H5-8 (PHASE 1.1) | Детерминированный replay: повтор singleton-последовательности воспроизводит конечное состояние run(batch) | побитовая идентичность журналов всех слоёв (кроме не-identity меток) |
| TOBL-H5-9 (PHASE 1.2; пере-скоуплен PHASE 1.7) | Эквивалентность политики ОКНА ИСПОЛНЕНИЯ (ED-27): fill-before-advance + cancel-before-advance ведут себя ИДЕНТИЧНО в run(batch)-post-pass (последовательный проход по парам align() в merge-порядке: разрешение окна каждого события ДО его advance) и в interleaved run([e]) | watermark-трассировки §3.1.1 и журналы VPM (PJ) побитово равны на корпусах: (i) S→T соседние; (ii) S→тик→T (cancel-ветка); (iii) S→несколько accepted→T; (iv) RESET следующим событием; (v) multi-instance интерливинг; EJ-журналы НЕ требуются — harness-драйвер фиксирует исходы окна вне H7.5 (§5.7.1) |

Каждое обязательство включает проверку сохранения ВСЕХ исходных
гарантий H5 (T-1 порядок, exactly-one-outcome-per-event P-7, R-1
без-памяти-между-вызовами, T-2 отказ-ветки, P-8 batch-атомарность
измеримо на корпусах). **Pre-implementation proof НЕ создаёт
зависимости от H7.5-артефактов.**

#### 5.7.2. Post-implementation integration proof (фактическая реализация; PHASE 1.8: POST-IMPLEMENTATION INTEGRATION GATE — ROADMAP GATE-9 POST)

Выполняется интеграционной группой H ПОСЛЕ реализации H7.5 (согласно
ROADMAP; сама реализация — предмет ОТДЕЛЬНОГО ТЗ после аудита
PHASE 1.8): фактический H7.5 ExecutionJournal; фактический VPM
PositionJournal; фактический fill-before-advance; фактический
RESET/recovery; фактическое равенство ожидаемым результатам.
**(PHASE 1.8)** настоящие обязательства НЕ являются prerequisite для
НАЧАЛА реализации (никакое требование их прохождения до создания
H7.5 не существует ни в одном документе пакета) и ОБЯЗАТЕЛЬНЫ как
гейт интеграционной приёмки.

| ID | Обязательство | Критерий |
|---|---|---|
| TOBL-PI-1 | Эквивалентность слоя исполнения: run(batch)-post-pass vs interleaved run([e_i]) с фактическим H7.5 EJ | ExecutionJournal-журналы побитово равны (с точностью до processing_timestamp вне identity) |
| TOBL-PI-2 | Фактический fill-before-advance: apply(S) выполняется ДО advance(T) в обеих модах с фактическими EJ+PJ | EJ (fill_created→fill_applied) и PJ (transition) согласованы; watermark-трассировка §3.1.1 побитова |
| TOBL-PI-3 | Фактический RESET/recovery: RESET-протокол R §5-§7 и recovery-сессия R §3.3.1 в обеих модах | per-rid EXG-результаты (R §4.1) SESSION_PASSED — включая ДОПУСТИМЫЙ исход «SESSION_PASSED при ожидаемом E4 EXECUTION_BLOCKED» (EXG-5(B): E4-rid может иметь EXG_RID_PASSED как доказательство согласованности сохранённого blocked-состояния; доставка E4 НЕ возобновляется; PHASE 1.8); кардинальность МАКСИМУМ ОДИН VPM-проход соблюдена |
| TOBL-PI-4 | Фактическое равенство ожидаемым результатам: сквозная сверка всех слоёв | итоговые журналы всех слоёв == ожидаемым по сценарным матрицам ARCH §12-§12.8 |

#### 5.7.3. Failure-semantics альтернативы run(batch)-post-pass (ЯВНО определено; PHASE 1.7)

`run(batch)-post-pass` может оставаться альтернативным проектным
вариантом, НО НЕ считается автоматически доказанным. Его отдельные
failure semantics определены ЯВНО:

1. H5 уже обработал ВЕСЬ батч до downstream post-pass: отказ glue на
   пост-проходе НИКАК не «откатывает» H3 — НЕЛЬЗЯ утверждать, что H3
   остановился на событии ошибки glue; H3 продвинут на ВЕСЬ батч
   (state_version/execution_trace включают все события батча).
2. Отказ post-pass (исключение/протокольное нарушение glue) →
   fail-closed останов downstream-обработки БЕЗ дальнейших run()-вызовов
   до вмешательства владельца; честная точка восстановления — граница
   батча ПОСЛЕ dispatch всего батча и ЗАВЕРШЕНИЯ post-pass; частичный
   post-pass не возобновляется «с середины» — перезапуск post-pass
   целиком по уже диспетчированному батчу (идемпотентно по pre-checks
   протокола двух журналов).
3. api-RESET между dispatch батча и post-pass — fail-closed останов
   (несовместимо с окном ED-27 в этом батче; владелец).
4. Окно ED-27 разрешается в post-pass ДО advance каждого события
   (merge-порядок) — эквивалентность interleaved-режиму фиксирует
   TOBL-H5-9 (Pre-implementation) и TOBL-PI-1/PI-2 (Post-implementation);
   без PASSED этих обязательств пост-проход не включается как рабочий
   режим.
5. Ни одно из вышеперечисленного НЕ изменяет принятое поведение H5:
   H5 не модифицируется ни при каком исходе гейта (§9 задания PHASE 1.1).

При провале ОБЯЗАТЕЛЬНОГО H5-гейта группы FILL/integration остаются
BLOCKED до отдельного решения владельца (B-2).

**Вердикт (PHASE 1.2):** гипотеза совместима со всеми [ФАКТ]-
контрактами H5/H6 и предварительно не противоречит ни одному принятому
правилу; НО она остаётся гипотезой до выполнения TOBL-H5-1…9.
Провал ЛЮБОГО обязательства — **БЛОКИРУЮЩАЯ архитектурная проблема**
([БЛОКИРОВАНО]): singleton-run отвергается, интеграция возвращается на
run(batch)-базлайн (fill-фаза/окно выполняются на post-batch проходе
glue по парам align() В merge-порядке: разрешение окна (fill или
cancel) ДО advance каждого события — TOBL-H5-9 фиксирует эквивалентность
этой формы interleaved-режиму; меняется мгновенность реакции —
отдельная ревизия), проблема эскалируется владельцу. Не скрывать
(§6.6 задания PHASE 1). **[ЗАПРЕЩЕНО]** предлагать изменение принятого
поведения H5 как «автоматическое решение» проблемы — H5 не
модифицируется (§9 задания PHASE 1.1).

### 5.8. PHASE 1.2 переоценка TOBL-H5-1…9 против политики окна (§3.5 задания)

Обязательное разделение уровней знания:

**[ФАКТ] — proven upstream facts (не пересматриваются):**
run(batch) обрабатывает полный батч без callback/interleaving-хука
[ФАКТ event_loop.py:198-293]; deterministic_stream_merge — публичная
чистая функция, тот же алгоритм, что внутри run() [ФАКТ
event_loop.py:124-178/230-232]; exactly-one-outcome-per-event P-7;
отказ-ветки T-2/T-2.1; R-1 без-памяти-между-вызовами; H6
align/build_input позиционно-якорены [ФАКТ decision_input.py:142-181/260-290].

**Логические аргументы (следуют из [ФАКТ], но не тождественны
эмпирической проверке):** порядок dispatch при merge-вычисленном
singleton-порядке == порядку run(batch) (та же чистая функция);
эволюция H3 пер-событие, без батч-зависимого состояния между
событиями; агрегация EventLoopResult восстанавливает контрактные поля
(§5.3); политика окна ED-27 выражается в обеих модах (разрешение окна
до advance каждого события в merge-порядке).

**Гипотезы (НЕ доказаны):** полная эквивалентность singleton-run
vs run(batch) по ВСЕМ наблюдаемым исходам (TOBL-H5-1…9);
отсутствие скрытых семантических различий сверх честного списка D1-D5.

**Тесты всё ещё требуются:** весь перечень TOBL-H5-1…9 (группа
E-T11/E-T22/E-T23). Ни один не выполнен на базлайне — это
архитектурный план доказательства, НЕ доказательство.

Покрытие обязательных случаев задания (§3.5):

| Случай | Покрытие | Статус |
|---|---|---|
| batch failure (отказ внутри/после батча) | D2 → обязательство §5.6 п.3 (fail-closed останов) + TOBL-H5-1/5/7 | тест требуется |
| RESET-границы (event-triggered внутри батча/на границе) | TOBL-H5-6; R §5 | тест требуется |
| API-RESET | D3 → §5.6 п.4 (только границы батчей; mid-batch — fail-closed) + TOBL-H5-6 | тест требуется |
| несколько runtime-инстансов | TOBL-H5-1 (корпуса 1-3 экземпляров); E-T8; §6 | тест требуется |
| отказы доставки (T-2/T-2.1 ветки) | TOBL-H5-5 | тест требуется |
| точная агрегация исходов (EventLoopResult) | D4 → §5.3 аргумент агрегации + TOBL-H5-1 | тест требуется |
| политика окна ED-27 в обеих модах | TOBL-H5-9 (новый, PHASE 1.2) | тест требуется |

Отличие singleton-merge (сохранение порядка) НЕ считается
доказательством эквивалентности: merge покрывает ТОЛЬКО порядок
dispatch, тогда как TOBL-H5-1…9 требуют побитового равенства исходов
всех слоёв, отказ-веток, RESET-семантики и агрегатов. Доказательство
не выполнено ⇒ интеграционный путь singleton-run остаётся
**[БЛОКИРОВАНО]** до прохождения гейта (U-2/U-16/B-2; TOBL-H5-1…9);
изменение H5 запрещено (§9 задания PHASE 1.1).

## 6. Мульти-инстансное упорядочение (ARCH §12.3 доп. сценарии; E-T8)

* Порядок меж-поточного слияния M(h) интерливит экземпляры по
  event_time/instrument/run/epoch/seq [ФАКТ event_loop.py:100-121] —
  glue сохраняет ЕДИНЫЙ merged-порядок для dispatch И downstream.
* Fill-фаза события E касается ТОЛЬКО outstanding-ордеров
  `outcome.runtime_instance_id` (изоляция S-5 [ФАКТ]); ордера других
  экземпляров не затрагиваются.
* Реестры движка/журнал ключуются rid; `journal_for(rid)` —
  пер-экземплярная выборка [ED-13].
* RESET-протокол — пер-экземплярный: отменяются только ордера
  notice.runtime_instance_id; другие экземпляры продолжают (P-5/P-6
  изоляция [ФАКТ event_loop.py:51-56]).
* Приостановка одного экземпляра не останавливает другие (P-24
  [ФАКТ]).

### 6.2. Несколько событий/ордеров на одном событии (ПЕРЕ-ФОРМУЛИРОВАНО PHASE 1.3 — прежнее утверждение СНЯТО)

**Прежнее утверждение PHASE 1.1/1.2 («разные инструменты одного rid →
разные слоты → несколько outstanding-ордеров могут квалифицировать
ОДИН бар T; после каждого apply watermark якоря РАЗНЫЙ — конфликта
watermark нет») — НЕВЕРНО и снято настоящей корректировкой.**

1. Событие несёт РОВНО ОДИН instrument_id [ФАКТ events.py:197-199];
   BarEvidence несёт РОВНО один instrument_id [РАТИФИЦИРОВАНО ED-23 — PHASE 1.7; P
   §1.4.1] — один BAR_CLOSED является допустимым баром РОВНО для
   ордера СВОЕГО инструмента; квалифицировать ордер чужого
   инструмента он не может (квалификация «инструмент/прогон ордера» —
   P §2.2; INVALID_ANCHORS — P §1.4.2 п.2).
2. Watermark VPM не имеет измерения инструмента [ФАКТ manager.py:432-
   433/1709-1719] — окно ED-27 действует в скоупе rid: ордер,
   созданный раньше, разрешается (fill ИЛИ cancel) на первом же
   accepted-событии после S, КАКОВЫ БЫ НИ БЫЛ его инструмент (§1.4)
   ⇒ два outstanding-ордера (даже разных инструментов) одного rid НЕ
   сосуществуют ни в один момент (доказательство — §1.4);
   кардинальность — LIFECYCLE §5 п.6 (пере-формулирован: ≤1
   outstanding на rid) и ED-28 (**РАТИФИЦИРОВАН PHASE 1.7**:
   композиционный контракт действующий).
3. Мульти-слотовость VPM (slot-ключ включает instrument_id [ФАКТ
   manager.py:319-326]) НЕ является поддержкой мульти-инструментального
   исполнения: watermark — РОВНО ОДИН на rid (F-A1 §1.4); >1 открытых
   слотов режется position_view [ФАКТ manager.py:1745-1749].
   «Несколько слотов» ≠ «несколько watermark'ов».
4. Fill-фаза события E обрабатывает outstanding-ордера rid в порядке
   record_index — детерминировано; при ≤1 outstanding на rid порядок
   тривиален (единственный ордер).

## 7. Взаимодействие с приостановкой H.6 (P-24; ED-17 — РАТИФИЦИРОВАН PHASE 1.7, U-6)

[ФАКТ] DC-3: downstream НЕ выполняет НИКАКИХ действий по решениям
экземпляра до ResetNotice; изоляция — другие экземпляры продолжают.

**Ратифицированная политика (ED-17; U-6; PHASE 1.7):** приостановка
H6 запрещает НОВЫЕ решения и НОВЫЕ ордера, но УЖЕ СОЗДАННЫЕ ордера
ПРОДОЛЖАЮТ действовать; VPM advance по принятым событиям продолжается;
приостановку H6 НЕЛЬЗЯ путать с неактивным lifecycle H3.

* Новые ордера: невозможны (решения экземпляра не поступают — decide
  приостановлен; Reader не выдаёт DecisionEvent) — автоматически.
* Уже созданные outstanding-ордера приостановленного экземпляра:
  [РАТИФИЦИРОВАНО ED-17 — PHASE 1.7] филлы ПРОДОЛЖАЮТ применяться —
  ордер создан ДО
  приостановки; применение филла — действие по ОРДЕРУ (исполнение
  уже разрешённого обязательства), а не «действие по решению»;
  отмена уже созданного обязательства задним числом отсутствует в
  контрактах. Альтернатива «заморозить fill-фазу suspended-экземпляра»
  (ордера зависают до RESET; после RESET они старо-эпохальные →
  отменяются по RESET-протоколу) — СНЯТА ратификацией: действует
  продолжение филлов (заморозка превращала бы каждый suspend в
  отложенную массовую отмену без контрактного основания).
* advance приостановленного экземпляра: протокол PD-20 подтверждает
  события независимо от решений (advance — не решение [ФАКТ]); glue
  продолжает advance — иначе GAP. Fill-фаза/advance не нарушают
  DC-3 (не являются действиями по решениям).

## 8. Нарушения порядка и их защита (ARCH §12.3 доп. сценарии; E-T7)

| Нарушение | Детекция | Исход |
|---|---|---|
| advance(T) до fill-фазы (glue-дефект) | VPM guard 3: confirmed != S-якоря → PositionStateError PREFIX_NOT_CONFIRMED + protocol_violation [ФАКТ manager.py:645-679]; PHASE 1.2: гейт окна 2.0 предотвращает ДО fill_created (проверка confirmed == S-якорей публично) | переход НЕ применён; H.7.5: fill_created был → ордер заморожен FILLED + execution_blocked; владелец |
| apply(S) ПОСЛЕ advance(T) (то же, в другом порядке; PHASE 1.2: невозможно для PENDING-ордера штатно — окно разрешается до advance, INV-17a/17b; возникает только как дефект glue или аномалия recovery) | тот же guard 3; гейт окна 2.0 закрывает ордер ДО fill_created при сдвинутом watermark | то же |
| PENDING-ордер, переживший advance — ОКНО УЖЕ ЗАКРЫТО (нарушение INV-17b; PHASE 1.3 §3.1 шаг 2.0-б) | гейт окна следующего события: confirmed != S-якоря в момент разрешения ордера | execution_blocked + execution_protocol_violation (дефект glue; НЕ штатное истечение EXECUTION_WINDOW_EXPIRED; никакой тихой/ретроспективной отмены задним числом; никакого fill; ордер заморожен PENDING; доказательства сохранены); владелец |
| Повторный apply(S) (blind reapply) | state-registry guard 4b → PositionStateError [ФАКТ manager.py:691-707] | громкий отказ; НЕ считается идемпотентным успехом; fill_applied НЕ создаётся |
| Confirm без перехода | is_applied == False | ExecutionStateError + execution_blocked |
| Переход без fill_created (чужой apply в FILL-режиме) | confirm-протокол: order_for() не находит ордер; кросс-журнальный гейт (R §4) | execution_blocked; инцидент владельцу |

Превентивные требования к glue: порядок §3 обязателен; интеграционные
тесты E §9 (включая негативный E-T7) фиксируют поведение.

## 9. Интеграционные тестовые сценарии (план; детализация — ROADMAP §3)

| ID | Сценарий | Проверяет |
|---|---|---|
| E-T1 | Канонический FILL-конвейер: S (BAR_CLOSED i) → T (BAR_CLOSED i+1) | порядок шагов; watermark; EJ/PJ согласованы |
| E-T2 | ENTRY LONG/SHORT side-маппинг | ED-2 |
| E-T3 | EXIT полный remaining_qty | ED-9; PD-5 |
| E-T4 | fill-before-advance: сдвиг advance(T) на шаг раньше → PREFIX_NOT_CONFIRMED | §8; ARCH §12.3 доп. |
| E-T5 | **(переписан PHASE 1.3)** Негатив (мульти-инструментальность): (i) S_A → BAR_CLOSED_B (следующее accepted-событие — чужой инструмент) → order_cancelled(EXECUTION_WINDOW_EXPIRED) ДО advance(B); BAR_CLOSED_A далее НЕ заполняет старый ордер; (ii) попытка создания второго outstanding-ордера другого инструмента при живом PENDING rid → order_not_created(OUTSTANDING_ORDER_EXISTS); (iii) один BAR_CLOSED против ордеров двух инструментов одновременно — невозможно по построению | §1.4; §6.2; ED-28; ARCH §12.5 сц.2-5 |
| E-T6 | **(переписан PHASE 1.2)** Промежуточные события между S и T: (i) не-accepted исход между S и следующим accepted-событием — окно НЕ закрывается (нет advance); (ii) следующий accepted-событие — не-бар (SESSION_*/MARKET_DATA_UPDATE) → order_cancelled(EXECUTION_WINDOW_EXPIRED) ДО advance; (iii) следующий accepted-событие — BAR_CLOSED чужого инструмента → cancel ДО advance; (iv) sequence S→U1→U2→T (пример задания §3.2) НЕВАЛИДЕН по построению — apply(S) не выполняется ни в какой точке | гейт окна ED-27: cancel-before-advance; INV-17a/17b |
| E-T7 | Негатив: advance-до-филла; apply-после-advance | §8 |
| E-T8 | Мульти-инстанс: 2 rid, чередование M(h) | §6 |
| E-T9 | RESET при outstanding-ордере / при FILLED-не-apply | R §5-§7; сценарии 14-19 |
| E-T10 | Точки сбоя K0-K3/K2a + восстановление (L1 §10.2 R-документа; PHASE 1.3: +M3a2 окно append-before-state; PHASE 1.4: K2a — РОВНО последовательность §6.7 с реконструкцией vpm.recover() ДО ack) | R §2/§3.3/§6.7; ARCH §12.5 сц.8-10/18-24 |
| E-T11 | H5 singleton-run TOBL-гейты (жёсткий гейт; PHASE 1.2: +TOBL-H5-9 окно; **PHASE 1.7: разделение на Pre-implementation proof — §5.7.1 (без H7.5-движка/журнала: TOBL-H5-1…9 в пере-скоупленной редакции) — и Post-implementation integration proof — §5.7.2 (TOBL-PI-1…4 с фактическим EJ/PJ); ни один TOBL не PASSED без реального выполнения**; **PHASE 1.8: гейты явно разведены — TOBL-H5-1…9 = ROADMAP GATE-2 PRE (до реализации; провал блокирует СТАРТ FILL/integration-реализации); TOBL-PI-1…4 = ROADMAP GATE-9 POST (после реализации; обязательный гейт интеграционной приёмки; НЕ prerequisite старта реализации)** | §5.7-§5.8; ROADMAP §4 (GATE-2 PRE/GATE-9 POST) |
| E-T12 | Не-accepted бар → skip-политика (и альтернатива cancel) | ED-6 |
| E-T13 | Ценовые отказы → ORDER_CANCELLED, без fallback | ED-8; P §4 |
| E-T14 | Дубликат сигнала / конфликт | LIFECYCLE §3 |
| E-T15 | Приостановка: новые ордера невозможны; политика ED-17 (**PHASE 1.7: ратифицирована — филлы уже созданных ордеров продолжают; новых нет**) | §7 |
| E-T16 | execution_enabled=False: сквозной порядок | ED-18; сценарий 21 |
| E-T17 (PHASE 1.1) | Позиционный handoff: свежий/устаревший/отсутствующий/неоднозначный снимок; policy-сверка | ED-21; ARCH §4.7; сценарии 1-9 |
| E-T18 (PHASE 1.1) | Реконструкция входов: recovery_inputs полны/неполны/искажены; Option B-резолвер согласен/расходится/недоступен | ED-22; R §8; сценарии 10-13 |
| E-T19 (PHASE 1.1; дополнен PHASE 1.4) | Окно K2 + RESET: РОВНО три исхода (Outcome 1/2/3; Outcome 1 в E2 — ТОЛЬКО после реконструкции vpm.recover() §6.7); late-ack ветки §7.1/§7.2 | ED-25/ED-30; R §6-§7; сценарии 15-19; ARCH §12.5 сц.17-26 |
| E-T20 (PHASE 1.1) | BarEvidence: полный payload / голый anchor / чужой payload / пропущенный open / чужая эпоха | ED-23; P §1.4; сценарии 22-24 |
| E-T21 (PHASE 1.1; переименован PHASE 1.3) | **Восстановление при пересоздании движка с реинжекцией непустого EJ (тот же процесс; НЕ рестарт ОС-процесса — Correction D)**: recover + EXG + RESET-сверка §7.3 | R §7.3/§10; сценарий 18; ARCH §12.5 сц.14-16 |
| E-T22 (PHASE 1.1) | Частичная доставка батча и детерминированный replay (интерфейс TOBL-H5-7/8) | E §5.7 |
| E-T23 (PHASE 1.2) | Окно исполнения ED-27 сквозно: (a) S→T-соседние: fill+apply до advance(T); (b) S→тик→T: cancel(EXECUTION_WINDOW_EXPIRED) до advance(тика); (c) S→U1→U2→T: ордер отменён на U1, T ничего не заполняет; (d) watermark-трассировка §3.1.1 побитово в run(batch)-post-pass и interleaved (TOBL-H5-9); (e) негатив: PENDING-ордер, переживший advance → execution_blocked (НЕ cancel, НЕ fill); **PHASE 1.3:** (f) S_A → BAR_CLOSED_B → BAR_CLOSED_A: отмена ордера A на B; второй outstanding-ордер не создаётся; BAR_CLOSED_A не заполняет старый ордер; (g) скоуп окна per rid: ≤1 outstanding на rid в любой момент (ED-28-негативы) | §1.2-§1.4; §3.1.1; E §5.8; ARCH §12.4 сценарии 1-3/8; ARCH §12.5 сц.2-7 |
| E-T24 (PHASE 1.4) | K2a-реконструкция (ED-30; R §6.7): (a) E2 → РОВНО семи-шаговая последовательность → fill_applied после перепроверки; (b) отказ vpm.recover() (PositionStateError) → Outcome 3 для всего скоупа; (c) recovery_status != RECOVERED → Outcome 3; (d) реконструкция успешна, якоря не совпали → Outcome 3; (e) несколько FILLED-без-ack разных rid → РОВНО ОДИН глобальный проход → пер-ордерные исходы; (f) повторный проход → только по новым доказательствам/владельцу; (g) прерванный проход → E6 → Outcome 3; (h) оба recover() разных журналов: EJ-успех+VPM-отказ и наоборот → fail-closed разделение исходов | R §3.3/§6.7/§9 п.15; ARCH §12.5 сц.8/10/18-28; INV-21/22 |
| E-T25 (PHASE 1.4) | M6a-реконструкция (ED-29 дополнен; R §7.5): (a) ДО ратификации — Outcome 3 по умолчанию; (b) ПОСЛЕ ратификации (owner-approved) — РОВНО ОДИН vpm.recover() → перепроверка публичных признаков RESET → филлы по E1-E3/E6; (c) TOBL-R1(b): реконструированное состояние == побитово-ожидаемому post-reset на публичных API; второй on_reset — no-op+observation; никаких дубликатов synthetic decision-ключей **(PHASE 1.8: ED-29 ратифицирован PHASE 1.7 в редакции умолчания — в v1 действует ветвь (a) Outcome 3; ветвь (b) — отложенный путь, DEFERRED за пределы v1 — R §7.5; обороты «до/после ратификации» читаются как история PHASE 1.3-1.4)** | R §7.5/§6.2 E4; ARCH §12.5 сц.25-26 |
| E-T26 (PHASE 1.4) | Номенклатура/кардинальность восстановления (INV-22): все нормативные шаги/записи журналов квалифицируют recover(); per-order вызов vpm.recover() — негатив (запрещён); «профилактический» проход — негатив; completion-записи не трактуются как per-order статус | R §3.1 п.5/§3.3; ARCH §12.5 сц.22-23; INV-22 |
| E-T27 (PHASE 1.5) | Recovery API precision и границы recovery-сессии (ED-31 — РАТИФИЦИРОВАН PHASE 1.7; историческая метка «[ПРЕДЛОЖЕНИЕ]» superseded): (a) verify_continuity() вызывается БЕЗ аргументов и проверяет весь PJ — негатив: любая формулировка/реализация «проверки непрерывности выборки»; (b) отдельная запись — verify_record(record) [ФАКТ journal.py:161-172]; (c) PJ-выборка НЕ является самостоятельным объектом проверки непрерывности — нормативная последовательность R §6.7 шаг 2; (d) одна сессия с несколькими E2-ордерами разных rid → РОВНО ОДИН глобальный проход → перепроверка → EXG → исходы (R §3.3.1); (e) повтор в незавершённой сессии — негатив; новые доказательства E2 после завершённой сессии → отдельная сессия; (f) E1 при неудачном VPM-recovery: разрешена ТОЛЬКО при полном независимом PJ-доказательстве (verify_continuity() всего PJ + verify_record() + нет противоречий); дефект PJ → E6 → Outcome 3; (g) повторные position_recovery_completed НЕ per-order подтверждение | R §3.3.1/§6.4 п.г/§6.7 шаг 2/§9 п.15; ARCH §12.6 сц.29-39; INV-21/22 |
| E-T28 (PHASE 1.6) | Раздельная авторизация E2/E4 в recovery-сессии (ED-29 уточнён; ED-31(B) дополнен — РАТИФИЦИРОВАНЫ PHASE 1.7; историческая метка «[ПРЕДЛОЖЕНИЯ]» superseded): (a) ТОЛЬКО E4-детекция (без E2) → проход НЕ выполняется — негатив: любой запуск vpm.recover() по E4-только детекции (R §3.3.1 шаг 7; ED-29); (b) смешанная сессия: один E2-авторизованный глобальный проход физически replay-ит и E4-записи [ФАКТ manager.py:1315-1373] — НО негатив: трактовка технического replay как авторизации разрешения E4 (шаг 10); (c) негатив: fill_applied/fill_voided/завершённый RESET-исход для E4-ордера на основании recovery_status == RECOVERED (RECOVERED ≠ RECOVERY_CONSISTENCY_PASSED [ФАКТ manager.py:274-279]; EXG-гейт остаётся обязательным); (d) E2-исходы — ТОЛЬКО после индивидуальной полной перепроверки (§6.7 шаги 4-7); (e) E4-экземпляры доставку НЕ возобновляют (шаг 12; PHASE 1.8: оборот «до ратификации ED-29» — историческая формулировка PHASE 1.6, superseded: ED-29 ратифицирован PHASE 1.7 — исход для E4 от этого НЕ изменился); (f) повтор в незавершённой сессии/без новых E2-доказательств — негатив; E4-только новые доказательства НЕ авторизуют повторный проход | R §3.3.1 шаги 5-12/§3.3 п.3/п.5(iv)/§6.2 E4/§6.5/§7.5/§9 п.14; ARCH §12.7 сц.40-50; INV-21/22; ED-29/U-19 |
