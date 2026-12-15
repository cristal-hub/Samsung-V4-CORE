# HE-P16 R1.1 — REPORT ERROR REPORT (Correction 3)

**Замечание аудита R1 №3:** в `_write_drift_only_report()` ошибка записи JSON только печатается; при этом `main()` возвращает REGISTRY DRIFT вместо REPORT ERROR — это противоречит общей модели статусов Runner.

**Дата:** 2026-12-15. Режим: только правки разрешённого scope (runner + self-тесты).

---

## 1. Поведение v2 (дефект)

```python
# v2: _write_drift_only_report(...)
except OSError as exc:
    print("ОШИБКА ЗАПИСИ JSON-ОТЧЁТА (%s): %s" % (json_out, exc), file=stream)
# main(): ... return EXIT_REGISTRY_DRIFT   <-- ошибка записи НЕ видна в exit code
```

Следствие: невозможность сохранить обязательный evidence-отчёт выглядела как штатная обработка registry drift (exit 3), диагностика теряла структурированные данные drift, а «успешное сохранение» и «провал записи» были неразличимы вне консоли.

## 2. Реализация R1.1 (единая модель ошибок)

| Требование задания | Реализация |
|---|---|
| Ошибка записи отчёта должна быть обнаружима | `_write_drift_only_report(...)` возвращает `None` при успехе либо точное сообщение об ошибке; `main()` использует возвращаемое значение |
| Ошибка не скрывается за REGISTRY DRIFT | Ветвь drift: `if report_error is not None: return EXIT_REPORT_ERROR` (4). Приоритет модели сохранён: INTERRUPTED(130) > REPORT ERROR(4) > DRIFT(3) — консоль печатает «ИТОГ: REGISTRY DRIFT (regression не запускался, fail-closed) + ОШИБКА СОХРАНЕНИЯ ОТЧЁТА -> итоговый статус REPORT ERROR (exit=4)» |
| Нельзя объявлять успешное сохранение, если запись не состоялась | Строка «JSON-отчёт (registry drift): …» печатается ТОЛЬКО в ветке успеха (после `os.replace`) |
| Исходный факт registry drift сохраняется в диагностике | Консоль печатает: сообщение об ошибке записи, счётчики `new/missing`, ПОЛНЫЙ список путей (`[NEW] …` / `[MISSING] …`); **fallback-evidence** — JSON того же состава (kind=registry_drift, registry_drift.to_dict(), final_status=REGISTRY DRIFT) с аддитивными полями `report_error: true`, `report_error_message`, `requested_path` — записывается в системный temp (`%TEMP%/samsung_v4_regression_reports/registry_drift_<UTC>_pid<PID>.json`); недоступность fallback честно печатается |
| CLI exit code однозначно отражает итог | 4 (REPORT ERROR) при любой неудаче записи; 3 только при подтверждённо записанном drift-отчёте; 2 (USAGE) — прежняя защита перезаписи пользовательских отчётов без `--overwrite-report` (не путать с ошибкой записи) |
| Совместимость JSON-формата | Основной payload не изменён (schema_version=3, kind, registry_drift, final_status…); новые поля появляются ТОЛЬКО в fallback-evidence (которая иначе не существовала бы вовсе) |

Основная ветка прогона (`execute_plan` → `_write_json_report`) уже имела корректную модель R1 (report_error → REPORT ERROR) — она не менялась; приведение заключалось в выравнивании drift-only ветки под ту же модель.

## 3. Обязательные тесты (задание §5) → реализация

Все — CLI-уровень через настоящий `rr.main()` с monkeypatch корня/реестра; fallback-temp изолируется в tmp-каталоге теста:

| № | Сценарий | Тест | Результат |
|---|---|---|---|
| 1 | Registry drift + успешная запись JSON | `test_c3_drift_with_successful_report_write_exit_3` | PASS — exit 3, JSON корректен, поля `report_error` нет, факт drift в консоли |
| 2 | Registry drift + невозможность создать файл (parent — файл, вложенный путь) | `test_c3_drift_unwritable_path_exit_4` | PASS — exit 4, «ОШИБКА ЗАПИСИ JSON», drift-факты в консоли, fallback-evidence записана с `requested_path` |
| 3 | Registry drift + ошибка записи существующего пути (целевой путь — существующий каталог; os.replace невозможен) | `test_c3_drift_write_error_on_existing_path_exit_4` (с `--overwrite-report`, чтобы пройти защиту перезаписи и дойти до фактической ошибки записи) | PASS — exit 4, существующий путь не повреждён, fallback записан |
| 4 | Ошибка создания родительской директории | `test_c3_drift_parent_dir_creation_error_exit_4` | PASS — exit 4, fallback записан |
| 5 | Корректное отражение ошибки в CLI | `test_c3_cli_exit_code_reflects_final_error` (+ проверка приоритета `report_exit_code`: REPORT ERROR выше REGISTRY DRIFT) | PASS — exit 4 ≠ 3, «итоговый статус REPORT ERROR» |
| 6 | Сохранение информации о первоначальном registry drift | `test_c3_drift_info_preserved_in_diagnostics` | PASS — `[NEW] pkg_new/tests` в консоли; fallback JSON содержит полный `registry_drift` (путь+detail), `kind`, `final_status` |

Дополнительно: `test_c3_successful_drift_write_does_not_start_regression` — штатная drift-ветка (успешная запись) по-прежнему fail-closed (ни один набор не запускается, exit 3).

## 4. Критерий

**Выполнен:** невозможность сохранить обязательный отчёт больше не может быть представлена как обычный успешный результат обработки registry drift — итоговый статус REPORT ERROR с exit 4, drift-факты сохранены в консоли и в fallback-evidence, успешное сохранение объявляется только после фактической записи.
