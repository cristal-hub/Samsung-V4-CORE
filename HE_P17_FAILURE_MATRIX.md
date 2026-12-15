# HE-P17 — FAILURE MATRIX (Failure injection и recovery, §11)

**База:** ea4aff79. Все сценарии исполнены на РЕАЛЬНОМ pipeline (evidence: hep17_fail/failure_injection_results.json; тесты S12/S17 в regression suite).

Главный вопрос задания: **может ли ошибка одного компонента оставить следующие компоненты в состоянии, которое выглядит корректным, хотя данные повреждены/потеряны?** Ответ по результатам инъекций: **НЕТ** — на каждой проверенной границе последующая сверка (sink-проверка delivered/delivery_failure; reconcile; verify_chain; finalize_audit) обнаруживает рассогласование и отказывает. Fail-closed подтверждён на всех границах.

| ID | Отказ | Наблюдаемое поведение | Ложный PASS? | Статус |
|---|---|---|---|---|
| FI-1 | повреждённое событие: дубликат времени в CSV | DataSourceRecordError(duplicate_event_time); набор НЕ загружается; прогона нет | нет | VERIFIED |
| FI-2 | некорректная свеча: NaN в high | DataSourceRecordError(invalid_number) — отказ числового барьера источника (H.3-валидатор — следующий барьер) | нет | VERIFIED |
| FI-3 | отсутствующий файл набора | DataSourceFileError(missing_file); автоматического поиска нет | нет | VERIFIED |
| FI-4 | отказ sink на 6-м событии (внешний I/O-аналог) | EventDriverDeliveryError; DeliveryReport.status=STOPPED_DELIVERY_ERROR; delivered=5/24; повторов нет; следующие события НЕ передаются | нет | VERIFIED (S12) |
| FI-5 | отказ записи Audit Ledger на 6-м событии | runtime обработал событие, НО: прогон НЕ успешен (EventDriverDeliveryError); chain VERIFIED (консистентен); finalize_audit() ОТКАЗАЛ (MISMATCH обнаружен); повторная сборка → DELIVERED | нет | VERIFIED (S17) |
| FI-6 | повторная обработка уже принятого события (тот же event_id) | H.3 отклоняет устаревшую последовательность → sink EventSinkRuntimeRejectionError(H3_REJECTED); delivery_failure 0→1; двойного применения нет | нет | VERIFIED (S09) |
| FI-7 | повторный запуск после ошибки (новая сборка, копия данных) | независимый прогон DELIVERED; счётчики слоёв и chain совпадают; пересечения состояния нет | нет | VERIFIED (S19) |

## Дополнительные границы (CODE-VERIFIED; тесты принятых стадий)

| Отказ | Поведение | Тест принятых наборов |
|---|---|---|
| Конфликт sequence/некорректная epoch события | InvalidEvent (H.3) на сборке; wiring epoch mismatch | exit_glue adversarial A-J |
| Исключение provider (H7.1/H7.2.5/H6) | typed error-записи журналов (interpreter/risk evaluation error); решения не применяются частично | соответствующие suites |
| Отказ virtual execution (price provider) | ED-8/U-5: одна попытка → execution_evaluation_error + quarantine; ноль ретраев | virtual_execution suite |
| Отказ создания VirtualFill | cancel EXECUTION_WINDOW_EXPIRED / PRICE_EVIDENCE_UNAVAILABLE / EXECUTION_BLOCKED | virtual_execution suite |
| Отказ Audit Ledger (дефектная запись) | AuditEvaluationError; LEDGER-инцидент; запись НЕ в chain; watermark не двигается | HE3-T09 |
| Частичная запись ledger | observe_many all-or-nothing на батч; suffix-доставка + reconcile каждой порции | glue Stage 3 |
| Повторный запуск после ошибки | halt блокирует дальнейшие run() композиции; возобновление — только владельческая recovery-сессия | virtual_execution suite |

## Восстановление и идемпотентность (§16-частичное)

- Восстановление прерванного запуска: состояние в памяти; per-заданию «каждый запуск — отдельный запуск»; durable-восстановление — зона H7.6 (RECOVERED/UNRECOVERED fail-closed; recover() — действие владельца). Прерванный запуск в памяти не оставляет ложного «успешного» результата (статусы честные).
- Идемпотентность повторного запуска: НОВАЯ сборка → чистое состояние (FI-7/S19); повторная доставка ledger-записей — дедуп (S09); повторный coordinator.deliver() — пустой суффикс (S16).
- Скрытые side effects: компоненты исторического контура не пишут файлы, не читают окружение, без сети/потоков/часов (AST-тесты safety). CODE-VERIFIED.

## Not Run

Windows-специфические отказы (process lifecycle HE-P16) — вне скоупа HE-P17; HE-P16 Windows acceptance остаётся NOT RUN (см. R1.4 report) — infrastructure-основа не считается подтверждённой на Windows.
