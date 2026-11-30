# Samsung V4 CORE

## Назначение

Это чистая активная рабочая основа проекта Samsung V4.
Исторический репозиторий Samsung-V4-BASELINE сохраняется отдельно
и не заменяется этим экспортом.

## Состав

- candidate/ — принятый Stage A API bridge.
- Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/ — принятая интеграция H.2.
- Samsung_V4_STAGE_H3/ — Strategy Runtime H.3 с финальным trace correction.
- 01_DOCUMENTATION/ — архитектурные аудиты, blueprint и corrections.
- H2_INTEGRATION_VERIFICATION.txt — проверка интеграции H.2.
- REGRESSION_REPORT_H2_H3_2026-11-30.txt — сводный локальный regression report.
- SHA256_MANIFEST.txt — контрольные SHA-256 файлов данного экспорта.

## Зафиксированные версии

H.2 integration:
4df57c1b0e5f3d2f126aa4f35f2826d93f0153bb

H.3 final trace correction:
e85f40e26d79da3e1c3f62de5de82148956c9f74

Stage A API bridge SHA-256:
94330280e6c64c84aad8c75f1c4bd2099624b8b477e4e7682646ad266b33d3ee

## Regression checkpoint

- H.2: 159 passed, 1 skipped
- H.2.1: 58 passed
- H.2.1.1: 30 passed
- H.3: 150 passed
- Итого: 397 passed, 1 skipped, 0 failed в успешных прогонах.

H.2.1 и H.2.1.1 проверялись в изолированных тестовых копиях.
Локальные корректировки поиска путей в conftest.py не переносились
в принятые пакеты.

Эти результаты не являются доказательством прибыльности стратегии,
готовности к LIVE или полной готовности приложения к эксплуатации.

## Правила разработки

1. H.2 и H.3 — защищённая принятая основа.
2. Изменять принятые компоненты можно только по отдельному согласованному ТЗ.
3. Не переписывать архитектуру ради удобства реализации.
4. Сохранять обратную совместимость.
5. Каждая новая стадия должна включать тесты, SHA-256 manifest
   и отчёт об изменениях.
6. Исполнитель возвращает ZIP-архив в чат. Не загружает изменения
   в GitHub самостоятельно.
7. FORCE_TRADE не используется и не входит в дальнейшую разработку.

## Ограничения проекта

READ ONLY BASELINE
RESEARCH ONLY
VIRTUAL EXECUTION ONLY
NO LIVE ORDERS
NO REAL MONEY

## Запуск тестов

H.2: из каталога Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED:
py -3.11 -m pytest tests/ -q

H.3: из каталога
Samsung_V4_STAGE_H3\SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME:
py -3.11 -m pytest tests/ -q

Для H.2.1 и H.2.1.1 использовались отдельные тестовые копии,
описанные в regression report.
