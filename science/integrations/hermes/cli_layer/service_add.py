"""Preserve SCI's agent-assisted service requests on the native turn queue."""


_SETUP_GUIDANCE={
    'MCP server':(
        'Preserve the supplied source, endpoint and user constraints. If only an MCP server '
        'name is supplied, find and verify its official documentation and connection details '
        'before asking for a URL. Ask for a URL only if reliable discovery fails or the '
        'service is ambiguous. Use the existing profile-scoped setup, credential handling '
        'and tool-permission review; retain required approvals and ask for missing credentials '
        'securely. Report the actual setup outcome and when saved tools become available. '
        'An inspection-only request does not authorize installation or connection.'
    ),
    'tool':(
        'Preserve the supplied source, paths, arguments and user constraints. For a tool name, '
        'find and verify its official source and setup documentation before asking for a URL. '
        'Ask for a link only if reliable discovery fails or the tool is ambiguous. Check for '
        'an existing installation before installing. Use existing profile-scoped installation '
        'and extension mechanisms, PM for managed dependencies, secure credential handling '
        'and required permission reviews. Report separately whether software is installed '
        'and whether its agent integration is available, including next-conversation activation. '
        'An inspection-only request does not authorize installation or execution.'
    ),
}


def queue_request(cli,request,kind):
    prefix='add this '+kind+': '
    if not request.strip():
        cli._console_print('Describe the '+kind+' or provide its setup link. Do not paste credentials into chat.')
        app=getattr(cli,'_app',None)
        if app is not None and not app.current_buffer.text:cli._prefill_input_buffer(prefix)
        return
    text=request.strip()
    # Bare names must retain the setup intent when the REPL consumes the seed.
    seed=text if text.casefold().startswith(prefix.casefold()) else prefix+text
    if guidance:=_SETUP_GUIDANCE.get(kind):seed+='\n\n'+guidance
    cli._pending_agent_seed=seed
