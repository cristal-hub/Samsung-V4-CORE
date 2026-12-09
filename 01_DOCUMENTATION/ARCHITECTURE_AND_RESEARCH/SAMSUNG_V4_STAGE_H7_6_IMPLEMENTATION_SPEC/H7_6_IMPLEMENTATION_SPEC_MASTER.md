# SAMSUNG V4 CORE — H7.6 — IMPLEMENTATION SPECIFICATION
# H7_6_IMPLEMENTATION_SPEC_MASTER.md — ГЛАВНЫЙ ДОКУМЕНТ
# (MODE N — WINDOWS + NTFS, БЕЗ НЕЗАВИСИМОГО WITNESS)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Implementation Specification (документ 1 из 8 + манифест)
**Базовый commit:** `10807484873f6663d3812238e99a6a963febfac3`
**Дата:** 2026-12-09.
**Статус:** **IMPLEMENTATION SPECIFICATION — READY FOR OWNER REVIEW.**
Это НЕ разрешение R2–R9; окончательное разрешение выдаётся владельцем
после независимого аудита и утверждения спецификации (L-20).

**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.

---

**Ратифицированная основа:** Stage 0 + Owner Ratification — итоговый
статус владельца **RATIFIED_WITH_LIMITATIONS** (Owner Decision Record
2026-12-09; B-1…B-6, C-1…C-11, BL-1…BL-10, L-1…L-22 с уточнениями
применимости Mode N §G). Спецификация не переоткрывает ни одного
ратифицированного решения.

## 1. НАЗНАЧЕНИЕ H7.6 И ГРАНИЦЫ ОТВЕТСТВЕННОСТИ

H7.6 — слой **durable persistence and process restart recovery** для
исследовательской (виртуальной) платформы Samsung V4: он делает
долговечными ТОЛЬКО три принятых журнала (PJ/EJ/AJ) и создаёт
детерминированное восстановление после полного перезапуска процесса.

* Владельцы контрактов НЕ меняются: EJ — H7.5 virtual_execution;
  PJ — H7.3.1 virtual_position; AJ — H7.4 audit_ledger. H7.6 — новый
  пакет `durable_persistence/` (имя выбрано владельцем, C-11), который
  ЧИТАЕТ публичные API слоёв и пишет/верифицирует хранилище.
* НЕТ: live trading, брокерских ордеров, реальных денег, активации
  EXECUTION, мутаций защищённых пакетов (кроме ратифицированных
  публичных контрактов restore_records/register_slot_identity, и то
  ТОЛЬКО при отдельном разрешении — OD-NEW-3), мультипроцессного
  доступа (L-19), авто-удаления подтверждённой истории (C-5).
* Платформа v1: **Windows + локальная NTFS, один storage domain,
  Mode N** (без независимого Witness; Mode F/R исключены; C-6/C-7/C-12).

## 2. ИТОГОВАЯ АРХИТЕКТУРА MODE N

* **Формат:** вариант A — canonical JSON write-once segments
  (B-6); SQLite/бинарные журналы/сетевые СУБД/снимки-как-источник
  исключены.
* **Цикл записи (ратифицирован B-1):**
  `PJ → EJ → AJ → METADATA → ACK_COMMIT` — WITNESS_PREPARE
  отсутствует; ACK_COMMIT — единственная точка durable-подтверждения;
  следующий цикл не начинается до завершения предыдущего.
* **Каденс (C-4):** flush после каждого `deliver()` с непустым
  suffix и после каждой RecoverySession.
* **Подтверждение:** verify-then-commit; ACK-цепочка по
  content-хешам; metadata — манифест, НЕ подтверждение.
* **Восстановление:** десять состояний fail-closed (B-3);
  неоднозначный неподтверждённый хвост → RECOVERY_BLOCKED (H76-B-31N);
  автоматический fallback запрещён; RESUME честно заблокирован (C-3);
  снимки — только верификационные якоря (B-4).
* **Нумерация поколений:** позиция ack-цепочки (PROPOSAL OD-NEW-1 —
  на подтверждение владельцем); ND-1 остаётся OPEN.
* Подробности: документ 2 (ACK/metadata протокол, гейты N0-N7,
  классификация N-01…N-17), документ 5 (recovery-алгоритм, runbooks).

## 3. КОМПОНЕНТЫ И СВЯЗИ

```
                    ┌────────────────────────────────────────────┐
 glue (deliver) ──▶ │ FlushCoordinator (durable_persistence/flush)│
                    │   фазы 1-5; один цикл за раз; VERIFY-0      │
                    └───────┬───────────────────┬────────────────┘
                            │                   │
       SegmentStore/MetadataStore/AckStore      durable_write_once
       (write-once артефакты, chain-хеши)       (Windows-примитив,
                            │                    док. 3 §3)
                            ▼
             <storage_root> segments/ metadata/ acks/
                            ▲
                    │ recovery-алгоритм (док. 5 §3; гейты N0-N7)
                    │ restore_records (C-1) + существующие recovery слоёв
                    ▼
   virtual_execution / virtual_position / audit_ledger
   (ЗАЩИЩЕНЫ: ни одной мутации; интеграция — только публичные API)
```

## 4. DATA / WRITE / RECOVERY FLOW (кратко)

* **Write:** suffix-дельты трёх журналов → verbatim-сегменты (фазы
  1-3) → metadata-<G> (4) → VERIFY-0 (перечитывание+хеши) → ack-<G>
  (5) = ACK_COMMIT. Каждый артефакт — через durable_write_once
  (fsync файла + write-through rename; документ 3).
* **Recovery:** intent → N0-N7 гейты → RECOVERY_COMPLETE на границе K
  либо RECOVERY_BLOCKED с кодом и инвентарём; BLOCKED→COMPLETE только
  явные владельческие пути TRUNC-1/RST-1/INIT-1 (+incident record).
* **Данные:** схема каталогов — документ 2 §1; ACK/metadata-схемы —
  §2-§3; ацикличность ссылок доказана (§5); API — документ 4.

## 5. ПУБЛИЧНЫЕ API И КОНФИГУРАЦИЯ

Полный перечень сигнатур/исключений/инвариантов — документ 4:
StorageRoot/open_storage/init_storage; SegmentStore/MetadataStore/
AckStore; FlushCoordinator.flush; restore_records (C-1);
register_slot_identity (C-2); snapshot-якоря; модель ошибок (13
исключений ↔ H76-B-xxN); конфигурационная идентичность (без времени).

## 6. СОСТОЯНИЯ И ОШИБКИ (сводно)

* Состояния: десять, как в Stage 0 (B-3): STARTUP…RECOVERY_COMPLETE +
  RECOVERY_BLOCKED; граф — документ 5 §2.
* Ошибки: закрытая карта (документ 4 §6); в Mode N не порождаются
  witness-семантики (B-36 зарезервирован); суффикс N — Mode N-сужение
  словаря Stage 0.
* Полная классификация крашей — документ 2 §8 (N-01…N-17).

## 7. SECURITY / SAFETY (без изменений)

* Верхнеуровневые ограничения — дословно (см. шапку); SECURITY §1-§8
  Stage 0 сохраняются; белый список действий H7.6: read-only
  интеграция, собственный storage, recovery-оркестрация.
* Crash-модель не покрывает внешнее вмешательство (L-14); хеш-детекция
  даёт fail-closed при любом несоответствии.
* storage_format.json содержит environment_attestation — ДЕКЛАРАЦИЮ,
  не доказательство (зеркало L-10).

## 8. КРИТЕРИИ ГОТОВНОСТИ (definition of done для H7.6 v1)

1. R2-R9 приняты по дорожной карте (документ 6) с матрицей приёмки
   (документ 7): 45 требований закрыты соответствующими статусами.
2. R8-A process-kill матрица N-01…N-17 подтверждена; **R8-B real
   power-loss выполнен владельцем** — без него durability-заявления
   запрещены (W-06 UNPROVEN; BL-5).
3. Runbook'и RB-1…RB-7 воспроизводимы (ND-3) с incident-записями.
4. L-1…L-22 воспроизведены в acceptance-записи (§10 ниже) с Mode N
   применимостью §G Decision Record.
5. Protected integrity: 0 diff защищённых пакетов (кроме
   ратифицированного исключения R6(a) при OD-NEW-3, построчный
   контроль).
6. EXECUTION не активирован; поставка не содержит кода активации.

## 9. ЗАПРЕТЫ (дословно из §10 ТЗ, применённые к исполнению)

Никаких production-пакетов кроме `durable_persistence/` на этапе R2+;
никаких Python-файлов реализации до разрешения; никаких изменений
код/тесты/контракты/Stage 0/Ratification/root-манифест; никаких
commit/push/PR; никаких самостоятельных утверждений открытых
решений. Защищённые пакеты: Stage A, H2, H3, H5, H6, H7.0, H7.1,
H7.2.5, H7.3.1, H7.4, H7.5, execution_audit_glue.

## 10. ПОЛНЫЙ ПЕРЕЧЕНЬ ОГРАНИЧЕНИЙ L-1…L-22 (приняты владельцем,
2026-12-09, «Принимаю ограничения L-1…L-22 для H7.6 v1»; формулировки
— RATIFICATION_LIMITATIONS §1-§4; Mode N-применимость — §G Decision
Record)

| ID | Ограничение | Mode N-применимость | Требование к реализации | Подтверждающий тест |
|---|---|---|---|---|
| L-1 | PI-2 global EJ↔PJ ordering NOT COVERED | действует | гейты называть якорными, не порядковыми | F-03/S-01-ряд док.7; R7 текст-контроль |
| L-2 | H5 singleton-run equivalence NOT PROVEN | действует | не использовать в гарантиях | R9-документация |
| L-3 | Нет межслойной транзакции | действует | «storage-механизм, не транзакция» | док.2 §9 п.4; R4-тесты |
| L-4 | Upstream-журналы не персистентятся | действует | раскладка без upstream-сегментов | S-05 |
| L-5 | Glue watermark in-memory | действует | H7.6 не персистентит watermark | S-04 |
| L-6 | Окно EXECUTION_WINDOW/_order_context/счётчики — процесс-локальны | действует | не персистентить их | R7 |
| L-7 | Согласованное удаление в двух доменах — вне v1 | Mode F-only формулировка; Mode N-аналог: единый домен вне защиты от согласованного вмешательства | не заявлять двухдоменную защиту | I-03/S-05; док.2 §9 |
| L-8 | Потеря обоих доменов вне защиты | замена: **Mode N — потеря ЕДИНСТВЕННОГО домена вне защиты** (строже) | runbook RB-6; BK-копии | N-17; W-06 |
| L-9 | Теорема локальной неразличимости последнего ack | действует в полном объёме (witness-компенсации нет) | хвост→BLOCKED; OD-NEW-2 трактовка | A-06; R5 |
| L-10 | Аттестация = декларация | действует (environment_attestation) | не выдавать декларацию за доказательство | I-01-тесты |
| L-11 | Режим N: «новое»/«стёртое» неразличимы | действует (базовый режим) | H76-B-34N/B-35N пути | I-02 |
| L-12 | Case B → перманентный BLOCKED | Mode F-only (WITNESS_PREPARE отсутствует); Mode N-правило: любой неоднозначный хвост → BLOCKED | N-09…N-15 | A-06/A-07 |
| L-13 | Witness-каталог/копии обязательны в F | Mode F-only; Mode N: witness отсутствует; внешние BK-копии — владельческая обязанность | RB-6/BK-1 | RC-02 |
| L-14 | Crash-модель без внешнего вмешательства | действует | хеш-детекция вмешательства → BLOCKED | A-08; R5 |
| L-15 | Динамическая проверка отсутствует (crash-injection = R8) | действует | R8-A/R8-B обязательны | W-05/W-06 |
| L-16 | ФС-гарантии — платформенное обязательство | уточнено: Windows+NTFS выбран (C-12); durability НЕ доказана; POSIX dir-fsync не переносится | документ 3 целиком; R2/R8 | W-01…W-08 |
| L-17 | NO EXECUTION ACTIVATION | действует безусловно | grep-контроль поставки | S-01 |
| L-18 | RESUME заблокирован | действует | EPOCH_CONTINUATION_UNAVAILABLE | S-03 |
| L-19 | Однописатель, однопроцесс | действует | FlushCoordinator единственный писатель | S-02 |
| L-20 | Ратификация/спецификация ≠ разрешение на реализацию | действует | запуск этапов — только явные разрешения владельца | весь документ 6 |
| L-21 | AJ нереконструируем из EJ | действует | H76-B-32N при утрате AJ | S-06 |
| L-22 | Монотонный рост; disk-full fail-closed | действует | нет авто-удаления; RT-02 | RT-01/RT-02 |

**Правило:** ни одно L-ограничение не удалено и не смягчено;
Mode F-only положения (L-7…L-10, L-12, L-13) не выдаются за функции
Mode N; L-16 уточнён выбором платформы при сохранении субстанции
(§G Decision Record).

## 11. ССЫЛКИ НА ДОКУМЕНТЫ ПАКЕТА

1. **H7_6_IMPLEMENTATION_SPEC_MASTER.md** (этот) — обзор и границы.
2. **MODE_N_ACK_AND_METADATA_PROTOCOL.md** — ACK/metadata-схемы,
   гейты N0-N7, ацикличность, N-01…N-17.
3. **WINDOWS_NTFS_DURABILITY_CONTRACT.md** — Windows-примитивы,
   durable_write_once, UNPROVEN-реестр, R2/R8-тесты.
4. **H7_6_API_AND_DATA_CONTRACTS.md** — все API и инварианты.
5. **H7_6_FAILURE_AND_RECOVERY_SPEC.md** — recovery-алгоритм,
   runbooks RB-1…RB-7, incident records.
6. **H7_6_IMPLEMENTATION_ROADMAP_R1_R9.md** — R1 (закрыт) и R2-R9
   с scope/acceptance/stop-условиями.
7. **H7_6_ACCEPTANCE_AND_TEST_MATRIX.md** — 45 требований → тесты.
8. **H7_6_OPEN_DECISIONS_AND_IMPLEMENTATION_RISKS.md** — ND/BL
   статусы, OD-NEW-1…5, риски, stop-условия.
9. **SHA256_MANIFEST.txt** — хеши всех восьми документов.

## 12. ЯВНЫЕ ЗАЯВЛЕНИЯ О НЕПРОВЕРЕННОМ

1. Windows durability НЕ доказана (W-06/W-07 UNPROVEN до R8-B).
2. Реализация не существует: ни один этап R2-R9 не начат и не
   разрешён настоящим пакетом.
3. Mode N ACK/metadata/discovery-профиль — проект, подлежащий
   независимому аудиту до реализации (BL-7 — обязательная предпосылка
   выполнена этим пакетом, но требует утверждения).
4. PROPOSAL-статусы (OD-NEW-1…OD-NEW-5) — предложения GLM, не
   решения владельца.
5. Финальный статус пакета: **IMPLEMENTATION SPECIFICATION — READY
   FOR OWNER REVIEW** — не ACCEPTED, не IMPLEMENTATION AUTHORIZED.
