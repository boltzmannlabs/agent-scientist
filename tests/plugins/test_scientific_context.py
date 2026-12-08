"""Each gateway alias owns its limits; upstream compression follows model switches."""
from plugins.boltzmann import model_context, onboarding, auth
from plugins.boltzmann.authentication import AuthenticationResult


def test_alias_metadata_and_compression_recompute_without_borrowing_limits(science_home,monkeypatch):
    from agent import model_metadata
    from agent.context_compressor import ContextCompressor
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    onboarding.login(token='fixture-key')
    fixture={name:{'context_length':180000+index*10000,'max_completion_tokens':4000+index*500}
             for index,name in enumerate(('qwen','glm','discoveryrsi','codex'))}
    monkeypatch.setattr(model_metadata,'fetch_endpoint_model_metadata',lambda *args,**kw:fixture)
    compressor=ContextCompressor(model='codex',provider='boltzmann_models',quiet_mode=True,max_tokens=8192)
    for model in ('codex','qwen','glm','discoveryrsi','codex'):
        limits=model_context.model_limits(model)
        assert limits.context==fixture[model]['context_length'] and limits.source=='gateway metadata'
        compressor.update_model(model,limits.context,provider='boltzmann_models',max_tokens=limits.output)
        assert compressor.context_length==limits.context
        assert 0<compressor.threshold_tokens<=limits.context-limits.output
        assert compressor.max_tokens==limits.output
    fixture.pop('glm')
    assert model_context.model_limits('glm').source!='gateway metadata'
    (science_home/'.env').unlink()
    monkeypatch.setattr(model_metadata,'fetch_endpoint_model_metadata',lambda *a,**kw:(_ for _ in ()).throw(AssertionError('Locked profile probed gateway')))
    assert model_context.model_limits('qwen') is not None


def test_native_summary_calls_use_each_authorized_gateway_alias(science_home,monkeypatch):
    import httpx,json
    from copy import deepcopy
    from agent.context_compressor import ContextCompressor
    from plugins.boltzmann import model_client
    from plugins.boltzmann.host import update_config
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    monkeypatch.setattr(auth,'validate_api_key',lambda key:True)
    onboarding.login(token='fixture-key')
    seen=[]
    def handle(request):
        body=json.loads(request.content);seen.append(body)
        assert request.headers['Authorization']=='Bearer fixture-key'
        return httpx.Response(200,json={'id':'summary-fixture','object':'chat.completion','created':1,'model':body['model'],
            'choices':[{'index':0,'message':{'role':'assistant','content':'## Task\nRetain the sample identifiers and validate the returned artifacts.\n## Next step\nContinue the approved analysis.'},'finish_reason':'stop'}],
            'usage':{'prompt_tokens':200,'completion_tokens':30,'total_tokens':230}})
    original=model_client.BoltzmannClient.__init__
    def initialize(self,**kwargs):
        kwargs['http_client']=httpx.Client(transport=httpx.MockTransport(handle));original(self,**kwargs)
    monkeypatch.setattr(model_client.BoltzmannClient,'__init__',initialize)
    history=[{'role':'user','content':'Analyze sample A using its original identifiers'},
        {'role':'assistant','content':'The input was validated; results are pending.'}]
    before=deepcopy(history)
    for alias in ('codex','qwen','glm','discoveryrsi'):
        update_config(lambda c:c.update(model={'provider':'boltzmann_models','default':alias},
            auxiliary={'compression':{'provider':'boltzmann_models','model':alias}}))
        compressor=ContextCompressor(model=alias,provider='boltzmann_models',quiet_mode=True)
        summary=compressor._generate_summary(history)
        assert summary and 'sample identifiers' in summary
        assert seen[-1]['model']==alias and seen[-1]['stream'] is False
    assert history==before and len(seen)==4


def test_inkling_uses_its_deployment_window_not_the_model_family_estimate(science_home,monkeypatch):
    from agent import model_metadata
    from plugins.boltzmann.model_gateway import DEFAULT_MODEL
    monkeypatch.setattr(onboarding,'authenticate_api_key',lambda key:AuthenticationResult(True,'verified'))
    onboarding.login(token='fixture-key')
    monkeypatch.setattr(model_metadata,'fetch_endpoint_model_metadata',lambda *args,**kw:{})
    # The gateway lists ids only, so the window comes from the alias's own deployment.
    limits=model_context.model_limits(DEFAULT_MODEL)
    assert DEFAULT_MODEL=='inkling' and limits.context==262144 and limits.source=='deployment limit'
    assert limits.context<model_metadata.DEFAULT_CONTEXT_LENGTHS['inkling']
    assert model_context.context_note('inkling',262144)=='deployment limit'
    # An explicit per-model setting in config.yaml still wins over the deployment value.
    from plugins.boltzmann.host import update_config
    update_config(lambda c:c.setdefault('model_overrides',{}).setdefault('boltzmann_models',{}).update(
        {'inkling':{'context_window':200000}}))
    assert model_context.model_limits('inkling').context==200000
