# SAMSUNG-V4-CORE — STAGE F / SF-1 — ОТЧЁТ КОРРЕКЦИИ (SF-1C)

## Интеграция PositionContext (TC-1): точечная коррекция поставки

Дата: 2026-12-17 (UTC+8). Режим: READ ONLY / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION.
Базовый коммит коррекции: `89a889326a039e1c5e8e75aae0942ab4a1e93222`.
Итоговый коммит: **`c462a185981464858d1834cb0eae39adba176e4f`** (main, локально;
push не выполнялся — прав push у исполнителя нет).

**Статус: все четыре замечания владельца устранены и НЕЗАВИСИМО
перепроверены повторным прогоном 2026-12-17** (числа ниже — фактические
результаты перепроверки, не переноска прежних). SF-0 полный regression
не перезапускался (по требованию владельца).

---

## 1. Что исправлено (замечания 1-3; замечание 4 — отчёт и SHA — покрывают §2/§3/§5)

### 1.1. Конверт TC-1 больше не теряется (замечание 1)

`virtual_execution/composition.py::_provision_position_context`: ранее в event
record попадал только `asdict(provision_outcome.provenance)`; конверт
`ProvisioningOutcome.context` отбрасывался. Теперь конверт передаётся
**отдельным outcome-каналом в соответствии со спецификацией (§6.2 SF-1,
§4.5)**: в event record ключ `"context"` несёт полное jsonable-представление
конверта (`PositionContext.as_jsonable()` — позиционная секция включена); для
MISSING/INVALID конверта не существует (§6.1.2) — канал несёт `context=None`
(никакой подмены, I-13). **BlockExecutionContext v1 не затрагивается**
(G-1/G-2; OD-2b §3.1; WIR:463-468) — встраивания нет, формат ходов
BlockExecutionContext не менялся.

### 1.2. Причина S-A bootstrap MISSING = фактический результат провайдера (замечание 2)

`composition.py::_bootstrap_missing_reason` (новый приватный метод): причина
больше не кодируется вручную. Зеркалится фактическое дерево решений
СУЩЕСТВУЮЩЕГО провайдера по ТЕМ ЖЕ публичным чтениям VPM в ТОМ ЖЕ порядке
(`build_for_event` читает view ДО watermark; PRV:466-489):
* view недоступен (первое событие прогона — экземпляр VPM ещё не создан) →
  `POSITION_VIEW_UNAVAILABLE`;
* view доступен, watermark недоступен (пост-reset) →
  `STATE_WATERMARK_UNAVAILABLE`.

Классификация отказа чтения view — существующая нормативная таблица
композиции (CORRECTION C §3.1, `VpmPositionStateSource.position_view`) — та
же, что у фасада wiring'а. Прочие причины источника (AMBIGUOUS/INVALID)
провайдер отображает в INVALID (не MISSING) — вне bootstrap-предпосылки,
fail-closed. Запись несёт код закрытого словаря причин провайдера;
диагностический prose провайдера (не часть словаря) не воспроизводится
(импорт exit_contracts композиции запрещён — closure §6). **Паритет
машинного кода причины с фактическим wired-результатом S-B закреплён
тестом T-F2-BST (S-A-ветка против S-B-ветки того же сценария).**

### 1.3. Тест-файл добавлен в репозиторий (замечание 3)

`historical_engine/tests/test_stage_f2_position_context_integration.py` —
**13 реальных тестов** (8 обязательных + 5 adversarial), ранее существовавших
только в рабочей копии, закоммичены в репозиторий. По ходу коррекции тесты
усилены под новые контракты (см. §3).

---

## 2. Состав изменений (allowlist F0-OD-A / D-F2-6, побитово проверен)

| Файл | Статус | SHA-256 после изменения |
|---|---|---|
| `virtual_execution/composition.py` | изменён (allowlist) | `19b19a8e1ee9b3326a72c7434a30608017bf7dd33e0f00a28e61614aec4537d9` |
| `historical_engine/virtual_integration.py` | изменён (allowlist) | `134e8b195850f221d720b5974fd9d0d48537e11f97c5e46d1fcd7a88d0427341` |
| `historical_engine/tests/test_stage_f2_position_context_integration.py` | НОВЫЙ (единственный новый файл реализации SF-1) | в составе коммита `c462a18` |

`git diff --name-only 89a8893..c462a18` — ровно эти 3 файла
(2 allowlist + 1 новый тест); остальные **26/28 защищённых файлов
бит-в-бит идентичны** принятому манифесту (`sf1c_sha_postcommit.json`,
verdict OK); baseline-манифест не перезаписывался; `git diff --check`
чист; шум mode-бит sandbox снят (в коммит вошли только содержательные
изменения). Промежуточные артефакты и JSON-пробы в корне репозитория
отсутствуют (рабочее дерево чистое; доказательства — вне репо, в
`download/`).

**Независимая перепроверка 2026-12-17:** SHA-аудит перегенерирован
скриптом с состояние-независимой семантикой (секция A сравнивает
baseline-коммит 89a8893 с манифестом из immutable git-blob'ов, а не
рабочее состояние — аудит воспроизводим в любой момент): 28/28 OK на
baseline; HEAD+worktree — ровно 2 allowlist-изменения, 26/26 бит-в-бит,
HEAD == worktree; новый тест-файл в diff и трекается. VERDICT: OK
(оба аудита: `sf1c_sha_verdict.json`, `sf1c_sha_postcommit.json`).

---

## 3. Тесты (фактические числа, независимая перепроверка 2026-12-17)

| Проверка | Результат |
|---|---|
| Новый тест-файл (целиком) | **13 passed** |
| Suite `historical_engine` (полный, 818 baseline + 13 новых) | **831 passed, 0 failed** (floor 818 не менялся) |
| `virtual_execution/tests` | **312 passed** (floor 312) |
| `exit_contracts/tests` | **445 passed** (floor 445) |
| `exit_glue/tests` | **85 passed** |
| `runtime_orchestration/tests` | **85 passed** |
| `virtual_position/tests` | **207 passed** |
| `git diff --check 89a8893 HEAD` | чист (exit 0) |
| Полный семиминутный SF-0 regression | НЕ перезапускался (по требованию владельца; SF-4 — Windows Regression #6) |

Перепроверка выполнена заново поверх коммита `c462a18` в чистом рабочем
дереве; все числа воспроизведены (13/831/312/445/85/85/207 — без
отклонений от предыдущего прогона).

Усиления тестов в этой коррекции (13 тестов, состав не менялся):
* **T-F2-KEY** — конверт TC-1 в outcome-канале: `record["position_context"]
  ["context"]` == `dict(outcome.context.as_jsonable())` (полное равенство с
  реальным wired-контекстом), версия `position_context_v1`, привязка
  context_id/hash/identity/якоря; FLAT-конверт без секции (I-13).
* **T-F2-BST** — добавлена S-A-ветка паритета: та же bootstrap-ситуация в
  режиме S-A (resolver=None, свежая сборка) даёт причину РОВНО равную коду
  фактического результата провайдера S-B
  (`POSITION_VIEW_UNAVAILABLE`), `context=None`, якоря нет.
* **T-F2-SB3** — S-A bootstrap-записи (первое событие каждого экземпляра)
  несут код причины провайдера + `context=None`; FLAT-событие несёт полный
  конверт в канале.
* **T-F2-RST** — пост-reset запись: `context=None` (конверта не существует).
* **T-F2-IDX** — конверт в канале привязан к тому же identity (rid/
  instrument/run).

---

## 4. Границы (без изменений)

* `EXECUTION_DISABLED = True` (`virtual_integration.py:160-163`),
  `ExecutionConfig.execution_enabled=False`, порядок HE-1 → HE-3 → HE-2 →
  HE-4 — без изменений; TC-2 provisioning (`context_integration.py`) не
  тронут; `exit_glue/`, `exit_contracts/`, `runtime_orchestration/`,
  торговая математика, пороги, SL/TP — без изменений;
  `VirtualRunConfig`/`VirtualIntegration`/публичные результаты — без
  изменений (новых полей нет).
* Точка provisioning — шаг 1b `[начало walk, fill)`; захват S-B — та же
  итерация `_run_interleaved` до `loop.run`; NOT_APPLICABLE на RESET
  (OD-RT-1); типированный отказ `POSITION_WIRING_SB_MODE_UNSUPPORTED`
  для batch+S-B (Q-6) — без изменений от прошлой поставки.

## 5. Артефакты (вне репозитория)

`download/`: `sf1c_sha_before.json` (28/28 OK на 89a8893, из
immutable git-blob'ов baseline-коммита),
`sf1c_sha_after.json` (26 unchanged + 2 allowlist, HEAD == worktree),
`sf1c_sha_verdict.json` (сводный вердикт OK),
`sf1c_sha_postcommit.json` (пострановой протокол коммита c462a18),
`sf1_diff_composition.diff`, `sf1_diff_virtual_integration.diff`
(перегенерированы из 89a8893..c462a18 при перепроверке 2026-12-17).
Прежние пробы `sf1_sha_*.json` /
`sf1_probe_*.json` сохранены как история первой поставки.

## 6. Статус

**SF-1 = PASS после коррекции, подтверждено независимой перепроверкой
2026-12-17**: 13/13 новых тестов; все связанные suites
зелёные (831/312/445/85/85/207); SHA-ограничения выполнены (26/26
бит-в-бит, ровно 2 разрешённых файла, ровно 1 новый тест-файл,
`git diff --check` чист); конверт TC-1 передаётся отдельным
outcome-каналом; причина S-A bootstrap == фактический результат
провайдера; тест-файл закоммичен в репозиторий (`c462a18`, push —
владельцем).
