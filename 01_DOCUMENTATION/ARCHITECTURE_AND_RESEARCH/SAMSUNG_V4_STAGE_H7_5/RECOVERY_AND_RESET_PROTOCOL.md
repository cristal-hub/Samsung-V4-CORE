# SAMSUNG V4 — STAGE H.7.5 (PHASE 1.7: OWNER RATIFICATION & FINAL ARCHITECTURE CONSISTENCY)
# RECOVERY_AND_RESET_PROTOCOL — ПРОТОКОЛ ДВУХ ЖУРНАЛОВ, ТОЧКИ СБОЯ, RESET, РЕКОНСТРУКЦИЯ ВХОДОВ

**Дата:** 2026-12-05 (пакет PHASE 1.7). ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `9d7bcaf5157138501e4fa41b1310ea340427e7fc` (main; родитель
`d7056498…` — интеграция PHASE 1.6; дед `d7056498…` → `9d7bcaf…` =
только 8 файлов пакета PHASE 1.6 (семь документов +
SHA256_MANIFEST.txt); все [ФАКТ] действительны без переинспекции;
ключевые [ФАКТ] настоящего документа (manager.py/journal.py)
пере-верифицированы на `9d7bcaf…`). **PHASE 1.1:** добавлены
§6 (RESET и окно K2 — РОВНО три исхода; ED-25), §7 (RESET-согласование
при несимметричных сбоях и восстановлении при реинжекции непустого
журнала), §8 (восстановление исходных входных объектов apply(); ED-22).
Используются ТОЛЬКО публичные API VPM, включая `is_applied()` и
`transition_for()` [ФАКТ manager.py:1675-1695] и публичное чтение
`vpm.journal` [ФАКТ manager.py:266-268; journal.py:56-199]. Граница
честности: v1 H.7.5 — in-memory; durable restart/snapshot — H.7.6 (§10);
in-memory журнал НЕ переживает завершение процесса.
**Фундаментальный принцип PHASE 1.1 (INV-15):** отсутствие
`fill_applied` в ExecutionJournal НИКОГДА не доказывает, что VPM не
применил филл. [ПРЕДЛОЖЕНИЕ/PROPOSED — ратификация ED-22/ED-25 в ТЗ.]
**PHASE 1.2 (CORRECTION C — RESET/K2-согласованность, §5 задания):**
(а) §5.3 пере-формулирован: БЕЗУСЛОВНОЕ правило «FILLED old-epoch →
VOIDED» СНЯТО — все FILLED-без-ack ордера старой эпохи разрешаются
ИСКЛЮЧИТЕЛЬНО протоколом трёх исходов §6 (RESET не перезаписывает
историю применений VPM — INV-18); определены раздельные поведения
для всех пяти состояний (§5.3); (б) §2 расширена до полной матрицы
сбоев шести именованных точек мутации с колонками
доказательства/публичные API/разрешено/запрещено/исход (§2.1-§2.2);
(в) §3.2 уточнён условием открытого окна (ED-27); (г) §6.6 дополнен
явным инвариантом неизменности истории применений VPM.
**PHASE 1.3 (CORRECTION C — окно append-before-state VPM; CORRECTION D
— граница восстановления):** (а) [ФАКТ, пере-верифицировано]
`_apply_opened()`/`_apply_closed()` выполняют `_journal_transition()
(append PositionTransition в PJ) ДО мутаций state_registry/
transition_map/slot/applied [ФАКТ manager.py:995-1008/1058-1068]:
существует окно сбоя «PositionTransition appended → ephemeral-реестры
ещё НЕ обновлены», в котором is_applied()==False/transition_for()==None
при НАЛИЧИИ перехода в PJ. Прежнее правило §6.2 п.2 PHASE 1.2
(«реестры авторитетны: False/None ⟺ не применён» ДО VPM-reset)
НЕБЕЗОПАСНО и СНЯТО: Outcome 2 теперь требует ОДНОВРЕМЕННО пустых
реестров И отсутствия перехода в PJ (публичное чтение vpm.journal glue)
— §6.2 пере-формулирован в шести-состояный протокол доказательств;
матрица §2/§2.1 дополнена точкой M3a2 (append завершён → мутация
реестров не завершена); matching PositionTransition в PJ НИКОГДА не
трактуется как доказательство неприменения; fill_voided НИКОГДА не
пишется поверх существующего/неоднозначного PositionTransition;
VPM и приватные внутренности не модифицируются; (б) VPM RESET-путь
имеет АНАЛОГИЧНОЕ окно: append reset-наблюдения/RESET_CLEARING [ФАКТ
manager.py:1263-1284] ПРЕДШЕСТВУЕТ мутациям _apply_reset_state [ФАКТ
manager.py:1286-1309] — новый класс сбоя «reset-записи в PJ,
reset-состояние не завершено» (§2.1 M6a детализация; §7.4 — документировано
без изобретения гарантий VPM); (в) CORRECTION D: границы восстановления
разделены на три уровня — прерывание в том же процессе (объекты
журналов живы — в скоупе v1), пересоздание движка с реинжекцией
журнала (в скоупе v1 [ПРЕДЛОЖЕНИЕ]), рестарт ОС-процесса (in-memory
журналы ПОТЕРЯНЫ — восстановление в H7.5 v1 НЕВОЗМОЖНО, [ОТЛОЖЕНО/
DEFERRED] H7.6); misleading-формулировки «крэш/рестарт процесса»
заменены (§2, §6.1, §7.3; ARCHITECTURE §12.5 сц.13-16); (г)
закрытое окно PENDING-ордера (Correction B PHASE 1.3) НЕ является
штатной отменой — fail-closed execution_blocked (E §3.1 шаг 2.0-б;
§9 новый пункт).
**PHASE 1.4 (VPM RECOVERY RECONSTRUCTION AND ACKNOWLEDGEMENT ORDER):**
(а) **CORRECTION A — K2a обязан РЕКОНСТРУИРОВАТЬ операционное состояние
VPM ДО ack**: прежнее правило PHASE 1.3 (состояние E2: переход в PJ +
verify якорей → сразу append fill_applied) НЕПОЛНО — matching
PositionTransition в PJ доказывает ТОЛЬКО ЖУРНАЛИРОВАНИЕ перехода, но
НЕ завершение операционных мутаций VPM (state_registry/transition_map/
slot/applied [ФАКТ manager.py:995-1008/1058-1068]); ack fill_applied в
окне E2 без реконструкции оставил бы APPLIED-ордер при пустых реестрах
VPM (пред-чек is_applied CONTRADICTS ack; EXG-4 watermark-проверка
провалилась бы; guard-4-дедуп не сработал бы при повторной подаче
решения). Введена ОБЯЗАТЕЛЬНАЯ последовательность K2a (§6.7 — РОВНО
семь шагов: детекция E2 → верификация непрерывности/identity PJ →
публичный `vpm.recover()` → verify recovery_status == RECOVERED →
verify is_applied/transition_for → verify всех якорей и watermark'ов →
ТОЛЬКО ТОГДА fill_applied); отказ/недоступность/несогласованность
реконструкции → Outcome 3 EXECUTION_BLOCKED (никакого fill_applied,
никакого fill_voided, никакого второго apply, никакой приватной
мутации). Новый инвариант INV-21: matching PositionTransition в PJ
НИКОГДА не достаточен сам по себе для append H7.5 fill_applied, пока
операционное состояние VPM может быть незавершённым; итоговый протокол
требует ОБОИХ условий: (1) исторический переход существует и совпадает;
(2) операционное состояние VPM реконструировано и верифицировано.
[ФАКТ, пере-верифицировано]: публичный `recover()` VPM (PD-13)
детерминированно воспроизводит операционное состояние из СОБСТВЕННОГО
журнала — `_replay_transition` ре-верифицирует transition_sha256,
восстанавливает ОБА watermark'а и якорь НЕЗАВИСИМО из payload,
заполняет state_registry/transition_map (после чего is_applied()/
transition_for() ЭКСПОНИРУЮТ переход), реконструирует slot-состояния;
дефект журнала → UNRECOVERED fail-closed без частичного восстановления
[ФАКТ manager.py:1315-1373/1540-1669] — поэтому гарантия
реконструкции СУЩЕСТВУЕТ и является безопасным поддерживаемым путём
(квадрант BLOCKED для K2a НЕ требуется; сама последовательность —
[РАТИФИЦИРОВАНО ED-30 — PHASE 1.7]); (б) **CORRECTION B — скоуп и
кардинальность восстановления**: два РАЗНЫХ метода recover() —
`ExecutionEngine.recover()` (replay СОБСТВЕННОГО EJ; §3.1) и
`VirtualPositionManager.recover()` (replay СОБСТВЕННОГО PJ; glue-шаг)
— РАЗЛИЧАЮТСЯ в каждом нормативном шаге (не-квалифицированное
«recover()» запрещено); VPM-восстановление — ГЛОБАЛЬНЫЙ проход по
всему журналу (все rid/все переходы; без аргументов [ФАКТ
manager.py:1315-1373]), НЕ per-order-ремонт: ОДИН проход на
recovery-сессию, пер-ордерная работа — ПОСЛЕ прохода; успешный проход
→ RECOVERED + append position_recovery_completed per rid [ФАКТ];
повторные проходы state-идемпотентны, но append-НЕидемпотентны
(каждый успешный проход добавляет НОВЫЕ completion-записи; журнал
растёт) — протокол запрещает неконтролируемый recovery-цикл (максимум
ОДИН VPM-проход на сессию; повтор — только по новым доказательствам
и решению владельца); прерывание прохода: PositionStateError →
manager-wide UNRECOVERED [ФАКТ]; прерывание иным исключением →
публичные доказательства могут быть ПРОТИВОРЕЧИВЫ (частично
реконструированные `_instances` при прежнем recovery_status; честная
фиксация ограничения публичной наблюдаемости) → состояние E6 →
Outcome 3 (§3.3); (в) **CORRECTION C — M6a/RESET**: безопасный
умолчательный исход Outcome 3 СОХРАНЁН; [ФАКТ] анализ показал, что
`vpm.recover()` МОЖЕТ детерминированно реконструировать RESET-состояние
из `position_reset_observation` + опционального RESET_CLEARING +
фактического порядка журнала (`_replay_reset_observation` переключает
эпоху/якорь/reset_seen + reset_ephemeral; replay RESET_CLEARING
заново регистрирует synthetic decision-ключ; НИКАКИХ новых
reset-записей НЕ добавляется — повторной reset-последовательности не
возникает, в отличие от re-delivery) [ФАКТ manager.py:1522-1538/1590-
1591/1285-1309] — реконструкция vpm.recover()'ом задокументирована КАК
ПРЕДЛОЖЕНИЕ-альтернатива (ED-29 дополнен; TOBL-R1(b); ВОПРОС
ВЛАДЕЛЬЦУ), НЕ как замена умолчанию; (г) **CORRECTION D — шести-
состояная таблица §6.2 дополнена обязательными колонками** (что
доказывают свидетельства; требуется ли / разрешён ли VPM-проход
реконструкции; какие публичные API-свидетельства перепроверяются
после; что разрешено — fill_applied / fill_voided / НИ ОДНО).
**PHASE 1.5 (RECOVERY API PRECISION AND SESSION BOUNDARIES):**
(а) **CORRECTION A — точная семантика PositionJournal.verify_continuity()
и verify_record(record) [ФАКТ journal.py:161-195, пере-верифицировано
на `102c9c39…`]:** `verify_continuity()` вызывается БЕЗ аргументов и
проверяет непрерывность record_index ВСЕГО журнала (0..n-1); проверка
непрерывности ПРОИЗВОЛЬНОЙ ВЫБОРКИ НЕ поддерживается; `verify_record(record)`
проверяет record_sha256 ОДНОЙ отдельной записи. Все формулировки
«verify_continuity на/по выборке» в пакете ИСПРАВЛЕНЫ (§2 K2a;
§2.1 M3a2; §3.2 шаги 3-бис/4; §6.2; §6.7 шаг 2). Нормативная
последовательность PJ-инспекции (§6.7 шаг 2): (1) glue получает
публичную выборку через `all_records()` или `journal_for(rid)`
[ФАКТ journal.py:125-134]; (2) `verify_continuity()` ВСЕГО
PositionJournal; (3) `verify_record(record)` каждой найденной записи;
(4) проверка количества кандидатов и полной identity-связки перехода
с FILLED-ордером (EVENT_ORDERING §3.3); (5) любое расхождение →
Outcome 3 / EXECUTION_BLOCKED. Семь шагов K2a §6.7 СОХРАНЕНЫ —
уточнён ТОЛЬКО точный API шага 2; (б) **CORRECTION B — формальное
определение recovery-сессии (§3.3.1)**: границы сессии определены
однозначно (старт после остановки новой доставки событий; завершение
после классификации всех обнаруженных незавершённых FILLED-без-ack
операций и EXG-гейта либо перевода соответствующих экземпляров в
EXECUTION_BLOCKED); зафиксирован нормативный порядок из девяти шагов;
ЗАПРЕЩЕНЫ: per-ордерный VPM-recovery, «профилактический» проход без
E2/E4, автоматический повтор после неудачного прохода, новая сессия
до завершения/фолл-клоза предыдущей; повторный глобальный проход —
только по НОВЫМ доказательствам незавершённости после ЗАВЕРШЁННОЙ
сессии либо по явному решению владельца; (в) **CORRECTION C —
уточнение E1 при неудачном VPM-recovery (§6.4)**: E1 разрешена
ТОЛЬКО при полном НЕЗАВИСИМОМ доказательстве отсутствия перехода
(is_applied()==False; transition_for() is None; публичная PJ-инспекция
не находит перехода; verify_continuity() всего PJ успешен; все
необходимые verify_record() успешны; нет неоднозначных/противоречивых
записей); если отказ VPM-recovery связан с дефектом PJ, не
позволяющим выполнить эти проверки — классификация E1 ЗАПРЕЩЕНА
(состояние E6 → Outcome 3); неудача VPM-recovery НИКОГДА не
трактуется сама по себе как доказательство применения/неприменения
каждого FILLED-ордера (§6.4; ARCH §12.6 сц.34-35).
**PHASE 1.6 (E2/E4 RECOVERY SESSION CONSISTENCY):** устранено
противоречие PHASE 1.5 между общим порядком recovery-сессии и
специальной RESET-политикой ED-29 (§3.3.1 шаг 5 говорил «детекция
E2/E4 запускает РОВНО ОДИН глобальный проход», а §6.2 строка E4 —
«реконструкция по умолчанию НЕ выполняется; ED-29-альтернатива
требует ратификации»; эти правила не могли быть нормативными
ОДНОВРЕМЕННО). (а) **CORRECTION A — раздельная авторизация E2 и E4:**
глобальный VPM-проход `vpm.recover()` на recovery-сессии
авторизуется РОВНО детекцией состояния E2 (§3.3 п.3/п.5(iv); §3.3.1
шаги 6-7; §6.2 легенда колонки и строка E3: «детекция E2/E4»
исправлена на «детекция E2»); детекция ТОЛЬКО E4 проход НЕ запускает
— E4 остаётся Outcome 3 EXECUTION_BLOCKED по умолчанию (§6.2 строка
E4; §6.5; §7.4; §7.5), а реконструкция `vpm.recover()` для E4 —
ПРЕДЛОЖЕННАЯ альтернатива (ED-29 + TOBL-R1(b)), требующая ЯВНОЙ
ратификации владельцем и доказательств TOBL-R1; автоматической
реконструкции RESET НЕТ, автоматической повторной доставки
ResetNotice НЕТ, автоматических VOIDED/fill_applied/завершений RESET
при неоднозначности НЕТ. (б) **CORRECTION B — §3.3.1 пере-писан
однозначно (РОВНО ДВЕНАДЦАТЬ нормативных шагов вместо девяти;
содержание девяти шагов PHASE 1.5 сохранено как подмножество):**
шаги 5-7 разделяют E2 и E4 ЯВНО (шаг 5 — раздельная идентификация;
шаг 6 — проход ТОЛЬКО при обнаружении ХОТЯ БЫ ОДНОГО E2; шаг 7 —
при ОТСУТСТВИИ E2 проход НЕ выполняется ни при каких E4-детекциях);
шаг 10 фиксирует: E4 остаётся EXECUTION_BLOCKED по умолчанию
НЕЗАВИСИМО от того, что E2-запущенный глобальный проход физически
replay-ил записи E4-экземпляров. (в) **CORRECTION C — смешанная
сессия E2+E4:** VPM-проход глобален [ФАКТ manager.py:1315-1373] —
E2-запущенный проход ТЕХНИЧЕСКИ replay-ит и reset-записи
E4-экземпляров; этот технический replay НЕ является авторизацией
разрешения E4. Различаются РОВНО три уровня: (i) ГЛОБАЛЬНЫЙ
ТЕХНИЧЕСКИЙ replay — физическое выполнение одного прохода над всем
журналом; (ii) ПЕР-ЭКЗЕМПЛЯРНАЯ авторизация восстановления — право
экземпляра быть реконструированным протоколом (авторизуется
детекцией E2; для E4 — ТОЛЬКО ратифицированный ED-29); (iii)
ПЕР-ОРДЕРНАЯ авторизация исхода — право конкретного ордера на
fill_applied/fill_voided (ТОЛЬКО после его собственной полной
перепроверки §6.7/§6.4). recovery_status == RECOVERED — статус VPM,
НЕ гейт согласованности и НЕ доказательство согласованности КАЖДОГО
runtime_instance_id [ФАКТ manager.py:274-279 — docstring:
RECOVERY_CONSISTENCY_PASSED/UNPROVEN — внешняя резолюция гейта,
фиксируется glue на публичных API; payload completion-записи:
«RECOVERED != RECOVERY_CONSISTENCY_PASSED»]; ни один E4-ордер НЕ
получает fill_applied/fill_voided/завершённого RESET-исхода
«потому что проход вернул RECOVERED» (§3.3.1 шаг 10; §6.2 строка
E4; §6.5; §7.4; §9 п.14). (г) **CORRECTION D — кросс-документная
согласованность:** сверены все формулировки E2/E4/vpm.recover()/
recovery session/ED-29/TOBL-R1/RECOVERED/EXECUTION_BLOCKED в семи
документах пакета; сценарная матрица дополнена ARCH §12.7 (11
случаев, сц.40-50); OWNER: ED-29 уточнён (не одобрен по умолчанию;
не активируется E2-проходом), ED-31(B) дополнен (двенадцать шагов),
U-19/U-21 дополнены; новая сводка — OWNER §3.6. Все метки сохранены;
ни одно решение владельца не подаётся как одобренное; «сессия НЕ
преобразует E4 в разрешённое состояние молча» — нормативное
требование шага 10 §3.3.1.
**Метки (легенда пакета — полная в ARCHITECTURE_H7_5.md):** [ФАКТ] ≡ [UPSTREAM FACT]; [ПРЕДЛОЖЕНИЕ] ≡ [PROPOSED]; [ВОПРОС ВЛАДЕЛЬЦУ] ≡ [OWNER DECISION REQUIRED]; [БЛОКИРОВАНО] ≡ [BLOCKED]; [ОТЛОЖЕНО] ≡ [DEFERRED].
**PHASE 1.7 (OWNER RATIFICATION & FINAL ARCHITECTURE CONSISTENCY):
ратификация ED-1…ED-31 и финальная нормализация.** Все ED-1…ED-31
РАТИФИЦИРОВАНЫ владельцем по делегированному владельцем техническому
решению от 2026-12-05; исходные ID и трассируемость СОХРАНЕНЫ;
исторические описания PHASE 1.1–1.6 сохранены как история и там, где
они говорят «не ратифицировано/[ВОПРОС ВЛАДЕЛЬЦУ]/до ратификации»,
ЗАМЕНЕНЫ настоящей фазой (история не переписывается — действующая
норма задаётся PHASE 1.7-блоками и правками текста). Решения U-4…U-10:
U-4 — skip для не-accepted событий подтверждён; причина отмены
ELIGIBLE_BAR_NOT_PROCESSED УДАЛЕНА из CANCELLATION_REASONS (нигде не
нужна — неиспользуемый элемент закрытого словаря снят до реализации);
U-5 — НОЛЬ повторных вызовов provider; U-6 — уже созданные ордера
продолжают действовать при приостановке H6, новых ордеров нет; U-7 —
execution_enabled — обязательное поле immutable ExecutionConfig,
передаваемой composition root, умолчание False, никаких environment
variables/Telegram toggles/скрытого runtime-разрешения, смена config
identity при непустом EJ запрещена; U-8 — активация EXECUTION H7.4 —
отдельная будущая фаза; U-9 — multi-slot selector [ОТЛОЖЕНО/DEFERRED]
(>1 открытых слотов → fail-closed POSITION_VIEW_AMBIGUOUS, произвольный
слот НЕ выбирается); U-10 — wall-clock expiry/тайм-ауты pending-ордеров
[ОТЛОЖЕНО/DEFERRED] (никаких системных часов в ядре). Обязательные
архитектурные исправления PHASE 1.7: **(6.1 Recovery cardinality)** —
устранено противоречие PHASE 1.6 между определением recovery-сессии
(«единица кардинальности РОВНО ОДНОГО глобального vpm.recover()») и
шагами 6–7 §3.3.1 (проход запрещён при отсутствии E2): кардинальность
сессии — МАКСИМУМ ОДИН глобальный VPM-recover; РОВНО ОДИН проход,
ЕСЛИ обнаружен хотя бы один E2; РОВНО НОЛЬ проходов, если E2
отсутствует, НЕЗАВИСИМО от наличия E4; per-ордерный VPM recovery
ЗАПРЕЩЁН (§3.3 п.1; §3.3.1; INV-22); **(6.2 E2/E4 и кросс-журнальный
гейт)** — разведены три уровня (глобальная целостность EJ/PJ;
глобальный технический VPM replay; пер-экземплярное и пер-ордерное
разрешение исхода); §4 дополнен per-rid EXG-результатами и общим
результатом recovery-сессии (глобальная целостность обязательна для
ВСЕХ; независимые экземпляры возобновляют доставку только после
собственного полного EXG-подтверждения; глобальный RECOVERED НЕ
трактуется как доказательство согласованности всех rid); **(6.3
reset_state)** — параметр `reset_state` УДАЛЁН из API blueprint
`ExecutionEngine.recover()` (BOUNDARIES §3; ROADMAP §2.2) — параметр
не имел определённого источника/схемы/контракта; H7.5 recover()
восстанавливает РОВНО собственный EJ; VPM RESET сверяется только
через определённые публичные API и протоколы (§5–§7); внешний источник
состояния НЕ вводится; **(6.4 Import whitelist)** — `PositionTransition`
добавлен в разрешённые публичные типы `virtual_position/`
(BOUNDARIES §1.2/§2.1: ED-19 расширен; confirm_fill_applied принимает
этот тип; якоря проверяются EVENT_ORDERING §3.3; будущий AST-гейт —
в согласии); **(ED-29 — ратифицирован в редакции умолчания)** — для
E4 в v1 действует РОВНО Outcome 3 EXECUTION_BLOCKED: НИ re-delivery
ResetNotice, НИ реконструкция RESET через VPM recover НЕ разрешены;
ОБЕ альтернативы [ОТЛОЖЕНО/DEFERRED] за пределы v1 (§7.5 сохраняет
[ФАКТ]-анализ как документацию отложенных путей); E2-запущенный
gлобальный replay E4 НЕ разрешает; **(ED-24/U-14)** — ратифицирован
вариант EVENT_TIME_ABSENT_DECLARED: `price_time = None`,
`time_policy = EVENT_TIME_ABSENT_DECLARED`, `RuntimeEvent.event_time`
остаётся исходной меткой события и НЕ трактуется как время открытия/
закрытия бара или фактического исполнения; конструирование
отсутствующих меток ЗАПРЕЩЕНО; `price_time`/`time_policy` входят в
identity ExecutionPrice; `price_policy_version` фиксирует выбор
(детализация — EXECUTION_PRICE_POLICY §7). Ни одна реализация не
начинается настоящей фазой: это финальная архитектурная
нормализация перед аудитом владельца.

---

## 1. Протокол двух журналов (кросс-журнальное применение)

### 1.1. Канонические шаги (ED-10)

```
Шаг 1  EJ: append fill_created            (ордер PENDING→FILLED)
Шаг 2  glue: vpm.apply(S_rec, V_S, ExecutionPrice)
       PJ: VPM append-ит PositionTransition (свой журнал, свой хеш)
Шаг 3  EJ: append fill_applied            (ордер FILLED→APPLIED)
       — СТРОГО ПОСЛЕ верификации якорей через is_applied()/transition_for()
         (полный список якорей — EVENT_ORDERING §3.3)
```

* Единый писатель EJ — движок; единственный писатель PJ — VPM
  [ФАКТ PD-19]; H.7.5 НИКОГДА не пишет в PJ и не мутирует VPM вне
  штатного apply, выполняемого glue (§4 задания).
* Append-before-state на ОБЕИХ сторонах: EJ-запись до мутации
  реестров движка (INV-6); VPM append-before-state — принятый
  контракт [ФАКТ manager.py advance/apply docstrings].
  **PHASE 1.3 ( Correction C; [ФАКТ] пере-верифицировано):** у VPM
  append-before-state — НЕ АТОМАРНАЯ операция: `_apply_opened()/
  _apply_closed() append-ят PositionTransition в PJ РАНЬШЕ мутаций
  state_registry/transition_map/slot/applied [ФАКТ manager.py:995-
  1008/1058-1068] ⇒ существует меж-шаговое окно «переход в PJ уже
  есть — ephemeral-реестры ещё пусты» (§2 M3a2; §6.2 — состояние
  E2). Публичное API-поведение в этом окне: is_applied()==False,
  transition_for()==None, applied_watermark(rid) без изменений,
  confirmed_watermark(rid) без изменений (confirmed двигает ТОЛЬКО
  advance [ФАКТ]); НО `vpm.journal.all_records()/journal_for(rid)
  содержит переход [ФАКТ manager.py:266-268; journal.py:125-134].
  Совпадение с этим окном учитывается КАЖДЫМ протоколом доказательств
  настоящего документа.
  **PHASE 1.4 (Correction A; ED-30):** в окне E2 публичное
  свидетельство перехода в PJ — НЕЗАВЕРШЁННОЕ доказательство
  применения: append fill_applied РАЗРЕШЁН ТОЛЬКО ПОСЛЕ
  РЕКОНСТРУКЦИИ операционного состояния VPM публичным `vpm.recover()`
  И верификации результата через публичные API (§6.7 — РОВНО семь
  шагов). Номенклатура восстановления (Correction B): `recover()`
  БЕЗ квалификации в нормативных шагах ЗАПРЕЩЁН — РОВНО два
  различных метода: `ExecutionEngine.recover()` (§3.1 — replay
  СОБСТВЕННОГО EJ движка) и `VirtualPositionManager.recover()`
  (§3.3 — replay СОБСТВЕННОГО PJ VPM; выполняется GLUE как
  протокольный шаг; движок H7.5 его НЕ вызывает — BOUNDARIES §2.1).
* Слепой повторный apply ЗАПРЕЩЁН: повторный apply VPM —
  PositionStateError (state-registry) [ФАКТ manager.py guard 4b] —
  это НЕ успешный идемпотентный replay (§6.8 задания); идемпотентность
  достигается pre-checks (§3.2), а не повторами apply.

### 1.2. Свойства протокола

1. РОВНО ОДНОКРАТНОСТЬ: между fill_created и fill_applied существует
   максимум один успешный переход; состояние «fill_applied без
   перехода»/«переход без fill_created» — протокол-инцидент (§4).
2. Атомарность отсутствует BY DESIGN (два независимых append-only
   журнала): согласованность достигается точками сбоя §2 и
   завершением §3, а не транзакциями.
3. Идемпотентность каждого шага: fill_created — no-op при повторе
   (content-dedup); apply — выполняется один раз, pre-check
   is_applied(); fill_applied — no-op при повторе (same
   transition_binding), конфликт — fail-closed.

## 2. Матрица точек сбоя (прерывание между каждой парой шагов — уровень L1 §10.2; Correction D PHASE 1.3)

Обозначения: EJ = ExecutionJournal; PJ = PositionJournal; «переход» =
PositionTransition для decision_sha256 сигнала S.

| Точка | Момент сбоя | Состояние после сбоя | Детекция при recovery | Действие восстановления |
|---|---|---|---|---|
| K0 | после order_created, до fill-фазы | ордер PENDING; EJ: order_created; PJ: нет перехода | replay EJ: ордер PENDING; is_applied()==False | продолжение штатного протокола на допустимом баре (или отмена по RESET-протоколу) |
| K1 | после fill_created, до vpm.apply | ордер FILLED; EJ: fill_created; PJ: НЕТ перехода | replay EJ: FILLED без fill_applied; is_applied()==False | завершение: glue выполняет vpm.apply → confirm (шаги 2-3) |
| K2 | после перехода VPM, до fill_applied | ордер FILLED; EJ: fill_created; PJ: переход ЕСТЬ | replay EJ: FILLED без fill_applied; is_applied()==True; transition_for() возвращает переход | верификация якорей (EVENT_ORDERING §3.3) → append fill_applied (recovery-завершение; ордер FILLED→APPLIED). **PHASE 1.1:** если за окном K2 последовал RESET — решение ТОЛЬКО по протоколу трёх исходов §6 (отсутствие ack НЕ доказывает неприменение); после VPM-reset реестры очищены — доказательство ищется в PJ (§6.2 — состояния E2/E5) |
| K2a | **(PHASE 1.3; последовательность дополнена PHASE 1.4/ED-30) ВНУТРИ vpm.apply: PJ-append завершён, ephemeral-мутации реестров НЕ завершены | ордер FILLED; EJ: fill_created; PJ: переход ЕСТЬ; при этом is_applied()==False; transition_for()==None (окно append-before-state VPM [ФАКТ manager.py:995-1008/1058-1068]) | replay EJ: FILLED без fill_applied; реестры «пусты», НО публичное чтение vpm.journal glue находит переход | ПОСЛЕДОВАТЕЛЬНОСТЬ §6.7 (ED-30; шаг 2 уточнён PHASE 1.5 — точный API): детекция E2 → verify_continuity() ВСЕГО PositionJournal (без аргументов) + verify_record(record) найденных записей + verify identity-якорей перехода против родословной филла (EVENT_ORDERING §3.3) → glue выполняет публичный `vpm.recover()` (**PHASE 1.7 — кардинальность: МАКСИМУМ ОДИН проход на recovery-сессию; РОВНО ОДИН, если проход выполняется — триггер ≥1 E2; НОЛЬ проходов при отсутствии E2 — §3.3 п.1/§3.3.1**) → verify recovery_status == RECOVERED → verify is_applied()==True И transition_for() возвращает переход, identity-равный PJ-записи → verify всех якорей/watermark'ов (EVENT_ORDERING §3.3) → ТОЛЬКО ТОГДА append fill_applied (recovery; Outcome 1). Любой отказ шага → Outcome 3 (§9 п.15); НЕ повторный apply; НЕ VOIDED; никакой приватной мутации VPM |
| K3 | после fill_applied | ордер APPLIED; EJ: полная тройка; PJ: переход | replay: всё согласовано | НЕТ действий (K3 — чистое завершение) |
| KA | ВНУТРИ append (частичная/дефектная запись) | журнал дефектен | verify_continuity()/verify_record() при replay [ED-13; прецедент PositionJournal verify_continuity [ФАКТ journal.py:186]] | UNRECOVERED fail-closed (PD-13-зеркало); владелец |
| KB | сбой glue ПОСЛЕ apply-исключения (диагностика цены не должна существовать после pre-flight — §LIFECYCLE 6) | ордер FILLED; перехода нет; EJ: fill_created | apply-исключение = протокольное нарушение | execution_blocked; владелец (автомата ордера не нарушаем — §LIFECYCLE 1.3) |

Все точки K0-K3 — идемпотентно возобновляемые: повторная доставка
события T glue (или продолжение протокола) не создаёт дублей
(pre-checks §3.2). Кросс-журнальные RESET-точки — §5.4.

### 2.1. Полная матрица точек сбоя шести именованных мутаций (§5.4 задания PHASE 1.2)

Обязательные точки: до/после КАЖДОГО append/мутации из списка
{ORDER_CREATED; FILL_CREATED; VPM PositionTransition; FILL_APPLIED;
RESET_CANCELLED; VPM RESET}. Колонки: доказательства восстановления;
публичные API; разрешённое действие; ЗАПРЕЩЁННОЕ действие; исход
(recoverable / terminal / blocked). K-имена §2 соответствуют
«после»-вариантам точек.

| # | Точка сбоя | EJ после сбоя | VPM/PJ после сбоя | Доказательства восстановления | Публичные API | Разрешено | Запрещено | Исход |
|---|---|---|---|---|---|---|---|---|
| M1a | ДО append order_created | записи ордера нет; (upstream-журналы SignalJournal/RiskJournal могли уже содержать signal/verdict) | без изменений | EJ-записи ордера НЕТ ⇒ ордер не существовал | is_applied (False + отсутствие перехода в PJ — совместное доказательство §6.2, НЕ реестры в одиночку); journal_for | НЕТ действий: ордер не восстанавливается; решение остаётся неисполненным (audit-only) | реконструировать ордер из upstream-журналов (фантомный ордер; нарушение N-12-монополии события создания) | recoverable-no-op: продолжение потока; окно ещё не открывалось |
| M1b | ПОСЛЕ order_created (= K0) | order_created; ордер PENDING | без изменений | order_created payload (родословная, binding, конфиг) | replay EJ; confirmed/applied_watermark; is_applied | ExecutionEngine.recover() → ордер PENDING восстановлен; окно разрешается следующим accepted-событием (ED-27: fill или EXECUTION_WINDOW_EXPIRED-cancel) или RESET-отмена | применение филла без события-окна; fabricating fill | recoverable |
| M2a | ДО append fill_created | order_created; ордер PENDING | без изменений | ордер PENDING; is_applied==False | confirmed_watermark (проверка окна); is_applied | повтор fill-фазы при открытом окне на продолжении обработки T (идемпотентно, pre-checks §3.2) | заполнение по чужому бару; fallback цены | recoverable (при открытом окне); при закрытом окне — ED-27/§4 |
| M2b | ПОСЛЕ fill_created, ДО VPM-перехода (= K1) | fill_created (+recovery_inputs ED-22); ордер FILLED | перехода НЕТ — доказательство СОВМЕСТНОЕ: is_applied==False И PJ-инспекция glue не находит перехода (реестры в одиночку НЕ авторитетны — окно M3a2 §6.2) | fill_created payload; recovery_inputs | is_applied; transition_for; confirmed_watermark; vpm.journal (чтение glue) | завершение шагов 2-3 (apply из recovery_inputs → confirm) при ОТКРЫТОМ окне (§3.2); при закрытом окне/RESET — §5-§6 | повторный вызов provider (P §1.3); применение после сдвига watermark; слепой reapply | recoverable при открытом окне; иначе blocked/Outcome-протокол |
| M3a | ВНУТРИ VPM-перехода (apply упал до собственного append) | fill_created; ордер FILLED | перехода НЕТ (VPM append-before-state [ФАКТ]) | fill_created; is_applied==False | is_applied; transition_for | повторный штатный apply (идемпотентно по pre-check §3.2 п.2; guard-и VPM — бэкстоп [ФАКТ]) | интерпретация отказа apply как «применено» | recoverable |
| M3a2 | **(PHASE 1.3; последовательность дополнена PHASE 1.4/ED-30) apply упал ПОСЛЕ собственного PJ-append, ДО мутации ephemeral-реестров (окно append-before-state VPM [ФАКТ manager.py:995-1008/1058-1068]) | fill_created; ордер FILLED | ПЕРЕХОД ЕСТЬ в PJ; при этом is_applied()==False; transition_for()==None; applied/confirmed watermark без изменений [ФАКТ] | is_applied/transition_for НЕ доказывают НИ применение, НИ неприменение (состояние E2 §6.2); публичное чтение vpm.journal.all_records()/journal_for(rid) [ФАКТ manager.py:266-268; journal.py:125-134] находит переход; verify_continuity() ВСЕГО журнала (без аргументов; выборка НЕ является объектом проверки непрерывности) + verify_record(record) найденных записей [ФАКТ journal.py:161-195; PHASE 1.5]; верификация identity-якорей перехода против родословной филла (EVENT_ORDERING §3.3) | is_applied; transition_for; vpm.journal (чтение glue); confirmed/applied_watermark; recovery_status (после прохода) | ПОСЛЕДОВАТЕЛЬНОСТЬ §6.7 (ED-30): glue выполняет публичный `vpm.recover()` (**PHASE 1.7: МАКСИМУМ ОДИН проход на recovery-сессию; РОВНО ОДИН, если проход выполняется — триггер ≥1 E2 — §3.3 п.1**) → verify recovery_status == RECOVERED + is_applied()/transition_for() ЭКСПОНИРУЮТ переход [ФАКТ manager.py:1315-1373/1540-1669/1581-1583] → verify ВСЕХ якорей/watermark'ов (EVENT_ORDERING §3.3) → append fill_applied (recovery; ордер FILLED→APPLIED). РЕЕСТРЫ НЕ «дочищаются» glue — реконструкция ТОЛЬКО публичным recover()'ом VPM; отказ реконструкции → Outcome 3 (§9 п.15) | **трактовка пустых реестров как доказательства неприменения (INV-15/§6.2)**; **append fill_applied ТОЛЬКО по PJ-записи без реконструкции операционного состояния VPM (INV-21; PHASE 1.4)**; fill_voided поверх существующего перехода; повторный apply; запись в VPM движком (recover() — только glue) | recoverable (Outcome 1) при успешной реконструкции; иначе blocked (§9 п.15) |
| M3b | ПОСЛЕ VPM PositionTransition, ДО fill_applied (= K2 — критическое окно) | fill_created; fill_applied ОТСУТСТВУЕТ | переход ЕСТЬ (в реестрах ИЛИ ТОЛЬКО в PJ — окно M3a2/K2a) | РЕЕСТРЫ ИЛИ PJ: transition_for(rid, decision_sha256); если is_applied==False — ОБЯЗАТЕЛЬНАЯ PJ-инспекция glue (§6.2 — состояние E2) И ПОЛНАЯ последовательность §6.7 (ED-30): реконструкция `vpm.recover()` ДО fill_applied | is_applied; transition_for; публичное чтение vpm.journal glue (ВСЕГДА, не только после VPM-reset); recovery_status | Outcome 1 §6.3: E3 (реестры полны) — verify ВСЕХ якорей → append fill_applied; E2 (реестры пусты) — РОВНО последовательность §6.7 (ED-30) → append fill_applied | **отсутствие fill_applied как доказательство неприменения (INV-15)**; **пустые реестры как доказательство неприменения (PHASE 1.3 — окно M3a2)**; **ack по PJ-записи без реконструкции операционного состояния (INV-21; PHASE 1.4)**; авто-VOID; повторный apply | recoverable (Outcome 1); после RESET — ТОЛЬКО §6 |
| M4a | ДО append fill_applied | fill_created; ack нет | переход ЕСТЬ | то же M3b | то же M3b | то же M3b (Outcome 1) | то же M3b | recoverable |
| M4b | ПОСЛЕ fill_applied (= K3) | полная тройка fill_created/apply + ack; ордер APPLIED | переход ЕСТЬ | согласовано | verify-чтения | НЕТ действий (чистое завершение) | любая ретро-обработка APPLIED | terminal-complete |
| M5a | ДО append reset_cancelled (шаги 2-3 RESET не записаны; vpm.on_reset не выполнен) | old-epoch ордера без reset-записей | сброса нет; реестры авторитетны | признаки: reset_version_anchor прежний; confirmed != "OPEN" новой эпохи | reset_version_anchor; confirmed_watermark; epoch_floor | штатное начало RESET-протокола §5.1 (шаги 2-3 с Outcome-инспекцией §6) | vpm.on_reset ДО отмен/инспекции (нарушение порядка шагов) | recoverable |
| M5b | ПОСЛЕ append reset_cancelled, ДО vpm.on_reset (= RK1) | reset_cancelled; отмены/Outcome-записи зафиксированы | сброса нет | EJ reset-записи + признаки VPM «сброс не выполнен» | те же | повторная доставка ResetNotice → vpm.on_reset (первый полный сброс); §7.2 | дублирование EJ-шагов 2-3 | recoverable (§7.2) |
| M5c | ПОСЛЕ vpm.on_reset, ДО reset-записей EJ (= RK1b / §7.1) | old-epoch ордера БЕЗ reset-записей | VPM в новой эпохе (anchor == notice.state_version_after; epoch_floor продвинут) | публичные признаки VPM-сброса при отсутствии EJ reset_cancelled | reset_version_anchor; confirmed_watermark; epoch_floor; vpm.journal (PJ-инспекция glue) | late-ack §7.1: ретро-шаги 2-3 + Outcome-инспекция (реестры пусты ⇒ PJ) + append reset_cancelled(late) | дублирование vpm.on_reset; реконструкция по памяти (мимо журналов) | recoverable по §7.1; расхождение — blocked |
| M6a | ВНУТРИ vpm.on_reset (до/после внутреннего append RESET_CLEARING); **PHASE 1.3 — детализация окна append-before-state RESET-пути: append reset-наблюдения [ФАКТ manager.py:1264-1278] и RESET_CLEARING [ФАКТ :1281-1284] ПРЕДШЕСТВУЮТ мутациям _apply_reset_state [ФАКТ :1286-1309]; сбой между append и мутацией = «reset-записи в PJ, reset-состояние НЕ завершено» (публичные признаки: reset-записи в PJ для (rid, epoch_after) при reset_version_anchor(rid) прежнем/confirmed != "OPEN") | по позиции: M5a/M5b-подобные + PJ reset-записи | VPM-состояние либо старое (мутация не завершена), либо новая эпоха; частичность исключена ТОЛЬКО внутри мутационного блока, НЕ между append и мутацией | комбинация признаков M5a/M5b + PJ reset-записи; ветка §7.4 (строка «PJ reset-записи есть — reset-состояние не завершено») | те же | ПО УМОЛЧАНИЮ: Outcome 3 EXECUTION_BLOCKED (согласованность непоказуема публично; никакой гарантии завершаемости VPM не изобретается; повторная доставка notice в этом окне создала бы ВТОРУЮ полную reset-последовательность журнала с дублирующим synthetic decision-ключом — replay-совместимость на принятом базлайне НЕ доказана); опциональный детерминированный путь повторной доставки — отдельное решение владельца (ED-29) с доказательственным обязательством TOBL-R1 | «дочистка» VPM напрямую (H.7.5 не пишет VPM); молчаливое доп применение/отмена; append fill_applied по PJ-записи филла без реконструкции операционного состояния VPM (INV-21) | **PHASE 1.7: Outcome 3 — ЕДИНСТВЕННОЕ поведение v1 (ED-29 ратифицирован в редакции умолчания); альтернативы (i) re-delivery и (ii) reconstruction публичным `vpm.recover()` — [ОТЛОЖЕНО/DEFERRED] за пределы v1 (§7.5)** |
| M6b | ПОСЛЕ VPM RESET, ДО verify_reset_consistency (= RK2) | reset-записи (если шаги 2-3 успели) | новая эпоха | — | verify-чтения (шаг 5) | перезапуск verify (идемпотентные публичные чтения) | мутации | recoverable |
| KA | дефект записи ЛЮБОГО EJ-append (частичная/дефектная запись) | журнал дефектен | — | verify_record/verify_continuity/rebuild_payload [ED-13] | verify-функции EJ | НЕТ: UNRECOVERED fail-closed (PD-13-зеркало); владелец | молчаливая починка журнала; пропуск дефектной записи | blocked-terminal (владелец) |
| KB | отказ glue ПОСЛЕ apply-исключения (диагностика цены не существует после pre-flight) | fill_created | перехода нет | apply-исключение = протокольное нарушение | is_applied (False) | execution_blocked; владелец (автомат ордера не нарушается — LIFECYCLE §1.3) | повтор apply без разбора; тихое продолжение | blocked |

Правила чтения матрицы: (i) во ВСЕХ строках отсутствие `fill_applied`
НЕ является доказательством неприменения (INV-15) — доказательство
только VPM/PJ через публичные API, ПРИЧЁМ (PHASE 1.3) реестры
(is_applied/transition_for) И PositionJournal проверяются СОВМЕСТНО:
пустые реестры при наличии перехода в PJ — нормальное состояние окна
append-before-state VPM (M3a2/K2a), НЕ доказательство неприменения;
(ii) append-before-state (INV-6/EJ; [ФАКТ] VPM manager.py:995-1008/
1058-1068 и RESET-путь :1263-1309) исключает «мутация без записи»
внутри одного слоя, НО НЕ исключает «запись без (ещё) мутации» —
несимметрия возможна как МЕЖДУ слоями (EJ↔VPM), ВНУТРИ VPM (PJ↔
реестры — M3a2; PJ↔reset-состояние — M6a), так и при сбое glue-порядка;
(iii) любая ветка, чья согласованность непоказуема, — Outcome 3/
EXECUTION_BLOCKED (§9), разблокировка — только владелец.

## 3. Recovery движка (replay собственного журнала)

### 3.1. Модель (PD-13-зеркало [ФАКТ])

1. Движок стартует в статусе UNRECOVERED: все протокольные операции
   → ExecutionStateError (fail-closed; «притворяться, что состояние
   сохранилось» структурно невозможно — нет snapshot-механизма).
2. `ExecutionEngine.recover()` = детерминированный replay ТОЛЬКО
   СОБСТВЕННОГО ExecutionJournal (восстановление из чужих данных
   запрещено; прецедент AL-2 [ФАКТ audit_ledger/journal.py:77-86]):
   * валидация каждой записи (verify_record; порядок record_index;
     непрерывность);
   * восстановление реестров: ордера/филлы и их состояния,
     content-dedup, конфликт-реестр, state-registry применённых
     решений, voided-филлы, блокировки;
   * пер-записная сверка с PJ НЕ входит в собственный replay —
     выполняется кросс-журнальным гейтом (§4).
   **PHASE 1.4 (Correction B):** квалификация обязательна — этот
   пункт описывает РОВНО `ExecutionEngine.recover()`; VPM-восстановление
   (`VirtualPositionManager.recover()`) — РАЗНЫЙ метод с другим
   журналом и другой ролью (§3.3); не-квалифицированное «recover()»
   в нормативных шагах запрещено.
3. Успех → append `recovery_ack` {recovered_record_count,
   journal_digest, execution_config_sha256} → статус RECOVERED
   (RECOVERED_EMPTY для пустого журнала; None-реестр не создаётся —
   прецедент H7.3.1 корректировки №3 [ФАКТ manager.py docstring]).
4. Расхождение конфигурации (execution_config_sha256 реинжектированного
   журнала != текущей конфигурации) → UNRECOVERED fail-closed
   (чужой прогон не «продолжается»; прецедент AL-1 recovery-правила
   [ФАКТ DATA_CONTRACTS_H7_4 §3(в)]).
5. **(PHASE 1.4, Correction B) Номенклатура восстановления (норма
   пакета):** РОВНО два различных метода с РАЗНЫМИ журналами,
   владельцами и ролями:
   * `ExecutionEngine.recover()` — replay СОБСТВЕННОГО ExecutionJournal
     движка; внутренний метод движка; восстанавливает РЕЕСТРЫ
     ОРДЕРОВ/ФИЛЛОВ; recovery_ack в EJ;
   * `VirtualPositionManager.recover()` — replay СОБСТВЕННОГО
     PositionJournal VPM [ФАКТ manager.py:1315-1373]; выполняется
     GLUE как ЯВНЫЙ протокольный шаг recovery-сессии (движок H7.5
     его НЕ вызывает — BOUNDARIES §2.1); восстанавливает
     ОПЕРАЦИОННОЕ СОСТОЯНИЕ VPM (реестры/slot'ы/watermark'ы);
     completion-записи position_recovery_completed в PJ;
   не-квалифицированное «recover()» в нормативных шагах любого
   документа пакета запрещено.

### 3.2. Идемпотентные pre-checks завершения протокола (алгоритм; пере-формулировано PHASE 1.3 — шести-состояное доказательство; дополнено PHASE 1.4 — реконструкция VPM)

Для каждого FILLED-без-fill_applied ордера после ExecutionEngine.recover()
(PHASE 1.3: доказательство применяется СОВМЕСТНОЕ — реестры И
PositionJournal, §6.2; реестры в одиночку НЕ авторитетны из-за окна
append-before-state VPM M3a2; PHASE 1.4: для состояния E2 ack
требует РЕКОНСТРУКЦИИ операционного состояния VPM — шаг 3-бис ниже):

```
1. registry_shows = is_applied(rid, decision_sha256)
   pj_transition  = PJ-инспекция glue: публичное чтение
                    vpm.journal.all_records()/journal_for(rid) [ФАКТ
                    manager.py:266-268; journal.py:125-134] — поиск
                    PositionTransition(kind=transition) для
                    decision_sha256
2. if NOT registry_shows AND pj_transition is None:
       # K1: доказана НЕПРИМЕНЁННОСТЬ (реестры пусты И перехода в PJ
       # нет — состояние E1 §6.2); обязательство живо; glue завершает
       # шаги 2-3
       ПРЕДПОСЫЛКА (PHASE 1.2, ED-27): ОКНО ИСПОЛНЕНИЯ открыто —
       confirmed_watermark(rid) == (S.epoch, S.state_version_after)
       РОВНО (публичная проверка; advance(T) не выполнялся — иначе
       guard 3 отвергнет apply). Цена — ИСКЛЮЧИТЕЛЬНО из
       recovery_inputs fill_created (ED-22; повторный вызов provider
       ЗАПРЕЩЕН — P §1.3).
       при доставке/продолжении события T' eligible-класса при
       открытом окне — штатный протокол;
       если окно закрылось без применения (advance(T) уже выполнен
       или эпоха сменилась) и затем был RESET — §5/§6 (отмена/
       вуалирование ТОЛЬКО по трём исходам); если окно закрылось
       без RESET — кросс-журнальный гейт решает (§4: продолжение
       невозможно без повторной доставки события — правило ниже)
3. if registry_shows OR pj_transition is not None:
       # K2/K2a: применение ЕСТЬ (в реестрах ИЛИ только в PJ — окно
       # append-before-state M3a2; состояние E2/E3 §6.2)
       3-а. E3 (реестры полны: is_applied==True И transition_for
            возвращает переход): verify якорей найденного перехода
            (EVENT_ORDERING §3.3); совпали → append fill_applied
            (FILLED→APPLIED); НЕ повторный apply; НЕ VOIDED.
       3-бис. E2 (реестры пусты, переход ТОЛЬКО в PJ): РОВНО
            последовательность §6.7 (ED-30; PHASE 1.4; шаг 2 —
            точный API PHASE 1.5): verify_continuity() ВСЕГО PJ
            (без аргументов) + verify_record(record) найденных
            записей + identity → glue выполняет
            публичный vpm.recover() (PHASE 1.7: МАКСИМУМ ОДИН
            проход на recovery-сессию; РОВНО ОДИН, если проход
            выполняется — триггер ≥1 E2; НОЛЬ проходов при
            отсутствии E2 — §3.3 п.1/§3.3.1) → verify recovery_status ==
            RECOVERED → verify is_applied()/transition_for()
            ЭКСПОНИРУЮТ переход → verify ВСЕХ якорей/watermark'ов →
            ТОЛЬКО ТОГДА append fill_applied. Любой отказ шага →
            Outcome 3 (§9 п.15); НИКАКОГО ack по PJ-записи в одиночку
            (INV-21); НЕ повторный apply; НЕ VOIDED.
       3-в. якоря НЕ совпали (в любой ветке) → Outcome 3:
            execution_blocked (§4/§6.5)
4. согласованность непоказуема (PJ недоступен / verify_continuity()
   ВСЕГО журнала падает / verify_record() падает / несколько
   кандидатов/противоречивые якоря/реконструкция
   VPM не удалась или её публичные результаты противоречивы) →
   Outcome 3: execution_blocked (§6.5; §9 п.15)
```

Правило «пропущенного бара» (PHASE 1.2: правило «закрытого окна» —
K1-FILLED-ордер): если K1-ордер остался незавершённым, а окно
исполнения закрылось без применения (событие T было обработано до
сбоя с последующим advance, либо поток не возобновляется), и НОВАЯ
доставка T невозможна (события не ретранслируются — R-1-зеркало
[ФАКТ DOWNSTREAM §6]), то завершение K1 невозможно БЕЗ повторной
доставки: гейт §4 фиксирует несогласованность и — по умолчанию —
блокирует исполнение экземпляра до вмешательства владельца
(fail-closed; автоматического «применения по следующему бару» НЕТ —
это был бы fallback цены, запрещённый §6.5 задания). Альтернативная
политика (вуалирование fill_voided + продолжение — ТОЛЬКО после
Outcome-инспекции §6, доказавшей неприменённость по шести-состояному
протоколу) — решение владельца (ED-11; рекомендация — fail-closed по
умолчанию).

**Различение (PHASE 1.3, Correction B): «закрытое окно» K1-FILLED-ордера
(выше) и «уже закрытое окно» PENDING-ордера (E §3.1 шаг 2.0-б) —
РАЗНЫЕ случаи: PENDING-ордер, переживший advance (нарушение INV-17b),
НИКОГДА не разрешается отменой (штатной или ретроспективной) и НИКОГДА
филлом — только fail-closed execution_blocked с сохранением
доказательств (LIFECYCLE §1.2 строка заморозки PENDING; ARCH §12.5
сц.7; INV-20). K1-FILLED-случай — существующий протокол выше.

### 3.3. VPM-восстановление: `VirtualPositionManager.recover()` — скоуп, кардинальность, завершение, прерывание (PHASE 1.4, Correction B)

**Роль в протоколе.** VPM-восстановление — ЯВНЫЙ протокольный шаг
glue recovery-сессии; движок H7.5 его НЕ вызывает (BOUNDARIES §2.1);
движок ПОТРЕБЛЯЕТ ТОЛЬКО публичные read-результаты прохода через
PositionStateSource (ED-21) и публичное чтение vpm.journal. Метод
восстанавливает ОПЕРАЦИОННОЕ СОСТОЯНИЕ VPM из СОБСТВЕННОГО
PositionJournal — РОВНО ТО, чего не хватает в окне E2 (переход
журналирован, ephemeral-мутации не завершены) и в состоянии E4
(reset-записи журналированы, reset-мутации не завершены).
**[PHASE 1.6] Раздельная авторизация:** механически replay покрывает
ОБА окна [ФАКТ — `_replay_transition`/`_replay_reset_observation`],
НО протокольная авторизация РАЗНА: проход recovery-сессии
запускается РОВНО детекцией E2 (ED-30; §3.3.1 шаги 6-7); для E4
реконструкция — ПРЕДЛОЖЕННАЯ альтернатива ED-29 + TOBL-R1(b), НЕ
активируемая до ратификации (§6.2 строка E4; §7.5). Смешанная
сессия — §3.3.1 шаги 5-7/10: E2-запущенный проход технически
replay-ит записи всех rid (включая E4), НЕ авторизуя разрешения E4.

**[ФАКТ] контракт метода (пере-верифицировано на `d7056498…`;
manager.py:1315-1373):**
1. Без аргументов; ГЛОБАЛЬНЫЙ проход по ВСЕМУ журналу manager'а:
   сбрасывает `_instances` и детерминированно replay-ит КАЖДУЮ запись
   с record_index 0; НЕ является per-order/per-rid ремонтной
   операцией.
2. Валидация: `verify_continuity()` (БЕЗ аргументов;
   непрерывность record_index ВСЕГО журнала — 0..n-1) +
   `verify_record()` каждой записи (record_sha256 отдельной записи);
   replay-диспетчеризация:
   kind="transition" → `_replay_transition` (ре-верификация
   transition_sha256 fail-closed конструктором; ОБА watermark'а и
   reset_version_anchor восстанавливаются НЕЗАВИСИМО из
   watermark_after payload — приравнивание applied←confirmed
   запрещено (R11); state-changing переходы {OPENED, CLOSED,
   RESET_CLEARING} заново занимают state_registry/transition_map
   [ФАКТ manager.py:1581-1583] — после прохода is_applied()/
   transition_for() ЭКСПОНИРУЮТ переход; slot-состояния
   реконструируются из after_state payload + политики — недоступные
   direction/quantity → UNRECOVERED [ФАКТ manager.py:1597-1605]);
   kind="position_reset_observation" → `_replay_reset_observation`
   (не-repeat: epoch/anchor/reset_seen + reset_ephemeral
   [ФАКТ manager.py:1522-1538]); kind="advance_confirmation" →
   `_replay_advance_confirmation` (строгие кросс-проверки; restore
   confirmed watermark [ФАКТ manager.py:1394-1512]); audit-only
   записи (protocol_violation / position_evaluation_error /
   position_data_violation / position_recovery_completed) state НЕ
   меняют.
3. Успех → recovery_status = RECOVERED (RECOVERED_EMPTY для пустого
   журнала — БЕЗ completion-записей) + append `position_recovery_
   completed` для КАЖДОГО достоверного rid журнала {digest_anchor,
   recovered_records, recovery_status} [ФАКТ manager.py:1349-1373].
4. Дефект журнала → PositionStateError; `_instances = {}`; статус
   UNRECOVERED; частичного восстановления НЕТ (fail-closed; PD-13).
   RECOVERED ≠ RECOVERY_CONSISTENCY_PASSED (статус VPM НЕ является
   гейтом согласованности; EXG-гейт §4 остаётся обязательным).

**Скоуп и кардинальность (норма протокола; ED-30; кардинальность пере-формулирована PHASE 1.7 — исправление 6.1 ТЗ):**
1. ОДИН recovery-сеанс (сессия) = **МАКСИМУМ ОДИН** VPM-проход
   `vpm.recover()`: **РОВНО ОДИН проход, если в сессии обнаружен
   ХОТЯ БЫ ОДИН E2; РОВНО НОЛЬ проходов, если E2 отсутствует —
   НЕЗАВИСИМО от наличия E4; per-ордерный VPM recovery ЗАПРЕЩЁН.**
   (PHASE 1.7: прежняя формулировка «сессия = РОВНО ОДИН VPM-проход»
   противоречила шагам 6–7 §3.3.1, допускающим ноль проходов при
   отсутствии E2, и была источником неоднозначности «ровно один vs
   ноль»; устранена в пользу МАКСИМУМ ОДИН + условие триггера.)
   Проход реконструирует ВСЕ затронутые
   runtime_instance_id и ВСЕ переходы ОДНОВРЕМЕННО — в т.ч. несколько
   FILLED-без-ack ордеров разных экземпляров, попавших в окно E2:
   пер-ордерная работа (классификация §6.2, verify якорей, ack/void)
   выполняется ПОСЛЕ глобального прохода, пер-ордерно, по публичным
   API. Проход НЕ выполняется вовсе, если классификация §6.2 дала
   ТОЛЬКО E1/E3/E6 (профилактический проход запрещён) или ТОЛЬКО E4
   (E4 НЕ авторизует проход — ED-29, ратифицирован PHASE 1.7 в
   редакции умолчания: Outcome 3 — единственное поведение v1).
2. glue определяет успешность прохода публично: (а) вызов не выбросил
   исключение; (б) `vpm.recovery_status == RECOVERED` [ФАКТ
   manager.py:274-279]; (в) НЕТ per-rid/per-order статуса завершения
   в публичном API VPM — пер-ордерная верификация выполняется
   H7.5/glue через is_applied()/transition_for()/watermark-геттеры
   и PJ-чтение (§6.7 шаги 5-6).
3. Повторные вызовы: state-идемпотентны (полная перестройка из
   журнала), НО append-НЕидемпотентны — КАЖДЫЙ успешный проход
   добавляет НОВЫЕ position_recovery_completed записи (без dedup;
   журнал растёт; digest меняется) [ФАКТ manager.py:1360-1373].
   Протокол ЗАПРЕЩАЕТ неконтролируемый recovery-цикл: максимум РОВНО
   ОДИН VPM-проход на recovery-сессию; повторный проход — ТОЛЬКО по
   НОВЫМ доказательствам незавершённости операционного состояния
   (новое окно E2, возникшее ПОСЛЕ завершённой сессии; PHASE 1.6:
   новое окно ТОЛЬКО E4 повторный проход НЕ авторизует — E4
   разрешается исключительно по политике ED-29 — РАТИФИЦИРОВАНА
   PHASE 1.7 в редакции умолчания: Outcome 3 — единственное поведение
   v1; §6.2 строка E4/§7.5)
   и/или по явному решению владельца [включено в ратификацию ED-30 — PHASE 1.7]. «Профилактические» проходы при отсутствии
   детекции E2 запрещены (минимальность: без нужды журнал
   не растёт; PHASE 1.6: детекция ТОЛЬКО E4 — НЕ основание для
   прохода; PHASE 1.7: кардинальность сессии — МАКСИМУМ ОДИН
   VPM-проход: РОВНО ОДИН при ≥1 E2, РОВНО НОЛЬ при отсутствии
   E2 — §3.3 п.1/§3.3.1).
4. Прерывание прохода:
   (а) Дефект журнала → PositionStateError → manager-wide UNRECOVERED,
       ВСЕ экземпляры сброшены [ФАКТ manager.py:1345-1348] — любые
       протокольные операции VPM (advance/apply/on_reset) режут
       PositionStateError [ФАКТ manager.py:302-308]; для всех
       незавершённых филлов скоупа — Outcome 3 EXECUTION_BLOCKED;
       разблокировка — только владелец.
   (б) Прерывание ИНЫМ исключением между replay-шагами: обработчик
       метода перехватывает РОВНО PositionStateError [ФАКТ
       manager.py:1345] — при ином прерывании `_instances` может
       остаться ЧАСТИЧНО перестроенным, при этом recovery_status
       сохраняет прежнее значение; публичного статуса «восстановление
       в процессе» НЕ существует — публичные свидетельства могут быть
       ПРОТИВОРЕЧИВЫ (честная фиксация ограничения наблюдаемости
       принятого API). Протокол: трактовать как состояние E6
       (недоступные/противоречивые свидетельства) → Outcome 3
       EXECUTION_BLOCKED для всего скоупа; единственный
       кандидат-ремедиум — ОДИН повторный проход по явному решению
       владельца [ПРЕДЛОЖЕНИЕ — входит в ED-30]; автоматических
       повторов НЕТ.
   (в) Completion-записи append-ятся ТОЛЬКО после успешного
       полного replay [ФАКТ manager.py:1349-1373] — прерывание на
       середине серии append'ов completion-записей может оставить
       записи для ПОДМНОЖЕСТВА rid; записи audit-only (replay их
       пропускает); следующий успешный проход добавит недостающие.
       Неполнота серии completion-записей НЕ трактуется как отказ
       реконструкции — верифицируется recovery_status + пер-ордерные
       публичные свидетельства (пункт 2), НЕ подсчёт completion-
       записей.
5. Два recover() НИКОГДА не смешиваются: ExecutionEngine.recover()
   восстанавливает реестры ордеров/филлов движка; vpm.recover() —
   операционное состояние VPM. Порядок в recovery-сессии (L1/L2 —
   §10.2; формальные границы сессии — §3.3.1 PHASE 1.5; кардинальность
   — МАКСИМУМ ОДИН проход, PHASE 1.7): (i) остановка
   новой доставки событий; (ii) ExecutionEngine.recover() (свой EJ) →
   (iii) сбор полного набора и классификация незавершённых филлов
   §6.2 → (iv) при детекции
   ХОТЯ БЫ ОДНОЙ E2 — РОВНО ОДИН vpm.recover() (glue; при
   ОТСУТСТВИИ E2 проход НЕ выполняется ни при каких E4 — PHASE 1.6:
   детекция ТОЛЬКО E4 проход НЕ запускает — ED-29; E2-запущенный проход
   технически replay-ит и записи, связанные с E4, БЕЗ авторизации
   разрешения E4 — §3.3.1 шаги 6-7/10) → (v) перепроверка
   публичных свидетельств (§6.2/§6.7) → (vi) EXG-гейт §4 → (vii)
   пер-ордерные исходы (ack/void/blocked) → (viii) возобновление
   доставки только для экземпляров, прошедших проверки. Сессия
   завершается ТОЛЬКО после того, как КАЖДЫЙ незавершённый ордер
   получил допустимый исход (APPLIED / VOIDED / EXECUTION_BLOCKED).

### 3.3.1. Формальное определение recovery-сессии (PHASE 1.5, Correction B; ПЕРЕ-ПИСАНО PHASE 1.6, Correction B — раздельная авторизация E2/E4; кардинальность уточнена PHASE 1.7 — исправление 6.1; [РАТИФИЦИРОВАНО ED-31 — PHASE 1.7])

**Определение (нормативное).** *Recovery session* — один
контролируемый цикл восстановления, который начинается после
остановки новой доставки событий и заканчивается ТОЛЬКО после
завершения классификации ВСЕХ обнаруженных незавершённых
FILLED-без-ack операций и прохождения кросс-журнального гейта (§4)
ЛИБО после перевода соответствующих экземпляров в EXECUTION_BLOCKED
(fail-closed). **Кардинальность сессии (PHASE 1.7 — устранено
противоречие «РОВНО ОДИН vs ноль» между PHASE 1.6-определением и
шагами 6–7):** сессия — единица кардинальности **МАКСИМУМ ОДНОГО**
глобального `VirtualPositionManager.recover()` (INV-22; §3.3 п.1):
**РОВНО ОДИН проход, если обнаружен хотя бы один E2 (шаг 6);
РОВНО НОЛЬ проходов, если E2 отсутствует — НЕЗАВИСИМО от наличия
E4 (шаг 7); per-ордерный VPM recovery ЗАПРЕЩЁН.** Проход в сессии
авторизуется РОВНО детекцией состояния E2 (шаги 6-7);
детекция ТОЛЬКО E4 проход НЕ авторизует (шаги 7/10; ED-29 —
ратифицирован PHASE 1.7 в редакции умолчания).

**Нормативный порядок сессии (РОВНО ДВЕНАДЦАТЬ шагов; PHASE 1.6 —
расширен из девяти шагов PHASE 1.5 с сохранением их содержания;
перестановка/пропуск — протокольное нарушение):**

```
1. ОСТАНОВКА ДОСТАВКИ: новая доставка событий
   останавливается на время восстановления (ни один новый
   accepted-событие не диспетчеризуется affected-экземплярам до
   завершения сессии).
2. ExecutionEngine.recover() — replay СОБСТВЕННОГО EJ движка
   (§3.1; реестры ордеров/филлов; recovery_ack в EJ).
3. СБОР ПОЛНОГО НАБОРА: полный набор незавершённых
   FILLED-без-ack операций (по всем rid скоупа) собирается ДО
   любого пер-ордерного решения (п.1 §3.3 — пер-ордерная работа
   ТОЛЬКО после глобального прохода).
4. ИНСПЕКЦИЯ ПОЛНОГО PositionJournal И КЛАССИФИКАЦИЯ:
   публичное чтение vpm.journal выполняет glue (движок
   PositionJournal не открывает — BOUNDARIES §2.1):
   verify_continuity() ВСЕГО журнала (без аргументов) +
   verify_record(record) найденных записей (§6.2; §6.7 шаг 2);
   каждый ордер/экземпляр классифицируется по E1-E6 §6.2
   (совместное доказательство: реестры И PJ).
5. РАЗДЕЛЬНАЯ ИДЕНТИФИКАЦИЯ E2 И E4: состояния E2
   (переход в PJ, операционное состояние незавершённо) и E4
   (reset-записи в PJ, reset-мутации незавершённы)
   идентифицируются ЯВНО ПО ОТДЕЛЬНОСТИ — они авторизуют
   РАЗНЫЕ действия (шаги 6-7/10); смешение «E2/E4» как
   единого триггера — протокольное нарушение (PHASE 1.6).
6. УСЛОВИЕ ПРОХОДА — РОВНО E2: если обнаружен ХОТЯ БЫ ОДИН
   E2 — glue выполняет РОВНО ОДИН глобальный
   `VirtualPositionManager.recover()` за эту сессию (§3.3;
   все rid/все переходы одним проходом). При ТОЛЬКО
   E1/E3/E6-классификациях VPM-проход НЕ выполняется
   (профилактический проход запрещён).
7. НЕТ E2 — НЕТ ПРОХОДА: если E2 НЕ обнаружен, VPM-recovery
   НЕ выполняется НИ при каких детекциях E4 (проход «потому
   что есть E4» ЗАПРЕЩЁН; E4 — Outcome 3 EXECUTION_BLOCKED по
   умолчанию, ED-29; §6.2 строка E4; §7.5).
8. ПЕРЕПРОВЕРКА E2-СВИДЕТЕЛЬСТВ: после прохода публичные
   свидетельства перепроверяются для ВСЕХ затронутых E2
   runtime_instance_id и ВСЕХ соответствующих ордеров —
   публичными API VPM и верифицированными PJ-записями
   (§6.2 колонка «Перепроверка после»; §6.7 шаги 4-6:
   recovery_status == RECOVERED; is_applied(); transition_for();
   watermark-геттеры; PJ-чтение).
9. РАЗРЕШЕНИЕ E2-ОРДЕРОВ: каждый E2-ордер получает исход
   ТОЛЬКО после того, как ЕГО СОБСТВЕННАЯ полная перепроверка
   успешна (fill_applied по §6.3/§6.7); любой отказ или
   неоднозначность → Outcome 3 EXECUTION_BLOCKED (§9 п.15).
10. E4 ОСТАЁТСЯ ЗАБЛОКИРОВАННЫМ: E4 остаётся EXECUTION_BLOCKED
   по умолчанию НЕЗАВИСИМО от того, что E2-запущенный
   глобальный проход физически replay-ил записи
   E4-экземпляров (проход глобален [ФАКТ manager.py:
   1315-1373]); технический replay НЕ является авторизацией
   разрешения E4 и НЕ активирует ED-29; ни один E4-ордер НЕ
   получает fill_applied/fill_voided/завершённого RESET-исхода
   «потому что проход вернул RECOVERED» (§6.2 строка E4;
   §6.5; §7.4; §7.5). Сессия НЕ преобразует E4 в разрешённое
   состояние молча.
11. EXG-ГЕЙТ §4 (EXG-1…EXG-6).
12. ЗАВЕРШЕНИЕ И ВОЗОБНОВЛЕНИЕ: сессия завершается ТОЛЬКО
   после того, как КАЖДЫЙ незавершённый ордер получил
   допустимый исход: APPLIED (fill_applied — по §6.3/§6.7),
   VOIDED (fill_voided — по §6.4/E1) ЛИБО EXECUTION_BLOCKED
   (Outcome 3; экземпляр заблокирован до вмешательства
   владельца). Возобновление доставки — ТОЛЬКО для
   экземпляров, ЯВНО допущенных к возобновлению (EXG-гейт
   пройден; незавершённые ордера разрешены). Экземпляры в
   EXECUTION_BLOCKED (включая ВСЕ E4-экземпляры до ратификации
   ED-29) доставку НЕ возобновляют (§9).
```

**ЗАПРЕЩЕНО (без исключений):**
* выполнять VPM recovery отдельно для каждого ордера (per-order
  VPM-проход — нарушение кардинальности INV-22/§3.3 п.1);
* запускать «профилактический» recovery без детекции E2
  (§3.3 п.3; PHASE 1.6: детекция ТОЛЬКО E4 — НЕ основание прохода);
* запускать VPM-recovery ТОЛЬКО потому, что детектирована E4
  (E4 НЕ авторизует проход — ED-29; §6.2 строка E4; §7.5;
  §3.3 п.5(iv));
* трактовать успешный глобальный проход (recovery_status ==
  RECOVERED) как (а) авторизацию исходов E4-ордеров, (б)
  завершение RESET-состояния E4 или (в) доказательство
  согласованности КАЖДОГО runtime_instance_id (RECOVERED !=
  RECOVERY_CONSISTENCY_PASSED — §3.3 п.1 [ФАКТ
  manager.py:274-279]; EXG-гейт §4 остаётся обязательным;
  §3.3.1 шаг 10);
* повторять VPM recovery автоматически после неудачного прохода
  (§3.3 п.4; повтор — только по явному решению владельца);
* начинать НОВУЮ recovery-сессию, пока предыдущая не завершена
  или не переведена в fail-closed состояние (шаг 12);
* «молча преобразовывать» E4 в разрешённое состояние — никакого
  автоматического разрешения E4 ни на каком шаге сессии
  (шаг 10; ED-29).

**Повторный глобальный проход** допускается ТОЛЬКО при НОВЫХ
доказательствах незавершённости (новое окно E2, возникшее ПОСЛЕ
завершённой сессии; PHASE 1.6: новое окно ТОЛЬКО E4 повторный
проход НЕ авторизует — действует ED-29-политика) после
ЗАВЕРШЁННОЙ сессии ЛИБО по явному решению владельца (§3.3 п.3;
каждый успешный проход append-ит НОВЫЕ position_recovery_completed
per rid [ФАКТ manager.py:1360-1373] — повторные completion-записи
НЕ трактуются как per-order/per-rid подтверждение; §3.3 п.4-в).

**Прерванная сессия:** прерывание VPM-прохода (§3.3 п.4-а/4-б) или
сбой EXG-гейта НЕ завершает сессию: соответствующие экземпляры
переводятся в EXECUTION_BLOCKED (Outcome 3/E6) — сессия завершается
в fail-closed состоянии (шаг 12); доставка для затронутых
экземпляров НЕ возобновляется (§9).

## 4. Кросс-журнальный гейт согласованности (ED-11; зеркала C-1…C-10)

Glue-исполняемый гейт (прецедент RECOVERY_CONSISTENCY gate H.7.3.4
[ФАКТ manager.py module docstring; `H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md`])
— до возобновления доставки событий после любого recovery/restore:

1. **EXG-1 identity**: реинжектированный EJ принадлежит тому же
   прогону (execution_config_sha256; per-record сверка верифицирована).
2. **EXG-2 epochs**: максимальная эпоха EJ-ордеров rid ≤ текущей
   эпохи экземпляра; old-epoch FILLED-не-apply ордера — только через
   RESET-протокол (§5).
3. **EXG-3 exactly-once**: для каждого fill_applied существует
   переход PJ с совпадающими ВСЕМИ якорями (EVENT_ORDERING §3.3);
   для каждого PJ-перехода решения, созданного в FILL-режиме,
   существует fill_created (переход без ордера = нарушение границы
   «ордера создаёт только H.7.5» N-12 [ФАКТ]).
4. **EXG-4 watermark**: applied_watermark(rid) согласован с
   APPLIED-ордерами (последний apply); confirmed_watermark(rid) —
   с delivered-событиями (граница glue).
5. **EXG-5 no-blind-reapply**: незавершённые K1/K2 — только через
   §3.2; повторных apply нет.
6. **EXG-6 digest**: digest()/digest_for(rid) EJ верифицированы
   (verify_digest/verify_continuity).

Исход гейта: `EXECUTION_RECOVERY_CONSISTENCY_PASSED` | `_UNPROVEN`
(fail-closed: доставка запрещена; прецедент RECOVERY_CONSISTENCY_
UNPROVEN [ФАКТ DOWNSTREAM §2 п.4b H.7.3.4]). Несогласованность НИКОГДА
не «чинится» движком: инцидент владельцу (зеркало N-10-запрета
молчаливой поправки [ФАКТ DC-9]).

### 4.1. Per-rid EXG-результаты и общий результат recovery-сессии (PHASE 1.7 — исправление 6.2 ТЗ)

**Три уровня разделены ЯВНО (норма PHASE 1.7):** (1) ГЛОБАЛЬНАЯ
целостность журналов (EJ целиком + PJ целиком); (2) ГЛОБАЛЬНЫЙ
ТЕХНИЧЕСКИЙ VPM replay (если выполняется); (3) ПЕР-ЭКЗЕМПЛЯРНОЕ
(per-runtime_instance_id) и ПЕР-ОРДЕРНОЕ разрешение исхода.

**Per-rid EXG-результат.** EXG-1…EXG-6 оцениваются ДВАЖДЫ: (а)
глобально — на ВСЕМ журнале (EXG-1 identity/конфиг; EXG-6 digest()
всего EJ; verify_continuity() всего PJ); (б) per-rid — на скоупе
конкретного runtime_instance_id (EXG-2 эпохи ордеров rid; EXG-3
exactly-once для филлов rid; EXG-4 watermark'ы rid; EXG-5
незавершённые K1/K2 rid; EXG-6 digest_for(rid)). Результаты:

```
EXG_RID_PASSED   — все шесть проверок EXG-1…EXG-6 успешны на
                   скоупе данного rid (публичные API + верифицированные
                   PJ-записи + digest-верификации EJ);
EXG_RID_FAILED   — хотя бы одна проверка провалилась/непоказуема
                   для данного rid → экземпляр EXECUTION_BLOCKED
                   (fail-closed; владелец).
```

Per-rid результат фиксируется glue на публичных API и отражается в EJ
СУЩЕСТВУЮЩИМИ kind'ами (recovery_ack / execution_blocked с якорями;
никаких новых kind'ов не вводится — N-20). digest_for(rid) и
digest() EJ верифицируются verify_digest/verify_continuity [ED-13].

**Общий результат recovery-сессии.** Сессия завершается в РОВНО ОДНОМ
из двух состояний:

```
SESSION_PASSED   — ТОЛЬКО если одновременно: (i) глобальная
                   целостность обоих журналов доказана (verify
                   всего EJ + verify_continuity() всего PJ);
                   (ii) глобальный VPM replay, если выполнялся,
                   завершился с recovery_status == RECOVERED;
                   (iii) КАЖДЫЙ затронутый rid получил
                   EXG_RID_PASSED; (iv) каждый незавершённый ордер
                   получил допустимый исход (APPLIED по полному
                   K2a/E3-протоколу / VOIDED по E1-доказательству /
                   EXECUTION_BLOCKED с записью причины). Доставка
                   возобновляется ТОЛЬКО для экземпляров с
                   EXG_RID_PASSED (и не находящихся в
                   EXECUTION_BLOCKED по Outcome 3/E4).
SESSION_FAILED   — ЛЮБОЕ из: дефект/непоказуемость глобальной
                   целостности EJ/PJ; неудачный или прерванный
                   глобальный VPM replay; хотя бы один
                   EXG_RID_FAILED; незавершённые ордера без
                   допустимого исхода. Соответствующие экземпляры —
                   EXECUTION_BLOCKED; доставка для затронутых rid
                   НЕ возобновляется; сессия закрыта fail-closed;
                   владелец.
```

**Обязательные следствия (норма PHASE 1.7):**
* ошибка целостности полного EJ/PJ или неудачный глобальный VPM
  recover БЛОКИРУЕТ ВСЕ затронутые экземпляры (никакой
  «частичной» доставки);
* после УСПЕШНОГО глобального replay КАЖДЫЙ runtime_instance_id
  проходит СОБСТВЕННУЮ проверку (per-rid EXG) — успех replay-механики
  НЕ наследуется экземплярами;
* E2 может быть разрешён ТОЛЬКО после полного K2a (§6.7);
* E4 остаётся заблокированным НЕЗАВИСИМО от RECOVERED: E4 НЕ получает
  fill_applied, fill_voided или завершённый RESET-исход; для E4
  СОХРАНЯЕТСЯ состояние незавершённых order/fill, фиксируется
  execution_blocked с причиной; E4 НЕ возобновляет доставку;
* независимые экземпляры возобновляют доставку ТОЛЬКО после своего
  собственного полного EXG-подтверждения (EXG_RID_PASSED);
* глобальная целостность журналов остаётся ОБЯЗАТЕЛЬНОЙ для ВСЕХ
  экземпляров (не отключается для «не затронутых» rid);
* **глобальный RECOVERED НЕ трактуется как доказательство
  согласованности всех rid** (RECOVERED ≠ RECOVERY_CONSISTENCY_
  PASSED [ФАКТ manager.py:274-279]; пер-rid доказательство —
  EXG_RID_PASSED, зафиксированное по §4.1).

## 5. RESET-протокол (ED-12/ED-25; сценарии 14-19)

### 5.1. Точный порядок (§6.9 задания)

```
Шаг 1  обнаружение и валидация ResetNotice (DC-2 [ФАКТ]; glue
       доставляет notice ДО элементов новой эпохи [ФАКТ DOWNSTREAM §2 п.4])
Шаг 2  engine.on_reset(notice): отмена ВСЕХ outstanding (PENDING)
       old-epoch ордеров экземпляра rid:
       PENDING→CANCELLED (reason=RESET) + order_cancelled
Шаг 3  append служебных записей:
       - reset_cancelled {rid, stream_epoch_after, state_version_after,
         trigger, cancelled_orders[], voided_fills[], digest}
       - fill_voided — ТОЛЬКО для филлов, чья НЕПРИМЕНЁННОСТЬ
         ВЕРИФИЦИРОВАНА по протоколу трёх исходов §6 (ED-25):
         отсутствие fill_applied НЕ является доказательством
         неприменения (INV-15); ордер остаётся FILLED — §LIFECYCLE 1.3
       - fill_applied (recovery) — для Outcome 1 (переход существует)
Шаг 4  glue: vpm.on_reset(notice) — СУЩЕСТВУЮЩИЙ RESET-контракт VPM
       (RESET_CLEARING при открытой позиции; PD-11 [ФАКТ]; семантика
       VPM НЕ изменяется; повтор notice → no-op+observation [ФАКТ])
Шаг 5  engine.verify_reset_consistency(rid): публичные проверки —
       reset_version_anchor(rid) == notice.state_version_after;
       confirmed == OPEN; отсутствуют outstanding old-epoch ордера;
       новые реестры эпохи пусты
Шаг 6  расхождение любой стороны → execution_blocked (fail-closed;
       исполнение экземпляра блокировано до вмешательства владельца)
```

### 5.2. Приоритет RESET над pending-филлами (INV-10)

* Шаги 2-3 выполняются ДО шага 4 (vpm.on_reset): ни один old-epoch
  филл не может быть применён после RESET — реестр voided/cancelled
  + эпохальные проверки binding'а + структурный бэкстоп guard 4
  EPOCH_MISMATCH VPM [ФАКТ manager.py:681-690].
* Решение о филле CREATED-без-ack (окно K1/K2) — ВСЕГДА через
  протокол трёх исходов §6 (ED-25) ДО vpm.on_reset; после vpm.on_reset
  реестры VPM очищены и Outcome 1/2 различимы ТОЛЬКО через PJ
  (§6.2 — состояния E2/E5, шести-состояный протокол) — поэтому
  инспекция выполняется на шаге 3, не позже.
* Никакой журнальной истории не удаляется и не сбрасывается:
  append-only сохраняется (DC-2(б) [ФАКТ]); old-epoch записи
  структурно недостижимы (ключи с stream_epoch; N-14 [ФАКТ]).

### 5.3. Инварианты RESET — раздельные состояния (ПЕРЕ-ФОРМУЛИРОВАНО PHASE 1.2, §5.3 задания)

**PHASE 1.2:** прежний п.2 (безусловное «FILLED-ордера old-epoch:
филл → VOIDED») СНЯТ как противоречащий протоколу трёх исходов §6:
отсутствие ack НЕ доказывает неприменение (INV-15), и безусловное
вуалирование могло бы замолчать РЕАЛЬНО применённый филл. RESET
НИКОГДА не перезаписывает фактическую историю применений VPM (INV-18:
никакого удаления/перезаписи журналов, никакого VOIDED поверх
существующего/непоказуемого перехода).

Раздельные поведения по состояниям:

| Состояние ордера/филла old-epoch на RESET | Единственное допустимое поведение | Записи EJ | Ссылка |
|---|---|---|---|
| PENDING (филла нет) | РОВНО один исход: отмена ДО vpm.on_reset | order_cancelled(RESET); reset_cancelled | §5.1 шаг 2; INV-10 |
| FILLED, филл НЕ применён (верифицировано по §6: Outcome 2) | вуалирование филла с записью доказательств неприменённости; ордер заморожен FILLED | fill_voided (доказательства); reset_cancelled | §6.4 |
| FILLED, VPM ПРИМЕНИЛ, ack отсутствует (K2; Outcome 1) | восстановление ack: verify якорей → append fill_applied (late-recovery); НЕ вуалируется, НЕ повторно применяется | fill_applied (recovery); reset_cancelled | §6.3 |
| APPLIED (ack зафиксирован) | не затрагивается: переход уже в PJ — история; никакой ретро-обработки | reset_cancelled (сводная) | §5.1 |
| Состояние непоказуемо/несогласовано (Outcome 3) | EXECUTION_BLOCKED; без авто-VOID, без повторного apply, без молчаливой починки; обязательное разрешение владельца | execution_blocked; reset_cancelled (если остальная часть RESET выполнима — РЕШЕНИЕ владельца; иначе RESET останавливается до вмешательства) | §6.5 |

Прочие инварианты (не изменяются):

1. PENDING-ордера old-epoch: РОВНО один исход — CANCELLED(RESET).
2. FILLED-ордера old-epoch: РОВНО через протокол трёх исходов §6
   (Outcome 1 → восстановление ack; Outcome 2 → верифицированный
   VOIDED; Outcome 3 → EXECUTION_BLOCKED) — никакой другой путь.
3. APPLIED-ордера: не затрагиваются (переход уже в PJ — история).
4. Реестры движка rid: очищаются для новой эпохи (DC-2(а) [ФАКТ]);
   журналы сохраняются (DC-2(б) [ФАКТ]; append-only).
5. RESET в середине fill-фазы невозможен структурно: fill-фаза и
   RESET-обработка — последовательные фазы одного однопоточного
   цикла; событие не может быть одновременно баром и reset-событием
   (RESET_REQUESTED — отдельный event_type [ФАКТ events.py:79]).
6. **[INV-18, PHASE 1.2]** RESET не перезаписывает историю применений
   VPM: ни один журнал не урезается/не переписывается; VOIDED
   записывается ТОЛЬКО при Outcome 2 (верифицированная
   неприменённость); Outcome 1 восстанавливает ack ПОСЛЕ факта
   применения; после vpm.on_reset единственное доказательство — PJ
   (§6.2 — состояния E2/E5), никогда — отсутствие ack.

### 5.4. Точки сбоя RESET-протокола

Согласовано с полной матрицей §2.1 (точки M5a/M5b/M5c/M6a/M6b —
RESET-мутации RESET_CANCELLED/VPM RESET с колонками
разрешено/запрещено/исход):

| Точка | Состояние | Recovery |
|---|---|---|
| RK0: до шагов 2-3 | EJ: ничего reset-связанного; PJ: сброса нет | штатное начало RESET-протокола |
| RK1: после шагов 2-3, до vpm.on_reset | EJ: отмены/вуали/Outcome-записи зафиксированы; PJ: сброса нет | повторная доставка ResetNotice glue → vpm.on_reset (повтор notice — no-op/observation [ФАКТ]; первый ПОЛНЫЙ reset выполняется); порядок шагов сохраняется (см. также §7.2 — несимметричный случай) |
| RK1b: vpm.on_reset выполнен, EJ-шаги 2-3 НЕ записаны (api-reset вне потока / дефект порядка glue) | VPM в новой эпохе; EJ: old-epoch ордера без reset-записей | §7.1 — поздняя ретро-фиксация шагов 2-3 с Outcome-инспекцией через PJ |
| RK2: после vpm.on_reset, до verify | оба журнала согласованы | verify перезапускается (идемпотентные публичные чтения) |
| RK3: verify зафиксировал расхождение | execution_blocked | вмешательство владельца; автоматической разблокировки нет |

## 6. RESET и кросс-журнальное окно K2 — РОВНО три исхода (CORRECTION C; ED-25)

**[ПРЕДЛОЖЕНИЕ / PROPOSED ED-25]** — переработка PHASE 1-правила
«created-без-APPLIED → fill_voided»: служебное вуалирование РАНЕЕ
допускалось РОВНО из-за отсутствия ack — это неверно (INV-15).

### 6.1. Критический случай (§6 задания; пере-формулировано PHASE 1.3 — Correction D)

```
1. H7.5 append fill_created
2. VPM успешно применяет филл (гвард 3 пройден; переход в PJ)
3. ПРЕРЫВАНИЕ В ТОМ ЖЕ ПРОЦЕССЕ (исключение/прерывание glue; объекты
   журналов остаются живыми) ДО append fill_applied
   [PHASE 1.3: НЕ «падение процесса» — in-memory EJ/PJ НЕ переживают
   завершение процесса (§10); случай ОС-рестарта — L3/§10.2, вне v1]
4. приходит RESET
```

Отсутствие fill_applied в EJ НЕ доказывает, что VPM не применил филл.
Любое решение о таком филле — ТОЛЬКО после инспекции VPM через
принятые публичные API: `is_applied(rid, decision_sha256) и
`transition_for(rid, decision_sha256) [ФАКТ manager.py:1675-1695] И
(PHASE 1.3) публичного чтения vpm.journal glue — совместное
шести-состояное доказательство §6.2 (реестры в одиночку НЕ
авторитетны: окно append-before-state M3a2/K2a — переход может быть
в PJ при пустых реестрах [ФАКТ manager.py:995-1008/1058-1068]).

### 6.2. Обязательная инспекция VPM (до любого VOIDED; ПЕРЕ-ФОРМУЛИРОВАНО PHASE 1.3 — шести-состояный протокол доказательств)

**Прежнее правило PHASE 1.2 (п.2) «до VPM-reset реестры авторитетны:
False/None ⟺ не применён» — НЕБЕЗОПАСНО И СНЯТО.** Причина: окно
append-before-state VPM — `_apply_opened()/_apply_closed() append-ят
PositionTransition в PJ ДО мутаций state_registry/transition_map/
slot/applied [ФАКТ manager.py:995-1008/1058-1068]: сбой внутри окна
оставляет is_applied()==False/transition_for()==None при НАЛИЧИИ
перехода в PJ (точка M3a2/K2a §2). Пустые реестры РОВНО НЕ доказывают
неприменение НИ ДО, НИ ПОСЛЕ VPM-reset; доказательство строится
СОВМЕСТНО по реестрам И PositionJournal.

Обязательные публичные источники доказательства [ФАКТ]:
* реестры: `is_applied(rid, decision_sha256) — сканирует
  state_registry [ФАКТ manager.py:1675-1682]; `transition_for(rid,
  decision_sha256) — переход из transition_map [ФАКТ :1684-1695];
* журнал: публичное чтение `vpm.journal.all_records()/journal_for(rid)
  [ФАКТ manager.py:266-268; journal.py:125-134] с поиском записей
  kind="transition" (JOURNAL_KIND_TRANSITION) и kind="position_reset_
  observation" по identity-якорям; **(PHASE 1.5 — точный API):**
  `verify_record(record)` — валидация record_sha256 выбранной
  ЗАПИСИ; `verify_continuity()` — БЕЗ аргументов, непрерывность
  record_index ВСЕГО журнала; PJ-выборка сама по себе НЕ является
  объектом проверки непрерывности [ФАКТ journal.py:161-195]. Инспекция PJ
  выполняется GLUE (H7.5-движок сам PositionJournal не открывает —
  BOUNDARIES §2.1) и передаёт движку верифицированный результат/копию
  перехода.

**Шесть состояний доказательств (классификация перед любым Outcome;
ДОПОЛНЕНО PHASE 1.4 / Correction D — обязательные колонки
реконструкции и перепроверки):**

Обозначения колонок: «VPM-реконструкция» — публичный проход
`vpm.recover()` (§3.3; РОВНО ОДИН на recovery-сессию; glue-шаг):
«ТРЕБУЕТСЯ» = обязательный пред-шаг перед любым ack; «РАЗРЕШЕНА» =
допустима в составе сессии, если в скоупе детектирована E2 (PHASE 1.6: детекция E4 проход НЕ авторизует — строка E4; E2-запущенный глобальный проход технически replay-ит записи всех rid, включая E4, БЕЗ авторизации разрешения E4 — §3.3.1 шаги 6-7/10); «не
требуется» = операционное состояние уже показуемо. «Перепроверка
после» — публичные API-чтения, обязательные ПОСЛЕ реконструкции (или
непосредственно, если реконструкция не требуется) ДО записи исхода.

| Состояние | Реестры (is_applied/transition_for) | PositionJournal | Что доказывают свидетельства | VPM-реконструкция (требуется/разрешена) | Перепроверка после (публичные API) | Разрешённые записи | Исход |
|---|---|---|---|---|---|---|---|
| E1 | пусто (False/None) | перехода НЕТ (для decision) | неприменение ДОКАЗАНО СОВМЕСТНО (при согласованности якорей эпохи/watermark — §6.4): ни журнал, ни реестры не содержат перехода; реконструкция ничего бы не изменила (replay того же журнала) | не требуется; «профилактический» проход запрещён (§3.3 п.3) | перепроверка СОВМЕСТНОГО отсутствия после любого прохода сессии (is_applied/transition_for + PJ-чтение; классификация E1 инвариантна к реконструкции) | fill_voided (с доказательствами §6.4); fill_applied ЗАПРЕЩЁН | Outcome 2 |
| E2 | пусто (False/None) | переход ЕСТЬ | ТОЛЬКО факт ЖУРНАЛИРОВАНИЯ перехода; НЕ доказывает завершение операционных мутаций VPM (окно append-before-state M3a2/K2a); «пустые реестры НИЧЕГО не доказывают» — НИ неприменение, НИ операционную полноту применения | ТРЕБУЕТСЯ (INV-21): ack fill_applied РАЗРЕШЁН ТОЛЬКО после успешного `vpm.recover()` (ED-30; §6.7) | recovery_status == RECOVERED; is_applied()==True; transition_for() identity-равен PJ-записи; applied_watermark == (S.epoch, S.ver); полный список якорей §6.7 шаг 6 | fill_applied (ТОЛЬКО после успешной реконструкции + перепроверки); fill_voided ЗАПРЕЩЁН; при отказе реконструкции — НИ ОДНОЙ записи (Outcome 3) | Outcome 1 при успешной реконструкции; Outcome 3 при отказе (§9 п.15) |
| E3 | переход ЕСТЬ | переход ЕСТЬ | ШТАТНОЕ ПРИМЕНЕНИЕ ЗАВЕРШЕНО (K2): и журнал, и реестры согласованы; операционное состояние показуемо публично | не требуется (операционное состояние уже полное); проход разрешён ТОЛЬКО если в скоупе сессии детектирована E2 (PHASE 1.6: детекция E4 НЕ авторизует проход — тогда проходит глобально до пер-ордерных исходов) | verify якорей через transition_for/is_applied (EVENT_ORDERING §3.3); applied_watermark согласован | fill_applied (после verify якорей); fill_voided ЗАПРЕЩЁН | Outcome 1 (§6.3) |
| E4 | признаки старой эпохи (reset_version_anchor прежний / confirmed != "OPEN") | reset-записи ЕСТЬ (position_reset_observation ± RESET_CLEARING) для (rid, epoch_after) | ТОЛЬКО факт reset-ЖУРНАЛИРОВАНИЯ; НЕ доказывает завершение reset-мутаций (окно append-before-state RESET-пути M6a); согласованность НЕПОКАЗУЕМА публично; re-delivery notice создала бы ВТОРУЮ полную reset-последовательность (дублирующий synthetic decision-ключ) — replay-совместимость НЕ доказана | **НЕ выполняется — Outcome 3 ЕДИНСТВЕННОЕ поведение v1 (РАТИФИЦИРОВАНО ED-29 — PHASE 1.7: НИ re-delivery ResetNotice, НИ реконструкция RESET через VPM recover НЕ разрешены; ОБЕ альтернативы [ОТЛОЖЕНО/DEFERRED] за пределы v1; [ФАКТ] `_replay_reset_observation` + replay RESET_CLEARING детерминированно воспроизводят эффект `_apply_reset_state` БЕЗ новых reset-записей — сохраняется как документация отложенного пути §7.5; PHASE 1.6/1.7: E2-запущенный глобальный проход в смешанной сессии технически replay-ит reset-записи данного экземпляра [ФАКТ — проход глобален manager.py:1315-1373], НО НЕ меняет классификацию E4, НЕ разрешает E4 и НЕ активирует отложенный путь (§3.3.1 шаг 10) | НЕ выполняется в v1 (ED-29 ратифицирован — Outcome 3; отложенный путь §7.5 НЕ активируется) | НИ ОДНОЙ записи (Outcome 3: execution_blocked с причиной и якорями инцидента; состояние незавершённых order/fill СОХРАНЯЕТСЯ; fill НЕ вуалируется, НЕ ack-ится; RESET-исход НЕ фабрикуется; E4 доставку НЕ возобновляет — §4.1) | **Outcome 3 — ЕДИНСТВЕННЫЙ исход v1 (РАТИФИЦИРОВАНО ED-29 — PHASE 1.7); альтернативы [ОТЛОЖЕНО/DEFERRED] за пределы v1 (§7.5)** |
| E5 | новая эпоха (anchor == notice.state_version_after; confirmed == "OPEN"; epoch_floor продвинут) | reset-записи есть/нет (несимметричные ветки §7.1/§7.2) | VPM RESET ЗАВЕРШЁН (штатный post-reset анализ — реестры очищены reset_ephemeral [ФАКТ manager.py:166-176]) | не требуется для самого RESET; филлы old-epoch классифицируются по E1-E3/E6 (реконструкция при E2 — ТРЕБУЕТСЯ РОВНО как в pre-reset случае) | §7.1 late-ack перепроверки; для каждого old-epoch филла — СОВМЕСТНОЕ доказательство (реестры ПОСЛЕ reset_ephemeral пусты ⇒ PJ-инспекция обязательна; при E2 — полная последовательность §6.7) | по суб-классификации: E1 → fill_voided; E2 → только после успешной реконструкции fill_applied; E3-после-reset невозможен (реестры очищены); иначе НИ ОДНОЙ | §7.1 late-ack; филлы — по E1-E3/E6 |
| E6 | любой | PJ недоступен / verify_continuity/verify_record падают / несколько переходов одного decision / якоря противоречивы / публичные свидетельства реконструкции противоречивы (вкл. прерванный проход §3.3 п.4-б) | согласованность НЕПОКАЗУЕМА | проход НЕ инициируется по противоречивым свидетельствам; если прерванный проход создал противоречивость — повтор ТОЛЬКО по решению владельца [ПРЕДЛОЖЕНИЕ, ED-30] | невозможна | НИ ОДНОЙ записи | Outcome 3 (§6.5) |

**Критический инвариант (PHASE 1.4; INV-21):** matching
PositionTransition в PJ НИКОГДА не достаточен сам по себе для append
H7.5 `fill_applied`, пока операционное состояние VPM может быть
незавершённым (состояния E2/E4). Итоговый протокол обеспечивает ОБА
условия ОДНОВРЕМЕННО: (1) исторический переход существует и совпадает
(журнал + identity-якоря); (2) операционное состояние VPM
реконструировано (`vpm.recover()` при E2) и верифицировано публичными
API. Прежняя формулировка PHASE 1.3 «Outcome 1 (по PJ-переходу)» для
E2 ЧИТАЕТСЯ ТОЛЬКО в этой редакции: PJ-переход — необходимое, но НЕ
достаточное условие ack.

Правила: (1) НИ ОДНОЕ решение о VOIDED не принимается без классификации
по E1-E6; (2) matching PositionTransition в PJ НИКОГДА не трактуется
как доказательство неприменения только потому, что реестры пусты
(E2); (3) fill_voided НИКОГДА не пишется поверх существующего или
неоднозначного PositionTransition; (4) glue НИКОГДА не «дочищает»
реестры/состояние VPM (приватные внутренности не читаются, публичные
мутации вне apply/on_reset не существуют; реконструкция — РОВНО
публичным `vpm.recover()`); (5) повторный apply не
выполняется ни в одном состоянии [ФАКТ guard 4b]; (6) (PHASE 1.4)
НИ ОДНОГО ack fill_applied в состоянии E2 без успешной
реконструкции `vpm.recover()` + перепроверки (INV-21; §6.7).

### 6.3. Outcome 1 — переход VPM СУЩЕСТВУЕТ (PHASE 1.4: две ветви — E3 и E2-после-реконструкции)

Общие условия: переход найден (реестры или PJ) и СОВПАДАЕТ по ВСЕМ якорям
(EVENT_ORDERING §3.3 — полный список: rid/execution_run_id/
decision/signal/verdict identity, epoch, state_version, event
anchors, execution_price_sha256, transition kind, transition_sha256,
position_id, applied watermark).
Две ветви (PHASE 1.4):
* **E3 (реестры полны — операционное состояние показуемо):**
  действия: append fill_applied (recovery-ack; fill CREATED→APPLIED;
  ордер FILLED→APPLIED; transition_binding заполняется из
  верифицированного перехода).
* **E2 (реестры пусты, переход только в PJ):** РОВНО
  последовательность §6.7 (ED-30): реконструкция публичным
  `vpm.recover()` + перепроверка публичных API ДО append
  fill_applied; ack по PJ-записи в одиночку ЗАПРЕЩЁН (INV-21).
Затем продолжается RESET-процедура (шаг 3 сводка + шаг 4
vpm.on_reset). Если VPM reset уже был — fill_applied append-ится с
признаком late-recovery (Outcome-1-после-RESET); старо-эпохальное
применение НЕ повторяется (никакого повторного apply [ФАКТ guard 4b]);
при post-reset E2 реконструкция `vpm.recover()` обязательна РОВНО
так же (§6.2 строка E5).

### 6.4. Outcome 2 — перехода НЕТ (верифицировано; PHASE 1.3 — совместное доказательство)

Условия (ВСЕ обязательны; PHASE 1.3: реестры в одиночку НЕ
авторитетны — состояние E1 §6.2; **PHASE 1.5 — E1 разрешена ТОЛЬКО
при полном НЕЗАВИСИМОМ доказательстве отсутствия перехода**):
(а) is_applied==False И
transition_for==None И PJ-инспекция glue (публичное чтение
vpm.journal) НЕ находит перехода для decision_sha256 — СОВМЕСТНО,
независимо от того, выполнялся ли уже vpm.on_reset (окно
append-before-state M3a2 делает пустые реестры недостаточными и ДО
reset); (б) якоря эпохи согласованы: decision
принадлежит old-epoch, reset_version_anchor/эпоха новой эпохи
согласованы с notice [ФАКТ DC-2]; (в) watermark-условия: применение
сейчас невозможно (старо-эпохальный сигнал → guard 4 EPOCH_MISMATCH
[ФАКТ]); (г) **(PHASE 1.5) PJ-валидация успешна ПОЛНОСТЬЮ и
НЕЗАВИСИМО: verify_continuity() ВСЕГО PositionJournal успешен; все
необходимые verify_record() успешны; отсутствуют неоднозначные или
противоречивые записи (несколько кандидатов одного decision,
конфликтные якоря — исключены).** Если отказ VPM-recovery связан с
дефектом PJ, который НЕ позволяет выполнить эти проверки,
классификация E1 ЗАПРЕЩЕНА: состояние E6 → Outcome 3 (§6.2 E6;
§6.5). Неудача VPM-recovery НИКОГДА не трактуется САМА ПО СЕБЕ как
доказательство применения или неприменения каждого FILLED-ордера:
доказательство строится ТОЛЬКО перечисленными выше независимыми
проверками (ARCH §12.6 сц.34-35).
Действия: fill_voided с ЗАПИСЬЮ ПРИЧИНЫ И ДОКАЗАТЕЛЬСТВ (payload:
какие проверки выполнены: is_applied/transition_for/PJ-инспекция
(СОВМЕСТНО — состояние E1 §6.2), reset-якоря, digest PJ
(digest()/digest_for(rid) [ФАКТ journal.py:149-159]));
ордер заморожен FILLED (§LIFECYCLE 1.3); затем штатное продолжение
RESET (reset_cancelled, шаг 4-6). Запрещено: fill_voided поверх
существующего/неоднозначного PositionTransition (E2/E4/E6 — §6.5).

### 6.5. Outcome 3 — VPM-состояние непоказуемо/несогласовано

Триггеры: PJ-запись перехода найдена, но якоря НЕ совпали; реестр
есть — PJ-записи нет (дефект PJ); PJ недоступен / verify_continuity()
ВСЕГО журнала падает; несколько переходов одного decision (неоднозначность);
конфликтный confirm; окно append-before-state RESET-пути —
reset-записи в PJ при незавершённом reset-состоянии (состояние E4 §6.2;
M6a) — Outcome 3 — **ЕДИНСТВЕННОЕ поведение v1 (РАТИФИЦИРОВАНО ED-29 —
PHASE 1.7: НИ re-delivery, НИ реконструкция через VPM recover НЕ
разрешены; ОБЕ альтернативы [ОТЛОЖЕНО/DEFERRED] за пределы v1 —
§7.5; PHASE 1.6: в том
числе в recovery-сессии, где глобальный проход был запущен другим
состоянием E2 и физически replay-ил reset-записи данного экземпляра —
технический replay НЕ меняет классификацию E4 и НЕ разрешает E4;
§3.3.1 шаг 10); любые другие состояния,
когда согласованность не доказуема (E6 §6.2); **PHASE 1.4 (§9 п.15):
K2a-реконструкция не удалась, недоступна или её публичные результаты
несогласованны (recovery_status != RECOVERED / UNRECOVERED;
is_applied/transition_for не экспонируют переход после прохода;
watermark-расхождение после прохода; прерванный проход с
противоречивыми публичными свидетельствами).**
Действия: EXECUTION_BLOCKED (fail-closed-инцидент; запись
execution_blocked с якорями инцидента); fill НЕ вуалируется
автоматически; повторный apply НЕ выполняется; ни один журнал НЕ
«чинится» молча; никакой автоматической повторной реконструкции
(§3.3 п.4); обязательное разрешение владельцем (прецедент
N-10-запрета молчаливой поправки [ФАКТ DC-9]).

### 6.6. Свойства протокола исходов

* Идемпотентность: повторное применение того же Outcome-1-ack
  (тот же transition_binding) — no-op (LIFECYCLE §3); повторный
  Outcome-2-void того же филла — no-op (запись уже есть).
* Никакого слепого reapply: повторный apply() того же decision —
  PositionStateError [ФАКТ guard 4b], не успешный replay (§6.8
  задания PHASE 1).
* Никакой молчаливой починки: каждый исход журналируется; Outcome 3
  требует владельца.
* Приоритет RESET сохраняется: Outcome-инспекция — ЧАСТЬ шага 3
  RESET-протокола (§5.1), выполняется ДО vpm.on_reset (когда реестры
  ещё валидны как ЧАСТЬ совместного доказательства §6.2 — PHASE 1.3:
  реестры в одиночку НЕ авторитетны из-за окна append-before-state
  M3a2); несимметричные случаи — §7.
* **[PHASE 1.2 / INV-18]** RESET не перезаписывает историю применений
  VPM: решение о филле — только по фактическому состоянию VPM/PJ
  (Outcome-инспекция), никогда — по отсутствию ack; факт применения,
  установленный Outcome 1, фиксируется late-recovery fill_applied и
  остаётся в журналах; никакая RESET-запись не «перекрывает» переход
  PJ (переходы PJ неизменяемы и не удаляются [ФАКТ DC-2(б);
  append-only]).

### 6.7. K2a: ОБЯЗАТЕЛЬНАЯ последовательность реконструкции VPM до ack (PHASE 1.4, Correction A; [РАТИФИЦИРОВАНО ED-30 — PHASE 1.7])

**Проблема.** Состояние E2 (переход в PJ, реестры пусты) — окно
append-before-state VPM [ФАКТ manager.py:995-1008/1058-1068]: append
`_journal_transition()` завершён, но мутации state_registry/
transition_map/slot/applied НЕ завершены. Matching PJ-запись
доказывает ТОЛЬКО факт журналирования перехода, но НЕ доказывает
завершения операционной мутации VPM. Ack fill_applied в этом окне БЕЗ
реконструкции оставил бы APPLIED-ордер при операционно «пустом» VPM:
(а) пред-чек is_applied()==False противоречил бы ack;
(б) EXG-4 (applied_watermark согласован с APPLIED-ордерами) провалился
бы [ФАКТ applied не двигался]; (в) guard-4-дедуп VPM (state-registry)
НЕ сработал бы при повторной подаче того же решения — риск двойного
apply [ФАКТ manager.py:695-711]. Поэтому прежнее правило PHASE 1.3
«переход в PJ + verify якорей → append fill_applied» НЕПОЛНО и
заменено РОВНО следующей последовательностью.

**Роль glue/движка:** шаги 3 выполняет GLUE (движок H7.5 НЕ вызывает
vpm.recover() — BOUNDARIES §2.1); движок потребляет публичные read-
результаты (PositionStateSource ED-21; vpm.journal glue-чтение) и
выполняет шаги 4-7 (verify + append fill_applied в СВОЁМ EJ).

**РОВНО семь шагов (нормативный порядок; пропуск или перестановка —
протокольное нарушение):**

```
Шаг 1  ДЕТЕКЦИЯ E2: совместная инспекция (§6.2) —
       is_applied(rid, decision)==False И transition_for(rid,
       decision)==None И публичное чтение vpm.journal (glue) находит
       РОВНО ОДНУ запись kind="transition" с matching decision
       identity для филла.
Шаг 2  ВЕРИФИКАЦИЯ ЖУРНАЛА/ИДЕНТИЧНОСТИ (точный API PHASE 1.5;
       РОВНО следующая последовательность):
       (а) glue получает публичную выборку через vpm.journal.
       all_records() ИЛИ journal_for(rid) [ФАКТ journal.py:125-134];
       (б) выполняет vpm.journal.verify_continuity() — БЕЗ
       аргументов; проверяется непрерывность record_index ВСЕГО
       журнала; выборка НЕ является отдельным объектом проверки
       непрерывности (проверка «непрерывности выборки» невозможна
       на принятом API) [ФАКТ journal.py:186-195];
       (в) выполняет vpm.journal.verify_record(record) для КАЖДОЙ
       найденной записи перехода [ФАКТ journal.py:161-172];
       (г) проверяет КОЛИЧЕСТВО кандидатов (РОВНО ОДНА запись
       kind="transition" с matching decision identity для филла)
       и полную identity-связку перехода с FILLED-ордером
       (EVENT_ORDERING §3.3 — rid/execution_run_id/decision/signal/
       verdict identity, epoch, state_version, event anchors,
       execution_price_sha256, kind).
       Любое расхождение на любом подпункте → Outcome 3 (§6.5).
Шаг 3  РЕКОНСТРУКЦИЯ: glue выполняет публичный
       VirtualPositionManager.recover() — PHASE 1.7 (кардинальность):
       МАКСИМУМ ОДИН проход на recovery-сессию (РОВНО ОДИН, если
       проход выполняется — триггер ≥1 E2; НОЛЬ при отсутствии E2;
       per-ордерный — ЗАПРЕЩЁН; §3.3 п.1/§3.3.1).
       Движок H7.5 vpm.recover() НЕ вызывает.
Шаг 4  VERIFY СТАТУСА РЕКОНСТРУКЦИИ: vpm.recovery_status ==
       RECOVERED (публичное свойство [ФАКТ manager.py:274-279]);
       UNRECOVERED/RECOVERED_EMPTY/исключение/противоречивые
       публичные свидетельства → Outcome 3 (§9 п.15).
Шаг 5  VERIFY ЭКСПОНАЖА ПЕРЕХОДА: is_applied(rid, decision)==True И
       transition_for(rid, decision) возвращает переход, identity-
       равный PJ-записи шага 1 (transition_sha256/as_dict-сверка)
       [ФАКТ manager.py:1315-1373/1581-1583 — replay state-changing
       переходов занимает state_registry/transition_map].
Шаг 6  VERIFY ВСЕХ ЯКОРЕЙ/WATERMARK'ОВ: полный список EVENT_ORDERING
       §3.3 над реконструированным состоянием: transition_to_fill
       lineage; applied_watermark(rid) == (S.epoch,
       S.state_version_after) [ФАКТ replay восстанавливает applied
       из payload НЕЗАВИСИМО]; confirmed_watermark(rid) согласован с
       EJ-цепочкой delivered-событий; позиционные view-якоря (§4.7)
       согласованы.
Шаг 7  ACK: ТОЛЬКО после шагов 1-6 без единого отказа — append
       fill_applied (recovery; FILLED→APPLIED; transition_binding из
       верифицированного перехода). Любой отказ ЛЮБОГО шага →
       Outcome 3 EXECUTION_BLOCKED: НЕТ fill_applied; НЕТ fill_voided;
       НЕТ второго apply(); НЕТ приватной мутации VPM; НЕТ
       автоматической повторной реконструкции (повтор — только по
       решению владельца, §3.3 п.4).
```

**Гарантия реконструкции [ФАКТ — почему BLOCKED-квадрант не
требуется]:** публичный vpm.recover() VPM (PD-13) детерминированно
воспроизводит операционное состояние из СОБСТВЕННОГО журнала:
`_replay_transition` ре-верифицирует transition_sha256 fail-closed
конструктором, восстанавливает ОБА watermark'а и якорь НЕЗАВИСИМО из
watermark_after payload, занимает state_registry/transition_map и
реконструирует slot-состояния; любой дефект журнала → UNRECOVERED без
частичного восстановления [ФАКТ manager.py:1315-1373/1540-1669].
Следовательно, безопасный поддерживаемый путь реконструкции
СУЩЕСТВУЕТ на принятом API; K2a НЕ помечается [БЛОКИРОВАНО]. Сама
семь-шаговая последовательность (в т.ч. обязательность реконструкции
перед ack) — [РАТИФИЦИРОВАНО ED-30 — PHASE 1.7]: протокол действует
как единый пакет с Outcome 3-фоллбэком, и НИ ОДИН ack не выполняется
без неё (INV-21 — норма проекта).

**Если публичный vpm.recover() НЕ мог бы безопасно обеспечить гарантию
(гипотетический отказ-анализ; для полноты):** тогда K2a был бы
помечен [БЛОКИРОВАНО/BLOCKED] с точным объяснением (ack невозможен
без реконструкции; реконструкция невозможна без публичного API; без
изобретения per-instrument/вспомогательных механизмов и без
приватного доступа). На принятом базлайне `102c9c39…` этот случай НЕ
реализуется: гарантия существует [ФАКТ выше].

**Взаимодействие с RESET (порядок шагов §5.1):** Outcome-инспекция
(вкл. полную последовательность §6.7 при E2) выполняется ДО
vpm.on_reset (шаг 3 RESET-протокола); glue НЕ вызывает vpm.on_reset
до завершения ack/blocked-разрешения всех незавершённых филлов —
после vpm.on_reset реестры очищаются reset_ephemeral [ФАКТ
manager.py:166-176] и E2-верификация возможна ТОЛЬКО через
реконструкцию (§6.2 строка E5 — реконструкция обязательна РОВНО так
же).

## 7. RESET-согласование при несимметричных сбоях и восстановлении с реинжекцией журнала (ED-25; PHASE 1.3: «рестарт» уточнён — Correction D)

### 7.1. VPM reset СУЩЕСТВУЕТ; EJ reset-ack ОТСУТСТВУЕТ

Возможные причины: api-RESET владельца вне потока событий; дефект
порядка glue; сбой RK1b (шаг 4 выполнен, шаги 2-3 не записаны).
Детекция при recovery/verify: публичные признаки VPM-сброса
(reset_version_anchor(rid) == notice.state_version_after; confirmed ==
"OPEN" новой эпохи; epoch_floor продвинут [ФАКТ manager.py:1697-1719])
при отсутствии в EJ reset_cancelled для этого (rid, epoch).
Действия (late acknowledgment): (1) для КАЖДОГО old-epoch ордера —
ретро-выполнение шагов 2-3: PENDING → CANCELLED(RESET) сейчас;
филлы CREATED-без-ack — Outcome-инспекция §6 по шести-состояному
протоколу §6.2 (реестры пусты после reset_ephemeral [ФАКТ
manager.py:166-176] — PJ-инспекция glue обязательна для РОВНО КАЖДОГО
филла, не только post-reset); (2) append reset_cancelled с
trigger=late_ack_after_vpm_reset и полным перечнем; (3) verify (шаг 5);
расхождение → blocked. Протокол НЕ дублирует vpm.on_reset (повтор
notice — no-op+observation [ФАКТ manager.py:1129-1148]; если полный
сброс ещё не выполнялся в этой VPM-эпохе — glue выполняет его
штатно).

### 7.2. EJ reset-записи СУЩЕСТВУЮТ; VPM reset ОТСУТСТВУЕТ

Возможная причина: RK1 (сбой после шагов 2-3 до vpm.on_reset) при
in-memory VPM без сброса. Детекция: EJ reset_cancelled для (rid,
epoch_after) есть; публичные признаки VPM: reset_version_anchor прежний/
None, epoch_floor == старой эпохе. Действия: glue доставляет ResetNotice
повторно → vpm.on_reset выполняет ПЕРВЫЙ полный сброс (повтор notice
после этого — no-op+observation [ФАКТ]); далее шаг 5 verify. EJ-записи
шагов 2-3 НЕ дублируются (идемпотентность §5.2/§6.6); расхождение
после verify → blocked.

### 7.3. Восстановление при пересоздании движка с реинжекцией непустого ExecutionJournal (общий алгоритм; ПЕРЕИМЕНОВАНО PHASE 1.3 — Correction D)

**Граница восстановления (Correction D; §10): «рестарт» прежней
редакции читался как «рестарт ОС-процесса» — это НЕВЕРНО для v1:
in-memory ExecutionJournal НЕ переживает завершение процесса (§10;
PD-13-зеркало [ФАКТ]). Настоящий алгоритм покрывает РОВНО ДВА
в-скоупе случая: (L1) прерывание/исключение В ТОМ ЖЕ ПРОЦЕССЕ при
живых объектах журналов; (L2) пересоздание объекта движка с РОВНО ТОЙ
ЖЕ реинжекцией журнала [ПРЕДЛОЖЕНИЕ — поддерживается предлагаемым
API ExecutionEngine.recover() + реинжекцией glue; §3.1 п.4]. Случай (L3) «рестарт
ОС-процесса с непустым журналом» НЕВОЗМОЖЕН в v1 — in-memory журналы
теряются; durable-восстановление — [ОТЛОЖЕНО/DEFERRED] H7.6 (§10).
Важно: PJ VPM — ТОЖЕ in-memory [ФАКТ PD-13] — при (L3) теряется
ОДНОВРЕМЕННО с EJ; никакой кросс-журнальной реконструкции из «сохранившегося
журнала» при рестарте процесса не существует.

1. ExecutionEngine.recover() — replay ТОЛЬКО собственного EJ (§3.1; реинжекция — glue).
2. Кросс-журнальный гейт EXG-1…EXG-6 (§4).
3. RESET-сверка: для каждой эпохи EJ, где есть reset-записи —
   сверка с публичными VPM-признаками сброса; каждая из
   несимметричных веток §7.1/§7.2 выполняется РОВНО один раз
   (идемпотентность по записям журнала).
4. Для каждого FILLED-без-ack — протокол §6 (три исхода; PHASE 1.3:
   шести-состояное доказательство §6.2; PHASE 1.4: при E2 — РОВНО
   последовательность §6.7 с РОВНО ОДНИМ публичным vpm.recover()
   на сессию (§3.3)).
5. Любая непоказуемая согласованность → EXECUTION_BLOCKED (§9).
6. При (L3) — рестарт ОС-процесса: ни ExecutionEngine.recover(), ни
   vpm.recover(), ни EXG невозможны
   (журналов нет); восстановление — [ОТЛОЖЕНО/DEFERRED] H7.6 (§10);
   никакой имитации выжившего журнала (PD-13-запрет «притворных
   восстановлений»).

### 7.4. Сводная матрица несимметричных окон

| Состояние EJ | Состояние VPM (публичные признаки) | Ветка |
|---|---|---|
| reset_cancelled есть | сброс НЕ выполнен (anchor прежний) | §7.2: доставить notice → первый полный reset |
| reset_cancelled отсутствует | сброс ВЫПОЛНЕН (anchor == notice.state_version_after) | §7.1: late-ack шагов 2-3 + PJ-инспекция филлов (§6.2 — шести-состояное доказательство) |
| reset_cancelled есть | сброс выполнен, но якоря РАЗЛИЧАЮТСЯ | Outcome 3: CONFLICTING_RESET-зеркало [ФАКТ manager.py:1150-1167]; blocked |
| **(PHASE 1.3; дополнено PHASE 1.4; PHASE 1.7 — ED-29 ратифицирован в редакции умолчания) reset_cancelled есть/нет; PJ: reset-записи (position_reset_observation ± RESET_CLEARING) для (rid, epoch_after) ЕСТЬ | reset-состояние НЕ ЗАВЕРШЕНО (anchor прежний; confirmed != "OPEN"; epoch_floor старой эпохи) — окно append-before-state RESET-пути (M6a; состояние E4 §6.2) | **Outcome 3 — ЕДИНСТВЕННОЕ поведение v1 (РАТИФИЦИРОВАНО ED-29 — PHASE 1.7): EXECUTION_BLOCKED (владелец; согласованность непоказуема публично; re-delivery создал бы вторую полную reset-последовательность — replay-совместимость НЕ доказана). НИ re-delivery-путь (TOBL-R1(a)), НИ reconstruction публичным `vpm.recover()` (TOBL-R1(b)) НЕ разрешены в v1 — ОБЕ альтернативы [ОТЛОЖЕНО/DEFERRED] за пределы v1 (документация [ФАКТ]-анализа — §7.5) |
| reset-записей нет, old-epoch ордеров нет | любая | НЕТ действий |

### 7.5. M6a: анализ альтернативы «реконструкция RESET публичным vpm.recover()» (PHASE 1.4, Correction C; PHASE 1.7: альтернативы [ОТЛОЖЕНО/DEFERRED] за пределы v1 — ED-29 ратифицирован в редакции умолчания Outcome 3)

**Постановка.** Состояние E4: `position_reset_observation` (и, при
открытой позиции, RESET_CLEARING transition) append-нуты в PJ
[ФАКТ manager.py:1264-1284], но `_apply_reset_state` НЕ выполнен
[ФАКТ :1286-1309] — операционное состояние (epoch/anchor/watermarks/
slots/registries) НЕ сброшено. Умолчательный исход PHASE 1.3 —
Outcome 3 EXECUTION_BLOCKED — СОХРАНЁН (§6.2 строка E4; §6.5;
ED-29). Настоящий раздел документирует [ФАКТ]-анализ того, что
публичный `vpm.recover()` демонстративно обеспечивает полную,
детерминированную и replay-совместимую реконструкцию RESET-состояния
из журнала, и оформляет её КАК ПРЕДЛОЖЕННУЮ альтернативу (НЕ замену
умолчанию), требующую явного решения владельца и доказательств
TOBL-R1(b).

**[ФАКТ] реконструкция RESET replay-механикой VPM (пере-верифицировано
на `102c9c39…`):**
1. `_replay_reset_observation` (не-repeat запись) выставляет
   stream_epoch := epoch_after, reset_version_anchor :=
   state_version_after, reset_seen := True и выполняет
   reset_ephemeral() (confirmed/applied/slots/registries очищены)
   [ФАКТ manager.py:1522-1538] — РОВНО эффект соответствующей части
   `_apply_reset_state` [ФАКТ manager.py:1301-1304]. Repeat-запись —
   no-op (audit-only).
2. Журналированный RESET_CLEARING replay-ится `_replay_transition`:
   конструктор ре-верифицирует transition_sha256; state-changing
   ветка занимает state_registry/transition_map synthetic decision-
   ключом (рекомпутированным детерминированно из payload —
   reset_clearing_decision_key(rid, epoch_after)); слот остаётся FLAT
   (эпоха уже переключена reset-наблюдением) [ФАКТ manager.py:
   1540-1591]. РОВНО эффект ветки cleared_transition `_apply_reset_state`
   [ФАКТ manager.py:1305-1308].
3. НИ ОДНОЙ новой reset-записи НЕ добавляется: vpm.recover() replay-ит
   СУЩЕСТВУЮЩИЕ записи и append-ит ТОЛЬКО position_recovery_completed
   [ФАКТ manager.py:1360-1373] — в отличие от re-delivery notice
   (vpm.on_reset повторно), которая создала бы ВТОРУЮ полную
   reset-последовательность журнала (новая не-repeat observation +
   второй RESET_CLEARING) — именно это возражение против re-delivery
   НЕ применимо к vpm.recover()-реконструкции.
4. Порядок журнала воспроизводим: записи replay-ятся в record_index
   порядке; advance_confirmation/transition-кросс-проверки fail-closed
   отлавливают противоречивые последовательности
   [ФАКТ manager.py:1394-1512].

**Что это даёт (если ратифицировано):** E4 разрешается детерминированно
без вмешательства в приватное состояние и без re-delivery: РОВНО ОДИН
проход vpm.recover() (§3.3 кардинальность) → перепроверка публичных
признаков (recovery_status == RECOVERED; anchor ==
notice.state_version_after; confirmed == "OPEN"; epoch_floor продвинут;
synthetic decision-ключ RESET_CLEARING — читаемый из PJ-записи —
экспонирован transition_for) → далее филлы old-epoch решаются
по E1-E3/E6 над реконструированным состоянием (при E2 — §6.7) →
шаги 2-3/verify RESET-протокола §5.1 продолжаются штатно.

**Что остаётся НЕДоказанным до ратификации (и почему умолчание
сохранено):**
* replay-совместимость НЕИЗМЕННОГО подтверждённого поведения
  подтверждается доказательственным обязательством TOBL-R1(b)
  (эмпирическая проверка: реконструированное состояние ==
  побитово-ожидаемому post-reset состоянию на публичных API;
  включительно: повторные completion-записи НЕ влияют на
  детерминизм; RESET-replay не создаёт synthetic decision-дублей;
  второй vpm.on_reset ПОСЛЕ реконструкции — no-op+observation
  [ФАКТ manager.py:1129-1148]);
* H7.5-сторона: согласование late-ack/reset_cancelled-записей EJ с
  реконструированным состоянием (§7.1-порядок после E4-реконструкции)
  требует отдельной спецификации шагов — включена в ED-29
  (дополнен) как условие ратификации;
* прерывание реконструкции (§3.3 п.4) для E4: позиции
  E4-состояния после прерванного прохода могут быть противоречивы —
  Outcome 3.

**Вердикт (PHASE 1.7 — ратификация ED-29 в редакции умолчания):**
Outcome 3 для E4 — **ЕДИНСТВЕННОЕ действующее поведение v1**
(РАТИФИЦИРОВАНО владельцем — PHASE 1.7; §6.2/§6.5/§7.4). НИ
re-delivery ResetNotice (TOBL-R1(a)), НИ vpm.recover()-реконструкция
(TOBL-R1(b)) НЕ разрешены в v1 — **ОБЕ альтернативы
[ОТЛОЖЕНО/DEFERRED] за пределы v1**; настоящий §7.5 сохраняет
[ФАКТ]-анализ как документацию отложенных путей (НЕ как доступную
опцию v1). НИ одна из них не активируется ни молча, ни E2-проходом.
PHASE 1.6: технический replay reset-записей E4-экземпляра
E2-запущенным глобальным проходом смешанной recovery-сессии НЕ
активирует настоящую альтернативу, НЕ является ратификацией ED-29 и
НЕ разрешает E4 (§3.3.1 шаги 7/10; §6.2 строка E4).

## 8. Восстановление исходных входных объектов apply() (CORRECTION B; ED-22)

**[ПРЕДЛОЖЕНИЕ / PROPOSED ED-22].**

### 8.1. Проблема (§5 задания)

`vpm.apply()` требует ФАКТИЧЕСКИЕ объекты: SignalRecord, RiskVerdict,
ExecutionPrice (guard 1 — isinstance-проверки [ФАКТ manager.py:578-588];
guard 2 — связка пары по полям [ФАКТ manager.py:627-659]). Хеши сами
по себе объекты не реконструируют: signal_sha256/verdict_sha256/
execution_price_sha256 — ТОЛЬКО identity, НЕ данные.
PHASE 1-протокол K1-завершения (§3.2) предполагал повторный apply с
«исходными» объектами, но не определял их источник при recovery.

### 8.2. Option A — journal-contained reconstruction data (основной)

В момент fill_created (Шаг 1 протокола) EJ фиксирует РОВНО
минимальные иммутабельные канонические валидированные данные,
достаточные для реконструкции: payload блока recovery_inputs =
{signal: SignalRecord.as_dict(), verdict: RiskVerdict.as_dict(),
execution_price: ExecutionPrice.as_dict()} [ФАКТ model.py:248;
verdict.py:417; pricing.py:205 — публичные as_dict()]. Данные
доступны в этот момент по построению (glue держит исходные объекты).
Реконструкция при recovery: сборка frozen-объектов из payload
(tuple-поля вердикта — triggered_constraints/not_evaluated_groups/
not_applicable_groups — восстанавливаются как tuple [ФАКТ
verdict.py:186-188/250-260]); конструкторы fail-closed
верифицируют собственные identity-хеши [ФАКТ model.py:169-172
докстринг «SignalRecord с произвольным sha не существует»;
pricing.py §2.2 п.9; verdict identity [ФАКТ gate.py:693-694]] —
объект, отличный от оригинала, НЕ СОБИРАЕТСЯ.
Identity-верификация против родословной ДО apply: signal_sha256 ==
order_created.signal_sha256; decision_sha256 == order_created.
decision_sha256; verdict_sha256 == order_created.verdict_sha256;
парная связка (guard 2-зеркало); fill_sha256 пересчитывается
(execution_price_sha256 входит в identity филла — §4.4 ARCH) и
сверяется с fill_created.fill_sha256. Любое расхождение → Outcome
EXECUTION_BLOCKED (сценарий 13 ARCH §12.2).

### 8.3. Option B — trusted upstream resolver (строго верификационный)

Glue-резолвер достаёт канонические payload'ы из доверенных upstream
журналов ПУБЛИЧНЫМИ API: SignalJournal (kind=signal, payload =
ПОЛНЫЙ signal.as_dict() [ФАКТ interpreter.py:256-259]; уникальность
per (rid, decision_sha256) — ТЗ H.7.1 §8 [ФАКТ interpreter.py:243-253])
и RiskJournal (kind=verdict, payload = ПОЛНЫЙ verdict.as_dict()
[ФАКТ gate.py:447]); запись ищется по signal_sha256/verdict_sha256
родословной ордера; НЕОДНОЗНАЧНОСТЬ (несколько записей) — отказ.
ExecutionPrice — ТОЛЬКО из EJ fill_created payload (origin — provider;
повторный запрос provider'а на recovery ЗАПРЕЩЕН: единственность
детерминированной оценки — PRICE §1.3).
Ограничения: upstream журналы ТОЖЕ in-memory (та же граница честности
§10) — Option B НЕ решает durable-проблему; заводит кросс-слойную
зависимость recovery от чужих журналов, противоречащую прецеденту
AL-2 «восстановление только из собственного журнала» [ФАКТ
audit_ledger/journal.py:77-86] ЕСЛИ использовать её как основной
источник.

### 8.4. Рекомендация — строго определённый гибрид

**Option A — ЕДИНСТВЕННЫЙ основной механизм** (self-sufficiency
собственного журнала; прецедент AL-2; PD-13-зеркало). **Option B —
ОПЦИОНАЛЬНАЯ owner-glue верификация**: резолвер сверяет payload'ы
upstream с EJ payload'ами (побитово по канонической форме); ЛЮБОЕ
расхождение → EXECUTION_BLOCKED (инцидент владельцу); НЕДОСТУПНОСТЬ
резолвера НЕ фатальна (Option A самодостаточен). Ратификация ED-22
обязательна до ТЗ.

### 8.5. Поведение при отказах

| Случай | Исход |
|---|---|
| Объект отсутствует в recovery_inputs (дефект сборки/старый формат журнала) | K1-завершение невозможно: fail-closed EXECUTION_BLOCKED (сценарии 10-12 ARCH §12.2); RESET-путь — Outcome 2/3 §6 |
| Реконструированный объект != родословной (hash mismatch) | отказ ДО apply; EXECUTION_BLOCKED; никакой тихой подмены (сценарий 13) |
| Upstream журналы недоступны (Option B) | НЕ фатально: Option A продолжает; резолвер-расхождение при доступности — blocked |
| EJ fill_created старого формата (без recovery_inputs) | восстановление входов невозможно → Outcome 3 §6.5 (владелец); никакого fallback к «иному источнику данных» |

### 8.6. Детерминизм и целостность

* Детерминированный replay возможен и детерминирован: канонические
  payload'ы (canonical_json [ФАКТ конвенций]) реконструируют объекты
  РОВНО (float-precision JSON round-trip детерминирован;
  tuple/Mapping-нормализация фиксирована); повторный recovery того же
  журнала даёт идентичный результат; конструкторы делают «чужой»
  объект несобираемым.
* Границы домена соблюдены: реконструкция verbatim frozen-объекта
  УЖЕ СДЕЛАННОГО решения не есть генерация сигналов/вердиктов
  (H.6/H.7.1/H.7.2.5-домены не затрагиваются); identity всех трёх
  объектов верифицируется двойно (конструктор + lineage-сверка);
  append-only EJ сохраняется (recovery_inputs — часть payload
  fill_created; record_sha256 покрывает их целиком [ФАКТ-зеркало
  PD-19]).
* Стоимость: рост размера fill_created-записи (три payload'а); на
  identity/order/fill-хеши НЕ влияет (record payload ≠ identity поля
  ордера/филла §4.4 ARCH).

## 9. Fail-closed условия (полный список EXECUTION_BLOCKED)

Движок фиксирует `execution_blocked` (и блокирует протокольные
операции экземпляра) при:

1. расхождении якорей confirm (R §6.5 Outcome 3; EVENT_ORDERING §3.3);
2. PJ-переходе решения без fill_created (нарушение N-12-монополии;
   EXG-3);
3. fill_applied без PJ-перехода (EXG-3);
4. K1-ордере с пропущенным допустимым баром без RESET (§3.2 правило
   по умолчанию);
5. конфликтном confirm (LIFECYCLE §3);
6. несогласованности RESET-верификации (§5.1 шаг 6);
7. дефекте журнала при replay (KA);
8. расхождении execution_config_sha256 при recovery (§3.1 п.4);
9. Outcome 3 §6.5 (непоказуемая применённость/несогласованность VPM
   и EJ перед VOIDED);
10. отказе реконструкции входов apply() (§8.5: missing/mismatch);
11. расхождении резолвера Option B с EJ payload'ами (§8.4);
12. расхождении policy_config_sha256 (§4.7.6 ARCH; ED-21);
13. **(PHASE 1.3, Correction B) УЖЕ ЗАКРЫТОМ окне PENDING-ордера:
    confirmed_watermark(rid) != (S_O.epoch, S_O.state_version_after)
    в момент разрешения ордера — нарушение INV-17b (дефект glue/
    K1-аномалия): НЕТ fill, НЕТ ретроспективной отмены
    (EXECUTION_WINDOW_EXPIRED был бы ложью); ордер заморожен PENDING;
    доказательства сохранены (E §3.1 шаг 2.0-б/§8; LIFECYCLE §1.2/§4;
    ARCH §12.5 сц.7; INV-20);
14. **(PHASE 1.3, Correction C) непоказуемости в окне append-before-state
    VPM: переход в PJ при пустых реестрах с якорями, не проходящими
    verify §3.3, ИЛИ PJ-выборка недоступна/противоречива (состояния
    E4/E6 §6.2; M3a2/M6a) — включая окно RESET-пути (reset-записи в
    PJ при незавершённом reset-состоянии — Outcome 3 — ЕДИНСТВЕННОЕ
    поведение v1: РАТИФИЦИРОВАНО ED-29 — PHASE 1.7 (НИ re-delivery
    ResetNotice, НИ реконструкция RESET через VPM recover НЕ разрешены;
    ОБЕ альтернативы [ОТЛОЖЕНО/DEFERRED] за пределы v1 — §7.5;
    PHASE 1.6: в том числе в смешанной recovery-
    сессии, где глобальный проход был запущен E2, — технический
    replay НЕ разрешает E4 и НЕ активирует ED-29; §3.3.1 шаг 10);
15. **(PHASE 1.4, Correction A/§6.7; уточнён PHASE 1.5) отказе
    реконструкции K2a: публичный
    vpm.recover() не выполнен/завершился исключением/recovery_status !=
    RECOVERED/is_applied-transition_for не экспонируют переход после
    прохода/watermark-расхождение после прохода/прерванный проход с
    противоречивыми публичными свидетельствами (E6) —Outcome 3 для
    всех незавершённых филлов скоупа; НЕТ fill_applied, НЕТ fill_voided,
    НЕТ второго apply, НЕТ автоматической повторной реконструкции
    (повтор — РОВНО ОДИН по явному решению владельца; §3.3 п.4);
    PHASE 1.5: E1-разрешение при отказе VPM-recovery — ТОЛЬКО по
    полному независимому доказательству §6.4 п.(г) (verify_continuity()
    всего PJ + verify_record() + отсутствие противоречий); дефект PJ,
    блокирующий эти проверки, → E6 → Outcome 3 (§6.4).**

Разблокировка — ТОЛЬКО вмешательство владельца (RESET нового
цикла/новый прогон); автоматической разблокировки не существует
(прецедент P-24-модель «снимается только внешним сбросом владельца»
[ФАКТ DC-3]).

## 10. Граница персистентности H.7.6 и РОВНО три уровня восстановления (§6.8 задания — честность; РАСШИРЕНО PHASE 1.3 — Correction D)

### 10.1. Граница in-memory (без изменений)

1. v1 H.7.5 — in-memory (состояние + ExecutionJournal в памяти).
2. In-memory журнал НЕ переживает завершение процесса — заявлено
   явно; никакого «притворного выживания» (PD-13-прецедент [ФАКТ]).
3. Recovery v1 использует ТОЛЬКО доступный/реинжектированный glue
   журнал с валидными записями (§3.1): реинжекция — обязанность
   glue/владельца из внешнего хранилища.
4. Durable restart, write-once файлы, snapshot restoration,
   retention — будущая стадия H.7.6 (прецеденты требований [ФАКТ
   DOWNSTREAM_INTEGRATION §5 H.7.3.4; PD-13]).
5. H.7.5 не предъявляет к H.7.6 требований в этой задаче, КРОМЕ
   наследуемого: экспорт/восстановление ТОЛЬКО через публичные API
   журнала (all_records/verify_*), content_sha256 write-once —
   прецеденты [ФАКТ]; никаких собственных файлов в v1 (N-20).

### 10.2. РОВНО три уровня восстановления (Correction D; §10.2 задания PHASE 1.3)

| Уровень | Определение | Объекты журналов | В скоупе H7.5 v1? | Протокол |
|---|---|---|---|---|
| L1 — прерывание в том же процессе | исключение/прерывание glue В ТОМ ЖЕ процессе; объекты ExecutionJournal и PositionJournal остаются живыми | живы (в памяти) | ДА | §2-§7 (K/M-матрицы; шести-состояное доказательство §6.2; Outcome-протокол §6; при E2 — §6.7 с РОВНО ОДНИМ публичным vpm.recover() на сессию — §3.3); без «притворных восстановлений» — ExecutionEngine.recover() не обязателен, реестры движка консистентны с журналами по построению (append-before-state INV-6; окно M3a2 VPM учитывается §6.2) |
| L2 — пересоздание объекта движка с реинжекцией журнала | новый объект движка + РОВНО ТОТ ЖЕ ExecutionJournal (объект жив или реинжектирован glue) [ПРЕДЛОЖЕНИЕ — поддерживается предлагаемым API ExecutionEngine.recover(); §3.1 п.4] | жив/реинжектирован | ДА ([ПРЕДЛОЖЕНИЕ]) | §7.3: ExecutionEngine.recover() + EXG-1…EXG-6 + RESET-сверка + протокол §6 (при E2 — §6.7 с РОВНО ОДНИМ публичным vpm.recover() на сессию — §3.3); расхождение конфигурации → UNRECOVERED (§3.1 п.4) |
| L3 — рестарт ОС-процесса | завершение процесса операционной системой и запуск нового; in-memory ExecutionJournal И PositionJournal ПОТЕРЯНЫ ОДНОВРЕМЕННО (PD-13 [ФАКТ] — оба in-memory) | потеряны | НЕТ — [ОТЛОЖЕНО/DEFERRED] H7.6 | никакого восстановления в v1; НИКАКОЙ имитации выжившего журнала; ни один сценарий/раздел пакета не постулирует «рестарт процесса с непустым журналом» — все такие формулировки PHASE 1.1/1.2 пере-именованы в L1/L2 (§7.3; E-T21 переименован; ARCH §12.5 сц.13-16) |

Правила: (1) ни один K/M-кейс §2 не трактуется как выживание
журналов через L3; (2) язык «крэш/падение процесса» в протокольных
разделах заменён на «прерывание в том же процессе» (L1) — термин
«процесс упал» допустим ТОЛЬКО в связке с явным выводом «журналы
потеряны → вне v1 (L3)»; (3) durable-механика (сериализация,
файловая запись, snapshot) в H7.5 НЕ проектируется и НЕ изобретается
(§10.1 п.4; §14 ARCH).
