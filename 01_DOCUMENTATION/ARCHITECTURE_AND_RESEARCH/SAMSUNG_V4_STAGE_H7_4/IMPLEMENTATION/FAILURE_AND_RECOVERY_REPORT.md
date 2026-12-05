# SAMSUNG V4 — STAGE H.7.4 PHASE 2 IMPLEMENTATION
# FAILURE_AND_RECOVERY_REPORT — ОТКАЗЫ И ВОССТАНОВЛЕНИЕ (ФАКТ)

**Дата:** 2026-12-04. Документ описывает ФАКТИЧЕСКИ реализованные
механизмы отказоустойчивости Audit Ledger и результаты их проверки
(матрица повреждений RESET_AND_RECOVERY §3.4; AL-TF-реестр
FAILURE_AND_THREAT_ANALYSIS_H7_4). Никакой «тихой» обработки не
существует; любая неоднозначность целостности — fail-closed.
Корректировки PHASE 2.1 (2026-12-04): отказ all_records() у РЕАЛЬНОГО
журнала теперь инцидентится SOURCE_UNAVAILABLE после атрибуции слоя
(отказ НЕ подменяется пустым журналом — AL-TF-15, §1); None-результат
all_records() — fail-closed AuditInputError; см. §4.

---

## 1. Механизмы защиты → реализация

| Threat-ID | Механизм (документ) | Реализация (факт) | Проверка |
|---|---|---|---|
| AL-TF-01 tamper исторической записи | append-only AuditJournal; prev/audit-сцепка; verify_chain; recovery fail-closed | journal._records приватный список, наружу tuple-копии; записи deep-frozen (MutationFilter → TypeError); verify_chain проходит журнал целиком; recover пересчитывает ВСЕ audit_sha256 | A22, A24, A25, F6–F9 |
| AL-TF-02 «тихое исправление» | инцидент = LEDGER-запись навсегда | инциденты ledger_digest_mismatch/ledger_completeness_violation/ledger_integrity_violation — обычные append-only записи chain; API правки отсутствует | C8, B33, A25 |
| AL-TF-03 дубликаты аудита | дедуп (layer, record_sha256) | реестр §1.1; повтор → no-op, РОВНО та же AuditRecord; None НИКОГДА не компонент ключа | C1–C3, G10 |
| AL-TF-04 неверная атрибуция слою | закрытый AUDIT_LAYERS; per-layer валидация; пересчёт по композиции ИМЕННО этого слоя | validate_layer_record по профилю слоя; recompute_source_record_sha256 по LAYER_SOURCE_COMPOSITION; mixed-источник → AuditInputError | G11, B36 |
| AL-TF-05 фабрикация identity (None→0) | None-семантика verbatim | extract_anchors: отсутствует → None; validate: stream_epoch int|None, decision hex64|None | G12, A19 |
| AL-TF-06 повреждение собственного журнала | verify_continuity + пересчёт audit_sha256 + prev-сцепка при recover; UNRECOVERED | recover(): verify_continuity → per-record verify_record → from_mapping (audit_sha256) → prev-сцепка → run_identity → реестры; любая невязка → AuditStateError, статус UNRECOVERED, ноль частичной реставрации | F5–F13, A24 |
| AL-TF-07 пропуск элемента | reconcile count/digest | доингест хвоста → count-сверка → digest-сверка; MISMATCH_COUNT/MISMATCH_DIGEST | B33, B34 |
| AL-TF-08 рост chain | observe O(1); полные проходы только явные | append без полных проходов; verify_chain/reconcile — только явный вызов | (конструкция) |
| AL-TF-09 Ledger как источник решений | запрет импортов decision_engine/H.5; сводки только по chain | AST-гейт G1/G15; audit_summary — пересчёт фактов | G1, G15, E4 |
| AL-TF-10 бэкдор (LEDGER, None) | observe("LEDGER") запрещён; отдельный реестр op_id | _validate_observe_layer отклоняет LEDGER/EXECUTION; LEDGER-ключи в дедуп-реестре отсутствуют | G10, C6 |
| AL-TF-11 вилка chain / второй Ledger | genesis привязан к run_identity; recovery сверяет бит-в-бит | _compute_genesis от RunIdentity+policy; bind: run_identity бит-в-бит → AuditStateError; recover: RUN_IDENTITY_MISMATCH | F9, A24, H6 |
| AL-TF-12 часы/случайность в identity | P-ID; genesis без часов; AST-гейт | ядро без datetime/time/random/uuid; audit_sha256/genesis — чистые функции содержимого | G3, H1, H4 |
| AL-TF-13 очистка дедуп-реестра при RESET | реестр НЕ очищается | API очистки отсутствует; повтор дорестет-записи после RESET → no-op | D2, F14 |
| AL-TF-14 отравление дефектной записью | пересчёт ДО append; инцидент без дефектного payload | инцидентный payload = {reason_code, subject_layer, заявленный хеш, пересчитанный хеш, rid, detected_at_audit_index, op_id} | C4 |
| AL-TF-15 fallback при недоступности | SOURCE_UNAVAILABLE — статус + инцидент | _source_*: отказ вызова → SOURCE_UNAVAILABLE-отчёт + ledger_reconciliation со статусом-инцидентом; до атрибуции — громкий AuditInputError. Корректировка PHASE 2.1 №2: отказ all_records() у РЕАЛЬНОГО журнала (слой атрибутируем по закрытому реестру имён) → SOURCE_UNAVAILABLE ПОСЛЕ атрибуции — отказ НЕ подменяется пустым набором записей; None-результат → AuditInputError | B35, B39, B1–B3 |
| AL-TF-16 приватные поля пакетов | только публичные JournalDigestSource-методы | шпион-тест: calls ⊆ {all_records, count, count_for, digest, digest_for} | G14, B41 |
| AL-TF-17 сбой между append и ответом | атомарный append; повторы идемпотентны | все проверки до мутации; повтор observe → дедуп no-op; повтор LEDGER-операции → реестр op_id | I7, C9 |
| AL-TF-18 расхождение сводки с chain | сводки только из chain | audit_summary читает _chain (одна последовательность) | H3 |
| AL-TF-19 ингест EXECUTION | fail-closed до H.7.5 | observe("EXECUTION") → AuditInputError; EXECUTION отсутствует в v1-конфигурации | E2 |
| AL-TF-20 маскировка инцидента повторной сверкой | РАЗНЫЙ результат → новая запись | op_scope несёт expected/actual/counts/status; «успех» после инцидента → другой op_id → новая запись; инцидент остаётся | C8, B38 |
| AL-TF-21 подмена processing_timestamp | P-ID граница; метка уровня перехода покрыта source identity | тест-векторы A13 (нейтральность вне источник-identity) и A15 (B2: изменение уровня перехода честно меняет хеши) | A13–A15 |
| AL-TF-22 неверный базлайн digest-only | расхождение фиксируется как есть | reconcile_digest_only не сглаживает: MISMATCH_DIGEST с РОВНО поданной парой | B38 |

## 2. Матрица повреждений recover() (RESET_AND_RECOVERY §3.4) — факт

| № | Сценарий | Реализованное поведение | Тест |
|---|---|---|---|
| 1 | дыра record_index | verify_continuity → AuditStateError → UNRECOVERED; ноль частичной реставрации (audit_count недоступен при UNRECOVERED) | F5 |
| 2а | правка payload при оригинальном journal-хеше | verify_record → JOURNAL_DEFECT → AuditStateError → UNRECOVERED | F6 |
| 2б | перехешированная правка (audit_sha256 не пересчитан) | пересчёт audit_sha256 по P-ID → AUDIT_SHA_MISMATCH → UNRECOVERED | F7, A24 |
| 2в | самосогласованная подмена (всё пересчитано) | prev-сцепка/реестры ловят: PREV_LINK_MISMATCH на следующей позиции (пример C §10 — подмена на позиции k даёт PREV_LINK_MISMATCH на k+1) | A24/A25 |
| 3 | разрыв prev-сцепки | PREV_LINK_MISMATCH → UNRECOVERED | F8 |
| 4 | чужой run_identity | bind: бит-в-бит → AuditStateError на конструкторе; recover: RUN_IDENTITY_MISMATCH → UNRECOVERED | F9 |
| 5 | пустой журнал при непустой конфигурации | RECOVERED_EMPTY — легальное начало прогона | F10, F1 |
| 6 | частичный журнал (обрыв процесса) | recover() успешен на доступном префиксе, ЕСЛИ chain префикса целая; состояние честно отражает префикс | F11 |
| 7 | попытка восстановления из чужого журнала | контрактно невозможна: recover() не принимает источников (сигнатура (self); вызов с аргументом → TypeError) | F12 |
| 8 | ledger_operation_id не сходится с пересчётом | JOURNAL_DEFECT → AuditStateError → UNRECOVERED | F13, C12 |

## 3. Статусы восстановления (§3.2) — факт

| Статус | Условие | Доступные операции |
|---|---|---|
| UNRECOVERED | журнал непустой и recover() не завершён/отказал | только recover(); observe/reconcile/checkpoint/чтение chain → AuditStateError (тест I4 — 16 операций под гейтом) |
| RECOVERED_EMPTY | журнал пустой | все операции |
| RECOVERED | replay успешно завершён | все операции |

Повторный recover() — идемпотентная перепроверка: не создаёт записей,
не меняет chain (F3, F4).

## 4. Классы отказов и реакция (§2 FAILURE_AND_THREAT_ANALYSIS) — факт

| Класс | Реакция | Тест |
|---|---|---|
| caller-error (структура входа) | AuditInputError без эффектов; повтор после исправления | C5, I7 |
| дефект слой-записи (хеш/форма) | ledger_integrity_violation; запись не в chain; ключ не занят; повтор после исправления источника легален | C4 |
| расхождение digest/полноты | ledger_digest_mismatch / ledger_completeness_violation + отчёт; НИКАКОЙ авто-коррекции | B33/B34, C8 |
| источник недоступен | SOURCE_UNAVAILABLE + инцидент-запись ledger_reconciliation; отказ all_records() у РЕАЛЬНОГО журнала — SOURCE_UNAVAILABLE после атрибуции слоя (корректировка PHASE 2.1 №2 — отказ НЕ подменяется пустым журналом; никакого фиктивного доингеста/RECONCILED/MISMATCH_COUNT); None-результат all_records() — AuditInputError (fail-closed) | B35/B39/B1/B2; неатрибутируемый источник с отказом all_records() — AuditInputError без эффектов (B3) |
| конфигурация | AuditConfigError при конструировании (OD-14) | I5, A8 |
| сбой процесса | UNRECOVERED → recover() из собственного журнала | F1–F13 |
| повреждение chain | BROKEN-отчёт + LEDGER-инцидент (verify_chain) / AuditStateError без инцидента (recover — журнал дефектен) | A25, F6–F9 |

## 5. Остаточные границы (осознанные, документированы)

1. in-memory chain (PD-13): потеря процесса без внешней персистентности
   — восстановление только из AuditJournal того же процесса; экспорт —
   H.7.6.
2. Метки processing_timestamp УРОВНЯ Ledger и УРОВНЯ записи журнала
   слоя — вне identity-хешей by design (V-9=B/P-ID); tamper-evidence —
   внешние процедуры владельца (H.7.6). Метка уровня ПЕРЕХОДА (POSITION)
   хеш-покрыта source record_sha256 (пример B2 — тест A15).
3. Периодичность сверок — на владельце (OD-8); Ledger не планирует.
4. Digest-only сверка H.6 не даёт per-record гарантий (OD-10; AL-TF-22).
