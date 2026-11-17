"""SCI's compact presentation metadata extends the host account snapshot."""
from dataclasses import dataclass
from agent.account_usage import AccountUsageSnapshot as HermesSnapshot
@dataclass(frozen=True)
class AccountUsageSnapshot(HermesSnapshot):
    after_turn_lines: tuple[str,...] = ()
