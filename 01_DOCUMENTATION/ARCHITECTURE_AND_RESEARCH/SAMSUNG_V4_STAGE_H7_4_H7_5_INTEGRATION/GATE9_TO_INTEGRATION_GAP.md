# SAMSUNG V4 — H7.4 / H7.5 PHASE 1
# GATE9_TO_INTEGRATION_GAP — что доказано GATE-9 и что остаётся недоказанным

**Дата:** 2026-12-07. ARCHITECTURE ONLY. **База:** `f706678f…` (main; код
поведенчески идентичен 546c326).
**Источник статуса:** `…/SAMSUNG_V4_STAGE_H7_5/IMPLEMENTATION/GATE_9_POST_ACCEPTANCE_REPORT.md`
(§11 CORRECTION A, §12 CORRECTION B; состояние на базе 546c326: 312 passed ×2,
89 passed, защищённая регрессия 1105 passed; GATE-9 POST принят владельцем
С ЯВНЫМ ОГРАНИЧЕНИЕМ — EI-PRE-1: ACCEPTED WITH EXPLICIT LIMITATION, PI-2
cross-journal global ordering EJ↔PJ = NOT COVERED сохранено дословно,
OWNER_RATIFICATION_RECORD.md; новых тестовых результатов не создавалось).

---

## 1. Что GATE-9 ДОКАЗАЛ (реальными тестами, живыми assertions)

| Доказательство | Где | Значение для интеграции |
|---|---|---|
| Полная identity-цепочка decision→order→fill→price→transition для КАЖДОГО филла, ENTRY и EXIT отдельно (BUY/SELL) и вместе, в ОБОИХ режимах; уникальность SHA; ровно одно подтверждение fill_applied; ровно один PJ-переход; сироты/дубликаты отсутствуют; bindings побитово равны между режимами | `virtual_execution/tests/test_gate9_post.py::TestGate9PI4CrossJournalChain` (§11.5 отчёта: PI-4 PASS) | Ledger может опираться на то, что внутренняя identity-родословная EJ подтверждена на уровне слоя — и НЕ повторять её (PD-19) |
| Каузальный порядок ВНУТРИ EJ: для каждого конкретного fill_sha256 его fill_created стоит раньше его fill_applied по record_index; apply→advance — по позициям единого пространства wm_trace (строгий per-event контракт: ≤1 apply + ≤1 advance на событие; частичные нарушения обнаруживаются) | `TestGate9PI2CausalOrder` + `TestGate9ChainDefectDetection` (PI-2 PASS; верификаторы `_fill_chain_defect`/`_apply_advance_order_defect` — живые, мутационно проверенные) | порядок ВНУТРИ EJ — доказанный witness для доставки (T1_ORDERING_ANALYSIS §2) |
| Побитовая эквивалентность журналов и identity в режимах batch_post_pass/interleaved | `TestGate9PI1ModeEquivalence`; `test_chain_holds_in_both_modes` | идентичные прогоны → идентичный EJ → идентичная chain при одинаковом протоколе доставки (T1_ORDERING_ANALYSIS §4) |
| Мутационная живость проверок: 8 негативов реально падают (дубликат fill_created, missing fill_applied, foreign reference, missing/tampered transition, apply-after-advance полное и частичное, ENTRY-ok/EXIT-broken) | `TestGate9ChainDefectDetection` (Correction A/B) | верификаторы не always-pass — доверие к доказательствам §1 обосновано |
| Детерминизм, отсутствие ретроактивного исполнения, fail-closed halt, карантин | `TestGate9DeterminismNegatives`, `TestGate9PI2CausalOrder` | предсказуемость источника при сбоях (FAILURE_AND_RECOVERY_MATRIX) |
| Восстановление/replay EJ, RESET-протокол | `TestGate9PI3Reset/PI3Recovery` | сценарии 11/13 матрицы сбоев опираются на проверенный recovery |

## 2. Что остаётся НЕДОКАЗАННЫМ (честно; ничего не маскируется)

### 2.1 PI-2 cross-journal global ordering — NOT COVERED (сохранено дословно)

Из GATE_9_POST_ACCEPTANCE_REPORT.md:176 (дословно, без изменений):

> **NOT COVERED (намеренно, не маскируется под PASS): порядок МЕЖДУ записями
> разных журналов (EJ против PJ) — независимые record_index-пространства без
> общего монотонного witness; каузальность glue-последовательности
> доказывается согласованием identity (binding == PJ-переход), а не индексами**

Настоящая фаза НЕ пытается исправить этот пробел задним числом: интеграция с
Ledger'ом в нём НЕ нуждается — Ledger получает EJ как самодостаточный слой
(POSITION уже представлен своим журналом), и взаимный порядок слоёв в chain
есть ФАКТ порядка доставки, а не каузальное утверждение
(T1_ORDERING_ANALYSIS §3, §6.4).

### 2.2 Остальные недоказанные пункты

| Пункт | Статус | Влияние на интеграцию |
|---|---|---|
| Гипотеза H5 singleton-run (T-1-порядок потока событий в production-glue) | NOT PROVEN — TOBL-гейты EVENT_ORDERING §5.7 не пройдены | для ингеста не требуется; любые БУДУЩИЕ утверждения «chain отражает порядок потока событий» — заблокированы до прохождения гейтов (T1_ORDERING_ANALYSIS §6.1) |
| Глобальный порядок между РАЗНЫМИ экземплярами EJ/composition root | NOT PROVEN (общего witness нет) | доставка per-экземпляр в record_index-порядке; взаимный порядок — факт доставки (EI-T1b/T1d) |
| Порядок wm_trace как межжурнальное свидетельство | НЕ журналируемый артефакт — witness ТОЛЬКО внутри прогона (композиция не пишет его в EJ) | не используется для доставки; диагностический инструмент |
| Полная acceptance-приёмка GATE-9 POST владельцем | ACCEPTED WITH EXPLICIT LIMITATION (EI-PRE-1; PI-2 NOT COVERED сохранено дословно) | ограничение PI-2 НЕ превращено в PASS; реализация не стартует до отдельного ТЗ (EI-PRE-3; ROADMAP) |

## 3. Дополнительные интеграционные доказательства для будущего H7.4/H7.5 acceptance gate (предложение — EI-GATE)

Для отдельного будущего acceptance gate интеграции предлагается требовать
(ничего из этого не реализуется в настоящей фазе):

1. **Доставка = журнал (полнота/порядок):** для случайного прогона —
   `chain.record_sha256`-последовательность слоя EXECUTION побитово равна
   последовательности `record_sha256` из `ej.all_records()` (или из
   digest-сверки RECONCILED); счётчики равны; повтор доставки → no-op.
2. **Дефект хеша:** инъекция повреждённого record_sha256 в контролируемую
   доставку → `ledger_integrity_violation` + AuditEvaluationError, запись не в
   chain (прецедент негативов FAILURE_AND_RECOVERY_MATRIX §5).
3. **Порядок-негатив:** доставка в перемешанном порядке → MISMATCH_DIGEST
   (доказательство, что порядок доставки выявляется, а не маскируется).
4. **Idempotent restart:** повтор `observe_many(all_records())` и повтор
   `reconcile()` → ноль новых записей, кроме новых РАЗЛИЧНЫХ результатов сверок.
5. **RESET-сквозняк:** полный RESET-прогон → order_cancelled/reset_cancelled
   в chain verbatim; digest-сверка RECONCILED после RESET.
6. **Recovery-сквозняк:** recovery-прогон → recovery_ack (rid=None) в chain;
   `count_without_instance` отражает его; RECONCILED.
7. **Границы:** отрицательные тесты, что в v1-конфигурации без EXECUTION
   observe("EXECUTION") по-прежнему fail-closed (регрессия EI-11), что
   структурный fallback-классификатор НЕ принимает EXECUTION-журнал
   (регрессия EI-12-решения), что формулы принятых слоёв не изменились
   (байт-сравнение композиций — IDENTITY_AND_DIGEST_COMPATIBILITY §4).
8. **Гипотеза H5** (если будет заявляться «chain = порядок потока событий») —
   ТОЛЬКО после прохождения TOBL §5.7; иначе — в терминах «порядок доставки».

Каждый пункт формулируется как отдельный тест будущей реализации; в настоящей
фазе тесты НЕ создаются (ТЗ §14 — никаких фиктивных тестов, имитирующих
готовую интеграцию).
