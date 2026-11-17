"""Preserve SCI's agent-assisted service requests on the native turn queue."""


def queue_request(cli,request,kind):
    prefix='add this '+kind+': '
    if not request.strip():
        cli._console_print('Describe the '+kind+' or provide its setup link. Do not paste credentials into chat.')
        app=getattr(cli,'_app',None)
        if app is not None and not app.current_buffer.text:cli._prefill_input_buffer(prefix)
        return
    text=request.strip()
    cli._pending_agent_seed=prefix+text if text.startswith(('https://','http://')) else text
