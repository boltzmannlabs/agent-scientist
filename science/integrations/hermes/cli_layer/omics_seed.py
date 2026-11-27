"""Only non-secret model choices enter a coordinator starter."""
from copy import deepcopy

def reviewed_model_seed(original,*,source_home):
    model=original.get('model',{})
    if isinstance(model,str):model={'default':model}
    if model.get('api_key') or model.get('api_key_cmd') or model.get('key_cmd'):
        raise ValueError('Save model credentials in the shared model library before creating Omics; inline credentials and commands are not copied.')
    config={'model':{key:deepcopy(value) for key,value in model.items() if key in
        {'provider','default','base_url','api_mode','reasoning_effort','context_length'}}}
    for key in ('_config_version','telemetry'):
        if key in original:config[key]=deepcopy(original[key])
    return config
