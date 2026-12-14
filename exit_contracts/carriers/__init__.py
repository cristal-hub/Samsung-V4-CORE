# exit_contracts/carriers/__init__.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE E — CORRECTION 01.
# Subpackage носителей состояния exit-семейства (FR-1).
#
# НОРМАТИВНАЯ ОСНОВА: спецификация HE-P16 §16.2 row E (FR-1 carrier
# format module; [PROPOSAL] корневой путь exit_contracts/bar_progression.py
# корректирован в подпакет carriers/ для сохранения protected surface-pin
# Stage B — см. примечание в bar_progression.py; прецедент подпакета:
# providers/ row C).
#
# Stage E Correction 01 добавляет к носителю закрытой bar-прогрессии
# (FR-1, формат): ПОЛНУЮ identity-привязку (carrier_identity: runtime
# instance + execution run + instrument + stream epoch), caller
# certification (CertifiedAcceptedEvent — иммутабельное представление
# ПРИНЯТОГО события; контракт доверия между слоями, НЕ криптографическое
# доказательство) и идемпотентную семантику точного повтора (FR-4:
# no-op, не инкремент). Семантика подсчёта — OD-3 (НЕ РЕШЁН, сохраняется
# unresolved); payload-семантика конкретных блоков — Stage G/H (слой 2
# TC-3).
#
# Пакетный __init__ верхнего уровня exit_contracts НЕ изменяется
# (protected Stage B): потребители импортируют
# exit_contracts.carriers.bar_progression напрямую.

from .bar_progression import (
    BAR_PROGRESSION_STATE_SCHEMA_VERSION,
    CALLER_ACCEPTANCE_STATUS_ACCEPTED,
    EVENT_TYPE_BAR_CLOSED,
    BarProgressionAnchor,
    BarProgressionCodec,
    BarProgressionIdentity,
    BarProgressionState,
    CertifiedAcceptedEvent,
)

__all__ = [
    "BAR_PROGRESSION_STATE_SCHEMA_VERSION",
    "CALLER_ACCEPTANCE_STATUS_ACCEPTED",
    "EVENT_TYPE_BAR_CLOSED",
    "BarProgressionAnchor",
    "BarProgressionCodec",
    "BarProgressionIdentity",
    "BarProgressionState",
    "CertifiedAcceptedEvent",
]
