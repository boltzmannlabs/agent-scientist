"""Construct children within approved capability scopes; retain Hermes' native lifecycle."""
import inspect,logging,time
from dataclasses import replace
from . import extensions
from .policy import specialist_scope


logger=logging.getLogger(__name__)


def factory(policy, snapshot, max_iterations):
    def build(default,args,kwargs):
        from tools.registry import registry
        bound=inspect.signature(default).bind(*args,**kwargs)
        bound.arguments['max_iterations']=min(bound.arguments['max_iterations'],max_iterations)
        entries=registry.get_all_entries() if policy.execution_home else []
        with extensions.execution_scope(policy),specialist_scope(policy):
            if policy.execution_home:extensions.install_parent_proxies(policy,entries)
            child=default(*bound.args,**bound.kwargs)
        # Answers "why could this specialist not use tool X" from the log alone.
        logger.info('SCI specialist %s: built with tools=%s',policy.name,
                    sorted(getattr(child,'valid_tool_names',None) or []))
        child._sci_specialist_snapshot=snapshot
        child._sci_specialist_policy=policy
        child._delegated_context=lambda:specialist_scope(policy)
        child.run_budget_seconds=max(0.01,policy.deadline-time.monotonic())
        if policy.execution_home:child._delegate_profile_home=policy.execution_home
        return child
    return build
