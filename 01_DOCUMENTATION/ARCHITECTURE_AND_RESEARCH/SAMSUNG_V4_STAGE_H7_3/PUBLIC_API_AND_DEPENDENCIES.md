# SAMSUNG V4 — STAGE H.7.3.0
# PUBLIC_API_AND_DEPENDENCIES — ПУБЛИЧНЫЙ API И ЗАВИСИМОСТИ (ПРЕДЛОЖЕНИЕ)

**Дата:** 2026-12-02 (стадия H.7.3.0 — Architecture Discovery & Design).
**База:** `b5463a92d3b50c8c38d1e6d19ecf79c6c3864d5e` (H.7.2.3).
**Статус:** [ПРЕДЛОЖЕНИЕ]. Зеркало структуры `PUBLIC_API_AND_DEPENDENCIES.md`
H.7.2: реальная реализация появится только в ТЗ реализации H.7.3
после утверждения архитектуры и решений PD-1…PD-20.

---

## 1. Структура пакета `virtual_position/` [ПРЕДЛОЖЕНИЕ]

```
virtual_position/
    __init__.py      — публичные экспорты (единственная точка импорта;
                       mirror __init__.py decision_stream [ФАКТ])
    manager.py       — VirtualPositionManager: фасад, apply()/on_reset(),
                       реестры, views, config
    state_machine.py — PositionStateMachine: переходы slot/вхождения
    policy.py        — PositionOperationPolicy (frozen данные владельца),
                       PriceBasis, валидация политики
    model.py         — VirtualPosition, PositionTransition, MarketDataView,
                       PositionView/PortfolioView, словари, canonical-хеши
    journal.py       — PositionJournal (append-only, digest)
    views.py         — сборка read-only снимков (PortfolioView builder)
    errors.py        — иерархия PositionError (зеркало P-23)
    tests/           — только в ТЗ РЕАЛИЗАЦИИ (в H.7.3.0 запрещено)
```

## 2. Направления зависимостей (без циклов; S-12)

```
virtual_position/  ──импортирует──▶  signal_interpretation (публичный
                                      SignalRecord, DC-5 [ПРИНЯТО])
                    ──импортирует──▶  risk_gate (публичный RiskVerdict,
                                      DC-6; import допустим только из
                                      публичного API пакета)
                    ──импортирует──▶  decision_stream (публичный
                                      ResetNotice; InstanceBinding НЕ
                                      нужен VPM — identity приходит в
                                      самих контрактах)
virtual_position/  ──НЕ импортирует──▶ decision_engine (родословная —
                                      ТОЛЬКО хеши; прямой доступ к
                                      результатам H.6 не требуется и
                                      запрещён N-11-аналог)
virtual_position/  ──НЕ импортирует──▶ runtime_orchestration, H.3
                                      strategy_runtime (рыночные данные —
                                      ТОЛЬКО MarketDataView от glue;
                                      никаких вызовов lifecycle [ФАКТ
                                      N-8 запрет «не вызывает H.3/H.5
                                      lifecycle»])
signal_interpretation/, risk_gate/, decision_stream/, decision_engine/,
runtime_orchestration/ ──НЕ импортируют──▶ virtual_position (НИКОГДА;
                                      проверяемо AST-гейтом будущей
                                      стадии — прецедент группы F H.7.2
                                      и групп J H.5/H.6 [ПРИНЯТО])
audit_ledger/ (H.7.4) ──импортирует──▶ virtual_position (публичные
                                      записи журнала/transition/digest)
virtual_execution/ (H.7.5) ──шиов──▶ future fill→transition контракт
                                      (DOWNSTREAM_INTEGRATION.md §4)
```

Правила: только публичные API принятых пакетов; приватные поля
(`journal._records`, реестры, engine.state) запрещены (§13/§16 ТЗ
прецедентов); до появления пакетов `risk_gate/`/`audit_ledger/` (реализация
H.7.2/H.7.4 ещё впереди — [ФАКТ: в репозитории есть только
decision_engine/, decision_stream/, signal_interpretation/,
runtime_orchestration/]) зависимость от risk_gate фиксируется по
АРХИТЕКТУРЕ H.7.2.3 (DC-6 контракты документа) — реализация H.7.3
стартует после реализации H.7.2 (IMPLEMENTATION_ROADMAP.md §2).

## 3. Публичный API VirtualPositionManager [ПРЕДЛОЖЕНИЕ]

```python
class VirtualPositionManager:
    def __init__(self, *, policy: PositionOperationPolicy) -> None:
        """fail-closed: неполная/некорректная политика —
        PositionConfigError до любых мутаций (прецедент Q-1 [ФАКТ],
        RiskGateConfigError H.7.2). position_config_sha256 вычисляется
        и верифицируется конструктором (прецедент DC-5/RiskProfile)."""

    # --- основная операция -------------------------------------------
    def apply(self, signal: SignalRecord, verdict: RiskVerdict, *,
              view: Optional[MarketDataView] = None,
              processing_timestamp: Optional[str] = None
              ) -> PositionTransition:
        """Применение разрешённого кандидата. Требования протокола:
        (1) verdict.allowed == True (иначе PositionStateError —
        протокол DC-7 [ФАКТ]); (2) signal_kind ∈ {ENTRY_SIGNAL,
        EXIT_SIGNAL} (NO_SIGNAL/ERROR_SIGNAL вердиктов не имеют —
        §13 H.7.2; появление — протокол); (3) связка пары по
        signal_sha256 (защита глубины); (4) view обязателен для
        state-changing kinds и обязан быть на версии сигнала
        (класс B-аналог: невязка — audit-only position_data_violation,
        транзишна нет, повтор допустим); (5) decision_sha256 не в
        реестре применённых (иначе PositionStateError);
        (6) stream_epoch ≥ floor (иначе PositionStateError).
        Возврат: frozen PositionTransition (state-changing ИЛИ
        диагностический kind — журнал всегда фиксирует исход);
        исключения — §5."""

    # --- RESET ---------------------------------------------------------
    def on_reset(self, notice: ResetNotice, *,
                 processing_timestamp: Optional[str] = None) -> Optional[PositionTransition]:
        """DC-2: очистка ВСЕГО мутабельного состояния экземпляра
        (реестры, счётчики, watermark) + floor = stream_epoch_after;
        открытая позиция закрывается RESET_CLEARING (PD-11);
        журнал сохраняется; повтор (rid, stream_epoch_after) — no-op +
        audit-запись position_reset_observation; устаревший
        (epoch_after ≤ floor) — PositionStateError. Возврат:
        RESET_CLEARING-транзишн (или None при FLAT)."""

    # --- чтение состояния (диагностика/адаптер контекста) ---------------
    def is_applied(self, runtime_instance_id: str,
                   decision_sha256: str) -> bool: ...
    def transition_for(self, runtime_instance_id: str,
                       decision_sha256: str) -> Optional[PositionTransition]: ...
    def epoch_floor(self, runtime_instance_id: str) -> Optional[int]: ...
    def position_view(self, runtime_instance_id: str) -> Optional[PositionView]: ...
    def portfolio_view(self, runtime_instance_id: str, *,
                       mark_price: Optional[float] = None,
                       mark_epoch: Optional[int] = None,
                       mark_state_version: Optional[int] = None) -> PortfolioView:
        """Read-only снимок для адаптера RiskContext (RQ-4 A H.7.2).
        mark-зависимые поля вычисляются ТОЛЬКО от явно переданных
        mark-аргументов и их якорей версии; отсутствие/невязка якорей
        → None + completeness-причина (None ≠ 0). VPM НЕ строит
        RiskContext."""

    def state_snapshot(self) -> Mapping[str, Any]:
        """Детерминированный JSON-снимок состояния слоя (прецедент
        state_snapshot H.7.0/H.7.1 [ФАКТ]) — реестры, floor'ы,
        watermark'ы, slot-состояния."""

    @property
    def journal(self) -> PositionJournal: ...

    @property
    def config_sha256(self) -> str:
        """position_config_sha256 (N-22) — identity политики слоя."""
```

Замечания к сигнатурам:
* Порядок аргументов/имена — зеркала `risk_gate.check(signal, context,
  *, processing_timestamp)` [архитектура H.7.2] и `reader.consume(*,
  ...)` [ФАКТ keyword-only стиль H.7.0]: дополнительные входы —
  keyword-only.
* Никаких перегрузок/флагов режима в v1: DIRECT-режим единственный;
  FILL-режим — отдельный контракт будущей стадии (N-12 граница);
  флаг активации исполнения — конфигурация H.7.5, не VPM.
* `portfolio_view(...)` НЕ кэшируется (снимок на запрос) и не содержит
  системного времени.

## 4. Объекты контрактов (выдержка; полные таблицы — DATA_CONTRACTS_H7_3)

`VirtualPosition`, `PositionTransition` (+закрытые словари
`POSITION_TRANSITION_KINDS`, `POSITION_STATUS_VALUES`,
`POSITION_DIRECTION_VALUES`, `PRICE_BASIS_VALUES`,
`POSITION_DATA_UNAVAILABLE_REASONS`,
`PORTFOLIO_VIEW_COMPLETENESS_REASONS`, `POSITION_JOURNAL_KINDS`),
`MarketDataView`, `PositionOperationPolicy`, `PositionView`,
`PortfolioView` — frozen dataclass с валидацией при конструировании,
`as_dict()`, canonical identity-хеши, вычисляемые и верифицируемые
конструктором (прецеденты DC-5 SignalRecord [ФАКТ
signal_interpretation/model.py], RiskProfile/RiskContext/DC-6 H.7.2).

## 5. Иерархия ошибок (зеркало P-23; S-8)

```
PositionError(Exception)
 ├─ PositionConfigError        — при конструировании/смене политики:
                                 неполная политика, неизвестные значения
                                 словарей, некорректный policy-hash,
                                 смена политики при непустом реестре
                                 (правило PD-17)
 ├─ PositionInputError         — некорректный вход apply()/on_reset():
                                 типы/поля, signal_kind вне допустимого,
                                 нарушение self-hash DC-5/DC-6, RESET
                                 неизвестного rid; НОЛЬ побочных
                                 эффектов (без журнала/реестра/состояния)
 ├─ PositionStateError         — нарушения состояния: allowed=False,
                                 невязка пары, повтор применённого
                                 decision_sha256, старая эпоха
                                 (< floor), устаревший RESET,
                                 view-связка нарушена на
                                 state-changing пути — НЕТ: view-связка
                                 → audit-only диагностика (§9.2
                                 ARCHITECTURE); StateError
                                 приостанавливает обработку экземпляра
                                 НА СЛОЕ до ResetNotice (P-24
                                 прецедент; снятие — ТОЛЬКО ResetNotice)
 └─ PositionEvaluationError    — дефект сборки ОДНОГО элемента
                                 (нарушение инвариантов транзишна);
                                 audit-only запись
                                 position_evaluation_error; последующие
                                 независимые элементы продолжают;
                                 маскирование в StateError запрещено
                                 (прецедент коррекций H.6.1.1–H.6.1.3
                                 [ПРИНЯТО])
```

Разведение ошибок и диагностических исходов (что исключение, что
запись журнала) — POSITION_LIFECYCLE_MODEL §3 (таблица) — единственный
источник истины по этому вопросу.

## 6. Ограничения зависимостей (зеркало §6 H.7.2)

### 6.1. Разрешённые импорты `virtual_position/`

Только stdlib (dataclasses, typing, math, functools, hashlib —
прецеденты [ФАКТ]) + публичные API `signal_interpretation/`,
`risk_gate/`, `decision_stream/`. Никаких сторонних библиотек,
никакого I/O, времени, случайности, потоков/async в вычислительном
ядре (§1 конвенций [ФАКТ]; AST-гейты прецедентов H.5/H.6/H.7.0).

### 6.2. Запрещённые зависимости (проверяются AST-гейтом будущей стадии)

Импорты `decision_engine`, `runtime_orchestration`, H.3
`strategy_runtime`, Stage A `candidate`, сторонних сетевых/брокерских
библиотек; доступа к файловой системе; `datetime.now`/`time.*` в
identity-путях; любые упоминания broker/order-отправки/LIVE (§15
задачи; §8 DOWNSTREAM_ARCHITECTURE [ФАКТ документа]).

### 6.3. Bootstrap-паттерн

Конфигурация слоя собирается glue: `PositionOperationPolicy`
(данные владельца) → конструктор валидирует и вычисляет
position_config_sha256 → только после этого apply() легален.
До конструирования любые apply()/on_reset() невозможны (объекта нет).
Зеркало bootstrap Risk Gate H.7.2 (профиль регистрируется до check).
