"""Shared service selections, retained until the complete profile review is saved."""
from copy import deepcopy
from plugins.boltzmann import services
from plugins.boltzmann.host import get_home,profile_scope
from plugins.boltzmann.research_provider_defaults import is_managed
from tools.mcp_tool_common import mcp_server_enabled
from .mcp_wizard import configure_mcp


def _plugin(ui,row,*,existing=None):
    name=row['name']
    if existing is not None:
        ui.show(name+': retain the destination profile’s installed plugin and private settings. This does not probe service authentication or copy another profile’s credentials.')
        action=ui.choose('Keep this destination plugin configuration and its existing permissions?',
            ['Keep destination configuration','Remove service','Cancel'])
        if action=='Remove service':return None
        return {'kind':'plugin','name':name,'config':deepcopy(existing),'secrets':{},'verified':True,
            'verification':'Destination configuration retained; authentication not probed','toolsets':row.get('toolsets',[])}
    from plugins.boltzmann.profile_plugins import new_selection
    try:selected=new_selection(row)
    except ValueError as error:
        ui.show(name+': '+str(error))
        ui.choose('This plugin needs native setup before it can be selected.', ['Remove service','Cancel'])
        return None
    ui.show(name+': '+row['description']+'\nCapabilities: '+', '.join(row.get('capabilities',[]))+'. Plugin code has host access. Installed code is reused; changing/removing that installation affects this profile. Credentials are not copied.')
    ui.choose('Approve this complete plugin scope?', ['Approve plugin scope','Cancel'])
    return selected


def selections(ui, current=None, *, target_home=None, draft_services=None):
    current=current or {};options=services.catalog()
    if target_home is not None:
        with profile_scope(target_home):options.update(services.catalog())
    ui.reviewed_services=list(options)
    chosen=[]
    selected_mcp={name for name,row in current.get('mcp_servers',{}).items() if mcp_server_enabled(row)}
    selected_plugins=set(current.get('plugins',{}).get('enabled',[]))-set(current.get('plugins',{}).get('disabled',[]))
    from plugins.boltzmann.profile_boltzmann import selected as boltzmann_selected
    if boltzmann_selected(current):
        selected_plugins.add('boltzmann')
    else:
        selected_plugins.discard('boltzmann')
    saved_plugins = selected_plugins
    reviewed_draft = {(row['kind'], row['name']): row for row in draft_services or ()}
    if draft_services is not None:
        selected_mcp = {name for kind, name in reviewed_draft if kind == 'mcp'}
        selected_plugins = {name for kind, name in reviewed_draft if kind == 'plugin'}
    for kind,title,preset in [('mcp','MCP connections',selected_mcp),('plugin','Plugins (plugin-wide access)',selected_plugins)]:
        subset={key:row for key,row in options.items() if row['kind']==kind}
        defaults=[key for key,row in subset.items() if row['name'] in preset]
        for key in ui.many(title,subset,defaults):
            row=subset[key];name=row['name']
            if name=='boltzmann':
                chosen.append({'kind':'plugin','name':name,'config':row['config'],'verified':True});continue
            reviewed = reviewed_draft.get((kind, name))
            if reviewed is not None:
                if kind == 'plugin' or ui.choose(
                    f'{name}: use the configuration already reviewed in this draft?',
                    ['Keep reviewed configuration', 'Reconnect and edit tools', 'Cancel'],
                ) == 'Keep reviewed configuration':
                    chosen.append(reviewed)
                    continue
            owner=target_home if target_home and (name in current.get('mcp_servers',{}) or name in current.get('plugins',{}).get('enabled',[])) else get_home()
            if target_home and kind=='mcp' and name=='openalex' and is_managed(name,row['config']):
                owner=target_home
            if kind=='mcp':service=configure_mcp(ui,row,owner,current.get('mcp_servers',{}).get(name),reviewed=reviewed)
            else:
                existing=current.get('plugins',{}).get('entries',{}).get(name,{}) if target_home and name in saved_plugins else None
                service=_plugin(ui,row,existing=existing)
            if service is not None:chosen.append(service)
    return chosen
