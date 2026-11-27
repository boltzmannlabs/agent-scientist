"""Bind the portable formulation package to the current distribution profile."""
import sys
from plugins.boltzmann.host import get_home

def main(argv=None):
    from agri_tool.cli import main as execute
    arguments=list(sys.argv[1:] if argv is None else argv)
    if not any(item=='--workspace' or item.startswith('--workspace=') for item in arguments):
        arguments=['--workspace',str(get_home()/'agriformulations/workspace'),*arguments]
    return execute(arguments)

if __name__=='__main__':raise SystemExit(main())
