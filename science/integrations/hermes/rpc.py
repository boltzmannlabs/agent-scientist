"""Authenticated, profile-scoped scientific UI methods; no agent turn is manufactured."""
def register(ctx):
    from plugins.boltzmann.catalog import catalog_rows
    from plugins.boltzmann.auth import available
    from plugins.boltzmann.model_gateway import account_usage
    from plugins.boltzmann.onboarding import connect
    from plugins.boltzmann.services import capability_overview
    def catalog(params,**kwargs):
        return {'authorized':available(),'tools':catalog_rows(query=str(params.get('query','')))}
    def account(params,session_id=None,**kwargs):
        from gateway.session_context import scoped_current_session_id
        from agent.account_usage import render_account_usage_lines
        with scoped_current_session_id(session_id or ''):snapshot=account_usage()
        return {'authorized':available(),'details':list(snapshot.details) if snapshot else [],
                'lines':render_account_usage_lines(snapshot)}
    def sign_in(params,**kwargs):
        key=params.get('api_key')
        if not isinstance(key,str) or not key.strip():raise ValueError('Enter a Boltzmann API key.')
        result,message=connect(token=key)
        return {'message':message,'authorized':result.authenticated}
    def polls(params,session_id=None,**kwargs):
        from plugins.boltzmann.polling_display import snapshot
        return {'rows':snapshot(session_id=session_id or '')}
    ctx.register_rpc('polls.get',polls)
    ctx.register_rpc('catalog.get',catalog)
    ctx.register_rpc('account.get',account)
    ctx.register_rpc('login',sign_in)
    from science_layer.explain_video import review_from_viewer
    ctx.register_rpc('video.review', review_from_viewer)
    from plugins.boltzmann.gateway_activation import workflow_status
    ctx.register_rpc('workflow.get',lambda params,**kwargs:workflow_status())
    ctx.register_rpc('capabilities.get',lambda params,**kwargs:{'text':capability_overview(str(params.get('query','')))})
