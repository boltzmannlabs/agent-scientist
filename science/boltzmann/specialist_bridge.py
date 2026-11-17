"""Optional SCI specialist policy, independent of the host's agent package."""
from contextvars import ContextVar
_policy=ContextVar('sci_scientific_specialist',default=None)
def current_policy():
    return _policy.get()
