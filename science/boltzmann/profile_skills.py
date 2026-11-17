"""Translate science selections to the native skill policy without replacing it."""
from agent.skill_utils import get_disabled_skill_names,parse_config_string_list,parse_frontmatter


def aliases(catalog):
    from tools.skills_tool import _skill_catalog
    native={row['path'].resolve():row for row in _skill_catalog(skip_disabled=True,include_hidden=True)}
    result={}
    for name,path in catalog.items():
        metadata,_=parse_frontmatter((path/'SKILL.md').read_text(encoding='utf-8-sig'))
        row=native.get((path/'SKILL.md').resolve(),{})
        result[name]={name,str(metadata.get('name') or name),row.get('load_name')}-{None}
    return result


def selected(config,catalog):
    science=config.get('science',{})
    if 'skills' in science:return science['skills']
    disabled=get_disabled_skill_names('cli')
    return [name for name,names in aliases(catalog).items() if not names.intersection(disabled)]


def apply(config,names,catalog,disabled):
    skill_config=config.setdefault('skills',{})
    known=aliases(catalog)
    owned=set().union(*known.values()) if known else set()
    previous=set(parse_config_string_list(skill_config.get('disabled')))-owned
    skill_config['disabled']=sorted(previous|set(disabled))
    cli=skill_config.get('platform_disabled',{}).get('cli')
    if cli is not None:
        enabled=set().union(*(known[name] for name in names)) if names else set()
        skill_config['platform_disabled']['cli']=sorted(set(parse_config_string_list(cli))-enabled)
