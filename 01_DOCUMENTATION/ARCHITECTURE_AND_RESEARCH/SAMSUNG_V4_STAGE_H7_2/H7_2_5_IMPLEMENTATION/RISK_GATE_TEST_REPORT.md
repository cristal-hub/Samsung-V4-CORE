# SAMSUNG V4 — STAGE H.7.2.5
# RISK_GATE_TEST_REPORT — ФАКТИЧЕСКИЕ РЕЗУЛЬТАТЫ ПРОГОНОВ

**Дата:** 2026-12-03.
**Принцип:** все результаты ниже получены ФАКТИЧЕСКИМИ ПРОГОНАМИ в
рамках настоящей стадии (никакие результаты предыдущих стадий не
переносятся — требование ТЗ). Полные журналы прогонов сохранены в
рабочих материалах стадии (h725_logs/regression_py312.log,
regression_py313.log); в поставку не входят.

---

## 1. Окружение

| Параметр | Основной прогон | Вторичный прогон |
| --- | --- | --- |
| ОС | Linux (песочница исполнителя) | Linux (песочница исполнителя) |
| Python | **3.12.16** (`/home/z/.venv/bin/python3.12`) | **3.13.5** (`/usr/bin/python3.13`) |
| pytest | 9.0.2 | 9.2.0 |
| Сторонние зависимости тестов | только pytest | только pytest |

Эталонная пара версий соответствует предыдущим стадиям (Python
3.12.16 и 3.13.5 — TEST_RESULTS.md H.7.1.1).

## 2. Точные команды запуска (из корня репозитория)

```bash
# Основной прогон — Python 3.12.16, pytest 9.0.2
python3 -m pytest risk_gate/tests -q --no-header                  # 93 passed
python3 -m pytest signal_interpretation/tests -q --no-header      # 53 passed
python3 -m pytest decision_stream/tests -q --no-header            # 62 passed
python3 -m pytest decision_engine/tests -q --no-header            # 180 passed
python3 -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q --no-header
                                                                  # 159 passed, 1 skipped
python3 -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q --no-header
                                                                  # 150 passed
python3 -m pytest runtime_orchestration/tests -q --no-header      # 85 passed

# Вторичный прогон — Python 3.13.5, pytest 9.2.0
python3.13 -m pytest risk_gate/tests -q --no-header               # 93 passed
python3.13 -m pytest signal_interpretation/tests -q --no-header   # 53 passed
python3.13 -m pytest decision_stream/tests -q --no-header         # 62 passed
python3.13 -m pytest decision_engine/tests -q --no-header         # 180 passed
python3.13 -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q --no-header
                                                                  # 159 passed, 1 skipped
python3.13 -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q --no-header
                                                                  # 150 passed
python3.13 -m pytest runtime_orchestration/tests -q --no-header   # 85 passed
```

Примечание о «полном общем pytest» (прецедент всех предыдущих стадий,
TEST_RUN_INSTRUCTIONS.md H.7.1): наборы запускаются ПОСУИТНО одной
командой на набор. Однопроцессный объединённый запуск
`decision_stream/tests` и `signal_interpretation/tests` невозможен без
изменения существующих тестов: оба набора содержат одноимённый модуль
`h7_test_fixtures.py` (импортируются по имени без пакета — принятая
конвенция); совмещение в одном процессе даёт конфликт имён модулей
Python. Это свойство СУЩЕСТВУЮЩЕЙ тестовой инфраструктуры принятых
стадий (не созданной H.7.2.5); параллельная дублирующая тестовая
инфраструктура не создавалась. Суммарный прогон = сумма посуитных
прогонов одной последовательности команд (§2/§3).

## 3. Итоговые счётчики (фактические)

| Набор | Эталон | Python 3.12.16 | Python 3.13.5 | Статус |
| --- | --- | --- | --- | --- |
| **H.7.2.5** `risk_gate/tests` | все новые PASSED | **93 passed** (1.02s) | **93 passed** (0.94s) | ✅ |
| H.7.1 `signal_interpretation/tests` | 53 passed | **53 passed** (0.64s) | **53 passed** (0.57s) | ✅ |
| H.7.0 `decision_stream/tests` | 62 passed | **62 passed** (0.88s) | **62 passed** (0.79s) | ✅ |
| H.6 `decision_engine/tests` | 180 passed | **180 passed** (11.46s) | **180 passed** (5.56s) | ✅ |
| H.2 `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | 159 passed, 1 skipped | **159 passed, 1 skipped** (0.89s) | **159 passed, 1 skipped** (0.75s) | ✅ |
| H.3 `Samsung_V4_STAGE_H3/…/tests` | 150 passed | **150 passed** (1.64s) | **150 passed** (1.36s) | ✅ |
| H.5 `runtime_orchestration/tests` | 85 passed | **85 passed** (1.02s) | **85 passed** (0.90s) | ✅ |

Сводный счётчик основного прогона (3.12.16): **782 passed, 1 skipped**
(93 + 53 + 62 + 180 + 159 + 150 + 85 passed; 1 skipped — H.2,
эталонный skip). Ни одного failed/error.

Все эталонные значения предыдущих стадий воспроизведены; ни один тест
предыдущих стадий НЕ изменялся для получения зелёного результата.

## 4. Матрица тестов H.7.2.5 (93 теста, группы A–I)

| Группа | Файл | Кол-во | Закрывает (ТЗ H.7.2.5 §5; IMPLEMENTATION_ROADMAP.md §3) |
| --- | --- | --- | --- |
| **A — Profile** | test_a_profile.py | 12 | корректный профиль (A1); некорректная структура → ConfigError (A2); ПУСТОЙ constraints запрещён (A3); тип лимита по группе (A4); fail-closed sha (A5); set_profile отвергает не-профиль/пустой rid (A6); deep-freeze constraints (A7); scope mismatch / изоляция rid (A8); обновление в разрешённом состоянии (A9); запрет обновления при занятом реестре → StateError (A10); повторная установка того же профиля — no-op (A11); ConfigError без мутаций состояния/журнала (A12) |
| **B — RiskContext** | test_b_risk_context.py | 13 | корректный контекст (B1); класс A при конструировании: типы/NaN/±Infinity/разделы/хеш (B2, параметризовано); двусторонняя согласованность разделов (B3); класс A на границе Risk Gate без побочных эффектов (B4); не-RiskContext объект (B5); класс B foreign: rid/run/instrument (B6, параметризовано); payload integrity-записи (B7); класс B stale state_version (B8); класс B чужой stream_epoch (B9); одновременные нарушения (B10); отсутствие данных — НЕ класс A (B11) |
| **C — ENTRY** | test_c_entry.py | 13 | ENTRY без профиля → BLOCKED/RISK_POLICY_ABSENT, финальный (C1); ENTRY без профиля + связный контекст (C2); прохождение всех обязательных групп → PERMITTED (C3); блокировка при срабатывании лимита (C4); INDETERMINATE при недостатке обязательных данных (C5); отсутствие ложного PASS при частичных данных (C6); ноль включённых групп — явная конфигурация → PERMITTED (C7); отключённая группа в not_applicable (C8); канонический lex-порядок оценки (C9); семантика MIN_PERIOD_PNL (C10); класс B приоритетнее RISK_POLICY_ABSENT (C11); класс B при наличии профиля (C12); класс A приоритетнее RISK_POLICY_ABSENT (C13) |
| **D — EXIT** | test_d_exit.py | 10 | EXIT без профиля и контекста → PERMITTED integrity-only (D1); EXIT с профилем без контекста (D2); EXIT с корректным контекстом (D3); EXIT с некорректной структурой → класс A (D4); не-контекст объект (D5); EXIT с foreign контекстом → класс B (D6); EXIT со stale контекстом → класс B (D7); context=None — не mismatch (D8); ENTRY-группы не применяются к EXIT — veto-лимит не блокирует (D9); EXIT никогда BLOCKED/INDETERMINATE (D10) |
| **E — Verdict** | test_e_verdict.py | 10 | все статусы достижимы (E1); инвариант allowed ⇔ PERMITTED + reason-коды (E2); детерминированность verdict_sha256 (E3); неизменность входных объектов (E4); самоверификация identity (E5); отсутствие недокументированных enum-значений (E6); отсутствие processing_timestamp в вердикте (E7); родословная verbatim + S-4 (E8); инварианты групповых полей §2.3.9–§2.3.11 (E9); frozen-иммутабельность вердикта (E10) |
| **F — Idempotency** | test_f_idempotency.py | 13 | повтор финального сигнала → StateError (F1); duplicate input (F2); INDETERMINATE занимает слот, повтор запрещён даже после доставки данных (F3); ERROR не занимает слот: retry после исправления → ровно один финальный вердикт (F4); класс A без изменений реестра/журнала (F5); класс B без изменений реестра (F6); RESET очищает реестр и ставит floor (F7); изоляция RESET по экземплярам (F8); повторный RESET — no-op + reset_repeat; устаревший RESET → StateError (F9); RESET не удаляет профиль (F10); verdict_for возвращает только финальные (F11); state_snapshot детерминирован (F12); протокол apply_reset (F13) |
| **G — Failure safety** | test_g_failure_safety.py | 7 | ошибка валидации — ноль побочных эффектов (G1); StateError не маскируется (G2); изоляция дефекта оценки: одна диагностика, реестр чист, следующие элементы штатно (G3); отсутствие частичных мутаций при дефекте сборки (G4); корректное состояние после серии отказов (G5); append-only и иммутабельность журнала (G6); протокол маршрутизации NO_SIGNAL/ERROR_SIGNAL — ноль побочных эффектов (G7) |
| **H — Determinism** | test_h_deterministic_replay.py | 6 | одинаковые входы → бит-в-бит одинаковые результаты (H1); отсутствие случайных значений/счётчиков в identity (H2); отсутствие зависимости от системного времени (H3); отсутствие зависимости от порядка незначимых внутренних операций (H4); replay потока вердиктов (H5); отсутствие сети/времени в ядре (H6) |
| **I — AST/Security** | test_i_ast_security.py | 9 | нет сети/брокерских SDK (I1); нет файлового I/O и внешних операций (I2); нет часов/случайности/потоков/async (I3); нет импортов H.7.3/H.7.4/H.7.5 (I4); нет приватных обращений к принятым компонентам (I5); нет обратных импортов risk_gate из принятых пакетов (I6); нет сторонних зависимостей (I7); нет торговой логики в литералах/вызовах (I8); состав пакета + ограничители шапок + полный __all__ + конструктор без параметров (I9) |

Итого: 12 + 13 + 13 + 10 + 10 + 13 + 7 + 6 + 9 = **93 теста**.
Тесты проверяют не только позитивные случаи, но и отсутствие
побочных эффектов после ошибок (дельта-проверки полного снимка
состояния и digest журнала — G1/G5/G7 и др.).

## 5. Инварианты DC-6, подтверждённые тестами

1. `allowed=True` ⇔ `verdict_status=PERMITTED` (E2).
2. `PERMITTED ⇒ evaluation_complete=True` (E2, D1–D3).
3. EXIT-исходы ⊆ {PERMITTED, ERROR}; EXIT никогда BLOCKED/
   INDETERMINATE (D9/D10); `not_applicable_groups` = полный реестр
   для EXIT (D1/D3).
4. INDETERMINATE — только ENTRY, непустой `not_evaluated_groups`,
   занимает слот (C5, F3).
5. ERROR (класс B) — audit-only: не занимает слот; retry после
   исправления контекста даёт ровно один финальный вердикт
   (F4, B6–B10, D6–D7).
6. Класс A — без вердикта, без записей, без мутаций (B2–B5, F5, G1).
7. Fail-closed профиля/контекста подтверждён (A2–A5, B2–B4).
8. Вердикты — только через RiskJournal (append-only; не более одной
   kind=verdict записи на signal_sha256 в пределах (rid, эпоха) —
   F1/F2/G6).

## 6. SHA-гейт принятой базы

`risk_gate/tests/conftest.py` содержит SHA-гейт (прецедент conftest
H.3/H.5/H.6/H.7.0/H.7.1): `strategy_definitions/model.py` обязан быть
принятым якорем H.2.1.1 (`41da257508c9867862f36947e54f93f9d095202a
768cd3250cb3222020871090`); запуск тестов H.7.2.5 на изменённой базе
запрещён (RuntimeError до старта тестов). Гейт сработал штатно во
всех прогонах.

## 7. Неизменность защищённых компонентов

Проверка: `diff -r` рабочей копии против снимка базового commit
`7a87c20a38487e64d8191eacaeffcfe5cb855b76` (исключения: .git,
__pycache__ и новые файлы поставки) — расхождений НЕТ; уникальные
файлы рабочей копии — только `risk_gate/` и
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_2/
H7_2_5_IMPLEMENTATION/`. Защищённые каталоги (`candidate/`,
`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`, `Samsung_V4_STAGE_H3/`,
`runtime_orchestration/`, `decision_engine/`, `decision_stream/`,
`signal_interpretation/`, документация предыдущих стадий и все
существующие документы H.7.2) побайтово идентичны базе.
Дополнительный контроль — тест I6 (строковый скан принятых пакетов
на упоминания risk_gate: 0 файлов) и тест I5 (AST-запрет приватных
обращений).

## 8. Пропуски и нереализованные проверки

* Пропущено 1: тест H.2 (`1 skipped`) — ЭТАЛОННОЕ значение регрессии
  (прецедент всех стадий; неизменяемо исполнителем).
* Тесты H.7.2.5 не пропускают ничего (0 skipped, 0 xfail).

## 9. Известные особенности тестовой инфраструктуры

1. Одноимённые fixture-модули `h7_test_fixtures.py` в наборах H.7.0 и
   H.7.1 (существующая конвенция принятых стадий) делают невозможным
   объединённый однопроцессный запуск этих двух наборов; см. §2 —
   посуитный запуск является установленной конвенцией репозитория.
2. `conftest.py` H.7.2.5 подключает тестовые каталоги H.6/H.7.0/H.7.1
   к `sys.path` (прецедент H.7.1) для потребления принятых
   fixture-фабрик; при изолированном запуске набора H.7.2.5 путь
   текущего набора добавляется автоматически.

## 10. Ограничения прогонов

* Прогоны выполнены в песочнице исполнителя (Linux); локальное
  тестирование владельцем на других платформах — за владельцем
  (ТЗ PART 12).
* Прогоны не выполняли сетевых запросов, файловой персистентности и
  обращений к часам: тестовая инфраструктура наследует
  детерминированные fixture-фабрики H.6/H.7.0/H.7.1.
