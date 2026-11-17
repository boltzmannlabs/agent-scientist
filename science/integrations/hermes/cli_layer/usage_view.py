"""Render the account snapshot from the gateway which owns the conversation."""


def print_account(cli):
    store=getattr(cli,'_session_db',None)
    session=getattr(cli,'session_id',None)
    if store is None or not session:return False
    try:
        response=store.call('plugin.boltzmann.account.get',session_id=session)
    except (OSError,RuntimeError,ValueError) as error:
        cli._console_print('Boltzmann account snapshot is unavailable: '+str(error))
        return False
    details=response.get('details') or []
    if not response.get('authorized') or not details:return False
    from rich.text import Text
    body=Text('📈 Boltzmann account\nProvider: boltzmann_models\n')
    for line in details:
        body.append(str(line)+'\n',style='bold' if str(line).startswith(('Email:','Available credits:','Frozen credits:')) else '')
    cli._console_print(body)
    return True
