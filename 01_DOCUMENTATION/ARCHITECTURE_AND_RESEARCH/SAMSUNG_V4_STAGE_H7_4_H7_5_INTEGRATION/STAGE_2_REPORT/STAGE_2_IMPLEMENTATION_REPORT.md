# SAMSUNG V4 CORE — H7.4 / H7.5 INTEGRATION — STAGE 2
# POLICY V2 — ОТЧЁТ РЕАЛИЗАЦИИ (STAGE 2 IMPLEMENTATION REPORT)

**Проект:** SAMSUNG V4 CORE
**Стадия:** Stage 2 — Policy v2 (`ap_v2_execution`; EI-2/EI-10; OI-4)
**Базовый commit:** `ce94497837acc0bcf955d7059f0e224783bf70e2` (main;
родитель `2f9bc449…` — база Stage 1; Stage 1 входит в базовый commit
Stage 2 и считается ПРЕДВАРИТЕЛЬНО принятым до вечернего локального
прогона владельца — фактическое подтверждение тестами обязательно до
окончательной приёмки всей интеграции).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY.
**Дата:** 2026-12-08.

---

## 1. Состав работ (исполнено ровно по ТЗ Stage 2)

| № ТЗ | Пункт | Статус |
|---|---|---|
| §1 | Разрешённые изменения: только `audit_ledger/dictionaries.py`, `audit_ledger/model.py`, новый `audit_ledger/tests/test_group_k_policy_v2.py`, отчёт + отдельный manifest | исполнено; других изменений НЕТ |
| §2 | OI-4: зафиксирована РОВНО одна специальная метка v2 `ap_v2_execution`; любая другая непустая метка сохраняет семантику v1 | исполнено |
| §3 | `dictionaries.py`: добавлена константа `V2_ENABLED_LAYERS` рядом с `V1_ENABLED_LAYERS` — РОВНО явный кортеж 6 слоёв в каноническом порядке `AUDIT_LAYERS`; без конкатенации; `V1_ENABLED_LAYERS`/`AUDIT_LAYERS`/`SOURCE_LAYERS`/kind-словари/профили/композиции/якоря не изменены; константа НЕ добавлена в `__all__` (ратифицировано — EXECUTION_LAYER_CONTRACT §2.5) | исполнено |
| §4 | `model.py`: изменён ТОЛЬКО версионный участок `AuditOperationPolicy.__post_init__` — ветка `ap_v2_execution` требует `set(layers) == set(V2_ENABLED_LAYERS)`; для всех остальных меток прежний v1-гейт с прежним текстом ошибки дословно; нормализация порядка, запрет verify=False, формула `audit_config_sha256` — без изменений | исполнено |
| §5 | Обязательные неизменные контракты №1–№10 | подтверждены (раздел 8) |
| §6 | Обязательные тесты блоков A–G | исполнено — K1–K14 (раздел 4) |
| §7 | Запрещённые действия | ни одно не выполнено |
| §8 | Регрессия: Python 3.11.6; все наборы раздельно; пост-проверки | исполнено (разделы 5–7) |
| §9 | Поставка: ZIP без wrapper; отчёт + отдельный manifest; корневой манифест не перезаписан | исполнено |
| §10 | Итоговый статус | **READY FOR STAGE 2 AUDIT** |

Что НЕ делалось (явные границы Stage 2): включение EXECUTION в
эксплуатацию; glue (Stage 3); persistence/H7.6; EI-GATE-доказательства
(Stage 4); любые изменения вне двух разрешённых производственных файлов
и нового тестового файла.

## 2. Изменённые файлы (РОВНО разрешённый перечень)

| Файл | Тип | SHA-256 (после изменения) |
|---|---|---|
| `audit_ledger/dictionaries.py` | изменён (добавлена `V2_ENABLED_LAYERS` + комментарий; `__all__` не изменён) | `7f457ab5852685b04d1fc1cce45649d1a7fc19178eb70d37f00fcae2801e52d8` |
| `audit_ledger/model.py` | изменён (только версионный участок `__post_init__`: строки ~320–342) | `99cc9d2eab1fa5687932d82a4ac5e37d7bf247ea82296b68eda6a6156e85775a` |
| `audit_ledger/tests/test_group_k_policy_v2.py` | НОВЫЙ (511 строк; 14 тестов K1–K14) | `995805ef7436c795ef3e558a52cf53ef3da23e9f4958360bcad280b40b4997bf` |
| `STAGE_2_REPORT/STAGE_2_DIFF.patch` | НОВЫЙ (585 строк) | см. manifest Stage 2 |
| `STAGE_2_REPORT/SHA256_MANIFEST_STAGE_2.txt` | НОВЫЙ | см. содержимое (сам в перечень не входит) |

`git status --porcelain` на базовом commit `ce944978…` = РОВНО:
`M audit_ledger/dictionaries.py`, `M audit_ledger/model.py`,
`?? audit_ledger/tests/test_group_k_policy_v2.py` (+ добавленная папка
отчёта `STAGE_2_REPORT/`). Никаких посторонних изменений.
`git diff --check` — пусто.

## 3. Точное содержание изменений

### 3.1 `audit_ledger/dictionaries.py` (ТЗ §3)

Добавлена РОВНО одна константа сразу после `V1_ENABLED_LAYERS`:

```python
V2_ENABLED_LAYERS: tuple = (
    LAYER_DECISION_STREAM,
    LAYER_SIGNAL,
    LAYER_RISK,
    LAYER_POSITION,
    LAYER_EXECUTION,
    LAYER_LEDGER,
)
```

* состав — РОВНО 6 слоёв ТЗ §3, порядок РОВНО канонический порядок
  `AUDIT_LAYERS` (CORRECTION A1: определение ЯВНОЕ, НЕ конкатенация
  `V1_ENABLED_LAYERS + (LAYER_EXECUTION,)` — та дала бы порядок
  `(…, POSITION, LEDGER, EXECUTION)`);
* `V1_ENABLED_LAYERS`, `AUDIT_LAYERS`, `SOURCE_LAYERS`, все
  kind-наборы, профили, композиции, якоря и прочие контракты Stage 1 —
  НЕ изменены (инспекция diff + `test_K3`);
* `__all__` не изменён: константа НЕ добавлена в `__all__`
  (ратифицировано «новых имён экспорта не требуется» —
  EXECUTION_LAYER_CONTRACT §2.5; доступ через
  `audit_ledger.dictionaries`; проверено `test_K3`);
* новый алгоритм нормализации НЕ вводится.

### 3.2 `audit_ledger/model.py` (ТЗ §4)

Изменён ТОЛЬКО версионный участок `AuditOperationPolicy.__post_init__`
(ранее L320–324). Безусловный v1-гейт заменён версионно-осведомлённым:

```python
if version == "ap_v2_execution":
    if set(layers) != set(D.V2_ENABLED_LAYERS):
        _fail_config("enabled_layers: в v2 (ap_v2_execution) РОВНО "
                     f"{list(D.V2_ENABLED_LAYERS)} (Stage 2, OI-4; "
                     f"EI-2/EI-10; активация ТОЛЬКО на новой chain — "
                     f"OD-14); получено {list(layers)}")
elif set(layers) != set(D.V1_ENABLED_LAYERS):
    _fail_config("enabled_layers: в v1 РОВНО "
                 f"{list(D.V1_ENABLED_LAYERS)} (DATA_CONTRACTS §7; "
                 f"EXECUTION недоступен до H.7.5); получено "
                 f"{list(layers)}")
```

* для `ap_v2_execution`: enabled_layers обязан быть РОВНО полным
  набором `V2_ENABLED_LAYERS`; дубликаты/неизвестные слои/не-tuple
  отсекаются ОБЩИМИ валидаторами ВЫШЕ (без изменений) →
  `AuditConfigError`; отсутствующий или лишний слой → `AuditConfigError`;
  порядок нормализуется по `AUDIT_LAYERS` (существующий участок ниже —
  без изменений);
* для ВСЕХ остальных меток: прежнее требование
  `set(enabled_layers) == set(V1_ENABLED_LAYERS)`; прежний текст ошибки
  v1 СОХРАНЁН ДОСЛОВНО (проверено `test_K7` посимвольно: префикс
  `enabled_layers: в v1 РОВНО ` + состав + `EXECUTION недоступен до
  H.7.5`); EXECUTION не разрешается;
* третьей версии НЕТ; автоматического определения версии по составу
  слоёв НЕТ; fallback между версиями НЕТ;
* вне указанного участка `model.py` НЕ изменён: `verify_layer_record_
  sha256` (bool-проверка и запрет False — общие для v1/v2),
  формула `audit_config_sha256`, нормализация, `as_dict`/`from_mapping`
  (форма Mapping не изменена — EI-API), P-ID/`compute_audit_sha256`,
  LEDGER-ветка `AuditRecord`, все прочие проверки `AuditRecord` —
  дословно без изменений (инспекция diff).

### 3.3 Файлы, которые НЕ изменялись

`audit_ledger/ledger.py`, `audit_ledger/reconcile.py`,
`audit_ledger/journal.py`, `audit_ledger/errors.py`,
`audit_ledger/__init__.py`, весь `virtual_execution/` (H7.5), все
слои H7.0–H7.3.1, H6, корневой `SHA256_MANIFEST.txt`, ратифицированная
документация (вся папка интеграции, кроме ДОБАВЛЕННОЙ папки
`STAGE_2_REPORT/`). Существующие тесты НЕ изменялись и НЕ удалялись
(правки «существующих тестов политики» не потребовались:
`test_A8`/`test_A7`/`test_E2`/`test_I5`/`test_I1`/`test_I3` проходят
без правок — v1-гейт в `elif`-ветке сохранён дословно).

## 4. Тесты Stage 2 (`test_group_k_policy_v2.py`; блоки ТЗ §6)

Все EXECUTION-данные — ТОЛЬКО реальные verbatim-записи реальных
прогонов движка H7.5: фикстура `h75_real_records` ПЕРЕИСПОЛЬЗОВАНА из
Stage 1 (`test_group_j_execution_schema.py`, файл Stage 1 не изменён;
импорт фикстуры — документированный pytest-механизм). Никаких
рукописных/синтетических payload'ов (ТЗ §7).

| Тест | Блок ТЗ | Что доказывает | Результат |
|---|---|---|---|
| K1 | A | v2-метка + полный `V2_ENABLED_LAYERS` → успех; enabled_layers == `AUDIT_LAYERS`; verify=True; та же Mapping-форма (`from_mapping(as_dict())`) | passed |
| K2 | A | правильный набор в другом порядке → нормализация по `AUDIT_LAYERS` (нормализация прежняя) | passed |
| K3 | A / §5.7 №11 | каноническое определение константы: tuple equality с явным кортежем; порядок == `AUDIT_LAYERS`; НЕ конкатенация; `V1_ENABLED_LAYERS`/`AUDIT_LAYERS`/`SOURCE_LAYERS` не изменены; константы НЕТ в `D.__all__` и `al.__all__` | passed |
| K4 | B / §5.7 №2,3 | v2 отклоняет: отсутствие КАЖДОГО из 6 слоёв (в т.ч. EXECUTION и LEDGER частными случаями дословно) → `AuditConfigError` | passed |
| K5 | B / §5.7 №4 | v2 отклоняет: неизвестный слой; дубликат (2 варианта); не-tuple типы (list/str/None/set/int) → `AuditConfigError` | passed |
| K6 | B | v2 + `verify_layer_record_sha256=False` → `AuditConfigError` (общая проверка для обеих версий) | passed |
| K7 | C / §5.7 №1,7 | v1-конфигурация успешна; v1+EXECUTION → `AuditConfigError`; v1 с v2-набором → `AuditConfigError`; произвольные метки (`ap_v1_other`, `custom_owner_label_xyz`, `ap_v3_future_attempt`) сохраняют v1-семантику; прежний ТЕКСТ ошибки v1 сохранён дословно; verify=False под v1 запрещён | passed |
| K8 | D / §5.7 №8 | два одинаковых v2-объекта → одинаковый хеш; внешняя выкладка формулы N-22 совпадает (формула НЕ изменена); v1≠v2 хеши; корректный provided принят; неверный provided (hex64-другой и «not-a-hash») → `AuditConfigError`; `from_mapping(as_dict())` → идентичная политика | passed |
| K9 | E / OI-3 | v2-Ledger принимает РЕАЛЬНУЮ verbatim-запись `order_created` H7.5 → корректный `AuditRecord` (record_sha256 == пересчёт SOURCE_SIX_FIELD == заявленный; payload verbatim; hex64) | passed |
| K10 | E / OI-3 | ВСЕ 11 kind реальных записей наблюдаются; якоря по таблице Stage 1 §4.2 (10 kind — честный None; order_not_created стандартный — decision_sha256 верхнего уровня, event_id/stream_epoch None; риск-вариант — все три якоря); `verify_chain()` → VERIFIED | passed |
| K11 | E / OI-3 | полный РЕАЛЬНЫЙ EJ-журнал через `observe_many` (порядок record_index; recovery_ack с rid=None доставлен); повтор — no-op (РОВНО те же объекты); `reconcile(ej)` → **RECONCILED** (EI-12+OI-1: атрибуция по имени класса), счётчики и digest согласованы; `verify_chain()` → VERIFIED | passed |
| K12 | F / §5.7 №5 | v1-chain валидна; v2-конфигурация на непустой v1-chain → `AuditConfigError` (genesis-привязка метки); никаких миграций: счётчик/journal/verify_chain v1-chain не изменены | passed |
| K13 | F / §5.7 №9 | v1-конфигурация (обе метки) на непустой v2-chain → `AuditConfigError`; РОВНО та же v2-конфигурация при рестарте легальна (UNRECOVERED → recover() → RECOVERED; OD-14-семантика без исключений); исходная v2-chain не изменена | passed |
| K14 | G / §5.7 №6 | `observe("EXECUTION", …)` под v1 (РЕАЛЬНАЯ запись H7.5) → `AuditInputError`; количество записей и состояние chain/journal после отказа не изменяются; `observe_many` — fail-closed до первой мутации; `verify_chain()` → VERIFIED; v1-гейт с v2-набором → `AuditConfigError` | passed |

Итого: **14/14 passed**. Перенесённый гейт Stage 1/OI-3 (observe-уровень
EXECUTION под разрешающей политикой на реальных записях) — исполнен
(K9–K11), включая `reconcile(ej) → RECONCILED`, предусмотренный
спецификацией для Stage 2+ (§3.1 стр.10 таблицы точек изменения).

## 5. Среда и команды запуска

| Параметр | Значение |
|---|---|
| Python | **3.11.6** (CPython 3.11.6 — целевая версия ТЗ §8; отдельный venv) |
| pytest | **9.2.0** |
| Платформа | Linux x86_64 (среда исполнителя; в среде владельца эквивалент `py -3.11 …`) |
| Флаги | `-B` (без .pyc) + `-p no:cacheprovider` (без .pytest_cache) |

Команды (из корня репозитория; каждая — НЕЗАВИСИМЫЙ процесс; весь
репозиторий одной pytest-командой НЕ запускался — известные
межмодульные конфликты импортов):

```
python3.11 -B -m pytest -p no:cacheprovider audit_ledger/tests -q
python3.11 -B -m pytest -p no:cacheprovider virtual_execution/tests -q
python3.11 -B -m pytest -p no:cacheprovider virtual_position/tests -q
python3.11 -B -m pytest -p no:cacheprovider risk_gate/tests -q
python3.11 -B -m pytest -p no:cacheprovider signal_interpretation/tests -q
python3.11 -B -m pytest -p no:cacheprovider decision_stream/tests -q
python3.11 -B -m pytest -p no:cacheprovider runtime_orchestration/tests -q
python3.11 -B -m pytest -p no:cacheprovider decision_engine/tests -q
python3.11 -B -m pytest -p no:cacheprovider audit_ledger/tests/test_group_j_execution_schema.py -q
python3.11 -B -m pytest -p no:cacheprovider audit_ledger/tests/test_group_k_policy_v2.py -q
```

## 6. Результаты прогонов (фактические; exit code каждого прогона = 0)

| Suite (§8 ТЗ) | passed | failed | skipped | Примечание |
|---|---|---|---|---|
| `audit_ledger/tests` (13 test-файлов) | **145** | 0 | 0 | 131 существующих (вкл. Stage 1 J1–J15) + 14 новых K1–K14; правок существующих тестов НЕТ |
| └ отдельный прогон Stage 2-гейта | **14** | 0 | 0 | `test_group_k_policy_v2.py` (команда §8 стр.10 ТЗ) |
| └ отдельный прогон Stage 1-гейта | **15** | 0 | 0 | `test_group_j_execution_schema.py` (команда §8 стр.9 ТЗ) |
| `virtual_execution/tests` | **312** | 0 | 0 | H7.5 НЕ изменён; suite без изменений |
| `virtual_position/tests` | **207** | 0 | 0 | защищённая регрессия |
| `risk_gate/tests` | **93** | 0 | 0 | защищённая регрессия |
| `signal_interpretation/tests` | **53** | 0 | 0 | защищённая регрессия |
| `decision_stream/tests` | **62** | 0 | 0 | защищённая регрессия |
| `runtime_orchestration/tests` | **85** | 0 | 0 | защищённая регрессия |
| `decision_engine/tests` | **180** | 0 | 0 | защищённая регрессия |
| **Итого** | **1137** | 0 | 0 | (145 уже включает 14 новых) |

Результаты каждого нового теста K1–K14 — таблица раздела 4 (14/14
passed). Ни один статус не объявлен без реального выполнения.

## 7. Доказательство неизменности H7.5 (ТЗ §8; §7 ТЗ)

1. **SHA-256-манифест до/после:** все 32 файла `virtual_execution/`
   поименованы и хешированы ДО начала изменений (база `ce944978…`) и
   ПОСЛЕ завершения всех работ: `sha256sum -c` — 32/32 OK, списки
   побитово идентичны (манифест-файл контроля сохранён в материалах
   исполнителя).
2. **git diff:** `git diff --stat HEAD -- virtual_execution/` — пусто
   (0 файлов, 0 строк).
3. Тесты H7.5 (312) проходят без изменений suite'а; H7.3.1 и ранее
   защищённые стадии — те же проверки (207/93/53/62/85/180 — PASS).

## 8. Подтверждение неизменности v1, публичного API и отсутствия включения EXECUTION в эксплуатацию

Неизменные контракты ТЗ §5 — подтверждение по каждому пункту:

1. `verify_layer_record_sha256=True` обязателен для v1 и v2; `=False`
   запрещён для обеих версий — общая проверка не изменена
   (`test_A8`, `test_K6`, `test_K7`);
2. формула `audit_config_sha256` не изменена — внешняя выкладка
   canonical_sha256({audit_policy_version, enabled_layers,
   verify_layer_record_sha256}) совпадает (`test_A7`, `test_K8`);
3. формат `AuditOperationPolicy.as_dict()` не изменён —
   `from_mapping(as_dict())` идентичен для v1 и v2 (`test_K1`, `test_K8`);
4. нормализация порядка прежняя (`test_K2`, `test_A7`);
5. genesis-привязка не изменена — genesis по-прежнему
   canonical_sha256({genesis, run_identity_sha256, audit_policy_version});
   метка v2 ⇒ РАЗНЫЙ genesis ⇒ механическая изоляция chain (`test_K12`,
   `test_K13`);
6. проверки совместимости непустого журнала не изменены
   (`_bind_nonempty_journal` не тронут; `test_I5`, `test_K12`, `test_K13`);
7. публичный API не изменён: `audit_ledger.__all__` не изменён
   (`test_K3`), сигнатуры не изменены (правки только внутри
   `__post_init__`; `test_I1`/`test_I3`/`test_I6` — PASS без правок);
8. `ledger.py`/`reconcile.py` — ноль изменений (git diff);
   `model.py` — только указанный участок (раздел 3.2);
9. H7.5 не изменён — раздел 7;
10. **EXECUTION НЕ включён в эксплуатацию:** Stage 2 добавляет ТОЛЬКО
    политику v2; glue НЕ создавался; никаких вызовов движка H7.5 из
    ядро-кода; `observe("EXECUTION")` под v1 по-прежнему fail-closed
    (`test_E2`, `test_J13`, `test_K14`); v2-политика допускает слой
    ТОЛЬКО на новой chain (OD-14/genesis — `test_K12`/`test_K13`);
    live trading запрещён (VIRTUAL EXECUTION ONLY).

Полнота diff: полный патч — `STAGE_2_DIFF.patch` в этой папке
(585 строк: dictionaries.py +26 строк, model.py +19/−1,
новый тест-файл 511 строк). Патч верифицирован: применяется к чистому
базовому commit `ce944978…` командой `git apply` и воспроизводит все
3 файла ПОБИТОВО.

## 9. BLOCKED / NOT RUN

**НЕТ.** Все обязательные проверки ТЗ Stage 2 выполнены: секции A–G
покрыты K1–K14 на РЕАЛЬНЫХ verbatim-записях H7.5; среда Python 3.11.6
(целевая) реальна; все прогоны состоялись с exit code 0; пост-проверки
(§8 ТЗ) пройдены: `__pycache__` — 0, `git diff --check` — чисто,
изменения РОВНО в разрешённых файлах, SHA-256 `virtual_execution/`
идентичен базе, `git diff` по `virtual_execution/` пуст.

Статус Stage 1: входит в базовый commit `ce944978…`; его фактическое
подтверждение вечерним локальным прогоном владельца обязательно до
окончательной приёмки ВСЕЙ интеграции (ТЗ, преамбула) — это граница
приёмки, а не BLOCKED поставки Stage 2.

## 10. Приложение

* `STAGE_2_DIFF.patch` — полный патч поставки (изменённые
  производственные файлы + новый тестовый файл; воспроизводится на
  базовом commit `ce944978…`);
* `SHA256_MANIFEST_STAGE_2.txt` — отдельный SHA-256-манифест поставки
  Stage 2 (корневой манифест репозитория НЕ затронут).

## 11. Итоговый статус

**READY FOR STAGE 2 AUDIT.**

Реализация Stage 2 выполнена РОВНО в разрешённых границах: две
константы-изменения (`V2_ENABLED_LAYERS` в `dictionaries.py`;
версионный гейт `ap_v2_execution` в `model.py`) + новый тестовый файл
K1–K14 на реальных verbatim-записях H7.5. v1-семантика сохранена
дословно (включая текст ошибки); `audit_config_sha256`/genesis/
публичный API не изменены; verify=False запрещён для обеих версий;
EXECUTION доступен ТОЛЬКО в v2 и ТОЛЬКО на новой цепочке; включения в
эксплуатацию НЕТ; H7.5 бит-в-бит не изменён. Окончательная приёмка —
отдельно, владельцем (аудит Stage 2); ACCEPTED не объявляется.
