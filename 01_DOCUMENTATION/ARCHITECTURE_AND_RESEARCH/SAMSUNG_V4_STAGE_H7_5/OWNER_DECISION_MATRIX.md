# SAMSUNG V4 — STAGE H.7.5 (PHASE 1.12 CORRECTION A: OWNER DECISION MATRIX METADATA SYNCHRONIZATION)
# OWNER_DECISION_MATRIX — МАТРИЦА РЕШЕНИЙ ВЛАДЕЛЬЦА H.7.5 (НАСЛЕДОВАННЫЕ + ED-1…ED-31)

**Дата:** 2026-12-06 (базовый пакет PHASE 1.12; пакет PHASE 1.12
CORRECTION A).
ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `1dd652a086a02780478236fed8ef9e2dece326df` (main; коммит
интеграции владельцем пакета PHASE 1.12; родитель `1ddf423…` —
интеграция владельцем пакета PHASE 1.11; дед `3638a324…` — интеграция
владельцем пакета PHASE 1.10).
**Правила:** §1 — ТОЛЬКО унаследованные РАТИФИЦИРОВАННЫЕ/принятые
решения с точными источниками (не переоткрываются). §2 — ED-1…ED-31 —
OWNER-RATIFIED (PHASE 1.7): КАЖДОЕ ратифицировано владельцем по
делегированному техническому решению от 2026-12-05; ратификации не
переоткрываются; колонки «Рекомендация/Последствия/Риск/Зависимости»
— историческая аргументация ратифицированных решений, а НЕ открытое
голосование. §3 — актуальные нерешённые (unresolved) и блокирующие
(blocked) позиции; статусы OWNER-RATIFIED / RESOLVED / DEFERRED /
BLOCKED / UNRESOLVED не смешиваются. **PHASE 1.1:** добавлены ED-21…ED-26 по
корректировкам A-D владельца (позиционный handoff; реконструкция
входов recovery; RESET/K2 — три исхода; bar-evidence; price-time;
TOBL-H5-7/8); U-3 заменён на U-14 (расширенная постановка price-time).
**PHASE 1.2:** (а) ED-7 СКОУПЛЕН: из предложения исключено
price_time-решение («price_time=event_time / EVENT_TIME_PROVIDED»
более НЕ является частью ED-7 — противоречие с ED-24/U-14 устранено;
price_time/time_policy — исключительно ED-24/U-14); (б) добавлен
ED-27 — политика ОКНА ИСПОЛНЕНИЯ (CORRECTION A PHASE 1.2: событие
исполнения = РОВНО следующее accepted-событие; отложенное исполнение
[БЛОКИРОВАНО] v1); (в) U-17 добавлен; U-1/ED-перечень расширен до
ED-27. Никакое предложение не описывается как owner-approved; ни один
открытый upstream-вопрос не закрывается молча (§9 задания PHASE 1;
§10 задания PHASE 1.1; §10 задания PHASE 1.2: метки [UPSTREAM FACT]/
[PROPOSED]/[OWNER DECISION REQUIRED]/[BLOCKED]/[DEFERRED] обязательны).
**PHASE 1.3 (Corrections A-D):** (а) ED-5 пере-формулирован —
кардинальность усилена до «≤1 outstanding-ордер на rid (ЛЮБОГО
инструмента)» (watermark VPM без измерения инструмента [ФАКТ
manager.py:432-433/1709-1719]; E §1.4); (б) ED-27 уточнён — скоуп rid;
EXECUTION_WINDOW_EXPIRED ТОЛЬКО при открытом окне; закрытое окно →
execution_blocked (INV-20; E §3.1 шаг 2.0-б); (в) ED-25 уточнён —
шести-состояное совместное доказательство (реестры И PJ; окно
append-before-state VPM [ФАКТ manager.py:995-1008/1058-1068]; INV-15
пере-формулирован); (г) добавлены ED-28 (композиционный контракт «один
инструмент на rid» — Outcome A; мульти-инструментальный FILL в одном
rid [БЛОКИРОВАНО] — Outcome B; отдельного Outcome C не существует) и
ED-29 (окно append-before-state RESET-пути VPM — Outcome 3 по
умолчанию; опциональный re-delivery — владелец + TOBL-R1); (д) U-1
расширен до ED-1…ED-29; добавлены U-18/U-19; §3.3 — сводка PHASE 1.3.
**PHASE 1.4 (VPM RECOVERY CORRECTIONS):** (а) ED-29 дополнен — к
опциональному re-delivery-пути (TOBL-R1(a)) добавлена ПРЕДЛОЖЕННАЯ
альтернатива «реконструкция RESET публичным vpm.recover()»
(TOBL-R1(b); [ФАКТ]: _replay_reset_observation + replay RESET_CLEARING
детерминированно воспроизводят _apply_reset_state БЕЗ новых
reset-записей; умолчание Outcome 3 СОХРАНЕНО — R §7.5); (б) добавлен
ED-30 — K2a-реконструкция: РОВНО семи-шаговая последовательность
«детекция E2 → verify PJ/identity → публичный vpm.recover() (ОДИН
глобальный проход на recovery-сессию; glue-шаг) → verify
recovery_status == RECOVERED → verify is_applied/transition_for →
verify якорей/watermark'ов → ТОЛЬКО ТОГДА fill_applied»; инвариант
INV-21 (matching PJ-переход — необходимое, НЕ достаточное условие
ack) и INV-22 (номенклатура/кардинальность: ExecutionEngine.recover()
vs VirtualPositionManager.recover()); [ФАКТ]: публичный recover()
VPM детерминированно реконструирует операционное состояние из
собственного журнала (manager.py:1315-1373/1540-1669) — K2a НЕ
[БЛОКИРОВАНО]; (в) U-1 расширен до ED-1…ED-30; добавлен U-20;
§3.4 — сводка PHASE 1.4.
**PHASE 1.5 (RECOVERY API PRECISION AND SESSION BOUNDARIES):** (а)
**CORRECTION A — точная семантика verify-функций [ФАКТ journal.py:
161-195, пере-верифицировано на `102c9c39…`]:** verify_continuity() —
без аргументов, непрерывность record_index ВСЕГО журнала (проверка
непрерывности произвольной выборки НЕ поддерживается);
verify_record(record) — валидация record_sha256 ОДНОЙ записи; все
формулировки «verify_continuity на/по выборке» исправлены; нормативная
последовательность PJ-инспекции K2a (R §6.7 шаг 2): выборка
all_records()/journal_for(rid) → verify_continuity() всего PJ →
verify_record(record) найденных записей → количество кандидатов +
identity-связка; семь шагов K2a СОХРАНЕНЫ; (б) **CORRECTION B —
формальное определение recovery-сессии (R §3.3.1):** сессия — один
контролируемый цикл от остановки новой доставки событий до
завершения классификации всех незавершённых FILLED-без-ack операций
и EXG-гейта либо fail-closed EXECUTION_BLOCKED; девять нормативных
шагов; запрещены per-ордерный VPM-recovery, «профилактический»
проход, автоматический повтор, новая сессия до завершения
предыдущей; повторный глобальный проход — только по НОВЫМ
доказательствам после ЗАВЕРШЁННОЙ сессии либо по решению владельца;
(в) **CORRECTION C — уточнение E1 при неудачном VPM-recovery
(R §6.4 п.г):** E1 разрешена ТОЛЬКО при полном независимом
доказательстве отсутствия перехода (verify_continuity() всего PJ
успешен + все verify_record() успешны + нет противоречивых записей);
дефект PJ, блокирующий проверки, → E6 → Outcome 3; (г) добавлен
ED-31; U-1 расширен до ED-1…ED-31; добавлен U-21; §3.5 — сводка
PHASE 1.5.
**PHASE 1.6 (E2/E4 RECOVERY SESSION CONSISTENCY):** устранено
противоречие PHASE 1.5 (R §3.3.1 шаг 5 «детекция E2/E4 запускает
РОВНО ОДИН глобальный проход» vs R §6.2 строка E4 «реконструкция
по умолчанию НЕ выполняется; только ратифицированный ED-29»): (а)
**CORRECTION A — ED-29 уточнён:** умолчание Outcome 3 для E4 —
ЕДИНСТВЕННОЕ действующее поведение до ратификации; ПРЕДЛОЖЕННАЯ
альтернатива (реконструкция публичным vpm.recover()) требует ЯВНОЙ
ратификации владельцем + TOBL-R1(b); НЕ одобрена по умолчанию (not
approved by implication); НЕ активируется E2-запущенным глобальным
проходом смешанной recovery-сессии (технический replay reset-записей
E4-экземпляра НЕ является ратификацией ED-29); никакой автоматической
реконструкции RESET/повторной доставки ResetNotice/автоматических
VOIDED/fill_applied/завершений RESET при неоднозначности; триггер
прохода recovery-сессии — РОВНО детекция E2; (б) **CORRECTION B —
ED-31(B) дополнен:** порядок recovery-сессии — РОВНО ДВЕНАДЦАТЬ
шагов (расширен из девяти PHASE 1.5: раздельная идентификация E2 и
E4; проход ТОЛЬКО при ≥1 E2; при отсутствии E2 проход НЕ выполняется
ни при каких E4; E4 остаётся EXECUTION_BLOCKED независимо от
E2-запущенного технического replay; RECOVERED — статус VPM, НЕ
доказательство согласованности КАЖДОГО runtime_instance_id [ФАКТ
manager.py:274-279]); (в) **CORRECTION C — смешанная сессия E2+E4:**
различаются глобальный технический replay / пер-экземплярная
авторизация восстановления / пер-ордерная авторизация исхода; ни
один E4-ордер не получает fill_applied/fill_voided/завершённый
RESET-исход «потому что проход вернул RECOVERED»; U-19/U-21
дополнены; НИ ОДНОГО нового ED не введено (ни одно решение владельца
не подаётся как одобренное; §3.6 — сводка PHASE 1.6).
**PHASE 1.7 (OWNER RATIFICATION & FINAL ARCHITECTURE CONSISTENCY):
РАТИФИКАЦИЯ.** Все ED-1…ED-31 РАТИФИЦИРОВАНЫ владельцем по
делегированному владельцем техническому решению от 2026-12-05:
исходные ID, формулировки и трассируемость СОХРАНЕНЫ; §2 пере-озаглавлен
(«OWNER-RATIFIED»); исторические формулировки «PROPOSED/не ратифицировано»
в тексте разделов и в блоках истории PHASE 1.1–1.6 сохранены как история
и superseded настоящей фазой. Ратифицированные содержания ключевых ED:
ED-6/ED-27 — окно исполнения и skip-политика; ED-7 — NEXT_BAR_OPEN
(строго `bar["open"]` следующего квалифицирующего accepted BAR_CLOSED;
price_source_policy=LATER_EVENT); ED-8 + U-5 — РОВНО ОДИН вызов price
provider на допустимое событие, повторные попытки ЗАПРЕЩЕНЫ, явный
отказ → отмена без fallback, неожиданное исключение →
execution_evaluation_error + fail-closed; ED-19 расширен —
`PositionTransition` добавлен в импорт-белый список (публичный метод
confirm_fill_applied принимает этот тип; BOUNDARIES §2.1/§3);
ED-21/ED-28 — позиционный handoff и «один instrument_id на rid»
(мульти-инструментальный FILL в одном rid запрещён; multi-slot
selector не входит в v1; >1 открытых слотов → fail-closed
POSITION_VIEW_AMBIGUOUS); ED-24/U-14 — выбран EVENT_TIME_ABSENT_DECLARED:
`ExecutionPrice.price_time = None`, `time_policy =
EVENT_TIME_ABSENT_DECLARED`, `RuntimeEvent.event_time` остаётся
исходной меткой события и НЕ трактуется как время открытия/закрытия
бара или фактического исполнения; конструирование отсутствующих меток
ЗАПРЕЩЕНО; `price_time`/`time_policy` входят в identity ExecutionPrice;
`price_policy_version` фиксирует выбор; ED-29 — для E4 в v1 действует
РОВНО Outcome 3 EXECUTION_BLOCKED: НИ re-delivery ResetNotice, НИ
реконструкция RESET через VPM recover НЕ разрешены; ОБЕ альтернативы
отложены за пределы v1; E2-запущенный глобальный replay E4 НЕ
разрешает; ED-30 — K2a: РОВНО семь шагов до fill_applied, включая
обязательную публичную VPM-реконструкцию при E2 и последующую полную
перепроверку; ED-31 — точный API PositionJournal и формальный протокол
recovery-сессии Phase 1.6 (двенадцать шагов). Решения U-4…U-10 (§5
задания PHASE 1.7): U-4 — skip для не-accepted события подтверждён,
неиспользуемая причина отмены ELIGIBLE_BAR_NOT_PROCESSED УДАЛЕНА из
CANCELLATION_REASONS; U-5 — НОЛЬ повторных вызовов provider; U-6 —
существующие ордера продолжают действовать во время H6 suspension,
новые не создаются; U-7 — execution_enabled — обязательное поле
immutable ExecutionConfig, передаваемой composition root, умолчание
False, никаких environment variables/Telegram toggles/скрытого
runtime-разрешения, смена config identity при непустом EJ запрещена;
U-8 — H7.4 EXECUTION activation — отдельная будущая фаза; U-9 —
multi-slot selector — DEFERRED (>1 открытых слотов → fail-closed,
не произвольный выбор); U-10 — wall-clock expiry/timeouts pending —
DEFERRED (никаких системных часов в ядре). Статусы U — §3 (обновлены).
Финальная междокументная сверка §8 задания — выполнена (все 8
документов; SHA256_MANIFEST пересчитан на базлайне `9d7bcaf…`).
**PHASE 1.8 (FINAL EXG / ED-19 / IMPLEMENTATION GATE CONSISTENCY):
устранение последних междокументных противоречий PHASE 1.7.** Фаза —
ТОЛЬКО документация (ноль Python, ноль тестов, ни один принятый
пакет не изменён; ни один новый ED не введён — ратификации PHASE 1.7
не пересматриваются). Исправления настоящего документа:
**(ED-19 — §3 ТЗ PHASE 1.8)** строка ED-19 в §2 была последним
местом, где сохранился СТАРЫЙ whitelist без PositionView/Portfolio
View/PositionTransition, тогда как актуальный whitelist BOUNDARIES
§1.2 (расширенный PHASE 1.7) уже включает все восемь публичных
tипов/функций — строка §2 синхронизирована PHASE 1.8 ДОСЛОВНО с
BOUNDARIES §1.2 (запрет VirtualPositionManager и virtual_position
.manager сохранён; действующие ссылки на ED-19 сверены во всех
документах — BOUNDARIES §1.2/§2.1/§3, ARCHITECTURE §4.7/§15,
EVENT_ORDERING §3.3, RECOVERY §1.2, ROADMAP §2.2/GATE-4/§6.8,
SHA256_MANIFEST; исторические блоки предыдущих фаз, явно обозначенные
как исторические, не переписываются); **(§3.8)** добавлена сводка
позиций PHASE 1.8 (EXG-5 A/B; EXG_RID_PASSED; SESSION_PASSED/
SESSION_FAILED; смешанная сессия; GATE-2 PRE/GATE-9 POST);
**(U-2)** уточнено: гейт остаётся ОТКРЫТЫМ до фактического выполнения
Pre-implementation proof (TOBL-H5-1…9 — GATE-2 PRE); TOBL-PI-1…4 —
Post-implementation integration gate (GATE-9 POST) — НЕ prerequisite
старта реализации. Исторические блоки PHASE 1.1–1.7 сохранены как
история.
**PHASE 1.9 (FINAL ROADMAP STATUS AND ED-29 ALIGNMENT):** устранение
оставшихся устаревших формулировок рабочей дорожной карты после
PHASE 1.8. Фаза — ТОЛЬКО документация (ратификация ED-1…ED-31 не
пересматривается; ни один новый ED не введён; семантика
EXG-5/EXG_RID_PASSED/SESSION_PASSED/SESSION_FAILED и определения
GATE-2 PRE/GATE-9 POST не меняются). Правка настоящего документа:
**(U-1 — §2.D ТЗ PHASE 1.9)** в строке U-1 устаревшая ссылка «после
аудита PHASE 1.7» заменена актуальной последовательностью перехода к
реализации: 1) успешный финальный архитектурный аудит PHASE 1.8;
2) фактическое прохождение GATE-2 PRE; 3) отдельное ТЗ на реализацию;
добавлена §3.9 — сводка позиций PHASE 1.9 и примечание об
историческом характере свёр §3.1-§3.6. Исторические блоки
PHASE 1.1–1.8 сохранены как история.
**PHASE 1.10 (FINAL AUDIT POINTER CORRECTION):** актуализация
указателя финального архитектурного аудита после интеграции
владельцем пакета PHASE 1.9 (базовый коммит `68d40b1a…`). Фаза —
ТОЛЬКО документация (ратификация ED-1…ED-31 не пересматривается; ни
один новый ED не введён; ни один принятый пакет не изменён; семантика
EXG-5/EXG_RID_PASSED/SESSION_PASSED/SESSION_FAILED и определения
GATE-2 PRE/GATE-9 POST не меняются). Правки настоящего документа:
**(U-1 — §2 ТЗ PHASE 1.10)** в строке U-1 последовательность перехода
к реализации актуализирована: 1) успешный финальный архитектурный
аудит PHASE 1.9; 2) фактическое прохождение GATE-2 PRE; 3) отдельное
ТЗ на реализацию; **(§3.9 — §3 ТЗ PHASE 1.10)** строка U-1 сводки
PHASE 1.9 синхронизирована с исправленной последовательностью; строка
GATE-1 той же сводки несёт тот же указатель аудита и актуализирована
одинаково (PHASE 1.8 → PHASE 1.9; актуализация PHASE 1.9 указывала
на аудит PHASE 1.8 до интеграции пакета PHASE 1.9). Исторические
блоки PHASE 1.1–1.9 сохранены как история. Итоговый статус пакета:
**READY FOR FINAL ARCHITECTURE AUDIT — H7.5 PHASE 1.10** (НЕ
разрешает реализацию; решение о переходе к реализации принимает
владелец после независимого аудита пакета).
**PHASE 1.11 (FINAL AUDIT POINTER SYNCHRONIZATION):** устранение
последнего несоответствия между текущим статусом архитектурного
пакета H7.5 PHASE 1.10 и действующими ссылками на обязательный
финальный архитектурный аудит перед реализацией после интеграции
владельцем пакета PHASE 1.10 (базовый коммит `3638a324…`). Фаза —
ТОЛЬКО документация (ратификация ED-1…ED-31 не пересматривается; ни
один новый ED не введён; ни один принятый пакет не изменён; семантика
EXG-5/EXG_RID_PASSED/SESSION_PASSED/SESSION_FAILED и определения
GATE-2 PRE/GATE-9 POST не меняются). Правки настоящего документа:
**(U-1 — §2.B ТЗ PHASE 1.11)** в действующей строке U-1 ссылка на
финальный архитектурный аудит PHASE 1.9 заменена на PHASE 1.10 —
последовательность перехода к реализации сохранена: 1) успешный
финальный архитектурный аудит PHASE 1.10; 2) фактическое прохождение
GATE-2 PRE; 3) отдельное ТЗ на реализацию; статус RESOLVED (PHASE
1.7) и факт ратификации ED-1…ED-31 не меняются; **(§3.9 — §3 ТЗ
PHASE 1.11)** строки GATE-1/U-1 сводки PHASE 1.9 синхронизированы с
указателем PHASE 1.10 (актуализация PHASE 1.11; актуализация
PHASE 1.10 указывала на аудит PHASE 1.9). Междокументная проверка
(§3 ТЗ PHASE 1.11): действующие указатели на обязательный финальный
аудит в H7.5 указывают на PHASE 1.10; исторические записи
PHASE 1.1–1.10 не переписывались; определения GATE-2 PRE/GATE-9 POST,
ED-1…ED-31 и EXG-5 не менялись. Исторические блоки PHASE 1.1–1.10
сохранены как история. Итоговый статус пакета: **READY FOR FINAL
ARCHITECTURE AUDIT — H7.5 PHASE 1.11** (НЕ разрешает реализацию;
решение о переходе к реализации принимает владелец после
независимого аудита пакета; исторический статус фазы PHASE 1.11 —
superseded актуальным итоговым статусом пакета, см. блок
PHASE 1.12 CORRECTION A ниже).
**PHASE 1.12 CORRECTION A (OWNER DECISION MATRIX METADATA
SYNCHRONIZATION):** устранение остаточного противоречия после
PHASE 1.12 — заголовок, метаданные и блок «Правила» настоящего
документа оставались на уровне PHASE 1.11 и утверждали, что
ED-1…ED-31 всё ещё PROPOSED («НИ ОДНО не принято владельцем»), что
противоречило ратификации PHASE 1.7, зафиксированной в §2/§3
настоящего документа и в действующих разделах остальных семи
документов H7.5 (пакет PHASE 1.12; базовый коммит `1ddf423…`,
интегрирован владельцем как `1dd652a…`). Фаза — ТОЛЬКО документация
(ни один новый ED не введён; ратификации PHASE 1.7 не
пересматриваются; ни один принятый пакет не изменён; семантика
EXG-5/EXG_RID_PASSED/SESSION_PASSED/SESSION_FAILED и определения
GATE-2 PRE/GATE-9 POST не меняются). Правки настоящего документа:
заголовок приведён к пакету PHASE 1.12 CORRECTION A; дата и базовый
коммит актуализированы (`1dd652a086a02780478236fed8ef9e2dece326df` =
интеграция владельцем пакета PHASE 1.12; родитель `1ddf423…` —
интеграция PHASE 1.11; дед `3638a324…` — интеграция PHASE 1.10);
блок «Правила» исправлен: §1 — унаследованные принятые решения;
§2 — ED-1…ED-31 OWNER-RATIFIED (PHASE 1.7); §3 — актуальные
нерешённые и блокирующие позиции; противоречивое утверждение о
статусе PROPOSED удалено; колонки «Рекомендация/Последствия/Риск/
Зависимости» §2 явно сохранены как историческая аргументация
ратифицированных решений, а не открытое голосование; исторические
таблицы/блоки PHASE 1.1–1.6 и фазовые блоки PHASE 1.7–1.11 сохранены
дословно как история; техническая семантика ED-1…ED-31, U-2,
U-8/U-9/U-10, ED-29, EXG, RESET, GATE-2 PRE и GATE-9 POST не
менялась. Устаревший итоговый статус PHASE 1.11 superseded;
актуальный итоговый статус пакета: **READY FOR FINAL CROSS-DOCUMENT
ARCHITECTURE AUDIT — H7.5 PHASE 1.12** (НЕ разрешает реализацию;
требуются независимый финальный кросс-документный архитектурный
аудит, фактическое прохождение GATE-2 PRE и отдельное ТЗ владельца
на реализацию).
**Метки (легенда пакета — полная в ARCHITECTURE_H7_5.md):** [ФАКТ] ≡ [UPSTREAM FACT]; [ПРЕДЛОЖЕНИЕ] ≡ [PROPOSED]; [ВОПРОС ВЛАДЕЛЬЦУ] ≡ [OWNER DECISION REQUIRED]; [БЛОКИРОВАНО] ≡ [BLOCKED]; [ОТЛОЖЕНО] ≡ [DEFERRED].

---

## 1. Унаследованные решения (INHERITED; источники — принятые документы базлайна)

### 1.1. H.6.2 (V-решения и N/S-конвенции)

| ID | Тема | Статус | Источник |
|---|---|---|---|
| V-8=A | Reader — отдельный package | ПРИНЯТО владельцем (H.6.2.1) | `OWNER_DECISIONS_H6_2_1.md` |
| V-9=B | event_time + processing_timestamp — раздельные не-identity поля | ПРИНЯТО владельцем (H.6.2.1) | там же; граница source-identity — OD-16 H7.4 [ФАКТ] |
| V-11=ACCEPT | имена пакетов (вкл. `virtual_execution/`) и Signal Dictionary | ПРИНЯТО владельцем (H.6.2.1) | там же; `DOWNSTREAM_ARCHITECTURE.md` §9 |
| V-12=A | DECISION_ERROR — аудит без авто-приостановки | ПРИНЯТО владельцем (H.6.2.1) | там же |
| V-2/V-3/V-4/V-6 | sizing/цена/комиссии/краевые — ЗАКРЫТЫ PD-4/PD-6/PD-8/PD-2+PD-5+PD-15+PD-17 | RESOLVED через H.7.3.1 | `DOWNSTREAM_INTEGRATION.md` §7 (H.7.3.4) |
| N-9 | Virtual Execution Engine: виртуальные ордера, НЕ брокер | ПРЕДЛОЖЕНИЕ H.6.2, обязательное для H.7.5 | `DOWNSTREAM_ARCHITECTURE.md` §4.5 |
| N-12 | Execution Permission Boundary (только H.7.5 создаёт order-like; явный флаг; default — запрещено, EXECUTION_NOT_PERMITTED) | ПРЕДЛОЖЕНИЕ H.6.2, обязательное для H.7.5 | там же §5.2 |
| N-14/N-15 | ключи с stream_epoch; полная родословная | [ФАКТ конвенций] | `SAFETY_AND_STATE_MODEL.md` §2 |
| N-20/N-21/N-22/N-23 | закрытые словари; append-only; `<layer>_config_sha256`; детерминизм replay | [ФАКТ конвенций] | `DATA_CONTRACTS.md` §1 |
| S-1…S-5 | запрет повторной обработки/дублирования действий/устаревших сигналов; родословная; изоляция | ПРЕДЛОЖЕНИЕ H.6.2, обязательные | `SAFETY_AND_STATE_MODEL.md` §2 |
| DC-8 | VirtualOrder/VirtualFill — поля-минимум, ровно-один-раз fill, RESET-отмена | КОНТРАКТ (форма потребления — ТЗ стадии) | `DATA_CONTRACTS.md` §10 |
| DC-9 | AuditRecord; слой EXECUTION зарезервирован | КОНТРАКТ | там же §11 |

### 1.2. H.7.2.5 (RiskVerdict)

| ID | Тема | Статус | Источник |
|---|---|---|---|
| DC-6 | RiskVerdict: allowed/verdict_status/reason_code закрытые словари | УТВЕРЖДЕНО владельцем (H.7.2.4); реализовано H.7.2.5 | `risk_gate/verdict.py:147-190` |
| PERMITTED ≠ приказ | вердикт не создаёт позицию/ордер | [ФАКТ] | `verdict.py` docstring; ARCHITECTURE_H7_2 §1 |
| F-1 | строгое равенство context↔signal якорей | [ФАКТ] | `DATA_CONTRACTS_H7_2.md` §F-1 |
| Идемпотентность risk-слоя | повтор signal_sha256 с финальным вердиктом → RiskGateStateError | [ФАКТ] | `risk_gate/gate.py:294-310` |

### 1.3. H.7.3.1 (PD-1…PD-20 — RESOLVED)

| ID | Тема (критичное для H.7.5) | Источник |
|---|---|---|
| PD-2/PD-5/PD-18 | одна позиция/слот; EXIT закрывает всё; ENTRY@OPEN/EXIT@FLAT — диагностики | `H7_3_1_OWNER_DECISIONS.md` §0/§1 |
| PD-3/PD-4 | направление/количество — только явная owner-политика | там же |
| PD-6/PD-7/PD-8 | DIRECT + обязательный ExecutionPrice (OWNER_EXPLICIT); без округления; fees PER_TRANSITION_AMOUNT | там же; `EXECUTION_PRICE_PROVENANCE_CONTRACT.md` |
| PD-11/PD-13 | RESET_CLEARING без цены/комиссии; in-memory+replay, UNRECOVERED до recover() VPM | там же |
| PD-15/PD-17 | missing-data отказы без fallback; два реестра идемпотентности | там же |
| PD-19/PD-20 | собственные хеши слоёв; advance-only протокол, watermark'ы | там же; `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md` |

### 1.4. H.7.4 (OD-1…OD-16 + границы)

| ID | Тема (критичное для H.7.5) | Статус | Источник |
|---|---|---|---|
| OD-13=B | v1-сводки — только audit_summary | направление утверждено корректировкой PHASE 1.1 №2 | `OWNER_DECISION_MATRIX.md` (H7.4) §1 |
| OD-15 | ledger_operation_id — идемпотентность LEDGER-операций | PROPOSED (H7.4 PHASE 1.1) | там же |
| Граница EXECUTION | слой зарезервирован; v1 observe("EXECUTION")→AuditInputError; активация = расширение enabled_layers владельцем + per-kind таблица (order_sha256/fill_sha256) | [ФАКТ] | `DATA_CONTRACTS_H7_4.md` §7/§8; `DOWNSTREAM_INTEGRATION.md` §4; `AUDIT_RECORD_MODEL.md` §5 |
| Требование к журналу H.7.5 | per-record record_sha256 + digest()/digest_for() как условие приёмки источника | [ФАКТ — зафиксировано в H7.4] | `DOWNSTREAM_INTEGRATION.md` §4 п.2 |
| Открытый вопрос №8 (H7.4 §3) | требования per-record identity к журналу EXECUTION | ОТКРЫТ (для будущей фазы H7.4) | там же §3 |

## 2. Ратифицированные предложения H.7.5 (ED-1…ED-31 — OWNER-RATIFIED, PHASE 1.7)

**Статус (PHASE 1.7):** КАЖДАЯ строка таблицы ниже — РАТИФИЦИРОВАНО
владельцем (делегированное техническое решение от 2026-12-05);
исходные ID/формулировки/трассируемость сохранены; колонки
«Рекомендация/Последствия/Риск/Зависимости» сохранены как
историческую аргументацию ратифицированных решений, а НЕ как
открытое голосование (голосование по ратифицированным позициям не
проводится). Исторический заголовок «Предложения
H.7.5 (ED-1…ED-31 — PROPOSED)» и формулировки «принять/ратифицировать»
внутри строк читаются как история процесса предложения (PHASE 1–1.6).

| ID | Вопрос | Рекомендация | Последствия при принятии | Риск при отклонении | Зависимости |
|---|---|---|---|---|---|
| ED-1 | Компоновка `virtual_execution/` (model/dictionaries/journal/engine/errors) | как в ARCHITECTURE §3 | зеркальные прецеденты VPM/Ledger; тестируемость | минимальный | V-11 имя пакета [ФАКТ] |
| ED-2 | Значения side: ORDER_SIDE_VALUES={BUY, SELL} + детерминированный маппинг (ENTRY LONG→BUY; ENTRY SHORT→SELL; EXIT LONG→SELL; EXIT SHORT→BUY) | принять | конкретизация DC-8 «side (закрытый набор)» — значения ратифицируются впервые | альтернативные словари возможны до реализации; после — переименование = смена identity | DC-8; PD-3 |
| ED-3 | Автомат: PENDING→FILLED→APPLIED / PENDING→CANCELLED; без FILLED→CANCELLED; fill-level VOIDED для окон сбоев | принять (как предложено заданием §6.2) | fail-closed заморозка FILLED-ордеров в аномальных окнах (LIFECYCLE §1.3) | добавление FILLED→CANCELLED ослабляет семантику обязательства | §6.2 задания |
| ED-4 | Идемпотентность: content-dedup (тот же order_sha256 → no-op) + конфликт ключа (ExecutionStateError) | принять | зеркала OD-4/PD-17 [ФАКТ] | шум журнала при B-варианте | PD-17 |
| ED-5 | Кардинальность v1 + **≤1 outstanding-ордер на rid (ЛЮБОГО инструмента) — пере-формулировано PHASE 1.3 (было: «на (rid, instrument_id)»; watermark VPM без измерения инструмента [ФАКТ manager.py:432-433/1709-1719]; окно ED-27 потребляется любым следующим accepted-событием — E §1.4); решение при outstanding → order_not_created(OUTSTANDING_ORDER_EXISTS) | принять | сериализация филлов; предотвращение двойного apply; расхождение с DIRECT при отменённом филле — честно задокументировано (ARCHITECTURE §12) | второй outstanding-ордер ведёт к fail-closed блокировкам на fill-фазе; мульти-инструментальный FILL в одном rid — [БЛОКИРОВАНО] (ED-28) | PD-2/PD-5/PD-17; ED-28 |
| ED-6 | Элигибильность цены v1: ELIGIBLE_PRICE_EVENT_KINDS={BAR_CLOSED}; определение допустимого бара (P §2.2 п.1-5); не-accepted события — skip (не cancel) | принять | опора на [ФАКТ] словарь H.3; тики — вне v1 | альтернатива cancel-on-unaccepted — владелец | H.3 events; PD-6 |
| ED-7 | NEXT_BAR_OPEN — ТОЛЬКО происхождение ЗНАЧЕНИЯ цены: price == bar["open"] payload события T (окно ED-27); price_source_policy=LATER_EVENT. **PHASE 1.2:** price_time/time_policy ИСКЛЮЧЕНЫ из ED-7 (были ошибочно включены в PHASE 1 — конфликт с ED-24); поле price_time — ИСКЛЮЧИТЕЛЬНО ED-24/U-14 | принять происхождение цены (price_time — не здесь; см. ED-24) | согласовано с LATER_EVENT [ФАКТ контракт §3.4]; конфликтов с принятыми контрактами НЕ обнаружено | отклонение оставляет происхождение цены неоконченным (DC-8 поле цена по политике владельца [V-3]) | PD-6/PD-7; ED-24; ED-27 |
| ED-8 | Отказ цены допустимого бара → ORDER_CANCELLED (без fallback, без skip к следующему бару; in-bar retry — политика владельца) | принять | строго PD-15-направление; различие с DIRECT-retry задокументировано (P §4) | ретрай-семантика потребовала бы нового состояния ордера | PD-6/PD-15; §6.5 задания |
| ED-9 | Количество: ENTRY=policy.quantity_for(); EXIT=position_view().remaining_qty; quantity_basis={POLICY_FIXED_VALUE, POLICY_MAPPING, EXIT_REMAINING_POSITION}; запись-доказательство | принять | конкретизация DC-8 quantity_basis; VPM остаётся авторитетом (INV-9) | DC-8-поле остаётся неоконченным без ратификации | PD-4/PD-5 |
| ED-10 | Протокол двух журналов glue-исполняемый (fill_created → vpm.apply → fill_applied); append-before-state; верификация якорей | принять | glue-прецеденты PD-20/C-1…C-10 [ФАКТ]; VPM не меняется | H.7.5-драйвер apply связал бы слои сильнее (отклонено в архитектуре) | PD-20; N-12 |
| ED-11 | Recovery: UNRECOVERED→recover(свой EJ)→RECOVERY_ACK; кросс-журнальный гейт EXG-1…EXG-6; K1-правило по умолчанию fail-closed | принять | PD-13-зеркало; «никаких притворных восстановлений» | альтернатива auto-void — владелец | PD-13; §6.8 задания |
| ED-12 | RESET-порядок: отмены ДО vpm.on_reset; RESET_CANCELLED; fill_voided для K-окон; verify после | принять | DC-8 RESET-правило [ФАКТ]; инвариант INV-10 | нарушение порядка = применение старо-эпохального филла (запрещено §6.9 задания) | DC-8; PD-11 |
| ED-13 | ExecutionJournal: композиция-зеркало PositionJournal; 11 kind'ов (≥6 обязательных §6.7); API JournalDigestSource+verify_* | принять | выполняет [ФАКТ]-требование H7.4 DOWNSTREAM §4 п.2 заранее | иначе источник не будет принят будущей фазой H7.4 | OD-8(H7.4 §3 №8) |
| ED-14 | H.7.5 не пишет в H.7.4; активация EXECUTION — отдельная будущая фаза H7.4 (enabled_layers + per-kind таблица order/fill-якорей) | принять | ядро Ledger не меняется [ФАКТ] | досрочная активация = изменение принятых контрактов H7.4 (запрещено) | DC-9; OD-§3 №8 |
| ED-15 | FILL-конвейер (E §3): fill-фаза до advance; PD-20 не расшатывается; RiskContext post-fill | принять | INV-4; F-1 сохранён | нарушение = PREFIX_NOT_CONFIRMED [ФАКТ] | PD-20 |
| ED-16 | H5 singleton-run — ТОЛЬКО как гипотеза с TOBL-H5-1…6; обязательное использование публичного merge; api-RESET на границах батчей | принять как условие реализации | честная фиксация гипотезы (§6.6 задания) | старт без TOBL = недоказанная семантика | §5.7 E-документа |
| ED-17 | Приостановка H.6: филлы уже созданных ордеров ПРОДОЛЖАЮТ; новых ордеров нет (структурно) | рекомендация (требует ратификации) | DC-3 не нарушается (действия по ордеру ≠ по решению) | альтернатива freeze → отложенная массовая отмена после RESET | DC-3; P-24 |
| ED-18 | Наблюдаемость отказа: glue направляет КАЖДЫЙ allowed-вердикт в движок; execution_enabled=False → order_not_created(EXECUTION_NOT_PERMITTED) audit-only | принять | N-12 fail-closed наблюдаем (§6.1 задания) | замалчивание glue = невидимый отказ | N-12 |
| ED-19 | Импорт-белый список: из `virtual_position/` — ТОЛЬКО контрактные объекты/функции: `ExecutionPrice`, `MarketDataView`, `PositionOperationPolicy`, `validate_execution_price_causality`, `execution_price_sha256_of`, `PositionView`, `PortfolioView` (read-only типы view — ровно типы, НЕ manager), `PositionTransition` (PHASE 1.7-расширение: тип перехода DC-7 — метод `confirm_fill_applied` принимает этот тип — BOUNDARIES §3; EVENT_ORDERING §3.3 верифицирует его якоря; публичный факт: `virtual_position/model.py:362-363`, экспорт `virtual_position/__init__.py:130/151`); НЕ manager: класс VirtualPositionManager и модуль virtual_position.manager ЗАПРЕЩЕНЫ. **(PHASE 1.8 — §3 ТЗ PHASE 1.8): строка СИНХРОНИЗИРОВАНА ДОСЛОВНО с актуальным whitelist BOUNDARIES_AND_DEPENDENCIES.md §1.2** (до этой синхронизации строка содержала старый список из шести позиций без PositionView/PortfolioView/PositionTransition); будущий AST-гейт сверяет импорты РОВНО с этим списком | принять (ратифицировано PHASE 1.7; PHASE 1.8 — синхронизация строки матрицы с BOUNDARIES §1.2; содержание НЕ меняется) | type-следование принятому шву (BOUNDARIES §1.2); confirm_fill_applied типобезопасен | дубль-тип цены = рассинхрон контрактов; импорт manager = нарушение N-11-направления | N-11; BOUNDARIES §1.2/§2.1/§3; ED-21 |
| ED-20 | Pre-flight полный (LIFECYCLE §6) ДО fill_created; VPM-отказ после pre-flight = протокольное нарушение → fail-closed | принять | машина ордера сохраняется без FILLED→CANCELLED | «оптимистичный» филл потребовал бы нового перехода | PD-17; §6.2 задания |
| ED-21 (PHASE 1.1, CORRECTION A) | **PositionView handoff**: доверенный PositionStateSource (read-only протокол поверх публичных API VPM: position_view/portfolio_freshness/is_applied/transition_for/watermark-геттеры/policy_config_sha256) + иммутабельный PositionSnapshot; staleness-правило (снимок валиден только в своём шаге; сверка живых watermark'ов); элигибильность ENTRY/EXIT по снимку; привязка политики через policy.position_config_sha256 == vpm.config_sha256; новые причины POSITION_VIEW_UNAVAILABLE/STALE/AMBIGUOUS/INVALID в EXECUTION_REASON_CODES | принять (см. ARCH §4.7) | позиционные данные движка получают ЕДИНСТВЕННЫЙ контрактный канал; приватный доступ VPM структурно исключён | без канала движок не может выполнять §6.4 задания (направление/количество/элигибильность); появление «второго канала» нарушило бы S-12 | ARCH §4.7; BOUNDARIES §1.2/§2.1/§3; model.py:594-660; views.py:91-102 [ФАКТ] |
| ED-22 (PHASE 1.1, CORRECTION B) | **Recovery input-resolution**: Option A — EJ хранит recovery_inputs (SignalRecord/RiskVerdict/ExecutionPrice as_dict) в fill_created — ЕДИНСТВЕННЫЙ основной механизм; Option B — доверенный upstream-резолвер (SignalJournal/RiskJournal payload'ы) ТОЛЬКО верификация; отказ/несовпадение → EXECUTION_BLOCKED | строго определённый гибрид: A основной, B опциональная верификация | K1-завершение reconstructible; самодостаточность собственного журнала (AL-2-прецедент); детерминированный replay | только Option B — противоречит AL-2 и создаёт зависимость от чужих in-memory журналов; только hash'и — недостаточно (guard 1 apply — isinstance) | R §8; manager.py:578-588; interpreter.py:256-259; gate.py:447 [ФАКТ] |
| ED-23 (PHASE 1.1, CORRECTION D) | **BarEvidence handoff**: иммутабельный frozen Mapping (event_id/event_type/instrument_id/execution_run_id/stream_epoch/sequence_number/event_time/source/state_version_after/bar {open,high,low,close,volume}), строится glue из исходного RuntimeEvent + DispatchOutcome; provider-верификация структуры/элигибильности; цена РОВНО bar[\"open\"]; signature price_for(*, order, bar_evidence) заменяет bar_anchor | принять (см. P §1.4) | NEXT_BAR_OPEN получает фактический OHLC; H7.5-ядро не импортирует H3; голый anchor → отказ | bar_anchor не содержит OHLC — NEXT_BAR_OPEN нереализуем без фабрикации (запрещено) | P §1.4; events.py:75-92/102-131; dispatcher.py:64-75 [ФАКТ] |
| ED-24 (PHASE 1.1) | **Price-time semantics**: содержательный смысл price_time (момент доступности данных vs intra-bar open vs иное) НЕ устанавливается пакетом; обе альтернативы (EVENT_TIME_PROVIDED с price_time=T.event_time; EVENT_TIME_ABSENT_DECLARED с None) структурно поддержаны принятым контрактом, но НЕ ратифицированы; six-notions таблица — P §7.1; смена варианта = другая price_policy_version | выбрать вариант + зафиксировать семантику метки в price_policy_version ДО ТЗ (заменяет U-3) | provenance-форма цены фиксируется; identity детерминирована в обоих вариантах | молчаливая ратификация приписала бы event_time смысл, отсутствующий в принятых контрактах | P §7; контракт §2.1 п.4/§2.2 п.4 [ФАКТ]; events.py:92/110-113 [ФАКТ] |
| ED-25 (PHASE 1.1, CORRECTION C; уточнён PHASE 1.3) | **RESET и окно K2 — РОВНО три исхода; PHASE 1.3: шести-состояное СОВМЕСТНОЕ доказательство (реестры И PJ — R §6.2): окно append-before-state VPM ([ФАКТ manager.py:995-1008/1058-1068 — _journal_transition ПРЕДШЕСТВУЕТ мутациям state_registry/transition_map]) означает, что is_applied()==False/transition_for()==None НИ ДО, НИ ПОСЛЕ VPM-reset НЕ доказывают неприменение (прежнее правило «реестры авторитетны до reset» СНЯТО); Outcome 1 — verify всех якорей перехода (в реестрах ИЛИ ТОЛЬКО в PJ) → fill_applied; Outcome 2 — E1 (реестры пусты И перехода в PJ нет) → VOIDED с доказательствами; Outcome 3 — E4/E6 (вкл. окно RESET-пути M6a) → EXECUTION_BLOCKED; fill_voided НИКОГДА не пишется поверх существующего/неоднозначного перехода; late-ack ветки §7.1/§7.2; INV-15 пере-формулирован | принять (INV-15 в редакции PHASE 1.3) | fill не может быть помечен VOIDED из-за отсутствия ack ИЛИ пустых реестров; RESET-порядок DC-8/PD-11 сохранён без изменений | PHASE 1.2-правило «реестры авторитетны до reset» содержало риск ложного VOIDED реально применённого филла (окно M3a2) | R §6-§7; manager.py:995-1008/1058-1068/166-176/1675-1695 [ФАКТ]; ARCH §12.5 сц.8/10/17 |
| ED-26 (PHASE 1.1) | **H5 singleton-run — жёсткий гейт**: статус гипотезы сохранён; TOBL расширен (TOBL-H5-7 частичная доставка батча; TOBL-H5-8 детерминированный replay; PHASE 1.2: TOBL-H5-9 — эквивалентность политики окна ED-27 в run(batch)-post-pass и interleaved); провал любого TOBL-H5-1…9 → [БЛОКИРОВАНО]; изменение принятого поведения H5 как «автоматическое решение» запрещено | принять как условие реализации | доказательная база полного перечня гарантий H5 | недоказанная семантика singleton-run | E §5.7-§5.8; event_loop.py [ФАКТ]; §9 задания PHASE 1.1; §3.5 задания PHASE 1.2 |
| ED-27 (PHASE 1.2, CORRECTION A) | **Окно исполнения (event ordering)**: событие исполнения T — РОВНО следующее accepted-событие после S (окно = один accepted-слот; **PHASE 1.3: скоуп окна — rid**: watermark VPM без измерения инструмента [ФАКТ manager.py:432-433/1709-1719] ⇒ ≤1 outstanding-ордер на rid — ED-5; один BAR_CLOSED несёт РОВНО один instrument_id [ФАКТ events.py:197-199] и квалифицирует НЕ БОЛЕЕ ОДНОГО ордера — E §1.4); не-квалифицирующее следующее accepted-событие (не-бар / чужой инструмент / чужая эпоха) отменяет ордер ДО advance — ТОЛЬКО при ОТКРЫТОМ окне (PHASE 1.3, INV-20: УЖЕ ЗАКРЫТОЕ окно — confirmed != S-якоря у PENDING-ордера (нарушение INV-17b) — НЕ отменяется и НЕ заполняется: fail-closed execution_blocked + execution_protocol_violation, владелец — E §3.1 шаг 2.0-б/§8) (новая причина EXECUTION_WINDOW_EXPIRED в CANCELLATION_REASONS); fill-before-advance/cancel-before-advance; инварианты INV-17a/17b/19/20; не-accepted исходы и DeliveryFailureNotice окно не потребляют; ОЖИДАНИЕ произвольно позднего BAR_CLOSED (отложенное исполнение через промежуточные accepted-события) — [БЛОКИРОВАНО] для H7.5 v1 (несовместимо с guard 3 [ФАКТ manager.py:645-679] + PD-20 [ФАКТ]; варианты C-1…C-4 отвергнуты — E §1.3) | принять (единственная политика, совместимая с immutable VPM API без deferred-fill в VPM) | детерминированный порядок без очередей/буферов; PENDING не переживает ни одного подтверждённого accepted-события; честное следствие: в тик+бар потоке ордер отменяется на первом промежуточном тике (бар-ориентированный поток экземпляра — операционный выбор владельца) | без окна fill-конвейер PHASE 1.1 структурно несостоятелен: промежуточные accepted-события сдвигают watermark и apply(S) отвергается guard 3 (PREFIX_NOT_CONFIRMED; protocol_violation) | E §1.2-§1.3/§3.1/§3.1.1; P §2.2; L §1.1/§4; ARCH §7/§12.4; manager.py:645-679; EVENT_ORDERING_AND_FRESHNESS_PROTOCOL §3 [ФАКТ] |
| ED-28 (PHASE 1.3, CORRECTION A) | **Композиционный/изоляционный контракт мульти-инструментальности**: H7.5 v1 FILL-режим — ОДИН инструмент на runtime_instance_id (Outcome A; портфель = несколько rid, каждый со своим watermark'ом и окном; композиция на уровне выше — БЕЗ изменения VPM); мульти-инструментальный FILL В РАМКАХ ОДНОГО rid — [БЛОКИРОВАНО] (Outcome B: потребовал бы пер-инструментных watermark'ов — изобретение новой способности VPM запрещено, ИЛИ ослабления guard 3 [ФАКТ manager.py:661-679], ИЛИ очереди, молча ждущей через сдвиги watermark — запрещено заданием PHASE 1.2 §3.3; доказательство невозможности — E §1.4); отдельного Outcome C (дизайн, совместимый с публичными API без пер-инструментных watermark'ов) НЕ существует — любой такой дизайн эквивалентен A (композиция менеджеров/rid'ов); мульти-слотовость VPM (слоты ≠ watermark'ы [ФАКТ manager.py:319-326/1745-1749]) НЕ является мульти-инструментальной поддержкой | ратифицировать ED-28 для v1 (НЕ выбирается молча; до ратификации все формулировки пакета читаются в скоупе «один инструмент на rid» как [ПРЕДЛОЖЕНИЕ]) | мульти-инструментальные портфели через композицию rid; изоляция S-5 сохранена per-rid; watermarks/окна per-rid | отклонение оставляет мульти-инструментальную поддержку неопределённой (FILL в одном rid остаётся [БЛОКИРОВАНО]); молчаливое присвоение скоупа | E §1.4/§6.2; L §5 п.6/Slot-примечание; ARCH §7/§12.5 сц.2-5; INV-19; manager.py:432-433/1709-1719/319-326/1745-1749; events.py:197-199; dispatcher.py:9-19; bar_source.py:37-38 [ФАКТ] |
| **K2a-реконструкция ДО ack (PHASE 1.4)**: состояние E2 (переход в PJ, реестры пусты — окно append-before-state VPM [ФАКТ manager.py:995-1008/1058-1068]) — matching PJ-переход доказывает ТОЛЬКО журналирование, НЕ завершение операционных мутаций; РОВНО семи-шаговая последовательность (R §6.7; шаг 2 — точный API PHASE 1.5): детекция E2 → verify_continuity() ВСЕГО PositionJournal (без аргументов) + verify_record(record) найденных записей + identity-якоря PJ-перехода (EVENT_ORDERING §3.3) → публичный `vpm.recover()` (РОВНО ОДИН ГЛОБАЛЬНЫЙ проход на recovery-сессию; glue-шаг; кардинальность/повторы/прерывание — R §3.3) → verify recovery_status == RECOVERED → verify is_applied()/transition_for() экспонируют переход (identity-равенство PJ-записи) → verify всех якорей/watermark'ов → ТОЛЬКО ТОГДА fill_applied; любой отказ → Outcome 3 (без fill_applied/fill_voided/повторного apply/приватной мутации/автоповтора); инвариант INV-21; номенклатура INV-22 (ExecutionEngine.recover() vs VirtualPositionManager.recover() — не смешиваются); [ФАКТ] гарантия реконструкции: recover() VPM детерминированно воспроизводит операционное состояние (state_registry/transition_map/slots; оба watermark'а; fail-closed на дефект журнала) [ФАКТ manager.py:1315-1373/1540-1669] — K2a НЕ [БЛОКИРОВАНО] | принять (до ратификации НИ ОДНОГО ack в E2 — INV-21 действует как норма проекта с Outcome 3-фоллбэком) | ack в E2 операционно полон: is_applied/transition_for согласованы с APPLIED-ордером; EXG-4 проходит; guard-4-дедуп работает; двойной apply исключён | без реконструкции ack оставил бы APPLIED-ордер при пустых реестрах (пред-чек противоречит ack; watermark-расхождение; риск двойного apply) | R §3.3/§6.2/§6.7/§9 п.15; manager.py:1315-1373/1540-1669/995-1008 [ФАКТ]; ARCH §12.5 сц.8/10/18-24; INV-21/22; E §3.3 |
| ED-29 (PHASE 1.3, CORRECTION C; дополнен PHASE 1.4) | **Окно append-before-state RESET-пути VPM (M6a; состояние E4 R §6.2): append reset-наблюдения/RESET_CLEARING [ФАКТ manager.py:1263-1284] ПРЕДШЕСТВУЕТ мутациям _apply_reset_state [ФАКТ manager.py:1286-1309]; сбой внутри окна = «reset-записи в PJ при незавершённом reset-состоянии» — согласованность непоказуема публично; ПО УМОЛЧАНИЮ Outcome 3 EXECUTION_BLOCKED (никакой гарантии завершаемости VPM не изобретается; повторная доставка notice в этом окне создала бы ВТОРУЮ полную reset-последовательность журнала с дублирующим synthetic decision-ключом — replay-совместимость на принятом базлайне НЕ доказана); ОПЦИОНАЛЬНЫЙ детерминированный re-delivery-путь — ТОЛЬКО после ратификации владельцем с доказательственным обязательством TOBL-R1 (проверка replay-совместимости двойной reset-последовательности на публичных API) | Outcome 3 по умолчанию; re-delivery — отдельное решение владельца (не выбирается молча) | честная фиксация окна без изобретения гарантий VPM; VPM не модифицируется; доказательства сохраняются | «догоняющее» применение reset-состояния glue было бы мутацией VPM мимо публичных API (запрещено); молчаливый re-delivery | R §2.1 M6a/§6.2 E4/§7.4/§7.5/§9 п.14; ARCH §10/§12.5 сц.11; manager.py:1263-1309 [ФАКТ]; **PHASE 1.4 (дополнен):** ВТОРАЯ опциональная альтернатива — reconstruction публичным `vpm.recover()` (TOBL-R1(b); R §7.5): [ФАКТ] _replay_reset_observation + replay RESET_CLEARING детерминированно воспроизводят _apply_reset_state БЕЗ новых reset-записей (возражение «вторая reset-последовательность» к re-delivery к реконструкции НЕ применимо [ФАКТ manager.py:1522-1538/1590-1591/1360-1373]); до ратификации действует Outcome 3; ни одна альтернатива не активируется молча **PHASE 1.6 (уточнение):** (i) умолчание Outcome 3 для E4 — ЕДИНСТВЕННОЕ действующее поведение до ратификации; (ii) ПРЕДЛОЖЕННАЯ альтернатива (vpm.recover()-реконструкция; re-delivery) требует ЯВНОЙ ратификации владельцем + TOBL-R1-доказательств — НЕ одобрена по умолчанию (not approved by implication); (iii) альтернатива НЕ активируется E2-запущенным глобальным проходом смешанной recovery-сессии: технический replay reset-записей E4-экземпляра глобальным проходом НЕ является ратификацией ED-29 и НЕ разрешает E4 (R §3.3.1 шаги 6-7/10); (iv) НИ ОДИН E4-ордер не получает fill_applied/fill_voided/завершённый RESET-исход на основании recovery_status == RECOVERED; (v) никакой автоматической реконструкции RESET, автоматической повторной доставки ResetNotice, автоматических VOIDED/fill_applied/завершений RESET при неоднозначности |
| ED-31 (PHASE 1.5) | **Recovery API precision and session boundaries**: (A) точная семантика PositionJournal verify-функций [ФАКТ journal.py:161-195, пере-верифицировано на `102c9c39…`]: `verify_continuity()` — БЕЗ аргументов, непрерывность record_index ВСЕГО журнала (проверка непрерывности произвольной выборки НЕ поддерживается); `verify_record(record)` — record_sha256 ОДНОЙ записи; нормативная последовательность PJ-инспекции K2a (R §6.7 шаг 2): публичная выборка `all_records()`/`journal_for(rid)` → `verify_continuity()` всего PJ → `verify_record(record)` найденных записей → количество кандидатов + полная identity-связка с FILLED-ордером → любое расхождение → Outcome 3; семь шагов K2a §6.7 СОХРАНЕНЫ; (B) формальное определение recovery-сессии (R §3.3.1): один контролируемый цикл восстановления от остановки новой доставки событий до завершения классификации ВСЕХ незавершённых FILLED-без-ack операций и EXG-гейта либо fail-closed EXECUTION_BLOCKED; РОВНО девять нормативных шагов; ЗАПРЕЩЕНЫ per-ордерный VPM-recovery, «профилактический» проход без E2/E4, автоматический повтор после неудачного прохода, новая сессия до завершения/фолл-клоза предыдущей; повторный глобальный проход — ТОЛЬКО по НОВЫМ доказательствам после ЗАВЕРШЁННОЙ сессии либо по явному решению владельца (**PHASE 1.6 (дополнение B): порядок расширен до РОВНО ДВЕНАДЦАТИ шагов — раздельная идентификация E2 и E4; проход ТОЛЬКО при ≥1 E2; при ОТСУТСТВИИ E2 проход НЕ выполняется ни при каких E4 (ED-29); E4 остаётся EXECUTION_BLOCKED НЕЗАВИСИМО от E2-запущенного технического replay reset-записей; RECOVERED — статус VPM, НЕ доказательство согласованности КАЖДОГО runtime_instance_id [ФАКТ manager.py:274-279]; триггер прохода — РОВНО детекция E2, НЕ «E2/E4»); (C) E1 при неудачном VPM-recovery (R §6.4 п.г): разрешена ТОЛЬКО при полном независимом доказательстве отсутствия перехода (is_applied==False; transition_for==None; PJ-инспекция не находит перехода; verify_continuity() всего PJ успешен; все verify_record() успешны; нет неоднозначных/противоречивых записей); дефект PJ, блокирующий проверки, → E6 → Outcome 3; неудача VPM-recovery НИКОГДА не доказательство применения/неприменения | принять (в составе/после ратификации ED-30; INV-21/INV-22 сохраняются без ослабления) | формулировки протокола точно соответствуют реальному публичному API; границы сессии однозначны; повторные completion-записи не транслируются в per-order подтверждения | отклонение оставляет API-формулировки неточными и границы сессии неоднозначными; INV-21/INV-22 остаются нормой проекта с Outcome 3-фоллбэком | R §3.3/§3.3.1/§6.4 п.г/§6.7 шаг 2/§9 п.15; journal.py:125-195 [ФАКТ]; ARCH §8.3/§9/§12.6 (сц.29-39)/§13 INV-21/22/§15; BOUNDARIES §2.1; L §2.2; E §3.3/E-T27 |

## 3. Неразрешённые и блокирующие позиции (UNRESOLVED / BLOCKED)

| # | Позиция | Статус | Кто решает / когда |
|---|---|---|---|
| U-1 | Ратификация ED-1…ED-31 (РОВНО этот список — prerequisite ТЗ реализации H.7.5; PHASE 1.4: расширен с ED-1…ED-29 на ED-30; ED-29 дополнен; PHASE 1.5: расширен на ED-31) | **RESOLVED (PHASE 1.7)** — ED-1…ED-31 ратифицированы делегированным техническим решением владельца от 2026-12-05 (§0 PHASE 1.7-блок; §2 OWNER-RATIFIED) | — (закрыто ратификацией; PHASE 1.11 актуализация последовательности перехода к реализации: 1) успешный финальный архитектурный аудит PHASE 1.10; 2) фактическое прохождение GATE-2 PRE; 3) отдельное ТЗ на реализацию) |
| U-2 | TOBL-H5-1…9 (эквивалентность singleton-run, вкл. PHASE 1.1 частичная доставка/replay и PHASE 1.2 окно ED-27) — гипотеза НЕ доказана | **UNRESOLVED — гейт остаётся ОТКРЫТЫМ (PHASE 1.7; уточнено PHASE 1.8):** TOBL-H5-1…9 фактически НЕ выполнялись; гейт пере-собран без круговой зависимости — Pre-implementation proof (E §5.7.1; НЕ требует H7.5-движка/журнала; ROADMAP GATE-2 PRE) + Post-implementation integration proof (E §5.7.2; фактический EJ/PJ; ROADMAP GATE-9 POST — НЕ prerequisite старта реализации); **U-2 остаётся открытым ДО фактического выполнения Pre-implementation proof**; ни один TOBL не помечается PASSED без реального выполнения тестов | доказывается интеграционными тестами группы E-T11/E-T22/E-T23 (pre-часть) до старта FILL/integration-групп; post-часть (TOBL-PI-1…4) — после реализации, перед интеграционной приёмкой |
| U-3 | price_time-вариант (ED-7) | ЗАМЕНЁН U-14 (PHASE 1.1: расширенная постановка — семантика метки + вариант; ED-24) | см. U-14 |
| U-4 | skip-vs-cancel для не-accepted допустимого бара (ED-6 альтернатива) | **RESOLVED (PHASE 1.7)** — skip-политика подтверждена: не-accepted события пропускаются, не потребляют окно и не отменяют ордер; неиспользуемая причина отмены ELIGIBLE_BAR_NOT_PROCESSED УДАЛЕНА из CANCELLATION_REASONS (L §4; ARCH §8.2) | — |
| U-5 | in-bar provider retry (ED-8) | **RESOLVED (PHASE 1.7)** — НОЛЬ повторных вызовов provider: РОВНО ОДИН вызов на допустимое событие; явный отказ → отмена ордера без fallback; неожиданное исключение → execution_evaluation_error + fail-closed; автоматического retry нет (P §1.3; ED-8 ратифицирован) | — |
| U-6 | Политика приостановки ED-17 | **RESOLVED (PHASE 1.7)** — ED-17 ратифицирован: приостановка H6 запрещает новые решения и новые ордера, но уже созданные ордера продолжают действовать; VPM advance по принятым событиям продолжается; приостановка H6 ≠ неактивный lifecycle H3 (E §7) | — |
| U-7 | Источник и форма конфигурации прогона (где живёт execution_enabled в run-config владельца) | **RESOLVED (PHASE 1.7)** — execution_enabled — ОБЯЗАТЕЛЬНОЕ поле immutable ExecutionConfig, передаваемой composition root; умолчание False; НИКАКИХ environment variables, Telegram toggles или скрытого runtime-разрешения; смена config identity при непустом EJ ЗАПРЕЩЕНА (ARCH §2; ED-18 ратифицирован) | — |
| U-8 | Активация слоя EXECUTION H7.4 (перечень EXECUTION-якорей per-kind таблицы) | **RESOLVED — DEFERRED (PHASE 1.7)** — H7.4 EXECUTION activation — отдельная будущая фаза ПОСЛЕ приёмки H.7.5 (ED-14 ратифицирован; наследованный открытый вопрос №8 H7.4 §3 остаётся для той будущей фазы) | владелец после приёмки H.7.5 |
| U-9 | Мульти-слотовость (слот-селектор view) | **RESOLVED — DEFERRED (PHASE 1.7)** — multi-slot selector НЕ входит в v1 (ратифицировано как отложенное); >1 открытых слотов на rid → fail-closed POSITION_VIEW_AMBIGUOUS/EXECUTION_BLOCKED — движок НЕ выбирает произвольный слот (ED-28; ARCH §4.7.7; L §5 Slot-примечание) | — (вне v1) |
| U-10 | Экспирация/тайм-аут pending-ордеров (нет wall-clock домена) | **RESOLVED — DEFERRED (PHASE 1.7)** — wall-clock expiry/тайм-ауты pending-ордеров вне v1 (ратифицировано как отложенное); никаких системных часов в ядре (N-20; PD-14-зеркало) | — (вне v1) |
| U-11 (PHASE 1.1) | Ратификация ED-21 (PositionView handoff + freshness + новые причины POSITION_VIEW_* в закрытом словаре) — [OWNER DECISION REQUIRED] | **RESOLVED (PHASE 1.7)** — ED-21 ратифицирован; причины POSITION_VIEW_* ратифицированы в составе ED-21 (ARCH §4.7.7) | — |
| U-12 (PHASE 1.1) | Ратификация ED-22 (recovery input-resolution: Option A основной + Option B верификация) — [OWNER DECISION REQUIRED] | **RESOLVED (PHASE 1.7)** — ED-22 ратифицирован | — |
| U-13 (PHASE 1.1) | Ратификация ED-23 (BarEvidence handoff; смена signature price_for) — [OWNER DECISION REQUIRED] | **RESOLVED (PHASE 1.7)** — ED-23 ратифицирован | — |
| U-14 (PHASE 1.1) | Price-time semantics (ED-24): выбор EVENT_TIME_PROVIDED vs EVENT_TIME_ABSENT_DECLARED И содержательная семантика метки (момент доступности / intra-bar open / иное) — [OWNER DECISION REQUIRED]; ни один вариант не активируется до решения; **PHASE 1.2:** ED-7 скоуплен, price_time более не дублируется в ED-7; явное последствие нератификации — P §7.3 (fill-фаза нереализуема) | **RESOLVED (PHASE 1.7)** — ратифицирован вариант EVENT_TIME_ABSENT_DECLARED: price_time = None; time_policy = EVENT_TIME_ABSENT_DECLARED; RuntimeEvent.event_time остаётся исходной меткой события (НЕ время открытия/закрытия бара/исполнения); конструирование отсутствующих меток ЗАПРЕЩЕНО; price_time/time_policy — в identity; price_policy_version фиксирует выбор (P §7); прежнее последствие нератификации (fill-фаза нереализуема) СНЯТО | — |
| U-15 (PHASE 1.1) | Ратификация ED-25 (RESET/K2 три исхода + late-ack ветки + INV-15) — [OWNER DECISION REQUIRED]; PHASE 1.2: R §5.3 пере-формулирован в согласии с ED-25 (безусловное «FILLED old-epoch → VOIDED» снято; раздельные состояния; INV-18) | **RESOLVED (PHASE 1.7)** — ED-25 ратифицирован | — |
| U-16 (PHASE 1.1) | Ратификация ED-26 (TOBL-расширение жёсткого гейта; PHASE 1.2: TOBL-H5-9) | **RESOLVED (PHASE 1.7)** — ED-26 ратифицирован; сами доказательства остаются в периметре U-2 (фактическое выполнение тестов) | — |
| U-17 (PHASE 1.2) | Ратификация ED-27 (окно исполнения; новая причина EXECUTION_WINDOW_EXPIRED в закрытом словаре CANCELLATION_REASONS — N-20-расширение; инварианты INV-17a/17b; объявление [БЛОКИРОВАНО] отложенного исполнения) — [OWNER DECISION REQUIRED] | **RESOLVED (PHASE 1.7)** — ED-27 ратифицирован: исполнение только на следующем accepted-событии; не-квалифицирующее следующее accepted-событие → cancel-before-advance при открытом окне; уже закрытое окно — EXECUTION_BLOCKED, не ретроспективная отмена | — |
| B-1 | Изменение принятых пакетов/контрактов под нужды H.7.5 | BLOCKED постоянно (§4 задания PHASE 1) | не запрашивается; все потребности закрыты glue/composition |
| B-2 (PHASE 1.1) | Провал любого TOBL-H5-1…9 (singleton-run не эквивалентен run(batch); PHASE 1.2: +TOBL-H5-9 окно) | [BLOCKED] — эскалация владельцу; интеграция возвращается на run(batch)-базлайн; изменение H5 как «автоматическое решение» запрещено | владелец, при провале гейта |
| U-18 (PHASE 1.3) | Ратификация ED-28 (композиционный/изоляционный контракт «один инструмент на runtime_instance_id» — Outcome A; мульти-инструментальный FILL в одном rid [БЛОКИРОВАНО] — Outcome B; Outcome C не существует) — [OWNER DECISION REQUIRED]; НЕ выбирается молча | **RESOLVED (PHASE 1.7)** — ED-28 ратифицирован: один instrument_id на rid; мульти-инструментальный FILL внутри одного rid ЗАПРЕЩЁН; multi-slot selector НЕ входит в v1; >1 открытых слотов → fail-closed POSITION_VIEW_AMBIGUOUS (U-9 DEFERRED) | — |
| U-19 (PHASE 1.3; дополнен PHASE 1.4; уточнён PHASE 1.6) | Ратификация ED-29 (окно append-before-state RESET-пути VPM: Outcome 3 по умолчанию; ДВЕ опциональные альтернативы: (i) re-delivery + TOBL-R1(a); (ii) reconstruction публичным vpm.recover() + TOBL-R1(b) — PHASE 1.4) — [OWNER DECISION REQUIRED] | **RESOLVED (PHASE 1.7)** — ED-29 ратифицирован в редакции умолчания: для E4 в v1 действует РОВНО Outcome 3 EXECUTION_BLOCKED; НИ re-delivery ResetNotice (TOBL-R1(a)), НИ реконструкция RESET через VPM recover (TOBL-R1(b)) НЕ разрешены — ОБЕ альтернативы [ОТЛОЖЕНО/DEFERRED] за пределы v1; E2-запущенный глобальный replay E4 НЕ разрешает (R §6.2 E4/§7.4/§7.5/§4.1; ARCH §12.7 сц.50 — DEFERRED) | — |
| U-20 (PHASE 1.4; уточнён PHASE 1.5) | Ратификация ED-30 (K2a-реконструкция ДО ack: РОВНО семи-шаговая последовательность R §6.7 — шаг 2 уточнён PHASE 1.5 точным API: verify_continuity() всего PJ без аргументов + verify_record(record) найденных записей; РОВНО ОДИН глобальный VPM-проход на recovery-сессию — R §3.3/§3.3.1; инварианты INV-21/INV-22; повторные проходы — только по новым доказательствам/решению владельца; прерванный проход → E6 → Outcome 3) — [OWNER DECISION REQUIRED] | **RESOLVED (PHASE 1.7)** — ED-30 ратифицирован: K2a — РОВНО семь шагов до fill_applied, включая обязательную публичную VPM-реконструкцию при E2 и последующую полную перепроверку; PHASE 1.7 уточнение кардинальности: МАКСИМУМ ОДИН проход на сессию (РОВНО ОДИН при ≥1 E2; НОЛЬ при отсутствии E2) | — |
| U-21 (PHASE 1.5; дополнен PHASE 1.6) | Ратификация ED-31 (Recovery API precision and session boundaries: (A) точная семантика verify_continuity()/verify_record(record) [ФАКТ journal.py:161-195]; нормативная последовательность PJ-инспекции R §6.7 шаг 2; семь шагов K2a сохранены; (B) формальное определение recovery-сессии R §3.3.1 — девять шагов/запреты/повтор только после завершённой сессии или по решению владельца; PHASE 1.6: порядок расширен до РОВНО ДВЕНАДЦАТИ шагов — раздельная авторизация E2/E4 (см. §3.6); (C) E1 при неудачном VPM-recovery — только при полном независимом PJ-доказательстве, дефект PJ → E6 → Outcome 3) — [OWNER DECISION REQUIRED] | **RESOLVED (PHASE 1.7)** — ED-31 ратифицирован: точный API PositionJournal и формальный протокол recovery-сессии Phase 1.6; PHASE 1.7: кардинальность сессии уточнена — МАКСИМУМ ОДИН глобальный VPM-проход; РОВНО ОДИН при ≥1 E2; НОЛЬ при отсутствии E2 независимо от E4 (R §3.3 п.1/§3.3.1); EXG дополнен per-rid результатами (R §4.1) | — |

**Явное отсутствие выдуманных ратификаций (историческая формулировка PHASE 1–1.6; PHASE 1.7: superseded —** ратификации ED-1…ED-31 в §0-блоке PHASE 1.7 выполнены владельцем по делегированному техническому решению от 2026-12-05 и отражены в статусах выше; исторические блоки PHASE 1.1–1.6 сохранены как история процесса без изменений**).**
Ссылки на [ФАКТ] — только на фактически принятые
документы базлайна (дерево принятых файлов идентично
`b111f384…`/`9045939…`/`44c1bf7…`/`d4c3f05…`/`31b9932…`/`102c9c39…`/
`d7056498…`/`9d7bcaf…`; diff `d7056498…` → `9d7bcaf…` = только 8 файлов
пакета PHASE 1.6).

### 3.7. Сводка позиций PHASE 1.7 (§6-§10 задания PHASE 1.7 — решения/блокеры)

| Позиция PHASE 1.7 | Решение владельца | ED/U | Статус |
|---|---|---|---|
| Ратификация всех решений ED-1…ED-31 | Все ED-1…ED-31 — OWNER-RATIFIED по делегированному владельцем техническому решению от 2026-12-05; исходные ID и трассируемость сохранены | U-1 | RESOLVED |
| Recovery cardinality (исправление 6.1) | МАКСИМУМ ОДИН глобальный VPM recover за recovery-сессию; РОВНО ОДИН проход при ≥1 E2; НОЛЬ проходов при отсутствии E2 независимо от E4; per-order VPM recovery ЗАПРЕЩЁН — во всех документах (R §3.3 п.1/§3.3.1/§6.7; B §2.1; ROADMAP GATE-5/6; ARCH INV-22/§15) | ED-30/ED-31; INV-22 | RESOLVED (норма) |
| E2/E4 и cross-journal gate (исправление 6.2) | Три уровня разведены (глобальная целостность EJ/PJ; глобальный технический VPM replay; per-instance/per-order разрешение исхода); per-rid EXG-результаты (EXG_RID_PASSED/EXG_RID_FAILED) и общий результат сессии (SESSION_PASSED/SESSION_FAILED) — R §4.1; глобальный RECOVERED НЕ доказательство согласованности всех rid; E4 не получает fill_applied/fill_voided/завершённый RESET, не возобновляет доставку; независимые экземпляры возобновляются только после собственного EXG_RID_PASSED | ED-29/ED-30/ED-31 | RESOLVED (норма) |
| reset_state (исправление 6.3) | Параметр `reset_state` удалён из API blueprint (B §3; ROADMAP §2.2); H7.5 recover() восстанавливает РОВНО собственный EJ; VPM RESET — только через определённые публичные API/протоколы | ED-11/ED-31 | RESOLVED (норма) |
| PositionTransition import (исправление 6.4) | Добавлен в разрешённые публичные типы `virtual_position/` (B §1.2; ED-19 расширен); AST-гейт — сверка с whitelist | ED-19 | RESOLVED (норма); PHASE 1.8: строка ED-19 §2 синхронизирована дословно с B §1.2 |
| PositionView/multi-slot (исправление 6.5) | ED-21/ED-28 согласованы: ≤1 открытый слот на rid; при >1 — движок не выбирает произвольный; отказ POSITION_VIEW_AMBIGUOUS/EXECUTION_BLOCKED; multi-slot selector не в v1 | ED-21/ED-28; U-9 | RESOLVED; U-9 DEFERRED |
| H5 TOBL без круговой зависимости (§7 ТЗ) | TOBL-H5-1…9 разделены: Pre-implementation proof (H5 dispatch/H3 state_version/H6 align/существующие downstream журналы/RESET/delivery failure/multi-instance/partial-prefix + окно VPM fill-before-advance в независимом harness на публичных API — БЕЗ H7.5-движка и его EJ) и Post-implementation integration proof (фактический EJ/PJ/fill-before-advance/RESET/recovery/равенство); ни один TOBL не PASSED без реального выполнения; singleton-run equivalence — жёсткий гейт при использовании; run(batch)-post-pass — альтернативный вариант, не автоматически доказанный, с ЯВНОЙ failure-semantics (E §5.7.3); при провале H5 не меняется, неподтверждённый fallback не включается; FILL/integration-группы BLOCKED до отдельного решения владельца | ED-16/ED-26; U-2/B-2 | гейт пере-собран; U-2 ОТКРЫТ; PHASE 1.8: гейты явно разведены — GATE-2 PRE (до реализации) / GATE-9 POST (после реализации, ROADMAP §4) |
| U-4…U-10 | U-4 RESOLVED (skip; ELIGIBLE_BAR_NOT_PROCESSED удалена); U-5 RESOLVED (ноль retries); U-6 RESOLVED (ордера продолжают при suspension H6); U-7 RESOLVED (execution_enabled в immutable ExecutionConfig от composition root; default False; без env/Telegram; смена identity при непустом EJ запрещена); U-8 DEFERRED (активация EXECUTION H7.4 — отдельная фаза); U-9 DEFERRED (multi-slot selector); U-10 DEFERRED (wall-clock) | U-4…U-10 | RESOLVED/DEFERRED |
| price_time | EVENT_TIME_ABSENT_DECLARED: price_time=None; time_policy=EVENT_TIME_ABSENT_DECLARED; event_time остаётся исходной меткой; без фабрикации меток; price_time/time_policy в identity; price_policy_version фиксирует выбор | ED-24/U-14 | RESOLVED |
| ED-29 (E4) | Outcome 3 EXECUTION_BLOCKED — единственное поведение v1; re-delivery и reconstruction через VPM recover — DEFERRED за пределы v1; E2-запущенный replay E4 не разрешает | ED-29/U-19 | RESOLVED |
| H7.4/H7.6 границы | H7.4 EXECUTION активация — отдельная будущая фаза (U-8 DEFERRED); H7.6 — durable persistence (вне v1); H7.5 не пишет в Audit Ledger (ED-14) | U-8/ED-14 | RESOLVED/DEFERRED |

### 3.8. Сводка позиций PHASE 1.8 (§3-§9 задания PHASE 1.8 — FINAL EXG / ED-19 / IMPLEMENTATION GATE CONSISTENCY)

| Позиция PHASE 1.8 | Решение/норма | ED/U/гейт | Статус |
|---|---|---|---|
| ED-19 синхронизация (§3 ТЗ) | Строка ED-19 §2 синхронизирована ДОСЛОВНО с актуальным whitelist BOUNDARIES §1.2: ExecutionPrice, MarketDataView, PositionOperationPolicy, validate_execution_price_causality, execution_price_sha256_of, PositionView, PortfolioView, PositionTransition; запрет VirtualPositionManager и virtual_position.manager сохранён; действующие ссылки на ED-19 сверены во всех документах; исторические блоки не переписываются | ED-19 | RESOLVED (синхронизация формулировки; содержание не меняется) |
| EXG-5 для E4 (§4.1 ТЗ) | EXG-5 разведён: (A) обычный незавершённый K1/K2 — разрешение только через определённый recovery-протокол (§3.2/§6.7/§6.4); (B) E4 — единственный ратифицированный исход v1 Outcome 3 EXECUTION_BLOCKED как ДОПУСТИМЫЙ ТЕРМИНАЛЬНЫЙ fail-closed исход: незавершённые записи EJ/PJ сохраняются; НИ fill_applied, НИ fill_voided, НИ повторного apply, НИ повторной доставки ResetNotice, НИ отдельного VPM recover; E2-запущенный replay НЕ авторизует E4; execution_blocked с причиной и якорями; доставка rid НЕ возобновляется | ED-29; EXG-5 | RESOLVED (противоречие §4 vs §4.1 устранено — R §4/§4.1) |
| Семантика EXG_RID_PASSED (§4.2 ТЗ) | EXG_RID_PASSED = «глобальная и per-rid проверка целостности и согласованности успешна; все незавершённые операции имеют допустимый протокольный исход, включая разрешённый fail-closed EXECUTION_BLOCKED для E4»; НЕ означает: все ордера исполнены / все филлы применены / E4 восстановлен / доставка E4 разрешена; ожидаемая блокировка E4 НЕ превращается в EXG_RID_FAILED; E4-rid может иметь EXG_RID_PASSED как доказательство согласованности сохранённого blocked-состояния; отдельный флаг/состояние EXECUTION_BLOCKED сохраняется; доставка E4 не возобновляется; EXG_RID_FAILED — только для настоящего дефекта/противоречия/непоказуемости/нарушения протокола; новых journal kind'ов нет (N-20) | EXG_RID_PASSED/EXG_RID_FAILED (R §4.1) | RESOLVED |
| SESSION_PASSED / SESSION_FAILED (§4.3 ТЗ) | SESSION_PASSED — при (i) доказанной глобальной целостности EJ/PJ; (ii) RECOVERED разрешённого E2-триггера (вакантно при отсутствии E2); (iii) EXG_RID_PASSED каждого затронутого rid; (iv) допустимом исходе каждого незавершённого ордера; (v) E4 сохранён в EXECUTION_BLOCKED без ложного завершения; (vi) возобновлении доставки только для EXG_RID_PASSED-экземпляров вне EXECUTION_BLOCKED. SESSION_FAILED — только при настоящем дефекте (глобальная целостность / неудача VPM replay / EXG_RID_FAILED / неразрешённая операция). Смешанная сессия описана явно: E2 реконструирован + E4 остаётся blocked + журналы целостны + независимые rid проходят EXG → SESSION_PASSED возможен; при нарушении глобальной целостности частичного возобновления нет | SESSION_PASSED/SESSION_FAILED (R §4.1) | RESOLVED |
| Сценарная матрица E4/E2+E4 (§4.4 ТЗ) | ARCHITECTURE §12.8: 8 сценариев (сц.51-58) различают ожидаемую блокировку и дефект согласованности | ARCH §12.8 | RESOLVED |
| Разделение Pre/Post implementation gates (§5 ТЗ) | GATE-2 PRE — TOBL-H5-1…9 до реализации (только существующие публичные API; без H7.5-движка/EJ; провал блокирует СТАРТ FILL/integration-реализации; H5 не меняется автоматически); GATE-9 POST — TOBL-PI-1…4 после реализации (фактические EJ/PJ; fill-before-advance/RESET/recovery/сквозное равенство; НЕ prerequisite старта реализации; обязательный гейт интеграционной приёмки). Никакой формулировки «TOBL-PI до создания H7.5» не осталось; U-2 открыт до фактического выполнения Pre-implementation proof; ни один TOBL не PASSED без реальных тестов | U-2/B-2; ROADMAP §4 (GATE-2/GATE-9); E §5.7 | RESOLVED |
| Междокументная сверка (§6 ТЗ) | Сверены: OWNER ED-19; BOUNDARIES whitelist; RECOVERY EXG-5/§4.1/recovery session; ARCHITECTURE recovery summary/scenarios; ROADMAP gates; EVENT_ORDERING TOBL; SHA256_MANIFEST; поиск по PositionTransition, ED-19, EXG-5, EXG_RID_PASSED, EXG_RID_FAILED, SESSION_PASSED, SESSION_FAILED, E4, TOBL-H5, TOBL-PI, GATE-2, GATE-9; действующие противоречия устранены; исторические блоки PHASE 1–1.7 сохранены с явными superseded-метками | все документы | выполнено |

### 3.9. Сводка позиций PHASE 1.9 (§2-§3 задания PHASE 1.9 — FINAL ROADMAP STATUS AND ED-29 ALIGNMENT)

| Позиция PHASE 1.9 | Решение/норма | ED/U/гейт | Статус |
|---|---|---|---|
| Группа G — актуализация ED-29 (§2.A ТЗ) | Строка группы G (ROADMAP §1) приведена к ратифицированной норме: ED-29 ратифицирован PHASE 1.7; в v1 разрешён ТОЛЬКО Outcome 3 EXECUTION_BLOCKED; ОБЕ альтернативы — re-delivery ResetNotice (TOBL-R1(a)) и реконструкция через публичный vpm.recover() (TOBL-R1(b)) — отложены за пределы v1; ни повторная доставка ResetNotice, ни реконструкция vpm.recover() для E4 в v1 не разрешены; группа G реализует и тестирует ТОЛЬКО ратифицированное поведение v1; формулировка «M6a-реконструкция — только после ратификации ED-29» удалена из действующего описания | ED-29/U-19 | RESOLVED (U-19 закрыт PHASE 1.7; не является ожидающей ратификации зависимостью) |
| UT-G — границы тестирования (§2.B ТЗ) | Обязательные v1-тесты UT-G подтверждают Outcome 3 и отсутствие запрещённых действий; позитивные тесты TOBL-R1(a)/(b) НЕ входят в приёмку v1; их возможная реализация и тестирование — отдельная будущая фаза; deferred-механизм не требуется для прохождения v1 | UT-G | RESOLVED (уточнение границ) |
| GATE-1 — актуализация (§2.C ТЗ; указатель синхронизирован PHASE 1.11) | ED-1…ED-31 ратифицированы — GATE-1 закрыт; финальный архитектурный аудит текущего пакета — H7.5 PHASE 1.10 (актуализация PHASE 1.11; актуализация PHASE 1.10 указывала на аудит PHASE 1.9); старт FILL/integration-реализации дополнительно запрещён до фактического прохождения GATE-2 PRE; переход к реализации — только по отдельному ТЗ владельца; GATE-9 POST — только после реализации, обязательное условие интеграционной приёмки; определения GATE-2 PRE/GATE-9 POST не меняются | GATE-1/GATE-2/GATE-9 | RESOLVED (актуализация) |
| U-1 — последовательность перехода к реализации (§2.D ТЗ; синхронизировано PHASE 1.11) | Устаревшая ссылка «после аудита PHASE 1.7» заменена: 1) успешный финальный архитектурный аудит PHASE 1.10 (указатель актуализирован PHASE 1.11; актуализация PHASE 1.10 указывала на аудит PHASE 1.9); 2) фактическое прохождение GATE-2 PRE; 3) отдельное ТЗ на реализацию | U-1 | RESOLVED (актуализация; ратификация ED-1…ED-31 не пересматривается) |
| E-T25 — сверка с ED-29 (§2.E ТЗ) | Формулировка E-T25 уже однозначно разграничивает: в v1 действует ветвь (a) Outcome 3; ветвь (b) — отложенный путь DEFERRED за пределы v1; обороты «до/после ратификации» — история PHASE 1.3-1.4 — документ НЕ переписывался (не переписывать без необходимости) | E-T25 | подтверждено (без изменений) |
| Междокументная проверка (§3 ТЗ) | Действующие разделы сверены по четырём паттернам (аудит PHASE 1.7 как будущий prerequisite; две активные альтернативы ED-29; реконструкция E4 после ратификации; U-19 как открытый блокер); исправления: ROADMAP (группа G/UT-G/GATE-1/примечание §6/итоговый статус), OWNER (U-1/§3.9), ARCHITECTURE (§10 — короткая ссылка на актуальную норму); исторические блоки PHASE 1.1–1.8 не переписаны | все документы | выполнено |

**(PHASE 1.9)** Подразделы §3.1-§3.6 ниже — исторические сверки
позиций PHASE 1.1-1.6: формулировки «[ПРЕДЛОЖЕНИЕ]», «группа …
BLOCKED», «до ратификации» отражают статусы на момент
соответствующей фазы и superseded ратификацией PHASE 1.7;
актуальные статусы — таблица §3 выше и §3.7/§3.8/§3.9.

### 3.1. Сводка обязательных вопросов владельца (§10 задания PHASE 1.1)

| № вопроса задания | Вопрос | ED | U | Статус реализации до решения |
|---|---|---|---|---|
| 1 | PositionView handoff и freshness | ED-21 | U-11 | группы E BLOCKED |
| 2 | Recovery input reconstruction/resolution | ED-22 | U-12 | группа F BLOCKED |
| 3 | K2 RESET behavior (три исхода) | ED-25 | U-15 | группа G BLOCKED |
| 4 | Bar payload/provider handoff | ED-23 | U-13 | группа E BLOCKED |
| 5 | Price-time semantics | ED-24 | U-14 | группа E BLOCKED |
| 6 | H5 singleton-run proof | ED-26 | U-2/U-16/B-2 | группа H BLOCKED до прохождения гейта |

### 3.2. Сводка позиций PHASE 1.2 (§10 задания PHASE 1.2 — решения/блокеры)

| Позиция PHASE 1.2 | Вопрос владельца | ED | U/блокер | Статус реализации до решения |
|---|---|---|---|---|
| CORRECTION A — event ordering/watermark | Ратифицировать ли политику ОКНА ИСПОЛНЕНИЯ (T = ровно следующее accepted-событие; cancel-before-advance; EXECUTION_WINDOW_EXPIRED в закрытом словаре; INV-17a/17b) и подтвердить объявление [БЛОКИРОВАНО] отложенного исполнения v1? Альтернативы A/B слиты в ED-27; варианты C-1…C-4 отвергнуты (E §1.3); без ED-27 fill-конвейер несовместим с guard 3+PD-20 | ED-27 | U-17 (группа E BLOCKED) | [ПРЕДЛОЖЕНИЕ; до ратификации fill-фаза не стартует] |
| CORRECTION B — price-time consistency | Подтвердить скоуп ED-7 (только происхождение цены) и решить ED-24/U-14 (вариант + семантика метки price_time); до решения поле не активируется (P §7.3: fill-фаза нереализуема) | ED-24 (скоуп ED-7 исправлен) | U-14 (группа E BLOCKED) | [OWNER DECISION REQUIRED] |
| CORRECTION C — RESET/K2 consistency | Подтвердить пере-формулировку R §5.3 (раздельные состояния; безусловного VOIDED нет; INV-18) в рамках ратификации ED-25 | ED-25 | U-15 (группа G BLOCKED) | [ПРЕДЛОЖЕНИЕ] |
| CORRECTION A — H5 gate | Подтвердить TOBL-H5-9 (эквивалентность политики окна в двух модах) в периметре U-2 | ED-26 (расширен) | U-2/U-16/B-2 (группа H BLOCKED до гейта) | [ГИПОТЕЗА; гейт не пройден] |


### 3.3. Сводка позиций PHASE 1.3 (§10 задания PHASE 1.3 — решения/блокеры)

| Позиция PHASE 1.3 | Вопрос владельца | ED | U/блокер | Статус реализации до решения |
|---|---|---|---|---|
| CORRECTION A — multi-instrument / execution-window | Ратифицировать ли композиционный/изоляционный контракт ED-28 «один инструмент на runtime_instance_id» (Outcome A)? Мульти-инструментальный FILL в одном rid — [БЛОКИРОВАНО] (Outcome B: пер-инструментные watermark'ы запрещены, guard 3 не ослабляется — E §1.4); отдельного Outcome C не существует; прежнее утверждение E §6.2 «несколько ордеров разных инструментов квалифицируют один бар» СНЯТО; ED-5 пере-формулирован (≤1 outstanding на rid); кардинальность ED-5/ED-27/ED-28 взаимно согласованы | ED-28 (+ED-5 пере-формулирован) | U-18 | [ВОПРОС ВЛАДЕЛЬЦУ; НЕ выбирается молча; до ратификации скоуп «один инструмент на rid» — [ПРЕДЛОЖЕНИЕ]] |
| CORRECTION B — closed watermark is not a normal cancellation | Подтвердить разграничение: EXECUTION_WINDOW_EXPIRED ТОЛЬКО при открытом окне (confirmed == S-якоря РОВНО) ДО advance; УЖЕ ЗАКРЫТОЕ окно (INV-17b-нарушение) — НЕ отмена, НЕ fill: fail-closed execution_blocked + сохранение доказательств + владелец (INV-20; E §3.1 шаг 2.0-б/§8; L §1.2/§4/§6; ARCH §12.5 сц.6-7; R §9 п.13) | ED-27 (уточнён) | U-17 (группа E BLOCKED) | [ПРЕДЛОЖЕНИЕ; fail-closed исход [ФАКТ guard 3]] |
| CORRECTION C — VPM append-before-state failure window | Подтвердить шести-состояное СОВМЕСТНОЕ доказательство (реестры И PJ — R §6.2): правило PHASE 1.2 «реестры авторитетны до reset» СНЯТО (окно M3a2 [ФАКТ manager.py:995-1008/1058-1068]); Outcome 2 требует E1 (реестры пусты И перехода в PJ нет); fill_voided НИКОГДА поверх перехода; окно RESET-пути (M6a; E4) — Outcome 3 по умолчанию (ED-29) | ED-25 (уточнён) + ED-29 | U-15 + U-19 | [ПРЕДЛОЖЕНИЕ; Outcome 3 по умолчанию для E4/E6] |
| CORRECTION D — in-memory journal and process-restart language | Подтвердить границу восстановления РОВНО трёх уровней (R §10.2): L1 прерывание в том же процессе — в скоупе; L2 пересоздание движка с реинжекцией журнала — в скоупе [ПРЕДЛОЖЕНИЕ]; L3 рестарт ОС-процесса — журналы потеряны, восстановление [ОТЛОЖЕНО/DEFERRED] H7.6; misleading-формулировки «крэш/рестарт» заменены (E-T21 переименован; ARCH §12.5 сц.14-16); никаких durable-механик в H7.5 | ED-11 (периметр уточнён) | U-12 (группа F; L2-часть) | [L1/L3 зафиксированы; L2 — ПРЕДЛОЖЕНИЕ] |

### 3.4. Сводка позиций PHASE 1.4 (VPM recovery corrections — решения/блокеры)

| Позиция PHASE 1.4 | Вопрос владельца | ED | U/блокер | Статус реализации до решения |
|---|---|---|---|---|
| CORRECTION A — K2a MUST reconstruct VPM state before ack | Ратифицировать ли ED-30: РОВНО семи-шаговую последовательность K2a (детекция E2 → verify PJ/identity → публичный vpm.recover() — РОВНО ОДИН глобальный проход на recovery-сессию → verify recovery_status == RECOVERED → verify is_applied/transition_for → verify якорей/watermark'ов → fill_applied); отказ → Outcome 3; инвариант INV-21 (matching PJ-переход — необходимое, НЕ достаточное условие ack). [ФАКТ]: публичный recover() VPM детерминированно реконструирует операционное состояние из собственного журнала (manager.py:1315-1373/1540-1669) — безопасный поддерживаемый путь существует; K2a НЕ [БЛОКИРОВАНО] | ED-30 | U-20 (группа F BLOCKED) | [ПРЕДЛОЖЕНИЕ; до ратификации НИ ОДНОГО ack в E2 — INV-21 как норма проекта с Outcome 3-фоллбэком] |
| CORRECTION B — recovery scope and invocation cardinality | Подтвердить номенклатуру/кардинальность (INV-22): два РАЗНЫХ метода ExecutionEngine.recover() (свой EJ) vs VirtualPositionManager.recover() (свой PJ; glue-шаг; движок НЕ вызывает); VPM-проход — ГЛОБАЛЬНЫЙ (все rid/все переходы; без аргументов), РОВНО ОДИН на recovery-сессию, НЕ per-order; повторы state-идемпотентны/append-НЕидемпотентны (новые position_recovery_completed per проход [ФАКТ manager.py:1360-1373]) — recovery-цикл запрещён; прерывание: PositionStateError → manager-wide UNRECOVERED; иное → противоречивые публичные свидетельства → E6 → Outcome 3 | ED-30 (R §3.3) | U-20 (группа F BLOCKED) | [ПРЕДЛОЖЕНИЕ] |
| CORRECTION C — RESET and M6a | Подтвердить дополнение ED-29: умолчание Outcome 3 СОХРАНЕНО; ВТОРАЯ опциональная альтернатива — reconstruction публичным vpm.recover() (TOBL-R1(b): побитовая replay-совместимость на публичных API; повторные completion-записи; synthetic decision-identity; H7.5-согласование §7.1-порядка); re-delivery — прежняя альтернатива (TOBL-R1(a)); НИ одна не активируется до решения | ED-29 (дополнен) | U-19 (группа G BLOCKED) | [ПРЕДЛОЖЕНИЕ; Outcome 3 по умолчанию] |
| CORRECTION D — six-state evidence table | Подтвердить расширенную таблицу R §6.2 (обязательные колонки: что доказывают свидетельства; требуется ли/разрешена ли VPM-реконструкция; какие публичные API перепроверяются после; разрешены ли fill_applied/fill_voided) и критический инвариант INV-21 в составе ратификации ED-30 | ED-25 (уточнён) + ED-30 | U-15 + U-20 | [ПРЕДЛОЖЕНИЕ] |

### 3.5. Сводка позиций PHASE 1.5 (Recovery API precision and session boundaries — решения/блокеры)

| Позиция PHASE 1.5 | Вопрос владельца | ED | U/блокер | Статус реализации до решения |
|---|---|---|---|---|
| CORRECTION A — exact verify_continuity()/verify_record() semantics | Подтвердить ED-31(A): verify_continuity() — без аргументов, непрерывность record_index ВСЕГО журнала (проверка непрерывности произвольной выборки НЕ поддерживается НИ ОДНИМ публичным методом [ФАКТ journal.py:186-195]); verify_record(record) — record_sha256 ОДНОЙ записи [ФАКТ journal.py:161-172]; нормативная последовательность PJ-инспекции K2a (R §6.7 шаг 2): выборка all_records()/journal_for(rid) → verify_continuity() всего PJ → verify_record() найденных записей → количество кандидатов + identity-связка; семь шагов K2a сохранены | ED-31 (A) | U-21 (группа F BLOCKED) | [ФАКТ]-основа верифицирована на 102c9c39…; формулировки протокола уже приведены к точному API в пакете |
| CORRECTION B — formal recovery session definition | Подтвердить ED-31(B): recovery-сессия — один контролируемый цикл от остановки новой доставки событий до завершения классификации всех незавершённых FILLED-без-ack операций и EXG-гейта либо fail-closed EXECUTION_BLOCKED (R §3.3.1); девять нормативных шагов; запреты: per-ордерный VPM-recovery, «профилактический» проход, автоматический повтор, новая сессия до завершения предыдущей; повторный глобальный проход — только по НОВЫМ доказательствам после ЗАВЕРШЁННОЙ сессии либо по решению владельца | ED-31 (B) | U-21 (группа F BLOCKED) | [ПРЕДЛОЖЕНИЕ; INV-22 (РОВНО ОДИН глобальный проход на сессию) — норма проекта] |
| CORRECTION C — E1 refinement under failed VPM recovery | Подтвердить ED-31(C): E1 разрешена ТОЛЬКО при полном независимом доказательстве отсутствия перехода (is_applied==False; transition_for==None; PJ-инспекция не находит перехода; verify_continuity() всего PJ успешен; все verify_record() успешны; нет неоднозначных/противоречивых записей — R §6.4 п.г); дефект PJ, блокирующий проверки, → E6 → Outcome 3; неудача VPM-recovery НИКОГДА не трактуется сама по себе как доказательство применения/неприменения | ED-31 (C) | U-21 (группа F BLOCKED) | [ПРЕДЛОЖЕНИЕ; E6 → Outcome 3 fail-closed действует без ратификации] |
| CORRECTION D — cross-document consistency | Сверка ссылок/формулировок семи документов с реальным публичным API на базлайне 102c9c39…; обновление базлайн-ссылок; SHA256_MANIFEST | — (согласованность) | — | выполнено в пакете (не ратификация) |

### 3.6. Сводка позиций PHASE 1.6 (E2/E4 recovery session consistency — решения/блокеры)

| Позиция PHASE 1.6 | Вопрос владельца | ED | U/блокер | Статус реализации до решения |
|---|---|---|---|---|
| CORRECTION A — separate E2 and E4 authorization | Подтвердить уточнение ED-29 и правил сессии: (i) триггер РОВНО ОДНОГО глобального vpm.recover() recovery-сессии — РОВНО детекция состояния E2 (при ТОЛЬКО E1/E3/E6 — прохода НЕТ); (ii) детекция ТОЛЬКО E4 проход НЕ запускает — E4 остаётся Outcome 3 EXECUTION_BLOCKED по умолчанию; (iii) vpm.recover()-реконструкция для E4 — ПРЕДЛОЖЕННАЯ альтернатива (ED-29 + TOBL-R1(b)), требующая ЯВНОЙ ратификации владельцем и TOBL-R1-доказательств — НЕ одобрена по умолчанию (not approved by implication), НЕ активируется E2-проходом; (iv) никакой автоматической реконструкции RESET, автоматической повторной доставки ResetNotice, автоматических VOIDED/fill_applied/завершений RESET при неоднозначности; (v) fill_applied для E2 — только после полного E2-протокола (§6.7); любой отказ/неоднозначность → Outcome 3; никакого повторного apply, приватной мутации, фабрикации ack | ED-29 (уточнён) + ED-30 + ED-31(B) | U-19 (группа G) + U-20/U-21 (группа F) | [ПРЕДЛОЖЕНИЕ; умолчание Outcome 3 для E4 действует без ратификации; до ратификации НИ ОДНОГО ack в E2 (INV-21)] |
| CORRECTION B — recovery session algorithm (twelve steps) | Подтвердить ED-31(B) в редакции PHASE 1.6: порядок сессии РОВНО ДВЕНАДЦАТЬ шагов (остановка доставки → ExecutionEngine.recover() → сбор полного набора → инспекция полного PositionJournal + классификация E1-E6 → РАЗДЕЛЬНАЯ идентификация E2/E4 → РОВНО ОДИН vpm.recover() ТОЛЬКО при ≥1 E2 → при отсутствии E2 проход НЕ выполняется ни при каких E4 → перепроверка E2-свидетельств публичными API → разрешение E2-ордеров ТОЛЬКО после индивидуальной полной перепроверки → E4 остаётся EXECUTION_BLOCKED независимо от E2-запущенного replay → EXG-гейт → завершение/возобновление доставки только ЯВНО допущенных экземпляров); сессия НЕ преобразует E4 в разрешённое состояние молча | ED-31 (B) | U-21 (группа F) | [ПРЕДЛОЖЕНИЕ; INV-22 — норма проекта с Outcome 3-фоллбэком] |
| CORRECTION C — mixed E2+E4 session | Подтвердить: (i) E2-запущенный глобальный проход физически replay-ит записи E4-экземпляров [ФАКТ — проход глобален manager.py:1315-1373], НО технический replay НЕ является авторизацией разрешения E4; (ii) различаются РОВНО три уровня: глобальный технический replay / пер-экземплярная авторизация восстановления / пер-ордерная авторизация исхода; (iii) recovery_status == RECOVERED — статус replay-механики VPM, НЕ доказательство согласованности КАЖДОГО runtime_instance_id [ФАКТ manager.py:274-279 — RECOVERY_CONSISTENCY_PASSED — внешняя резолюция гейта] и НЕ основание исходов E4; (iv) ни один E4-ордер не получает fill_applied/fill_voided/завершённый RESET-исход «потому что проход вернул RECOVERED»; E2-исходы — только после индивидуальной полной перепроверки | ED-29 (уточнён) + ED-30/ED-31(B) | U-19 + U-20/U-21 | [ПРЕДЛОЖЕНИЕ; E4 остаётся EXECUTION_BLOCKED без ратификации; RECOVERED ≠ RECOVERY_CONSISTENCY_PASSED — факт API] |
| CORRECTION D — cross-document consistency + scenario matrix | Сверка ссылок/формулировок семи документов по E2/E4/vpm.recover()/recovery session/ED-29/TOBL-R1/RECOVERED/EXECUTION_BLOCKED на базлайне d7056498… («детекция E2/E4» → «детекция E2» в нормативных местах); ARCH §12.7 — 11 новых сценариев (сц.40-50) в требуемом формате (начальные доказательства / разрешён ли VPM-recovery / глобальный или пер-ордерный / разрешённые записи журналов / итоговое состояние / возобновление доставки); SHA256_MANIFEST | — (согласованность + ED-31(B)/ED-29) | — | выполнено в пакете (не ратификация) |
