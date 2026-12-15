"""SCI onboarding composes Boltzmann authorization with native model/setup flows."""
def main():
    try:
        return _run()
    except (EOFError,KeyboardInterrupt):
        print('\nSCI setup cancelled. Any previously completed setup steps remain saved.')
        return 0


def _run():
    from hermes_cli.curses_ui import curses_radiolist
    from plugins.boltzmann.host import managed_command
    from plugins.boltzmann.onboarding import verify_and_save,finish_login
    print('Agent Scientist · Boltzmann Labs\nThis installation uses its own data and environments.')
    choices=['Boltzmann login and models','Configure another model provider','Full Agent Scientist setup','Cancel']
    index=curses_radiolist('Quick setup',choices,cancel_returns=-1)
    if index in {-1,3}:
        print('SCI setup cancelled.')
        return 0
    if index==0:
        result=verify_and_save()
        print(finish_login(result))
        if not result.authenticated:return 1
        from plugins.boltzmann.model_gateway import DEFAULT_MODEL, setup_model
        if not setup_model(DEFAULT_MODEL):
            print('Model selection cancelled; Boltzmann login saved. Previous model settings are unchanged.')
            return 0
        command = managed_command() or 'sci-prototype --cli'
        print(f'Setup saved. Launch {command} to start chatting.')
    elif index==1:
        from hermes_cli.main import cmd_model
        import argparse
        cmd_model(argparse.Namespace())
    else:
        from hermes_cli.setup import run_setup_wizard
        import argparse
        run_setup_wizard(argparse.Namespace())
        from plugins.boltzmann.auth import available
        if available():
            from plugins.boltzmann.onboarding import enable_toolset
            enable_toolset()
    return 0
