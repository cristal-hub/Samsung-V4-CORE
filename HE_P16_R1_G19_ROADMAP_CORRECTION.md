# HE-P16 R1 — G-19 ROADMAP CORRECTION (Phase H)

**Проблема (подтверждена):** `HE_P16_NEXT_STAGE_ROADMAP_UPDATE.md` (поставка 9e326b4), Этап 1, заявил «**Остаточное: ни одного**» для T-0, при том что master roadmap привязывает к T-0 документационную работу G-19, не выполненную и не переприсвоенную.

---

## 1. Фактическое состояние (проверено по коду/документам)

| Факт | Доказательство |
|---|---|
| Master roadmap, строка G-19: «Stale markers / docs drift» — `__stage__="HE-1"` stale (K5); README_CORE_BASELINE composition predates H5-H7; docstring `_EXECUTION_DISABLED` vs constant; тип: docs; «conftest pin update in same stage»; «Resolve by: **T-0**»; «owner-visible» | `MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md:914` |
| Master roadmap §16.1 (объём T-0): «documentation-only refresh of stale markers (G-19) **with owner visibility** (conftest pin + `__stage__` bump in one authorized micro-stage)» | `MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md:1049` |
| `historical_engine/__init__.py:53` — по-прежнему `__stage__ = "HE-1"` | grep R1 |
| `conftest.py` не изменён | git status: conftest-файлы вне диффа R1 |
| Предыдущее задание прямо запрещало менять conftest.py / `__stage__` / metadata без отдельного решения владельца | задание HE-P16 (Часть 1 §1.3) |

**Оценка:** отсутствие изменений conftest.py/`__stage__` в поставке HE-P16 было **правильным** (запрет задания). Некорректным было заявление «остаточное: ни одного» — G-19 фактически остался открытым и не был переприсвоен. Находка D-DOC-1 red team подтверждена.

## 2. Исправление дорожной карты (текстовая коррекция; файлы roadmap не редактируются — защищённые правила видимости)

### 2.1. Корректный статус этапа T-0 (замена строки «ЗАВЕРШЁН … остаточное: ни одного»)

> **Этап 1. T-0 — Regression runner — ПОСТАВЛЕН (2 поставки: 9e326b4 + R1); ПРИЁМКА — ЗА ВЛАДЕЛЬЦЕМ.**
> * Поставка HE-P16: runner v1 (22/22 PASS, 3825+36).
> * Поставка R1: runner v2 hardened (per-suite timeout, реальный subprocess Ctrl+C, min-pass floors, registry drift fail-closed, JSON вне репозитория, статус-модель B6) — официальный прогон 23/23 PASS (3825+80 passed + 38 skipped, exit 0); self-тесты 80 passed + 2 Windows-only skipped.
> * **Остаточное T-0:** (1) G-19 — deferred, требует отдельного owner approval (см. §2.2); (2) Windows-верификация владельцем (W-V-1..W-V-7, `HE_P16_R1_WINDOWS_COMPATIBILITY_REPORT.md` §5); (3) перекалибровка floor'ов от принятой владельцем регрессии R1.
> * G-19 **НЕ объявляется выполненным**.

### 2.2. G-19 — статус deferred (точная формулировка)

> **G-19 (stale markers / docs drift) — DEFERRED, требует отдельного owner approval.**
> * Содержание: обновление `historical_engine/__init__.py:__stage__` (сейчас "HE-1"), conftest pin, README_CORE_BASELINE.md, docstring `_EXECUTION_DISABLED`→`EXECUTION_DISABLED`.
> * Почему не выполнено: изменение `__stage__`/conftest/metadata прямо запрещено заданиями HE-P16 и HE-P16_R1 (§1.3/§14) без отдельного письменного решения владельца; конфликт «Resolve by: T-0» master roadmap с этим запретом не разрешался исполнителем в одностороннем порядке.
> * Форма будущего выполнения: отдельный docs-микроэтап с owner visibility (прецедент метода: Stage E Correction 01 §7 SHA-протокол), одномоментно с pin-обновлением conftest (по формулировке master roadmap §16.1).
> * Последствие отложения: чисто документационный дрейф (маркер стадии, docstring); на исполнение/безопасность не влияет; K5-наблюдение остаётся открытым в реестре гэпов.

### 2.3. Что НЕ меняется

* Порядок этапов T-0 → F2 → F3 → Exit Family → ExitResult → exit blocks → Metrics → Research Orchestrator → Integration Harness — не переносится.
* conftest.py, `__stage__`, metadata — не изменялись и в R1 (проверка Phase J).
* Никакая другая работа не «закрывается» этим документом.

## 3. Кросс-проверка согласованности дорожных карт после коррекции

| Документ | Состояние после R1 |
|---|---|
| master roadmap §16.1 (T-0 объём) | G-19 остаётся в объёме T-0 как deferred-хвост с owner approval — противоречие «Resolve by: T-0» разрешено явной пометкой deferred |
| `HE_P16_NEXT_STAGE_ROADMAP_UPDATE.md` Этап 1 | корректируется настоящим документом (оригинал не редактируется — он part принятой поставки; владельцу рекомендуется принять настоящую формулировку как superseding) |
| `HE_P16_R1_INTEGRATED_ROADMAP.md` | использует корректную формулировку §2.1/§2.2 (Phase I) |
| D-DOC-1 (red team) | закрыт настоящим документом |

## 4. Прямые ответы (задание §10 Phase H)

1. T-0 отмечен как отдельно поставленная часть — да (§2.1).
2. Проверка/приёмка владельцем после R1 — показана явно (§2.1, остаточное 2).
3. G-19 сохранён как deferred — да (§2.2).
4. G-19 требует отдельного owner approval — да.
5. conftest.py / `__stage__` / metadata не менялись — да (Phase J, SHA-аудит).
6. G-19 не объявлен выполненным — да.
7. Незавершённые работы не скрыты — да (остаточное T-0 перечислено).
