# Prepared Pull Request: correction/owner-01-fixed → main

> Статус: подготовлен, НЕ создан на GitHub (в среде проверки нет
> учётных данных GitHub; push/PR физически невозможны). Кроме того,
> создание PR отложено до применения минимального патча к тестам
> (см. верификационный отчёт, раздел D/G).

## Compare URL (готов к открытию владельцем)

https://github.com/cristal-hub/Samsung-V4-CORE/compare/main...correction/owner-01-fixed

main (d9c1353) является прямым родителем HEAD ветки (67f9585), поэтому
diff на странице compare = полный diff Correction 01, конфликтов нет,
merge возможен fast-forward.

## Заголовок PR

Correction 01: исторический бэктестер — mark до composition, tick-округление
в неблагоприятную сторону, fail-closed портфель, PF по net, просадка от
начального капитала, total_costs без двойного учёта

## Описание PR (текст готов к вставке)

### Что сделано

Изменения только в `historical_backtest/` (7 изменённых файлов,
2 новых, 0 удалённых; +133/−51 строк; 9 коммитов, каждый в пределах
одного файла пакета).

1. **runner.py** — BAR_CLOSED: валидация payload (fail-closed,
   `bar_close_missing`) и обновление mark ПЕРЕД `composition.run`
   (стратегия и Risk Gate видят close текущей закрытой свечи);
   прежнее запоздалое обновление mark в `_after_event` удалено.
   Порядок остальных шагов §5.6 не изменён.
2. **cost_model.py** — исполнение округляется к явному `tick_size`:
   BUY — ROUND_CEILING (вверх), SELL — ROUND_FLOOR (вниз) — округление
   никогда не улучшает цену; валидация tick (finite, > 0); fallback
   на price_precision сохранён (`round_price` без tick).
3. **config.py** — `tick_size` инструмента ОБЯЗАТЕЛЕН
   (`_require_positive_number`): отказ при отсутствии, 0, отрицательном,
   NaN, ±inf, bool, не-числе. Существующие конфиги уже содержат
   tick_size (0.01 / 0.00005) — совместимость сохранена.
4. **trade_journal.py** — `total_costs = комиссии` (вход + выход);
   slippage уже внутри цен исполнения и gross PnL, показывается
   отдельными полями. `net = gross − total_costs` выполняется по
   построению (единый расчёт через `portfolio.on_exit`).
5. **report.py** — Profit Factor по ЧИСТЫМ результатам:
   net_wins / abs(net_losses); NOT_AVAILABLE при отсутствии
   одновременно прибыльных и убыточных сделок. `_max_drawdown(curve,
   initial_capital)`: просадка измеряется от начального капитала,
   абсолютный и процентный максимумы отслеживаются независимо.
6. **portfolio.py** — `unrealized_total()` fail-closed: открытая
   позиция без mark → RuntimeError (ранее — молчаливый пропуск).
   Торговая логика (`on_entry`/`on_exit`) не изменена.
7. **tests/test_owner_correction_01.py** — 6 новых тестов на реальные
   функции (tick-округление, отказ bad tick, просадка от начального
   капитала, состав total_costs, обязательность tick_size в конфиге,
   fail-closed портфеля). Без mock-маскировки, детерминированные,
   с отрицательными случаями.
8. **OWNER_CORRECTION_01_REPORT.md** — отчёт предыдущего исполнителя.
9. **SHA256SUMS.txt** — манифест обновлён под фактическое содержимое
   (независимо перепроверен: 31/31 совпадений).

### Безопасность

- Только `historical_backtest/`; защищённые стадии (H2–H7.5, SF-0/1/2,
  historical_engine, virtual_position, торговый контур) не изменены.
-EXECUTION_DISABLED guard импортируется и проверяется как раньше
  (fail-closed); сетевых/брокерских вызовов нет; параметры стратегии
  (0.05%/0.05%, 0.02%) и пороги не менялись.

### Тесты

- historical_backtest/tests — 101 (см. примечание ниже)
- historical_engine/tests — 831 passed
- virtual_position/tests — 207 passed

Примечание: в текущем HEAD ветки 4 ранее существовавших теста
кодируют ДО-коррекционное поведение (округление HALF_UP к точности
вместо tick; старая сигнатура `_max_drawdown`) и падают. Минимальный
патч обновления ожиданий подготовлен и проверен (см.
`proposed_minimal_test_fix.patch`); после его применения —
101/101, 831/831, 207/207 (Linux, Python 3.11.18).

### Ограничения

- merge НЕ выполняется до отдельного разрешения владельца.
- main не изменён.
