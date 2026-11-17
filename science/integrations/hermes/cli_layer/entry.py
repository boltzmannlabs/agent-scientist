"""Entry for the independent wrapper CLI; never replaces installed sci commands."""
import sys
from functools import partial
from .cli import ScientistCLI
from . import views


def main():
    import argparse
    from hermes_cli.cli_factory import cli_factory
    from hermes_cli.main import main as native_main
    parser=argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    parser.add_argument('--sci-view',choices=['main','side'],default='main')
    parser.add_argument('--sci-seed',default='')
    args,remaining=parser.parse_known_args()
    if args.sci_seed:remaining.extend(['-q',args.sci_seed])
    if remaining and remaining[0].startswith('-') and any(flag in remaining for flag in ('-q','--query')):
        remaining=['chat',*[flag for flag in remaining if flag!='--cli']]
    if remaining in (['setup'],['setup','--quick']):
        from .setup import main as setup
        return setup()
    sys.argv=[sys.argv[0],*remaining]
    with cli_factory(partial(ScientistCLI,view=args.sci_view,seed=args.sci_seed),allow_unconfigured=True):
        native_main()
if __name__=='__main__':raise SystemExit(main())
