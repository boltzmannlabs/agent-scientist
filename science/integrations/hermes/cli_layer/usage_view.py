"""Render the account snapshot from the gateway which owns the conversation."""


class UsagePresentationMixin:
    def _usage_print(self, text=''):
        from rich.text import Text
        self._console_print(Text.from_ansi(str(text)))

    def _show_usage(self):
        app=getattr(self,'_app',None)
        if app is not None and app.is_running:
            from prompt_toolkit.application.current import set_app
            # Slash commands run on a worker. Bind only its output context so
            # every row uses this viewer's ordered paint queue and color depth.
            with set_app(app):return super()._show_usage()
        return super()._show_usage()


def print_account(cli):
    store=getattr(cli,'_session_db',None)
    session=getattr(cli,'session_id',None)
    if store is None or not session:return False
    try:
        response=store.call('plugin.boltzmann.account.get',session_id=session)
    except (OSError,RuntimeError,ValueError) as error:
        cli._console_print('Boltzmann account snapshot is unavailable: '+str(error))
        return False
    if not response.get('authorized'):return False
    lines=response.get('lines')
    if lines is None:
        # A viewer can reconnect to an owner loaded before the formatted projection.
        # Existing gateway-response details identify the cached source honestly.
        details=response.get('details') or []
        title='Boltzmann account'
        if any(str(line).startswith('Latest gateway response:') for line in details):
            title+=' · gateway response'
        lines=[f'📈 {title}','Provider: boltzmann_models',*details] if details else []
    if not lines:return False
    from rich.text import Text
    from cli import _accent_hex
    body=Text('\n')
    for line in lines:
        line=str(line)
        emphasis=f'bold {_accent_hex()}' if line.startswith(('Email:','Available credits:','Frozen credits:')) else ''
        body.append('  '+line+'\n',style=emphasis)
    cli._console_print(body)
    return True
