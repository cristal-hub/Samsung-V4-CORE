# SAMSUNG V4 — STAGE H.7.3.5
# H7_3_5_CROSS_DOCUMENT_AUDIT — СКВОЗНОЙ АУДИТ СОГЛАСОВАННОСТИ
# (PD-10 GROSS NON-NEGATIVE EXPOSURE + ЛОКАЛЬНАЯ ПРОВЕРКА H7.2.5)

**Дата:** 2026-12-03. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** main `9d7fd93` (Samsung-V4-CORE) — состояние на момент
начала работ H.7.3.5.
**Объём:** полный каталог
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_3/`
(61 файл после правки = 38 исходный ратифицированный набор +
23 supplement-пакет) + фактический контракт `risk_gate/context.py`
(READ ONLY).
**Нормативная основа правки:** решение владельца PD-10 —
H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md; локальная проверка —
H7_2_5_LOCAL_VERIFICATION_RECORD_20261203.md.

---

## 1. Метод

* Полнотекстовый поиск по всем 61 документам каталога: `sign(direction)`,
  `× sign`, `instrument_exposure`, `total_exposure`, `PD-10`,
  «экспозиц*», «взаимозачёт/нетто», «NQ-9», «приёмка не выполнена»,
  «ПРЕДВАРИТЕЛЬНОЙ проверке».
* Проверка фактического контракта H7.2: `risk_gate/context.py`
  (закрытый реестр RISK_CONTEXT_SECTIONS; валидация
  instrument_exposure/total_exposure — конечное ≥ 0 | None;
  `value < 0` → RiskGateInputError).
* Границы изменений: `git status/diff` против базы `9d7fd93`.

## 2. Результаты поиска прежней (исторической) формулы

Прежняя формула `instrument_exposure = remaining_qty × mark ×
sign(direction)` — SUPERSEDED (решение владельца, H.7.3.5). Все
вхождения:

| Документ | Место | Состояние после H.7.3.5 |
|---|---|---|
| ACCOUNTING_MODEL.md | §6 | ИЗМЕНЁН: нормативная формула GROSS; прежняя сохранена в тексте с пометкой SUPERSEDED |
| RISK_GATE_INTEGRATION_CONTRACT.md | §2 (INSTRUMENT_EXPOSURE) | ИЗМЕНЁН: GROSS-формула; прежняя упомянута с пометкой SUPERSEDED |
| ACCOUNTING_AND_PNL_MODEL.md | §2, §6 | ИСХОДНЫЙ НАБОР — не изменялся; вхождение — ИСТОРИЧЕСКОЕ (перекрыто нормативной записью §2/§5 решения владельца) |
| DATA_CONTRACTS_H7_3.md | строка `instrument_exposure` | ИСХОДНЫЙ НАБОР — не изменялся; вхождение — ИСТОРИЧЕСКОЕ |
| RISK_CONTEXT_DATA_PROVIDER.md | §3.3 | ИСХОДНЫЙ НАБОР — не изменялся; вхождение — ИСТОРИЧЕСКОЕ |
| H7_3_1_OWNER_DECISIONS.md | запись PD-10 | ИСТОРИЧЕСКИЙ отчёт коррекций — не изменялся (историческая запись по назначению) |
| H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md | §1–§5 | НОВЫЙ: цитирует прежнюю формулу как историческую и утверждает новую |
| README.md / ARCHITECTURE_CHANGELOG.md | шапки | ИЗМЕНЕНЫ: пометки SUPERSEDED |

Отдельно: `(mark − avg_entry) × remaining_qty × sign − …`
(ACCOUNTING_AND_PNL_MODEL.md §2, строка `unrealized_pnl`) — знак
НАПРАВЛЕНИЯ в формуле PnL, НЕ экспозиция; легитимен и сохраняется
(PD-9; направление сохранено в PnL-модели).

## 3. Перечень проверенных документов и статус

**Изменены (MODIFY, 7):** ACCOUNTING_MODEL.md; RISK_GATE_INTEGRATION_CONTRACT.md;
README.md; OWNER_DECISION_MATRIX_SUPPLEMENT_20261203.md;
IMPLEMENTATION_ROADMAP_SUPPLEMENT_20261203.md; TRACEABILITY_MATRIX.md;
ARCHITECTURE_CHANGELOG.md.

**Новые (ADD, 4):** H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md;
H7_2_5_LOCAL_VERIFICATION_RECORD_20261203.md; настоящий аудит;
SHA256_MANIFEST_H7_3_5_PD10_ACCEPTANCE.txt.

**Исходный ратифицированный набор (38) — НЕ изменялся,** в т.ч.
исторические носители прежней формулы: ACCOUNTING_AND_PNL_MODEL.md,
DATA_CONTRACTS_H7_3.md, RISK_CONTEXT_DATA_PROVIDER.md,
H7_3_1_OWNER_DECISIONS.md; защищённые ARCHITECTURE_H7_3.md,
OWNER_DECISION_MATRIX.md, IMPLEMENTATION_ROADMAP.md,
SHA256_MANIFEST.txt (PD-10-строки в них не содержат знаковой
формулы: «mark-based; один runtime_instance_id; FLAT⇒0» — действует
и при GROSS-семантике); README_H7_3.md, VIRTUAL_POSITION_MODEL.md
(упоминаний экспозиции с формулой нет).

**Остальные supplement-документы (12) — НЕ изменялись,** проверены
на отсутствие конфликтующих формулировок экспозиции: ARCHITECTURE_H7_3_SUPPLEMENT_20261203.md;
VIRTUAL_POSITION_DOMAIN_MODEL.md (PD-10 — только scope, действует);
VIRTUAL_POSITION_LIFECYCLE.md («экспозиция 0 ТОЛЬКО при
подтверждении» — действует); SIGNAL_INTEGRATION_CONTRACT.md;
EVENT_PROCESSING_AND_IDEMPOTENCY.md; RESET_AND_RECOVERY.md;
ERROR_MODEL.md; PUBLIC_API_PROPOSAL.md;
NQ_OWNER_DECISION_RATIFICATION_20261203.md (историческая запись
ратификации H.7.3.2 — без изменений по правилу истории);
THREAT_AND_FAILURE_ANALYSIS.md («кросс-экземплярная экспозиция не
видна Risk Gate» — действует); PREEXISTING_H7_3_RECONCILIATION.md;
SHA256_MANIFEST_H7_3_SUPPLEMENT_20261203.txt (старый манифест — не
перезаписывался, историческая редакция H.7.3.2; текущие хеши
изменённых файлов — манифест H.7.3.5).

## 4. Сквозные проверки (по заданию H.7.3.5)

| № | Проверка | Результат |
|---|---|---|
| 1 | Активные документы со старой знаковой формулой | ОТСУТСТВУЮТ в supplement-пакете и активной спецификации: обе активные формулы переведены на GROSS; в исходном наборе вхождения сохранены как ИСТОРИЧЕСКИЕ и перекрыты нормативной записью решения владельца (см. §2 и §5) |
| 2 | ACCOUNTING ↔ Risk Gate Integration | СОГЛАСОВАНЫ: единая формула `instrument_exposure = remaining_qty × mark`; `total_exposure = Σ` instance-scope; одинаковые fail-closed правила (None + причина; FLAT⇒0 при подтверждении; UNITS_INCOMPATIBLE) |
| 3 | Отрицательная экспозиция в активной спецификации | ОТСУТСТВУЕТ: GROSS ≥ 0; совместимо с валидацией RiskContext (конечное ≥ 0 \| None) |
| 4 | Взаимозачёт LONG/SHORT | ЗАПРЕЩЁН явно (ACCOUNTING_MODEL §6; RISK_GATE §2; пример: LONG 10×100 + SHORT 10×100 → 2000, НЕ 0) |
| 5 | Расчёт PnL | НЕ ИЗМЕНЁН: ACCOUNTING_MODEL §2–§5 не менялись; знак направления сохранён в realized/unrealized PnL; PD-8/PD-9 без изменений |
| 6 | Lifecycle позиции | НЕ ИЗМЕНЁН: VIRTUAL_POSITION_LIFECYCLE.md, VIRTUAL_POSITION_DOMAIN_MODEL.md, POSITION_LIFECYCLE_MODEL.md — без правок |
| 7 | RESET / recovery / idempotency / freshness | НЕ ИЗМЕНЕНЫ: RESET_AND_RECOVERY.md, EVENT_PROCESSING_AND_IDEMPOTENCY.md, EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md, IDEMPOTENCY_REPLAY_AND_RESET.md — без правок |
| 8 | DC-5/DC-6/DC-7 | НЕ ИЗМЕНЕНЫ: DATA_CONTRACTS_H7_3.md (DC-7) и все ссылки на DC-5/DC-6 — без правок |
| 9 | H2/H3/H5/H6/H7.0/H7.1/H7.2 | НЕ ИЗМЕНЕНЫ: `git status` — 0 изменённых файлов вне каталога SAMSUNG_V4_STAGE_H7_3; `risk_gate/` — без правок |
| 10 | Новые зависимости Risk Gate → VPM | НЕ ПОЯВИЛИСЬ: изменений кода нет (ноль); направление `virtual_position/ → risk_gate/` в RISK_GATE §1/§11 не менялось; обратная/циклическая зависимость по-прежнему запрещены |
| 11 | READ ONLY / VIRTUAL ONLY / NO LIVE ORDERS | НЕ ИЗМЕНЕНЫ: ноль кода, ноль тестов, ноль исполняемых артефактов; ограничения в документации не ослаблялись |

## 5. Исходные документы с исторической формулой — предложение владельцу

Противоречие устранено АДДИТИВНО (без нарушения правила исходного
набора): нормативная запись решения владельца определяет активную
семантику для H7.3 v1, исторические вхождения перечислены в §2.
В самих файлах ACCOUNTING_AND_PNL_MODEL.md, DATA_CONTRACTS_H7_3.md,
RISK_CONTEXT_DATA_PROVIDER.md текст формулы сохранён дословно и
помечен как исторический только на уровне настоящих записей
(решение §2, аудит §2). При желании владельца возможна ОТДЕЛЬНАЯ
будущая коррекция — вставка исторических пометок SUPERSEDED
непосредственно в эти три файла; самостоятельно такое изменение
не выполнялось (правило «не изменять исходные документы молча»).

## 6. Итоговый статус

**CONSISTENT — NO BLOCKER.** Все активные документы пакета H.7.3
согласованы с решением владельца PD-10 (GROSS NON-NEGATIVE
EXPOSURE) и с фиксацией локальной проверки H7.2.5
(LOCAL_VERIFICATION_PASSED — OWNER REVIEWED; NQ-9:
LOCAL_ACCEPTANCE_GATE_SATISFIED — IMPLEMENTATION_SOW_NOT_AUTHORIZED).
Противоречий, неустранимых без нарушения защищённых документов,
НЕ обнаружено. Реализация `virtual_position/` не начата; H7.3
implementation SOW не запущен.
