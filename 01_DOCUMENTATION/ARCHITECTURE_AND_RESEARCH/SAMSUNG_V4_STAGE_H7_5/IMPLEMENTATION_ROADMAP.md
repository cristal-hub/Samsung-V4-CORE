# SAMSUNG V4 — STAGE H.7.5 (PHASE 1.10: FINAL AUDIT POINTER CORRECTION)
# IMPLEMENTATION_ROADMAP — BLUEPRINT БУДУЩЕЙ РЕАЛИЗАЦИИ (НЕ РЕАЛИЗАЦИЯ)

**Дата:** 2026-12-06 (базовый пакет PHASE 1.9; пакет PHASE 1.10).
ARCHITECTURE ONLY / DOCUMENTATION ONLY —
настоящий документ является ТОЛЬКО планом (blueprint) будущей
реализации; ноль кода, ноль тестов в этой поставке.
**База:** `68d40b1a81ac23a846be35c34d1c07ebd609a0eb` (main; коммит
интеграции владельцем пакета PHASE 1.9; родитель `a66a3d73…` —
интеграция владельцем пакета PHASE 1.8; дед `e7e2fc5e…` — интеграция
владельцем пакета PHASE 1.7).
**Статус:** [ПРЕДЛОЖЕНИЕ / PROPOSED] — группы, границы модулей,
публичный API, тест-план, интеграционные гейты приёмки, зависимости
и блокеры. Реализация стартует ТОЛЬКО после ратификации ED-1…ED-31
(`OWNER_DECISION_MATRIX.md` §3 U-1) и закрытия U-2/U-11…U-21 по
профильным группам. **PHASE 1.1:** группы E/F/G/H пополнены
корректировками A-D; тест-план дополнен UT-H/UT-I и E-T17…E-T22;
гейты обновлены (TOBL-H5-1…8; сценарии 1-26). **PHASE 1.2:** группа
E дополнена гейтом окна исполнения (ED-27/U-17); TOBL-гейт расширен
до TOBL-H5-1…9 (TOBL-H5-9 — эквивалентность политики окна); §3.1
дополнен UT-J; §6.3 — трассировка корректировок PHASE 1.2;
сценарная матрица ARCH §12.4. **PHASE 1.3: группа E дополнена
разграничением штатного истечения/закрытого окна (ED-27 уточнён;
INV-20; U-17) и мульти-инструментальными негативами (ED-28/U-18);
группа F — шести-состояным совместным доказательством (реестры И PJ;
ED-25 уточнён; INV-15) и уровнями восстановления L1/L2/L3 (Correction
D); группа G — окном append-before-state RESET-пути VPM (ED-29/U-19;
TOBL-R1 — при выборе re-delivery); сценарная матрица ARCH §12.5
(17 случаев; расширена до 28 в PHASE 1.4); §6.4 — трассировка
PHASE 1.3. **PHASE 1.4: группа F — K2a-реконструкция ДО ack (ED-30:
РОВНО семь шагов R §6.7; РОВНО ОДИН глобальный VPM-проход на
recovery-сессию R §3.3; номенклатура ExecutionEngine.recover() vs
VirtualPositionManager.recover() — INV-22; отказ → Outcome 3 — §9
п.15) и сценарии §12.5 сц.18-24; группа G — M6a recover()-альтернатива
(ED-29 дополнен; TOBL-R1(b); умолчание Outcome 3 сохранено — R §7.5)
и сценарии §12.5 сц.25-26; §6.5 — трассировка PHASE 1.4; UT-F/UT-G
и E-T24…E-T26 дополнены. **PHASE 1.5: группа F — Recovery API
precision и границы recovery-сессии (ED-31/U-21 [ПРЕДЛОЖЕНИЕ]): (а)
точный API PJ-верификации [ФАКТ journal.py:161-195]:
verify_continuity() — без аргументов, ВСЕГО журнала (проверка
непрерывности выборки НЕ поддерживается); verify_record(record) —
одна запись; нормативная последовательность K2a-шага 2: выборка
all_records()/journal_for(rid) → verify_continuity() всего PJ →
verify_record() найденных записей → количество кандидатов +
identity-связка (R §6.7 шаг 2); (б) формальное определение recovery-
сессии R §3.3.1 — девять нормативных шагов от остановки доставки до
возобновления; запреты per-ордерного/«профилактического» прохода/
автоповтора/новой сессии до завершения предыдущей; (в) E1 при
неудачном VPM-recovery — ТОЛЬКО при полном независимом PJ-
доказательстве (R §6.4 п.г); дефект PJ → E6 → Outcome 3; сценарная
матрица ARCH §12.6 (11 случаев, сц.29-39); E-T27 добавлен.**
**PHASE 1.6 (E2/E4 RECOVERY SESSION CONSISTENCY):** группа F —
раздельная авторизация E2/E4 в recovery-сессии: триггер РОВНО ОДНОГО
глобального vpm.recover() — РОВНО детекция E2; при ОТСУТСТВИИ E2
проход НЕ выполняется ни при каких E4-детекциях (E4 — Outcome 3
EXECUTION_BLOCKED по умолчанию, ED-29; никакой автоматической
реконструкции RESET/повторной доставки ResetNotice/автоматических
VOIDED/fill_applied); смешанная сессия E2+E4: E2-запущенный
глобальный проход технически replay-ит записи E4-экземпляров БЕЗ
авторизации разрешения E4 (различаются глобальный технический replay,
пер-экземплярная авторизация восстановления и пер-ордерная
авторизация исхода); RECOVERED — статус VPM, НЕ доказательство
согласованности каждого экземпляра [ФАКТ manager.py:274-279];
порядок сессии — РОВНО ДВЕНАДЦАТЬ шагов (R §3.3.1, расширен из
девяти PHASE 1.5); сценарная матрица ARCH §12.7 (11 случаев,
сц.40-50); OWNER: ED-29 уточнён (не одобрен по умолчанию; не
активируется E2-проходом), ED-31(B) дополнен (двенадцать шагов),
§3.6 — сводка PHASE 1.6; §6.7 — трассировка PHASE 1.6.**
**Метки (легенда пакета — полная в ARCHITECTURE_H7_5.md):** [ФАКТ] ≡ [UPSTREAM FACT]; [ПРЕДЛОЖЕНИЕ] ≡ [PROPOSED]; [ВОПРОС ВЛАДЕЛЬЦУ] ≡ [OWNER DECISION REQUIRED]; [БЛОКИРОВАНО] ≡ [BLOCKED]; [ОТЛОЖЕНО] ≡ [DEFERRED].
**PHASE 1.7 (OWNER RATIFICATION & FINAL ARCHITECTURE CONSISTENCY):
ED-1…ED-31 РАТИФИЦИРОВАНЫ владельцем (делегированное техническое
решение от 2026-12-05); U-1/U-4…U-8/U-11…U-18/U-20/U-21 — RESOLVED;
U-9/U-10 — DEFERRED (ратифицировано как отложенное); U-2 — остаётся
ОТКРЫТЫМ гейтом (TOBL-H5-1…9 фактически не выполнялись — ни один
TOBL не помечается PASSED без реального выполнения тестов).
Обязательные правки настоящего документа: (6.3) — параметр
`reset_state` УДАЛЁН из blueprint `ExecutionEngine.recover()` §2.2
(не имел определённого источника/схемы/контракта; recover()
восстанавливает РОВНО собственный EJ; VPM RESET — только через
определённые публичные API/протоколы); (6.1) — кардинальность
recovery-сессии: МАКСИМУМ ОДИН глобальный VPM-проход на сессию;
РОВНО ОДИН при ≥1 E2; НОЛЬ при отсутствии E2 независимо от E4;
per-ордерный ЗАПРЕЩЁН (R §3.3 п.1/§3.3.1); (6.2) — EXG дополнен
per-rid результатами (EXG_RID_PASSED/EXG_RID_FAILED) и общим
результатом сессии (SESSION_PASSED/SESSION_FAILED) — R §4.1;
(6.4) — `PositionTransition` добавлен в импорт-белый список
(BOUNDARIES §1.2; AST-гейт группы AST — сверка с §1.2/§2.1);
(6.5) — ED-28 ратифицирован: >1 открытых слотов → fail-closed
POSITION_VIEW_AMBIGUOUS, произвольный выбор запрещён, selector
DEFERRED (U-9); (§7 ТЗ) — TOBL-H5 гейт пере-собран: Pre-implementation
proof (без H7.5-движка/журнала) + Post-implementation integration
proof (фактические журналы) + ЯВНАЯ failure-semantics
run(batch)-post-pass (E §5.7.1/§5.7.2/§5.7.3). Группы E/F/G/H
остаются НЕ РЕАЛИЗОВАННЫМИ: настоящая фаза — документация.
**PHASE 1.8 (FINAL EXG / ED-19 / IMPLEMENTATION GATE CONSISTENCY):
устранение последних междокументных противоречий PHASE 1.7.** Фаза —
ТОЛЬКО документация. Обязательные правки настоящего документа:
**(§5 ТЗ)** интеграционные гейты §4 явно разведены на
PRE-IMPLEMENTATION GATE и POST-IMPLEMENTATION INTEGRATION GATE:
**GATE-2 PRE** — TOBL-H5-1…9 (Pre-implementation proof) выполняется
ДО реализации H7.5, использует ТОЛЬКО существующие публичные API,
НЕ требует H7.5 VirtualExecutionEngine или ExecutionJournal; провал
блокирует НАЧАЛО FILL/integration-реализации; H5 не меняется
автоматически; **GATE-9 POST** — TOBL-PI-1…4 (Post-implementation
integration proof) выполняется ТОЛЬКО ПОСЛЕ реализации H7.5, prior
проверяет фактические ExecutionJournal и PositionJournal,
фактические fill-before-advance/RESET/recovery и сквозное равенство;
НЕ является prerequisite для начала реализации; является ОБЯЗАТЕЛЬНЫМ
гейтом интеграционной приёмки (после реализации, перед финальной
интеграционной приёмкой). НИ ОДНОЙ формулировки, по которой
TOBL-PI-1…4 должны пройти до создания самого H7.5, в пакете не
осталось. U-2 остаётся открытым до фактического выполнения
Pre-implementation proof; ни один TOBL не объявляется PASSED без
реальных тестов. **(§4 ТЗ PHASE 1.8)** EXG-5 пере-сформулирован
(R §4): разведение (A) обычный незавершённый K1/K2 / (B) E4 —
допустимый терминальный fail-closed исход (ED-29); EXG_RID_PASSED
не означает исполнения всех ордеров; SESSION_PASSED возможен при
ожидаемом E4 EXECUTION_BLOCKED (R §4.1); **(§3 ТЗ)** строка ED-19 в
OWNER §2 синхронизирована с B §1.2 (GATE-4 сверяет AST-гейт с этой
версией whitelist); **(§4.4 ТЗ)** сценарная матрица ARCH §12.8
(сц.51-58) добавлена в GATE-5/SAFETY. Исторические блоки
PHASE 1.1–1.7 сохранены как история.
**PHASE 1.9 (FINAL ROADMAP STATUS AND ED-29 ALIGNMENT):** устранение
оставшихся устаревших формулировок рабочей дорожной карты после
PHASE 1.8. Фаза — ТОЛЬКО документация (ратификация ED-1…ED-31 не
пересматривается; ни один принятый пакет не изменён; семантика
EXG-5/EXG_RID_PASSED/SESSION_PASSED/SESSION_FAILED и определения
GATE-2 PRE/GATE-9 POST не меняются). Обязательные правки настоящего
документа: **(группа G — §2.A ТЗ PHASE 1.9)** строка группы G
приведена к ратифицированной норме ED-29: ED-29 РАТИФИЦИРОВАН
PHASE 1.7; в v1 разрешён ТОЛЬКО Outcome 3 EXECUTION_BLOCKED; ОБЕ
опциональные альтернативы PHASE 1.4 — re-delivery ResetNotice
(TOBL-R1(a)) и реконструкция через публичный vpm.recover()
(TOBL-R1(b)) — ОТЛОЖЕНЫ за пределы v1; НИ повторная доставка
ResetNotice, НИ реконструкция через vpm.recover() для E4 в v1 НЕ
разрешены; группа G реализует и тестирует ТОЛЬКО ратифицированное
поведение v1; U-19 — RESOLVED (PHASE 1.7), НЕ является ожидающей
ратификации зависимостью; формулировка «M6a-реконструкция — только
после ратификации ED-29» УДАЛЕНА из действующего описания группы G;
**(UT-G — §2.B ТЗ PHASE 1.9)** границы тестирования уточнены:
обязательные v1-тесты подтверждают Outcome 3 и отсутствие
запрещённых действий; позитивные тесты TOBL-R1(a)/(b) НЕ входят в
приёмку v1 (их возможная реализация и тестирование — отдельная
будущая фаза); deferred-механизм НЕ требуется для прохождения v1;
**(GATE-1 — §2.C ТЗ PHASE 1.9)** устаревшая ссылка на аудит
PHASE 1.7 заменена: финальный архитектурный аудит текущего пакета —
H7.5 PHASE 1.8; старт FILL/integration-реализации дополнительно
ЗАПРЕЩЁН до фактического прохождения GATE-2 PRE; GATE-9 POST
выполняется ТОЛЬКО после реализации и является ОБЯЗАТЕЛЬНЫМ условием
интеграционной приёмки; **(междокументная проверка — §3 ТЗ
PHASE 1.9)** добавлено примечание к §6 об историческом характере
колонок «Блокер до ратификации» трассировочных таблиц. Итоговый
статус пакета: **READY FOR FINAL ARCHITECTURE AUDIT — H7.5
PHASE 1.9** (НЕ разрешает реализацию; решение о переходе к
реализации принимает владелец после независимого аудита пакета).
**PHASE 1.10 (FINAL AUDIT POINTER CORRECTION):** актуализация
указателя финального архитектурного аудита после интеграции
владельцем пакета PHASE 1.9 (базовый коммит `68d40b1a…`). Фаза —
ТОЛЬКО документация (ратификация ED-1…ED-31 не пересматривается; ни
один новый ED не введён; ни один принятый пакет не изменён; семантика
EXG-5/EXG_RID_PASSED/SESSION_PASSED/SESSION_FAILED и определения
GATE-2 PRE/GATE-9 POST не меняются). Правки настоящего документа:
**(GATE-1 — §1 ТЗ PHASE 1.10)** указание «текущий финальный
архитектурный аудит — H7.5 PHASE 1.8» заменено на «H7.5 PHASE 1.9» в
строке GATE-1 §4 и в итоговом статусе пакета (актуализация PHASE 1.9
указывала на аудит PHASE 1.8 до интеграции пакета PHASE 1.9);
определения GATE-2 PRE/GATE-9 POST не меняются. Исторические блоки
PHASE 1.1–1.9 сохранены как история. Итоговый статус пакета: **READY
FOR FINAL ARCHITECTURE AUDIT — H7.5 PHASE 1.10** (НЕ разрешает
реализацию; решение о переходе к реализации принимает владелец после
независимого аудита пакета).

---

## 1. Предлагаемые группы реализации

| Группа | Содержание | Зависимости | Гейт |
|---|---|---|---|
| A | `errors.py` + `dictionaries.py` (закрытые словари §8.2 ARCHITECTURE; модель ошибок downstream-прецедента) | — | словари == ратифицированные; AST-гейт запретов I/O |
| B | `model.py`: VirtualOrder/VirtualFill (frozen), identity-функции order_sha256/fill_sha256 (ARCHITECTURE §4) | A | свойство детерминизма identity; JSON-безопасность |
| C | `journal.py`: ExecutionJournal (композиция §8; append-before-state; verify_*) | A, B | паритет контракта PositionJournal; digest-детерминизм |
| D | `engine.py` ядро: конфигурация (execution_config_sha256), реестры, process_allowed_decision (ORDERS, diagnostics, ED-18), recovery-статус UNRECOVERED | A-C | fail-closed без recover; ED-18 наблюдаемость |
| E | fill-фаза + pre-flight (ED-20; ГЕЙТ ОКНА ED-27/U-17 — шаг 2.0; PHASE 1.3: разграничение штатного истечения (2.0-а) и УЖЕ ЗАКРЫТОГО окна (2.0-б — INV-20, execution_blocked НЕ cancel); мульти-инструментальные негативы ED-28/U-18 — ≤1 outstanding на rid; provider-протокол с BarEvidence ED-23; PositionStateSource/PositionSnapshot ED-21; ED-6/ED-7/ED-8 — после U-13/U-14/U-17) + confirm_fill_applied (якоря; ED-10) | D; публичные API VPM; ратификации U-11/U-13/U-14/U-17/U-18 | согласование pre-flight↔VPM guard-исходов; staleness-правило; cancel-before-advance (INV-17a/17b); INV-19/INV-20 |
| F | recovery + кросс-журнальный гейт (ED-11: replay, K0-K3/K2a, EXG-1…EXG-6) + реконструкция входов (ED-22: recovery_inputs, Option A/B; U-12); PHASE 1.3: шести-состояное СОВМЕСТНОЕ доказательство реестры И PJ (ED-25 уточнён; INV-15; M3a2); уровни восстановления L1/L2/L3 (Correction D; R §10.2); **PHASE 1.4 (ED-30/U-20):** K2a-реконструкция ДО ack — РОВНО семь шагов R §6.7 (детекция E2 → verify PJ/identity → публичный vpm.recover() — РОВНО ОДИН ГЛОБАЛЬНЫЙ проход на recovery-сессию, glue-шаг, движок НЕ вызывает → verify recovery_status == RECOVERED → verify is_applied/transition_for → verify якорей/watermark'ов → fill_applied; отказ → Outcome 3); номенклатура/кардинальность INV-22 (R §3.1 п.5/§3.3); прерванный проход → E6 → Outcome 3; **PHASE 1.4/1.5 (ED-31/U-21 [ПРЕДЛОЖЕНИЕ]):** точный API PJ-верификации (verify_continuity() всего журнала без аргументов + verify_record(record) — R §6.7 шаг 2; проверка непрерывности выборки НЕ поддерживается [ФАКТ journal.py:161-195]); формальные границы recovery-сессии (R §3.3.1 — РОВНО ДВЕНАДЦАТЬ шагов [PHASE 1.6, расширен из девяти PHASE 1.5]: остановка доставки → ExecutionEngine.recover() → сбор полного набора → инспекция полного PositionJournal + классификация E1-E6 → РАЗДЕЛЬНАЯ идентификация E2 и E4 → РОВНО ОДИН vpm.recover() ТОЛЬКО при ≥1 E2 (при ОТСУТСТВИИ E2 проход НЕ выполняется ни при каких E4 — ED-29) → перепроверка E2-свидетельств → разрешение E2-ордеров ТОЛЬКО после индивидуальной полной перепроверки → E4 остаётся EXECUTION_BLOCKED НЕЗАВИСИМО от E2-запущенного технического replay → EXG-гейт → завершение/возобновление доставки; запреты per-ордерного/«профилактического» прохода/автоповтора/новой сессии до завершения предыдущей; RECOVERED НЕ доказывает согласованность каждого экземпляра); E1 при неудачном VPM-recovery — ТОЛЬКО по полному независимому PJ-доказательству (R §6.4 п.г), дефект PJ → E6 | C, E; ратификация U-12 + U-20 + U-21 | матрица K0-K3/K2a/KA идемпотентно; реконструкция детерминирована; K2a-ack ТОЛЬКО после реконструкции + перепроверки (INV-21); НИ ОДНОГО per-order VPM-прохода; НИ ОДНОГО прохода по E4-только детекции (ED-29); L3-рестарт вне скоупа |
| G | RESET-протокол (ED-12 + ED-25: on_reset/verify_reset_consistency; РОВНО три исхода; шести-состояное доказательство §6.2; окно append-before-state RESET-пути VPM — M6a/E4; **PHASE 1.9: ED-29 РАТИФИЦИРОВАН PHASE 1.7 — в v1 разрешён ТОЛЬКО Outcome 3 EXECUTION_BLOCKED; ОБЕ опциональные альтернативы PHASE 1.4 — re-delivery ResetNotice (TOBL-R1(a)) и реконструкция через публичный vpm.recover() (TOBL-R1(b)) — ОТЛОЖЕНЫ за пределы v1: НИ повторная доставка ResetNotice, НИ реконструкция через vpm.recover() для E4 в v1 НЕ разрешены; группа G реализует и тестирует ТОЛЬКО ратифицированное поведение v1; R §7.5 — документация отложенного пути, НЕ действующий контракт v1**); late-ack §7.1/§7.2; RK0-RK3/RK1b; U-15) | F; ратификация U-15; U-19 — RESOLVED (PHASE 1.7), НЕ является ожидающей ратификации зависимостью (+U-20 для recover()-механики группы F) | сценарии 14-19 + §12.5 сц.11/25/26; никаких old-epoch применений; INV-15/INV-18/INV-21; для E4 — ТОЛЬКО Outcome 3 EXECUTION_BLOCKED (ED-29 ратифицирован PHASE 1.7; альтернативы TOBL-R1(a)/(b) — [ОТЛОЖЕНО/DEFERRED] за пределы v1) |
| H | интеграция/glue-докинг: H5 singleton-run harness (TOBL-H5-1…9 ЖЁСТКИЙ ГЕЙТ, вкл. TOBL-H5-9 окно ED-27), FILL-конвейер сквозной, манифесты | E-G; TOBL-гейт U-2/B-2 | TOBL + гейты §4 |

Каждая группа — отдельная поставка с собственным отчётом и манифестом
(прецедент групп A-I H7.4 PHASE 2 [ФАКТ
`SAMSUNG_V4_STAGE_H7_4/IMPLEMENTATION/IMPLEMENTATION_REPORT.md`]).

## 2. Границы модулей и публичный API (проект)

### 2.1. Модули

Ровно ARCHITECTURE §3; никаких дополнительных модулей без ратификации.
Ядро (model/journal/engine) — без I/O/времени/случайности/потоков
(N-20; AST-гейт — прецедент групп J H.5/H.6 [ПРИНЯТО]).

### 2.2. Публичный API (blueprint; BOUNDARIES §3)

```
VirtualExecutionEngine(*, policy: PositionOperationPolicy,
                       config: ExecutionConfig,
                       state_source: PositionStateSource)   # ED-21
  .process_allowed_decision(signal, verdict, *, processing_timestamp=None)
      -> VirtualOrder | OrderNotCreatedOutcome
  .fill_outstanding_orders(rid, bar_evidence, price_provider, *,      # ED-23
                           processing_timestamp=None) -> tuple[FillOutcome, ...]
  .confirm_fill_applied(fill_sha256, transition, *, processing_timestamp=None) -> Mapping
  .on_reset(notice, *, processing_timestamp=None) -> Mapping          # ED-25
  .verify_reset_consistency(rid) -> Mapping
  .recover() -> None                                                  # R §7.3
  # PHASE 1.7 (исправление 6.3): параметр `reset_state` УДАЛЁН из
  # blueprint — не имел определённого источника/схемы/контракта;
  # recover() восстанавливает РОВНО СОБСТВЕННЫЙ ExecutionJournal
  # (ED-11; RECOVERY_ACK); VPM RESET сверяется ТОЛЬКО через
  # определённые публичные API и протоколы (R §5-§7); внешний
  # источник состояния НЕ вводится (ED-11/ED-31 — РАТИФИЦИРОВАНЫ PHASE 1.7)
  .pending_orders(rid=None) -> tuple
  .order_for(rid, decision_sha256) -> VirtualOrder | None
  .journal -> ExecutionJournal
  .config_sha256 -> str
  .recovery_status -> str

ExecutionJournal (публичный; ED-13):
  all_records() / journal_for(rid) / count() / count_for(rid) /
  last_record() / digest() / digest_for(rid) / verify_record(r) /
  verify_digest(expected) / verify_continuity() / rebuild_payload(r)

PriceEvidenceProvider (протокол для glue-provider; ED-23):
  price_for(*, order, bar_evidence) -> ExecutionPrice | PriceEvidenceUnavailable

PositionStateSource (протокол; ED-21 — реализуемый glue поверх публичных API VPM):
  position_view(rid) -> PositionView | None
  portfolio_freshness(rid) -> Mapping
  is_applied(rid, decision_sha256) -> bool
  transition_for(rid, decision_sha256) -> PositionTransition | None
  confirmed_watermark(rid) -> tuple | None
  applied_watermark(rid) -> tuple | None
  reset_version_anchor(rid) -> int | None
  epoch_floor(rid) -> int | None
  policy_config_sha256() -> str

ExecutionConfig / OrderNotCreatedOutcome / FillOutcome /
PriceEvidenceUnavailable / BarEvidence (frozen Mapping; ED-23):
  frozen-объекты; as_dict() JSON-безопасный.
```

Все сигнатуры — проект для ТЗ реализации; любые изменения — через
ратификацию. Импорт-белый список — ED-19 (BOUNDARIES §1.2/§6).

## 3. Тест-план (будущий; blueprint)

### 3.1. Группы тестов

| Группа | Покрытие |
|---|---|
| UT-A | словари/ошибки (fail-closed конструирования) |
| UT-B | identity-детерминизм order/fill sha; различие контента → различие sha |
| UT-C | журнал: композиция, digest/verify, append-before-state, дефект-ветки |
| UT-D | permission (ED-18), дедуп/конфликт (ED-4), cardinality (ED-5) |
| UT-E | pre-flight-ветки (структура/пара/is_applied/элигибильность/qty/цена); согласование с validate_execution_price_causality; гейт окна ED-27 (окно открыто/закрыто; cancel-before-advance); PHASE 1.3: штатное истечение vs УЖЕ ЗАКРЫТОЕ окно (2.0-б → execution_blocked НЕ cancel — INV-20); мульти-инструментальные негативы ED-28 (≤1 outstanding на rid; чужой инструмент cancel; один BAR_CLOSED — один ордер) |
| UT-F | recovery K0-K3/K2a/KA; EXG-гейт; RECOVERY_ACK; конфиг-расхождение; реконструкция входов ED-22 (полные/неполные/искажённые recovery_inputs; Option B-сверка); PHASE 1.3: шести-состояное доказательство §6.2 (E1/E2/E3/E6; M3a2 — переход в PJ при пустых реестрах → Outcome 1 ТОЛЬКО после реконструкции — ED-30; НЕ VOIDED); PHASE 1.4: K2a-реконструкция §6.7 (успех; отказ recover() → Outcome 3; recovery_status != RECOVERED → Outcome 3; якоря не совпали → Outcome 3; прерванный проход → E6 → Outcome 3; несколько rid — РОВНО ОДИН глобальный проход; повторный проход — только по новым доказательствам/владельцу; номенклатура INV-22 — негативы per-order/«профилактического» прохода); уровни восстановления L1/L2/L3 (R §10.2; L3 вне скоупа) |
| UT-G | RESET-порядок/точки RK0-RK3/RK1b; Outcome-протокол ED-25 (Outcome 1/2/3; шести-состояное доказательство §6.2; Outcome 1 в E2 — ТОЛЬКО после реконструкции §6.7); late-ack ветки; old-epoch неприменимость; R §5.3 раздельные состояния (безусловного VOIDED нет; INV-18); PHASE 1.3: окно append-before-state RESET-пути (M6a/E4 → Outcome 3 по умолчанию; ED-29/U-19); PHASE 1.4: M6a recover()-альтернатива (ED-29 дополнен; R §7.5; TOBL-R1(b): побитовая replay-совместимость; отсутствие дубликатов synthetic decision-ключей; повторные completion-записи не влияют на детерминизм; ДО ратификации — Outcome 3 — историческая формулировка PHASE 1.4; **PHASE 1.8: ED-29 ратифицирован PHASE 1.7 в редакции умолчания — Outcome 3 действует и ПОСЛЕ ратификации; альтернатива DEFERRED за пределы v1**; **PHASE 1.9 — границы тестирования UT-G: обязательные v1-тесты подтверждают ТОЛЬКО Outcome 3 (EXECUTION_BLOCKED) и отсутствие запрещённых действий (НИ fill_applied, НИ fill_voided, НИ re-apply, НИ повторная доставка ResetNotice, НИ отдельный vpm.recover() для E4); позитивные тесты TOBL-R1(a)/(b) (побитовая replay-совместимость; отсутствие дубликатов synthetic decision-ключей; устойчивость к повторным completion-записям) НЕ входят в приёмку v1 — их возможная реализация и тестирование относятся к отдельной БУДУЩЕЙ фазе; deferred-механизм НЕ требуется для прохождения v1**) |
| UT-H (PHASE 1.1) | позиционный handoff ED-21: snapshot-связки, staleness, POSITION_VIEW_*-ветки, policy-сверка |
| UT-I (PHASE 1.1) | BarEvidence ED-23: полный payload/голый anchor/чужой payload/пропущенный open/чужая эпоха |
| UT-J (PHASE 1.2) | Окно исполнения ED-27: квалификация следующего accepted-события; EXECUTION_WINDOW_EXPIRED; INV-17b-негатив (PENDING пережил advance → execution_blocked); окно не потребляется не-accepted/DeliveryFailureNotice; PHASE 1.3: закрытое окно ≠ штатное истечение (INV-20); мульти-инструментальные негативы (ED-28; E-T23(f)/(g)) |
| IT-E | E §9: E-T1…E-T23 (включая TOBL-гейты = E-T11/E-T22/E-T23; **PHASE 1.8:** pre-часть TOBL-H5-1…9 — GATE-2 PRE до реализации; post-часть TOBL-PI-1…4 — GATE-9 POST после реализации) |
| AST | запреты импортов (runtime_orchestration/audit_ledger/manager/_private), запреты I/O/time/random/threads |
| SAFETY | сценарии 1-26 ARCHITECTURE §12 (PHASE 1.1) + §12.4 (PHASE 1.2) + §12.5 (PHASE 1.3/1.4, 28 случаев) + §12.6 (PHASE 1.5, 11 случаев) + §12.7 (PHASE 1.6, 11 случаев) + §12.8 (PHASE 1.8, 8 случаев: сц.51-58 — E4/E2+E4/SESSION_PASSED/SESSION_FAILED; различение ожидаемой блокировки и дефекта согласованности) — сквозная матрица ожиданий |

### 3.2. Негативные обязательства

* Ни один тест не имитирует брокера/сеть/файловую систему в ядре.
* Повторный apply без pre-check → ожидаемый PositionStateError
  [ФАКТ] (негативный тест INV-5).
* Смена execution_config_sha256 при непустом журнале → отказ
  (зеркало PD-17-policy-binding/OD-14 [ФАКТ]).

## 4. Интеграционные гейты приёмки

| Гейт | Критерий | Блокирует |
|---|---|---|
| GATE-1 | **PHASE 1.7: ВЫПОЛНЕН** — ED-1…ED-31 РАТИФИЦИРОВАНЫ владельцем (делегированное техническое решение от 2026-12-05; OWNER_DECISION_MATRIX §2/§3.7); профильные U-1/U-4…U-8/U-11…U-18/U-20/U-21 — RESOLVED; U-9/U-10 — DEFERRED (ратифицировано) | все группы (гейт закрыт ратификацией; PHASE 1.10 актуализация: реализация не стартует до успешного финального архитектурного аудита текущего пакета — H7.5 PHASE 1.9; старт FILL/integration-реализации дополнительно ЗАПРЕЩЁН до фактического прохождения GATE-2 PRE; GATE-9 POST выполняется ТОЛЬКО после реализации и является ОБЯЗАТЕЛЬНЫМ условием интеграционной приёмки) |
| GATE-2 | **(PHASE 1.8: ЯВНО PRE-IMPLEMENTATION GATE — §5 ТЗ PHASE 1.8)** TOBL-H5-1…9 (Pre-implementation proof — E §5.7.1) пройдены **фактическим выполнением тестов**: выполняется ДО реализации H7.5; использует ТОЛЬКО существующие публичные API принятых пакетов; НЕ требует H7.5 VirtualExecutionEngine или его ExecutionJournal; провал блокирует НАЧАЛО FILL/integration-реализации (группы остаются BLOCKED до отдельного решения владельца — B-2); H5 НЕ меняется автоматически (ни при каком исходе гейта); run(batch)-post-pass — альтернативный вариант с ЯВНОЙ failure-semantics E §5.7.3, НЕ автоматически доказанный; U-2 остаётся ОТКРЫТЫМ до фактического выполнения Pre-implementation proof; ни один TOBL не помечается PASSED без реального выполнения; singleton-run equivalence остаётся жёстким гейтом при использовании этого режима (или singleton-run отвергнут и режим пересогласован) | группы E-H (старт FILL/integration-реализации); при провале — BLOCKED-эскалация (U-2/B-2) |
| GATE-9 | **(PHASE 1.8: НОВЫЙ — ЯВНО POST-IMPLEMENTATION INTEGRATION GATE — §5 ТЗ PHASE 1.8; нумерация продолжает GATE-1…GATE-8)** TOBL-PI-1…4 (Post-implementation integration proof — E §5.7.2) пройдены фактическим выполнением тестов: выполняется ТОЛЬКО ПОСЛЕ реализации H7.5; проверяет ФАКТИЧЕСКИЕ ExecutionJournal и PositionJournal; проверяет фактические fill-before-advance, RESET, recovery и сквозное равенство ожидаемым результатам (ARCH §12-§12.8); НЕ является prerequisite для НАЧАЛА реализации (никакая формулировка пакета не требует прохождения TOBL-PI-1…4 до создания H7.5); является ОБЯЗАТЕЛЬНЫМ гейтом интеграционной приёмки — после реализации, перед финальной интеграционной приёмкой | финальная интеграционная приёмка (группа H приёмка); без GATE-9 POST приёмка не завершается |
| GATE-3 | Согласование с VPM: все apply-сценарии FILL-режима не создают ни одного нового VPM-исхода вне принятого контракта (дифф журналов VPM == ожидаемым) | G |
| GATE-4 | Полное ядро/реестры без I/O (AST-гейты); PositionStateSource/провайдер без приватных имён; **PHASE 1.7: AST-гейт импортов сверяется с РАСШИРЕННЫМ whitelist (BOUNDARIES §1.2 — вкл. `PositionTransition`)** | все |
| GATE-5 | Сценарии 1-26 ARCHITECTURE §12 (PHASE 1.1) + §12.4 (PHASE 1.2) + §12.5 (PHASE 1.3/1.4, 28 случаев) + §12.6 (PHASE 1.5, 11 случаев: сц.29-39) + §12.7 (PHASE 1.6, 11 случаев: сц.40-50 — E2/E4 раздельная авторизация/смешанная сессия) + **§12.8 (PHASE 1.8, 8 случаев: сц.51-58 — E4-only/E2+E4/независимый rid/SESSION_PASSED при ожидаемом E4 blocked/SESSION_FAILED при реальном противоречии)** — побитовое соответствие ожиданиям; K2a-сценарии (18-24) — РОВНО по §6.7; API-сценарии §12.6 — verify_continuity() всего журнала/verify_record(record)/границы сессии §3.3.1; E2/E4-сценарии §12.7 — РОВНО по §3.3.1 (двенадцать шагов); EXG-сценарии §12.8 — РОВНО по §4/§4.1 (EXG-5 A/B; семантика EXG_RID_PASSED/SESSION_PASSED); **PHASE 1.7: кардинальность сессии — МАКСИМУМ ОДИН VPM-проход (РОВНО ОДИН при ≥1 E2; НОЛЬ при отсутствии E2) + EXG per-rid результаты §4.1** | H |
| GATE-6 | Кросс-журнальные согласования: EXG-1…EXG-6 идемпотентны; никаких молчаливых «починок»; Outcome-протокол ED-25 инвариантен (INV-15); PHASE 1.4: K2a-ack ТОЛЬКО после РОВНО ОДНОГО глобального vpm.recover() + перепроверки (INV-21/INV-22); ни одного per-order/«профилактического» VPM-прохода; PHASE 1.5: recovery-сессия — РОВНО по девяти шагам §3.3.1 (остановка доставки; завершение только после допустимого исхода каждого незавершённого ордера; возобновление доставки только проверенных экземпляров; повтор в незавершённой сессии — негатив); PHASE 1.6: сессия — РОВНО по ДВЕНАДЦАТИ шагам §3.3.1 (проход авторизован РОВНО E2; при отсутствии E2 проход не выполняется ни при каких E4 — негатив; E4 остаётся EXECUTION_BLOCKED независимо от E2-запущенного технического replay; RECOVERED ≠ доказательство согласованности экземпляров; негатив: fill_applied/fill_voided для E4-ордера из глобального RECOVERED); PHASE 1.7 (исправления 6.1/6.2): кардинальность — МАКСИМУМ ОДИН глобальный VPM-проход на сессию (РОВНО ОДИН при ≥1 E2; РОВНО НОЛЬ при отсутствии E2 независимо от E4; per-ордерный — негатив); per-rid EXG-результаты (EXG_RID_PASSED/EXG_RID_FAILED) фиксируются для КАЖДОГО затронутого rid; общий результат сессии SESSION_PASSED/SESSION_FAILED по §4.1; негатив: возобновление доставки экземпляра без его EXG_RID_PASSED; негатив: трактовка глобального RECOVERED как доказательства согласованности всех rid; **PHASE 1.8 (исправление §4 ТЗ): EXG-5 — разведение (A)/(B) РОВНО по R §4: негатив — ожидаемая блокировка E4 (согласованное сохранённое blocked-состояние) трактуется как EXG_RID_FAILED; негатив — fill_applied/fill_voided/re-apply/re-delivery ResetNotice/отдельный VPM recover для E4; негатив — SESSION_PASSED при EXG_RID_FAILED или при нарушении глобальной целостности; позитив — EXG_RID_PASSED для E4-rid при согласованном blocked-состоянии (доставка при этом НЕ возобновляется); SESSION_FAILED — только при настоящем дефекте (R §4.1)** | F-H |
| GATE-7 | RESET: ни один old-epoch филл не применён после RESET (негативная серия); ни один VOIDED без СОВМЕСТНОГО Outcome-верификации (реестры И PJ — §6.2; PHASE 1.3); никакое безусловное VOIDED FILLED-ордеров (R §5.3; INV-18); окно RESET-пути M6a → Outcome 3 по умолчанию (ED-29) | G |
| GATE-8 | Манифесты поставки пересчитаны; защита принятых файлов подтверждена diff-сверкой | каждая группа |

## 5. Зависимости и блокеры

| Зависимость/блокер | Тип | Статус |
|---|---|---|
| Ратификация ED-1…ED-31 | блокер-старт | **RESOLVED (PHASE 1.7)** — ратифицированы делегированным техническим решением владельца от 2026-12-05 (U-1 закрыт; профильные U-11…U-18/U-20/U-21 RESOLVED) |
| Recovery API precision + границы recovery-сессии (ED-31; PHASE 1.5/1.6) | блокер-групп F/G | **RESOLVED (PHASE 1.7)** (U-21; ED-31 ратифицирован; [ФАКТ]-основа verify-функций journal.py:161-195) |
| H5 singleton-run доказательства (TOBL-H5-1…9 + TOBL-PI-1…4) | блокер-групп E-H | **UNRESOLVED (U-2)** — PHASE 1.7: гейт пере-собран (Pre-implementation proof без H7.5-движка + Post-implementation integration proof); **PHASE 1.8: гейты ЯВНО разведены — GATE-2 PRE (TOBL-H5-1…9; ДО реализации; провал блокирует СТАРТ FILL/integration-реализации; H5 не меняется автоматически) и GATE-9 POST (TOBL-PI-1…4; ПОСЛЕ реализации; обязательный гейт интеграционной приёмки; НЕ prerequisite старта реализации)**; тесты фактически НЕ выполнялись; ни один TOBL не PASSED; провал GATE-2 PRE → B-2 BLOCKED |
| Окно исполнения (ED-27) | блокер-групп E | **RESOLVED (PHASE 1.7)** (U-17) |
| PositionView handoff (ED-21) | блокер-групп E | **RESOLVED (PHASE 1.7)** (U-11) |
| Recovery input-resolution (ED-22) | блокер-групп F | **RESOLVED (PHASE 1.7)** (U-12) |
| RESET/K2 Outcome-протокол (ED-25) | блокер-групп G | **RESOLVED (PHASE 1.7)** (U-15) |
| K2a-реконструкция ДО ack (ED-30) | блокер-групп F | **RESOLVED (PHASE 1.7)** (U-20); INV-21 — действующая норма |
| M6a recover()-альтернатива (ED-29 дополнен; TOBL-R1(b)) | опциональная альтернатива группы G | **DEFERRED за пределы v1 (PHASE 1.7)** — ED-29 ратифицирован в редакции умолчания: Outcome 3 — единственное поведение v1; ни re-delivery (TOBL-R1(a)), ни reconstruction (TOBL-R1(b)) НЕ разрешены в v1 (U-19 закрыт) |
| BarEvidence (ED-23) / price-time (ED-24) | блокер-групп E | **RESOLVED (PHASE 1.7)** (U-13/U-14: ратифицирован EVENT_TIME_ABSENT_DECLARED — price_time=None; time_policy=EVENT_TIME_ABSENT_DECLARED; price_policy_version фиксирует выбор) |
| Композиционный контракт мульти-инструментальности (ED-28) | блокер-групп E (мульти-инструментальные негативы) | **RESOLVED (PHASE 1.7)** (U-18: один instrument_id на rid; мульти-инструментальный FILL в одном rid — [БЛОКИРОВАНО]; multi-slot selector DEFERRED (U-9); >1 открытых слотов → fail-closed POSITION_VIEW_AMBIGUOUS) |
| Окно append-before-state RESET-пути VPM (ED-29) | блокер-групп G | **RESOLVED (PHASE 1.7)** (U-19: Outcome 3 — единственное поведение v1; альтернативы DEFERRED) |
| Skip vs cancel не-accepted событий (ED-6/U-4) | параметр v1 | **RESOLVED (PHASE 1.7)** — skip подтверждён; причина ELIGIBLE_BAR_NOT_PROCESSED удалена из CANCELLATION_REASONS (неиспользуемая) |
| Provider retries (ED-8/U-5) | параметр v1 | **RESOLVED (PHASE 1.7)** — НОЛЬ повторных вызовов provider; явный отказ → отмена; неожиданное исключение → execution_evaluation_error + fail-closed |
| Приостановка H6 (ED-17/U-6) | параметр v1 | **RESOLVED (PHASE 1.7)** — уже созданные ордера продолжают действовать; новых нет; VPM advance по принятым событиям продолжается |
| execution_enabled / ExecutionConfig (ED-18/U-7) | параметр v1 | **RESOLVED (PHASE 1.7)** — обязательное поле immutable ExecutionConfig от composition root; умолчание False; никаких env-переменных/Telegram toggles/скрытого разрешения; смена config identity при непустом EJ запрещена |
| Wall-clock expiry pending-ордеров (U-10) | параметр v1 | **DEFERRED (PHASE 1.7)** — вне v1; никаких системных часов в ядре |
| Принятые публичные API (VPM/Reader/Risk/Interpreter/validators) | готово [ФАКТ] | базлайн `9045939…` (дерево принятых файлов идентично на `9d7bcaf…`) |
| H7.4-фаза активации EXECUTION | отложенная зависимость (после приёмки H.7.5) | **DEFERRED — отдельная будущая фаза (PHASE 1.7 U-8 ратифицировано как отложенное)** |
| H7.6 персистентность | отложенная (durable restart) | вне v1 |

## 6. Трассируемая матрица (требование → документ/раздел → будущие тесты)

**(PHASE 1.9)** Подразделы §6.2-§6.8 — исторические трассировки
корректировок PHASE 1.1-1.8: их колонки «Блокер до ратификации» и
статусы «[ПРЕДЛОЖЕНИЕ]/BLOCKED» отражают положение на момент
соответствующей фазы и superseded ратификацией PHASE 1.7
(ED-1…ED-31 РАТИФИЦИРОВАНЫ; U-1/U-4…U-8/U-11…U-18/U-20/U-21 —
RESOLVED; U-9/U-10 — DEFERRED; U-19 — RESOLVED; актуальные нормы
ED-29/группы G — §1, актуальные статусы зависимостей — §5).

### 6.1. Требования PHASE 1

| # | Требование задания | Раздел(ы) пакета | Будущие тесты |
|---|---|---|---|
| 1 | §3 назначение/запреты H.7.5 | ARCHITECTURE §1; BOUNDARIES §6/§7 | AST; SAFETY |
| 2 | §6.1 permission (N-12; default disabled; EXECUTION_NOT_PERMITTED наблюдаем) | ARCHITECTURE §2; OWNER_MATRIX ED-18 | UT-D; E-T16; сценарий 21 |
| 3 | §6.2 закрытый автомат | LIFECYCLE §1-§2; ED-3 | UT-D; L-серия; сценарии 20-26 |
| 4 | §6.3 кардинальность + обоснование | LIFECYCLE §5; ED-5 | UT-D; сценарий 26 |
| 5 | §6.4 quantity/direction/side | ARCHITECTURE §4.3/§4.5/§4.7; ED-2/ED-9/ED-21 | UT-E/UT-H; E-T2/E-T3 |
| 6 | §6.5 ExecutionPrice/NEXT_BAR_OPEN/fallback-запреты | PRICE §1-§5; ED-6/ED-7/ED-8 | UT-E/UT-I; E-T12/E-T13/E-T20; сценарии 22-25 |
| 7 | §6.6 порядок S/T; watermark; гипотеза H5 | EVENT_ORDERING §1-§5; ED-15/ED-16/ED-26 | IT-E: E-T1/E-T4/E-T7/E-T11/E-T22; сценарий 16 |
| 8 | §6.7 ExecutionJournal; раздельные хеши; будущий API H7.4 | ARCHITECTURE §8; ED-13/ED-14 | UT-C; GATE-6 |
| 9 | §6.8 протокол двух журналов/recovery/якоря | RECOVERY §1-§4, §8; ED-10/ED-11/ED-22 | UT-F; E-T10/E-T18; сценарии 10-15 |
| 10 | §6.9 RESET | RECOVERY §5-§7; ED-12/ED-25 | UT-G; E-T9/E-T19/E-T21; сценарии 14-19 |
| 11 | §6.10 интеграция H7.4 (без активации) | ARCHITECTURE §11; ED-14 | GATE-6; U-8 |
| 12 | §11 сценарии 1-26 | ARCHITECTURE §12 (полная матрица) | SAFETY-серия |
| 13 | §13-§14 трассировка/терминология | ARCHITECTURE §15; настоящая §6 | кросс-док проверка поставки |
| 14 | §5 инспекция контрактов (H6.2/H7.2.5/H7.3.1/H7.4/H5/H7.0) | все документы, ссылки [ФАКТ] с путями/строками | ревью владельца |

### 6.2. Корректировки PHASE 1.1 (§4-§9 задания)

| Корректировка | Раздел(ы) пакета | Будущие тесты | Блокер до ратификации |
|---|---|---|---|
| A — PositionView handoff | ARCH §4.7; BOUNDARIES §1.2/§2.1/§3; OWNER ED-21/U-11 | UT-H; E-T17; сценарии 1-9 | U-11 (группа E) |
| B — Recovery input-resolution | RECOVERY §8; OWNER ED-22/U-12 | UT-F; E-T18; сценарии 10-13 | U-12 (группа F) |
| C — RESET/K2 три исхода | RECOVERY §5.1-§5.2, §6-§7; LIFECYCLE §1.3/§2.1/§7; OWNER ED-25/U-15 | UT-G; E-T19/E-T21; сценарии 14-19 | U-15 (группа G) |
| D — BarEvidence handoff | PRICE §1.2/§1.4; E §3 шаг 2; OWNER ED-23/U-13 | UT-I; E-T20; сценарии 22-24 | U-13 (группа E) |
| price-time unresolved | PRICE §7 (six-notions §7.1; PHASE 1.2: §7.3 последствие нератификации); OWNER ED-24/U-14 (PHASE 1.2: ED-7 скоуплен) | E-T20-ветка; сценарий 25 (PHASE 1.1)/9-10 (PHASE 1.2) | U-14 (группа E) |
| H5 singleton-run жёсткий гейт | E §5 (TOBL-H5-1…8; PHASE 1.2: §5.8 + TOBL-H5-9); OWNER ED-26/U-2/U-16/B-2 | E-T11/E-T22; сценарий 16 (PHASE 1.1)/19-20 (PHASE 1.2) | U-2/B-2 (группа H) |

### 6.3. Корректировки PHASE 1.2 (§3-§7 задания PHASE 1.2)

| Корректировка | Раздел(ы) пакета | Будущие тесты | Блокер до ратификации |
|---|---|---|---|
| A — event ordering/watermark (окно исполнения) | E §1.2-§1.3/§3.1/§3.1.1/§5.7-§5.8/§8; P §2.2/§4; L §1.1/§1.2/§4/§6 п.4; ARCH §7/§8.2/§12.3/§12.4/§13 INV-17/§14/§15; BOUNDARIES §3; OWNER ED-27/U-17 | UT-E/UT-J; E-T6 (переписан)/E-T23; ARCH §12.4 сценарии 1-3/8/24 | U-17 (группа E) |
| B — price-time consistency (ED-7/ED-24) | PRICE §2.3/§7.3; OWNER ED-7 (скоуплен)/ED-24/U-14; ARCH §12.4 сц.9-10 | E-T20-ветка; ARCH §12.4 сценарии 9-10 | U-14 (группа E) |
| C — RESET/K2 consistency (R §5.3 + crash matrix) | R §2.1/§3.2/§5.3/§5.4/§6.6; L §1.3; ARCH §10/§13 INV-18; OWNER ED-25/U-15 | UT-G; E-T9/E-T19/E-T21; ARCH §12.4 сценарии 11-18 | U-15 (группа G) |
| D — cross-document consistency + scenario matrix | все 9 документов; ARCH §12.4 (новая матрица 26 случаев) | SAFETY; GATE-5 | — (согласованность, не ратификация) |
| H5 gate расширение | E §5.8 (TOBL-H5-9); OWNER ED-26 (расширен)/U-2 | E-T11/E-T23(d) | U-2/U-16/B-2 (группа H) |

Покрытие сценариев PHASE 1.1 (ARCH §12): 1→E-T1; 2→UT-H/сц.2; 3→E-T3;
4→UT-H/сц.4; 5→UT-H/сц.5; 6→UT-H/сц.6; 7→UT-H/сц.7; 8→UT-E/сц.8;
9→UT-E/сц.9; 10-13→UT-F/E-T18; 14→R §3.2; 15→UT-F/E-T19; 16→UT-G/
E-T19; 17→UT-G §7.1; 18→UT-G §7.2/E-T21; 19→UT-G §6.2; 20→DC-6;
21→E-T16; 22→UT-I/E-T20; 23→UT-I/E-T20; 24→UT-I/E-T20; 25→ED-24
(до ратификации не активируется); 26→LIFECYCLE §3.

Покрытие сценариев PHASE 1.2 (ARCH §12.4): 1→E-T1/E-T23(a);
2→E-T23(b); 3→E-T23(c); 4/21→E-T8; 5→E-T20/UT-I; 6/7→UT-I/E-T20;
8→UT-J/E-T7; 9/10→P §7.3/ED-24 (до ратификации не активируются);
11→UT-G/E-T9; 12→UT-G/E-T19; 13→UT-F/E-T10; 14→UT-G/E-T19;
15→UT-G; 16→UT-G/E-T19 (Outcome 3); 17→UT-G (Outcome 3);
18→UT-F (UNRECOVERED); 19→E-T11 (TOBL-H5-1/5/7); 20→E-T11
(TOBL-H5-6; §5.6 п.4); 22/23→LIFECYCLE §3 (ED-4); 24→E-§4
(DeliveryFailureNotice; audit-only); 25→UT-H; 26→UT-H/§4.7.6.

### 6.4. Корректировки PHASE 1.3 (§3-§8 задания PHASE 1.3)

| Корректировка | Раздел(ы) пакета | Будущие тесты | Блокер до ратификации |
|---|---|---|---|
| A — multi-instrument / execution-window contradiction | E §1.2 (скоуп окна)/§1.4 (новая — анализ мульти-инструментальности)/§6.2 (пере-формулирован)/§9 (E-T5 переписан, E-T23(f)/(g)); L §1.1 (PENDING-скоуп)/§1.2 (≤1 outstanding на rid)/§5 п.6 (пере-формулирован)/Slot-примечание; ARCH §7 (INV-19-буллет)/§12.5 сц.2-5/§13 INV-19/§14/§15; BOUNDARIES §5 F-A1/§7; OWNER ED-5/ED-27/ED-28/U-18 | UT-E/UT-J; E-T5/E-T8/E-T23(f)/(g); ARCH §12.5 сц.2-5 | U-18 (группа E); мульти-инструментальный FILL в одном rid — [БЛОКИРОВАНО] (Outcome B) |
| B — closed watermark is not a normal cancellation | E §1.2 (INV-17b-зеркало)/§3.1 шаг 2.0-б/§3.1.1/§8; L §1.2 (строка заморозки PENDING)/§4 (скоуп EXECUTION_WINDOW_EXPIRED)/§6 п.4; ARCH §7 (INV-20-буллет)/§12.4 сц.8/§12.5 сц.6-7/§13 INV-20/§14/§15; R §3.2 (различение)/§9 п.13; OWNER ED-27/U-17 | UT-E/UT-J; E-T23(e); ARCH §12.5 сц.6-7 | U-17 (группа E); fail-closed исход действует и без ратификации ([ФАКТ guard 3]) |
| C — VPM append-before-state failure window | R §1.1/§2 (K2a)/§2.1 (M3a2/M2b/M1a/M3b/M6a)/§3.2 (пере-формулирован)/§6.1/§6.2 (шести-состояный протокол)/§6.4/§6.5/§6.6/§7.1/§7.4/§9 п.14; L §1.3/§2.1/§7 (fill_voided/blocked); ARCH §9/§10/§12.2 сц.14/14a/19/§12.4 сц.13/§12.5 сц.8-11/§13 INV-15/§15; BOUNDARIES §2.1; OWNER ED-25/ED-29/U-15/U-19 | UT-F/UT-G; E-T9/E-T10/E-T19; ARCH §12.5 сц.8-11 | U-15/U-19 (группы F/G); Outcome 3 для E4/E6 действует по умолчанию |
| D — in-memory journal and process-restart language | R §6.1 (пере-формулирован)/§7 (заголовок)/§7.3 (переименован; L1/L2/L3)/§10.2 (новая); E §9 (E-T21 переименован); ARCH §9/§12.5 сц.14-16/§14/§15; OWNER §3.3 | UT-F; E-T21 (переименован); ARCH §12.5 сц.14-16 | U-12 (L2-часть группы F); L3 — [ОТЛОЖЕНО/DEFERRED] H7.6 |
| Cross-document consistency (все 9 файлов) | все документы пакета; ARCH §12.5 (новая матрица 17 случаев; 28 в PHASE 1.4); OWNER §3.3/§3.4; ROADMAP §1/§3.1/§4/§5/§6.4-§6.5 | SAFETY; GATE-5 | — (согласованность, не ратификация) |

### 6.5. Корректировки PHASE 1.4 (§3-§7 задания PHASE 1.4 — VPM recovery corrections)

| Корректировка | Раздел(ы) пакета | Будущие тесты | Блокер до ратификации |
|---|---|---|---|
| A — K2a MUST reconstruct VPM state before ack | R §1.1 (PHASE 1.4-буллет)/§2 (K2a)/§2.1 (M3a2/M3b)/§3.2 (шаг 3-бис)/§6.2 (E2-строка)/§6.3 (две ветви)/§6.7 (новая — РОВНО семь шагов)/§6.5/§9 п.15; E §3.3 (предусловие E2); L §2.2 (PHASE 1.4-буллет); ARCH §9/§12.2 сц.14a/§12.5 сц.8/10/18-21/§13 INV-21/§15; BOUNDARIES §2.1 (recover()-строка); OWNER ED-30/U-20/§3.4 | UT-F/UT-G; E-T24(a)-(d); E-T10; ARCH §12.5 сц.18-21 | U-20 (группа F); до ратификации НИ ОДНОГО ack в E2 (INV-21 — норма проекта) |
| B — recovery scope and invocation cardinality | R §3.1 п.5 (номенклатура)/§3.3 (новая — скоуп/кардинальность/завершение/прерывание)/§7.3/§10.2; ARCH §12.5 сц.22-24/§13 INV-22; E §9 E-T26; BOUNDARIES §2.1; OWNER ED-30/U-20/§3.4 | UT-F; E-T24(e)-(g)/E-T26; ARCH §12.5 сц.22-24 | U-20 (группа F) |
| C — RESET and M6a | R §2.1 M6a/§6.2 E4/§7.4/§7.5 (новая — recover()-альтернатива)/§9 п.14; ARCH §10/§12.5 сц.25-26; OWNER ED-29 (дополнен)/U-19/§3.4 | UT-G; E-T25; TOBL-R1(b); ARCH §12.5 сц.25-26 | U-19 (группа G); умолчание Outcome 3 действует без ратификации |
| D — six-state evidence table | R §6.2 (расширенная таблица — 8 колонок)/§6.3/§6.5; ARCH §12.5; OWNER ED-25/ED-30/§3.4 | UT-F/UT-G; E-T19/E-T24; GATE-5 | U-15 + U-20 |

### 6.6. Корректировки PHASE 1.5 (§3-§7 задания PHASE 1.5 — Recovery API precision and session boundaries)

| Корректировка | Раздел(ы) пакета | Будущие тесты | Блокер до ратификации |
|---|---|---|---|
| A — точная семантика verify_continuity()/verify_record(record) | R §3.3 п.2 (контракт метода)/§6.2 (источники доказательства)/§6.7 шаг 2 (нормативная последовательность)/§9 п.15; ARCH §8.3/§9/§12.6 сц.29-31/§13 INV-21/§15; BOUNDARIES §2.1 (PositionJournal-строка); L §2.2; E §3.3; OWNER ED-31/U-21 | UT-C/UT-F (API-сигнатуры: verify_continuity() без аргументов — весь журнал; verify_record(record) — одна запись); E-T27(a)-(c); ARCH §12.6 сц.29-31 | U-21 (группа F); [ФАКТ]-основа journal.py:161-195 пере-верифицирована на 102c9c39… |
| B — формальное определение recovery-сессии | R §3.3.1 (новая — определение/девять шагов/запреты/прерванная сессия)/§3.3 п.5 (порядок дополнен); ARCH §9/§12.6 сц.32-33/36-38/§13 INV-22/§15 (Recovery-сессия пере-формулирован); BOUNDARIES §2.1 (recover()-строка); E §3.3/§9 E-T27(d)-(e); OWNER ED-31/U-21 | UT-F; E-T26 (дополнен)/E-T27(d)-(e); GATE-6 (сессия по девяти шагам); ARCH §12.6 сц.32-33/36-38 | U-21 (группа F) |
| C — уточнение E1 при неудачном VPM-recovery | R §6.4 (условие (г) — полное независимое PJ-доказательство)/§6.5/§9 п.15; ARCH §12.5 сц.27 (уточнён)/§12.6 сц.34-35; E §3.3/§9 E-T27(f); OWNER ED-31/U-21 | UT-F; E-T24(b) (дополнен E1-гейтом)/E-T27(f)-(g); ARCH §12.6 сц.34-35 | U-21 (группа F); Outcome 3 для E6 действует без ратификации |
| D — кросс-документная согласованность | все семь документов пакета (базлайн-ссылки → 102c9c39…; формулировки API сверены с реальным публичным API); SHA256_MANIFEST | GATE-5/§8; SAFETY | — (согласованность, не ратификация) |

### 6.7. Корректировки PHASE 1.6 (§3-§11 задания PHASE 1.6 — E2/E4 recovery session consistency)

| Корректировка | Раздел(ы) пакета | Будущие тесты | Блокер до ратификации |
|---|---|---|---|
| A — раздельная авторизация E2 и E4 | R §3.3 п.3/п.5(iv)/§3.3.1 шаги 6-7 (проход ТОЛЬКО при ≥1 E2; при отсутствии E2 проход не выполняется ни при каких E4)/§6.2 (легенда колонки; строки E3/E4)/§6.5/§7.4/§7.5/§9 п.14; ARCH §9/§12.5 сц.23/§12.7 сц.42-47/§13 INV-22/§15 (Recovery-сессия; M6a; Три уровня авторизации); BOUNDARIES §2.1 (recover()-строка; «Чего H.7.5 НЕ делает»); E §9 E-T28; OWNER ED-29 (уточнён)/U-19/§3.6 | UT-F; E-T26/E-T28; GATE-6 (негатив: проход по E4-только детекции); ARCH §12.7 сц.42-43 | ED-29 умолчание Outcome 3 действует без ратификации (U-19); E4 НЕ авторизует проход |
| B — порядок сессии РОВНО двенадцать шагов | R §3.3.1 (пере-писан: определение/двенадцать шагов/запреты/повторный проход/прерванная сессия); ARCH §9/§12.6 сц.32/36/37 (шаг-ссылки обновлены)/§12.7 сц.40-41/48-50/§13 INV-22/§15; BOUNDARIES §2.1; E §3.3/E-T28; ROADMAP группа F/GATE-5/GATE-6; OWNER ED-31(B) (дополнен)/U-21/§3.6 | UT-F; E-T27(d)-(e)/E-T28; GATE-5/§12.7; GATE-6 | U-21 (группа F); INV-22 — норма проекта с Outcome 3-фоллбэком |
| C — смешанная сессия E2+E4 и RECOVERED ≠ доказательство согласованности | R §3.3.1 шаги 8-10/§3.3 п.1/§6.2 E4/§6.5/§7.5/§9 п.14; ARCH §9/§12.7 сц.44-47/§15 (Три уровня авторизации восстановления); BOUNDARIES §2.1; E §9 E-T28; OWNER ED-29 (уточнён)/ED-30/U-19/U-20/§3.6 | UT-F/UT-G; E-T28; GATE-6 (негатив: fill_applied/fill_voided для E4-ордера из глобального RECOVERED); ARCH §12.7 сц.44-47 | ED-29 умолчание действует без ратификации (U-19); RECOVERED ≠ RECOVERY_CONSISTENCY_PASSED [ФАКТ manager.py:274-279] |
| D — кросс-документная согласованность | все семь документов пакета (базлайн-ссылки → d7056498…; все формулировки E2/E4/vpm.recover()/recovery session/ED-29/TOBL-R1/RECOVERED/EXECUTION_BLOCKED сверены; «детекция E2/E4» → «детекция E2» в нормативных местах); SHA256_MANIFEST | GATE-5/§8; SAFETY | — (согласованность, не ратификация) |

### 6.8. Корректировки PHASE 1.7 (§6-§10 задания PHASE 1.7 — OWNER RATIFICATION & FINAL ARCHITECTURE CONSISTENCY)

| Корректировка | Раздел(ы) пакета | Будущие тесты | Статус |
|---|---|---|---|
| A — ратификация ED-1…ED-31 | OWNER §2 (все ED РАТИФИЦИРОВАНЫ)/§3 (U-статусы)/§3.7; все документы (заголовки/статус-блоки) | — | ратификация владельца (делегированное техническое решение 2026-12-05); реализация по-прежнему не стартует до аудита |
| B — U-4…U-10 | OWNER §3 (U-4…U-10)/§3.7; L §4 (удаление ELIGIBLE_BAR_NOT_PROCESSED); P §1.3 (ноль retries); E §7 (ED-17); ARCH §2 (execution_enabled U-7); ARCH §4.7.7/§14 (multi-slot U-9/U-10) | UT-E/UT-G/UT-H (план) | RESOLVED/DEFERRED согласно ТЗ |
| C — recovery cardinality (6.1) | R §3.3 п.1/§3.3 п.3/§3.3.1 (определение/кардинальность)/§6.7 шаг 3/§2 K2a/§2.1 M3a2; B §2.1; ROADMAP GATE-5/6; ARCH §12.6 сц.32/§12.7 сц.40/48/§13 INV-22/§15 | UT-F; E-T26/E-T27/E-T28 (негативы кардинальности) | норма пакета (устранено противоречие «РОВНО ОДИН vs ноль») |
| D — E2/E4 + EXG per-rid (6.2) | R §4.1 (новый — EXG_RID_PASSED/EXG_RID_FAILED; SESSION_PASSED/SESSION_FAILED)/§6.2 E4/§6.5/§7.4/§7.5/§9 п.14; ROADMAP GATE-6; ARCH §12.7/§15 (глоссарий) | UT-F; E-T28 (расширен: негативы per-rid/session результата) | норма пакета |
| E — reset_state (6.3) | B §3 (blueprint recover() без параметра); ROADMAP §2.2; R §7.3-контекст | UT-F (API-сигнатура) | удалено; внешний источник состояния НЕ вводится |
| F — PositionTransition import (6.4) | B §1.2/§2.1; ROADMAP §2.2/§6.8/GATE-4; OWNER ED-19 | AST-гейт (сверка whitelist) | добавлено (ED-19 расширен) |
| G — PositionView/multi-slot (6.5) | B §5 F-A1; L §5 Slot-примечание; E §1.4/§6.2; ARCH §4.7.7/§7/§12.5 сц.4/§13 INV-19/§14/§15 | UT-H/UT-E (негативы multi-slot) | ED-21/ED-28 ратифицированы; U-9 DEFERRED |
| H — H5 TOBL без круговой зависимости (§7 ТЗ) | E §5.7.1 (Pre-implementation proof)/§5.7.2 (Post-implementation integration proof)/§5.7.3 (failure-semantics run(batch)-post-pass); ROADMAP GATE-2/§5; B §7 | E-T11/E-T22/E-T23 (разделены на pre/post) | гейт пере-собран; ни один TOBL не PASSED без фактического выполнения |
| I — финальная междокументная сверка (§8 ТЗ) | все 8 документов; SHA256_MANIFEST (базлайн → 9d7bcaf…) | GATE-5; кросс-док проверка поставки | согласованность; исторические блоки сохранены |

### 6.9. Корректировки PHASE 1.8 (§3-§9 задания PHASE 1.8 — FINAL EXG / ED-19 / IMPLEMENTATION GATE CONSISTENCY)

| Корректировка | Раздел(ы) пакета | Будущие тесты | Статус |
|---|---|---|---|
| A — ED-19 синхронизация (§3 ТЗ) | OWNER §2 (строка ED-19 — дословно с B §1.2: восемь позиций вкл. PositionView/PortfolioView/PositionTransition; запрет manager сохранён)/§3.7/§3.8; сверка действующих ссылок на ED-19 в B §1.2/§2.1/§3, ARCH §4.7/§15, E §3.3, R §1.2, настоящий §2.2/GATE-4/§6.8; SHA256_MANIFEST | AST-гейт (сверка whitelist РОВНО по OWNER §2 ED-19 == B §1.2) | выполнено (синхронизация формулировки; содержание ратифицированного ED-19 не меняется) |
| B — EXG-5 A/B для E4 (§4.1 ТЗ) | R §4 (EXG-5 пере-сформулирован: (A) обычный незавершённый K1/K2 — разрешение только через определённый recovery-протокол; (B) E4 — Outcome 3 EXECUTION_BLOCKED как ДОПУСТИМЫЙ ТЕРМИНАЛЬНЫЙ fail-closed исход: сохранение незавершённых записей EJ/PJ; НИ fill_applied, НИ fill_voided, НИ повторного apply, НИ повторной доставки ResetNotice, НИ отдельного VPM recover; E2-запущенный replay НЕ авторизует; execution_blocked с причиной и якорями; доставка rid НЕ возобновляется)/§3.3.1 шаг 12 (остаток «до ратификации ED-29» помечен superseded — ED-29 ратифицирован PHASE 1.7)/§9 (ожидаемая блокировка vs дефект); OWNER §3.8; ARCH §9/§12.8 | UT-F; E-T28 (негативы EXG-5(B)); GATE-6 | выполнено (противоречие §4 vs §4.1 устранено) |
| C — EXG_RID_PASSED/SESSION_PASSED/SESSION_FAILED (§4.2-§4.3 ТЗ) | R §4.1 (семантика EXG_RID_PASSED: НЕ означает исполнения всех ордеров/применения всех филлов/восстановления E4/разрешения доставки E4; E4-rid может быть EXG_RID_PASSED как доказательство согласованности сохранённого blocked-состояния; EXG_RID_FAILED — только настоящий дефект; SESSION_PASSED условия (i)-(vi) вкл. (v) E4 сохранён без ложного завершения; SESSION_FAILED — только настоящий дефект; правило возобновления при SESSION_FAILED; смешанная сессия описана явно; при дефекте глобальной целостности частичного возобновления нет); OWNER §3.8; ARCH §9/§15 (глоссарий) | UT-F; E-T28 (расширен); GATE-6 | выполнено (новых journal kind'ов нет — N-20) |
| D — GATE-2 PRE / GATE-9 POST (§5 ТЗ) | настоящий §4 (GATE-2 пере-озаглавлен PRE-IMPLEMENTATION GATE; GATE-9 добавлен POST-IMPLEMENTATION INTEGRATION GATE; явные критерии: до/после реализации; фактические EJ/PJ только в POST; GATE-9 НЕ prerequisite старта реализации)/§5 (строка H5-гейта)/§3.1 (IT-E); E §5.7 (заголовок и вводный блок — два гейта)/§9 (E-T11); OWNER U-2/§3.7/§3.8; B §7 | E-T11/E-T22/E-T23 (pre-часть); TOBL-PI-1…4 (post-часть) | выполнено (никаких формулировок «TOBL-PI до создания H7.5» не осталось; GATE-9 использован вместо GATE-2A/2B — существующая нумерация позволяет) |
| E — сценарная матрица E4/E2+E4 (§4.4 ТЗ) | ARCH §12.8 (новая — 8 случаев сц.51-58: E4-only Outcome 3; E4-only EXG-5 принимает ожидаемую блокировку; E2+E4 E2 успешен E4 заблокирован; E2+E4 независимый третий rid проходит EXG; E2+E4 настоящий дефект EXG одного rid; E2+E4 глобальный дефект PositionJournal; SESSION_PASSED с ожидаемым E4 blocked; SESSION_FAILED при реальном противоречии E4/PJ); настоящий §3.1 (SAFETY)/GATE-5 | SAFETY; E-T28; GATE-5 | выполнено (различение ожидаемой блокировки и дефекта согласованности) |
| F — междокументная сверка (§6 ТЗ) | все изменённые документы (OWNER/B §1.2/R/ARCH/ROADMAP/E/SHA256_MANIFEST); поиск по PositionTransition, ED-19, EXG-5, EXG_RID_PASSED, EXG_RID_FAILED, SESSION_PASSED, SESSION_FAILED, E4, TOBL-H5, TOBL-PI, GATE-2, GATE-9; исторические блоки PHASE 1–1.7 сохранены с явными superseded-метками | GATE-5; кросс-док проверка поставки | выполнено |

Итоговый статус пакета PHASE 1.10: **READY FOR FINAL ARCHITECTURE AUDIT — H7.5 PHASE 1.10**. Настоящий статус НЕ разрешает реализацию Python: решение о переходе к реализации принимает владелец после независимого аудита пакета (финальный архитектурный аудит текущего пакета — H7.5 PHASE 1.9; пакет PHASE 1.10 — только документальная актуализация указателя финального архитектурного аудита в GATE-1/U-1).
