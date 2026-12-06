# SAMSUNG V4 — STAGE H.7.5 (PHASE 1.12: FINAL RATIFICATION STATUS SYNCHRONIZATION)
# ARCHITECTURE_H7_5 — VIRTUAL EXECUTION ENGINE: НАЗНАЧЕНИЕ, ГРАНИЦЫ, ИНВАРИАНТЫ

**Дата:** 2026-12-06 (базовый пакет PHASE 1.8; пакет PHASE 1.9).
ARCHITECTURE ONLY / DOCUMENTATION ONLY —
реализация кода на этой фазе ЗАПРЕЩЕНА (ноль Python, ноль тестов).
**База:** репозиторий `cristal-hub/Samsung-V4-CORE`, ветка `main`,
базлайн-коммит `a66a3d735b5123bd9aff2423a026153a68309458` (= коммит
интеграции владельцем PHASE 1.8; родительский коммит `e7e2fc5e…` —
интеграция PHASE 1.7; дед `9d7bcaf5…` — интеграция PHASE 1.6;
diff `e7e2fc5e…` → `a66a3d7…` = ТОЛЬКО документы пакета H7.5
(шесть файлов: пять документов + SHA256_MANIFEST.txt); НИ ОДИН
принятый файл кода не изменён с `9d7bcaf…`, поэтому ВСЕ ссылки
[ФАКТ] действительны без переинспекции; ключевые [ФАКТ]
(manager.py/journal.py/events.py/dispatcher.py/bar_source.py/
event_loop.py) пере-верифицированы на `9d7bcaf…`). Архитектурные
документы принятых стадий не изменяются.
**Статус (PHASE 1.7):** **OWNER RATIFICATION & FINAL ARCHITECTURE
CONSISTENCY** — финальная архитектурная нормализация на основании
решений владельца. **Все ED-1…ED-31 РАТИФИЦИРОВАНЫ** по
делегированному владельцем техническому решению от 2026-12-05
(исходные ID и трассируемость сохранены; OWNER §0/§2/§3/§3.7);
решены U-4…U-10 (U-4 skip + удаление неиспользуемой причины
ELIGIBLE_BAR_NOT_PROCESSED; U-5 ноль повторных вызовов provider;
U-6 ордера продолжают при suspension H6; U-7 execution_enabled —
обязательное поле immutable ExecutionConfig от composition root,
умолчание False, никаких env/Telegram/скрытого разрешения, смена
config identity при непустом EJ запрещена; U-8 активация EXECUTION
H7.4 — отдельная будущая фаза; U-9 multi-slot selector DEFERRED;
U-10 wall-clock expiry DEFERRED). Обязательные архитектурные
исправления PHASE 1.7: **(6.1 Recovery cardinality)** — устранено
противоречие PHASE 1.6 между «единица кардинальности РОВНО ОДНОГО
глобального vpm.recover()» и шагами 6–7 R §3.3.1: кардинальность —
МАКСИМУМ ОДИН глобальный VPM-проход за recovery-сессию; РОВНО ОДИН
проход при обнаружении хотя бы одного E2; НОЛЬ проходов при
отсутствии E2 независимо от E4; per-ордерный VPM recovery ЗАПРЕЩЁН
(R §3.3 п.1/§3.3.1/§6.7; B §2.1; ROADMAP; §13 INV-22; §15); **(6.2
E2/E4 и EXG)** — три уровня разведены (глобальная целостность EJ/PJ;
глобальный технический VPM replay; per-instance/per-order разрешение
исхода); R §4.1 определены per-rid EXG-результаты
(EXG_RID_PASSED/EXG_RID_FAILED) и общий результат сессии
(SESSION_PASSED/SESSION_FAILED); глобальная целостность обязательна
для всех; после успешного глобального replay каждый rid проходит
собственную проверку; E4 остаётся заблокированным независимо от
RECOVERED, не получает fill_applied/fill_voided/завершённый RESET,
не возобновляет доставку; независимые экземпляры возобновляются
только после собственного EXG-подтверждения; глобальный RECOVERED
НЕ трактуется как доказательство согласованности всех rid; **(6.3
reset_state)** — параметр `reset_state` УДАЛЁН из API blueprint
`ExecutionEngine.recover()` (B §3; ROADMAP §2.2) — параметр не имел
определённого источника/схемы/контракта; H7.5 recover() восстанавливает
РОВНО собственный ExecutionJournal; VPM RESET сверяется только через
определённые публичные API и протоколы; внешний источник состояния НЕ
вводится; **(6.4 PositionTransition)** — добавлен в импорт-белый список
(B §1.2; ED-19 расширен: confirm_fill_applied принимает этот тип;
BOUNDARIES §2.1/§3; EVENT_ORDERING §3.3; AST-гейт — в согласии);
**(6.5 PositionView/multi-slot)** — ED-21/ED-28 согласованы: не более
одного открытого слота на rid; при >1 движок НЕ выбирает произвольный
слот — fail-closed POSITION_VIEW_AMBIGUOUS/EXECUTION_BLOCKED до
вмешательства; multi-slot selector не реализуется в v1 (U-9 DEFERRED);
**(§7 ТЗ H5 TOBL)** — гейт пере-собран БЕЗ круговой зависимости:
Pre-implementation proof (E §5.7.1 — НЕ требует H7.5-движка/журнала)
и Post-implementation integration proof (E §5.7.2 — фактический EJ/PJ/
fill-before-advance/RESET/recovery/равенство); failure-semantics
run(batch)-post-pass определены явно (E §5.7.3: H5 уже обработал весь
батч до post-pass — нельзя утверждать, что H3 остановился на событии
ошибки glue); НИ ОДИН TOBL не помечается PASSED без реального
выполнения тестов; singleton-run equivalence остаётся жёстким гейтом
при использовании; при провале H5 не меняется и неподтверждённый
fallback не включается автоматически; при провале обязательного H5-гейта
группы FILL/integration — BLOCKED до отдельного решения владельца.
**ED-24 ратифицирован:** EVENT_TIME_ABSENT_DECLARED (price_time=None;
time_policy=EVENT_TIME_ABSENT_DECLARED; event_time остаётся исходной
меткой; без фабрикации меток; price_time/time_policy в identity;
price_policy_version фиксирует выбор — P §7). **ED-29 ратифицирован в
редакции умолчания:** для E4 в v1 — только Outcome 3 EXECUTION_BLOCKED;
ни re-delivery ResetNotice, ни реконструкция RESET через VPM recover
не разрешены; обе альтернативы [ОТЛОЖЕНО/DEFERRED] за пределы v1;
E2-запущенный replay E4 не разрешает. Исторические блоки
PHASE 1.1–1.6 ниже сохранены как история; их формулировки
«не ратифицировано/[ВОПРОС ВЛАДЕЛЬЦУ]» superseded PHASE 1.7.
**Статус (PHASE 1.8): FINAL EXG / ED-19 / IMPLEMENTATION GATE
CONSISTENCY** — устранение последних междокументных противоречий
PHASE 1.7. Фаза — ТОЛЬКО документация (ноль Python, ноль тестов;
ни один принятый пакет не изменён; ни один новый ED не введён —
ратификации PHASE 1.7 не пересматриваются). Обязательные исправления
настоящего документа: **(EXG-5/E4, §4 ТЗ PHASE 1.8)** — противоречие
между «EXG-5: незавершённые K1/K2 — только через §3.2» и
§4.1/ED-29 устранено в R §4: EXG-5 разведён на (A) обычный
незавершённый K1/K2 (разрешение только через определённый
recovery-протокол) и (B) E4 — ДОПУСТИМЫЙ ТЕРМИНАЛЬНЫЙ fail-closed
исход (Outcome 3 EXECUTION_BLOCKED; сохранение незавершённых записей
EJ/PJ; НИ fill_applied, НИ fill_voided, НИ повторного apply, НИ
повторной доставки ResetNotice, НИ отдельного VPM recover;
E2-запущенный replay НЕ авторизует; execution_blocked с причиной и
якорями; доставка rid НЕ возобновляется); **(EXG_RID_PASSED, §4.2 ТЗ)**
— уточнено: НЕ означает исполнения всех ордеров/применения всех
филлов/восстановления E4/разрешения доставки E4; ожидаемая блокировка
E4 НЕ превращается в EXG_RID_FAILED; E4-rid может иметь
EXG_RID_PASSED как доказательство согласованности сохранённого
blocked-состояния; EXG_RID_FAILED — только настоящий дефект; новых
journal kind'ов нет (N-20); **(SESSION_PASSED/SESSION_FAILED,
§4.3 ТЗ)** — SESSION_PASSED возможен при смешанной сессии (E2
реконструирован; E4 остаётся EXECUTION_BLOCKED; глобальные журналы
целостны; независимые rid проходят собственный EXG; доставка
возобновляется только для разрешённых независимых rid); SESSION_FAILED
— только при настоящем дефекте; при нарушении глобальной целостности
частичного возобновления нет; **(сценарная матрица, §4.4 ТЗ)** —
новая §12.8 (8 случаев, сц.51-58): различение ожидаемой блокировки и
дефекта согласованности; **(гейты, §5 ТЗ)** — ROADMAP §4 явно разведён:
GATE-2 PRE (TOBL-H5-1…9; до реализации; без H7.5-движка/EJ; провал
блокирует СТАРТ FILL/integration-реализации) и GATE-9 POST
(TOBL-PI-1…4; после реализации; фактические EJ/PJ; обязательный гейт
интеграционной приёмки; НЕ prerequisite старта реализации); U-2
открыт до фактического выполнения Pre-implementation proof; ни один
TOBL не PASSED без реальных тестов; **(ED-19, §3 ТЗ)** — строка
OWNER §2 синхронизирована дословно с актуальным whitelist B §1.2
(восемь позиций вкл. PositionTransition; запрет VirtualPositionManager
и virtual_position.manager сохранён). Итоговый статус пакета:
**READY FOR FINAL ARCHITECTURE AUDIT — H7.5 PHASE 1.8** (НЕ разрешает
реализацию Python; реализация — отдельное ТЗ после аудита).
Исторические блоки PHASE 1.1–1.7 ниже сохранены как история.
**Статус (PHASE 1.9): FINAL ROADMAP STATUS AND ED-29 ALIGNMENT** —
документальная актуализация рабочей дорожной карты после PHASE 1.8.
Фаза — ТОЛЬКО документация (ратификация ED-1…ED-31 не
пересматривается; ни один принятый пакет не изменён; семантика
EXG-5/EXG_RID_PASSED/SESSION_PASSED/SESSION_FAILED и определения
GATE-2 PRE/GATE-9 POST не меняются). Настоящий документ дополнен
ТОЛЬКО короткой ссылкой на актуальную норму ED-29 в §10:
историческая формулировка PHASE 1.3-1.4 «две опциональные
альтернативы — ТОЛЬКО по решению владельца» не переписана;
актуальная норма — ED-29 ратифицирован PHASE 1.7 в редакции
умолчания: Outcome 3 EXECUTION_BLOCKED — ЕДИНСТВЕННОЕ поведение v1;
ОБЕ альтернативы [ОТЛОЖЕНО/DEFERRED] за пределы v1. Итоговый статус
пакета: **READY FOR FINAL ARCHITECTURE AUDIT — H7.5 PHASE 1.9** (НЕ
разрешает реализацию Python; решение о переходе к реализации
принимает владелец после независимого аудита пакета).
**Статус (PHASE 1.5):** настоящий пакет — точность Recovery API и
границы recovery-сессии, выявленные аудитом владельца PHASE 1.4:
(A) **Correction A — точная семантика PositionJournal.verify_continuity()
и verify_record(record) [ФАКТ journal.py:161-195, пере-верифицировано
на `102c9c39…`]:** `verify_continuity()` вызывается БЕЗ аргументов и
проверяет непрерывность record_index ВСЕГО журнала; проверка
непрерывности произвольной выборки НЕ поддерживается;
`verify_record(record)` проверяет record_sha256 ОДНОЙ записи; все
формулировки «verify_continuity на/по выборке» ИСПРАВЛЕНЫ
(R §6.7 шаг 2 — нормативная последовательность: публичная выборка
all_records()/journal_for(rid) → verify_continuity() всего PJ →
verify_record(record) найденных записей → количество кандидатов +
полная identity-связка с FILLED-ордером → любое расхождение →
Outcome 3); семь шагов K2a §6.7 СОХРАНЕНЫ; (B) **Correction B —
формальное определение recovery-сессии (R §3.3.1)**: сессия —
единица кардинальности РОВНО ОДНОГО глобального VPM-прохода;
нормативный порядок из девяти шагов (остановка доставки →
ExecutionEngine.recover() → сбор полного набора → классификация
E1-E6 → РОВНО ОДИН vpm.recover() при E2/E4 → перепроверка →
EXG-гейт → завершение после допустимого исхода КАЖДОГО
незавершённого ордера → возобновление доставки только для
проверенных экземпляров); запрещены per-ордерный VPM-recovery,
«профилактический» проход, автоматический повтор, новая сессия до
завершения предыдущей; повторный проход — только по новым
доказательствам после завершённой сессии или по решению владельца;
(C) **Correction C — уточнение E1 при неудачном VPM-recovery
(R §6.4 п.г)**: E1 разрешена ТОЛЬКО при полном независимом
доказательстве отсутствия перехода (verify_continuity() всего PJ
успешен + все verify_record() успешны + нет противоречивых записей);
дефект PJ, блокирующий эти проверки, → E6 → Outcome 3; неудача
VPM-recovery НИКОГДА не трактуется сама по себе как доказательство
применения/неприменения; новая сценарная матрица — §12.6 (11
случаев); (D) **Correction D — кросс-документная согласованность**
семи документов (все ссылки/формулировки сверены с реальным
публичным API; базлайн-ссылки обновлены на `102c9c39…`).
**Статус (PHASE 1.6):** устранено противоречие PHASE 1.5 между общим
порядком recovery-сессии (R §3.3.1 шаг 5 — «детекция E2/E4 запускает
РОВНО ОДИН глобальный проход») и специальной RESET-политикой (R §6.2
строка E4 — «реконструкция по умолчанию НЕ выполняется; только
ратифицированный ED-29»; оба правила не могли быть нормативными
ОДНОВРЕМЕННО). (A) **Correction A — раздельная авторизация E2 и E4:**
глобальный VPM-проход авторизуется РОВНО детекцией E2; детекция
ТОЛЬКО E4 проход НЕ запускает — E4 остаётся Outcome 3
EXECUTION_BLOCKED по умолчанию (ED-29), а vpm.recover()-реконструкция
для E4 — [ПРЕДЛОЖЕНИЕ ED-29 + TOBL-R1(b); ЯВНАЯ ратификация владельца;
НЕ одобрена по умолчанию; НЕ активируется E2-проходом]; никакой
автоматической реконструкции RESET/повторной доставки ResetNotice/
автоматических VOIDED/fill_applied при неоднозначности; (B)
**Correction B — R §3.3.1 пере-писан: РОВНО ДВЕНАДЦАТЬ нормативных
шагов** (остановка доставки → ExecutionEngine.recover() → сбор
полного набора → инспекция полного PositionJournal + классификация
E1-E6 → РАЗДЕЛЬНАЯ идентификация E2 и E4 → РОВНО ОДИН
vpm.recover() ТОЛЬКО при ≥1 E2 → при ОТСУТСТВИИ E2 проход НЕ
выполняется ни при каких E4 → перепроверка E2-свидетельств публичными
API → разрешение E2-ордеров ТОЛЬКО после их индивидуальной полной
перепроверки → E4 остаётся EXECUTION_BLOCKED НЕЗАВИСИМО от
E2-запущенного технического replay → EXG-гейт → завершение/возобновление
доставки только ЯВНО допущенных экземпляров); (C) **Correction C —
смешанная сессия E2+E4:** различаются (i) глобальный технический
replay (проход глобален [ФАКТ manager.py:1315-1373] и физически
replay-ит и E4-записи), (ii) пер-экземплярная авторизация
восстановления (E2; для E4 — ТОЛЬКО ратифицированный ED-29) и (iii)
пер-ордерная авторизация исхода (только после собственной полной
перепроверки §6.7/§6.4); recovery_status == RECOVERED — статус VPM,
НЕ доказательство согласованности КАЖДОГО экземпляра [ФАКТ
manager.py:274-279: RECOVERY_CONSISTENCY_PASSED — внешняя резолюция
гейта, НЕ статус VPM]; ни один E4-ордер не получает
fill_applied/fill_voided/завершённый RESET-исход «потому что RECOVERED»;
новая сценарная матрица — §12.7 (11 случаев, сц.40-50); (D)
**Correction D — кросс-документная согласованность** семи документов
(все формулировки E2/E4/vpm.recover()/recovery session/ED-29/TOBL-R1/
RECOVERED/EXECUTION_BLOCKED сверены; «детекция E2/E4» исправлена на
«детекция E2» в нормативных местах; базлайн-ссылки обновлены на
`d7056498…`); OWNER: ED-29 уточнён, ED-31(B) дополнен (двенадцать
шагов), U-19/U-21 дополнены, §3.6 — сводка PHASE 1.6.
**Статус (PHASE 1.4):** коррекция порядка
восстановления/подтверждения (VPM recovery reconstruction and
acknowledgement order), выявленная аудитом владельца PHASE 1.3:
(A) **Correction A — K2a обязан реконструировать операционное
состояние VPM ДО ack:** matching PositionTransition в PJ доказывает
только журналирование, но не завершение операционных мутаций VPM
[ФАКТ manager.py:995-1008/1058-1068]; введена РОВНО семи-шаговая
последовательность K2a (детекция E2 → верификация PJ/identity →
публичный `vpm.recover()` → verify recovery_status == RECOVERED →
verify is_applied/transition_for → verify якорей/watermark'ов →
ТОЛЬКО ТОГДА fill_applied; отказ → Outcome 3) [ПРЕДЛОЖЕНИЕ ED-30;
R §6.7]; новый инвариант INV-21; [ФАКТ]: публичный recover() VPM
(PD-13) детерминированно реконструирует операционное состояние из
собственного журнала (state_registry/transition_map/slots/watermarks;
дефект журнала → UNRECOVERED fail-closed) [ФАКТ manager.py:1315-1373/
1540-1669] — безопасный поддерживаемый путь существует (K2a НЕ
[БЛОКИРОВАНО]); (B) **Correction B — скоуп/кардинальность
восстановления:** два РАЗНЫХ метода — `ExecutionEngine.recover()`
(replay собственного EJ) и `VirtualPositionManager.recover()` (replay
собственного PJ; glue-шаг) — квалифицируются в КАЖДОМ нормативном
шаге (не-квалифицированное «recover()» запрещено; R §3.1 п.5/§3.3);
VPM-проход — ГЛОБАЛЬНЫЙ (все rid/все переходы; без аргументов [ФАКТ
manager.py:1315-1373]), РОВНО ОДИН на recovery-сессию, НЕ per-order;
успех → RECOVERED + position_recovery_completed per rid [ФАКТ];
повторы state-идемпотентны, append-НЕидемпотентны — recovery-цикл
запрещён; прерывание: PositionStateError → manager-wide UNRECOVERED
[ФАКТ]; иное прерывание → публичные свидетельства могут быть
противоречивы → E6 → Outcome 3 (R §3.3); (C) **Correction C — M6a/RESET:**
безопасный умолчательный исход Outcome 3 СОХРАНЁН; [ФАКТ]-анализ:
`vpm.recover()` детерминированно реконструирует RESET-состояние из
position_reset_observation ± RESET_CLEARING БЕЗ новых reset-записей
(re-delivery-возражение к реконструкции НЕ применимо) [ФАКТ
manager.py:1522-1538/1590-1591/1285-1309] — оформлено КАК
ПРЕДЛОЖЕННАЯ альтернатива (ED-29 дополнен; TOBL-R1(b); ВОПРОС
ВЛАДЕЛЬЦУ; R §7.5), НЕ как замена умолчанию; (D) **Correction D —
шести-состояная таблица R §6.2 дополнена обязательными колонками**
(что доказывают свидетельства; требуется ли/разрешена ли VPM-
реконструкция; какие публичные API перепроверяются после; разрешены
ли fill_applied/fill_voided); новая сценарная матрица — §12.5
(28 случаев в требуемом формате).
**Статус (PHASE 1.3):** настоящий пакет — исправление кросс-документных
и recovery-несогласованностей, выявленных аудитом владельца PHASE 1.2:
(A) мульти-инструментальное противоречие — watermark VPM НЕ имеет
измерения инструмента [ФАКТ manager.py:432-433/1709-1719], окно ED-27
действует в скоупе rid ⇒ НЕ БОЛЕЕ ОДНОГО outstanding-ордера на rid;
два PENDING-ордера разных инструментов одного rid невозможны; один
BAR_CLOSED (РОВНО один instrument_id [ФАКТ events.py:197-199]) может
квалифицировать НЕ БОЛЕЕ ОДНОГО ордера — утверждение E §6.2
«несколько ордеров разных инструментов могут квалифицировать один
бар» СНЯТО (E §1.4/§6.2; LIFECYCLE §5 п.6 пере-формулирован; ED-5
пере-формулирован); мульти-инструментальный FILL в рамках одного rid —
[БЛОКИРОВАНО] (Outcome B §1.4 E-документа); композиционный контракт
«один инструмент на runtime_instance_id» — [ПРЕДЛОЖЕНИЕ ED-28;
ВОПРОС ВЛАДЕЛЬЦУ] — НЕ выбирается молча; (B) разграничены ШТАТНОЕ
истечение окна и УЖЕ ЗАКРЫТОЕ окно: закрытое окно (confirmed !=
S-якоря у PENDING-ордера) — дефект протокола (INV-17b) →
execution_blocked; НИКАКОГО fill, НИКАКОЙ ретроспективной отмены с
причиной EXECUTION_WINDOW_EXPIRED (E §3.1 шаг 2.0-б/§8; LIFECYCLE
§1.2/§4/§6; INV-20); (C) окно append-before-state VPM: [ФАКТ]
manager.py:995-1008/1058-1068 — PositionTransition append-ится в PJ ДО
мутаций ephemeral-реестров ⇒ пустые is_applied()/transition_for()
НИКОГДА не доказывают неприменение; протокол трёх исходов ED-25
пере-формулирован в шести-состояное совместное доказательство
(реестры И PJ) (R §1.1/§2 K2a-M3a2/§3.2/§6.2; INV-15 пере-формулирован);
VPM RESET-путь имеет аналогичное окно (R §2.1 M6a; §7.4; ED-29
[ВОПРОС ВЛАДЕЛЬЦУ]); (D) граница восстановления разделена на РОВНО три
уровня (L1 прерывание в том же процессе — в скоупе; L2 пересоздание
движка с реинжекцией — в скоупе [ПРЕДЛОЖЕНИЕ]; L3 рестарт ОС-процесса —
in-memory журналы потеряны, восстановление [ОТЛОЖЕНО/DEFERRED] H7.6)
(R §7.3/§10.2; E-T21 переименован; misleading-формулировки
«крэш/рестарт процесса» заменены); сценарная матрица PHASE 1.3 —
§12.5 (17 случаев; расширена до 28 в PHASE 1.4).
**Статус (PHASE 1.2):** настоящий пакет — исправление согласованности
по трём критическим несоответствиям PHASE 1.1, выявленным аудитом
владельца: (A) конфликт прогрессии watermark VPM с ожиданием позднего
события исполнения — устранён политикой ОКНА ИСПОЛНЕНИЯ
([ПРЕДЛОЖЕНИЕ ED-27]; EVENT_ORDERING §1.2-§1.3, §3.1.1); ожидание
произвольно позднего BAR_CLOSED — [БЛОКИРОВАНО] v1; (B) конфликт
ED-7/ED-24 по price_time — устранён: ED-7 скоуплена до цены/политики
источника, price_time/time_policy — исключительно ED-24/U-14
(PRICE §2.3/§7.3); (C) RESET §5.3 согласован с протоколом трёх исходов
§6 (безусловное «FILLED old-epoch → VOIDED» снято; RESET не
перезаписывает историю применений VPM — INV-18; R §5.3, §2.1, §6.6).
Полезный контент и валидные выводы PHASE 1/1.1 сохранены; несвязанные
разделы стилистически не переписываются.
**Статус (PHASE 1.1):** целевые архитектурные корректировки PHASE 1 по
четырём обязательным направлениям владельца: (A) контракт handoff
снимка позиции (§4.7; ED-21), (B) восстановление исходных входных
объектов apply() (RECOVERY §8; ED-22), (C) RESET и кросс-журнальное
окно сбоя K2 (RECOVERY §5-§6; ED-25), (D) handoff bar-доказательств
provider'у цены (PRICE §1.4; ED-23).
Контракты этой стадии — **[исторически PHASE 1–1.6: ПРЕДЛОЖЕНИЕ /
PROPOSED; PHASE 1.7: ED-1…ED-31 OWNER-RATIFIED]**
(`OWNER_DECISION_MATRIX.md` §2/§3.7; делегированное техническое решение
владельца 2026-12-05); исторические формулировки
«не считаются утверждёнными до ратификации владельцем» superseded.
**Легенда меток (обязательна для всех документов пакета):**
[ФАКТ] ≡ [UPSTREAM FACT] — подтверждено кодом/документами принятых
стадий на базлайне `102c9c39…` (дерево принятых файлов идентично
`9045939…`/`b111f384…`/`44c1bf7…`/`d4c3f05…`/`31b9932…`; diff
`31b9932…` → `102c9c39…` = только 8 файлов пакета PHASE 1.4); [ПРЕДЛОЖЕНИЕ] ≡ [PROPOSED] — предложение
H.7.5, не ратифицировано; [ВОПРОС ВЛАДЕЛЬЦУ] ≡ [OWNER DECISION
REQUIRED] — требуется явное решение владельца; [БЛОКИРОВАНО] ≡
[BLOCKED] — реализация невозможна до решения/изменения; [ОТЛОЖЕНО] ≡
[DEFERRED] — вне v1, отложено на будущую стадию. Никакое предложение
настоящего пакета не описывается как одобренное владельцем.
NEXT_BAR_OPEN и любая конвенция price_time НЕ ратифицируются молча:
ED-7/ED-24 остаются [ВОПРОС ВЛАДЕЛЬЦУ].
**PHASE 1.7: superseded —** ED-1…ED-31 РАТИФИЦИРОВАНЫ; NEXT_BAR_OPEN
ратифицирован (ED-7); конвенция price_time ратифицирована
(ED-24: EVENT_TIME_ABSENT_DECLARED; P §7).

**PHASE 1.12 (FINAL RATIFICATION STATUS SYNCHRONIZATION):**
исключительно документальная синхронизация статусов — устранены
сохранившиеся метки «[ПРЕДЛОЖЕНИЕ]/[ВОПРОС ВЛАДЕЛЬЦУ]/[OWNER DECISION
REQUIRED]» в действующих нормативных разделах настоящего документа,
противоречащие ратификации ED-1…ED-31 владельцем (PHASE 1.7;
OWNER_DECISION_MATRIX.md §2). Новые технические решения НЕ
принимаются; семантика ED-1…ED-31 не меняется; контракты принятых
стадий, GATE-2 PRE/GATE-9 POST, recovery cardinality, EXG/RESET/
fill-before-advance не затронуты; исторические формулировки
PHASE 1.1–1.11 сохранены как история (superseded-метки дополнены).
Ратифицированные ED помечены «РАТИФИЦИРОВАНО (PHASE 1.7)»;
отложенные решения — DEFERRED: U-8 (активация EXECUTION в H7.4),
U-9 (multi-slot selector), U-10 (wall-clock expiry), альтернативы
ED-29 — TOBL-R1(a)/(b); U-2 остаётся ОТКРЫТЫМ до фактического
прохождения GATE-2 PRE. Правки настоящего документа: §3
(заголовок/компоновка ED-1); §4.2 (заголовок ED-2/ED-9); §4.3
(словарь {BUY, SELL} — ED-2); §4.7 (метка ED-21); §12 (легенда;
§12.1 сц.5-6; §12.4 — легенда/статусы строк/сводка; §12.5 — легенда/
статусы строк; §12.6 — статусы строк; §12.7 — дополнение
superseded-метки PHASE 1.8); §15 (глоссарий). Исторические блоки
PHASE 1.1–1.11 сохранены как история.

---

## 1. Назначение стадии

### 1.1. Роль в конвейере

H.7.5 — виртуальный исполнительский слой между Risk Gate (H.7.2.5) и
Virtual Position Manager (H.7.3.1). В режиме DIRECT (текущий v1,
[ФАКТ] `VIRTUAL_EXECUTION_AND_PRICE_MODEL.md` §1) VPM применяет
переходы напрямую от пары (SignalRecord, RiskVerdict) + обязательной
`ExecutionPrice`. H.7.5 вводит ОПЦИОНАЛЬНЫЙ FILL-режим: между
вердиктом и VPM встаёт движок виртуального исполнения, который:

* создаёт виртуальные ордера (VirtualOrder, DC-8 [ФАКТ]);
* управляет жизненным циклом виртуального ордера (закрытый конечный
  автомат — `VIRTUAL_ORDER_LIFECYCLE.md`);
* получает и валидирует доказательства цены исполнения через ЯВНО
  доверенный provider-контракт (`EXECUTION_PRICE_POLICY.md`);
* создаёт виртуальные исполнения (VirtualFill, DC-8 [ФАКТ]);
* отменяет неисполненные виртуальные ордера;
* координирует РОВНО ОДНОКРАТНОЕ применение филла к VPM (протокол
  двух журналов — `RECOVERY_AND_RESET_PROTOCOL.md`);
* ведёт СОБСТВЕННЫЙ append-only ExecutionJournal;
* предоставляет будущий публичный контракт источника для H.7.4 Audit
  Ledger (§11; слой EXECUTION в этой задаче НЕ активируется).

Домен «выбор правила цены (next-bar-open/tick/…)» — provider /
H.7.5 по PD-6 [ФАКТ `H7_3_1_OWNER_DECISIONS.md` §PD-6]; объекты
ордероподобной формы создаёт ТОЛЬКО H.7.5 (N-12 [ФАКТ
`DOWNSTREAM_ARCHITECTURE.md` §5.2]). Настоящая стадия реализует
именно этот отложенный домен и шов
`DOWNSTREAM_INTEGRATION.md` §4 (H.7.3.4) / §4 (H.7.4) [ФАКТ].

### 1.2. Обязанности (полный список)

| # | Обязанность | Детализация |
|---|---|---|
| R1 | Создание VirtualOrder по разрешённому вердикту при явном разрешении исполнения | §4; ED-9/ED-18 |
| R2 | Закрытый жизненный цикл ордера/филла | `VIRTUAL_ORDER_LIFECYCLE.md` |
| R3 | Получение/валидация доказательств цены через доверенный provider-контракт | `EXECUTION_PRICE_POLICY.md` |
| R4 | Создание VirtualFill; pre-flight валидация до FILL_CREATED | ED-20; `EXECUTION_PRICE_POLICY.md` §4 |
| R5 | Координация РОВНО ОДНОКРАТНОГО применения филла к VPM | `RECOVERY_AND_RESET_PROTOCOL.md` §1-§4 |
| R6 | Отмена неисполненных ордеров (в т.ч. при RESET) | `VIRTUAL_ORDER_LIFECYCLE.md` §4; `RECOVERY_AND_RESET_PROTOCOL.md` §5 |
| R7 | Собственный append-only ExecutionJournal с per-record identity | §8; ED-13 |
| R8 | Собственный recovery (replay собственного журнала) + протокол двух журналов | `RECOVERY_AND_RESET_PROTOCOL.md` §2-§4 |
| R9 | Будущий контракт источника для H.7.4 (без активации слоя) | §11; ED-14 |

### 1.3. Запреты (полный список; каждый пункт проверяем)

H.7.5 НИКОГДА:

1. не генерирует торговые сигналы и не интерпретирует решения
   (домены H.6/H.7.0/H.7.1 [ФАКТ N-1/N-3/N-5]);
2. не принимает решения Risk Gate и не ослабляет их (домен H.7.2.5
   [ФАКТ N-7; PERMITTED ≠ приказ — `risk_gate/verdict.py` docstring]);
3. не вычисляет и не меняет размер позиции (домен VPM: PD-3/PD-4
   [ФАКТ]; `policy.quantity_for()` — единственный источник ENTRY-
   количества, тот же объект политики, что передан VPM);
4. не владеет состоянием виртуальной позиции (домен VPM [ФАКТ
   `SAFETY_AND_STATE_MODEL.md` §1]; H.7.5 читает ТОЛЬКО публичные
   read-only view — `position_view()`/`portfolio_view()`);
5. не пишет напрямую в глобальную audit-chain H.7.4 (PD-19/N-10
   [ФАКТ]; единственный писатель chain — Audit Ledger);
6. не взаимодействует с брокером, не создаёт реальных или sandbox-
   ордеров, не выполняет сетевых вызовов (N-9 [ФАКТ
   `DOWNSTREAM_ARCHITECTURE.md` §4.5]; FORCE_TRADE не существует);
7. не использует реальные деньги (политика READ ONLY / RESEARCH
   ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY);
8. не вызывает lifecycle H.3/H.5 и не мутирует состояние H.3/H.5/H.6
   (N-11/граница lifecycle [ФАКТ `DOWNSTREAM_ARCHITECTURE.md` §5.1/§5.3]);
9. не изменяет принятые пакеты: `runtime_orchestration/`,
   `decision_engine/`, `decision_stream/`, `signal_interpretation/`,
   `risk_gate/`, `virtual_position/`, `audit_ledger/` (§4 задания);
10. не подменяет типы цен (SIGNAL_PRICE/MARK_PRICE не являются ценами
    перехода — [ФАКТ] `EXECUTION_PRICE_PROVENANCE_CONTRACT.md` §1);
11. не применяет fallback цены/количества (`FORBIDDEN_PRICE_FALLBACKS`
    [ФАКТ PD-6/PD-15]; `FORBIDDEN_QUANTITY_SOURCES` [ФАКТ PD-4]).

Интеграция — ТОЛЬКО через существующие публичные API и внешнюю
композицию/glue (§4 задания; прецедент glue-исполнения протоколов —
C-1…C-10 H.7.3.4 [ФАКТ `manager.py` module docstring]).

## 2. Активация и граница разрешения исполнения (N-12)

**[ФАКТ N-12]** (`DOWNSTREAM_ARCHITECTURE.md` §5.2): объекты
ордероподобной формы создаёт ТОЛЬКО Virtual Execution Engine; слой
активен только при явном флаге конфигурации прогона, входящем в
`<layer>_config_sha256` (N-22); по умолчанию (конфигурация не задана)
слой не создаёт объекты и фиксирует причину EXECUTION_NOT_PERMITTED
в аудите.

**[РАТИФИЦИРОВАНО ED-18 — PHASE 1.7; историческая метка «[ПРЕДЛОЖЕНИЕ ED-18]» superseded]** — конкретизация для H.7.5:

1. Конфигурация слоя — frozen-объект `ExecutionConfig`
   (blueprint — `IMPLEMENTATION_ROADMAP.md` §2) с полями
   `execution_policy_version`, `execution_enabled: bool`
   (значение по умолчанию — False), `price_event_kinds`
   (v1 — ровно {BAR_CLOSED}; ED-6), служебными блоками provider-
   контракта; identity — `execution_config_sha256 = canonical_sha256`
   (payload без самого поля; N-22-зеркало [ФАКТ
   `DATA_CONTRACTS_H7_4.md` §7 audit_config_sha256]).
2. `RiskVerdict.allowed=True` (DC-6 [ФАКТ]) — НЕ разрешение на
   исполнение. Разрешение — отдельный явный флаг
   `execution_enabled=True` в конфигурации прогона. Оба условия
   (allowed verdict + явное разрешение) обязательны одновременно.
3. `execution_enabled=False` (в т.ч. конфигурация не задана):
   ордер НЕ создаётся, филл НЕ создаётся; glue для КАЖДОГО allowed-
   вердикта обращается к движку, который возвращает fail-closed
   результат `ORDER_NOT_CREATED(reason=EXECUTION_NOT_PERMITTED)` и
   журналирует audit-only диагностическую запись `order_not_created`
   (ED-13) — причина наблюдаема через собственный журнал слоя и
   будущий интеграционный контракт аудита (§11). Альтернатива
   «glue замалчивает обращение к движку» запрещена: отказ должен
   быть наблюдаем (§6.1 задания; N-12-прецедент fail-closed Q-1).
4. Флаг входит в `execution_config_sha256`: смена разрешения =
   другая identity конфигурации (смена при непустом журнале —
   запрещена, зеркало PD-17-policy-binding / OD-14 [ФАКТ
   `DATA_CONTRACTS_H7_4.md` §7]).
5. Умолчание — исполнение ЗАПРЕЩЕНО (fail-closed; отсутствие
   конфигурации не интерпретируется как разрешение).

Режим конвейера (DIRECT | FILL) — выбор glue на уровне прогона:
DIRECT — текущее принятое поведение [ФАКТ PD-6]; FILL — настоящий
пакет. VPM в обоих режимах использует ОДНИ И ТЕ ЖЕ публичные API
(`advance()`/`apply()`/`on_reset()`) — VPM не знает о режиме
([ФАКТ] `DOWNSTREAM_INTEGRATION.md` §4 H.7.3.4: «VPM и в FILL-режиме
только потребляет проверенную цену»). **PHASE 1.7 (ED-18/U-7
ратифицированы): `execution_enabled` — ОБЯЗАТЕЛЬНОЕ поле immutable
`ExecutionConfig`, передаваемой composition root; умолчание False;
НИКАКИХ environment variables, Telegram toggles или скрытого
runtime-разрешения; смена config identity при непустом EJ ЗАПРЕЩЕНА
(п.4 выше).**

## 3. Компонентная декомпозиция (ED-1 — РАТИФИЦИРОВАНО PHASE 1.7; историческое «предложение» superseded)

Имя пакета `virtual_execution/` утверждено владельцем (V-11=ACCEPT
[ФАКТ `DOWNSTREAM_ARCHITECTURE.md` §9]; имя компонента Virtual
Execution Engine — та же ратификация). Внутренняя компоновка —
[РАТИФИЦИРОВАНО ED-1 — PHASE 1.7; историческая метка «[ПРЕДЛОЖЕНИЕ ED-1] (ратификация в ТЗ реализации)» superseded]:

| Модуль | Содержание | Аналог-прецедент [ФАКТ] |
|---|---|---|
| `virtual_execution/model.py` | frozen-объекты VirtualOrder/VirtualFill + identity-функции order_sha256/fill_sha256 | `virtual_position/model.py` |
| `virtual_execution/dictionaries.py` | закрытые словари (§8.2) | `virtual_position/dictionaries.py` |
| `virtual_execution/journal.py` | ExecutionJournal (§8) | `virtual_position/journal.py` |
| `virtual_execution/engine.py` | VirtualExecutionEngine — фасад состояния исполнения | `virtual_position/manager.py` (фасад-прецедент) |
| `virtual_execution/errors.py` | ExecutionConfigError/InputError/StateError/EvaluationError | `virtual_position/errors.py`; модель ошибок downstream [ФАКТ `DOWNSTREAM_ARCHITECTURE.md` §7] |

Движок — единственный владелец реестров ордеров/филлов; glue —
оркестратор протокола (§7; `RECOVERY_AND_RESET_PROTOCOL.md` §1).
Внутри вычислительного ядра — ноль I/O, ноль системного времени,
ноль случайности, ноль потоков (N-20/конвенции [ФАКТ
`DATA_CONTRACTS.md` §1]; AST-гейты — прецедент групп J H.5/H.6).

## 4. Модель данных: VirtualOrder / VirtualFill (конкретизация DC-8)

### 4.1. Upstream-контракт [ФАКТ]

DC-8 (`DATA_CONTRACTS.md` §10 H.6.2): VirtualOrder несёт
`order_sha256`; родословную (verdict_sha256 → signal_sha256 →
decision_sha256); `side` (закрытый набор); `quantity_basis` (данные
владельца [V-2]); `order_policy_version`; `created_event_binding`
(event_id/epoch/state_version). VirtualFill несёт `fill_sha256`;
`order_sha256`; цену — по политике владельца [V-3]; время — по
принятой политике V-9=B (отдельное не-identity поле); без них fill
не собирается (fail-closed). Правила: порядок «заказ → fill»
детерминирован политикой; fill применяется к позиции РОВНО ОДИН
раз; RESET — отмена незавершённых ордеров служебной записью.

### 4.2. Модель данных VirtualOrder/VirtualFill (ED-2/ED-9 — РАТИФИЦИРОВАНО PHASE 1.7; исторический заголовок «Предложение (ED-2/ED-9; ратифицируется в ТЗ)» superseded)

`VirtualOrder` (frozen dataclass; все поля JSON-безопасны):

| Поле | Тип | Правило |
|---|---|---|
| `order_sha256` | hex64 | canonical identity (§4.4); вычисляется при конструировании и верифицируется (fail-closed) |
| `runtime_instance_id`, `execution_run_id`, `instrument_id` | str | наследуются из SignalRecord verbatim (S-4/N-15 [ФАКТ]) |
| `decision_sha256`, `signal_sha256`, `verdict_sha256` | hex64 | полная родословная [ФАКТ DC-8] |
| `stream_epoch`, `state_version_after`, `event_id`, `event_type`, `sequence_number` | int/str | якоря сигнального события S [ФАКТ DC-5 model.py:173-177] |
| `signal_kind` | str | ENTRY_SIGNAL \| EXIT_SIGNAL (другие в движок не поступают [ФАКТ ROUTABLE_SIGNAL_KINDS]) |
| `side` | str, словарь `ORDER_SIDE_VALUES = {BUY, SELL}` | детерминированный маппинг §4.3 (ED-2) |
| `quantity` | float > 0, конечное | разрешённое количество (ED-9); запись-доказательство, НЕ источник истины (§4.5) |
| `quantity_basis` | str, словарь `ORDER_QUANTITY_BASIS_VALUES = {POLICY_FIXED_VALUE, POLICY_MAPPING, EXIT_REMAINING_POSITION}` | происхождение количества (ED-9; конкретизация DC-8 `quantity_basis`) |
| `order_policy_version` | str | метка владельца (DC-8 [ФАКТ]) |
| `execution_config_sha256` | hex64 | identity конфигурации слоя (N-22; ED-18) |
| `created_event_binding` | frozen Mapping {event_id, stream_epoch, state_version_after} | DC-8 [ФАКТ] |
| `eligible_bar_binding` | frozen Mapping {event_kind: "BAR_CLOSED", stream_epoch, after_sequence_number} | привязка допустимого бара (ED-6; `EXECUTION_PRICE_POLICY.md` §3); **PHASE 1.2:** окно исполнения — ПРОТОКОЛЬНЫЙ инвариант (INV-17a; ED-27): ордер разрешается РОВНО на следующем accepted-событии после S, не поле binding'а (shape identity неизменен) |
| `state` | str, словарь `ORDER_STATE_VALUES` | текущее состояние (§5) |

`VirtualFill` (frozen dataclass):

| Поле | Тип | Правило |
|---|---|---|
| `fill_sha256` | hex64 | canonical identity (§4.4) |
| `order_sha256` | hex64 | ссылка на ордер [ФАКТ DC-8] |
| `quantity` | float > 0 | РОВНО `order.quantity` (полный филл; частичных нет — ED-5) |
| `execution_price` | `ExecutionPrice` (VP-5 [ФАКТ `virtual_position/pricing.py`]) | полный объект цены с provenance; НЕ копия полей — именно принятый тип (VPM apply() проверяет isinstance [ФАКТ manager.py guard 1]) |
| `execution_config_sha256` | hex64 | identity конфигурации |
| `state` | str, словарь `FILL_STATE_VALUES = {CREATED, APPLIED, VOIDED}` | жизненный цикл филла (§5) |
| `transition_binding` | frozen Mapping \| None | заполняется ТОЛЬКО при APPLIED (§4.6) |

Время: оба объекта НЕ содержат вычисляемых меток; processing_timestamp
— не-identity метка владельца на УРОВНЕ ЖУРНАЛЬНОЙ записи (V-9=B
[ФАКТ]; прецедент PositionJournal [ФАКТ journal.py:67-124]).

### 4.3. Детерминированный side-маппинг (ED-2)

| Источник | Направление | Side |
|---|---|---|
| ENTRY_SIGNAL + `policy.direction_for(instrument_id) == LONG` | открытие LONG | BUY |
| ENTRY_SIGNAL + `policy.direction_for(instrument_id) == SHORT` | открытие SHORT | SELL |
| EXIT_SIGNAL + `position_view(rid).direction == LONG` | закрытие LONG | SELL |
| EXIT_SIGNAL + `position_view(rid).direction == SHORT` | закрытие SHORT | BUY |

Источники направления: ENTRY — публичный метод
`PositionOperationPolicy.direction_for()` [ФАКТ policy.py:603-609]
(PD-3: только явный OWNER_MAPPING; автопредположение запрещено);
EXIT — публичное read-only поле `PositionView.direction` [ФАКТ
model.py:594-660]. Направление НЕ выводится из типа сигнала
(PD-3 [ФАКТ]) и НЕ читается из приватных структур VPM. Словарь
`{BUY, SELL}` — РАТИФИЦИРОВАНО ED-2 (PHASE 1.7): значения словаря
ратифицированы владельцем (`OWNER_DECISION_MATRIX.md` §2;
историческая формулировка «[ПРЕДЛОЖЕНИЕ] — значения
ратифицируются в ТЗ» superseded).

### 4.4. Identity и разделение хешей

Три хеша РАЗДЕЛЕНЫ (§6.7 задания; PD-19-прецедент «каждый hash —
чёткий scope» [ФАКТ]):

```
order_sha256 = canonical_sha256({runtime_instance_id, execution_run_id,
    instrument_id, decision_sha256, signal_sha256, verdict_sha256,
    stream_epoch, state_version_after, event_id, event_type,
    sequence_number, signal_kind, side, quantity, quantity_basis,
    order_policy_version, execution_config_sha256,
    created_event_binding, eligible_bar_binding})

fill_sha256 = canonical_sha256({order_sha256, quantity,
    execution_price_sha256, execution_config_sha256})

record_sha256 (журнальная запись) = canonical_sha256({record_index,
    kind, source, runtime_instance_id, event_time, payload})
    — композиция-зеркало PositionJournal [ФАКТ journal.py:114-124]
```

* canonical_json (sort_keys, allow_nan=False) [ФАКТ конвенций];
* processing_timestamp отсутствует во всех identity-формах (V-9=B);
* `execution_price_sha256` — ВНУТРИ identity филла: два филла с
  разными ценами/якорями — разные identity (зеркало OD-16-границы:
  метки, покрытые source identity, identity-ЗНАЧИМЫ [ФАКТ
  `DATA_CONTRACTS_H7_4.md` §9]);
* порядок: order_sha256 → fill_sha256 → record_sha256 — независимые
  scope, ни один не дублирует другой.

### 4.5. Количество: VPM — единственный источник истины

Позиционный sizing остаётся у VPM (PD-3/PD-4 [ФАКТ]). H.7.5:

* ENTRY: `quantity = policy.quantity_for(instrument_id)` — публичный
  метод ТОГО ЖЕ frozen-объекта `PositionOperationPolicy`, который
  glue передал VPM при конструировании (композиция/glue; §6.4
  задания). Никакого собственного sizing-вычисления; отсутствие
  значения → ордер НЕ создаётся (диагностика, зеркало
  QUANTITY_UNAVAILABLE [ФАКТ manager.py guard 6]).
* EXIT: `quantity = position_view(rid).remaining_qty` — ВЕСЬ
  остаток позиции (PD-5 [ФАКТ]; потребление — ТОЛЬКО через
  PositionStateSource/PositionSnapshot §4.7; ED-21). Позиция FLAT →
  ордер НЕ создаётся (зеркало PD-18).
* Значение `order.quantity` — ЗАПИСЬ-ДОКАЗАТЕЛЬСТВО момента создания.
  Источник истины при apply() — VPM (guard 6 пересчитывает
  OPENED-количество из политики [ФАКТ manager.py:747-786]; CLOSED —
  из состояния слота). Расхождение записи с авторитетным значением
  на pre-flight → отказ ДО FILL_CREATED (ED-20) — см.
  `VIRTUAL_ORDER_LIFECYCLE.md` §6.

Поставка политики через композицию: glue создаёт РОВНО ОДИН frozen
`PositionOperationPolicy` (фабрика `build_policy()` [ФАКТ
policy.py:628-711]) и передаёт его (а) в конструктор VPM и (б) в
конструктор движка. H.7.5 вызывает ТОЛЬКО публичные методы политики
(`direction_for`, `quantity_for`, `provider_registered`) и читает
только публичные поля (`position_policy_version`, `config_sha256`,
`price_policy`, `fees_policy`, `units_policy`) — приватные атрибуты
VPM не читаются (S-12-зеркало; §7 задания).

### 4.6. Связка филла с переходом VPM (post-apply)

При FILL_APPLIED фиксируется `transition_binding`:
{transition_sha256, position_id, transition_kind, decision_sha256,
signal_sha256, verdict_sha256, stream_epoch, state_version_after,
execution_price_sha256, applied_watermark:{stream_epoch,
state_version}} — все значения берутся из ПУБЛИЧНОГО
`PositionTransition`/`transition_for()` [ФАКТ manager.py:1684-1695;
model.py TRANSITION_IDENTITY_FIELDS:343-357]. Филл без
transition_binding с state=APPLIED невозможен (fail-closed
конструирования).

### 4.7. Контракт снимка позиции — PositionStateSource / PositionSnapshot (CORRECTION A; ED-21)

**[РАТИФИЦИРОВАНО ED-21 — PHASE 1.7; историческая метка «[ПРЕДЛОЖЕНИЕ / PROPOSED ED-21]» superseded].** PHASE 1 потребляла
`position_view(rid)` (LIFECYCLE §6 п.5; §4.3/§4.5), но не определяла
МЕХАНИЗМ доставки позиционных данных в движок: класс
VirtualPositionManager НЕ импортируется (ED-19 [ФАКТ-запрет
`virtual_position.manager`]), публичных вызовов VPM из движка нет —
apply/advance/on_reset выполняет glue. Настоящая корректировка
определяет явный контракт handoff: доверенный read-only источник
(механизм) + иммутабельный снимок (артефакт-доказательство). Никаких
полей, не существующих в принятом API VPM, не вводится [§4 задания];
ничего из приватных реестров VPM не реконструируется.

#### 4.7.1. Механизм: доверенный PositionStateSource (composition/glue)

Инжектированная доверенная зависимость (тот же домен доверия, что
PriceEvidenceProvider — PRICE §1.1; ядро движка остаётся без I/O —
N-20 [ФАКТ]; синхронные ЧИСТЫЕ вызовы публичных API VPM, выполняемые
glue-объектом):

```
class PositionStateSource (протокол, реализуемый glue):
    def position_view(self, rid) -> PositionView | None
        # публичный VPM.position_view [ФАКТ manager.py:1729-1756]
    def portfolio_freshness(self, rid) -> Mapping
        # ПУБЛИЧНЫЙ PortfolioView.freshness [ФАКТ manager.py:1758-1809;
        # views.py:91-102 freshness_snapshot(): {stream_epoch,
        # confirmed_watermark ("OPEN"|[epoch,version]), applied_watermark,
        # reset_version_anchor, reset_seen}]
    def is_applied(self, rid, decision_sha256) -> bool
        # [ФАКТ manager.py:1675-1682]
    def transition_for(self, rid, decision_sha256) -> PositionTransition | None
        # [ФАКТ manager.py:1684-1695]
    def confirmed_watermark(self, rid) -> tuple | None      # [ФАКТ :1709-1713]
    def applied_watermark(self, rid) -> tuple | None        # [ФАКТ :1715-1719]
    def reset_version_anchor(self, rid) -> int | None       # [ФАКТ :1703-1707]
    def epoch_floor(self, rid) -> int | None                # [ФАКТ :1697-1701]
    def policy_config_sha256(self) -> str
        # ПУБЛИЧНЫЙ vpm.config_sha256 == policy.position_config_sha256
        # [ФАКТ manager.py:270-272] — проверка привязки политики
```

Правила вызова: (а) движок вызывает источник ТОЛЬКО внутри
последовательного однопоточного протокольного шага, для которого
нужны данные (шаг 1 — создание ордера; шаг 2b — pre-flight филла;
шаги recovery/RESET-верификации) — снимок свеж ПО КОНСТРУКЦИИ
(fresh-by-construction);
(б) КЭШИРОВАНИЕ/ПЕРЕНОС снимка между шагами ЗАПРЕЩЕНЫ: каждое
потребление — свежий вызов источника; (в) glue обязан реализовывать
источник поверх РОВНО публичных API VPM (AST-гейт реализации: источник
не содержит приватных имён); (г) НИКАКОГО другого канала позиционных
данных у движка нет — чтение приватных структур VPM запрещено
(S-12-зеркало; §7 задания).

#### 4.7.2. Артефакт: иммутабельный PositionSnapshot

На каждом потреблении движок фиксирует frozen-снимок (доказательство в
payload'ах order_created/fill_created):

```
PositionSnapshot (frozen; все поля JSON-безопасны):
  runtime_instance_id        str   — == rid ордера
  instrument_id              str   — из ИСХОДНОГО сигнала (S-4 [ФАКТ]);
                                     НЕ читается из view (PositionView
                                     поля instrument_id НЕ несёт
                                     [ФАКТ model.py:594-660])
  execution_run_id           str   — из сигнала
  stream_epoch               int   — из view/freshness; == order.stream_epoch
  state_version_binding      Mapping — freshness.confirmed_watermark на
                                     момент capture ("OPEN"|[epoch,version])
  applied_watermark_binding  tuple|None
  reset_version_anchor       int|None
  reset_seen                 bool
  position_view_payload      Mapping — РОВНО PositionView.as_dict()
                                     [ФАКТ model.py:643-658]
  policy_config_sha256       str   — привязка политики (4.7.6)
```

#### 4.7.3. Точные поля публичного position_view(rid), потребляемые H.7.5

[ФАКТ model.py:594-660 — полный набор полей PositionView]:
`position_id, direction, status, opened_qty, remaining_qty,
avg_entry_price, accrued_entry_fee, fees_paid_total, realized_pnl,
opened_event_anchor, stream_epoch, last_transition_anchor,
pnl_unresolved, closed_by`. Роли в H.7.5:

| Поле | Роль в H.7.5 |
|---|---|
| `status` (FLAT/OPEN — POSITION_STATUS_VALUES [ФАКТ]) | ENTRY@OPEN/EXIT@FLAT элигибильность (4.7.4) |
| `direction` (LONG/SHORT или None при FLAT [ФАКТ post_init]) | EXIT-side-маппинг (§4.3) |
| `remaining_qty` | EXIT-количество = ВЕСЬ остаток (PD-5 [ФАКТ]; §4.5) |
| `position_id` | привязка transition_binding (§4.6) |
| `stream_epoch` | привязка снимка к эпохе (4.7.5) |
| `opened_event_anchor`, `last_transition_anchor` | доказательства-якоря в payload'ах EJ |
| остальные (qty/fees/pnl/pnl_unresolved/closed_by) | переносятся в payload как evidence; решений движка на них НЕТ |

#### 4.7.4. Элигибильность ENTRY/EXIT по снимку

| Сигнал | Снимок | Вердикт движка |
|---|---|---|
| ENTRY | status == FLAT | валидно; quantity = policy.quantity_for() (§4.5) |
| ENTRY | status == OPEN | order_not_created(POSITION_OPEN_ENTRY_IGNORED) — PD-2-зеркало [ФАКТ] |
| EXIT | status == OPEN (direction/remaining_qty не-None [ФАКТ post_init FLAT-инвариант]) | валидно; side по §4.3; quantity = remaining_qty |
| EXIT | status == FLAT | order_not_created(NO_OPEN_POSITION_EXIT) — PD-18-зеркало |

Проверка количества с order.quantity-доказательством — LIFECYCLE §6
п.6 (расхождение = дефект сборки → отказ ДО fill_created).

#### 4.7.5. Связка и отказ устаревшего снимка (staleness)

Связь снимка с (rid, instrument, epoch, state_version):

1. `runtime_instance_id`/`instrument_id`/`execution_run_id` — из
   ИСХОДНОГО сигнала ордера; движок сверяет с реестрами ордера
   (S-4/S-5 [ФАКТ]). PositionView НЕ несёт rid/instrument [ФАКТ
   model.py:594-660] — привязка COMPOSITION-обязанность glue,
   верифицируемая сверками ниже.
2. `epoch`: snapshot.stream_epoch == view.stream_epoch ==
   source.epoch_floor(rid) == order.stream_epoch [ФАКТ
   manager.py:1729-1756 — view возвращает stream_epoch
   instance/occurrence].
3. `state_version`: freshness.confirmed_watermark (PortfolioView
   [ФАКТ views.py:91-102]) — авторитетная привязка к версии
   состояния; для fill-фазы дополнительно confirmed ==
   (S.stream_epoch, S.state_version_after) РОВНО — то же условие,
   что guard 3 apply() [ФАКТ manager.py:645-679], проверяемое ДО
   fill_created.
4. **Staleness-правило** (отказ устаревшего снимка): снимок валиден
   ТОЛЬКО в пределах захватившего его шага (4.7.1(б)); на каждом
   потреблении движок повторно запрашивает
   confirmed_watermark/epoch_floor/reset_version_anchor через
   источник и отказывает снимку при: (i) живой confirmed_watermark !=
   snapshot.state_version_binding; (ii) живой epoch_floor !=
   snapshot.stream_epoch; (iii) reset_version_anchor/reset_seen
   изменились с момента capture. Любое расхождение →
   POSITION_VIEW_STALE (fail-closed; НЕТ решения по устаревшим
   данным — S-3-зеркало [ФАКТ]).

#### 4.7.6. Разделяемая PositionOperationPolicy (без приватного доступа VPM)

[ФАКТ policy.py:628-711 build_policy; manager.py:217-218 — policy
фиксируется при конструировании; manager.py:1868-1875 — публичного
канала мутации политики НЕТ]. Glue создаёт РОВНО ОДИН frozen
`PositionOperationPolicy` и передаёт его (а) в конструктор VPM и (б)
в конструктор движка (§4.5). Верификация привязки БЕЗ приватного
доступа: движок на каждом протокольном шаге сверяет
`policy.position_config_sha256` (публичное поле объекта политики
[ФАКТ policy.py:525/485]) с `source.policy_config_sha256()`
(= публичный `vpm.config_sha256` [ФАКТ manager.py:270-272]).
Расхождение → EXECUTION_BLOCKED (дефект композиции; владелец).
position_config_sha256 постоянен для времени жизни manager'а [ФАКТ
manager.py:1872-1873] — сверка детерминирована.

#### 4.7.7. Отсутствующий/неоднозначный/устаревший/структурно-невалидный снимок

| Ситуация | Детекция | Исход |
|---|---|---|
| View отсутствует | position_view(rid) == None [ФАКТ manager.py:1731-1732 — unknown rid] | order_not_created(POSITION_VIEW_UNAVAILABLE); fail-closed |
| Неоднозначный слот | VPM.position_view РЕЖЕТ PositionInputError при >1 открытых слотах [ФАКТ manager.py:1749-1753] | glue фиксирует отказ источника → order_not_created(POSITION_VIEW_AMBIGUOUS); инцидент владельцу (v1: H5 dispatch гарантирует один активный слот на rid [ФАКТ]; нарушение = протокол-аномалия) |
| Устаревший | 4.7.5 staleness-правило | order_not_created(POSITION_VIEW_STALE) |
| Структурно невалидный (envelope) | конструктор PositionView fail-closed [ФАКТ model.py:605-641] + сверка binding-полей движком (rid/instrument/epoch/policy) | order_not_created(POSITION_VIEW_INVALID); EXECUTION_BLOCKED при расхождении policy (4.7.6) |
| Источник недоступен/исключение | glue-отказ вызова | order_not_created(POSITION_VIEW_UNAVAILABLE); систематический отказ → EXECUTION_BLOCKED |

Новые причины `POSITION_VIEW_UNAVAILABLE / POSITION_VIEW_STALE /
POSITION_VIEW_AMBIGUOUS / POSITION_VIEW_INVALID` — расширение
закрытого словаря EXECUTION_REASON_CODES (N-20 [ФАКТ]: расширение —
только решение владельца) — **[РАТИФИЦИРОВАНО ED-21/U-11 — PHASE 1.7]**.
**PHASE 1.7 (ED-28/6.5): при >1 открытых слотах движок НЕ выбирает
произвольный слот — fail-closed POSITION_VIEW_AMBIGUOUS /
EXECUTION_BLOCKED до вмешательства; multi-slot selector НЕ реализуется
в v1 (U-9 DEFERRED).**

#### 4.7.8. Полнота публичного API (оценка BLOCKED-риска)

Публичный API VPM ДОСТАТОЧЕН для v1 без изменения принятых
контрактов: position_view(rid) даёт статус/направление/остаток/якоря
[ФАКТ model.py:594-660], PortfolioView.freshness даёт
runtime_instance_id + confirmed/applied watermark + reset-якорь +
reset_seen [ФАКТ model.py:667-700; views.py:91-102], watermark-геттеры
и is_applied/transition_for публичны [ФАКТ manager.py:1675-1719].
**[ОТЛОЖЕНО / DEFERRED]** (наследованный U-9/OPEN-7 [ФАКТ]):
пер-инструментный селектор слотов (мульти-слотовый view) — v1 не
нужен (один активный слот на rid [ФАКТ manager.py:1745-1748]).
PositionView НЕ несёт runtime_instance_id/instrument_id/state_version
как поля — привязка поставляется композицией и верифицируется
4.7.5-сверками; это ОСОЗНАННОЕ свойство принятого API, не пробел,
требующий BLOCKED.

## 5. Жизненный цикл — сводка

Закрытый автомат (детально — `VIRTUAL_ORDER_LIFECYCLE.md`):

```
ОРДЕР:   PENDING → FILLED → APPLIED
         PENDING → CANCELLED
ФИЛЛ:    CREATED → APPLIED
         CREATED → VOIDED (служебная отмена окна сбоя/RESET; ED-11/ED-12)
```

Терминальные: APPLIED, CANCELLED (у ордера); APPLIED, VOIDED (у
филла). Переходов из терминальных нет; из FILLED — только → APPLIED;
недопустимый переход — ГРОМКИЙ отказ (ExecutionStateError +
журнальная запись протокольного нарушения), НИКОГДА не тихий no-op
(§6.2 задания). Каждый переход — журнальная запись с собственной
identity (§8).

## 6. Цена исполнения — сводка

Авторитетный контракт — принятый `ExecutionPrice` provenance-контракт
H.7.3 (`EXECUTION_PRICE_PROVENANCE_CONTRACT.md`, PD-6/PD-7/PD-8
[ФАКТ]). H.7.5: получает доказательства цены от ЯВНО доверенного
provider (source зарегистрирован в `policy.price_policy.provider_versions`
— проверка публичным методом `provider_registered()` [ФАКТ
policy.py:611-613]); v1-модель — NEXT_BAR_OPEN: цена = OPEN события T,
где T — РОВНО следующее accepted-событие после сигнального S ПРИ
УСЛОВИИ квалификации как допустимого бара (BAR_CLOSED, [ФАКТ
events.py:75-92]) — **окно исполнения (ED-27 — РАТИФИЦИРОВАНО PHASE 1.7), PHASE 1.2**:
не-квалифицирующее следующее accepted-событие отменяет ордер ДО
своего advance (EXECUTION_WINDOW_EXPIRED); ожидание произвольно
позднего бара [БЛОКИРОВАНО] — watermark уходит за якорь S (PD-20),
apply(S) отвергается guard 3 [ФАКТ manager.py:645-679];
`price_source_policy=LATER_EVENT` (валидация VPM по якорям сигнала
[ФАКТ контракт §3.4]); отсутствующая/невалидная цена окна → ЯВНАЯ
отмена ордера, НИКОГДА fallback (FORBIDDEN_PRICE_FALLBACKS [ФАКТ];
§6.5 задания). Детали — `EXECUTION_PRICE_POLICY.md`.

## 7. Порядок событий — сводка

Ключевые инварианты FILL-режима:

* **fill-before-advance (INV-4):** применение филла сигнала S (по
  событию T) выполняется ДО advance(T), пока confirmed watermark VPM
  == (S.stream_epoch, S.state_version_after) РОВНО (предусловие
  apply() [ФАКТ manager.py guard 3, PREFIX_NOT_CONFIRMED]); после
  применения S glue подтверждает T через advance(T) и только затем
  обрабатывает текущий сигнал события T (PD-20-протокол сохраняется
  без изменений).
* **окно исполнения (INV-17; ED-27 — РАТИФИЦИРОВАНО PHASE 1.7; PHASE 1.2):** T
  обязан быть РОВНО следующим accepted-событием после S; не-
  квалифицирующее следующее accepted-событие отменяет ордер ДО
  advance (EXECUTION_WINDOW_EXPIRED — ТОЛЬКО при ОТКРЫТОМ окне);
  после advance не существует PENDING-ордера с якорем != confirmed
  (INV-17b). Промежуточная последовательность
  S→U1→advance(U1)→…→T→apply(S) НЕВАЛИДНА (guard 3);
  отложенное исполнение [БЛОКИРОВАНО] v1.
* **скоуп инструмента (PHASE 1.3, INV-19; ED-28 — РАТИФИЦИРОВАН PHASE 1.7):**
  watermark VPM НЕ имеет измерения инструмента (advance(rid, epoch,
  version) [ФАКТ manager.py:432-433]; confirmed/applied по rid [ФАКТ
  :1709-1719]) ⇒ окно действует НА ВЕСЬ rid: НЕ БОЛЕЕ ОДНОГО
  outstanding-ордера на rid (ЛЮБОГО инструмента; доказательство —
  E §1.4); один BAR_CLOSED несёт РОВНО ОДИН instrument_id [ФАКТ
  events.py:197-199] и может квалифицировать НЕ БОЛЕЕ ОДНОГО ордера
  — ордера СВОЕГО инструмента; следующий accepted-событие ЧУЖОГО
  инструмента штатно отменяет PENDING-ордер (EXECUTION_WINDOW_EXPIRED).
  Два outstanding-ордера разных инструментов одного rid —
  НЕВОЗМОЖНЫ; мульти-инструментальный FILL в рамках одного rid —
  [БЛОКИРОВАНО] (Outcome B; E §1.4); мульти-слотовость VPM НЕ является
  поддержкой мульти-инструментальности (слоты ≠ watermark'ы; >1
  открытых слотов режется position_view [ФАКТ manager.py:1745-1749]).
  Композиционный контракт «один инструмент на runtime_instance_id»
  (портфель = несколько rid) — **[РАТИФИЦИРОВАНО ED-28 — PHASE 1.7]**
  — действующий композиционный контракт.
* **штатное истечение vs УЖЕ ЗАКРЫТОЕ окно (PHASE 1.3, INV-20):**
  отмена EXECUTION_WINDOW_EXPIRED легальна ТОЛЬКО при открытом окне
  (confirmed == S-якоря РОВНО) и выполняется ДО advance
  window-события; если confirmed != S-якоря у PENDING-ордера — ордер
  пережил advance: дефект протокола (INV-17b) → fail-closed
  execution_blocked + execution_protocol_violation, ордер заморожен
  PENDING, доказательства сохранены, владелец; НИКАКОГО fill,
  НИКАКОЙ ретроспективной отмены, НИКАКОЙ ретро-починки (E §3.1
  шаг 2.0-б/§8; LIFECYCLE §1.2/§4/§6; §12.5 сц.6-7; §9 п.13).

Полная каноническая последовательность с watermark-трассировкой,
интеграция Reader, гипотеза H5 singleton-run (TOBL-H5-1…9) и
доказательные обязательства —
`EVENT_ORDERING_AND_VPM_INTEGRATION.md` (§1.2-§1.3, §3, §5).

## 8. ExecutionJournal

### 8.1. Композиция (ED-13; зеркало принятых журналов)

Frozen-записи с полями: `record_index` (монотонный 0-based сквозной
int), `kind`, `source` (РОВНО "EXECUTION" — словарь
`EXECUTION_JOURNAL_SOURCES = {EXECUTION}`), `runtime_instance_id`
(str | None; None-семантика сохранена — сервисные записи без
экземпляра), `event_time` (verbatim из данных, V-9=B; None-правило),
`payload` (полная frozen-форма), `record_sha256` (§4.4),
`processing_timestamp` (НЕ-identity метка владельца). Формулы —
зеркало PositionJournal [ФАКТ journal.py:67-199] и AuditJournal
[ФАКТ audit_ledger/journal.py:76-124].

### 8.2. Закрытые словари v1 (ED-13; расширение — только решение владельца, N-20)

```
ORDER_STATE_VALUES         = {PENDING, FILLED, APPLIED, CANCELLED}
FILL_STATE_VALUES          = {CREATED, APPLIED, VOIDED}
ORDER_SIDE_VALUES          = {BUY, SELL}
ORDER_QUANTITY_BASIS_VALUES= {POLICY_FIXED_VALUE, POLICY_MAPPING,
                              EXIT_REMAINING_POSITION}
CANCELLATION_REASONS       = {RESET, EXECUTION_WINDOW_EXPIRED,
                              PRICE_EVIDENCE_UNAVAILABLE,
                              PRICE_EVIDENCE_INVALID}
# PHASE 1.7 (U-4, ратифицировано): причина ELIGIBLE_BAR_NOT_PROCESSED
# УДАЛЕНА — skip-политика ED-6 ратифицирована (не-accepted события
# пропускаются, не потребляют окно и не отменяют ордер); причина
# не имела триггера; неиспользуемый элемент закрытого словаря удалён
# ДО реализации (N-20-совместимо)
EXECUTION_RECORD_KINDS     = {order_created, fill_created, fill_applied,
                              order_cancelled, reset_cancelled, recovery_ack,
                              order_not_created, fill_voided,
                              execution_blocked, execution_protocol_violation,
                              execution_evaluation_error}
EXECUTION_JOURNAL_SOURCES  = {EXECUTION}
EXECUTION_REASON_CODES     = {EXECUTION_NOT_PERMITTED, OUTSTANDING_ORDER_EXISTS,
                              POSITION_OPEN_ENTRY_IGNORED, NO_OPEN_POSITION_EXIT,
                              QUANTITY_UNAVAILABLE, DIRECTION_UNAVAILABLE,
                              PRICE_EVIDENCE_UNAVAILABLE, PRICE_EVIDENCE_INVALID,
                              DUPLICATE_CONTENT_NOOP, CONFLICTING_REQUEST,
                              PROTOCOL_VIOLATION, JOURNAL_DEFECT}
ELIGIBLE_PRICE_EVENT_KINDS = {BAR_CLOSED}   # v1; ED-6
```

Минимум §6.7 задания покрыт: ORDER_CREATED/FILL_CREATED/FILL_APPLIED/
ORDER_CANCELLED/RESET_CANCELLED/RECOVERY_ACK — kind'ы `order_created`,
`fill_created`, `fill_applied`, `order_cancelled`, `reset_cancelled`,
`recovery_ack`.

### 8.3. Публичный API журнала (удовлетворяет будущему требованию H.7.4)

[ФАКТ требование] `DOWNSTREAM_INTEGRATION.md` §4 п.2 (H.7.4): слой-журнал
H.7.5 становится источником Audit Ledger при условии per-record
identity-хеша (record_sha256) и digest()/digest_for(). Публичный API
(прецедент JournalDigestSource [ФАКТ `PUBLIC_API_AND_DEPENDENCIES.md`
§4 H.7.4; journal.py:125-199 VPM]):

```
all_records() / journal_for(rid) / count() / count_for(rid) /
last_record() / digest() / digest_for(rid) /
verify_record(record) / verify_digest(expected) /
verify_continuity() / rebuild_payload(record)
```

**(PHASE 1.5 — точная семантика verify-функций; РОВНО та же
семантика у PositionJournal [ФАКТ journal.py:161-195,
пере-верифицировано на `102c9c39…`]):** `verify_continuity()` —
БЕЗ аргументов; проверяет непрерывность record_index (0..n-1)
ВСЕГО журнала; проверка непрерывности произвольной выборки НЕ
поддерживается НИ ОДНИМ публичным методом; `verify_record(record)` —
проверка record_sha256 ОДНОЙ отдельной записи. Нормативная
последовательность PJ-инспекции K2a (R §6.7 шаг 2): выборка через
`all_records()`/`journal_for(rid)` → `verify_continuity()` всего
журнала → `verify_record(record)` найденных записей → количество
кандидатов + identity-связка.

append — ТОЛЬКО внутренняя операция движка (единственный писатель —
прецедент AL-2 [ФАКТ audit_ledger/journal.py:76-86]). Порядок
append-before-state: журнальная запись успешна ДО мутации реестров
(прецедент PD-13/PD-17 [ФАКТ]; AL-2 append-before [ФАКТ]).

## 9. Протокол двух журналов и recovery — сводка

Каноническая последовательность применения (glue-исполнение; ED-10):

```
Шаг 1  ExecutionJournal: append fill_created (ордер PENDING→FILLED)
Шаг 2  glue: vpm.apply(ИСХОДНЫЙ signal, ИСХОДНЫЙ verdict, ExecutionPrice)
       — VPM append-ит собственный PositionTransition
Шаг 3  ExecutionJournal: append fill_applied — ПОСЛЕ верификации
       всех якорей перехода через публичные is_applied()/transition_for()
```

Recovery обрабатывает сбой между ЛЮБОЙ парой шагов (матрица точек
сбоя K0-K3/K2a/KA/KB и полная матрица шести именованных мутаций +
PHASE 1.3-точек M3a2/M6a — `RECOVERY_AND_RESET_PROTOCOL.md §2);
идемпотентные pre-checks делают каждый шаг повторобезопасным; при
непоказуемой согласованности — fail-closed EXECUTION_BLOCKED (никогда
не «тихое продолжение», никогда слепой повторный apply: повторный
`apply()` VPM — PositionStateError по state-registry [ФАКТ guard 4b],
а НЕ успешный идемпотентный replay). **[PHASE 1.3] Верификация
перехода — СОВМЕСТНАЯ (реестры И PositionJournal): append-before-state
окно VPM ([ФАКТ] manager.py:995-1008/1058-1068) оставляет
is_applied()==False/transition_for()==None при наличии перехода в PJ
(точка M3a2/K2a) — пустые реестры НИКОГДА не доказывают
неприменение; шести-состояное доказательство — R §6.2; INV-15
пере-формулирован. **[PHASE 1.4] Ack требует РЕКОНСТРУКЦИИ операционного
состояния VPM (INV-21; ED-30):** в состоянии E2 (переход в PJ, реестры
пусты) append fill_applied РАЗРЕШЁН ТОЛЬКО после РОВНО семи-шаговой
последовательности R §6.7 (детекция E2 → verify PJ/identity → публичный
`vpm.recover()` — РОВНО ОДИН проход на recovery-сессию, glue-шаг →
verify recovery_status == RECOVERED → verify is_applied/transition_for →
verify якорей/watermark'ов → fill_applied); отказ любого шага → Outcome 3.
Matching PJ-переход — НЕОБХОДИМОЕ, но НЕ достаточное условие ack.
[ФАКТ] гарантия реконструкции: публичный recover() VPM детерминированно
воспроизводит операционное состояние из собственного журнала
(state_registry/transition_map/slots; оба watermark'а + якорь
НЕЗАВИСИМО; дефект журнала → UNRECOVERED fail-closed) [ФАКТ
manager.py:1315-1373/1540-1669]. Номенклатура (R §3.1 п.5/§3.3):
`ExecutionEngine.recover()` (свой EJ) vs `VirtualPositionManager.recover()`
(свой PJ; glue); не-квалифицированное «recover()» в нормативных шагах
запрещено. **[PHASE 1.5] Recovery API precision и границы recovery-
сессии:** (а) verify-функции журналов имеют ТОЧНУЮ семантику:
`verify_continuity()` — без аргументов, непрерывность record_index
ВСЕГО журнала (проверка непрерывности выборки НЕ поддерживается);
`verify_record(record)` — integrity ОДНОЙ записи [ФАКТ journal.py:
161-195]; PJ-инспекция K2a — выборка через all_records()/
journal_for(rid) → verify_continuity() всего PJ → verify_record()
найденных записей → количество кандидатов + identity (R §6.7 шаг 2);
(б) recovery-сессия формально определена (R §3.3.1): единица
кардинальности РОВНО ОДНОГО глобального VPM-прохода; РОВНО
ДВЕНАДЦАТЬ нормативных шагов от остановки доставки до возобновления
(PHASE 1.6 — расширен из девяти шагов PHASE 1.5); завершение
— после допустимого исхода (APPLIED/VOIDED/EXECUTION_BLOCKED)
КАЖДОГО незавершённого ордера; (в) E1 при неудачном VPM-recovery —
ТОЛЬКО при полном независимом доказательстве отсутствия перехода
(R §6.4 п.г; иначе E6 → Outcome 3). **[PHASE 1.6] Раздельная
авторизация E2/E4 в сессии:** проход `vpm.recover()` запускается
РОВНО детекцией E2 (при ОТСУТСТВИИ E2 проход НЕ выполняется ни при
каких E4 — E4 остаётся Outcome 3 по умолчанию, ED-29);
E2-запущенный глобальный проход физически replay-ит и записи,
связанные с E4 (проход глобален [ФАКТ manager.py:1315-1373]), но
этот технический replay НЕ является авторизацией разрешения E4; ни
один E4-ордер не получает fill_applied/fill_voided/завершённого
RESET-исхода на основании recovery_status == RECOVERED — RECOVERED
есть статус replay-механики VPM, НЕ гейт согласованности и НЕ
доказательство согласованности каждого runtime_instance_id [ФАКТ
manager.py:274-279]; EXG-гейт §4 остаётся обязательным. Ограничение честности: v1 H.7.5 — in-memory;
восстановление — ТОЛЬКО из доступного/реинжектированного журнала с
валидными записями; durable restart/snapshot restoration — H.7.6
(PD-13-зеркало [ФАКТ]; §6.8 задания). In-memory журнал НЕ переживает
завершение процесса — это заявлено явно, не скрыто; РОВНО три уровня
восстановления (L1/L2/L3) — R §10.2: рестарт ОС-процесса в v1
НЕ восстанавливается ([ОТЛОЖЕНО/DEFERRED] H7.6).
**[PHASE 1.7] Кардинальность recovery-сессии уточнена (исправление
6.1): МАКСИМУМ ОДИН глобальный VPM-проход за сессию; РОВНО ОДИН
проход при ≥1 E2; НОЛЬ проходов при отсутствии E2 независимо от E4;
per-ордерный ЗАПРЕЩЁН (R §3.3 п.1/§3.3.1; устранено противоречие
«РОВНО ОДИН vs ноль» PHASE 1.6). EXG дополнен per-rid результатами
(EXG_RID_PASSED/EXG_RID_FAILED) и общим результатом сессии
(SESSION_PASSED/SESSION_FAILED) — R §4.1 (исправление 6.2);
параметр `reset_state` удалён из blueprint recover() (исправление
6.3 — B §3/ROADMAP §2.2); ED-29 ратифицирован в редакции умолчания
(Outcome 3 — единственное поведение v1 для E4; альтернативы
re-delivery/reconstruction [ОТЛОЖЕНО/DEFERRED] за пределы v1).
**[PHASE 1.8] EXG-5/E4-согласование и результаты EXG-гейта
уточнены (§4 ТЗ PHASE 1.8; R §4/§4.1):** EXG-5 разведён на
(A) обычный незавершённый K1/K2 — разрешение ТОЛЬКО через
определённый recovery-протокол (R §3.2/§6.7/§6.4) — и (B) E4 —
ДОПУСТИМЫЙ ТЕРМИНАЛЬНЫЙ fail-closed исход (Outcome 3 EXECUTION_
BLOCKED; ED-29; незавершённые записи EJ/PJ СОХРАНЯЮТСЯ; НИ
fill_applied, НИ fill_voided, НИ повторного apply, НИ повторной
доставки ResetNotice, НИ отдельного VPM recover; E2-запущенный
глобальный replay НЕ трактуется как авторизация E4; execution_
blocked фиксируется с причиной и доказательственными якорями;
доставка rid НЕ возобновляется): согласованный сохранённый
blocked-состояние НЕ является ни дефектом EXG, ни EXG_RID_FAILED,
ни основанием SESSION_FAILED. **Семантика EXG_RID_PASSED:** «глобальная
и per-rid проверка целостности и согласованности успешна; ВСЕ
незавершённые операции rid имеют допустимый протокольный исход,
включая разрешённый fail-closed EXECUTION_BLOCKED для E4» —
EXG_RID_PASSED НЕ означает, что каждый ордер исполнен / каждый филл
применён / E4 восстановлен / доставка E4 разрешена; E4-rid МОЖЕТ
иметь EXG_RID_PASSED как доказательство согласованности сохранённого
blocked-состояния; флаг/состояние EXECUTION_BLOCKED сохраняется;
доставка E4 НЕ возобновляется; EXG_RID_FAILED — только для
настоящего дефекта/противоречия/непоказуемости/нарушения протокола.
**SESSION_PASSED/SESSION_FAILED:** SESSION_PASSED возможен при
смешанной сессии (E2 успешно реконструирован; E4 остаётся EXECUTION_
BLOCKED; глобальные журналы целостны; независимые rid проходят
собственный EXG; доставка возобновляется ТОЛЬКО для разрешённых
независимых rid; E4 НЕ возобновляется); SESSION_FAILED — ТОЛЬКО при
настоящем дефекте (глобальная целостность, неудача VPM replay,
EXG_RID_FAILED, неразрешённая операция без допустимого исхода); при
дефекте ГЛОБАЛЬНОЙ целостности EJ/PJ никакого частичного
возобновления НЕТ. Сценарная детализация (различение ожидаемой
блокировки и дефекта согласованности) — §12.8 (сц.51-58).
**[PHASE 1.1]** Восстановление ИСХОДНЫХ входных объектов apply()
(SignalRecord/RiskVerdict/ExecutionPrice) — отдельный контракт
(RECOVERY §8; ED-22): hash'и сами по себе объекты не
реконструируют [ФАКТ guard 1 apply — isinstance-проверки]; EJ
хранит минимальные канонические reconstruction-данные (Option A —
основной механизм), опциональный доверенный resolver — ТОЛЬКО
верификация (Option B).

## 10. RESET — сводка

RESET имеет приоритет над ожидающими филлами. Порядок (ED-12;
детально — `RECOVERY_AND_RESET_PROTOCOL.md` §5-§6): (1) обнаружение и
валидация ResetNotice (DC-2 [ФАКТ]); (2) отмена всех outstanding
ордеров старой эпохи (PENDING→CANCELLED + записи order_cancelled);
(3) append служебной записи reset_cancelled (+ fill_voided для
филлов без применения — НО решение о VOIDED принимается ТОЛЬКО после
VPM-инспекции по РОВНО трём исходам Outcome 1/2/3 (R §6; ED-25):
отсутствие fill_applied не доказывает неприменение); (4) вызов
СУЩЕСТВУЮЩЕГО RESET-контракта VPM — `vpm.on_reset(notice)`
(RESET_CLEARING по PD-11 [ФАКТ]; семантика VPM НЕ меняется); (5)
верификация согласованности обеих сторон (публичные якоря); (6)
блокировка исполнения при любом рассогласовании. **[PHASE 1.2]**
Раздельные состояния RESET — R §5.3 (пере-формулирован): FILLED
old-epoch ордера разрешаются ИСКЛЮЧИТЕЛЬНО тройкой исходов §6
(безусловное «FILLED → VOIDED» снято); RESET не перезаписывает
историю применений VPM (INV-18). Филл старой эпохи не может быть
применён после RESET (эпохальные проверки + структурный бэкстоп
guard 4 EPOCH_MISMATCH VPM [ФАКТ]); журнальная история НИКОГДА не
удаляется и не сбрасывается (DC-2(б) [ФАКТ]). **[PHASE 1.3]**
VPM RESET-путь имеет окно append-before-state: append reset-наблюдения
и RESET_CLEARING [ФАКТ manager.py:1263-1284] ПРЕДШЕСТВУЕТ мутациям
_apply_reset_state [ФАКТ :1286-1309] — состояние «reset-записи в PJ,
reset-состояние не завершено» (R §2.1 M6a; §7.4; состояние E4 §6.2)
по умолчанию → Outcome 3 EXECUTION_BLOCKED (две опциональные
альтернативы — ТОЛЬКО по решению владельца: (i) re-delivery — ED-29 +
TOBL-R1(a); (ii) reconstruction публичным `vpm.recover()` — PHASE 1.4
[ФАКТ-анализ: `_replay_reset_observation` + replay RESET_CLEARING
детерминированно воспроизводят `_apply_reset_state` БЕЗ новых
reset-записей; ED-29 дополнен; TOBL-R1(b); R §7.5]; никакой гарантии
завершаемости VPM сверх публичного vpm.recover() не изобретается).
**[PHASE 1.9 — актуальная норма (PHASE 1.7/1.8): ED-29 РАТИФИЦИРОВАН
PHASE 1.7 в редакции умолчания — Outcome 3 EXECUTION_BLOCKED —
ЕДИНСТВЕННОЕ поведение v1; ОБЕ альтернативы [ОТЛОЖЕНО/DEFERRED] за
пределы v1; приведённый выше оборот «две опциональные альтернативы —
ТОЛЬКО по решению владельца» — историческая формулировка
PHASE 1.3-1.4, НЕ действующий контракт v1.]** Решение о VOIDED — по шести-состояному совместному
доказательству (реестры И PJ — R §6.2).

## 11. Граница с H.7.4 Audit Ledger

**[ФАКТ]** (`DATA_CONTRACTS.md` §11; `AUDIT_LAYERS` [ФАКТ
audit_ledger/dictionaries.py:41-47]): слой EXECUTION зарезервирован
в DC-9, но в v1 НЕ активирован: `observe("EXECUTION", …)` →
AuditInputError (fail-closed; [ФАКТ] `DATA_CONTRACTS_H7_4.md` §7 —
enabled_layers v1 = {DECISION_STREAM, SIGNAL, RISK, POSITION, LEDGER}
РОВНО; [ФАКТ] `AUDIT_RECORD_MODEL.md` §5 — строка EXECUTION
«ЗАРЕЗЕРВИРОВАНО»).

**[РАТИФИЦИРОВАНО ED-14 — PHASE 1.7; историческая метка «[ПРЕДЛОЖЕНИЕ ED-14]» superseded]** — граница будущего расширения (БЕЗ изменения H.7.4 в этой задаче):

1. H.7.5 владеет ТОЛЬКО собственным журналом; единственный писатель
   глобальной chain — Audit Ledger (N-10/PD-19 [ФАКТ]); H.7.5 не
   вызывает ни одного метода AuditLedger.
2. Активация слоя EXECUTION — ОТДЕЛЬНАЯ будущая фаза расширения
   H.7.4 ПОСЛЕ приёмки архитектуры и реализации H.7.5: владелец
   расширяет enabled_layers (ядро Ledger не меняется [ФАКТ
   `DOWNSTREAM_INTEGRATION.md` §4 п.5]); закрытая per-kind таблица
   извлечения якорей дополняется позициями EXECUTION с якорями
   order_sha256/fill_sha256 (расширение закрытой таблицы — решение
   владельца [ФАКТ] там же §4 п.3).
3. Публичный контракт источника, который H.7.4 потребует от журнала
   H.7.5 (JournalDigestSource [ФАКТ PUBLIC_API §4 H.7.4]):
   `all_records()`, `count()`, `count_for(rid)`, `digest()`,
   `digest_for(rid)` — покрыты §8.3; per-record `record_sha256` на
   каждой записи — покрыт §8.1. Условие приёмки источника
   сформулировано в H.7.4 заранее [ФАКТ DOWNSTREAM §4 п.2].
4. До активации слой H.7.5 остаётся вне Audit Ledger; наблюдаемость
   EXECUTION_NOT_PERMITTED и иных отказов — через собственный
   ExecutionJournal (§2 п.3) и будущий adapter-glue.
5. Запрет на «досрочную эмуляцию» слоя: никакой glue не подаёт
   записи H.7.5 в observe() до отдельной ратификации (fail-closed
   AuditInputError всё равно отклонит [ФАКТ]).

## 12. Матрица сценариев (PHASE 1.1 — 26 случаев; §11 задания)

Формат: вход/предусловия; ожидаемое состояние и переход; журнальные
записи (ExecutionJournal = EJ; PositionJournal = PJ); эффект VPM;
recovery/fail-closed; ссылка на решение/блокер. Ссылки на документы:
L = `VIRTUAL_ORDER_LIFECYCLE.md`, P = `EXECUTION_PRICE_POLICY.md`,
E = `EVENT_ORDERING_AND_VPM_INTEGRATION.md`, R =
`RECOVERY_AND_RESET_PROTOCOL.md`. Метки: ED-x — поведение
ратифицировано владельцем (PHASE 1.7; `OWNER_DECISION_MATRIX.md`
§2; историческая метка «[ПРЕДЛОЖЕНИЕ] — поведение
ратифицируется ED-x» superseded); [ФАКТ] — детекция/исход
определены принятым upstream-контрактом.

### 12.1. Создание ордера (pre-flight; позиционный handoff)

| # | Сценарий (вход/предусловия) | Состояние/переход | EJ-записи | VPM/PJ | Recovery / fail-closed | Ссылка |
|---|---|---|---|---|---|---|
| 1 | Allowed ENTRY, позиция FLAT (валидный снимок: status=FLAT [ФАКТ view]), execution_enabled=True | ордер создан PENDING; позже FILLED→APPLIED | order_created; fill_created; fill_applied | transition(OPENED) при apply | K0-K3 применимы | §4.7.4; ED-21 |
| 2 | Allowed ENTRY при уже открытой позиции (status=OPEN) | ордер НЕ создаётся | order_not_created(POSITION_OPEN_ENTRY_IGNORED; audit-only) | НЕТ (в FILL-режиме VPM-диагностика ENTRY@OPEN недостижима — честное различие журналов) | не применим; продолжение | PD-2-зеркало; L §5 п.4 |
| 3 | Allowed EXIT при открытой позиции (status=OPEN; remaining_qty>0) | ордер создан; quantity = весь remaining_qty; FILLED→APPLIED | order_created; fill_created; fill_applied | transition(CLOSED) | K0-K3 | PD-5; §4.5 |
| 4 | Allowed EXIT при FLAT | ордер НЕ создаётся | order_not_created(NO_OPEN_POSITION_EXIT) | НЕТ | продолжение | PD-18-зеркало; §4.7.4 |
| 5 | PositionView отсутствует (rid неизвестен VPM; позиция view == None [ФАКТ manager.py:1731]) | ордер НЕ создаётся | order_not_created(POSITION_VIEW_UNAVAILABLE) | НЕТ | fail-closed диагностика; продолжение | ED-21 §4.7.7 (РАТИФИЦИРОВАНО PHASE 1.7) |
| 6 | Устаревший PositionView (snapshot binding != живым watermark'ам; §4.7.5) | ордер НЕ создаётся | order_not_created(POSITION_VIEW_STALE) | НЕТ | fail-closed; повторный шаг обязан взять свежий снимок | ED-21 §4.7.5 (РАТИФИЦИРОВАНО PHASE 1.7) |
| 7 | PositionView с неоднозначным слотом (>1 открытых слот) | ордер НЕ создаётся; инцидент | order_not_created(POSITION_VIEW_AMBIGUOUS) | НЕТ (view режет PositionInputError [ФАКТ manager.py:1749]) | инцидент владельцу | §4.7.7; U-9 [ОТЛОЖЕНО] |
| 8 | ENTRY: quantity order-доказательства != policy.quantity_for() (дефект сборки) | ордер НЕ создаётся (или отказ ДО fill_created при расхождении на pre-flight) | order_not_created(QUANTITY_UNAVAILABLE) либо отказ pre-flight | НЕТ | fail-closed; владелец (дефект glue) | INV-9; L §6 п.6 |
| 9 | EXIT: quantity != текущий remaining_qty на pre-flight | филл НЕ создаётся; ордер остаётся PENDING | отказ pre-flight (диагностика) —[state ордера не меняется] | НЕТ | повторная попытка на следующем допустимом баре | INV-9; ED-20 |

### 12.2. Recovery и реконструкция входных объектов (ED-22/ED-25)

| # | Сценарий | Состояние/переход | EJ-записи | VPM/PJ | Recovery / fail-closed | Ссылка |
|---|---|---|---|---|---|---|
| 10 | Missing SignalRecord при recovery (payload не реконструируется / нет в EJ) | K1-завершение невозможно | — | apply НЕ вызывается | fail-closed: EXECUTION_BLOCKED (K1-ордер заморожен FILLED; применение не выполняется; владелец; RESET-путь может VOIDED по §6.5 R-документа) | ED-22; R §8 |
| 11 | Missing RiskVerdict при recovery | аналогично 10 | — | apply НЕ вызывается | fail-closed: EXECUTION_BLOCKED | ED-22; R §8 |
| 12 | Missing ExecutionPrice при recovery (fill_created без price-payload — дефект сборки) | K1-завершение невозможно | — | apply НЕ вызывается | fail-closed: EXECUTION_BLOCKED (реконструкция цены из другого источника ЗАПРЕЩЕНА — fallback-запрет) | ED-22; P §5 |
| 13 | Реконструированный объект с НЕСОВПАДАЮЩИМ хешем (lineage-сверка провалилась: signal_sha256/verdict_sha256/execution_price_sha256 != order-lineage) | реконструированный объект ОТВЕРГНУТ ДО apply | execution_blocked | apply НЕ вызывается | fail-closed: EXECUTION_BLOCKED; НИКАКОЙ тихой подмены; владелец | ED-22; конструкторы fail-closed [ФАКТ model.py:169-172; pricing.py §2.2 п.9] |
| 14 | fill_created существует; VPM-переход ОТСУТСТВУЕТ — доказательство СОВМЕСТНОЕ (is_applied==False; transition_for==None; PJ-инспекция glue перехода НЕ находит — состояние E1 §6.2 R-документа; PHASE 1.3: реестры в одиночку НЕ авторитетны — окно M3a2) | K1: ордер FILLED; обязательство живо | fill_created (был) | перехода нет (ни в реестрах, ни в PJ) | завершение шагов 2-3 протокола при продолжении обработки window-события при ОТКРЫТОМ окне (цена — из recovery_inputs, ED-22; ED-27); закрытое окно без RESET → fail-closed по умолчанию (правило закрытого окна R §3.2) | R §3.2; K1; §6.2 E1 |
| 14a | **(PHASE 1.3; последовательность дополнена PHASE 1.4/ED-30) fill_created существует; переход ЕСТЬ ТОЛЬКО В PJ (is_applied==False; transition_for==None — окно append-before-state VPM M3a2/K2a) | K2a: ордер FILLED; применение состоялось, ephemeral-мутации не завершились | fill_created (был); fill_applied (recovery) | переход в PJ [ФАКТ manager.py:995-1008/1058-1068]; реестры пусты [ФАКТ] | РОВНО последовательность §6.7 (ED-30; R-документа): verify PJ/identity → glue выполняет публичный vpm.recover() (ОДИН проход на сессию) → verify recovery_status == RECOVERED → verify is_applied/transition_for экспонируют переход → verify всех якорей/watermark'ов → append fill_applied; отказ любого шага → Outcome 3; НЕ повторный apply; НЕ VOIDED; НЕ «дочистка» реестров glue | R §6.2 E2/§6.7; K2a/M3a2; §12.5 сц.8/10/18-21 |
| 15 | fill_created существует; VPM-переход ЕСТЬ; fill_applied ОТСУТСТВУЕТ (окно K2) | K2: ордер FILLED; переход в PJ/реестрах | fill_created (был); fill_applied (recovery) | переход ЕСТЬ [ФАКТ is_applied/transition_for] | верификация ВСЕХ якорей → append fill_applied (recovery; FILLED→APPLIED); расхождение якорей → Outcome 3 | R §6 Outcome 1; ED-25 |
| 16 | Окно K2, ЗА которым следует RESET (§6 задания) | до RESET: Outcome 1/2/3 решается по §6 R-документа; fill не может быть помечен VOIDED из-за отсутствия ack | fill_applied (Outcome 1) или fill_voided+reset_cancelled (Outcome 2) или execution_blocked (Outcome 3) | Outcome 1: переход уже есть; Outcome 2: сброс штатный | точно три исхода (R §6): 1 — verify+append fill_applied, затем RESET; 2 — verify-не-применён+VOIDED+RESET; 3 — EXECUTION_BLOCKED, владелец | ED-25; R §6 |
| 17 | VPM reset СУЩЕСТВУЕТ; EJ reset-ack ОТСУТСТВУЕТ (сбой RK1-обратный: vpm.on_reset выполнен, EJ-шаги 2-3 не записаны — api-reset или дефект порядка) | ордера old-epoch всё ещё PENDING/FILLED в EJ; VPM уже в новой эпохе | order_cancelled(RESET; late-ack); fill_voided (Outcome 2) или fill_applied (Outcome 1 для K2); reset_cancelled(late) | reset уже применён (repeat notice → no-op+observation [ФАКТ manager.py:1129-1148]) | поздняя ретро-фиксация шагов 2-3 + верификация; расхождение → blocked | ED-25; R §6.4-§6.5 |
| 18 | EJ reset-записи СУЩЕСТВУЮТ; VPM reset ОТСУТСТВУЕТ (сбой RK1: EJ-отмены записаны, vpm.on_reset не выполнен) | EJ: отмены; VPM: старая эпоха жива | reset_cancelled (был) | сброс НЕ применён | повторная доставка ResetNotice → vpm.on_reset (первый полный сброс); verify | R §5.4 RK1 |
| 19 | ВАЖНО (PHASE 1.3: расширен и ДО reset): is_applied==False/transition_for==None — НЕ доказательство неприменения НИ ПОСЛЕ VPM-reset (reset_ephemeral чистит state_registry/transition_map [ФАКТ manager.py:166-176]), НИ В окне append-before-state ДО reset (переход в PJ при пустых реестрах [ФАКТ manager.py:995-1008/1058-1068]; журнал сохранён DC-2(б)) | old-epoch fill: применение уже могло быть (состояния E2/E5 §6.2 R-документа) | — | реестры пусты; ПЕРЕХОД жив в PJ [ФАКТ] | Outcome-решение ТОЛЬКО по СОВМЕСТНОМУ доказательству (реестры И PJ-инспекция glue — публичный vpm.journal) — R §6.2 шести-состояный протокол; иначе Outcome 3 | ED-25; R §6.2; §12.5 сц.10 |

### 12.3. Цена, события, интеграция

| # | Сценарий | Состояние/переход | EJ-записи | VPM/PJ | Recovery / fail-closed | Ссылка |
|---|---|---|---|---|---|---|
| 20 | Risk denied (allowed=False) | ордер НЕ создаётся | НЕТ (доказательства — RiskJournal) | НЕТ (apply не вызывается) | не применим | DC-6 [ФАКТ]; PERMITTED ≠ приказ |
| 21 | Исполнение запрещено (execution_enabled=False) | fail-closed результат | order_not_created(EXECUTION_NOT_PERMITTED) | НЕТ | продолжение; отказ наблюдаем | ED-18; N-12 |
| 22 | Price provider получает ЯКОРЬ БЕЗ bar-payload (с evidence без OHLC) | цена НЕ собирается; провайдер отказ | отказ → order_cancelled(PRICE_EVIDENCE_UNAVAILABLE/INVALID) | НЕТ | никакой выдумки OHLC [ФАКТ-запрет]; ордер отменён явно | ED-23; P §1.4 |
| 23 | Bar-payload и event-якорь НЕ совпадают (payload чужого события/эпохи; seq ≤ after_seq; state_version_after None) | evidence отвергнут | order_cancelled(PRICE_EVIDENCE_INVALID) | НЕТ | pre-flight п.5 (якоря) + causality [ФАКТ pricing.py:360] | ED-23; P §3 |
| 24 | Пропущенный bar OPEN (ключ open отсутствует/невалиден) | evidence отвергнут provider'ом | order_cancelled(PRICE_EVIDENCE_INVALID/UNAVAILABLE) | НЕТ | H3 сам режет невалидные payload'ы [ФАКТ events.py:102-131]; defensive-проверка provider'а | ED-23; P §1.4 |
| 25 | Неверная интерпретация price_time (bar-open метка приписана event_time) | НЕ возникает в корректной реализации: PHASE 1.7 ратифицирован EVENT_TIME_ABSENT_DECLARED (price_time=None); event_time остаётся исходной меткой события и НЕ трактуется как время бара/исполнения; identity цены детерминирована | — | — | PHASE 1.7: ED-7 (происхождение цены) и ED-24/U-14 (price_time) РАТИФИЦИРОВАНЫ (P §7) | ED-7/ED-24 [РАТИФИЦИРОВАНО — PHASE 1.7] |
| 26 | Дубликат сигнала / конфликтующий ордер (тот же ключ (rid, epoch, decision), другой контент) | no-op (идентичный) / ExecutionStateError (конфликт) | НЕТ / execution_protocol_violation | НЕТ | L §3 | ED-4 |

Дополнительные интеграционные сценарии (перенесены без изменений из
PHASE 1/1.1, сохраняют статус; PHASE 1.2-уточнения в скобках): H5
singleton-run изменение поведения (E §5.7-§5.8; TOBL-H5-1…9; E-T11 —
при провале любого обязательства **[БЛОКИРОВАНО]**); несколько
runtime_instance_id с интерливингом (E §6; E-T8); VPM watermark
продвинулся до отложенного филла (PHASE 1.2: для PENDING-ордера
невозможно штатно — окно разрешается до advance (ED-27; INV-17a/17b);
если наблюдается — дефект glue → гейт окна/fail-closed execution_blocked;
E §8); старо-эпохальный филл после RESET (R §5.2: неприменим —
эпохальные проверки + guard 4 EPOCH_MISMATCH [ФАКТ]; решение о
FILLED-без-ack — ТОЛЬКО три исхода R §6, R §5.3); RESET при
outstanding-ордере (R §5); не-accepted допустимый бар (P §4:
skip-политика ED-6; окно не потребляется); тиковое исполнение
(P §2.4 — вне v1; PHASE 1.2: промежуточный тик отменяет ордер по
окну — ED-27); приостановка H.6 (E §7; ED-17).

### 12.4. Матрица сценариев PHASE 1.2 (26 случаев; §7 задания PHASE 1.2)

Формат: вход/предусловия; ожидаемый результат; статус
[ПОДДЕРЖАНО / SUPPORTED] — следует из принятых контрактов и/или
ратифицированного контракта пакета; РАТИФИЦИРОВАНО ED-x (PHASE 1.7) —
поведение ратифицировано владельцем (исторические метки PHASE 1.2
«[ПРЕДЛОЖЕНИЕ / PROPOSED] — поведение ратифицируется ED-x» и
«[ВОПРОС ВЛАДЕЛЬЦУ / OWNER DECISION REQUIRED]» superseded —
`OWNER_DECISION_MATRIX.md` §2); [БЛОКИРОВАНО / BLOCKED]. Ссылки: E = EVENT_ORDERING; P =
EXECUTION_PRICE_POLICY; R = RECOVERY_AND_RESET_PROTOCOL;
L = VIRTUAL_ORDER_LIFECYCLE.

| # | Сценарий | Ожидаемый результат | Статус | Ссылка |
|---|---|---|---|---|
| 1 | Сигнал S, немедленно за ним элигибильный BAR_CLOSED T | канонический fill: fill_created → apply(S) до advance(T) → fill_applied → advance(T); watermark-трассировка E §3.1.1 | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-15/ED-27 — PHASE 1.7] | E §3; ARCH §12.1 сц.1 |
| 2 | S, затем ОДНО accepted MARKET_DATA_UPDATE, затем T | order_cancelled(EXECUTION_WINDOW_EXPIRED) ДО advance(тика); T ничего не заполняет; apply(S) не выполняется | [РАТИФИЦИРОВАНО ED-27 — PHASE 1.7] (следствие [ФАКТ] guard 3+PD-20) | E §1.3; L §4 |
| 3 | S, затем НЕСКОЛЬКО accepted-событий до T | отмена на ПЕРВОМ промежуточном accepted-событии (окно = один слот); последовательность S→U1→U2→T→apply(S) НЕВАЛИДНА по построению | [РАТИФИЦИРОВАНО ED-27 — PHASE 1.7]; отложенное исполнение [БЛОКИРОВАНО] v1 | E §1.3; P §2.2 |
| 4 | T из другого runtime-инстанса | изоляция S-5 [ФАКТ]: fill-фаза события касается только ордеров своего rid; окно/ордера других экземпляров не затронуты (пер-экземплярные потоки) | SUPPORTED [ФАКТ изоляция] | E §6 |
| 5 | T из другой эпохи | qualification-отказ: stream_epoch != order.stream_epoch → cancel (EXECUTION_WINDOW_EXPIRED) ДО advance, либо INVALID_ANCHORS от provider; никаких cross-epoch заполнений; после RESET — guard 4 EPOCH_MISMATCH [ФАКТ] | SUPPORTED [ФАКТ + ED-27] | P §1.4.2 п.7; R §5.2 |
| 6 | T с невалидным/отсутствующим OHLC | H3 режет на входе [ФАКТ events.py from_mapping]; defensive: PriceEvidenceUnavailable(INVALID_STRUCTURE) → order_cancelled(PRICE_EVIDENCE_*) ДО advance; никакой фабрикации OHLC | SUPPORTED [ФАКТ + ED-23] | P §1.4.2 п.1/п.5 |
| 7 | T с невалидной связкой event/time (payload чужого события; seq ≤ after_seq; state_version_after None) | INVALID_ANCHORS → cancel ДО advance; причинность validate_execution_price_causality отвергает цену чужого события | SUPPORTED [ФАКТ pricing.py:360 + ED-23] | P §1.4.2 п.2/п.7; P §3 |
| 8 | T с валидной ценой, но watermark VPM уже продвинулся (УЖЕ ЗАКРЫТОЕ окно; PHASE 1.3 уточнение) | штатно невозможно для PENDING (окно разрешено до advance — INV-17a); если наблюдается: гейт окна 2.0-б — НЕ fill, НИКАКОЙ ретроспективной отмены с причиной EXECUTION_WINDOW_EXPIRED («отмена до advance» была бы ложью); fail-closed execution_blocked + execution_protocol_violation, ордер заморожен PENDING, владелец (INV-20) | SUPPORTED fail-closed [ФАКТ guard 3] + [РАТИФИЦИРОВАНО ED-27 — PHASE 1.7; PHASE 1.3 INV-20] | E §3.1 шаг 2.0-б/§8; ARCH §12.3; §12.5 сц.7 |
| 9 | price_time отсутствует (семантика не ратифицирована — ИСТОРИЧЕСКИЙ сценарий PHASE 1.2) | PHASE 1.7: ратифицирован EVENT_TIME_ABSENT_DECLARED (price_time=None) → контрактно-полный ExecutionPrice собираем; прежняя блокировка fill-фазы (U-14) СНЯТА | РАТИФИЦИРОВАНО ED-24 (PHASE 1.7); блокировка снята | P §7.2/§7.3 |
| 10 | price_time присутствует (EVENT_TIME_PROVIDED — НЕ выбранный вариант) | PHASE 1.7: ратифицирован EVENT_TIME_ABSENT_DECLARED; EVENT_TIME_PROVIDED НЕ выбран — активация возможна только как БУДУЩЕЕ owner-решение с новой price_policy_version (без смешения прогонов); молчаливое заполнение event_time запрещено | РАТИФИЦИРОВАНО ED-24 (PHASE 1.7): вариант EVENT_TIME_ABSENT_DECLARED | P §7.2 |
| 11 | RESET при PENDING-ордере | PENDING→CANCELLED(RESET) ДО vpm.on_reset (INV-10; R §5.1 шаг 2) | SUPPORTED [ФАКТ DC-8 + ED-12] | R §5.1 |
| 12 | RESET после FILL_CREATED до VPM apply (K1+RESET) | Outcome-инспекция §6 ДО vpm.on_reset: Outcome 2 (перехода нет, верифицировано) → fill_voided с доказательствами; ордер заморожен FILLED | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-25 — PHASE 1.7] | R §6.4; L §1.3 |
| 13 | Прерывание в том же процессе после VPM apply до FILL_APPLIED (K2; PHASE 1.3 переименование Correction D — НЕ «крэш процесса») | recovery: Outcome 1 — verify якорей перехода (transition_for() И/ИЛИ PJ-инспекция — совместное доказательство §6.2 R-документа) → append fill_applied; НЕ повторный apply | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-25 — PHASE 1.7] | R §6.3; §2.1 M3b/M3a2; §12.5 сц.9/14 |
| 14 | RESET после VPM apply до H7.5-ack (критический случай K2+RESET) | РОВНО три исхода §6: Outcome 1 → late fill_applied, затем RESET; Outcome 2 → верифицированный VOIDED (совместное доказательство E1 — реестры И PJ); Outcome 3 → EXECUTION_BLOCKED; безусловного VOIDED НЕТ (INV-15/INV-18); доказательство перехода — СОВМЕСТНО (реестры И PJ — §6.2 состояния E2/E5) | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-25 — PHASE 1.7; PHASE 1.2 R §5.3] | R §5.3; §6; §12.5 сц.17 |
| 15 | RESET после FILL_APPLIED | APPLIED не затрагивается (переход в PJ — история); только сводный reset_cancelled | SUPPORTED | R §5.3 |
| 16 | VPM transition mismatch (якоря не совпали) | Outcome 3: EXECUTION_BLOCKED; без авто-VOID, без reapply, без молчаливой починки; владелец | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-25 — PHASE 1.7] | R §6.5 |
| 17 | VPM журнал недоступен (PJ нечитаем/verify падает) | PJ-инспекция невозможна → согласованность непоказуема → Outcome 3: EXECUTION_BLOCKED | SUPPORTED fail-closed | R §6.5 |
| 18 | H7.5 журнал недоступен (EJ дефектен/не реинжектируется) | ExecutionEngine.recover() не проходит → UNRECOVERED fail-closed; все протокольные операции → ExecutionStateError; владелец (реинжекция — glue/владелец; durable — H7.6) | SUPPORTED [ФАКТ PD-13-зеркало] | R §3.1; §10 |
| 19 | Отказ downstream при H5 singleton-run | немедленный fail-closed останов цикла (никаких дальнейших run()-вызовов); честная точка восстановления; TOBL-H5-1/5/7 | ГЕЙТ: [РАТИФИЦИРОВАНО ED-16/ED-26 — PHASE 1.7]; недоказанная семантика [БЛОКИРОВАНО] до TOBL-H5-1…9 (GATE-2 PRE; U-2 ОТКРЫТ) | E §5.6/§5.7 |
| 20 | API-RESET обнаружен в середине батча | fail-closed останов; api-RESET легален ТОЛЬКО на границах батчей (§5.6 п.4; D3); несимметричные окна — R §7.1 | [РАТИФИЦИРОВАНО ED-16 — PHASE 1.7] + TOBL-H5-6 | E §5.5-§5.6; R §7.1 |
| 21 | Несколько runtime-инстансов интерливинг | единый merge-порядок M(h) сохранён для dispatch и downstream; fill-фаза изолирована per-rid; RESET пер-экземплярный | SUPPORTED [ФАКТ изоляция] + TOBL-H5-1 | E §6; E-T8 |
| 22 | Дубликат доставки | в H5 не существует (exactly-one-outcome-per-event P-7/T-2 [ФАКТ]); повторный запрос с тем же контентом → идемпотентный no-op EJ (ED-4) | SUPPORTED [ФАКТ + ED-4] | L §3 |
| 23 | Конфликтующий дубликат (тот же ключ, другой контент) | ExecutionStateError (громко); второй ордер не создаётся; execution_protocol_violation | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-4 — PHASE 1.7] | L §3 |
| 24 | DeliveryFailureNotice | audit-only; fill-фаза/ордера не затрагиваются; watermark не двигает → окно не потребляет | SUPPORTED [ФАКТ DC-4] | E §4; ARCH §12.3 |
| 25 | Отсутствующий/устаревший PositionSnapshot | POSITION_VIEW_UNAVAILABLE / POSITION_VIEW_STALE → order_not_created / отказ pre-flight ДО fill_created; никаких решений по устаревшим данным | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-21 — PHASE 1.7] | ARCH §4.7.5/§4.7.7 |
| 26 | Несовпадение policy/config hash (policy.position_config_sha256 != vpm.config_sha256) | EXECUTION_BLOCKED (дефект композиции; владелец); до устранения протокольные операции заблокированы | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-21 — PHASE 1.7; §4.7.6] | ARCH §4.7.6 |

Сводка статусов (26 случаев; актуализирована PHASE 1.12): SUPPORTED
по [ФАКТ]/принятым контрактам — 4, 5, 6, 7, 11, 15, 17, 18, 21, 22,
24; SUPPORTED-протокол [РАТИФИЦИРОВАНО ED — PHASE 1.7] — 1, 8, 12,
13, 14, 16, 20, 23, 25, 26 (ED-15/ED-27/ED-25/ED-16/ED-4/ED-21);
окно ED-27 — 2-3 (в 3 отложенное исполнение — [БЛОКИРОВАНО] v1);
9-10 — РАТИФИЦИРОВАНО ED-24 (PHASE 1.7): EVENT_TIME_ABSENT_DECLARED
(историческая метка «OWNER DECISION REQUIRED» superseded);
ГЕЙТ/[БЛОКИРОВАНО] — 19 (TOBL-H5-1…9 недоказаны; U-2 ОТКРЫТ до
фактического выполнения GATE-2 PRE; B-2); реализация fill-фазы не
стартует до успешного финального архитектурного аудита, фактического
прохождения GATE-2 PRE и отдельного ТЗ владельца (U-11/U-13/U-14/
U-17 — RESOLVED PHASE 1.7; GATE-9 POST — обязательное условие
интеграционной приёмки после реализации). Сценарии PHASE 1.3 (Correction
A-D) — §12.5 (17 случаев в требуемом формате
предусловия/доказательства/разрешено/запрещено/итог/статус/источник);
§12.4 сохраняется без пере-нумерации.

Полная сквозная детализация каждого случая — профильные разделы:
позиционный handoff — ARCH §4.7; реконструкция — R §8; K2/RESET-исходы
— R §6; bar-evidence — P §1.4; singleton-run — E §5.

### 12.5. Матрица сценариев PHASE 1.3/1.4 (28 случаев; §8 задания PHASE 1.3 — Corrections A-D; §9 задания PHASE 1.4 — VPM recovery corrections)

Формат КАЖДОГО случая (обязательный): предусловия; наблюдаемые
доказательства (публичные); разрешённое действие; ЗАПРЕЩЁННОЕ
действие; итоговое состояние; статус и раздел-источник. Метки
статусов: SUPPORTED — следует из [ФАКТ]/принятых контрактов и/или
ратифицированного контракта пакета; РАТИФИЦИРОВАНО ED-x (PHASE 1.7) —
поведение ратифицировано владельцем (исторические метки PHASE 1.3/1.4
«[ПРЕДЛОЖЕНИЕ] — ратифицируется ED-x» и «[ВОПРОС ВЛАДЕЛЬЦУ] — решение
владельца» superseded — `OWNER_DECISION_MATRIX.md` §2);
[БЛОКИРОВАНО] — реализация невозможна; [ОТЛОЖЕНО] — вне v1. Ссылки: E = EVENT_ORDERING; R =
RECOVERY; L = VIRTUAL_ORDER_LIFECYCLE; P = EXECUTION_PRICE_POLICY;
§12.4 — матрица PHASE 1.2 выше.

| # | Сценарий / предусловия | Наблюдаемые доказательства | Разрешённое действие | Запрещённое действие | Итоговое состояние | Статус / источник |
|---|---|---|---|---|---|---|
| 1 | Один инструмент; следующий accepted-событие — квалифицирующий BAR_CLOSED того же инструмента/эпохи (окно открыто: confirmed == S-якоря) | confirmed_watermark(rid) == (S.epoch, S.ver) РОВНО [ФАКТ manager.py:1709-1713]; BarEvidence.instrument_id == ордеру (ED-23; P §1.4.1); гейт окна 2.0-а пройден | fill_created → vpm.apply(S_rec, V, price) ДО advance(T) → verify якорей §3.3 → fill_applied → advance(T) (конвейер E §3.1) | advance(T) до fill-фазы; повторный apply; fallback цены | ордер FILLED→APPLIED; PJ: transition (OPENED/CLOSED); watermark-трассировка E §3.1.1 побитово | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-15/ED-27 — PHASE 1.7]; E §3; §12.4 сц.1 |
| 2 | Один инструмент; следующий accepted-событие — ЧУЖОЙ инструмент (BAR_CLOSED_B при ордере инструмента A; окно открыто) | confirmed == S-якоря (окно открыто); evidence.instrument_id != order.instrument_id [ФАКТ events.py:197-199]; INVALID_ANCHORS/квалификация-отказ (P §1.4.2 п.2) | ШТАТНОЕ истечение окна: order_cancelled(EXECUTION_WINDOW_EXPIRED) ДО advance(B); затем advance(B); BAR_CLOSED_A позже НЕ заполняет старый ордер (может создать новый сигнал) | fill по чужому бару; ожидание более позднего qualifying-бара; отмена ПОСЛЕ advance | ордер CANCELLED (терминальное); watermark сдвинут advance'ом; окно потреблено | SUPPORTED [ФАКТ guard 3 + PD-20] + [РАТИФИЦИРОВАНО ED-27 — PHASE 1.7]; E §1.3/§1.4; L §4; §12.4 сц.2-3; E-T6(iii)/E-T23(b) |
| 3 | Два инструмента, интерливинг в ОДНОМ rid: S_A → BAR_CLOSED_B → BAR_CLOSED_A | трассировка watermark E §1.4 (таблица): ордер A отменён на BAR_CLOSED_B; confirmed после advance(B) == (B.epoch, B.ver) | РОВНО как в сц.2: cancel-before-advance(B); обработка BAR_CLOSED_A штатным циклом (новый сигнал → новое окно) | «спасение» ордера A на BAR_CLOSED_A (пережил advance — INV-17b-нарушение → сц.7); параллельная обработка двух ордеров | ордер A CANCELLED; один активный слот rid; позиция/водяные знаки консистентны | SUPPORTED [ФАКТ] + [РАТИФИЦИРОВАНО ED-27/ED-28 — PHASE 1.7]; E §1.4 (таблица трассировки); §12.5 сц.5 |
| 4 | Два outstanding-ордера разных инструментов под одним rid (гипотетическая попытка) | структура конвейера E §1.4: шаг 2.0 разрешает ВСЕ PENDING rid ДО шагов 5-11 ⇒ второй ордер не существует одновременно с первым | order_not_created(OUTSTANDING_ORDER_EXISTS) для второй попытки (L §5 п.6) | создание второго outstanding-ордера; ссылка на «мульти-слотовость VPM» как основание (слоты ≠ watermark'ы [ФАКТ manager.py:319-326/1745-1749]) | ≤1 outstanding на rid в любой момент (инвариант ED-5 пере-формулированный) | [БЛОКИРОВАНО] для мульти-инструментального FILL в одном rid (Outcome B); E §1.4/§6.2; ED-28 — РАТИФИЦИРОВАН PHASE 1.7; E-T5(ii) |
| 5 | Один BAR_CLOSED (РОВНО один instrument_id) против гипотетических ордеров двух инструментов одновременно | evidence.instrument_id — единственное поле [ФАКТ events.py:197-199; P §1.4.1]; ≤1 outstanding на rid (сц.4) | fill РОВНО одного ордера (своего инструмента) при открытом окне | утверждение «несколько разных-инструментных ордеров квалифицируют один бар» (прежний §6.2 — СНЯТО); fill чужого инструмента (INVALID_ANCHORS) | максимум ОДИН заполняемый ордер на BAR_CLOSED | SUPPORTED [ФАКТ] + [РАТИФИЦИРОВАНО ED-27 — PHASE 1.7]; E §1.4/§6.2 (пере-формулирован); §12.4 сц.1 |
| 6 | Watermark ВСЁ ЕЩЁ == S-якорю при приходе НЕ-квалифицирующего accepted-события (окно открыто) | confirmed_watermark(rid) == (S_O.epoch, S_O.state_version_after) РОВНО; событие не-бар / чужой инструмент / чужая эпоха / seq ≤ after_seq | order_cancelled(EXECUTION_WINDOW_EXPIRED) ДО advance этого события; затем штатный advance (E §3.1 шаг 2.0-а) | fill; задержка advance; отмена ПОСЛЕ advance; приписывание закрытому окну причины EXECUTION_WINDOW_EXPIRED | ордер CANCELLED (штатное истечение); watermark двигается только advance'ом события | SUPPORTED [РАТИФИЦИРОВАНО ED-27 — PHASE 1.7]; E §1.3/§3.1 шаг 2.0-а; L §4; INV-17a; §12.4 сц.2 |
| 7 | Watermark УЖЕ продвинулся до разрешения PENDING-ордера (УЖЕ ЗАКРЫТОЕ окно; confirmed != S-якоря) | confirmed_watermark(rid) != (S_O.epoch, S_O.state_version_after) в момент разрешения; PENDING-ордер пережил advance (INV-17b-нарушение) | append execution_blocked + execution_protocol_violation (payload: order_sha256, якоря S_O, текущий confirmed); сохранение доказательств; эскалация владельцу | НИКАКОГО fill (guard 3 всё равно отвергнет [ФАКТ manager.py:661-679]); НИКАКОЙ ретроспективной отмены EXECUTION_WINDOW_EXPIRED («отмена до advance» — ложь); никакой ретро-починки; никакой повторной отправки fill | ордер ЗАМОРОЖЕН в PENDING; экземпляр EXECUTION_BLOCKED до разрешения владельца | SUPPORTED fail-closed [ФАКТ guard 3] + [РАТИФИЦИРОВАНО ED-27 — PHASE 1.7; PHASE 1.3 INV-20]; E §3.1 шаг 2.0-б/§8; L §1.2/§4/§6; §12.4 сц.8; §9 R-документа п.13 |
| 8 | PositionTransition append-нут в PJ, ephemeral-реестры НЕ обновлены (окно append-before-state VPM M3a2/K2a; прерывание внутри apply) | PJ: переход ЕСТЬ (публичное vpm.journal.all_records()/journal_for(rid) [ФАКТ manager.py:266-268; journal.py:125-134]); при этом is_applied()==False; transition_for()==None; watermark'ы без изменений [ФАКТ manager.py:995-1008/1058-1068] | классификация §6.2 → состояние E2 → РОВНО последовательность §6.7 (ED-30; PHASE 1.4): verify PJ/identity → glue выполняет публичный vpm.recover() (ОДИН проход на сессию) → verify recovery_status == RECOVERED → verify is_applied/transition_for экспонируют переход → verify якорей/watermark'ов → fill_applied; VPM не модифицируется glue иначе как публичным recover() | трактовка пустых реестров как неприменения (прежде правило §6.2 п.2 — СНЯТО); **ack по PJ-записи без реконструкции (INV-21 — СНЯТО правило PHASE 1.3 «Outcome 1 по PJ-переходу» в одиночку)**; fill_voided поверх перехода; повторный apply; «дочистка» реестров glue | ордер FILLED→APPLIED (recovery ПОСЛЕ реконструкции) либо EXECUTION_BLOCKED при отказе реконструкции | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-25/ED-30 — PHASE 1.7; PHASE 1.4 §6.2/§6.7]; R §2 K2a/§2.1 M3a2/§6.2 E2/§6.7; §12.2 сц.14a; §12.5 сц.10/18-21 |
| 9 | PositionTransition полностью применён (реестры И PJ); fill_applied отсутствует (K2; прерывание до ack) | is_applied()==True; transition_for() возвращает переход [ФАКТ manager.py:1675-1695]; PJ-переход совпадает | Outcome 1 (§6.3): verify якорей → append fill_applied; НЕ повторный apply | отсутствие ack как доказательство неприменения (INV-15); авто-VOID | ордер FILLED→APPLIED | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-25 — PHASE 1.7]; R §6.3; §12.4 сц.13; §12.5 сц.14 (L1) |
| 10 | PJ содержит переход, а is_applied/transition_for его НЕ показывают (то же окно M3a2 — вид с другой стороны; или post-reset) | реестры пусты; PJ-переход есть [ФАКТ]; разность диагностируется ТОЛЬКО совместной инспекцией §6.2 | совместная классификация E1-E6 (R §6.2): E2 → РОВНО последовательность §6.7 (реконструкция vpm.recover() ДО ack; INV-21); пост-reset (E5) → §7.1 late-ack (при E2 — та же реконструкция) | трактовка «реестры пусты ⇒ не применено»; fill_voided поверх существующего перехода; слепой reapply; ack без реконструкции | Outcome 1: fill_applied (после успешной реконструкции; late-recovery при необходимости); либо Outcome 3 при отказе/непоказуемости | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-25/ED-30 — PHASE 1.7; PHASE 1.4]; R §6.2 E2/E5/§6.7; §12.2 сц.14a/19; §12.5 сц.8 |
| 11 | VPM RESET: journal-append выполнен (position_reset_observation ± RESET_CLEARING в PJ), reset-мутации (_apply_reset_state) НЕ завершены (окно M6a; состояние E4) | PJ reset-записи для (rid, epoch_after) [ФАКТ manager.py:1263-1284]; при этом reset_version_anchor(rid) прежний; confirmed != "OPEN"; epoch_floor старой эпохи [ФАКТ :1286-1309 не выполнены] | ПО УМОЛЧАНИЮ: Outcome 3 — execution_blocked, сохранение доказательств, владелец; без «дочистки» VPM. Альтернатива reconstruction публичным vpm.recover() — [ОТЛОЖЕНО/DEFERRED за пределы v1 — PHASE 1.7]: [ФАКТ] детерминированно воспроизводит _apply_reset_state БЕЗ новых reset-записей (R §7.5; ED-29 ратифицирован в редакции умолчания Outcome 3; TOBL-R1(b) — к будущей ратификации) | молчаливое «догоняющее» применение reset-состояния glue; fill_voided/применения поверх неоднозначного состояния; re-delivery notice или recover()-реконструкция как «автоматические» действия (обе — ТОЛЬКО решение владельца) | экземпляр EXECUTION_BLOCKED; неоднозначность задокументирована; владелец решает (альтернативы — только через ED-29 + TOBL-R1(a)/(b)) | PHASE 1.7: Outcome 3 — ЕДИНСТВЕННОЕ поведение v1 (ED-29 РАТИФИЦИРОВАН в редакции умолчания); альтернативы TOBL-R1(a)/(b) — [ОТЛОЖЕНО/DEFERRED] за пределы v1; R §2.1 M6a/§6.2 E4/§7.4/§7.5 |
| 12 | VPM RESET ЗАВЕРШЁН (публичные признаки новой эпохи), H7.5 RESET-ack отсутствует (RK1b / api-reset) | reset_version_anchor(rid) == notice.state_version_after; confirmed == "OPEN"; epoch_floor продвинут [ФАКТ manager.py:1697-1719]; EJ: reset_cancelled отсутствует для (rid, epoch) | §7.1 late-ack: ретро-шаги 2-3 (PENDING→CANCELLED(RESET); филлы — шести-состояная инспекция §6.2) + append reset_cancelled(late) + verify (шаг 5) | дублирование vpm.on_reset (повтор — no-op+observation [ФАКТ manager.py:1129-1148]); реконструкция по памяти мимо журналов | RESET-согласованность восстановлена; расхождение → blocked | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-25 — PHASE 1.7]; R §7.1; §12.4 сц.17 |
| 13 | PJ недоступен или verify_continuity/verify_record падает (состояние E6) | отказ публичного чтения vpm.journal / verify-функций [ФАКТ journal.py:161-195] | Outcome 3: execution_blocked; владелец; никакой «починки» журналов | продолжение Outcome-решений без PJ-инспекции (реестры в одиночку НЕ достаточны — §6.2); молчаливое игнорирование дефекта | экземпляр EXECUTION_BLOCKED | SUPPORTED fail-closed [ФАКТ PD-13-зеркало]; R §6.5/§6.2 E6; §12.4 сц.17 |
| 14 | Прерывание в ТОМ ЖЕ процессе (L1; исключение/прерывание glue), объекты EJ и PJ живы | оба журнала читаемы; реестры движка/VPM согласованы с журналами с точностью до окон append-before-state (§6.2) | продолжение протокола §2-§7 (K/M-точки идемпотентно возобновляемы; шести-состояное доказательство; при E2 — §6.7 с реконструкцией vpm.recover()); ExecutionEngine.recover() не обязателен | «притворное восстановление» из ничего; трактовка L1 как рестарта процесса; повторные apply | протокол доведён до согласованности; никаких терминальных несогласованностей без владельца | SUPPORTED (в скоупе v1); R §10.2 L1; §7.3; §12.4 сц.13 (переименован) |
| 15 | ФАКТИЧЕСКОЕ завершение ОС-процесса и запуск нового (L3): in-memory ExecutionJournal И PositionJournal потеряны ОДНОВРЕМЕННО [ФАКТ PD-13] | журналов НЕ существует (восстанавливать нечего); никакой имитации выжившего журнала | никакого восстановления в H7.5 v1; явная фиксация потери; новый прогон требует новой конфигурации/журналов (пустых) | восстановление «с непустым журналом» (невозможно); сериализация/диск/snapshot в H7.5 (нет в v1); любая реконструкция «по памяти» | вне скоупа v1: durable-восстановление — [ОТЛОЖЕНО/DEFERRED] H7.6 | [ОТЛОЖЕНО / DEFERRED] H7.6; R §10.2 L3/§10.1; §7.3 п.6; §14 ARCH; E-T21 (переименован) |
| 16 | Пересоздание объекта движка с РОВНО ТОЙ ЖЕ реинжекцией ExecutionJournal (L2; поддерживается API ExecutionEngine.recover() — РАТИФИЦИРОВАНО PHASE 1.7) | реинжектированный EJ валиден (verify_record/verify_continuity); execution_config_sha256 совпадает; PJ жив (тот же процесс/объект VPM) [РАТИФИЦИРОВАНО PHASE 1.7 — ED-11/ED-30/ED-31] | §7.3: ExecutionEngine.recover() → EXG-1…EXG-6 → RESET-сверка (§7.1/§7.2 РОВНО один раз) → протокол §6 для FILLED-без-ack (при E2 — §6.7 с РОВНО ОДНИМ публичным vpm.recover() на сессию) | продолжение при расхождении конфигурации (→ UNRECOVERED fail-closed §3.1 п.4); мутации до EXG-гейта | RECOVERED + EXECUTION_RECOVERY_CONSISTENCY_PASSED или fail-closed blocked | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-11/ED-30 — PHASE 1.7; L2 в скоупе]; R §7.3/§10.2 L2; §12.4 сц.18 |
| 17 | Существующие RESET/K2-исходы 1/2/3 (консолидация; детали §12.4 сц.12/14/16 и R §6) | Outcome 1: переход существует (E3: реестры И PJ; ИЛИ E2: переход в PJ — РОВНО после успешной реконструкции §6.7; verify якорей) / Outcome 2: перехода нет — СОВМЕСТНОЕ доказательство E1 (реестры И PJ) / Outcome 3: непоказуемо (E4/E6; mismatch; недоступность; отказ реконструкции — §9 п.15 R) | Outcome 1 → late fill_applied (НЕ reapply; при E2 — только после vpm.recover() + перепроверки); Outcome 2 → fill_voided с доказательствами; Outcome 3 → execution_blocked; все — ДО vpm.on_reset (шаг 3 RESET-протокола) | безусловное «FILLED old-epoch → VOIDED» (снято PHASE 1.2); пустые реестры как доказательство (снято PHASE 1.3); ack по PJ-записи без реконструкции (снято PHASE 1.4 — INV-21); fill_voided поверх перехода; reapply | РОВНО три исхода; RESET не перезаписывает историю применений VPM (INV-18); ack требует операционной полноты (INV-21) | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-25/ED-30 — PHASE 1.7; PHASE 1.3/1.4 §6.2/§6.7]; R §5.3/§6/§6.2/§6.7; §12.4 сц.12/14/16 |
| 18 | K2a: VPM recover() УСПЕШНО реконструировал переход (E2 → РОВНО последовательность §6.7; шаги 3-4 пройдены) | recovery_status == RECOVERED [ФАКТ manager.py:274-279/1349-1351]; is_applied(rid, decision)==True; transition_for() identity-равен PJ-записи [ФАКТ manager.py:1581-1583]; applied_watermark(rid) == (S.epoch, S.ver); новые position_recovery_completed записи per rid в PJ [ФАКТ manager.py:1360-1373] | перепроверка публичных API (шаги 5-6 §6.7) → append fill_applied (recovery; FILLED→APPLIED; transition_binding из верифицированного перехода); затем advance(T)/штатное продолжение | ack БЕЗ перепроверки шагов 5-6; fill_voided; повторный apply; любая мутация VPM кроме публичного recover() | ордер FILLED→APPLIED; операционное состояние VPM согласовано с EJ; EXG-гейт §4 проходит | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-30 — PHASE 1.7]; R §6.7/§3.3; ARCH §12.2 сц.14a |
| 19 | K2a: VPM recover() ОТКАЗАЛ (PositionStateError — дефект журнала) | исключение от recover(); recovery_status == UNRECOVERED [ФАКТ manager.py:1345-1348]; _instances сброшены — ВСЕ экземпляры manager'а недоступны для advance/apply/on_reset [ФАКТ manager.py:302-308] | append execution_blocked для всех незавершённых филлов скоупа; сохранение доказательств; эскалация владельцу | fill_applied (ack невозможен без реконструкции — INV-21); fill_voided; второй apply; приватная мутация; автоматический повтор recover() | EXECUTION_BLOCKED для всех затронутых экземпляров до вмешательства владельца | SUPPORTED fail-closed [ФАКТ PD-13-зеркало] + [РАТИФИЦИРОВАНО ED-30 — PHASE 1.7]; R §3.3 п.4-а/§6.5/§9 п.15; §12.5 сц.8 |
| 20 | K2a: recovery_status НЕ RECOVERED после прохода (UNRECOVERED/RECOVERED_EMPTY/иное) | публичное свойство recovery_status != RECOVERED; RECOVERED_EMPTY невозможен при непустом PJ (дефект/несогласованность) | Outcome 3: execution_blocked с якорями инцидента; владелец | fill_applied; fill_voided; повторный проход без решения владельца; трактовка RECOVERED_EMPTY как успеха при непустом PJ | EXECUTION_BLOCKED; состояние задокументировано | SUPPORTED fail-closed + [РАТИФИЦИРОВАНО ED-30 — PHASE 1.7]; R §6.7 шаг 4/§9 п.15 |
| 21 | K2a: реконструкция успешна, НО якоря перехода НЕ совпали с родословной H7.5-филла (шаг 2 или шаг 6 §6.7) | recovery_status == RECOVERED, is_applied==True — НО identity-сверка PJ-перехода/transition_for против lineage филла (EVENT_ORDERING §3.3) провалилась: иной decision/epoch/price/kind | Outcome 3: execution_blocked (расхождение — инцидент, не «штатный» outcome); сохранение доказательств обоих журналов; владелец | fill_applied по чужому/несовпадающему переходу; fill_voided поверх существующего перехода; «подгонка» якорей; повторный apply | EXECUTION_BLOCKED; расхождение задокументировано в EJ | SUPPORTED fail-closed [РАТИФИЦИРОВАНО ED-30 — PHASE 1.7]; R §6.7 шаги 2/6/§6.5; E §3.3 |
| 22 | Несколько FILLED-без-ack ордеров РАЗНЫХ экземпляров до ОДНОГО VPM-прохода реконструкции | ≥2 незавершённых филла (rid X, rid Y), каждый в E2 (переход в PJ, реестры пусты) или E1; один manager VPM обслуживает оба rid [ФАКТ manager.py:192-197/1315-1373] | классификация ВСЕХ незавершённых филлов §6.2 → РОВНО ОДИН публичный vpm.recover() на recovery-сессию (глобально: оба rid и ВСЕ переходы реконструируются одним проходом [ФАКТ]) → перепроверка КАЖДОГО филла публичными API → пер-ордерные исходы (ack/void/blocked) | вызов recover() пер-ордерно (кардинальность — РОВНО ОДИН проход на сессию; §3.3 п.1); ack первого ордера до перепроверки остальных; fill_voided по E2-ордерам | все затронутые филлы разрешены согласованно (ack/void/blocked per E-классификация); один проход; журнал вырос на completion-записи per rid | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-30 — PHASE 1.7]; R §3.3 п.1/§6.2/§6.7; ARCH §12.5 сц.8/10 |
| 23 | Повторный вызов vpm.recover() и накопление position_recovery_completed | второй (или последующий) публичный проход в той же/новой сессии | проход разрешён ТОЛЬКО по НОВЫМ доказательствам E2, возникшим ПОСЛЕ завершённой сессии (PHASE 1.6: окно ТОЛЬКО E4 проход не авторизует — ED-29), ИЛИ по явному решению владельца (ED-30 ратифицирован — PHASE 1.7); каждый успешный проход append-ит НОВЫЕ position_recovery_completed per rid (без dedup; журнал растёт; digest меняется [ФАКТ manager.py:1360-1373]) — записи audit-only, replay их пропускает [ФАКТ manager.py:1389-1392] | неконтролируемый recovery-цикл (повторные проходы без новых доказательств/без владельца); «профилактические» проходы; трактовка роста completion-записей как дефекта/как доказательства успеха | state-идемпотентность сохранена (полная перестройка); append-рост задокументирован; решение владельца о повторе зафиксировано | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-30 — PHASE 1.7]; R §3.3 п.3/§6.7; [ФАКТ manager.py:1360-1373] |
| 24 | VPM-проход реконструкции ПРЕРВАН во время replay (иное исключение, НЕ PositionStateError) | проход прерван между replay-шагами: обработчик перехватывает РОВНО PositionStateError [ФАКТ manager.py:1345] — _instances может остаться ЧАСТИЧНО перестроенным при прежнем recovery_status; публичного статуса «восстановление в процессе» НЕ существует; публичные свидетельства могут быть ПРОТИВОРЕЧИВЫ (честная фиксация) | трактовка как E6 (недоступные/противоречивые свидетельства §6.2) → Outcome 3: execution_blocked для всего скоупа; владелец; единственный кандидат-ремедиум — ОДИН повторный проход по явному решению владельца (ED-30 ратифицирован — PHASE 1.7) | продолжение пер-ордерных исходов по противоречивым свидетельствам; ack/void; автоматический повтор прохода; трактовка «частично RECOVERED» как успеха | EXECUTION_BLOCKED; противоречивость задокументирована; решение владельца | SUPPORTED fail-closed [ФАКТ manager.py:1345] + [РАТИФИЦИРОВАНО ED-30 — PHASE 1.7]; R §3.3 п.4-б/§6.2 E6 |
| 25 | M6a-альтернатива «реконструкция RESET публичным vpm.recover()» — [ОТЛОЖЕНО/DEFERRED за пределы v1 — PHASE 1.7: ED-29 ратифицирован в редакции умолчания Outcome 3; ни re-delivery, ни reconstruction НЕ разрешены в v1; сценарий документирует ТОЛЬКО отложенный путь §7.5, НЕ доступный в v1] | (PHASE 1.7) E4: reset-записи в PJ, reset-состояние не завершено [ФАКТ manager.py:1264-1309]; в v1 — Outcome 3 без реконструкции | РОВНО ОДИН публичный vpm.recover() (§3.3) → перепроверка: recovery_status == RECOVERED; reset_version_anchor(rid) == notice.state_version_after; confirmed == "OPEN"; epoch_floor продвинут; synthetic decision-ключ RESET_CLEARING (читаемый из PJ-записи) экспонирован transition_for [ФАКТ manager.py:1522-1538/1590-1591] → филлы old-epoch по E1-E3/E6 над реконструированным состоянием → штатное продолжение §5.1 | реконструкция ДО ратификации; re-delivery notice (вторая полная reset-последовательность); приватная мутация; любые записи поверх неоднозначного состояния ДО успешной перепроверки | RESET-состояние детерминированно реконструировано БЕЗ новых reset-записей; протокол §5.1 продолжен; EJ-сверка §7.1 | [ОТЛОЖЕНО/DEFERRED за пределы v1 — PHASE 1.7] ED-29 (ратифицирован в редакции умолчания) + TOBL-R1(b) — отложенный путь; R §7.5/§3.3; [ФАКТ manager.py:1285-1309/1522-1538/1590-1591] |
| 26 | M6a: публичные свидетельства реконструкции НЕПОЛНЫ/противоречивы (после прерванного прохода или дефекта) | reset-записи в PJ; anchor/confirmed/epoch_floor противоречат друг другу или recovery_status не RECOVERED; либо проход прерван (сц.24) | Outcome 3 (умолчание СОХРАНЕНО): execution_blocked; сохранение доказательств; владелец; НИ ОДНОЙ записи поверх | fill_applied/fill_voided для old-epoch филлов скоупа; vpm.on_reset повторно; приватная мутация; автоматическая повторная реконструкция | EXECUTION_BLOCKED до разрешения владельца | SUPPORTED fail-closed [РАТИФИЦИРОВАНО ED-29/ED-30 — PHASE 1.7]; R §6.2 E4/E6/§6.5/§7.5 |
| 27 | ExecutionEngine.recover() (EJ) успешен, НО VPM-реконструкция (vpm.recover()) отказала | RECOVERED (движок; реестры ордеров/филлов восстановлены); vpm.recover() → PositionStateError/UNRECOVERED/противоречивые свидетельства | Outcome 3 для всех E2/E4-филлов (ack невозможен без операционной реконструкции — INV-21); **(PHASE 1.5) E1-филлы разрешаются штатно §6.4 ТОЛЬКО при полном НЕЗАВИСИМОМ доказательстве отсутствия перехода: is_applied()==False И transition_for()==None И публичная PJ-инспекция не находит перехода И verify_continuity() всего PJ успешен И все необходимые verify_record() успешны И нет неоднозначных/противоречивых записей (§6.4 п.г); ЕСЛИ отказ VPM-recovery связан с дефектом PJ, блокирующим эти проверки — классификация E1 ЗАПРЕЩЕНА: E6 → Outcome 3 (R §6.4; §12.6 сц.34-35); неудача VPM-recovery НИКОГДА не трактуется сама по себе как доказательство применения/неприменения каждого FILLED-ордера**; execution_blocked для E2/E4; владелец | ack E2-филлов без реконструкции; fill_voided E2-филлов; E1-классификация при дефекте PJ, блокирующем проверки; вывод «применён/не применён» из самого факта отказа VPM-recovery; продолжение fill-конвейера при UNRECOVERED VPM [ФАКТ manager.py:302-308] | EJ-реестры согласованы; VPM-состояние blocked; пер-классовые исходы разделены | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-30/ED-31 — PHASE 1.7]; R §3.1/§3.3/§6.4 п.г/§6.7/§9 п.15; ARCH §12.6 сц.34-35 |
| 28 | VPM-реконструкция успешна, НО ExecutionEngine.recover() отказал (EJ дефектен — KA) | recovery_status VPM == RECOVERED (после успешного прохода); ExecutionEngine.recover() → ExecutionStateError/UNRECOVERED (дефект EJ — verify_record/verify_continuity) | Outcome 3: движок UNRECOVERED — все протокольные операции → ExecutionStateError (§3.1 п.1); эскалация владельцу; никакой имитации «работающего» движка поверх дефектного EJ | fill_applied/fill_voided из дефектного движка; продолжение конвейера; «починка» EJ | движок UNRECOVERED (fail-closed); VPM RECOVERED; владелец решает (реинжекция/диск — H7.6) | SUPPORTED fail-closed [ФАКТ PD-13-зеркало]; R §3.1/§2 KA/§10; §12.4 сц.18 |

Полная сквозная детализация PHASE 1.3/1.4-случаев: мульти-инструментальность
— E §1.4/§6.2; закрытое окно — E §3.1 шаг 2.0-б/§8, L §1.2/§4/§6;
append-before-state VPM и РЕКОНСТРУКЦИЯ ДО ack — R §1.1/§2/§6.2/§6.7/§3.3;
RESET-окно и recover()-альтернатива — R §2.1 M6a/§7.4/§7.5; уровни
восстановления — R §10.2.

### 12.6. Матрица сценариев PHASE 1.5 (11 случаев; Recovery API precision and session boundaries)

Формат КАЖДОГО случая (обязательный): предусловия; наблюдаемые
доказательства (публичные); разрешённое действие; ЗАПРЕЩЁННОЕ
действие; итоговое состояние; статус и раздел-источник. Нумерация
продолжает §12.5 (29-39). Ссылки: R = RECOVERY_AND_RESET_PROTOCOL;
E = EVENT_ORDERING; ARCH = настоящий документ. API-факты:
`verify_continuity()` — без аргументов, непрерывность record_index
ВСЕГО журнала; `verify_record(record)` — integrity одной записи;
`all_records()`/`journal_for(rid)` — публичные выборки [ФАКТ
journal.py:125-195, пере-верифицировано на `102c9c39…`].

| # | Сценарий / предусловия | Наблюдаемые доказательства | Разрешённое действие | Запрещённое действие | Итоговое состояние | Статус / источник |
|---|---|---|---|---|---|---|
| 29 | Любая PJ-инспекция протокола (K2a-детекция; Outcome-инспекция; E1-доказательство): glue вызывает `verify_continuity()` | вызов БЕЗ аргументов; проверяется непрерывность record_index ВСЕГО журнала (0..n-1); дыра → PositionStateError [ФАКТ journal.py:186-195] | verify_continuity() всего PositionJournal как обязательный шаг §6.7 шаг 2-б / §6.4 п.(г) | формулировка/реализация «verify_continuity() на/по выборке» (проверка непрерывности произвольной выборки НЕ поддерживается НИ ОДНИМ публичным методом [ФАКТ]); подмена whole-journal-проверки выборочной | согласованность PJ доказана (или E6 при отказе) | SUPPORTED [ФАКТ journal.py:186-195]; R §6.2/§6.7 шаг 2; ARCH §8.3/§15 |
| 30 | Инспекция конкретной записи (переход K2a; reset-наблюдение; любая найденная запись) | `verify_record(record)` — РОВНО ОДНА запись аргументом; несовпадение record_sha256 → PositionStateError [ФАКТ journal.py:161-172] | verify_record(record) для КАЖДОЙ найденной записи (§6.7 шаг 2-в; §6.4 п.(г)) | трактовка verify_record как проверки группы/выборки; пропуск verify_record найденных записей; «починка» записи при отказе | запись верифицирована (или E6 → Outcome 3) | SUPPORTED [ФАКТ journal.py:161-172]; R §6.7 шаг 2-в/§6.4 п.(г) |
| 31 | PJ-выборка получена glue для инспекции (K2a-детекция; поиск перехода/reset-записей) | выборка — результат публичного `all_records()` или `journal_for(rid)` [ФАКТ journal.py:125-134]; она сама НЕ является объектом проверки непрерывности | нормативная последовательность R §6.7 шаг 2: выборка → verify_continuity() ВСЕГО журнала → verify_record() найденных записей → количество кандидатов + identity-связка с FILLED-ордером | представление выборки как самостоятельного объекта проверки непрерывности; вывод о согласованности только из выборки без verify-функций | доказательство строится по пяти-пункной последовательности; любое расхождение → Outcome 3 | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-31 — PHASE 1.7]; R §6.7 шаг 2; ARCH §8.3/§9 |
| 32 | ОДНА recovery-сессия; несколько E2-ордеров РАЗНЫХ runtime_instance_id (детализация сц.22) | сессия открыта (доставка остановлена — R §3.3.1 шаг 1); ≥2 незавершённых филла rid X/rid Y в E2; инспекция полного PJ + классификация §6.2 выполнены ДО прохода (шаги 4-5) | РОВНО ОДИН глобальный vpm.recover() на сессию, авторизованный E2 (шаг 6) → перепроверка КАЖДОГО затронутого rid/ордера (шаг 8) → EXG-гейт (шаг 11) → пер-ордерные исходы (шаги 9/12) | вызов recover() пер-ордерно; пер-ордерные решения ДО глобального прохода; новая сессия до завершения текущей (шаг 12/запреты) | все затронутые филлы разрешены согласованно; сессия завершена по шагу 12 | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-30/ED-31 — PHASE 1.7]; R §3.3.1 (порядок/запреты)/§3.3 п.1; ARCH §12.5 сц.22 |
| 33 | Один глобальный VPM-проход при нескольких затронутых экземплярах | recover() без аргументов replay-ит ВСЕ записи журнала (все rid/все переходы) [ФАКТ manager.py:1337-1344/1315-1373]; completion-записи append-ятся для КАЖДОГО достоверного rid [ФАКТ manager.py:1360-1373] | один проход реконструирует ВСЕ затронутые runtime_instance_id и ВСЕ переходы ОДНОВРЕМЕННО; пер-ордерная работа — ПОСЛЕ прохода публичными API | ожидание «частичного» прохода только для «нужного» rid; вывод о неполноте реконструкции из отсутствия per-order статуса (его НЕТ в публичном API — §3.3 п.2) | все затронутые экземпляры реконструированы одним проходом; перепроверка per rid/per order публичными API | SUPPORTED [ФАКТ manager.py:1315-1373]; R §3.3 п.1-2/§3.3.1 шаги 6/8 |
| 34 | ExecutionEngine.recover() успешен; VPM-recovery НЕ удался; НО независимая PJ-проверка ПОЛНОСТЬЮ успешна (детализация сц.27) | для конкретного ордера: is_applied()==False; transition_for()==None; публичная PJ-инспекция перехода НЕ находит; verify_continuity() ВСЕГО PJ успешен; все необходимые verify_record() успешны; нет неоднозначных/противоречивых записей; якоря эпохи/watermark согласованы | классификация E1 (§6.4 со всеми условиями а-г) → fill_voided с доказательствами (payload: выполненные проверки, reset-якоря, digest PJ) | fill_voided БЕЗ полного набора а-г; fill_applied (ack невозможен — INV-21); вывод «применён/не применён» из самого факта отказа VPM-recovery | E1-ордер → VOIDED (Outcome 2); E2/E4-ордера скоупа → EXECUTION_BLOCKED | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-30/ED-31 — PHASE 1.7]; R §6.4 (а)-(г)/§6.2 E1; ARCH §12.5 сц.27 |
| 35 | E1-кандидат при НЕВОЗМОЖНОСТИ проверить непрерывность PJ (отказ VPM-recovery связан с дефектом PJ) | verify_continuity() падает (PositionStateError — дыра/дефект) ИЛИ verify_record() падает ИЛИ найдены неоднозначные/противоречивые записи | классификация ЗАПРЕЩЕНА: состояние E6 → Outcome 3 (§6.2 E6; §6.5): execution_blocked; сохранение доказательств; владелец | E1-классификация при дефекте PJ; fill_voided; fill_applied; «обход» дефекта выборочной проверкой; автоматическая починка журнала | экземпляр EXECUTION_BLOCKED (E6); владелец | SUPPORTED fail-closed [ФАКТ PD-13-зеркало] + [РАТИФИЦИРОВАНО ED-31 — PHASE 1.7]; R §6.4 п.(г)/§6.2 E6/§6.5/§9 п.15 |
| 36 | Попытка повторного VPM-recovery в НЕЗАВЕРШЁННОЙ сессии (после неудачного прохода или в процессе шагов 8-9) | сессия не завершена (шаг 12 не выполнен: есть незавершённые ордера без допустимого исхода); повтор vpm.recover() инициирован glue | НЕТ разрешённых действий на повтор: повтор ТОЛЬКО по явному решению владельца (§3.3 п.4-б; §3.3.1 запреты) | автоматический повтор прохода; повтор «до завершения шагов 8-9/12»; старт новой сессии до завершения/фолл-клоза текущей | повтор ЗАПРЕЩЁН; сессия завершается fail-closed (EXECUTION_BLOCKED для незавершённых; шаг 12) | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-30/ED-31 — PHASE 1.7]; R §3.3 п.3-4/§3.3.1 (запреты/прерванная сессия); ARCH §12.5 сц.24 |
| 37 | НОВЫЕ доказательства E2 после ЗАВЕРШЁННОЙ сессии | сессия завершена (шаг 12: каждый ордер получил APPLIED/VOIDED/EXECUTION_BLOCKED); ПОСЛЕ этого детектировано новое окно E2 (PHASE 1.6: новое окно ТОЛЬКО E4 проход НЕ авторизует — ED-29; §3.3.1 шаг 7/повторный проход) | ОТДЕЛЬНАЯ новая recovery-сессия по полному порядку §3.3.1 (двенадцать шагов); каждый успешный проход append-ит НОВЫЕ position_recovery_completed per rid (без dedup; журнал растёт) [ФАКТ manager.py:1360-1373] | трактовка новых completion-записей как дефекта/как per-order подтверждения; пропуск полной сессии («точечная» реконструкция); повтор внутри завершённой сессии; запуск новой сессии по E4-только доказательству | новая сессия завершена по шагу 12; журнал вырос на completion-записи per rid | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-30/ED-31 — PHASE 1.7]; R §3.3 п.3/§3.3.1 (повторный проход); ARCH §12.5 сц.23 |
| 38 | VPM-проход реконструкции ПРЕРВАН во время replay (детализация сц.24) | проход прерван между replay-шагами: обработчик перехватывает РОВНО PositionStateError [ФАКТ manager.py:1345] — _instances может остаться ЧАСТИЧНО перестроенным при прежнем recovery_status; публичного статуса «восстановление в процессе» НЕ существует; публичные свидетельства могут быть ПРОТИВОРЕЧИВЫ | трактовка как E6 (§6.2) → Outcome 3: execution_blocked для всего скоупа; сессия завершается fail-closed (§3.3.1 «прерванная сессия»); владелец; единственный кандидат-ремедиум — ОДИН повторный проход по явному решению владельца | продолжение пер-ордерных исходов по противоречивым свидетельствам; ack/void; автоматический повтор; трактовка «частично RECOVERED» как успеха; возобновление доставки затронутым экземплярам | EXECUTION_BLOCKED; противоречивость задокументирована; сессия закрыта fail-closed | SUPPORTED fail-closed [ФАКТ manager.py:1345] + [РАТИФИЦИРОВАНО ED-30/ED-31 — PHASE 1.7]; R §3.3 п.4-б/§3.3.1/§6.2 E6 |
| 39 | Повторные position_recovery_completed записи (несколько завершённых VPM-проходов за историю) | ≥2 position_recovery_completed per rid в PJ (по одной на каждый успешный проход; без dedup) [ФАКТ manager.py:1360-1373]; записи audit-only — replay их пропускает [ФАКТ manager.py:1389-1392] | подсчёт completion-записей НЕ используется как доказательство: верифицируется recovery_status + пер-ордерные публичные свидетельства (§3.3 п.2/§6.7 шаги 4-6) | трактовка completion-записи как per-order/per-rid подтверждения применения конкретного ордера; вывод «ордер подтверждён» из наличия completion-записи; трактовка роста записей как дефекта | completion-записи — audit-only маркеры проходов; доказательства — публичные API-перепроверки | SUPPORTED [ФАКТ manager.py:1360-1373/1389-1392]; R §3.3 п.3/4-в; ARCH §15 |

Детализация PHASE 1.5: API-точность — R §6.2/§6.7 шаг 2/§8.3 настоящего
документа; формальное определение recovery-сессии — R §3.3.1 (РОВНО
ДВЕНАДЦАТЬ шагов — PHASE 1.6; запреты; прерванная сессия; раздельная
авторизация E2/E4); E1/E6 при неудачном VPM-recovery —
R §6.4 п.(г)/§9 п.15; OWNER ED-31/U-21 [РАТИФИЦИРОВАНО ED-31 — PHASE 1.7].

### 12.7. Матрица сценариев PHASE 1.6 (11 случаев; E2/E4 recovery session consistency)

Формат КАЖДОГО случая (обязательный; §9 задания PHASE 1.6):
начальные доказательства; разрешён ли VPM-recovery; глобальный или
пер-ордерный; разрешённые записи журналов; итоговое состояние
ордера/экземпляра; возобновляется ли доставка событий. Нумерация
продолжает §12.6 (40-50). Ссылки: R = RECOVERY_AND_RESET_PROTOCOL;
E = EVENT_ORDERING; ARCH = настоящий документ. API-факты: recover()
без аргументов — ГЛОБАЛЬНЫЙ replay всего журнала [ФАКТ
manager.py:1315-1373]; recovery_status — публичное свойство, RECOVERED
≠ RECOVERY_CONSISTENCY_PASSED (гейт согласованности — внешняя
резолюция glue) [ФАКТ manager.py:274-279].

| # | Сценарий | Начальные доказательства | VPM-recovery разрешён? | Глобальный или пер-ордерный | Разрешённые записи журналов | Итоговое состояние ордера/экземпляра | Возобновление доставки | Статус / источник |
|---|---|---|---|---|---|---|---|---|
| 40 | ТОЛЬКО E2 — один глобальный проход, верификация успешна | сессия открыта (шаг 1); ExecutionEngine.recover() успешен (шаг 2); ровно один ордер в E2 (is_applied()==False; transition_for()==None; ровно одна matching transition-запись в PJ; verify_continuity() всего PJ + verify_record() успешны — §6.7 шаг 2); классификация: ровно E2 (шаги 4-5) | ДА — ровно один глобальный vpm.recover(), авторизованный E2 (шаг 6; ED-30) | ГЛОБАЛЬНЫЙ (все rid/все переходы одним проходом [ФАКТ manager.py:1315-1373]); пер-ордерные исходы — ПОСЛЕ прохода | VPM: position_recovery_completed per rid [ФАКТ manager.py:1349-1373]; EJ: fill_applied — ТОЛЬКО после индивидуальной перепроверки (шаги 8-9; §6.7 шаги 4-7) | fill_applied; ордер FILLED→APPLIED после полной перепроверки (§6.3/§6.7); Outcome 1 | ДА — после EXG-гейта (шаг 11) для экземпляра с разрешённым ордером (шаг 12) | SUPPORTED-протокол [ПРЕДЛОЖЕНИЕ ED-30/ED-31]; R §3.3.1 шаги 1-12/§6.7; ARCH §12.6 сц.32 |
| 41 | ТОЛЬКО E2 — VPM-recovery отказал | как сц.40 до шага 6; проход запущен и отказал: PositionStateError → manager-wide UNRECOVERED, _instances={} [ФАКТ manager.py:1345-1348] ЛИБО иное прерывание → противоречивые публичные свидетельства (E6; §3.3 п.4-б) | ПЕРВЫЙ проход был разрешён (E2); автоматический повтор ЗАПРЕЩЁН (§3.3 п.4; повтор — только по явному решению владельца) | ГЛОБАЛЬНЫЙ (попытка); per-ордерных проходов НЕТ никогда | НИ ОДНОЙ записи исхода: НЕТ fill_applied, НЕТ fill_voided (§9 п.15); при PositionStateError VPM НИЧЕГО не append-ит [ФАКТ]; EJ: execution_blocked с якорями инцидента | EXECUTION_BLOCKED (Outcome 3; §6.5/§9 п.15); экземпляр заблокирован до вмешательства владельца | НЕТ — затронутые экземпляры доставку не возобновляют (шаг 12; §9) | SUPPORTED fail-closed [ФАКТ manager.py:1345-1348] + [ПРЕДЛОЖЕНИЕ ED-30/ED-31]; R §3.3 п.4/§3.3.1 шаг 9/§9 п.15; ARCH §12.5 сц.19/§12.6 сц.38 |
| 42 | ТОЛЬКО E4 — без VPM-recovery, execution blocked | сессия открыта; ExecutionEngine.recover() успешен; ровно один экземпляр в E4 (reset-записи position_reset_observation ± RESET_CLEARING в PJ для (rid, epoch_after); anchor прежний/confirmed != "OPEN" — §6.2 E4); классификация: ровно E4, БЕЗ E2 (шаги 4-5) | НЕТ — E4 НЕ авторизует проход (шаг 7; ED-29; «профилактический» проход запрещён) | неприменимо (проход не выполняется; per-ордерных проходов НЕТ никогда) | НИ ОДНОЙ записи исхода филла: НЕТ fill_applied, НЕТ fill_voided, НЕТ завершения RESET; EJ: execution_blocked (Outcome 3; §6.5) | EXECUTION_BLOCKED (Outcome 3 по умолчанию, ED-29); E4-экземпляр заблокирован до вмешательства владельца | НЕТ — E4-экземпляр доставку не возобновляет (шаг 12) | SUPPORTED fail-closed [ПРЕДЛОЖЕНИЕ ED-29 — умолчание действует без ратификации]; R §6.2 E4/§6.5/§7.4/§7.5/§9 п.14; ARCH §12.5 сц.26 |
| 43 | ТОЛЬКО E4 — EJ-recovery успешен, VPM RESET остаётся незавершённым | как сц.42; дополнительно ExecutionEngine.recover() успешно восстановил реестры ордеров/филлов EJ (шаг 2), но VPM-состояние — E4 (reset-записи в PJ, reset-мутации не завершены [ФАКТ manager.py:1263-1309]) | НЕТ — успех EJ-recovery НЕ авторизует VPM-проход (E4-только; шаг 7; ED-29) | неприменимо | НИ ОДНОЙ записи VPM; НИ ОДНОЙ записи исхода филла; никакой автоматической повторной доставки ResetNotice; EJ: execution_blocked | E4 остаётся EXECUTION_BLOCKED (Outcome 3) НЕЗАВИСИМО от успеха EJ-recovery; RESET-исход НЕ фабрикуется | НЕТ | SUPPORTED fail-closed [ПРЕДЛОЖЕНИЕ ED-29]; R §3.3.1 шаг 7/§7.4/§9 п.14; ARCH §12.5 сц.26 |
| 44 | СМЕШАННАЯ E2+E4 — один глобальный проход, запущенный E2 | сессия открыта; в скоупе: ≥1 ордер в E2 (rid X) И ≥1 экземпляр в E4 (rid Y) в ОДНОМ глобальном PJ VPM; классификация выполнена РАЗДЕЛЬНО (шаги 4-5) | ДА — ровно один глобальный проход, авторизованный РОВНО E2 (шаг 6); E4-детекция сама проход НЕ авторизует (шаг 7) | ГЛОБАЛЬНЫЙ — проход физически replay-ит и reset-записи rid Y [ФАКТ manager.py:1315-1373]; это ТЕХНИЧЕСКИЙ replay, НЕ пер-экземплярная авторизация разрешения E4 (шаг 10) | VPM: position_recovery_completed per rid (включая rid Y) [ФАКТ manager.py:1349-1373]; EJ: fill_applied — ТОЛЬКО для E2-ордеров после индивидуальной перепроверки; для E4 — НИ ОДНОЙ записи исхода | E2-ордера — по индивидуальным перепроверкам (шаги 8-9); E4-экземпляр — EXECUTION_BLOCKED (Outcome 3, ED-29) НЕЗАВИСИМО от технического replay (шаг 10) | ТОЛЬКО для ЯВНО допущенных экземпляров: E2-экземпляры после EXG (шаг 11); E4-экземпляр — НЕТ (шаг 12) | SUPPORTED-протокол [ПРЕДЛОЖЕНИЕ ED-30/ED-31]; ED-29 умолчание; R §3.3.1 шаги 5-10/§6.2 E4; ARCH §15 |
| 45 | СМЕШАННАЯ E2+E4 — E2 успешен, E4 остаётся заблокированным (детализация сц.44) | как сц.44; перепроверка E2-ордера rid X полностью успешна (recovery_status == RECOVERED; is_applied==True; transition_for identity-равен PJ-записи; watermark-якоря согласованы — §6.7 шаги 4-6) | проход уже выполнен (один, авторизованный E2); дополнительного прохода для E4 НЕТ | ГЛОБАЛЬНЫЙ (один проход); исходы — пер-ордерные | EJ: fill_applied для E2-ордера (§6.7 шаг 7); для E4-ордера rid Y — НИ ОДНОЙ записи (§6.2 E4 «ДО ратификации») | E2-ордер → APPLIED (Outcome 1); E4-экземпляр → EXECUTION_BLOCKED (Outcome 3; технический replay НЕ разрешает E4) | E2-экземпляр — ДА (после EXG); E4-экземпляр — НЕТ | SUPPORTED-протокол [ПРЕДЛОЖЕНИЕ ED-30/ED-31]; ED-29 умолчание; R §3.3.1 шаги 9-10/§6.7/§6.2 E4 |
| 46 | СМЕШАННАЯ E2+E4 — перепроверка E2 провалилась | как сц.44; после прохода E2-доказательства НЕ согласованы: recovery_status != RECOVERED / is_applied()==False / transition_for не identity-равен / watermark-расхождение (§6.7 шаги 4-6) | проход уже выполнен; автоматический повтор ЗАПРЕЩЁН (§3.3 п.4; только по явному решению владельца) | ГЛОБАЛЬНЫЙ (попытка); повторов НЕТ | НИ ОДНОЙ записи исхода для провалившегося E2-ордера (§9 п.15); для E4 — НИ ОДНОЙ; EJ: execution_blocked | провалившийся E2-ордер → EXECUTION_BLOCKED (Outcome 3; §9 п.15); E4-экземпляр → EXECUTION_BLOCKED (ED-29) | НЕТ — для обоих затронутых экземпляров | SUPPORTED fail-closed [ПРЕДЛОЖЕНИЕ ED-30/ED-31]; R §3.3.1 шаги 8-9/§6.5/§9 п.15 |
| 47 | СМЕШАННАЯ E2+E4 — recovery_status == RECOVERED, НО E4-свидетельства неполны | как сц.44; проход вернул RECOVERED [ФАКТ — статус VPM]; НО публичные признаки E4-экземпляра неполны/противоречивы (anchor != notice.state_version_after; confirmed != "OPEN"; epoch_floor не продвинут; synthetic decision-ключ не экспонирован) | проход был авторизован E2 (технически replay-ил и E4-записи); отдельного прохода для E4 НЕТ; повтор НЕ разрешён | ГЛОБАЛЬНЫЙ (один технический проход); НЕ пер-экземплярная авторизация | НИ ОДНОЙ записи исхода для E4-ордера: НЕТ fill_applied, НЕТ fill_voided, НЕТ завершения RESET (шаг 10; §6.2 E4 «ДО ратификации»); E2-исходы — по собственным перепроверкам | E4-экземпляр → EXECUTION_BLOCKED (Outcome 3): RECOVERED ≠ RECOVERY_CONSISTENCY_PASSED и НЕ доказывает согласованность E4-экземпляра [ФАКТ manager.py:274-279; payload completion-записи]; EXG-гейт остаётся обязательным | E2-экземпляры — по собственным перепроверкам (после EXG); E4-экземпляр — НЕТ | SUPPORTED fail-closed [ФАКТ manager.py:274-279/1349-1373] + [ПРЕДЛОЖЕНИЕ ED-29/ED-31]; R §3.3.1 шаг 10/§3.3 п.1/§6.2 E4/§4 EXG |
| 48 | НЕСКОЛЬКО E2-ордеров разных runtime_instance_id — один глобальный проход | сессия открыта; ≥2 E2-ордера (rid X, rid Y — возможно плюс E1/E3/E4-соседи); классификация всех ДО прохода (шаги 3-5) | ДА — ровно один глобальный проход, авторизованный наличием ≥1 E2 (шаг 6) | ГЛОБАЛЬНЫЙ — все rid и ВСЕ переходы одним проходом [ФАКТ manager.py:1315-1373/1337-1344]; исходы — пер-ордерные ПОСЛЕ прохода | VPM: position_recovery_completed per rid [ФАКТ]; EJ: fill_applied — для КАЖДОГО E2-ордера ТОЛЬКО после ЕГО индивидуальной перепроверки; fill_voided — только для E1-ордеров с полным доказательством §6.4 | каждый ордер — по СВОЕЙ классификации и перепроверке (E2 → APPLIED при успехе; E2-отказ → BLOCKED; E1 → VOIDED; E4 → BLOCKED); сессия завершается только когда КАЖДЫЙ ордер имеет допустимый исход (шаг 12) | для всех ЯВНО допущенных экземпляров после EXG (шаги 11-12); E4-экземпляры — НЕТ | SUPPORTED-протокол [ПРЕДЛОЖЕНИЕ ED-30/ED-31]; R §3.3.1 шаги 6/8-9/12/§6.2/§6.7; ARCH §12.6 сц.32-33 |
| 49 | Повторный запрос recovery БЕЗ новых доказательств | сессия в процессе (шаги 8-9 не завершены) ЛИБО завершена (шаг 12); инициирован второй vpm.recover() БЕЗ новых доказательств незавершённости | НЕТ — автоматический второй проход ЗАПРЕЩЁН (в незавершённой сессии; §3.3 п.4); повтор — ТОЛЬКО по явному решению владельца; новая сессия — ТОЛЬКО после завершённой сессии И при НОВЫХ E2-доказательствах (повторный проход; E4-только доказательства НЕ авторизуют — ED-29) | неприменимо (запрещённый проход не выполняется) | НИ ОДНОЙ записи от запрещённого повтора (проход не выполняется; журнал НЕ растёт) | повтор ОТКЛОНЁН; в незавершённой сессии — fail-closed: EXECUTION_BLOCKED для незавершённых (шаг 12; «прерванная сессия») | НЕТ для затронутых (заблокированных) экземпляров; ранее допущенные — уже возобновлены по шагу 12 | SUPPORTED-протокол [ПРЕДЛОЖЕНИЕ ED-30/ED-31]; R §3.3 п.3-4/§3.3.1 запреты/повторный проход; ARCH §12.5 сц.23-24/§12.6 сц.36-37 |
| 50 | ED-29-альтернатива — [ОТЛОЖЕНО/DEFERRED за пределы v1 — PHASE 1.7: ратифицирована редакция умолчания (Outcome 3); НИ re-delivery ResetNotice, НИ реконструкция RESET через VPM recover НЕ разрешены в v1; сценарий документирует ТОЛЬКО отложенный путь — НЕ текущее поведение] | (PHASE 1.7) E4 в v1 — Outcome 3 EXECUTION_BLOCKED; E2-запущенный глобальный replay E4 НЕ разрешает; TOBL-R1-доказательства относятся к будущей отдельной ратификации за пределами v1 | НЕТ в v1 — проход для E4 НЕ выполняется ни при каких условиях (сц.42-47 действуют; ED-29 ратифицирован в редакции умолчания) | ГЛОБАЛЬНЫЙ; после прохода — перепроверка публичных признаков RESET (anchor == notice.state_version_after; confirmed == "OPEN"; epoch_floor продвинут; synthetic decision-ключ экспонирован transition_for) | НИ ОДНОЙ записи исхода для E4 в v1 (execution_blocked; состояние незавершённых order/fill сохранено — R §4.1/§6.2 E4) | E4 остаётся EXECUTION_BLOCKED в v1; отложенный путь §7.5 доступен ТОЛЬКО после будущей отдельной ратификации владельца (за пределами v1) и ТОЛЬКО с TOBL-R1-доказательствами; E2-запущенный replay его НЕ активирует | НЕТ в v1 (как сц.42-47) | [ОТЛОЖЕНО/DEFERRED за пределы v1 — НЕ текущее поведение] ED-29 (ратифицирован в редакции умолчания) + TOBL-R1(b); R §7.5/§3.3.1/§4.1; ARCH §12.5 сц.25 |

Детализация PHASE 1.6: раздельная авторизация E2/E4 и смешанная
сессия — R §3.3.1 (двенадцать шагов)/§3.3 п.3/п.5(iv)/§6.2 (легенда
колонки, строки E3/E4)/§6.5/§7.4/§7.5/§9 п.14; RECOVERED как статус VPM
(НЕ гейт согласованности) — [ФАКТ manager.py:274-279/1349-1373];
OWNER ED-29 (уточнён)/ED-31(B) (двенадцать шагов)/U-19/U-21/§3.6
[ПРЕДЛОЖЕНИЯ — ВОПРОСЫ ВЛАДЕЛЬЦУ].

**(PHASE 1.8 — историческая метка superseded):** настоящая матрица
§12.7 — ИСТОРИЯ PHASE 1.6 (не переписывается). Статусные метки строк
42-47 вида «[ПРЕДЛОЖЕНИЕ ED-29 — умолчание действует без ратификации]»
и внутритабличные обороты «§6.2 E4 «ДО ратификации»» читаются как
исторические и superseded: ED-29 РАТИФИЦИРОВАН PHASE 1.7 (редакция
умолчания — Outcome 3 EXECUTION_BLOCKED; R §6.2/§6.5; OWNER §2/§3.7);
содержание строк от этого НЕ изменилось (умолчание совпало с
ратифицированной нормой). **(PHASE 1.12 — дополнение к
superseded-метке):** исторические статус-метки строк 40-49
«[ПРЕДЛОЖЕНИЕ ED-30/ED-31]» и завершающая строка детализации
«[ПРЕДЛОЖЕНИЯ — ВОПРОСЫ ВЛАДЕЛЬЦУ]» читаются так же как исторические
и superseded: ED-29/ED-30/ED-31 РАТИФИЦИРОВАНЫ PHASE 1.7
(U-19/U-20/U-21 — RESOLVED; OWNER §2/§3.7); матрица не
переписывается (история PHASE 1.6).

### 12.8. Матрица сценариев PHASE 1.8 (8 случаев; §4.4 задания PHASE 1.8 — FINAL EXG / ED-19 / IMPLEMENTATION GATE CONSISTENCY)

Формат КАЖДОГО случая — как в §12.7 (обязательный): начальные
доказательства; разрешён ли VPM-recovery; глобальный или пер-ордерный;
разрешённые записи журналов; итоговое состояние ордера/экземпляра;
возобновляется ли доставка событий. Нумерация продолжает §12.7 (51-58).
Ссылки: R = RECOVERY_AND_RESET_PROTOCOL; E = EVENT_ORDERING; ARCH =
настоящий документ. Ключевая цель матрицы — РАЗЛИЧЕНИЕ ожидаемой
блокировки (E4 Outcome 3 при согласованных доказательствах — EXG-5(B)
R §4) и НАСТОЯЩЕГО дефекта согласованности (EXG_RID_FAILED /
SESSION_FAILED — R §4.1). API-факты: recover() без аргументов —
ГЛОБАЛЬНЫЙ replay всего журнала [ФАКТ manager.py:1315-1373];
recovery_status — публичное свойство, RECOVERED ≠
RECOVERY_CONSISTENCY_PASSED [ФАКТ manager.py:274-279]; verify_
continuity() — без аргументов, весь журнал [ФАКТ journal.py:186-195].

| # | Сценарий | Начальные доказательства | VPM-recovery разрешён? | Глобальный или пер-ордерный | Разрешённые записи журналов | Итоговое состояние ордера/экземпляра | Возобновление доставки | Статус / источник |
|---|---|---|---|---|---|---|---|---|
| 51 | E4-only, корректная целостность, Outcome 3 | сессия открыта; ExecutionEngine.recover() успешен; ровно один экземпляр в E4 (reset-записи position_reset_observation ± RESET_CLEARING в PJ для (rid, epoch_after); anchor прежний/confirmed != "OPEN" — R §6.2 E4); классификация: ровно E4, БЕЗ E2; глобальная целостность доказана (verify_continuity() всего PJ + verify_record() найденных записей успешны; digest() EJ верифицирован) | НЕТ — РОВНО НОЛЬ проходов при отсутствии E2 (R §3.3.1 шаг 7; ED-29 ратифицирован; «профилактический» проход запрещён) | неприменимо (проход не выполняется; пер-ордерных проходов НЕТ никогда) | НИ ОДНОЙ записи исхода филла: НЕТ fill_applied, НЕТ fill_voided, НЕТ завершения RESET; EJ: execution_blocked с причиной и якорями инцидента (Outcome 3; R §6.5) | EXECUTION_BLOCKED (Outcome 3; ED-29 — ратифицированная норма v1); незавершённые записи EJ/PJ СОХРАНЕНЫ; состояние согласованно показуемо | НЕТ — E4-экземпляр доставку не возобновляет (R §3.3.1 шаг 12; §4.1(vi)) | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-29 — PHASE 1.7]; R §4 (EXG-5(B))/§4.1/§6.2 E4/§6.5/§9 п.14; ARCH §12.7 сц.42-43 (история) |
| 52 | E4-only, EXG-5 принимает ожидаемую блокировку (EXG_RID_PASSED для E4-rid; SESSION_PASSED возможен) | как сц.51; дополнительно EXG-гейт (шаг 11) завершён: per-rid EXG для E4-rid УСПЕШЕН — EXG-1…EXG-4/EXG-6 чисты, EXG-5(B) принимает сохранённое blocked-состояние как ДОПУСТИМЫЙ терминальный fail-closed исход (доказательства журналов и идентичности согласованы; иных противоречий нет) | НЕТ (как сц.51; условие (ii) SESSION_PASSED вакантно — E2 отсутствует, РОВНО НОЛЬ проходов) | неприменимо | EJ: recovery_ack с per-rid результатом EXG_RID_PASSED + execution_blocked для ордера (СУЩЕСТВУЮЩИЕ kind'ы; N-20); НЕТ fill_applied/fill_voided | E4-экземпляр: EXG_RID_PASSED (доказательство согласованности сохранённого blocked-состояния) при СОХРАНЁННОМ флаге/состоянии EXECUTION_BLOCKED; сессия SESSION_PASSED возможна (все условия (i)-(vi) R §4.1 выполнены: (i) глобальная целостность доказана; (ii) вакантно; (iii) EXG_RID_PASSED; (iv) допустимый исход — Outcome 3; (v) без ложного завершения; (vi) доставка не возобновляется) | НЕТ — EXG_RID_PASSED для E4-rid НЕ означает разрешения доставки (R §4.1; ARCH §9 [PHASE 1.8]) | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-29; PHASE 1.8 — §4.1-§4.3 ТЗ]; R §4 EXG-5(B)/§4.1 (семантика EXG_RID_PASSED; SESSION_PASSED) |
| 53 | E2+E4 — E2 успешен, E4 заблокирован | сессия открыта; в скоупе: ордер rid X в E2 (переход в PJ, реестры пусты — R §6.2) И экземпляр rid Y в E4; классификация раздельная (шаги 4-5); глобальная целостность доказана | ДА — РОВНО ОДИН глобальный проход, авторизованный РОВНО E2 (шаг 6); E4-детекция сама проход НЕ авторизует (шаг 7); технический replay физически replay-ит и записи rid Y БЕЗ авторизации разрешения E4 (шаг 10) | ГЛОБАЛЬНЫЙ проход; исходы — пер-ордерные/пер-экземплярные | VPM: position_recovery_completed per rid (вкл. rid Y) [ФАКТ manager.py:1349-1373]; EJ rid X: fill_applied после полного K2a (§6.7) + recovery_ack; EJ rid Y: execution_blocked + recovery_ack; НИ ОДНОЙ записи исхода для E4-ордера | rid X: ордер FILLED→APPLIED (Outcome 1; EXG_RID_PASSED); rid Y: EXECUTION_BLOCKED (Outcome 3; EXG_RID_PASSED как согласованное blocked-состояние — EXG-5(B)); SESSION_PASSED (смешанная сессия — R §4.1) | rid X — ДА (после собственного EXG_RID_PASSED); rid Y (E4) — НЕТ, НЕЗАВИСИМО от RECOVERED | SUPPORTED-протокол [РАТИФИЦИРОВАНО ED-29/ED-30 — PHASE 1.7; PHASE 1.8 — R §4.1]; ARCH §12.7 сц.44-45 (история); R §3.3.1 шаги 6/8-10 |
| 54 | E2+E4 + независимый третий rid проходит EXG | как сц.53; дополнительно rid Z — независимый экземпляр (например, штатное состояние без незавершённых операций, либо E3 с согласованными якорями), не затронут окном сбоя; глобальная целостность доказана | ДА — РОВНО ОДИН глобальный проход (авторизован E2 rid X); отдельного прохода для Z НЕ требуется (E3-состояние показуемо; Z проходит собственный per-rid EXG) | ГЛОБАЛЬНЫЙ проход (один); per-rid EXG для X/Y/Z по отдельности | VPM: position_recovery_completed per rid; EJ rid X: fill_applied + recovery_ack; EJ rid Y: execution_blocked + recovery_ack; EJ rid Z: recovery_ack (и fill_applied — если E3-ордер, после verify якорей) | rid X: APPLIED (EXG_RID_PASSED); rid Y: EXECUTION_BLOCKED (EXG_RID_PASSED — EXG-5(B)); rid Z: EXG_RID_PASSED (свой полный EXG-1…EXG-6); SESSION_PASSED | rid X — ДА; rid Z — ДА (после СВОЕГО полного EXG-подтверждения — R §4.1); rid Y (E4) — НЕТ | SUPPORTED-протокол [PHASE 1.8 — §4.3 ТЗ; R §4.1 «смешанная сессия»/«независимые экземпляры»]; R §3.3.1 шаги 9-12 |
| 55 | E2+E4 — НАСТОЯЩИЙ дефект EXG одного rid (≠ ожидаемой блокировки) | как сц.54; после прохода per-rid EXG rid X обнаруживает НАСТОЯЩИЙ дефект: нарушение EXG-3 exactly-once (fill_applied без matching PJ-перехода ЛИБО PJ-переход решения FILL-режима без fill_created) ЛИБО digest_for(X) не верифицируется; глобальная целостность ДРУГИХ журналов подтверждена; дефект ЛОКАЛЕН для rid X | проход уже выполнен (авторизован E2); автоматический повтор ЗАПРЕЩЁН (R §3.3 п.4) | ГЛОБАЛЬНЫЙ проход (один); дефект идентифицирован per-rid | EJ rid X: execution_blocked с якорями дефекта (EXG_RID_FAILED; R §4.1); НЕТ fill_applied/voided для дефектного ордера; rid Y (E4): execution_blocked (Outcome 3 — СОХРАНЁН); rid Z: по собственному EXG | rid X: EXG_RID_FAILED → EXECUTION_BLOCKED (владелец; это ДЕФЕКТ, не ожидаемая блокировка); SESSION_FAILED (настоящий дефект — R §4.1); rid Y: EXECUTION_BLOCKED сохранён (E4); rid Z: возобновляется ТОЛЬКО по общему правилу (собственный EXG_RID_PASSED + не в EXECUTION_BLOCKED + глобальная целостность доказана — R §4.1 правило возобновления при SESSION_FAILED) | rid X — НЕТ; rid Y — НЕТ; rid Z — только по общему пер-экземплярному правилу; сессия закрыта fail-closed, эскалация владельцу | SUPPORTED fail-closed [PHASE 1.8 — §4.3 ТЗ; R §4.1 (SESSION_FAILED; правило возобновления)]; ARCH §12.7 сц.46 (история); GATE-6 негативы |
| 56 | E2+E4 — ГЛОБАЛЬНЫЙ дефект PositionJournal | как сц.54; НО verify_continuity() ВСЕГО PJ падает (разрыв record_index) ЛИБО verify_record() ключевых reset/transition-записей не проходит ЛИБО PJ недоступен (E6; R §6.2/§6.5) — ГЛОБАЛЬНАЯ целостность НЕПОКАЗУЕМА | НЕТ — при непоказуемой глобальной целостности проход НЕ инициируется по противоречивым свидетельствам (E6; R §6.2 строка E6; §3.3.1 шаг 4-5); если проход уже начат и прерван — повтор только по решению владельца | неприменимо (дефект глобальный, ДО прохода/вне прохода) | НИ ОДНОЙ записи исхода ни для одного rid; EJ: execution_blocked для ВСЕХ затронутых экземпляров с якорями дефекта глобальной целостности | ВСЕ затронутые экземпляры EXECUTION_BLOCKED (владелец); SESSION_FAILED (дефект глобальной целостности — R §4.1); разграничение «ожидаемая блокировка vs дефект» НЕ применяется — дефект глобален | НЕТ — НИ ДЛЯ ОДНОГО rid (никакого частичного возобновления при нарушении глобальной целостности — R §4.1; §4.3 ТЗ) | SUPPORTED fail-closed [PHASE 1.8 — §4.3 ТЗ; R §4.1/§4 (вердикт гейта _UNPROVEN → SESSION_FAILED)]; R §3.3.1 «прерванная сессия»; GATE-6 |
| 57 | SESSION_PASSED с ожидаемым E4 blocked (сводный случай смешанной сессии) | полный набор смешанной сессии: E2 (rid X) реконструирован и разрешён; E4 (rid Y) остаётся EXECUTION_BLOCKED; глобальные журналы целостны; независимые rid (rid Z) проходят собственный EXG; КАЖДЫЙ незавершённый ордер имеет допустимый исход | ДА (авторизован E2; РОВНО ОДИН проход); для E4 — НЕТ прохода/реконструкции | ГЛОБАЛЬНЫЙ проход + per-rid EXG результаты | EJ: fill_applied (только E2-ордера после K2a), recovery_ack per rid, execution_blocked (E4-ордер rid Y с причиной/якорями); НЕТ ложного завершения E4 (ни fill_applied, ни fill_voided, ни RESET-исхода) | SESSION_PASSED (все условия (i)-(vi) R §4.1): (i) глобальная целостность доказана; (ii) RECOVERED разрешённого E2-триггера; (iii) EXG_RID_PASSED каждого затронутого rid (вкл. E4-rid — EXG-5(B)); (iv) допустимые исходы всех незавершённых ордеров; (v) E4 сохранён в EXECUTION_BLOCKED без ложного завершения; (vi) доставка только для EXG_RID_PASSED вне EXECUTION_BLOCKED | rid X — ДА; rid Z — ДА; rid Y (E4) — НЕТ (E4 не возобновляется) | SUPPORTED-протокол [PHASE 1.8 — §4.3 ТЗ; R §4.1 «Смешанная сессия»]; R §3.3.1 шаг 12 |
| 58 | SESSION_FAILED при РЕАЛЬНОМ противоречии E4/PJ (≠ сц.52) | как сц.52; НО сохранённые E4-свидетельства rid Y ПРОТИВОРЕЧИВЫ/НЕПОКАЗУЕМЫ: якоря reset-записей PJ не согласуются с EJ-родословной/эпохой ЛИБО несколько противоречивых reset-наблюдений ЛИБО verify_record() reset-записей не проходит (E6-совместимые состояния — R §6.2/§6.5) — согласованность blocked-состояния НЕ доказуема | НЕТ — E4 НЕ авторизует проход; противоречивые свидетельства запрещают и реконструкцию, и re-delivery (ED-29; R §6.2 E4) | неприменимо | EJ rid Y: execution_blocked с якорями противоречия (ДЕФЕКТ — не ожидаемая блокировка); НИ ОДНОЙ записи исхода E4-ордера | rid Y: EXG_RID_FAILED (настоящее противоречие E4/PJ — R §4.1) → EXECUTION_BLOCKED (владелец); SESSION_FAILED (в отличие от сц.52, где согласованное blocked-состояние допускало SESSION_PASSED) | rid Y — НЕТ; другие экземпляры — только по общему правилу (если глобальная целостность доказана; сц.55-правило); эскалация владельцу | SUPPORTED fail-closed [PHASE 1.8 — §4.1-§4.3 ТЗ; R §4 EXG-5(B) контраст «согласован vs противоречив»/§4.1/§9 п.14] |

Детализация PHASE 1.8: EXG-5 A/B и E4 как допустимый терминальный
fail-closed исход — R §4; семантика EXG_RID_PASSED (не означает
исполнения/применения/восстановления E4/разрешения доставки) —
R §4.1; SESSION_PASSED условия (i)-(vi), SESSION_FAILED — только
настоящий дефект; правило возобновления при SESSION_FAILED (локальный
дефект vs дефект глобальной целостности); смешанная сессия — R §4.1;
OWNER §3.8; ROADMAP GATE-5/GATE-6; E §5.7.2 (TOBL-PI-3).

## 13. Архитектурные инварианты (INV-1…INV-22)

1. **INV-1 (permission)**: ордер/филл создаётся ТОЛЬКО при
   (allowed verdict) И (execution_enabled=True); умолчание —
   запрещено (N-12 [ФАКТ]; ED-18).
2. **INV-2 (одиночный автор oрдеров)**: объекты ордероподобной формы
   создаёт ТОЛЬКО H.7.5 (N-12 [ФАКТ]).
3. **INV-3 (cardinality)**: один decision → не более одного ордера;
   один ордер → не более одного ПОЛНОГО филла; без частичных филлов,
   замен, пирамидинга, частичного закрытия (§6.3 задания; PD-2/PD-5
   [ФАКТ]; обоснование — L §5).
4. **INV-4 (fill-before-advance)**: применение филла S (по событию T)
   — до advance(T); confirmed на момент apply == (S.epoch,
   S.state_version_after) РОВНО [ФАКТ guard 3].
4a. **INV-17a (окно исполнения; PHASE 1.2 — ED-27)**: ордер,
    созданный из сигнала S, разрешается (fill ИЛИ cancel) ДО advance
    первого accepted-события после S; ни одно accepted-событие не
    подтверждается advance() при открытом окне PENDING-ордера того
    же экземпляра. Не-accepted исходы/DeliveryFailureNotice окно не
    потребляют. Отложенное исполнение (ожидание произвольно позднего
    BAR_CLOSED через промежуточные accepted-события) — [БЛОКИРОВАНО]
    v1 (EVENT_ORDERING §1.3).
4b. **INV-17b (пост-advance корректность; PHASE 1.2)**: после advance
    не существует PENDING-ордера, чей signal-якорь != confirmed
    watermark экземпляра; нарушение = дефект glue →
    execution_blocked (fail-closed).
5. **INV-5 (exactly-once)**: филл применяется к VPM РОВНО ОДИН раз;
   повторный apply — громкая ошибка состояния, не идемпотентный
   replay (PD-17 state-registry [ФАКТ]; §6.8 задания).
6. **INV-6 (append-before-state)**: журнальная запись — до мутации
   реестров движка; отказ append → мутации нет (PD-13/PD-17-зеркало).
7. **INV-7 (identity)**: order_sha256 / fill_sha256 / record_sha256
   — раздельные детерминированные identity (§4.4); processing_timestamp
   вне identity (V-9=B).
8. **INV-8 (fail-closed цены)**: отсутствующая/невалидная цена
   допустимого бара → явная отмена; fallback-словари PD-6/PD-15
   наследуются полностью [ФАКТ].
9. **INV-9 (qty-authority)**: sizing-истина — VPM; записи H.7.5 —
   доказательства (§4.5; PD-3/PD-4).
10. **INV-10 (RESET-приоритет)**: RESET приоритетнее pending-филлов;
    старо-эпохальный филл неприменим после RESET (§10; PD-11/N-14).
11. **INV-11 (single-writer)**: H.7.5 — единственный писатель своего
    журнала; НЕ писатель глобальной chain (PD-19/N-10 [ФАКТ]).
12. **INV-12 (изоляция)**: ключи реестров начинаются с
    runtime_instance_id; кросс-экземплярных мутаций нет (S-5 [ФАКТ]).
13. **INV-13 (закрытые словари)**: все причины/статусы — из
    §8.2/N-20; расширение — только решение владельца.
14. **INV-14 (без I/O/времени/случайности в ядре)**: ядро движка —
    чистые вычисления над входами и журналами (N-20 [ФАКТ]).
15. **INV-15 (ack-отсутствие ≠ неприменение; реестры ≠ неприменение;
    пере-формулирован PHASE 1.3):** отсутствие fill_applied в
    ExecutionJournal НИКОГДА не трактуется как доказательство того,
    что VPM не применил филл; НИ РЕЕСТРЫ VPM (is_applied()/
    transition_for()) НИКАКОГДА не достаточны в одиночку: окно
    append-before-state VPM оставляет PositionTransition в PJ при
    пустых ephemeral-реестрах [ФАКТ manager.py:995-1008/1058-1068]
    (точка M3a2/K2a; правило §6.2 п.2 PHASE 1.2 «до reset реестры
    авторитетны» СНЯТО). Единственное доказательство — СОВМЕСТНОЕ:
    реестры (публичные is_applied()/transition_for()) И PositionJournal
    (публичное чтение glue vpm.journal) по шести-состояному протоколу
    R §6.2; matching PositionTransition в PJ НИКОГДА не трактуется как
    неприменение; fill_voided НИКОГДА не пишется поверх существующего/
    неоднозначного перехода (R §6; ED-25; §12.5 сц.8/10).
16. **INV-16 (позиционный handoff; PHASE 1.1)**: позиционные данные
    поступают в движок ТОЛЬКО через доверенный glue-источник
    PositionStateSource (публичные API VPM) и фиксируются
    иммутабельным PositionSnapshot; приватные структуры VPM не
    читаются; снимок валиден только в пределах своего шага (§4.7;
    ED-21).
17. **INV-18 (RESET не перезаписывает историю применений VPM;
    PHASE 1.2)**: отсутствие fill_applied — не доказательство
    неприменения (INV-15); решение о FILLED-без-ack ордере — только
    по фактическому состоянию VPM/PJ через протокол трёх исходов
    (R §5.3/§6); никакой журнал не урезается/не переписывается;
    VOIDED записывается ТОЛЬКО при Outcome 2 (верифицированная
    неприменённость — PHASE 1.3: СОВМЕСТНОЕ доказательство реестры И
    PJ, состояние E1 §6.2); факт применения фиксируется late-recovery
    fill_applied и сохраняется (ED-25; R §6.6).
19. **INV-19 (скоуп инструмента окна исполнения; PHASE 1.3):
    watermark VPM не имеет измерения инструмента [ФАКТ manager.py:
    432-433/1709-1719] — окно ED-27 действует НА ВЕСЬ rid: НЕ БОЛЕЕ
    ОДНОГО outstanding-ордера на rid (ЛЮБОГО инструмента); один
    BAR_CLOSED (РОВНО один instrument_id [ФАКТ events.py:197-199])
    может квалифицировать НЕ БОЛЕЕ ОДНОГО ордера; два outstanding-
    ордера разных инструментов одного rid невозможны; мульти-
    инструментальный FILL в рамках одного rid — [БЛОКИРОВАНО]
    (Outcome B; E §1.4); композиционный контракт «один инструмент на
    runtime_instance_id» — [РАТИФИЦИРОВАНО ED-28 — PHASE 1.7];
    >1 открытых слотов → fail-closed POSITION_VIEW_AMBIGUOUS/
    EXECUTION_BLOCKED — движок НЕ выбирает произвольный слот;
    multi-slot selector — [ОТЛОЖЕНО/DEFERRED] (U-9);
    мульти-слотовость VPM НЕ является мульти-инструментальностью
    (слоты ≠ watermark'ы).
20. **INV-20 (штатное истечение ≠ закрытое окно; PHASE 1.3):
    EXECUTION_WINDOW_EXPIRED легальна ТОЛЬКО при открытом окне
    (confirmed == S-якоря РОВНО) и ДО advance window-события;
    УЖЕ ЗАКРЫТОЕ окно (confirmed != S-якоря у PENDING-ордера —
    INV-17b-нарушение) — дефект протокола: НИКАКОГО fill, НИКАКОЙ
    ретроспективной отмены с причиной EXECUTION_WINDOW_EXPIRED
    (ложное утверждение «отменено до advance»), НИКАКОЙ ретро-починки;
    только fail-closed execution_blocked + execution_protocol_
    violation, ордер заморожен PENDING, доказательства сохранены,
    разрешение владельца (E §3.1 шаг 2.0-б/§8; LIFECYCLE §1.2/§4/§6;
    §12.5 сц.6-7; §9 R-документа п.13).
21. **INV-21 (PJ-переход ≠ операционная полнота; ack требует
    реконструкции VPM; PHASE 1.4 — ED-30):** matching
    PositionTransition в PositionJournal доказывает ТОЛЬКО факт
    журналирования перехода (append-before-state VPM [ФАКТ
    manager.py:995-1008/1058-1068]) и НИКОГДА не является достаточным
    сам по себе для append H7.5 fill_applied, пока операционное
    состояние VPM может быть незавершённым (состояние E2 — реестры
    пусты; E4 — reset-журналирование без reset-мутаций). Ack в
    состоянии E2 разрешён ТОЛЬКО после РОВНО семи-шаговой
    последовательности R §6.7: детекция E2 → верификация
    журнала/identity PJ (PHASE 1.5 — точный API: выборка через
    all_records()/journal_for(rid); verify_continuity() ВСЕГО PJ
    без аргументов + verify_record(record) найденных записей;
    количество кандидатов + identity-связка) → публичный `vpm.recover()` (РОВНО
    ОДИН проход на recovery-сессию; glue-шаг) → verify
    recovery_status == RECOVERED → verify is_applied()/transition_for()
    экспонируют переход → verify всех якорей/watermark'ов →
    fill_applied. Любой отказ → Outcome 3 (никакого fill_applied,
    никакого fill_voided, никакого повторного apply, никакой
    приватной мутации, никакой автоматической повторной
    реконструкции). Итоговый протокол обеспечивает ОБА условия:
    исторический переход существует и совпадает + операционное
    состояние VPM реконструировано и верифицировано публичными API
    (R §6.2/§6.7; §12.5 сц.8/10/18-21).
22. **INV-22 (номенклатура и кардинальность восстановления; PHASE
    1.4; границы сессии — PHASE 1.5):** в нормативных шагах пакета recover() ВСЕГДА
    квалифицирован: `ExecutionEngine.recover()` (replay СОБСТВЕННОГО
    ExecutionJournal движка; реестры ордеров/филлов) vs
    `VirtualPositionManager.recover()` (replay СОБСТВЕННОГО
    PositionJournal VPM; операционное состояние позиций; выполняется
    GLUE как протокольный шаг; движок H7.5 его НЕ вызывает —
    BOUNDARIES §2.1); два метода НИКОГДА не смешиваются
    (разные журналы/владельцы/роли — R §3.1 п.5/§3.3). VPM-проход —
    ГЛОБАЛЬНЫЙ (все rid/все переходы одним проходом [ФАКТ
    manager.py:1315-1373]), РОВНО ОДИН на recovery-сессию, НЕ
    per-order; **recovery-сессия формально определена R §3.3.1
    (PHASE 1.5; ПЕРЕ-ПИСАНА PHASE 1.6; ED-31 — РАТИФИЦИРОВАН PHASE 1.7; историческая метка «[ПРЕДЛОЖЕНИЕ ED-31]» superseded): сессия —
    один контролируемый цикл восстановления от остановки новой
    доставки событий до завершения классификации всех незавершённых
    FILLED-без-ack операций и EXG-гейта либо fail-closed
    EXECUTION_BLOCKED; РОВНО ДВЕНАДЦАТЬ нормативных шагов (расширен
    из девяти шагов PHASE 1.5: раздельная идентификация E2 и E4;
    проход РОВНО ОДИН — ТОЛЬКО при ≥1 E2; при ОТСУТСТВИИ E2 проход
    НЕ выполняется ни при каких E4; E4 остаётся EXECUTION_BLOCKED
    независимо от E2-запущенного технического replay; RECOVERED НЕ
    доказывает согласованность каждого экземпляра);
    per-ордерный VPM-проход,
    «профилактический» проход, автоматический повтор и новая
    сессия до завершения предыдущей ЗАПРЕЩЕНЫ;** повторы — только по
    новым доказательствам E2 или решению владельца (окно ТОЛЬКО E4
    проход не авторизует — ED-29; recovery-цикл запрещён; каждый
    успешный проход append-ит НОВЫЕ position_recovery_completed per
    rid [ФАКТ manager.py:1360-1373]); «профилактические» проходы
    запрещены; E2-запущенный проход технически replay-ит записи
    E4-экземпляров БЕЗ авторизации разрешения E4 (§3.3.1 шаг 10).

## 14. Явные не-цели (исключения)

* Нет тикового исполнения, частичных филлов, стоп-ордеров,
  OCO/bracket-логики, замены ордеров, тайм-экспирации ордеров
  (нет wall-clock домена — PD-14-зеркало), очередей ордеров глубже
  одного outstanding на rid (PHASE 1.3: усилено с «на слот» — E §1.4).
* Нет мульти-инструментального FILL-режима в рамках одного
  runtime_instance_id: [ЗАПРЕЩЁН — РАТИФИЦИРОВАНО ED-28 (PHASE 1.7):
  один instrument_id на runtime_instance_id] при неизменяемом
  watermark-контракте VPM (watermark — один на rid; пер-инструментные
  watermark'ы изобретать запрещено; Outcome B — E §1.4);
  мульти-инструментальность — только композиция «один инструмент на
  rid» (ратифицированный контракт; multi-slot selector — U-9 DEFERRED;
  >1 открытых слотов → fail-closed POSITION_VIEW_AMBIGUOUS).
* Нет отложенного исполнения (deferred fill): ожидание произвольно
  позднего BAR_CLOSED через промежуточные accepted-события —
  [БЛОКИРОВАНО] v1 (несовместимо с guard 3 + PD-20;
  EVENT_ORDERING §1.3; ED-27 — окно одного accepted-события).
* Нет ретроспективных отмен/починок закрытых окон: УЖЕ ЗАКРЫТОЕ окно
  PENDING-ордера — только fail-closed execution_blocked (INV-20;
  PHASE 1.3).
* Нет очередей/буферов событий glue, молча ждущих через сдвиги
  watermark (запрещено заданием PHASE 1.2 §3.3; §5.6 п.5 E-документа).
* Нет портфельного/кросс-инстансного агрегирования (V-10 отложено
  [ФАКТ]).
* Нет персистентности на диске, durable restart, snapshot restore;
  НЕТ восстановления при рестарте ОС-процесса (in-memory журналы
  теряются — R §10.2 L3; [ОТЛОЖЕНО/DEFERRED] H7.6 — §6.8 задания;
  PHASE 1.3 Correction D).
* Нет активации слоя EXECUTION Audit Ledger (отдельная будущая фаза —
  §11).
* Нет брокерской/сетевой/реально-денежной функциональности (N-9
  [ФАКТ]).
* Нет изменений принятых пакетов и контрактов (§4 задания); все
  потребности закрываются внешней композицией/glue.

## 15. Терминология (канонический глоссарий пакета)

| Термин | Значение | Первоисточник |
|---|---|---|
| Сигнальное событие S | событие, породившее DecisionEvent/SignalRecord, из которого создан ордер; якоря (stream_epoch, state_version_after, event_id, sequence_number) | DC-5 [ФАКТ] |
| Событие исполнения T | РОВНО следующее accepted-событие после S, при условии квалификации как допустимого бара ордера (BAR_CLOSED, та же эпоха, seq строго после S, инструмент/прогон — РОВНО инструмент ордера: один BAR_CLOSED несёт РОВНО один instrument_id [ФАКТ events.py:197-199]); скоуп окна — rid (PHASE 1.3; E §1.4); поставщик цены филла; PHASE 1.2 (ED-27) | ED-6/ED-27; P §2.2; E §1.1/§1.4 |
| Окно исполнения (execution window) | протокольный слот РОВНО ОДНОГО accepted-события после S: ордер разрешается (fill или cancel) до advance этого события; инварианты INV-17a/17b; отложенное исполнение [БЛОКИРОВАНО] v1 | ED-27; E §1.2-§1.3 [РАТИФИЦИРОВАНО ED-27 — PHASE 1.7] |
| EXECUTION_WINDOW_EXPIRED | причина отмены: следующее accepted-событие не квалифицирует как допустимый бар ордера (не-бар / чужой инструмент / чужая эпоха); отмена ДО advance; **ТОЛЬКО при ОТКРЫТОМ окне (PHASE 1.3): УЖЕ ЗАКРЫТОЕ окно — НЕ эта причина (и вообще НЕ отмена): fail-closed execution_blocked (INV-20) | ED-27; L §4; E §3.1 шаг 2.0-б [РАТИФИЦИРОВАНО ED-27 — PHASE 1.7] |
| УЖЕ ЗАКРЫТОЕ окно (already-closed window) | PENDING-ордер, чей signal-якорь != confirmed watermark (пережил advance — INV-17b-нарушение/дефект glue): НЕ штатное истечение; НЕТ fill, НЕТ отмены — execution_blocked + сохранение доказательств + владелец | PHASE 1.3; E §3.1 шаг 2.0-б/§8; L §1.2; INV-20; ARCH §12.5 сц.7 [РАТИФИЦИРОВАНО ED-27 — PHASE 1.7; PHASE 1.3] |
| Окно append-before-state VPM | меж-шаговое окно внутри vpm.apply/on_reset: journal-append завершён, ephemeral-мутации не завершены — переход в PJ при пустых реестрах (is_applied()==False/transition_for()==None НИЧЕГО не доказывают); шести-состояное доказательство R §6.2 | PHASE 1.3; [ФАКТ manager.py:995-1008/1058-1068 (apply); :1263-1309 (RESET)]; R §2 M3a2/M6a; INV-15 [РАТИФИЦИРОВАНО ED-25/ED-31 — PHASE 1.7] |
| K2a-реконструкция (семи-шаговая последовательность) | РОВНО семь шагов §6.7 (ED-30; PHASE 1.4; шаг 2 — точный API PHASE 1.5): детекция E2 → verify PJ/identity (выборка all_records()/journal_for(rid) → verify_continuity() ВСЕГО PJ без аргументов → verify_record(record) найденных записей → количество кандидатов + identity-связка) → публичный vpm.recover() → verify recovery_status == RECOVERED → verify is_applied/transition_for → verify якорей/watermark'ов → fill_applied; любой отказ → Outcome 3; matching PJ-переход — необходимое, но НЕ достаточное условие ack (INV-21) | PHASE 1.4/1.5; R §6.7 [РАТИФИЦИРОВАНО ED-30/ED-31 — PHASE 1.7] |
| Recovery-сессия | **(PHASE 1.5 — формальное определение, R §3.3.1; ПЕРЕ-ПИСАНА PHASE 1.6 — раздельная авторизация E2/E4; кардинальность уточнена PHASE 1.7 — исправление 6.1):** один контролируемый цикл восстановления: начинается после остановки новой доставки событий; заканчивается ТОЛЬКО после завершения классификации ВСЕХ обнаруженных незавершённых FILLED-без-ack операций и прохождения кросс-журнального гейта (EXG) ЛИБО после перевода соответствующих экземпляров в EXECUTION_BLOCKED; единица кардинальности МАКСИМУМ ОДНОГО глобального vpm.recover() (INV-22; PHASE 1.7): РОВНО ОДИН проход, если обнаружен хотя бы один E2; РОВНО НОЛЬ проходов, если E2 отсутствует — НЕЗАВИСИМО от наличия E4; per-ордерный VPM recovery ЗАПРЕЩЁН; порядок — РОВНО ДВЕНАДЦАТЬ шагов (остановка доставки → ExecutionEngine.recover() → сбор полного набора → инспекция полного PositionJournal + классификация E1-E6 → РАЗДЕЛЬНАЯ идентификация E2 и E4 → РОВНО ОДИН vpm.recover() ТОЛЬКО при ≥1 E2 → при ОТСУТСТВИИ E2 проход НЕ выполняется ни при каких E4 → перепроверка E2-свидетельств публичными API → разрешение E2-ордеров ТОЛЬКО после индивидуальной полной перепроверки → E4 остаётся EXECUTION_BLOCKED НЕЗАВИСИМО от E2-запущенного технического replay → EXG-гейт → завершение после допустимого исхода КАЖДОГО незавершённого ордера и возобновление доставки только ЯВНО допущенных экземпляров); ЗАПРЕЩЕНЫ: per-ордерный VPM-recovery, «профилактический» проход без E2 (в т.ч. проход «потому что есть E4» — ED-29), автоматический повтор после неудачного прохода, новая сессия до завершения/фолл-клоза предыдущей, трактовка RECOVERED как доказательства согласованности каждого экземпляра или авторизации исходов E4; повторный глобальный проход — только по НОВЫМ E2-доказательствам после ЗАВЕРШЁННОЙ сессии либо по явному решению владельца | PHASE 1.4/1.5/1.6; R §3.3/§3.3.1 [РАТИФИЦИРОВАНО ED-31 — PHASE 1.7; INV-22; ED-29] |
| EXG per-rid / результат recovery-сессии (PHASE 1.7; уточнено PHASE 1.8) | кросс-журнальный гейт EXG-1…EXG-6 оценивается ГЛОБАЛЬНО (весь EJ + весь PJ) и PER-RID: per-rid результат EXG_RID_PASSED | EXG_RID_FAILED — R §4.1; общий результат recovery-сессии — SESSION_PASSED | SESSION_FAILED (R §4.1): SESSION_PASSED требует глобальной целостности обоих журналов + успешного глобального replay разрешённого E2-триггера (вакантно при отсутствии E2) + EXG_RID_PASSED для КАЖДОГО затронутого rid + допустимого исхода КАЖДОГО незавершённого ордера + E4 сохранён в EXECUTION_BLOCKED без ложного завершения; возобновление доставки — ТОЛЬКО для экземпляров с EXG_RID_PASSED, НЕ находящихся в EXECUTION_BLOCKED (никогда — для E4). **(PHASE 1.8 — семантика EXG_RID_PASSED):** EXG_RID_PASSED означает «глобальная и per-rid проверка целостности и согласованности успешна; ВСЕ незавершённые операции rid имеют допустимый протокольный исход, включая разрешённый fail-closed EXECUTION_BLOCKED для E4 (EXG-5(B))» и НЕ означает: все ордера исполнены / все филлы применены / E4 восстановлен / доставка E4 разрешена; E4-rid может иметь EXG_RID_PASSED (доказательство согласованности сохранённого blocked-состояния) при СОХРАНЁННОМ EXECUTION_BLOCKED; EXG_RID_FAILED — только настоящий дефект/противоречие/непоказуемость/нарушение протокола; SESSION_FAILED — только настоящий дефект (ожидаемая блокировка E4 — НЕ основание); при дефекте ГЛОБАЛЬНОЙ целостности частичного возобновления нет; глобальный RECOVERED (статус VPM) НЕ трактуется как доказательство согласованности всех rid [ФАКТ manager.py:274-279] | PHASE 1.7/1.8; R §4 (EXG-5 A/B)/§4.1 (исправление 6.2 ТЗ PHASE 1.7; §4.1-§4.3 ТЗ PHASE 1.8); ARCH §12.8 |
| VPM recovery-completed записи | position_recovery_completed — audit-only PJ-записи per rid {digest_anchor, recovered_records, recovery_status}, append-имые КАЖДЫМ успешным VPM-проходом (без dedup — повторные проходы накапливают записи; replay их пропускает); НЕ трактуются как per-order/per-rid статус завершения | [ФАКТ manager.py:1360-1373/1389-1392]; R §3.3 |
| M6a-реконструкция (recover()-альтернатива) | Альтернатива умолчанию Outcome 3 для E4 — [ОТЛОЖЕНО/DEFERRED за пределы v1; PHASE 1.7: ED-29 ратифицирован в редакции умолчания — Outcome 3 — ЕДИНСТВЕННОЕ поведение v1]: публичный vpm.recover() детерминированно воспроизводит _apply_reset_state из position_reset_observation ± RESET_CLEARING БЕЗ новых reset-записей (в отличие от re-delivery); НИ re-delivery ResetNotice, НИ reconstruction НЕ разрешены в v1 (обе альтернативы отложены за пределы v1); НЕ активируются E2-запущенным глобальным проходом смешанной сессии — технический replay E4-записей НЕ разрешает E4 (PHASE 1.6/1.7) | PHASE 1.4/1.6/1.7; R §7.5/§4.1 [ED-29 — РАТИФИЦИРОВАН в редакции умолчания PHASE 1.7] |
| Три уровня авторизации восстановления (PHASE 1.6) | различаются РОВНО ТРИ уровня: (i) ГЛОБАЛЬНЫЙ ТЕХНИЧЕСКИЙ REPLAY — физическое выполнение одного vpm.recover() над ВСЕМ журналом (все rid/все записи [ФАКТ manager.py:1315-1373]); (ii) ПЕР-ЭКЗЕМПЛЯРНАЯ авторизация восстановления — право экземпляра быть реконструированным протоколом (авторизуется РОВНО детекцией E2; для E4 — ТОЛЬКО ратифицированный ED-29); (iii) ПЕР-ОРДЕРНАЯ авторизация исхода — право конкретного ордера на fill_applied/fill_voided (ТОЛЬКО после его собственной полной перепроверки §6.7/§6.4); глобальный RECOVERED доказывает ТОЛЬКО успешность replay-механики VPM, НЕ согласованность КАЖДОГО runtime_instance_id [ФАКТ manager.py:274-279 — RECOVERY_CONSISTENCY_PASSED/UNPROVEN — внешняя резолюция гейта, фиксируется glue] и НЕ является per-экземплярной/per-ордерной авторизацией | PHASE 1.6; R §3.3.1 шаги 6-10/§3.3 п.1/§6.2/§6.7 [РАТИФИЦИРОВАНО ED-30/ED-31 — PHASE 1.7; ED-29] |
| Композиционный контракт (ED-28) | ратифицированный контракт «один instrument_id на runtime_instance_id» (портфель = несколько rid, каждый со своим watermark'ом/окном); мульти-инструментальный FILL в одном rid ЗАПРЕЩЁН; multi-slot selector не входит в v1 (U-9 DEFERRED); >1 открытых слотов → fail-closed POSITION_VIEW_AMBIGUOUS/EXECUTION_BLOCKED | PHASE 1.3/1.7; E §1.4; INV-19 [РАТИФИЦИРОВАНО — PHASE 1.7] |
| Уровни восстановления L1/L2/L3 | L1 — прерывание в том же процессе (журналы живы; в скоупе); L2 — пересоздание движка с реинжекцией журнала (в скоупе — РАТИФИЦИРОВАНО ED-11/ED-30/ED-31, PHASE 1.7); L3 — рестарт ОС-процесса (in-memory журналы потеряны; [ОТЛОЖЕНО/DEFERRED] H7.6) | PHASE 1.3 Correction D; R §10.2/§7.3; §12.5 сц.14-16 |
| fill-before-advance | инвариант INV-4 | E §1 |
| FILL-режим | режим glue: переходы VPM применяются только по филлам H.7.5 | [ФАКТ DOWNSTREAM_INTEGRATION §4 H.7.3.4] |
| DIRECT-режим | текущий принятый режим немедленного apply | [ФАКТ PD-6] |
| outstanding-ордер | ордер в состоянии PENDING | L §1 |
| Pre-flight | полная валидация до FILL_CREATED (структура, provenance, причинность, элигибильность, конфликты) | ED-20 |
| ExecutionJournal (EJ) | append-only журнал слоя исполнения (§8) | ED-13 |
| EXECUTION_BLOCKED | fail-closed блокировка исполнения экземпляра при непоказуемой согласованности | R §4 |
| fill_voided | служебная отмена филла без применения (окно сбоя/RESET) | ED-11/ED-12 |
| Допустимый бар (eligible bar) | BAR_CLOSED-событие с accepted-исходом, строго после S, той же эпохи, ИНСТРУМЕНТА/ПРОГОНА ордера, квалифицирующее ОТКРЫТОЕ окно исполнения (ED-27) | ED-6/ED-27 |
| Доверенный provider | glue-контур владельца, поставляющий ExecutionPrice с source из policy.price_policy.provider_versions | PD-6 [ФАКТ] |
| PositionStateSource | доверенный read-only glue-источник позиционных данных поверх публичных API VPM; единственный канал позиционных данных движка | ED-21; §4.7.1 [РАТИФИЦИРОВАНО ED-21 — PHASE 1.7] |
| PositionSnapshot | иммутабельный снимок позиции (PositionView.as_dict() + freshness-привязка + composition-binding), фиксируемый движком как доказательство | ED-21; §4.7.2 [РАТИФИЦИРОВАНО ED-21 — PHASE 1.7] |
| BarEvidence | иммутабельный handoff bar-доказательств glue→provider (identity-якоря события + payload {bar: OHLCV}); замена «голого» bar_anchor | ED-23; P §1.4 [РАТИФИЦИРОВАНО ED-23 — PHASE 1.7] |
| Outcome 1/2/3 | ровно три исхода RESET-решения о филле CREATED-без-ack: (1) переход существует (реестры и/или PJ; verify якорей) → recovery fill_applied; (2) переход отсутствует — СОВМЕСТНОЕ доказательство (реестры И PJ — состояние E1; PHASE 1.3) → VOIDED; (3) непоказуемо (E4/E6) → EXECUTION_BLOCKED; единственный путь разрешения FILLED-без-ack old-epoch (R §5.3; INV-18) | ED-25; R §6/§6.2 [РАТИФИЦИРОВАНО ED-25 — PHASE 1.7] |
| Reconstruction-данные | минимальные канонические payload'ы (SignalRecord/RiskVerdict/ExecutionPrice as_dict), хранимые EJ для восстановления входов apply() | ED-22; R §8 [РАТИФИЦИРОВАНО ED-22 — PHASE 1.7] |
| execution_config_sha256 | identity конфигурации слоя (N-22-зеркало) | ED-18 |

Терминология унаследована без переименований из принятых стадий
(signal/verdict/transition/watermark/journal/recovery). Настоящий
глоссарий обязателен для всех документов пакета H.7.5.
