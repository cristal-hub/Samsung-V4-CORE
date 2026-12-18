# CORRECTION 01 — НЕЗАВИСИМАЯ ВЕРИФИКАЦИЯ И ПОДГОТОВКА ИНТЕГРАЦИИ

Репозиторий: https://github.com/cristal-hub/Samsung-V4-CORE
Ветка: `correction/owner-01-fixed` (HEAD `67f9585e7cb9fdd5955691231fcb074d34ad9af7`)
База сравнения: `main` (HEAD `d9c1353a9f7d7ee693f6755493d7b4b5dcefa155`)
Дата проверки: 2026-12-18
Исполнитель проверки: GLM (независимый, среда Linux — см. раздел D)

---

## A. Результат

| Пункт | Вердикт |
|---|---|
| **Correction 01 (реализация шести исправлений)** | **PASS по коду** — все шесть пунктов реализованы корректно и соответствуют ТЗ (проверено независимым чтением кода, см. Контрольную точку 2) |
| **Correction 01 (ветка в целом, как есть)** | **BLOCKED** — в HEAD ветки падают 4 ранее существовавших теста, кодирующих до-коррекционное поведение (см. G-1) |
| **Интеграция** | **NOT READY** — до применения минимального патча к 4 устаревшим тестам и повторной верификации. Патч подготовлен и проверен: [proposed_minimal_test_fix.patch](proposed_minimal_test_fix.patch) |

Ключевой факт: заявленные владельцем результаты «95 passed» для
`historical_backtest/tests` соответствуют **main** (на main ровно 95 passed),
а не HEAD коррекционной ветки (101 тест, 4 failed). Полный повтор запусков
см. в разделе D.

---

## B. Git

| Параметр | Значение |
|---|---|
| HEAD main | `d9c1353a9f7d7ee693f6755493d7b4b5dcefa155` — «Add files via upload» |
| HEAD correction | `67f9585e7cb9fdd5955691231fcb074d34ad9af7` — «Fix historical backtester owner correction 01» — **совпадает с заявленным в задании** |
| Общий предок (merge-base) | `d9c1353a…` — то есть **текущий HEAD main**: ветка создана прямо на актуальном main, main после ветвления не двигался |
| Merge | fast-forward; `git merge-tree --write-tree` → чистое дерево `5b07c27a…`, exit 0, **конфликтов нет** (проверено in-memory, рабочее дерево не затронуто) |
| Diff main…correction | 9 файлов: 7 modified, 2 added, 0 deleted; +133 / −51 строк; полный diff: [correction01_main_vs_correction.diff](correction01_main_vs_correction.diff) |
| Коммиты ветки | 9 (`441e4fe` → `67f9585`); каждый коммит изменяет ровно 1 файл; все — в `historical_backtest/`; тема каждого — Correction 01 |
| Защищённые области | 0 изменённых файлов (H2, H3, документации H4/H5/H7 в `01_DOCUMENTATION/`, historical_engine, virtual_position, virtual_execution, risk_gate и др.) |
| Незаявленные изменения / случайные файлы | не обнаружены; состав совпадает с заявленным перечнем 1:1 |
| Pull Request | **НЕ создан**: (а) этап 3 не пройден веткой как есть — по правилу ТЗ интеграция не готовится до прохождения этапов; (б) в среде проверки нет учётных данных GitHub (push запрашивает username, `gh` отсутствует). Текст PR подготовлен: [PR_DESCRIPTION_PREPARED.md](PR_DESCRIPTION_PREPARED.md), compare-URL: `https://github.com/cristal-hub/Samsung-V4-CORE/compare/main...correction/owner-01-fixed` |
| main | не изменён (ни удалённо, ни локально) |

---

## C. Изменённые файлы (все — Correction 01)

| Файл | Статус | Суть изменения |
|---|---|---|
| `historical_backtest/runner.py` | M | BAR_CLOSED: валидация payload (fail-closed `bar_close_missing`) и `update_mark` ПЕРЕД `composition.run`; прежнее запоздалое обновление mark удалено из `_after_event`; порядок остальных шагов §5.6 сохранён |
| `historical_backtest/cost_model.py` | M | `round_price` с `tick_size`: округление к кратности тика; BUY → ROUND_CEILING, SELL → ROUND_FLOOR (в неблагоприятную сторону); валидация tick (finite, > 0); fallback на price_precision сохранён |
| `historical_backtest/config.py` | M | `tick_size` инструмента стал обязательным (`_require_positive_number`): отказ при отсутствии/0/отрицательном/NaN/±inf/bool/не-числе |
| `historical_backtest/trade_journal.py` | M | `total_costs = entry_commission + exit_commission` (slippage исключён — уже внутри цен исполнения и gross PnL; отображается отдельными полями) |
| `historical_backtest/report.py` | M | Profit Factor по чистым результатам: `net_wins / abs(net_losses)`; `_max_drawdown(curve, initial_capital)` — просадка от начального капитала, abs/pct-максимумы независимо |
| `historical_backtest/portfolio.py` | M | `unrealized_total()` fail-closed: открытая позиция без mark → RuntimeError (ранее — молчаливый пропуск); торговая логика не тронута |
| `historical_backtest/tests/test_owner_correction_01.py` | A | 6 новых тестов: tick-округление и adverse-исполнение; отказ bad tick; просадка от начального капитала; состав total_costs; обязательность tick_size; fail-closed портфеля |
| `historical_backtest/OWNER_CORRECTION_01_REPORT.md` | A | Отчёт предыдущего исполнителя (краткий, содержательно соответствует внесённым изменениям) |
| `historical_backtest/SHA256SUMS.txt` | M | Манифест обновлён под фактическое содержимое ветки (независимо перепроверен — раздел E) |

---

## D. Тесты

### Окружение

| Параметр | Среда проверки (фактическая) | Среда владельца (заявленная) |
|---|---|---|
| ОС | Linux x86_64 (изолированная песочница) | Windows |
| Python | 3.11.18 (CPython, установлен через uv) | 3.11 |
| pytest | 9.2.0 | — |
| Команда | `python -m pytest -q -W error::FutureWarning <suite>` | `py -3.11 -m pytest -q -W error::FutureWarning <suite>` |

Ограничение зафиксировано честно: среда не Windows; Windows-запуски
**не имитировались**. Python 3.11 установлен целенаправленно, чтобы
совпасть по мажорной версии с окружением владельца.

### Фактические запуски (полный клон ветки на HEAD `67f9585`)

| # | Команда | Набор | Результат |
|---|---|---|---|
| 1 | `pytest -q -W error::FutureWarning historical_backtest/tests` | ветка `67f9585`, **как есть** | **4 failed, 97 passed** (всего 101) |
| 2 | `pytest -q -W error::FutureWarning historical_engine/tests` | ветка `67f9585` | **831 passed** (совпадает с заявлением владельца) |
| 3 | `pytest -q -W error::FutureWarning virtual_position/tests` | ветка `67f9585` | **207 passed** («все зелёные» — совпадает) |
| 4 | `pytest -q -W error::FutureWarning historical_backtest/tests` | **main** `d9c1353` | **95 passed, 0 failed** — заявленные владельцем «95 passed» соответствуют main, не ветке |
| 5 | `pytest -q -W error::FutureWarning historical_backtest/tests` | ветка + **минимальный патч** | **101 passed, 0 failed** |
| 6 | `pytest -q -W error::FutureWarning historical_engine/tests` | ветка + **минимальный патч** | **831 passed** |
| 7 | `pytest -q -W error::FutureWarning virtual_position/tests` | ветка + **минимальный патч** | **207 passed** |
| 8 | `pytest --collect-only -q` (корень репозитория) | ветка `67f9585` | **16 ошибок сбора** (pre-existing, см. G-2), 4279 тестов собраны |

Диагностика промежуточного артефакта: первый запуск набора 2 из
git-worktree (не полный клон) давал 1 ложный сбой
`test_hep12_s2_filesystem_safety` — тест инвентаризирует весь корень
репозитория **включая каталог `.git/`**, которого в linked-worktree нет
(`.git` там — файл). Из полного клона: 831 passed. Код не при чём;
в отчёте учтены только результаты полного клона.

### Проверка качества новых тестов Correction 01

- Проверяют **реальное поведение реальных функций** (`round_price`,
  `BacktestCostModel.execution_price`, `_max_drawdown`, `_build_trade`,
  `parse_config`, `BacktestPortfolio.unrealized_total`) — mock-маскировки
  дефектов нет;
- Есть **отрицательные случаи** (tick=0 → ValueError; отсутствие
  tick_size и tick=inf → BacktestConfigError; mark без позиции → RuntimeError);
- **Детерминированы** (фиксированные Decimal-значения, без времени/рандома);
- Не ослабляют существующие проверки безопасности; white-box доступ
  `p._open[...]` в одном тесте — приемлем для юнит-проверки fail-closed;
- Замечание (не блокер): у изменения runner.py нет отдельного юнит-теста
  на момент обновления mark; поведение покрыто косвенно всей сквозной
  свитой (101 тест, включая end-to-end прогоны).

---

## E. SHA256

| Параметр | Значение |
|---|---|
| Проверенных записей | **31** |
| Совпадений с фактическим содержимым | **31 / 31** |
| Расхождений | **0** |
| Файлов на диске без записи в манифесте | 1 — сам `SHA256SUMS.txt` (self-hash отсутствует — допустимо по ТЗ §6.5) |
| Дубликаты / битый формат / отсутствующие файлы | 0 / 0 / 0 |
| Покрытие файлов Correction 01 | все 8 содержательных файлов присутствуют в манифесте с хэшами ветки |
| Прочие манифесты проекта | не изменялись |

Вывод: манифест обновлён корректно, устаревших хэшей нет; механическая
подмена не требуется — происхождение хэшей подтверждено пересчётом
от содержимого.

---

## F. Безопасность

| Проверка | Результат |
|---|---|
| Изменения защищённых стадий (H2, H3, H4, H5, H7+H7.5, SF-0/1/2) | **отсутствуют** (0 файлов) |
| Исторический движок за пределами historical_backtest | не изменён |
| Торговая стратегия, пороги, параметры | `configs/backtest/*.json` и `tests/conftest.py` **байт-в-байт идентичны** main и ветке (комиссии 0.05%/0.05%, проскальзывание 0.02%, пороговые значения не тронуты) |
| Импорт реальных брокерских клиентов | **отсутствует** (скан 9 изменённых файлов + всего пакета: 0 реальных совпадений, 28 — только в комментариях о запрете) |
| Сетевые запросы из historical_backtest | **отсутствуют** (requests/httpx/aiohttp/socket/urllib — нет) |
| Создание реальных заявок | **отсутствует** (place/post/cancel-order паттернов нет) |
| Обход sandbox-защит | **отсутствует**; `EXECUTION_DISABLED` импортируется и проверяется fail-closed (строки 41/58/60 runner.py — существовали и на main, не новы) |
| Изменение глобального execution-disabled режима | **отсутствует** |
| Утечка данных из будущего (look-ahead) | **отсутствует**: детерминированная сортировка драйвера `(parse_event_time(event_time), figi)`; mark — только close текущей закрытой свечи; исполнение ордеров по OPEN следующей свечи (NEXT_BAR_OPEN); трейлинг/BE — со следующей свечи |
| Двойной учёт комиссий/проскальзывания | **отсутствует**: slippage — только внутри цен исполнения и gross PnL; `net = gross − комиссии` единственный вычет (portfolio.on_exit + trade_journal + report согласованы; VPM FeesPolicy нулевой) |
| Изоляция backtest execution stack | подтверждена: composition/VPM со своими нулевыми политиками, отдельный cost model, никакой связи с реальным контуром |
| ARCHIVE/пользовательские файлы | не удалялись, не перезаписывались |
| Git-операции | без commit/push/PR/force-push/reset; только fetch (read-only) + локальные клоны/рабочие копии вне main |

---

## G. Обнаруженные проблемы

### G-1 (блокер интеграции, в пределах historical_backtest) — 4 устаревших теста

На HEAD ветки падают 4 **ранее существовавших** теста, кодирующих
до-коррекционное поведение. Реализация корректна — устарели ожидания:

| Тест | Причина | Фактический механизм |
|---|---|---|
| `test_backtest_report.py::test_max_drawdown_computed_from_equity_curve` | старая сигнатура API | вызов `_max_drawdown(points)` без обязательного теперь `initial_capital` → TypeError. Ожидаемые значения (dd 1200; pct 1200/101000×100) при корректном вызове совпадают с новым алгоритмом |
| `test_risk_management.py::test_stop_loss_integration_closes_position` | старое округление | ref 128.5317 → raw 128.50599… → старый HALF_UP к 2 знакам давал 128.51; новый adverse tick-rounding (SELL вниз к tick 0.01) даёт **128.50**. Ожидания gross/commission/net обновляются согласованным пересчётом (−133.00 / 6.4250 / −145.9165) |
| `test_trading_costs.py::test_sell_slippage_and_commission_manual_arithmetic` | старое округление | ожидает exec 100.9798 — цену, **недостижимую на бирже при tick 0.01** (не кратна тику). Именно это и есть дефект, который Correction 01 устраняет. Новый exec = 100.97; notional 10097.00; комиссия 5.0485 |
| `test_trading_costs.py::test_gross_net_no_double_counting` | следствие предыдущего | gross пересчитывается: (100.97 − 100.02)×100 = 95.00 (вместо 95.98 на неисполнимой цене) |

Все остальные тесты, завязанные на исполнение
(`test_buy_slippage…`, `test_short_direction…`, `test_gap_through_stop…`,
`test_integration_costs_match_manual_trade`), проходят при обеих
семантиках — расхождений больше нет.

**Минимальное исправление** (в пределах `historical_backtest/tests/`,
готовый патч: [proposed_minimal_test_fix.patch](proposed_minimal_test_fix.patch)):
1) добавить `initial_capital` в вызов `_max_drawdown`; 2) обновить
ожидания adverse-округления SELL в трёх тестах (+ их docstring/комментарии).
Патч **проверен запусками** (см. D, строки 5–7): 101/831/207 passed.
Патч не ослабляет ни одного утверждения — он приводит их к ТЗ-требуемой
семантике (округление по реальному tick size в неблагоприятную сторону).

Происхождение расхождения с отчётом владельца: «95 passed» соответствует
main (запуск №4) либо состоянию ветки до коммита `d69f5d3` (изменение
cost_model); на HEAD `67f9585` числа 95 не воспроизводятся ни в какой
комбинации (101 тест, 4 failed).

### G-2 (не относится к Correction 01) — 16 ошибок сбора при полном pytest из корня

Воспроизведена на HEAD ветки: 16 collection errors, 4279 тестов собраны.
Состав совпадает с известной диагностикой владельца: `import file mismatch`
из-за повторяющихся имён тестов между рабочими каталогами и архивом
`reviev-inbox-f1-c03` (копии Stage F1), `candidate → ModuleNotFoundError: No
module named 'main'`, плюс тесты с не зарегистрированными mark'ами.
**Ни одна ошибка не находится в historical_backtest.** Это pre-existing
проблема репозитория; по ТЗ не исправляется в рамках Correction 01 —
оформить отдельной задачей.

### G-3 (косметическое) — устаревший экспорт ROUNDING_MODE

`cost_model.ROUNDING_MODE = "ROUND_HALF_UP"` описывает только
precision-fallback; исполнение теперь округляется CEILING/FLOOR по тику.
Константа pre-existing, никем не используется за пределами модуля
(скан: вне cost_model.py упоминаний нет). Предмет отдельной мелкой
очистки; на арифметику не влияет.

### G-4 (наблюдение, не блокер) — покрытие runner-изменения

Новый юнит-тест именно на «mark до composition» отсутствует; поведение
покрыто косвенно сквозными тестами (любое нарушение порядка уронило бы
end-to-end свиту через fail-closed проверки mark). Можно усилить в
отдельной задаче.

---

## Контрольная точка 1 — Git-состояние (ПРОЙДЕНА)

HEAD main `d9c1353…`; HEAD correction `67f9585…` (= заявленному);
merge-base = HEAD main → fast-forward, конфликтов нет (merge-tree, exit 0);
9 файлов: 7 M / 2 A / 0 D, все в `historical_backtest/`; защищённые области:
0 изменений; незаявленных изменений и случайных файлов нет; состав =
заявленному перечню 1:1.

## Контрольная точка 2 — перечень проверенных исправлений

| Файл | Функция/участок | Ранее дефект | Фактическое исправление | Подтверждающий тест |
|---|---|---|---|---|
| runner.py | `_sink` (BAR_CLOSED) + удалён `update_mark` из `_after_event` | mark обновлялся ПОСЛЕ composition/Risk Gate — стратегия и Risk Gate видели закрытие предыдущей свечи (запаздывание) | валидация payload → fail-closed `BacktestExecutionError(bar_close_missing)`; `update_mark` ДО `composition.run`; порядок шагов §5.6 сохранён; один вызов update_mark в пакете | вся сквозная свита (101), включая end-to-end; отдельного юнит-теста нет (см. G-4) |
| cost_model.py | `round_price` + `execution_price` | округление только по числу десятичных знаков (HALF_UP к price_precision) — цены могли быть не кратны тику (недостижимы на бирже); направление округления не зависело от стороны | округление к кратности `tick_size`: BUY → ROUND_CEILING, SELL → ROUND_FLOOR; валидация tick finite/>0 → ValueError; fallback на precision сохранён | `test_tick_increment_and_adverse_execution_rounding`, `test_round_price_rejects_bad_tick` (новые); `test_buy/short/gap/integration` (существующие) |
| config.py | `_parse_instruments` | tick_size опционален (null допустим) → возможна тихая работа без реальной сетки цен | `tick_size` обязателен через `_require_positive_number`: отказ при отсутствии/bool/не-числе/NaN/±inf/≤0 | `test_config_requires_finite_positive_tick` (новый); совместимость: оба конфига уже имеют tick_size |
| trade_journal.py | `_build_trade` | `total_costs` включал slippage ПОВЕРХ уже встроенного в цены → двойной учёт издержек | `total_costs = entry_commission + exit_commission`; slippage отдельными полями; `net = gross − total_costs` выполняется по построению (единый расчёт в `portfolio.on_exit`) | `test_trade_costs_are_commissions_only` (новый); `test_trade_journal`, интеграционные |
| report.py | `compute_summary` (Profit Factor) | PF считался по gross-суммам — искажал эффективность после издержек | `PF = net_wins / abs(net_losses)` по `t.net_pnl`; NOT_AVAILABLE при отсутствии обеих сторон; деление на ноль защищено | проверено чтением + согласованными тестами свиты (см. D) |
| report.py | `_max_drawdown` | просадка без начального капитала (первая точка кривой как peak; abs и pct связаны) | peak = `initial_capital`; abs/pct максимумы отслеживаются независимо; guard `peak > 0` | `test_drawdown_includes_initial_capital` (новый) |
| portfolio.py | `unrealized_total` | молчаливый пропуск позиций без mark (`known`-флаг) → занижение equity | pre-check `set(_open) − set(_marks)` → RuntimeError; повторная per-position проверка; без изменения торговой логики | `test_open_position_missing_mark_fails_closed` (новый) |

## Контрольная точка 3 — тесты (ПРОЙДЕНА с оговоркой)

Фактические результаты, команды и окружение — в разделе D. Прямо
зафиксировано: среда Linux, не Windows; Windows-запуски не имитировались;
заявление «95 passed» воспроизводится только на main; на ветке как есть
4 failed; после минимального патча — все три свиты зелёные.

---

## Этап 7 — финальная самопроверка GLM

- [x] Актуальная ветка main проверена — `d9c1353…` (ls-remote + fetch + log)
- [x] Correction-ветка проверена — `67f9585…`, совпадает с заявленным
- [x] Diff полностью изучен (все 347 строк; состав 9 файлов)
- [x] Все изменённые файлы относятся к Correction 01 (по-коммитно: 1 файл/коммит)
- [x] Защищённые стадии не изменены (0 файлов)
- [x] Реальный торговый контур не затронут (скан паттернов + импортов)
- [x] Все шесть исходных модулей проверены (Контрольная точка 2)
- [x] Новые тесты проверены на содержательность (D, «качество новых тестов»)
- [x] Доступные тесты реально запущены (8 запусков, раздел D)
- [x] SHA256SUMS проверен (31/31)
- [x] Двойного учёта издержек нет
- [x] Нет look-ahead
- [x] Fail-closed поведение сохранено (и усилено: portfolio fail-closed, bar_close_missing)
- [x] Изменения не ослабили безопасность
- [ ] **Pull Request подготовлен — частично**: текст PR + compare-URL готовы ([PR_DESCRIPTION_PREPARED.md](PR_DESCRIPTION_PREPARED.md)); фактическое создание PR невозможно из среды (нет учётных данных GitHub) и по ТЗ отложено до прохождения этапов (сейчас этап 3 веткой как есть не пройден)
- [x] main не изменён без разрешения владельца (ни удалённо, ни локально)

---

## H. Следующий шаг

**Коррекция НЕ готова к принятию в main в текущем виде HEAD `67f9585`.**

Однозначная последовательность для владельца:

1. Применить минимальный патч [proposed_minimal_test_fix.patch](proposed_minimal_test_fix.patch)
   к `historical_backtest/tests/` (3 файла, только устаревшие ожидания),
   закоммитить в `correction/owner-01-fixed` и обновить `SHA256SUMS.txt`.
2. Повторить контрольные прогоны (Windows, как обычно у владельца):
   `py -3.11 -m pytest -q -W error::FutureWarning historical_backtest/tests`
   → ожидается 101 passed; `historical_engine/tests` → 831;
   `virtual_position/tests` → 207.
3. Открыть PR по готовому тексту ([PR_DESCRIPTION_PREPARED.md](PR_DESCRIPTION_PREPARED.md),
   compare `main...correction/owner-01-fixed`, fast-forward, конфликтов нет).
4. PR НЕ мержить до отдельного разрешения владельца; main остаётся нетронутым.

Альтернатива, если владелец считает падения 4 устаревших тестов
приемлемыми на своём Windows-окружении — прислать фактический вывод
запуска; тогда расхождение будет проанализировано отдельно (на
Linux/3.11.18 падение воспроизводится стабильно и объяснимо только
семантикой до-коррекционных ожиданий).

---

### Приложения (этот каталог)

- [proposed_minimal_test_fix.patch](proposed_minimal_test_fix.patch) — минимальное исправление 4 тестов (проверено)
- [correction01_main_vs_correction.diff](correction01_main_vs_correction.diff) — полный diff main…correction (347 строк)
- [PR_DESCRIPTION_PREPARED.md](PR_DESCRIPTION_PREPARED.md) — подготовленный текст Pull Request
