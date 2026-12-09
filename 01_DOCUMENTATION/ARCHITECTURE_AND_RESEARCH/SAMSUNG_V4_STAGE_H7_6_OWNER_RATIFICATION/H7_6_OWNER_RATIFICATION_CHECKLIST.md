# SAMSUNG V4 CORE — H7.6 — STAGE 0
# H7_6_OWNER_RATIFICATION_CHECKLIST.md — ПРАКТИЧЕСКИЙ ЧЕК-ЛИСТ
# ВЛАДЕЛЬЦА ДЛЯ РАТИФИКАЦИИ H7.6 STAGE 0

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — INDEPENDENT OWNER RATIFICATION AUDIT
(документ 7 из 8 досье)
**Базовый commit аудита:** `c696a28eebebec16f26ee464172003ccf2952ca4`
**Дата:** 2026-12-09.

**Как пользоваться:** чек-лист выполняется владельцем последовательно;
пункт считается выполненным ТОЛЬКО при наличии записанного решения
(протокол владельца: ID решения, дата, выбор, подпись/ссылка).
Пропуск любого «СТОП»-пункта блокирует переход к следующей секции.
Чек-лист НЕ является разрешением на реализацию — только структурирует
решения.

---

## СЕКЦИЯ A — ПРОВЕРИТЬ (верификация поставки и аудита; без решений)

| # | Пункт | Как проверить | Готово |
|---|---|---|---|
| A-1 | База Stage 0 = `c696a28` (Correction G загружен владельцем) | `git rev-parse HEAD`; diff `8e81680..c696a28` = 2 файла (отчёт + манифест) | ☐ |
| A-2 | Состав пакета: 14 документов + манифест; манифест 14/14 | `sha256sum -c` по SHA256_MANIFEST.txt каталога | ☐ |
| A-3 | История поставок A–G затрагивает только каталог Stage 0 | `git diff --name-only 0d29299^..c696a28 | grep -v …PERSISTENCE` = пусто | ☐ |
| A-4 | Независимый аудит выполнен и противоречий не нашёл | документы 2/4/5 досье: 0 CONTRADICTED / 0 NOT CONFIRMED | ☐ |
| A-5 | Вердикт аудита — B (WITH BLOCKERS) с перечнем BL-1…BL-10 | EXECUTIVE_SUMMARY §0/§2 | ☐ |
| A-6 | Ограничения L-1…L-22 просмотрены и приняты к сведению | документ 6 (особенно L-7…L-16) | ☐ |

## СЕКЦИЯ B — ЯДРО АРХИТЕКТУРЫ (ратифицировать целиком или отклонить)

| # | Решение | Вопрос владельцу (кратко) | Рекомендация | Статус |
|---|---|---|---|---|
| B-1 (OD-H76-6) | Durable acknowledgement rev. C | ACK — единственная точка подтверждения; verify-then-commit и последовательность flush сохраняются. Mode N: WITNESS_PREPARE исключён; профиль PJ→EJ→AJ→METADATA→ACK_COMMIT. N-specific ACK/metadata/discovery schema и crash-классификация обязательны в Implementation Spec; неоднозначный хвост → BLOCKED, автоматический fallback запрещён. | RATIFY + LIMITATIONS | ☑ |
| B-2 | Единый сегмент EJ в исходном порядке + verbatim-принцип + запрет системного времени в порядке подтверждений | Утверждено владельцем. | RATIFY | ☑ |
| B-3 | Машина 10 состояний; BLOCKED→COMPLETE запрещён; fail-closed без авто-починки | Утверждено с адаптацией Mode N без вымышленных witness-состояний. | RATIFY + LIMITATIONS | ☑ |
| B-4 | Снимки — только верификационные якоря (не источник) | Утверждено владельцем. | RATIFY | ☑ |
| B-5 | Двусторонняя сверка EJ↔PJ (8.1/8.2) + RESET-классификация (R1–R7) при НЕзакрытии PI-2 | Утверждено с ограничением: PI-2 global EJ/PJ ordering остаётся NOT COVERED. | RATIFY + LIMITATIONS | ☑ |
| B-6 | Вариант A хранилища (segment write-once canonical JSON); SQLite/снимки-как-источник/бинарные форматы/сетевые СУБД — отклонены | Утверждено владельцем. | RATIFY | ☑ |

## СЕКЦИЯ C — ОТКРЫТЫЕ РЕШЕНИЯ OD-H76 (каждое — записанное решение)

| # | Решение | Вопрос (кратко; полный — документ 3) | Рекомендация | Статус |
|---|---|---|---|---|
| C-1 (OD-H76-1) | restore API | Контракт restore_records для трёх журналов утверждён как архитектурное решение; реализация отдельно, без изменения защищённых пакетов до отдельного разрешения. | RATIFY_WITH_LIMITATIONS | ☑ |
| C-2 (OD-H76-2) | Слоты VPM | Утверждён публичный register_slot_identity; реализация отдельно, защищённый VPM не менять в этой стадии. | RATIFY_WITH_LIMITATIONS | ☑ |
| C-3 (OD-H76-3) | stream_epoch | Для v1 утверждена блокировка RESUME при невозможности доказать продолжение epoch; варианты A/B — отдельная будущая работа. | DEFER_PENDING_EVIDENCE | ☑ |
| C-4 (OD-H76-4 + ND-2) | Кеденс flush | Flush после каждого deliver() с непустым суффиксом и после каждой RecoverySession; операционная цена принята, пересмотр возможен по статистике. | RATIFY_WITH_LIMITATIONS | ☑ |
| C-5 (OD-H76-5) | Retention | Retention/rotation отложены в Implementation Spec; write-once и запрет автоматического удаления подтверждённой истории сохраняются. | DEFER_TO_IMPLEMENTATION_SPEC | ☑ |
| C-6 (OD-H76-8) | ФС-гарантии | Windows + локальная NTFS, один основной домен (Mode N). Implementation Spec обязана определить поддерживаемый Windows durable-write/replace механизм и проверить crash-поведение в R2/R8. POSIX dir-fsync нельзя механически переносить; никаких durability-гарантий до доказательств. | RATIFY_WITH_LIMITATIONS | ☑ |
| C-7 (OD-H76-9) | Witness-режим | **Владелец выбрал Mode N** для v1: один локальный накопитель, без независимого Witness; при неопределённости — BLOCKED / fail-closed. F — возможное будущее расширение; R — вне v1. | RATIFY_WITH_LIMITATIONS (owner choice: N) | ☑ |
| C-8 (OD-H76-10 + ND-1) | Усечение/инциденты + нумерация после Case B | Владелецческое усечение/инциденты — в Implementation Spec; ND-1 остаётся открытым, G+1 + sentinel только кандидат, не утверждённый инвариант. Автоматическое усечение запрещено. | DEFER_TO_IMPLEMENTATION_SPEC | ☑ |
| C-9 (OD-H76-11) | Инициализация | Явная INITIALIZE_NEW / init_storage, отказ при любых существующих артефактах, запрет авто-переинициализации. Mode N: witness-каталог и witness-000000 отсутствуют; факт нового хранилища подтверждается только явной владельческой декларацией/записью. Пустое хранилище само по себе не считается новым. | RATIFY_WITH_LIMITATIONS | ☑ |
| C-10 (ND-3) | Runbook'и | Runbook'и восстановления обязательны в Implementation Spec и являются условием R9 acceptance. | DEFER_TO_IMPLEMENTATION_SPEC | ☑ |
| C-11 | Имя нового пакета | Владелец выбрал durable_persistence/. | RATIFY | ☑ |
| C-12 (ND-4, Correction H-4) | Целевая production OS/filesystem | **Владелец выбрал Windows для разработки и использования + локальная NTFS**. Linux не входит в v1. Windows-specific durability evidence и тесты R2/R8 остаются обязательными. | RATIFY_WITH_LIMITATIONS (owner choice: Windows + NTFS) | ☑ |

## СЕКЦИЯ D — УСЛОВИЯ, КОТОРЫЕ НЕЛЬЗЯ ПРОПУСТИТЬ (СТОП-пункты)

1. **СТОП-1:** до записи решений B-1…B-6 ни один этап R1–R9 не
   начинается (ROADMAP R1 fail-closed).
2. **СТОП-2:** R3 не начинается без ратифицированного OD-H76-1
   (restore API) — реализация меняет защищённые журналы.
3. **СТОП-3:** R4 не начинается без OD-H76-9 (режим witness) и
   OD-H76-8 (платформа + dir-fsync).
4. **СТОП-4:** в режиме F witness-каталог обязан быть в РЕАЛЬНО
   независимом домене отказа (не второй каталог того же диска!);
   аттестация — честная; резервное копирование witness — настроено
   ДО первого flush-цикла.
5. **СТОП-5:** никаких изменений защищённых пакетов (вкл. restore API
   и re-registration) без ОТДЕЛЬНОЙ будущей поставки ратификации —
   документационные проекты OD-H76-1/2 НЕ являются разрешением.
6. **СТОП-6:** EXECUTION не активируется ни при каком исходе
   ратификации; live orders запрещены безусловно.
7. **СТОП-7:** Implementation Specification обязана воспроизводить
   ограничения L-1…L-22 (документ 6) без смягчения.
8. **СТОП-8 (Correction H-4):** durability-гарантии НЕ утверждаются
   до ответа на ND-4 (целевая production OS/filesystem);
   POSIX-допущения НЕ переносятся на Windows без платформенных
   доказательств; до закрытия ND-4 универсальная durability
   guarantee для H7.6 не заявляется (документ 8 §4a).

## СЕКЦИЯ E — ВОПРОСЫ, КОТОРЫЕ НЕЛЬЗЯ РЕШИТЬ ТОЛЬКО ПО ДОКУМЕНТАЦИИ
(§2 п.7 ТЗ аудита — требуют дополнительного доказательства/действия)

| # | Вопрос | Что требуется | Когда |
|---|---|---|---|
| E-1 | Реальная атомарность replace+fsync+dir-fsync на целевой ФС (обоих доменов) | платформенный тест + crash-injection | до R2/в R8 |
| E-2 | Физическая независимость доменов режима F | владельческая аттестация по документированной топологии (декларация) + отдельные пробы | до init_storage |
| E-3 | Фактическое поведение всех crash-окон | R8: 19+A1-A10+W1-W9+X1-X12 1:1 | R8 |
| E-4 | Поведение при disk-full/permission failures на реальной ФС | R2/R8 fault-фикстуры + эксплуатационный мониторинг | R2/R8 |
| E-5 | Однозначность Case-семантики на реальных данных | R6: все 16 строк D-C × режимы N/F (позитив/негатив) | R6 |
| E-6 | Эксплуатационная приемлемость Case B-нагрузки | статистика инцидентов + право пересмотра кеденса (ND-2) | эксплуатация после R9 |
| E-7 (Correction H-4) | Платформенная crash durability целевой OS/filesystem (ND-4): Windows API/ограничения или POSIX fsync/rename-семантики — по фактической платформе | документированные гарантии платформы + platform-specific тесты (документ 8 §4a) | до R2 / в R2+R8 |

## СЕКЦИЯ F — ИТОГ РАТИФИКАЦИИ (заполняется владельцем)

| # | Пункт | Результат |
|---|---|---|
| F-1 | Ядро Stage 0 (секция B) | ☑ РАТИФИЦИРОВАНО С ОГРАНИЧЕНИЯМИ (см. owner decision record) / ☐ ОТКЛОНЕНО |
| F-2 | OD-H76-1…11 + ND-1…4 (секция C) | ☑ все решения записаны; ND-1 и перечисленные пункты отложены до Implementation Spec / ☐ |
| F-3 | Блокеры BL-1…BL-10 | ☑ все имеют явное решение или отложены до Implementation Spec / ☐ |
| F-4 | Ограничения L-1…L-22 | ☑ приняты для H7.6 v1 с уточнением применимости: Mode F-only положения L-10/L-13 и witness-сценарии L-7…L-9/L-12 не являются функциями Mode N; L-16 уточнён выбором Windows + NTFS, но durability ещё не доказана |
| F-5 | Статус после ратификации | ☑ RATIFIED_WITH_LIMITATIONS — ограничения L-1…L-22 приняты с оговорками применимости, см. owner decision record; реализация — ТОЛЬКО после отдельной Implementation Specification / ☐ RATIFIED / ☐ НЕ РАТИФИЦИРОВАНО |
| F-6 | Подпись/протокол | 2026-12-09; явное подтверждение владельца «Утверждаю рекомендованный пакет H7.6»; H7_6_OWNER_DECISION_RECORD_2026-12-09.md |

**Напоминание о статусе:** любой положительный исход F-1…F-5 означает
«INDEPENDENT AUDIT COMPLETED — OWNER RATIFICATION (по протоколу
владельца)». Он НЕ тождественен ACCEPTED реализации и НЕ авторизует
ни код, ни EXECUTION. Реализация — отдельная поставка после отдельной
Implementation Specification.


## OWNER DECISIONS RECORDED — 2026-12-09

* **C-7 / OD-H76-9:** owner selected Witness Mode N for v1; one local storage device, no independent second Witness domain. Fail-closed / owner intervention remains mandatory when recovery evidence is ambiguous.
* **C-12 / ND-4 / OD-H76-8 platform selection:** owner selected Windows for development and use with local NTFS. Linux is outside v1. Platform-specific Windows durability evidence and R2/R8 tests remain mandatory.
* Full decision record: `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_6_OWNER_RATIFICATION/H7_6_OWNER_DECISION_RECORD_2026-12-09.md`.
* These two decisions do not constitute full Stage 0 ratification or implementation authorization.

---

## CORRECTION H — CHANGELOG (2026-12-09)

* **H-3 (ND-1):** пункт C-8 переформулирован — ND-1 явно помечен как
  ОТКРЫТОЕ ПРЕДЛОЖЕНИЕ (не обязательный контракт до владельческого
  решения); предлагаемый вариант G+1/сентинел подан как вопрос, а
  не как инвариант.
* **H-4 (ND-4):** добавлен пункт C-12 — новый открытый вопрос
  владельцу о целевой production OS/filesystem; добавлены СТОП-8
  (durability-гарантии не утверждаются до ответа; POSIX-допущения
  не переносятся на Windows без доказательств) и E-7 (платформенная
  crash durability — prerequisite).
* Статистика сценариев/статусов досье согласована с документами
  4/5 (32 сценария = 28 core + 4 supplemental; evidence 29 CONFIRMED
  + 1 CONFIRMED WITH NOTE — Correction H-1/H-2).
* Решения владельца за него НЕ принимались.


## OWNER DECISION PACKAGE — 2026-12-09 (SUPPLEMENTAL)

* Владелец утвердил рекомендованный пакет H7.6: B-1…B-6 и C-1…C-11 с ограничениями и отложенными вопросами, указанными в строках выше.
* Mode N: WITNESS_PREPARE не выполняется; ACK остаётся единственной точкой подтверждения. N-specific ACK/metadata/discovery contract должен быть специфицирован до реализации; неоднозначный хвост ведёт к BLOCKED.
* Mode N initialization: witness-каталог и witness-000000 не создаются; требуется явный INITIALIZE_NEW и запись владельца.
* ND-1 остаётся открытым предложением; G+1/sentinel не утверждены.
* F-1/F-2 отражают owner dispositions; BL-1…BL-10 dispositioned; владелец явно принял L-1…L-22 с уточнением применимости Mode N, см. раздел G owner decision record. Итоговый статус — RATIFIED_WITH_LIMITATIONS. Реализация не авторизована.
* Подробная запись: 01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_6_OWNER_RATIFICATION/H7_6_OWNER_DECISION_RECORD_2026-12-09.md.
