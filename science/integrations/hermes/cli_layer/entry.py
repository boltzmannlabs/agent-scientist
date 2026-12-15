"""Entry for the independent wrapper CLI; never replaces installed sci commands."""
import sys
from functools import partial


def main():
    import argparse
    from .terminal_startup import quiet_terminal_input
    parser=argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    parser.add_argument('--sci-view',choices=['main','side'],default='main')
    parser.add_argument('--sci-seed',default='')
    parser.add_argument('--sci-transition-id')
    parser.add_argument('--sci-background-worker',action='store_true')
    parser.add_argument('--sci-no-daemon',action='store_true')
    parser.add_argument('--sci-move-worker')
    parser.add_argument('--sci-move-viewer')
    parser.add_argument('--sci-login-result')
    args,remaining=parser.parse_known_args()
    if args.sci_login_result and remaining != ['model']:
        parser.error('--sci-login-result requires the model command')
    if args.sci_seed:remaining.extend(['-q',args.sci_seed])
    if remaining and remaining[0].startswith('-') and any(flag in remaining for flag in ('-q','--query')):
        remaining=['chat',*[flag for flag in remaining if flag!='--cli']]
    if remaining[:1] == ['cheme']:
        from .cheme import main as cheme_main
        return cheme_main(remaining[1:])
    if remaining[:1] == ['reaction-draw']:
        from .reaction_draw import main as reaction_draw_main
        return reaction_draw_main(remaining[1:])
    interactive = not remaining or remaining[0] == 'chat' or remaining[0].startswith('-')
    with quiet_terminal_input(interactive):
        return _main(args, remaining)


def _main(args, remaining):
    from hermes_cli.cli_factory import cli_factory
    from hermes_cli.config import load_config_readonly
    from hermes_cli.skin_engine import init_skin_from_config
    from .theme import activate_product_default
    # Standalone setup/model commands need the same profile skin as chat.
    # Resolve legacy defaults in memory; never rewrite an authored skin/config.
    init_skin_from_config(load_config_readonly())
    activate_product_default()
    from plugins.boltzmann.host import get_home
    from .background_chat_launch import launch_interactive
    result=launch_interactive(args, remaining, get_home())
    if result is not None:
        return result
    # Native CLI import primes terminal detection. Load our authored skin first
    # so startup does not query a host background SCI will immediately replace.
    from .cli import ScientistCLI
    import os
    from pathlib import Path
    env_home = os.environ.get('HERMES_HOME', '')
    has_profile_flag = any(
        arg == '-p' or arg == '--profile' or arg.startswith('--profile=')
        for arg in remaining
    )
    if args.sci_transition_id and env_home and Path(env_home).parent.name != 'profiles' and not has_profile_flag:
        sys.argv = [sys.argv[0], '-p', 'default', *remaining]
    from hermes_cli.main import main as native_main
    from .command_visibility import command_labels
    with command_labels():
        if remaining in (['setup'],['setup','--quick']):
            from .setup import main as setup
            return setup()
        if remaining[:1] == ['dashboard'] and not {
            'register', '--help', '-h', '--status', '--stop'
        }.intersection(remaining[1:]):
            remaining = [*remaining, '--next-port', '--dashboard-title', 'Agent Scientist Dashboard']
        sys.argv=[sys.argv[0],*remaining]
        with cli_factory(partial(ScientistCLI,view=args.sci_view,seed=args.sci_seed,
                                 managed=args.sci_background_worker,
                                 transition_id=args.sci_transition_id),allow_unconfigured=True):
            if args.sci_login_result:
                from .model_login import run_setup_with_result
                return run_setup_with_result(native_main, args.sci_login_result)
            native_main()
if __name__=='__main__':raise SystemExit(main())
