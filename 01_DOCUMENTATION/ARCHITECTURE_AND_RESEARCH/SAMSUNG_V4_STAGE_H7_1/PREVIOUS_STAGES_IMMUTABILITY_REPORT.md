# SAMSUNG V4 — STAGE H.7.1
# PREVIOUS STAGES IMMUTABILITY REPORT — НЕИЗМЕННОСТЬ ЗАЩИЩЁННОЙ БАЗЫ

**Дата:** 2026-12-02. **Метод:** SHA-256 снимок защищённых компонентов
до начала реализации (baseline_before) и после реализации, всех
прогонов и документации (baseline_after); побитовое сравнение 292
файлов. Снятие выполнялось контрольным скриптом
`h71_baseline_capture.py` (внутренний инструмент стадии, в ZIP не
входит; прецедент `h701_baseline_capture.py` H.7.0.1):

```
$ python scripts/h71_baseline_capture.py before h71_baseline_before.sha256
$ python scripts/h71_baseline_capture.py after  h71_baseline_after.sha256
$ # сравнение словарей before/after
```

Зона снимка — ВСЕ защищённые корни; собственные артефакты стадии
(`signal_interpretation/`, каталог документов
`SAMSUNG_V4_STAGE_H7_1/`) в защищаемую зону не входят — их появление
разрешено ТЗ H.7.1 §16 и фиксируется в SHA256_MANIFEST.txt поставки.

## 1. Результат сверки (ФАКТ)

| Показатель | Значение |
| --- | --- |
| Файлов в снимке до | **292** |
| Файлов в снимке после | **292** |
| Изменённых файлов | **0** |
| Отсутствующих (удалённых) файлов | **0** |
| Новых файлов в зоне снимка | **0** |
| Совпадение «до» с принятым baseline H.7.0.1 (h701_baseline_after) | 269/269 общих файлов — **0 расхождений** (см. §3) |

Вывод: **ни один файл защищённой базы не изменён, не перемещён и не
удалён**. Все новые файлы поставки — ТОЛЬКО в разрешённых ТЗ §16
зонах: `signal_interpretation/` (новый пакет) и
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_1/`
(документация стадии). «Ноль изменений, удалений и перезаписей
существующих файлов» — подтверждено побитово.

## 2. Покрытие защищённых компонентов (по корням снимка)

| Корень снимка | Файлов | Защищённый компонент | Подтверждение |
| --- | --- | --- | --- |
| `01_DOCUMENTATION` (кроме SAMSUNG_V4_STAGE_H7_1) | 115 | Документация архитектуры Stage A … H.6.2.1 + H.7.0 (включая обновлённые документы H.7.0.1) | не изменена |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED` | 66 | Stage A + H.2 (интегрированный принятый H.2) | не изменён |
| `Samsung_V4_STAGE_H3` | 40 | H.3 (SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME) | не изменён |
| `decision_engine` | 29 | H.6 (Decision Engine; H.6.0.2, H.6.1.3) | не изменён |
| `decision_stream` | 16 | **H.7.0 Decision Stream Reader** (6 модулей + 10 файлов тестов, включая коррекции H.7.0.1) | не изменён |
| `runtime_orchestration` | 23 | H.5 (runtime_orchestration) | не изменён |
| корневые файлы (README_CORE_BASELINE.md, H2_INTEGRATION_VERIFICATION.txt, REGRESSION_REPORT_H2_H3_2026-11-30.txt) | 3 | Корневые baseline-файлы | не изменены |
| **Итого** | **292** | | |

## 3. Согласование с принятым baseline H.7.0.1

Зона снимка H.7.1 шире зоны H.7.0.1 (h701_baseline_capture.py): ТЗ
H.7.1 §16 защищает `decision_stream/` и документы
`SAMSUNG_V4_STAGE_H7_0/`, которые в H.7.0.1 были собственной зоной
поставки и в защищаемый снимок не входили:

| Категория | Файлов | Статус |
| --- | --- | --- |
| Общие файлы снимков H.7.0.1 и H.7.1 | 269 | **0 missing, 0 changed** (побитовое совпадение) |
| Дополнительно защищены с H.7.0.1 (документы SAMSUNG_V4_STAGE_H7_0) | 7 | включены в before/after H.7.1 — без изменений |
| Дополнительно защищены с H.7.0.1 (decision_stream: 6 модулей + 10 тестов) | 16 | включены в before/after H.7.1 — без изменений |
| **Итого «до»/«после» H.7.1** | **292** | **0 расхождений** |

## 4. Контрольные SHA-256 защищённых файлов (до == после; представители)

| Файл | SHA-256 |
| --- | --- |
| `decision_engine/decision_engine.py` | `a4e3f529cc7f5ec716d3b65b0f9a3d742e250a067681e0d82031a4cab82a404d` |
| `decision_engine/decision_model.py` | `cab1bbd5635e990d4e5a04841bf18c83cb948161868a5cce01107ef5f8f5c45c` |
| `decision_engine/decision_journal.py` | `94513b8c4bcdf6eb58c40692243bb1811d59e51c8da7b26baef6731cacd6c776` |
| `decision_engine/decision_state.py` | `3864b3bf74a62d6f57c5b3666c592d983187fd07b8d0fb0850cb061f1261b472` |
| `decision_stream/reader.py` (H.7.0+H.7.0.1) | `88fa346fb8de101c7bce9081bf402c71d2da5690db4b15a35012106e6497c332` |
| `decision_stream/events.py` | `ced360f2952582f9023e72140b0707315797a8fac062204547f4421e496ad639` |
| `decision_stream/journal.py` | `552b0ec5134df1a3c911c2367ba4519e914779eb9d9694e6706469cdf4661db3` |
| `runtime_orchestration/dispatcher.py` | `f27019535a5dbda06e2ae186f1aa6841208eb83181b866a2d26ba0a995578c2a` |
| `runtime_orchestration/event_loop.py` | `5e412a27146086a8b15702a543b898d313df72bc11893da5e74dd7150abf237a` |
| `runtime_orchestration/run_registry.py` | `c05a5025f56964bdf57d16e06c960d610db16c8ede30b137120b86748e5ecfdc` |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators/immutability.py` | `35e7a28e627906fbeb81bfeba705f6272961ed0484c4df3ea0ae2f9a5cd38e0b` |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators/canonical.py` | `7911b8ffbf3d654ec49b3efa746868fa57966993526ebb9db6055da0372e84c0` |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/strategy_definitions/model.py` | `41da257508c9867862f36947e54f93f9d095202a768cd3250cb3222020871090` (принятый якорь H.2.1.1) |
| `README_CORE_BASELINE.md` | `42fdbb996892c3cf3d74173fe819b608dae7b7e1e621705119743bc68d16ea9d` |

Полные списки 292 файлов «до» и «после» — в рабочих материалах
стадии (`h71_baseline_before.sha256`, `h71_baseline_after.sha256`); в
ZIP не входят (прецедент H.7.0).

## 5. Подтверждение по компонентам (ТЗ §16)

| Защищённый компонент | Изменён? | Подтверждение |
| --- | --- | --- |
| `decision_engine/` (H.6) | НЕТ | побитовая сверка 29 файлов |
| `decision_stream/` (H.7.0 + H.7.0.1) | НЕТ | побитовая сверка 16 файлов |
| `runtime_orchestration/` (H.5) | НЕТ | побитовая сверка 23 файлов |
| H.2 (интегрированный пакет) | НЕТ | побитовая сверка 66 файлов |
| H.3 (strategy runtime) | НЕТ | побитовая сверка 40 файлов |
| Stage A (в составе H.2-пакета и документации) | НЕТ | побитовая сверка (01_DOCUMENTATION + H.2) |
| Принятая документация H.6 (SAMSUNG_V4_STAGE_H6_2_ARCHITECTURE и др.) | НЕТ | побитовая сверка 115 файлов 01_DOCUMENTATION |
| Документация H.7.0 (SAMSUNG_V4_STAGE_H7_0) | НЕТ | побитовая сверка 7 файлов |
| Корневые baseline-файлы | НЕТ | побитовая сверка 3 файлов |

Дополнительно: тест F-5 матрицы H.7.1 (AST/строковый скан) проверяет
ОТСУТСТВИЕ обратных импортов `signal_interpretation` из
decision_engine, decision_stream, runtime_orchestration, H.2, H.3 —
защищённые компоненты не ссылаются на новую стадию.

## 6. Целевая коррекция H.7.1.1 — повторная сверка защищённой базы (2026-12-02)

**Метод:** побитовое сравнение 292 защищённых файлов текущего
состояния репозитория (после всех изменений коррекции H.7.1.1 и всех
прогонов) с принятым снимком поставки H.7.1
(`h71_baseline_after_final.sha256`, 292 файлов). Снимок текущего
состояния снят тем же контрольным скриптом
`h71_baseline_capture.py` (режим `after` →
`h711_baseline_after.sha256`; в ZIP не входит).

| Показатель | Значение |
| --- | --- |
| Файлов в принятом снимке H.7.1 | **292** |
| Файлов в снимке после H.7.1.1 | **292** |
| Изменённых файлов | **0** |
| Отсутствующих (удалённых) файлов | **0** |
| Новых файлов в зоне снимка | **0** |

Вывод: коррекция H.7.1.1 не изменила НИ ОДНОГО файла защищённой базы
(H.6 decision_engine/, H.7.0 decision_stream/, H.5
runtime_orchestration/, H.2, H.3, документация предыдущих стадий) —
подтверждено побитово. Изменения коррекции — ТОЛЬКО в собственной
зоне стадии: `signal_interpretation/` (policy.py, interpreter.py,
tests/test_a_decision_signal_mapping.py) и документация
`SAMSUNG_V4_STAGE_H7_1/` (перечень — CHANGE_REPORT.md §9).
