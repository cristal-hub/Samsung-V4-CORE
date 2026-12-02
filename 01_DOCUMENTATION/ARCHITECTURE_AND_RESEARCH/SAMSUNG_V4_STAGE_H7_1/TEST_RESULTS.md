# SAMSUNG V4 — STAGE H.7.1
# TEST RESULTS — ФАКТИЧЕСКИЕ РЕЗУЛЬТАТЫ ПРОГОНОВ

**Дата:** 2026-12-02 (обновлено целевой коррекцией H.7.1.1 — Q7).
**Принцип:** все результаты ниже получены ФАКТИЧЕСКИМИ ПРОГОНАМИ в
рамках настоящей стадии (никакие результаты предыдущих стадий не
переносятся). Полные журналы прогонов сохранены в рабочих материалах
стадии (h71_ws/logs/run_py312_*.log, run_py313_*.log,
h71_verbose_py312.log, h711_py312_*.log, h711_py313_*.log,
h711_verbose_py312.log); в поставку не входят.

## 1. Окружение

| Параметр | Основной прогон | Вторичный прогон |
| --- | --- | --- |
| ОС | Linux (песочница исполнителя) | Linux (песочница исполнителя) |
| Python | **3.12.16** (`/home/z/.venv/bin/python3.12`) | **3.13.5** (`/usr/bin/python3.13`) |
| pytest | 9.0.2 | 9.2.0 (user-site) |
| Сторонние зависимости тестов | только pytest | только pytest |

* **Python 3.11.6 — НЕ ВЫПОЛНЕН** (ошибка окружения): бинарный
  интерпретатор 3.11.6 рабочей среды исполнителя утерян при
  перезапуске песочницы (остатки `python311/` и venv без бинаря,
  `python3.11: No such file or directory`). Эталонная пара
  «3.11.6 + 3.12.16» (прецедент H.6.1.3) исполнена как
  «3.12.16 + 3.13.5». Это ОТКЛОНЕНИЕ ОКРУЖЕНИЯ, а не результат тестов;
  зафиксировано в IMPLEMENTATION_REPORT.md §5 и CHANGE_REPORT.md §6.
* Вторичные интерпретаторы 3.11/3.12/3.13 из `/usr/bin`:
  `/usr/bin/python3` → 3.13.5; `/usr/bin/python3.12` отсутствует
  (кроме `/home/z/.venv/bin/python3.12`).

## 2. Итоговые счётчики (фактические; после коррекции H.7.1.1)

| Набор | Эталон ТЗ §17 | Python 3.12.16 | Python 3.13.5 | Статус |
| --- | --- | --- | --- | --- |
| **H.7.1** `signal_interpretation/tests` | все новые PASSED | **53 passed** (0.65s) | **53 passed** (0.57s) | ✅ |
| H.7.0 `decision_stream/tests` | 62 passed | **62 passed** (0.89s) | **62 passed** (0.73s) | ✅ |
| H.6 `decision_engine/tests` | 180 passed | **180 passed** (11.55s) | **180 passed** (5.49s) | ✅ |
| H.2 `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | 159 passed, 1 skipped | **159 passed, 1 skipped** (0.88s) | **159 passed, 1 skipped** (0.74s) | ✅ |
| H.3 `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests` | 150 passed | **150 passed** (1.58s) | **150 passed** (1.35s) | ✅ |
| H.5 `runtime_orchestration/tests` | 85 passed | **85 passed** (0.95s) | **85 passed** (0.87s) | ✅ |

Сводный счётчик основного прогона (3.12.16):
**689 passed, 1 skipped** (53 + 62 + 180 + 159 + 150 + 85 passed;
1 skipped — H.2, эталонный skip). Ни одного failed/error.

Прогоны ЦЕЛЕВОЙ КОРРЕКЦИИ H.7.1.1 выполнены заново после изменений
(не перенесены из поставки H.7.1): 2026-12-02, обе версии Python,
команды §3; счётчики регрессии H.7.0/H.6/H.2/H.3/H.5 соответствуют
эталонам.

## 3. Точные команды запуска (из корня репозитория)

```bash
# Основной прогон — Python 3.12.16, pytest 9.0.2
python3 -m pytest signal_interpretation/tests -q --no-header                 # 53 passed
python3 -m pytest decision_stream/tests -q --no-header                       # 62 passed
python3 -m pytest decision_engine/tests -q --no-header                       # 180 passed
python3 -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q --no-header
                                                                             # 159 passed, 1 skipped
python3 -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q --no-header
                                                                             # 150 passed
python3 -m pytest runtime_orchestration/tests -q --no-header                 # 85 passed

# Вторичный прогон — Python 3.13.5, pytest 9.2.0
/usr/bin/python3.13 -m pytest signal_interpretation/tests -q --no-header     # 53 passed
/usr/bin/python3.13 -m pytest decision_stream/tests -q --no-header           # 62 passed
/usr/bin/python3.13 -m pytest decision_engine/tests -q --no-header           # 180 passed
/usr/bin/python3.13 -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q --no-header
                                                                             # 159 passed, 1 skipped
/usr/bin/python3.13 -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q --no-header
                                                                             # 150 passed
/usr/bin/python3.13 -m pytest runtime_orchestration/tests -q --no-header     # 85 passed

# Подробный отчёт матрицы H.7.1 (по группам A–F)
python3 -m pytest signal_interpretation/tests -v --no-header
```

Предусловия: репозиторий `Samsung-V4-CORE`, ветка `main`, поставка
H.7.1 распакована в корень (каталоги `signal_interpretation/` и
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_1/`);
запуск ИЗ КОРНЯ репозитория. SHA-гейт conftest H.7.1 запрещает запуск
на изменённом H.2 (якорь
`41da257508c9867862f36947e54f93f9d095202a768cd3250cb3222020871090`
для `strategy_definitions/model.py` — прецедент conftest
H.3/H.5/H.6/H.7.0).

## 4. Матрица H.7.1 по группам (53 теста, фактический прогон после коррекции H.7.1.1)

| Группа | Файл | Тестов | Содержание |
| --- | --- | --- | --- |
| A — Decision ↔ Signal Mapping | test_a_decision_signal_mapping.py | **17** | все 6 значений Q-6 → 4 значения словаря; DECISION_ERROR → ERROR_SIGNAL (не NO_SIGNAL) + продолжение потока (V-12=A); закрытость таблицы (ключи = DecisionKind); неизвестный decision; статусы вне закрытых наборов; противоречие decision ↔ статусы (P-25); инвариант Q-7 для EXIT_REJECTED (Q7-1: EXIT_INDETERMINATE в exit_part.reasons → StateError без SignalRecord/мутаций, вкл. mixed-вариант и fail-closed непроверяемых причин; Q7-2: корректный EXIT_REJECTED → NO_SIGNAL; Q7-3: независимость после отказа — коррекция H.7.1.1); отсутствие обязательных полей result; тип входа; перенос родословной/score/threshold verbatim |
| B — Детерминизм и SHA-256 | test_b_determinism_sha256.py | **6** | одинаковый вход → одинаковый SignalRecord/sha; canonical JSON воспроизводим и не зависит от порядка ключей; смена версии политики → другой sha; изменение КАЖДОГО из 17 identity-полей → другой sha; processing/system timestamp не влияет (полей нет; метка владельца вне identity журнала); digest журнала воспроизводим |
| C — Идемпотентность | test_c_idempotency.py | **5** | повтор decision_sha256 → StateError, запись не изменяется; разные решения обрабатываются; одинаковый sha у разных экземпляров не конфликтует; дубликатов в журнале нет; снимок состояния до/после отказа идентичен |
| D — RESET и изоляция | test_d_reset_isolation.py | **6** | RESET очищает реестр только целевого экземпляра (новая эпоха обрабатывается, старая отклоняется); история сохраняется; повтор RESET — no-op (реестр не очищается повторно, audit reset_repeat); новая эпоха OK / старая эпоха StateError; параллельная работа двух экземпляров; RESET одного экземпляра не затрагивает другой |
| E — Иммутабельность и ошибки | test_e_immutability_errors.py | **11** | frozen dataclass; deep-freeze вложенных Mapping; append-only журнал; NaN/Infinity; неверные типы (bool/int, score, идентификаторы, hex64); неизвестный signal_kind; strength_basis ≠ None при v1; некорректная родословная (гейт DC-1 + верификация sha DC-5); повреждённая структура → EvaluationError + audit-диагностика + продолжение потока; тип входа apply_reset/метка владельца; StateError не маскируется |
| F — AST / Security | test_f_ast_security.py | **8** | нет сети/брокерских SDK; нет файлового I/O; нет часов/случайности/потоков/async; нет приватных обращений к H.6/H.7.0; нет обратных импортов из принятых пакетов; нет сторонних зависимостей; нет торговых маркеров/индикаторов/вызовов; состав пакета + ограничители шапок + полный API + конструктор без параметров |
| **Итого** | | **53** | |

Существующие тесты H.2/H.3/H.5/H.6/H.7.0 НЕ изменялись (см.
PREVIOUS_STAGES_IMMUTABILITY_REPORT.md §2); зелёный результат получен
без правок чужих тестов.

## 5. Пропуски и нереализованные проверки

* Пропущено 1: тест H.2 (`1 skipped`) — ЭТАЛОННОЕ значение регрессии
  (прецедент всех стадий; неизменяемо исполнителем).
* Тесты H.7.1 не пропускают ничего (0 skipped, 0 xfail).
* Python 3.11.6 — прогон не выполнен (ошибка окружения, §1).

## 6. Тестовая инфраструктура H.7.1

* `conftest.py` — bootstrap путей принятых пакетов (прецедент
  H.3/H.5/H.6/H.7.0) + SHA-гейт якоря H.2.1.1 + маркер
  `infrastructure`.
* `h71_test_fixtures.py` — фабрики: среда demo (H.6-фабрика h6f +
  Reader H.7.0 + Interpreter), exit-среда (прецедент группы F H.6 —
  exit-правила на принятых exit-блоках каталога H.2),
  DECISION_ERROR через ПУБЛИЧНУЮ фабрику h7f.build_error_result,
  rebuild_dc1()/with_unique_sha() для структурно-валидных негативных
  вариантов, make_reset_notice() для DC-2.
* Все входы Interpreter'а в тестах — DC-1/DC-2, полученные через
  публичный API Reader'а H.7.0 (ТЗ §3); кроме явно помеченных
  «прямых конструирований» DC-1/DC-5 для fail-closed-сценариев
  (прецедент test_A10 H.7.0).
