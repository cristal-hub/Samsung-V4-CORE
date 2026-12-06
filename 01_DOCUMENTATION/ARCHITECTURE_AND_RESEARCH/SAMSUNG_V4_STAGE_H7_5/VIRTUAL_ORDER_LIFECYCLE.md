# SAMSUNG V4 — STAGE H.7.5 (PHASE 1.12: FINAL RATIFICATION STATUS SYNCHRONIZATION)
# VIRTUAL_ORDER_LIFECYCLE — ЗАКРЫТЫЙ КОНЕЧНЫЙ АВТОМАТ ОРДЕРА/ФИЛЛА

**Дата:** 2026-12-05 (пакет PHASE 1.7). ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `9d7bcaf5157138501e4fa41b1310ea340427e7fc` (main; родитель
`d7056498…` — интеграция PHASE 1.6; дед `d7056498…` → `9d7bcaf…` =
только 8 файлов пакета PHASE 1.6; все [ФАКТ] действительны без
переинспекции; ключевые [ФАКТ] пере-верифицированы на `9d7bcaf…`).
**Статус:** ED-3/ED-4/ED-5 — OWNER-RATIFIED (PHASE 1.7;
`OWNER_DECISION_MATRIX.md` §2; историческая формулировка
«[ПРЕДЛОЖЕНИЕ/PROPOSED ED-3/ED-4/ED-5] — ратификация в ТЗ реализации
H.7.5» superseded). Предложенный в задании v1-автомат принят за основу БЕЗ
добавления состояний: `PENDING → FILLED → APPLIED` или
`PENDING → CANCELLED`; переходов из FILLED/APPLIED/CANCELLED нет.
**PHASE 1.1:** (а) переход CREATED→VOIDED требует ВЕРИФИЦИРОВАННОЙ
неприменённости по протоколу трёх исходов (R §6; ED-25) — отсутствие
fill_applied НЕ основание для VOIDED (INV-15); (б) pre-flight §6
пополнен контрактом позиционного снимка (ED-21; ARCH §4.7) и
recovery_inputs (ED-22; R §8).
**PHASE 1.2 (CORRECTIONS A/C):** (а) PENDING пере-описан состоянием
окна исполнения ([ПРЕДЛОЖЕНИЕ ED-27]; EVENT_ORDERING §1.2-§1.3):
ордер разрешается РОВНО на следующем accepted-событии после
сигнала — fill ИЛИ cancel ДО advance этого события; ожидание более
позднего qualifying-бара [БЛОКИРОВАНО]; новая причина отмены
EXECUTION_WINDOW_EXPIRED (§4); (б) §1.3 согласован с пере-формулированным
R §5.3: VOIDED — только Outcome 2; (в) pre-flight §6 пополнен
проверкой окна (п.4).
**PHASE 1.3 (CORRECTIONS A/B/C):** (а) кардинальность усилена:
НЕ БОЛЕЕ ОДНОГО outstanding-ордера на rid (ЛЮБОГО инструмента) —
watermark VPM не имеет измерения инструмента [ФАКТ manager.py:432-
433/1709-1719], окно ED-27 действует в скоупе rid (E §1.4; ED-5
пере-формулирован; ED-28 — композиционный контракт [ВОПРОС ВЛАДЕЛЬЦУ]);
(б) ШТАТНОЕ истечение окна (EXECUTION_WINDOW_EXPIRED) строго
ограничено открытым окном: УЖЕ ЗАКРЫТОЕ окно (confirmed != S-якоря) —
НЕ отмена, а дефект протокола → execution_blocked (§4 примечание;
§6 п.4 пере-формулирован; E §3.1 шаг 2.0-б; INV-20); (в) доказательство
неприменённости для VOIDED усилено: реестры VPM И PositionJournal
(публичное чтение glue) СОВМЕСТНО — append-before-state окно VPM
(переход в PJ до мутации реестров [ФАКТ manager.py:995-1008/1058-
1068]) означает, что пустые реестры РОВНО НЕ доказывают
неприменение (R §6.2 — шести-состояный протокол доказательств;
INV-15 пере-формулирован).
**PHASE 1.4 (VPM RECOVERY CORRECTIONS):** переход FILLED→APPLIED в
состоянии E2 (переход только в PJ; реестры пусты — окно
append-before-state VPM) требует РОВНО семи-шаговой последовательности
K2a-реконструкции (R §6.7; ED-30; INV-21): verify PJ/identity →
публичный `vpm.recover()` (РОВНО ОДИН проход на recovery-сессию;
glue-шаг — движок его НЕ вызывает) → verify recovery_status ==
RECOVERED → verify is_applied/transition_for → verify якорей/
watermark'ов → ТОЛЬКО ТОГДА fill_applied; отказ → Outcome 3;
никакого ack по PJ-записи в одиночку. §2.2 дополнен.
**PHASE 1.5 (RECOVERY API PRECISION AND SESSION BOUNDARIES):** (а)
шаг 2 последовательности K2a — точный API PJ-верификации [ФАКТ
journal.py:161-195, пере-верифицировано на `102c9c39…`]:
`verify_continuity()` — БЕЗ аргументов, непрерывность record_index
ВСЕГО PositionJournal (проверка непрерывности выборки НЕ
поддерживается); `verify_record(record)` — валидация record_sha256
ОДНОЙ записи; нормативная последовательность шага 2 (R §6.7): выборка
через `all_records()`/`journal_for(rid)` → verify_continuity() всего
PJ → verify_record(record) найденных записей → количество кандидатов
+ полная identity-связка перехода с FILLED-ордером; (б) recovery-
сессия формально определена (R §3.3.1; ED-31 [ПРЕДЛОЖЕНИЕ]):
РОВНО ОДИН глобальный `vpm.recover()` на сессию; сессия — от
остановки новой доставки событий до завершения классификации всех
незавершённых FILLED-без-ack операций и EXG-гейта либо fail-closed
EXECUTION_BLOCKED; per-ордерный VPM-проход, «профилактический»
проход, автоматический повтор и новая сессия до завершения
предыдущей ЗАПРЕЩЕНЫ. Все ссылки [ФАКТ] — по базлайну `102c9c39…`.
**PHASE 1.6 (E2/E4 RECOVERY SESSION CONSISTENCY):** (а) триггер РОВНО
ОДНОГО глобального `vpm.recover()` recovery-сессии уточнён — РОВНО
детекция состояния E2; детекция ТОЛЬКО E4 проход НЕ авторизует
(E4 — Outcome 3 EXECUTION_BLOCKED по умолчанию, ED-29; R §3.3.1
шаги 6-7; R §6.2 строка E4; §7.5); (б) смешанная сессия E2+E4:
E2-запущенный глобальный проход технически replay-ит записи
E4-экземпляров БЕЗ авторизации разрешения E4; recovery_status ==
RECOVERED — статус replay-механики VPM, НЕ доказательство
согласованности КАЖДОГО runtime_instance_id [ФАКТ manager.py:274-279]
и НЕ основание исходов E4; ни один E4-ордер не получает
fill_applied/fill_voided/завершённый RESET-исход «потому что
RECOVERED» (§2.2 дополнен); (в) порядок recovery-сессии — РОВНО
ДВЕНАДЦАТЬ шагов (R §3.3.1, расширен из девяти PHASE 1.5). Все
ссылки [ФАКТ] — по базлайну `d7056498…`.
**Метки (легенда пакета — полная в ARCHITECTURE_H7_5.md):** [ФАКТ] ≡ [UPSTREAM FACT]; [ПРЕДЛОЖЕНИЕ] ≡ [PROPOSED]; [ВОПРОС ВЛАДЕЛЬЦУ] ≡ [OWNER DECISION REQUIRED]; [БЛОКИРОВАНО] ≡ [BLOCKED]; [ОТЛОЖЕНО] ≡ [DEFERRED].
**PHASE 1.7 (OWNER RATIFICATION & FINAL ARCHITECTURE CONSISTENCY):
ED-1…ED-31 ратифицированы владельцем (делегированное техническое
решение от 2026-12-05). Правки настоящего документа: (U-4/ED-6) —
skip-политика для не-accepted событий РАТИФИЦИРОВАНА; неиспользуемая
причина отмены ELIGIBLE_BAR_NOT_PROCESSED УДАЛЕНА из закрытого словаря
CANCELLATION_REASONS (§1.2/§4/ARCH §8.2) — после согласования она нигде
не нужна: словарь ещё не реализован, удаление до реализации N-20-
совместимо; (ED-3/ED-4/ED-5/ED-20/ED-21/ED-23/ED-25/ED-27/ED-28) —
ратифицированы (автомат/дедуп/кардинальность/pre-flight/handoff/окно/
«один instrument_id на rid»: >1 открытых слотов → fail-closed
POSITION_VIEW_AMBIGUOUS, произвольный слот НЕ выбирается, multi-slot
selector не входит в v1 — U-9 DEFERRED); (ED-29) — Outcome 3 —
ЕДИНСТВЕННОЕ поведение v1 для E4 (альтернативы re-delivery/reconstruction
[ОТЛОЖЕНО/DEFERRED] за пределы v1); (ED-30/ED-31) — ратифицированы;
кардинальность recovery-сессии — МАКСИМУМ ОДИН глобальный VPM-проход
(РОВНО ОДИН при ≥1 E2; НОЛЬ при отсутствии E2 независимо от E4).

**PHASE 1.12 (FINAL RATIFICATION STATUS SYNCHRONIZATION):**
исключительно документальная синхронизация статусов — устранены
сохранившиеся метки «[ПРЕДЛОЖЕНИЕ]/[ВОПРОС ВЛАДЕЛЬЦУ]» в действующих
нормативных разделах настоящего документа, противоречащие
ратификации ED-1…ED-31 владельцем (PHASE 1.7;
OWNER_DECISION_MATRIX.md §2). Новые технические решения НЕ
принимаются; семантика ED-1…ED-31 (автомат/дедуп/кардинальность/
pre-flight/окно/причины отмены) не меняется. Правки настоящего
документа: §Статус (ED-3/ED-4/ED-5 — OWNER-RATIFIED); §1.3 (ED-3 —
финальный выбор совершён владельцем); §4 (EXECUTION_WINDOW_EXPIRED —
ED-27); §7 (POSITION_VIEW_* — ED-21). Исторические блоки
PHASE 1.1–1.11 сохранены как история.

---

## 1. Автомат ордера

### 1.1. Состояния (словарь ORDER_STATE_VALUES; ARCHITECTURE §8.2)

| Состояние | Смысл | Терминальное? |
|---|---|---|
| PENDING | ордер создан; ОКНО ИСПОЛНЕНИЯ открыто (ED-27): ожидает РОВНО следующее accepted-событие потока rid — оно заполняет (если квалифицирует) или отменяет ордер ДО своего advance; PENDING не переживает ни одного подтверждённого accepted-события. Скоуп (PHASE 1.3): окно действует НА ВЕСЬ rid (watermark без измерения инструмента — E §1.4) ⇒ не более ОДНОГО PENDING-ордера на rid в любой момент | нет |
| FILLED | полный филл создан (fill_created в журнале); ожидает применения к VPM | нет (единственный исход — APPLIED) |
| APPLIED | филл применён к VPM; transition-якоря зафиксированы (fill_applied) | ДА |
| CANCELLED | ордер отменён до создания филла; причина — из CANCELLATION_REASONS | ДА |

### 1.2. Таблица переходов

| Из | В | Условие | Журнальная запись | Статус |
|---|---|---|---|---|
| PENDING | FILLED | наступило ОКНО исполнения (ED-27: следующее accepted-событие после S): событие квалифицирует; provider дал валидные доказательства цены; pre-flight пройден (ED-20) | `fill_created` | разрешён |
| PENDING | CANCELLED | причина из CANCELLATION_REASONS (RESET / EXECUTION_WINDOW_EXPIRED [РАТИФИЦИРОВАНО ED-27 — PHASE 1.7; ТОЛЬКО при ОТКРЫТОМ окне — см. примечание §4 PHASE 1.3] / PRICE_EVIDENCE_UNAVAILABLE / PRICE_EVIDENCE_INVALID; **PHASE 1.7 (U-4): причина ELIGIBLE_BAR_NOT_PROCESSED УДАЛЕНА из словаря — skip-политика ED-6 ратифицирована, причина не имеет триггера**); все cancel-ветки выполняются ДО advance window-события. **PHASE 1.3:** УЖЕ ЗАКРЫТОЕ окно (confirmed != S-якоря) НЕ даёт перехода в CANCELLED — см. строку ниже | `order_cancelled` | разрешён |
| PENDING | PENDING (заморожен; БЕЗ перехода в CANCELLED) | УЖЕ ЗАКРЫТОЕ окно обнаружено при разрешении ордера (confirmed_watermark(rid) != (S_O.epoch, S_O.state_version_after)): нарушение INV-17b — дефект протокола, НЕ штатное истечение; НЕТ fill, НЕТ ретроспективной отмены; append execution_blocked + execution_protocol_violation; исполнение экземпляра блокируется до разрешения владельца; ордер остаётся PENDING (доказательства сохранены) | `execution_blocked`; `execution_protocol_violation` | разрешён (fail-closed; E §3.1 шаг 2.0-б; E §8; ARCHITECTURE §12.5 сц.7; INV-20) |
| FILLED | APPLIED | vpm.apply() успешен (state-changing transition); якоря верифицированы | `fill_applied` | разрешён |
| FILLED | * | любой иной переход | — | ЗАПРЕЩЁН (см. §1.3 — особый случай fill_voided) |
| APPLIED | * | любой переход | — | ЗАПРЕЩЁН |
| CANCELLED | * | любой переход | — | ЗАПРЕЩЁН |
| PENDING | PENDING | повторное создание с РОВНО тем же контентом (тот же order_sha256) | НЕТ новой записи (идемпотентный no-op; ED-4) | идемпотентный повтор |
| PENDING | APPLIED / FILLED→CANCELLED / PENDING→APPLIED | — | — | ЗАПРЕЩЕНЫ (не существуют в автомате) |

### 1.3. Особый случай: FILLED-ордер, чей филл не применяется

Единственные сценарии, где филл создан, а применение невозможно:
(а) окно сбоя между шагами 1 и 2 протокола двух журналов
(`RECOVERY_AND_RESET_PROTOCOL.md` §2 K1) с последующим RESET; (б)
протокольное нарушение glue (ARCH §12.3 доп. сценарии; guard PREFIX_NOT_CONFIRMED
[ФАКТ manager.py]). Архитектурное решение (ED-11/ED-12 + PHASE 1.1
ED-25): автомат ордера НЕ расширяется — переход FILLED→CANCELLED НЕ
вводится; филл получает служебный терминальный статус VOIDED (запись
`fill_voided`) ТОЛЬКО ПОСЛЕ ВЕРИФИЦИРОВАННОЙ НЕПРИМЕНЁННОСТИ по
протоколу трёх исходов (R §6; **PHASE 1.3:** инспекция
is_applied()/transition_for() РОВНО НЕ достаточна — append-before-state
окно VPM: переход может быть в PJ при пустых реестрах [ФАКТ
manager.py:995-1008/1058-1068]; обязательна СОВМЕСТНАЯ инспекция
реестров И PositionJournal (публичное чтение glue) по шести-состояному
протоколу доказательств R §6.2; РОВНО три исхода; Outcome 3 →
execution_blocked БЕЗ вуалирования; никакой записи fill_voided поверх
существующего/неоднозначного PositionTransition), ордер ЗАМОРАЖИВАЕТСЯ
в FILLED
(структурно мёртв: применение блокировано реестром voided-филлов и,
после RESET, эпохальными проверками). Это честный fail-closed:
состояние «филл создан, но неприменим» невозможно замолчать — оно
зафиксировано записью `fill_voided`/`execution_blocked` и требует
вмешательства владельца. Альтернатива «добавить FILLED→CANCELLED» —
отклонена: она размывает семантику «fill создан = обязательство
применения» и противоречит предложенному владельцем автомату (§6.2
задания). Финальный выбор совершён владельцем — ED-3 РАТИФИЦИРОВАН (PHASE 1.7; исторический оборот «финальный выбор — владелец» superseded).

## 2. Автомат филла

### 2.1. Состояния (FILL_STATE_VALUES)

| Состояние | Смысл | Терминальное? |
|---|---|---|
| CREATED | fill_created; обязательство применения активно | нет |
| APPLIED | применение верифицировано; transition_binding заполнен | ДА |
| VOIDED | служебная отмена обязательства (окно сбоя + RESET; протокольная блокировка) | ДА |

Переходы: CREATED→APPLIED (верифицированное применение);
CREATED→VOIDED (только служебно и ТОЛЬКО после верифицированной
неприменённости — R §6 протокол трёх исходов: Outcome 2; Outcome 3 →
execution_blocked БЕЗ вуалирования). Из APPLIED/VOIDED переходов
нет. Существование fill в состоянии CREATED при живом ордере в
PENDING — невозможно (создание филла = переход ордера в FILLED,
атомарно в одной журнальной транзакции append-before-state).

### 2.2. РОВНО ОДНОКРАТНОЕ применение

* VPM-гарантия: повторный apply того же decision — PositionStateError
  (state-registry PD-17 [ФАКТ manager.py guard 4b]); повторный apply
  — НЕ «успешный идемпотентный replay» (§6.8 задания).
* H.7.5-гарантия: fill_applied append-ится ТОЛЬКО после верификации
  якорей через публичные `is_applied()`/`transition_for()`; повторный
  confirm того же fill_sha256 с РОВНО тем же transition_binding —
  идемпотентный no-op (возврат существующей записи; зеркала: OD-4
  dedup [ФАКТ H7.4 IDEMPOTENCY §1.1], PD-17 diag-dedup [ФАКТ]).
  **PHASE 1.4 (ED-30; R §6.7; INV-21):** в состоянии E2 (переход
  только в PJ; реестры пусты — окно append-before-state VPM
  [ФАКТ manager.py:995-1008/1058-1068]) верификация дополнена
  ОБЯЗАТЕЛЬНОЙ РЕКОНСТРУКЦИЕЙ операционного состояния VPM публичным
  `vpm.recover()` (РОВНО ОДИН проход на recovery-сессию; glue-шаг;
  R §3.3; **PHASE 1.5: формальные границы сессии — R §3.3.1**)
  ДО append fill_applied: **(PHASE 1.5 — точный API шага 2 [ФАКТ
  journal.py:161-195]):** PJ-верификация ДО реконструкции — выборка
  через `all_records()`/`journal_for(rid)` → `verify_continuity()`
  ВСЕГО журнала (без аргументов) → `verify_record(record)` найденных
  записей → количество кандидатов + identity-связка; после прохода — recovery_status ==
  RECOVERED, is_applied()==True, transition_for() identity-равен
  PJ-записи, applied_watermark согласован; отказ любого шага →
  Outcome 3 (никакого fill_applied/fill_voided/повторного apply).
  **PHASE 1.6:** fill_applied/fill_voided НИКОГДА не пишутся для
  E4-ордера на основании глобального прохода recovery-сессии
  (recovery_status == RECOVERED — статус replay-механики VPM, НЕ
  авторизация исхода; RECOVERED ≠ RECOVERY_CONSISTENCY_PASSED [ФАКТ
  manager.py:274-279]): E4-ордера остаются EXECUTION_BLOCKED —
  **PHASE 1.7: ED-29 ратифицирован в редакции умолчания — Outcome 3 —
  ЕДИНСТВЕННОЕ поведение v1 для E4; альтернативы re-delivery/reconstruction
  [ОТЛОЖЕНО/DEFERRED] за пределы v1; E2-запущенный глобальный проход смешанной
  сессии технически replay-ит E4-записи БЕЗ авторизации разрешения
  E4 (R §3.3.1 шаг 10; §6.2 строка E4; §4.1 per-rid EXG)**.
  Matching PJ-переход — необходимое, но НЕ достаточное условие ack.
* Согласование двух гарантий — протокол двух журналов
  (`RECOVERY_AND_RESET_PROTOCOL.md` §1/§4).

## 3. Дубликаты и конфликты (ED-4)

| Вход | Определение | Поведение | Запись |
|---|---|---|---|
| Идемпотентный повтор | запрос создания ордера с payload, канонический хеш которого == существующему order_sha256 (тот же decision, детерминированные поля совпали) | no-op: возврат существующего ордера; состояние/журнал не меняются | НЕТ (повтор НЕ журналируется; зеркала: OD-4 no-op дедуп, PD-17 diag-dedup [ФАКТ]) |
| Конфликт | ключ (rid, stream_epoch, decision_sha256) совпал, а order_sha256 РАЗЛИЧЕН (другой контент: side/quantity/якоря/конфиг) | ExecutionStateError (громко); второй ордер НЕ создаётся; состояние не меняется | `execution_protocol_violation` (payload: ключ, оба order_sha256, различающиеся поля) |
| Повтор fill-фазы события T | fill_created уже существует для order_sha256 | no-op (replay-безопасность; K1-resume) | НЕТ |
| Повтор confirm | fill_applied уже существует, transition_binding идентичен | no-op (возврат записи) | НЕТ |
| Конфликт confirm | fill_applied существует, но предложенный transition_binding РАЗЛИЧАЕТСЯ | ExecutionStateError; fail-closed;EXECUTION_BLOCKED для экземпляра | `execution_blocked` |

Ключ state-registry движка — (rid, stream_epoch, decision_sha256);
занимается ТОЛЬКО успешным созданием ордера (зеркало PD-17(г):
«ошибочная операция, не изменившая состояние, не занимает
state-slot» [ФАКТ]). Реестры движка (контент-дедуп, конфликты,
применённые решения) НИКОГДА не смешиваются и очищаются при RESET
только для сбрасываемого экземпляра (DC-2(а) [ФАКТ]); восстанавливаются
replay'ем (PD-13-зеркало).

## 4. Причины отмены (CANCELLATION_REASONS; закрытый словарь)

| Reason | Триггер | Кто инициирует | Записи | Ссылка |
|---|---|---|---|---|
| RESET | ResetNotice экземпляра (шаг 2 RESET-протокола — до vpm.on_reset) | движок (по notice) | order_cancelled + reset_cancelled (сводная) | R §5; [ФАКТ DC-8 RESET-правило] |
| EXECUTION_WINDOW_EXPIRED | **[РАТИФИЦИРОВАНО ED-27 — PHASE 1.7; скоуп сужен PHASE 1.3; историческая метка «[ПРЕДЛОЖЕНИЕ ED-27]» superseded]** следующее accepted-событие после S НЕ квалифицирует как допустимый бар ордера (не-бар / чужой инструмент / чужая эпоха) — отмена ДО advance этого события (INV-17a). **ТОЛЬКО при ОТКРЫТОМ окне** (confirmed_watermark(rid) == (S_O.epoch, S_O.state_version_after) РОВНО): УЖЕ ЗАКРЫТОЕ окно (confirmed != S-якоря) НЕ является этим (или любым другим) основанием отмены — это дефект протокола (нарушение INV-17b): НЕТ отмены, НЕТ fill → execution_blocked + execution_protocol_violation, ордер заморожен PENDING, владелец (E §3.1 шаг 2.0-б/§8; INV-20; ARCH §12.5 сц.6-7) | движок | order_cancelled (штатное истечение) / execution_blocked (закрытое окно) | E §1.3/§3.1; P §2.2/§4 |
| PRICE_EVIDENCE_UNAVAILABLE | provider не дал доказательств цены на допустимом баре (отказ/отсутствие) | движок | order_cancelled | P §5; §6.5 задания |
| PRICE_EVIDENCE_INVALID | доказательства не прошли pre-flight (структура/provenance/причинность/элигибильность) | движок | order_cancelled | P §4-§5 |

**PHASE 1.7 (U-4, ратифицировано): причина ELIGIBLE_BAR_NOT_PROCESSED
УДАЛЕНА из закрытого словаря CANCELLATION_REASONS.** Основание:
после ратификации skip-политики ED-6 не-accepted события пропускаются,
не потребляют окно и не отменяют ордер — причина не имеет ни одного
триггера ни в одном протоколе пакета (неиспользуемый элемент закрытого
словаря удалён ДО реализации — N-20-совместимо: словарь ещё не
реализован, никакая запись с этой причиной не существует и не может
существовать в v1).

Свободный текст в машиночитаемых полях запрещён (N-20 [ФАКТ]);
расширение словаря — только решение владельца.

Политика «skip vs cancel» для не-accepted событий допустимого бара:
**[РАТИФИЦИРОВАНО ED-6/U-4 — PHASE 1.7]** — не-accepted событие (H3_REJECTED /
NO_INSTANCE_FOR_KEY / NO_ACTIVE_TARGET / AMBIGUOUS_TARGET) НЕ
является допустимым баром (нет якоря состояния — цена невозможна),
НЕ двигает watermark VPM (нечего подтверждать — PD-20 [ФАКТ]) и
ПОЭТОМУ НЕ потребляет окно исполнения и НЕ триггерит отмену:
следующее accepted-событие разрешает ордер (fill при квалификации,
EXECUTION_WINDOW_EXPIRED-отмена при не-квалификации — ED-27).
Альтернатива «отмена при первом же не-accepted баре» — СНЯТА
ратификацией: skip — ЕДИНСТВЕННАЯ политика v1 (см. P §3.3).

## 5. Кардинальность v1 и её обоснование (ED-5)

Constraints (§6.3 задания):

1. **one decision → at most one VirtualOrder** — DC-8/S-2 [ФАКТ];
   state-registry по (rid, epoch, decision_sha256) делает второй
   ордер структурно невозможным (§3).
2. **one order → at most one complete VirtualFill** — автомат: из
   PENDING ровно один переход в FILLED; филл полный (quantity ==
   order.quantity); никаких частичных.
3. **no partial fills / no multiple fills / no replacement orders** —
   PD-5 [ФАКТ]: VPM v1 не имеет DECREASED/частичных ветвей; словарь
   UNSUPPORTED-причин PARTIAL_* уже существует в VPM [ФАКТ
   H7_3_1_OWNER_DECISIONS §PD-5]; филл, содержащий маркер частичности,
   невозможен по конструированию (quantity — единственное скалярное
   поле).
4. **no pyramiding** — PD-2 [ФАКТ]: ENTRY при открытой позиции —
   диагностический no-op; в FILL-режиме H.7.5 пре-чек
   `position_view(rid).status == OPEN` → ордер не создаётся
   (order_not_created, reason=POSITION_OPEN_ENTRY_IGNORED — зеркало
   PD-2 на слое исполнения).
5. **no partial position closing** — PD-5 [ФАКТ]: EXIT-quantity =
   ВЕСЬ remaining_qty публичного view.
6. **at most one OUTSTANDING (PENDING) order per rid (ЛЮБОГО инструмента) — пере-формулировано PHASE 1.3 (было: «per (rid, instrument_id)»)** —
   watermark VPM не имеет измерения инструмента [ФАКТ manager.py:432-
   433/1709-1719]; окно ED-27 действует в скоупе rid и потребляется
   ЛЮБЫМ следующим accepted-событием (E §1.4 — доказательство);
   решение, поступившее при outstanding-ордере rid, НЕ создаёт второй
   ордер — diagnostic `order_not_created`
   (reason=OUTSTANDING_ORDER_EXISTS). Формулировка «per (rid,
   instrument_id)» (PHASE 1.2) — ослабленное следствие, никогда не
   достигающее ограничения; слабейшая (действующая) форма — «per rid».

Обоснование необходимости (совместимость с VPM v1):

* VPM применяет переход РОВНО ОДИН раз на decision (PD-17 [ФАКТ]) и
  допускает только {OPENED, CLOSED, RESET_CLEARING} state-changing
  исходы [ФАКТ]; множественные/частичные филлы одного решения не
  имеют контракта применения — каждый «лишний» филл либо упал бы в
  state-registry guard (PositionStateError; ARCH §12.3 доп. сценарии), либо
  потребовал бы расширения словаря transition_kind, т.е. ИЗМЕНЕНИЯ
  принятых контрактов VPM — запрещено §4 задания.
* Пирамидинг/усреднение отсутствуют в PD-2; частичное закрытие —
  PD-5; замена ордеров не существует ни в одном принятом контракте
  (DC-8 не определяет replacement-семантику) — их введение было бы
  новым торговым поведением вне ratified-политик.
* Один outstanding-ордер на слот исключает двойное применение двух
  ожидающих филлов к одному слоту (первый → OPENED, второй →
  ENTRY_IGNORED/громкий отказ — расхождение режимов DIRECT/FILL и
  fail-closed блокировки; см. E §6.2).
* Расхождение режимов честно зафиксировано: в DIRECT-режиме
  ENTRY@OPEN/EXIT@FLAT диагностируются VPM (PositionJournal); в
  FILL-режиме те же ситуации диагностируются движком
  (ExecutionJournal, kind order_not_created) ДО создания doomed-
  ордера — VPM-диагностики этих видов в FILL-режиме недостижимы.
  Это документированное различие журналов, а не потеря информации
  (ARCHITECTURE §12 сценарии 3/4; OWNER_DECISION_MATRIX ED-5).

Slot-примечание (уточнено PHASE 1.3; PHASE 1.7 — ED-21/ED-28 ратифицированы, U-9 DEFERRED): DC-5 не несёт definition_sha256/
profile_hash [ФАКТ model.py:173-177] — точный 4-составной slot-ключ VPM
[ФАКТ manager.py:228-260; DC-5 field list] движку невидим. Для v1
эквивалент (rid) достаточен: при «≤1 outstanding на rid» и
композиционном контракте ED-28 (один инструмент на rid
**[РАТИФИЦИРОВАНО PHASE 1.7]**; мульти-инструментальный FILL в одном rid —
[ЗАПРЕЩЁН]) H.5 dispatch адресует РОВНО один активный слот на
rid [ФАКТ manager.py:1745-1748 «>1 открытых слотов — v1 view требует
селектор»; позиция FLAT/единственный OPEN]. **PHASE 1.7 (6.5): при
>1 открытых слотах движок НЕ выбирает произвольный слот — отказ
POSITION_VIEW_AMBIGUOUS → order_not_created/EXECUTION_BLOCKED до
вмешательства владельца; multi-slot selector НЕ реализуется в v1
(U-9 DEFERRED).** МУЛЬТИ-ИНСТРУМЕНТАЛЬНЫЙ
FILL в рамках одного rid — [ЗАПРЕЩЁН] при неизменяемом
watermark-контракте (watermark — один на rid; слоты ≠ watermark'ы —
E §1.4/§6.2); мульти-слотовость и мульти-инструментальность —
отдельные решения владельца (вне v1; OPEN-7; ED-28 ратифицирован —
композиция rid).

## 6. Pre-flight: условия перехода PENDING→FILLED (ED-20)

Все проверки ДО FILL_CREATED (нулевые эффекты при отказе — прецедент
guards 0-9 VPM [ФАКТ manager.py:568]):

1. Структурная валидация ордера/сигнала/вердикта (типы, hex64,
   закрытые словари) — fail-closed InputError.
2. Связка пары (signal↔verdict по всем общим полям) — зеркало guard 2
   [ФАКТ manager.py:627-659].
3. Отсутствие решения в state-registry применённых VPM:
   `is_applied(rid, decision_sha256) == False` (публично [ФАКТ]); True
   → конфликт/протокольное нарушение (не повторная подача успешного
   ордера).
4. Элигибильность события T: T — BAR_CLOSED [ФАКТ events.py:75-92],
   accepted-исход, та же эпоха, sequence_number строго после
   after_sequence_number binding'а; ордер PENDING; **ОКНО ИСПОЛНЕНИЯ
   открыто (PHASE 1.2, ED-27): confirmed_watermark(rid) ==
   (S.stream_epoch, S.state_version_after) РОВНО (публичный геттер
   через PositionStateSource; EVENT_ORDERING §3.1 шаг 2.0).
   PHASE 1.3 (пере-формулировано): ШТАТНОЕ истечение окна — cancel ДО
   advance (EXECUTION_WINDOW_EXPIRED — §4); УЖЕ ЗАКРЫТОЕ окно
   (confirmed != S-якоря) — НЕ cancel-ветка: нарушение INV-17b →
   fail-closed execution_blocked + execution_protocol_violation
   (никакого fill, никакой ретроспективной отмены; ордер заморожен
   PENDING; владелец — E §3.1 шаг 2.0-б/§8; INV-20)**.
5. Состояние слота — ТОЛЬКО через иммутабельный снимок из
   доверенного PositionStateSource (ED-21; ARCH §4.7 — механизм,
   связка, staleness-правило, закрытые причины
   POSITION_VIEW_*): ENTRY при OPEN → отказ
   (POSITION_OPEN_ENTRY_IGNORED); EXIT при FLAT → отказ
   (NO_OPEN_POSITION_EXIT); снимок фиксируется в payload (§7).
6. Количество: ENTRY — `policy.quantity_for()`; EXIT —
   `position_view(rid).remaining_qty` ИЗ ТОГО ЖЕ свежего снимка;
   сверка с `order.quantity` (расхождение = дефект сборки → отказ ДО
   филла; INV-9).
7. Цена: структурная валидация ExecutionPrice (контракт §2.2 [ФАКТ]),
   `provider_registered(price.source)` [ФАКТ policy.py:611-613],
   `price_basis == OWNER_EXPLICIT`, `price_source_policy == LATER_EVENT`,
   причинность по якорям ИСХОДНОГО сигнала S — публичная
   `validate_execution_price_causality()` (та же функция, что у VPM —
   согласование исходов pre-flight↔apply).
8. Отсутствие активной блокировки экземпляра (EXECUTION_BLOCKED).

Любой отказ → НЕТ филла, НЕТ мутаций, НЕТ state-slot; результат —
диагностический исход закрытого словаря. Последствия отказа цены —
отмена ордера (§4), отказов элигибильности — диагностика (ордер
остаётся PENDING при OUTSTANDING/POSITION_OPEN — семантика
«ордер не создан» относится к НОВОМУ решению, не к существующему).

Если после успешного pre-flight vpm.apply() тем не менее вернул
диагностику/исключение (единственные причины — дефект glue или
состояние, изменившееся между pre-flight и apply вопреки
сериализации) — это протокольное нарушение: `execution_blocked`
(fail-closed; автомат сохранён: ордер заморожен в FILLED — §1.3).

## 7. Журнальное отражение переходов (сводка)

| Переход/факт | kind (EJ) | Ключевые поля payload |
|---|---|---|
| Создание ордера | order_created | order_sha256, родословная, side, quantity, quantity_basis, bindings, execution_config_sha256 |
| Отказ создания (диагностика) | order_not_created | reason (EXECUTION_NOT_PERMITTED / OUTSTANDING_ORDER_EXISTS / POSITION_OPEN_ENTRY_IGNORED / NO_OPEN_POSITION_EXIT / QUANTITY_UNAVAILABLE / DIRECTION_UNAVAILABLE / PHASE 1.1: POSITION_VIEW_UNAVAILABLE / POSITION_VIEW_STALE / POSITION_VIEW_AMBIGUOUS / POSITION_VIEW_INVALID [РАТИФИЦИРОВАНО ED-21 — PHASE 1.7]), decision_sha256, signal_sha256, якоря |
| Создание филла (PENDING→FILLED) | fill_created | fill_sha256, order_sha256, quantity, ExecutionPrice.as_dict(), recovery_inputs {signal/verdict/execution_price as_dict — ED-22; R §8}, position_snapshot (ED-21) |
| Применение (FILLED→APPLIED) | fill_applied | fill_sha256, order_sha256, transition_binding (transition_sha256, position_id, transition_kind, decision_sha256, execution_price_sha256, applied_watermark) |
| Отмена ордера (PENDING→CANCELLED) | order_cancelled | order_sha256, cancellation_reason, triggering anchors |
| Сводка RESET-отмен | reset_cancelled | rid, stream_epoch_after, state_version_after, trigger, cancelled_orders[], voided_fills[], digest |
| Вуалирование филла | fill_voided | fill_sha256, order_sha256, reason, ДОКАЗАТЕЛЬСТВА верифицированной неприменённости (Outcome 2; PHASE 1.3: проверки is_applied/transition_for РОВНО НЕ достаточны — append-before-state окно VPM: переход может быть в PJ при пустых реестрах [ФАКТ manager.py:995-1008/1058-1068]; обязательна ДОПОЛНИТЕЛЬНАЯ PJ-инспекция glue (публичный vpm.journal): ни реестры, ни PJ НЕ содержат перехода — R §6.2 шести-состояный протокол; INV-15 пере-формулирован), reset-якоря; R §6.4), блокирующий контекст |
| Блокировка | execution_blocked | rid, причина (вкл. PHASE 1.3: закрытое окно PENDING-ордера — нарушение INV-17b, E §3.1 шаг 2.0-б; непоказуемое состояние append-before-state окна VPM — R §6.2/§6.5), якоря инцидента |
| Протокольное нарушение | execution_protocol_violation | reason=PROTOCOL_VIOLATION, operation, якоря |
| Дефект сборки одного элемента | execution_evaluation_error | detail (структурно), expected_kind, stage |

Каждая запись — собственный record_sha256 (композиция §8.1
ARCHITECTURE); append-before-state (INV-6); источник РОВНО
"EXECUTION" [ED-13].
