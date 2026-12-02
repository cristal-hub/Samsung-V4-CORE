# H.7.2.3 — INTEGRATION PATCH MAP
**Назначение:** точная карта интеграции `H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md` в существующую документацию H.7.2.2.

## Важное ограничение поставки

Этот ZIP содержит нормативное уточнение и карту интеграции, а не полные переписанные копии исходных документов. Он намеренно не выдаёт фрагменты за целые файлы и не заменяет молча документы H.7.2.2. Для полного закрытия противоречия требуется синхронизировать перечисленные ниже существующие документы в следующей документальной редакции H.7.2.3.

## Файлы, которые требуется синхронизировать

| Файл | Точное место | Изменение |
|---|---|---|
| `ARCHITECTURE_H7_2.md` | §4, шаги 5–7 | Переставить bind/freshness check перед разрешением профиля; класс B должен иметь приоритет над `RISK_POLICY_ABSENT`. Полный канонический порядок — основной документ §2. |
| `FAIL_CLOSED_AND_STATE_MODEL.md` | §3.1 | Разделить строку ENTRY/Profile absent на context=None, класс A, класс B, корректный связанный context. Удалить утверждение, что переданный context «не оценивается». |
| `FAIL_CLOSED_AND_STATE_MODEL.md` | §3.2 | Добавить precedence rule: класс A, затем B, затем профиль; B выше `RISK_POLICY_ABSENT`. |
| `DATA_CONTRACTS_H7_2.md` | §5.3 и связанные правила порядка | Сослаться на каноническую последовательность. Сами поля DC-6, nullable semantics и определения классов не менять. |
| `RISK_CONTEXT_MODEL.md` | §4, §7 | Зафиксировать проверку любого переданного контекста до проверки наличия профиля; context=None не вызывает A/B. |
| `RISK_POLICY_MODEL.md` | §2 / раздел оценки политики | Добавить оговорку: отсутствие профиля не освобождает от проверки A/B уже переданного контекста. |
| `CHANGE_REPORT.md` | новый раздел H.7.2.3 | Описать конфликт, правило приоритета, список реально изменённых файлов и реально выполненные проверки. Историю H.7.2.1/H.7.2.2 сохранить. |

## Контрольные сценарии для будущих тестов реализации

Тесты не входят в эту документационную поставку. После реализации Risk Gate следующие случаи должны быть включены в тестовую матрицу:

1. ENTRY + профиль отсутствует + context=None → BLOCKED/RISK_POLICY_ABSENT; финальный слот занят.
2. ENTRY + профиль отсутствует + malformed context → RiskGateInputError; нет verdict/journal/idempotency mutation.
3. ENTRY + профиль отсутствует + structurally valid but foreign/stale context → ERROR/RISK_INTEGRITY_VIOLATION; audit-only, слот свободен.
4. ENTRY + профиль отсутствует + valid bound context → BLOCKED/RISK_POLICY_ABSENT; финальный слот занят.
5. ENTRY + профиль есть + foreign/stale context → ERROR/RISK_INTEGRITY_VIOLATION; слот свободен.
6. ENTRY + профиль есть + required context section missing → INDETERMINATE; финальный слот занят.
7. EXIT + профиль отсутствует + context=None → PERMITTED integrity-only.
8. EXIT + профиль есть + valid bound context → PERMITTED integrity-only; ENTRY-группы не оцениваются.
9. EXIT + any profile state + malformed context → RiskGateInputError; no verdict/journal/idempotency mutation.
10. EXIT + any profile state + structurally valid foreign/stale context → ERROR/RISK_INTEGRITY_VIOLATION; audit-only, slot free.
11. После сценария 3/5/10 тот же signal_sha256 с исправленным корректно связанным context может получить один финальный verdict.
12. После сценария 1/4/6/7/8 повтор финального сигнала запрещён по существующему правилу идемпотентности.

## Критерии приёмки следующей документальной редакции

- Все шесть перечисленных файлов используют один и тот же порядок.
- Нигде не осталось утверждения, что переданный RiskContext игнорируется при отсутствии RiskProfile.
- Ни одна формулировка не ставит проверку наличия профиля раньше классов A/B.
- Таблица precedence и `ARCHITECTURE_H7_2.md §4` совпадают по исходам.
- `OWNER_DECISION_MATRIX.md` побайтно не меняется.
- RQ-1…RQ-12 не меняются и не заполняются.
- Ни один защищённый файл вне каталога H.7.2 не меняется.
- ZIP распаковывается непосредственно в корень репозитория без wrapper-папки.
