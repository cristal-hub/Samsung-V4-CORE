# SAMSUNG V4 — STAGE H.7.3.4.2
# README — VIRTUAL POSITION MANAGER: RESET / SNAPSHOT-RESTORE / VPM RECOVERY CONSISTENCY (RESEARCH ONLY)

**Дата:** 2026-12-03 (стадия H.7.3.4.2 — Final Targeted Documentation
Correction & Delivery Recovery; финальная полировка H.7.3.4.2.1:
актуализация README и маркировки PUBLIC_API §6.5 — НЕ новая
архитектурная стадия, НЕ пересмотр H.7.3, НЕ отдельная реализация VPM;
DOCUMENTATION ONLY — ноль кода, ноль тестов). Линия документальной
стадии: H.7.3.4 — исходная архитектурная база; H.7.3.4.1 и H.7.3.4.2 —
последовательные корректирующие редакции; H.7.3.4.2 — последняя
документальная коррекция (H.7.3.4.2.1 — её финальная полировка).
Интеграции владельцем побайтово: H.7.3.4.1 → коммит d9aa32e (коммит
2994634 идентичен H.7.3.4), H.7.3.4.2 → коммит d251e39.
H.7.3.4.1 (закрытие четырёх замечаний аудита H.7.3.4): C1 трасса
restore/START/ACTIVE — restore НЕ активирует экземпляр, явный start()
обязателен; C2 CHANGE_REPORT; C3 PUBLIC_API; C4 согласованность.
H.7.3.4.2: TRACE ред. 3 — каноническая последовательность (шаги 11-13
разделены) и полный перечень fail-closed сценариев; PUBLIC_API §6.5
усилен. Стадия H.7.3.4 (исходная база): правило «первое событие
эпохи == ResetNotice.state_version_after + 2» ОГРАНИЧЕНО сценарием A
(обычный RESET без snapshot-восстановления); для сценария B (snapshot
после нескольких событий новой эпохи) введён протокол согласования
трёх состояний (H3 restored state / VPM recover() из PositionJournal /
event stream): следующее событие == K+1 от ВОССТАНОВЛЕННОГО
подтверждённого watermark при строгом равенстве K == J (гейт
RECOVERY_CONSISTENCY C-1…C-10); 16 fail-closed сценариев (R1…R16);
разделение ответственности H3 snapshot ↔ VPM journal; advance/apply и
fees из H.7.3.3 — без регрессий (NO CHANGE). Решения PD-1…PD-20
сохранены).
**Стадия:** H.7.3 — Virtual Position Manager (VPM) — архитектура
H.7.3.4, DOCUMENTATION ONLY / RESEARCH ONLY.
**Тип стадии:** RESEARCH ONLY / ARCHITECTURE ONLY. Реализация кода
запрещена. В поставке — ТОЛЬКО документы (ноль файлов кода, ноль
тестов); код и тесты реализации VPM не создавались.
**Базы (строго разделены):** исходная архитектурная база H.7.3.4:
коммит `0d31d474607f50c91c62e84302e3dee17f7d37d0` (проверено: =
b8d7314 + ровно 23 файла — 18 изменённых + 5 новых, загруженных
владельцем; других изменений нет); предыдущая версия H.7.3.3: коммит
`b8d7314d3ba01ba9b75c13edab6058009bc73b7f`; последняя документальная
редакция H.7.3.4.2: коммит
`d251e39cad09c2c25d4ed2d918d48f2cea70f960` (интеграция поставки
H.7.3.4.2 побайтово); фактическая база текущей микро-коррекции
H.7.3.4.2.1: актуальный HEAD на момент начала работы —
`d251e39cad09c2c25d4ed2d918d48f2cea70f960` (более новых коммитов
нет; проверено fetch'ем). База исходной архитектуры H.7.3.4 НЕ
смешивается с базой последнего ZIP.
**Архитектурная основа (проверена по фактическому коду, [ФАКТ]):**
H.6.2+H.6.2.1, H.5, H.6, H.7.0, H.7.1, H.7.2.3. Пакет `risk_gate/`
ещё не реализован [ФАКТ] — реализация H.7.3 стартует после H.7.2.

## 0. Статус решений и коррекций

**Все PD-1…PD-20 — RESOLVED и СОХРАНЕНЫ** (H.7.3.2/H.7.3.3 не
пересматривают решения — см. `H7_3_2_OWNER_DECISION_RESOLUTION.md`
(историческая) и `H7_3_3_CORRECTION_REPORT.md`). Итог четырёх
коррекций H.7.3.3:

1. **CORRECTION-1 (PD-20, baseline новой эпохи):** якорная модель —
   `reset_version_anchor = ResetNotice.state_version_after` (версия
   САМОГО СБРОСА); первое ОБЫЧНОЕ событие новой эпохи ==
   **state_version_after + 2** РОВНО — доказано фактическим кодом
   H.3/H.5 (RESET→initialize — единственный выход; initialize
   потребляет ещё +1 при сохранении эпохи), тестами принятых стадий
   (test_b_lifecycle.py, test_f_event_loop.py) и динамической
   трассировкой (`H7_3_3_RESET_VERSION_TRACE.md`); подтверждено как
   "OPEN" до первого события; для начальной эпохи — first-observation
   с нижней границей v ≥ 2 (зависимость bootstrap задокументирована);
   BASELINE_UNRESOLVED (fail-closed) сохранён; смежность эпох +1.
2. **CORRECTION-2 (единый порядок advance/context/apply):**
   advance(S) ДО построения контекста; confirmed ==
   (S.stream_epoch, S.state_version_after) РОВНО везде; applied
   продвигается ТОЛЬКО успешным state-changing apply, ровно один
   раз; advance — единственный канал подтверждения; повтор —
   идемпотентный no-op; матрица 12 сценариев
   (`H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX.md`).
3. **CORRECTION-3 (fees):** три раздельных понятия —
   `accrued_entry_fee` (непогашенная, ожидает закрытия),
   `fees_paid_total` (ИСТОРИЧЕСКАЯ сумма, монотонна; при
   RESET_CLEARING сохраняется без повторного начисления и двойного
   списания; восстанавливается recover() бит-в-бит) и
   `exit_fee_amount` (конкретного перехода); CLOSED ⇒ accrued == 0 И
   fees_paid_total == entry+exit И realized == gross −
   fees_paid_total; примеры A–E с checkpoints
   (`H7_3_3_FEES_ACCOUNTING_VERIFICATION.md`).
4. **CORRECTION-4 (manifest):** пересчёт количества документов —
   30 .md + manifest = 31 файл; манифест — 30 записей; заголовок
   синхронизирован (устранено расхождение H.7.3.2 «24» vs 25).

Главный принцип: никаких скрытых решений, неявных fallback,
автоматических предположений о цене/направлении/количестве/свежести;
недостаток данных → явный fail-closed отказ с диагностируемой
причиной; если публичные контракты не дают доказуемого ответа — это
фиксируется как архитектурная зависимость, а не маскируется новой
формулой.

## 1. Что такое Virtual Position Manager (и что НЕ)

VPM — виртуальный конечный автомат позиции + детерминированный учёт
+ поставщик состояния для RiskContext-адаптера. Он: применяет пару
(DC-5, DC-6) только при allowed=True с обязательной ExecutionPrice;
ведёт append-only журнал переходов; считает realized PnL/exposure по
явным данным; поставляет снимки шести групп H.7.2.3; идемпотентен
по decision_sha256; обрабатывает RESET через RESET_CLEARING без
фиктивного PnL.

VPM НЕ: генерирует сигналы; считает индикаторы; принимает стратег-
решения; меняет вердикты; исполняет брокерски; строит RiskContext
(PD-16); пишет DC-9 (H.7.4); выбирает цену (PD-6); создаёт ордера
(N-12 — H.7.5); поддерживает partial close/пирамидинг (PD-2/PD-5);
конвертирует валюты (PD-12); агрегирует кросс-экземплярно (PD-10).

## 2. Состав поставки (38 файлов: 37 .md + manifest)

```
01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_3/
    README_H7_3.md                          — этот файл (актуализирован H.7.3.4.2.1)
    ARCHITECTURE_H7_3.md                    — компоненты, конвейер, ошибки (обновлён)
    DATA_CONTRACTS_H7_3.md                  — контракты DC-7/VP-1..VP-6, словари (обновлён)
    VIRTUAL_POSITION_MODEL.md               — поля/identity/fees (обновлён)
    POSITION_LIFECYCLE_MODEL.md             — FSM; стражи 0–9 (обновлён)
    VIRTUAL_EXECUTION_AND_PRICE_MODEL.md    — цена без fallback; причинность (обновлён)
    ACCOUNTING_AND_PNL_MODEL.md             — accrued-модель; примеры A–E (обновлён)
    RISK_CONTEXT_DATA_PROVIDER.md           — шесть групп; свежесть (обновлён)
    IDEMPOTENCY_REPLAY_AND_RESET.md         — два реестра; baseline; S-матрица (обновлён)
    AUDIT_AND_EVENT_MODEL.md                — журнал; ancestry (обновлён)
    PUBLIC_API_AND_DEPENDENCIES.md          — advance-only API (обновлён)
    DOWNSTREAM_INTEGRATION.md               — границы H7.2.3/H7.4/H7.5/H7.6 (обновлён)
    OPEN_DECISIONS.md                       — архив аналитики (аннотация H.7.3.2)
    OWNER_DECISION_MATRIX.md                — PD RESOLVED (обновлён)
    IMPLEMENTATION_ROADMAP.md               — план; группы A–G (обновлён)
    SAFETY_AND_SECURITY_REVIEW.md           — fail-closed механизмы (обновлён)
    COMPATIBILITY_AND_PROTECTED_FILES.md    — защищённые файлы (обновлён)
    ARCHITECTURE_REVIEW_REPORT.md           — итоговый аудит (обновлён)
    CHANGE_REPORT.md                        — изменения коррекций H.7.3.4.1/4.2 (обновлён)
    H7_3_1_OWNER_DECISIONS.md               — протокол H.7.3.1 (аннотация H.7.3.2)
    EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md— якорная модель A+2; advance-only (обновлён)
    EXECUTION_PRICE_PROVENANCE_CONTRACT.md  — причинность по якорям сигнала (обновлён)
    H7_3_2_CORRECTION_REPORT.md             — ИСТОРИЧЕСКИЙ протокол H.7.3.2 (аннотация H.7.3.3)
    H7_3_2_CROSS_DOCUMENT_AUDIT.md          — ИСТОРИЧЕСКИЙ аудит H.7.3.2 (аннотация H.7.3.3)
    H7_3_2_OWNER_DECISION_RESOLUTION.md     — ИСТОРИЧЕСКОЕ соответствие решений (аннотация)
    H7_3_3_CORRECTION_REPORT.md             — протокол H.7.3.3 (аннотация H.7.3.4)
    H7_3_3_CROSS_DOCUMENT_AUDIT.md          — аудит H.7.3.3 (исторический)
    H7_3_3_RESET_VERSION_TRACE.md           — трассировка H.7.3.3 (аннотация H.7.3.4)
    H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX.md — матрица H.7.3.3 (аннотация H.7.3.4)
    H7_3_3_FEES_ACCOUNTING_VERIFICATION.md  — проверка комиссий H.7.3.3
    H7_3_4_CORRECTION_REPORT.md             — НОВЫЙ: протокол коррекции H.7.3.4
    H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE.md  — НОВЫЙ: трассировка snapshot/restore (S-1…S-10)
    H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md — НОВЫЙ: гейт RECOVERY_CONSISTENCY C-1…C-10
    H7_3_4_RECOVERY_SCENARIO_MATRIX.md      — НОВЫЙ: матрица R1…R16
    H7_3_4_CROSS_DOCUMENT_AUDIT.md          — аудит ред. H.7.3.4/4.1/4.2 (ред. 3)
    H7_3_4_1_CORRECTION_REPORT.md           — протокол коррекции H.7.3.4.1 (C1-C4; доставлен H.7.3.4.2)
    H7_3_4_2_1_CORRECTION_REPORT.md         — НОВЫЙ: протокол финальной полировки H.7.3.4.2.1 (C1/C2)
    SHA256_MANIFEST.txt                     — 37 записей (manifest исключён)
```

## 3. Порядок чтения

1. Этот README (статус и границы).
2. `H7_3_4_2_1_CORRECTION_REPORT.md` (финальная полировка: README +
   PUBLIC_API §6.5) → `H7_3_4_1_CORRECTION_REPORT.md` (что и почему
   исправлено в H.7.3.4.1/4.2 — точка входа корректирующих редакций) →
   `H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE.md` (ред. 3: каноническая
   14-шаговая последовательность вкл. явный start()/ACTIVE; факты
   L-1…L-6; fail-closed F-1…F-12) →
   `H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md` (гейт C-1…C-10) →
   `H7_3_4_RECOVERY_SCENARIO_MATRIX.md` (R1…R16).
3. `H7_3_2_OWNER_DECISION_RESOLUTION.md` (сохранение решений) →
   `OWNER_DECISION_MATRIX.md` → `H7_3_1_OWNER_DECISIONS.md`
   (первоначальные формулировки).
4. `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md` +
   `EXECUTION_PRICE_PROVENANCE_CONTRACT.md` (исправленные контракты).
5. `ACCOUNTING_AND_PNL_MODEL.md` (fee-модель v1.3 + примеры A–E).
6. `ARCHITECTURE_H7_3.md` → `DATA_CONTRACTS_H7_3.md` → модели
   (POSITION/LIFECYCLE/EXECUTION) → RCP/IDEMPOTENCY/AUDIT.
7. `PUBLIC_API_AND_DEPENDENCIES.md`, `DOWNSTREAM_INTEGRATION.md`.
8. `H7_3_3_CROSS_DOCUMENT_AUDIT.md` (сверка всех инвариантов).
9. ROADMAP / SAFETY / COMPATIBILITY / OWNER_DECISION_MATRIX /
   ARCHITECTURE_REVIEW_REPORT / CHANGE_REPORT; архивы — OPEN_DECISIONS,
   H7_3_1_OWNER_DECISIONS, H7_3_2_* (аннотированные исторические).

## 4. Статус и границы

* Архитектура — [ФИНАЛИЗИРОВАНА: PD-1…PD-20 RESOLVED + коррекции
  H.7.3.2…H.7.3.4.2 выполнены (H.7.3.4.2 — последняя документальная
  коррекция) + полировка H.7.3.4.2.1]; все 37 документов описывают
  одну архитектуру (проверка — H7_3_4_CROSS_DOCUMENT_AUDIT.md, ред. 3;
  вердикт PASS).
* Изменённые файлы вне каталога H7.3: **0** (CHANGE_REPORT §5);
  код/тесты/секреты: отсутствуют; H2/H3/H5/H6/H7.0/H7.1/H7.2 не
  менялись; DC-1…DC-6 не менялись.
* Прецеденты [ФАКТ] ссылаются на код баз 1237f7e/5f91686/b90e2f79/
b8d7314.
* Оставшиеся зависимости (обязательства glue/provider, вне VPM) —
  H7_3_4_CORRECTION_REPORT §5: (1) RECOVERY_CONSISTENCY gate —
  обязательство glue на публичных API (новый контракт H3/H5 не
  требуется); RECOVERY_CONSISTENCY_UNPROVEN при недоступности данных;
  (2) правило A+2 (сценарий A) опирается на публичные контракты
  жизненного цикла H.3/H.5; (3) bootstrap-версия эпохи 1
  (first-observation, v ≥ 2); (4) api-ResetNotice-якорь версии;
  (5) provider-политика same-event цен; (6) CONFLICTING_RESET требует
  владельческого разрешения; (7) будущие стадии (H.7.4/H.7.5/H.7.6).
* Данная поставка — архитектурная редакция для последующей
  независимой проверки владельцем (не «принятая» и не «протестированная
  локально» стадия); локальное тестирование владельцем, выполнение
  тестов реализации и окончательная приёмка владельцем НЕ выполнялись
  и НЕ заявляются. Статус поставки: **READY FOR OWNER REVIEW**.
