# F3-A section checkers (layer 3, independent parity comparisons).
#
# Every checker is a PURE function of the evidence view: it reads, it
# never mutates inputs, it never touches the environment. Statuses and
# transitions follow closure §2.2-§2.3; obligation per source follows
# closure §6 (data contract).

from .base import CheckContext, section_failed_precondition
from .event_identity import check_event_identity
from .event_order import check_event_order
from .event_acceptance import check_event_acceptance
from .payload_ohlcv import check_payload_ohlcv
from .progression import check_progression
from .position_context import check_position_context
from .historical_context import check_historical_context
from .restore_restart import check_restore_restart
from .audit_provenance import check_audit_provenance
from .determinism import check_determinism

# Fixed, deterministic execution order (report section order).
SECTION_CHECKERS = (
    ("event_identity", check_event_identity),
    ("event_order", check_event_order),
    ("event_acceptance", check_event_acceptance),
    ("payload_ohlcv", check_payload_ohlcv),
    ("progression", check_progression),
    ("position_context", check_position_context),
    ("historical_context", check_historical_context),
    ("restore_restart", check_restore_restart),
    ("audit_provenance", check_audit_provenance),
    ("determinism", check_determinism),
)

__all__ = ["CheckContext", "SECTION_CHECKERS",
           "section_failed_precondition"]
