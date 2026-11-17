"""Boltzmann provider implemented against upstream's public provider methods."""
from providers import register_provider
from providers.base import ProviderProfile

class BoltzmannModels(ProviderProfile):
    credential_scope="profile"

    def missing_credentials_hint(self):
        return "Sign in with Boltzmann login in this profile, or choose another provider."

    def listed(self):
        return True

    def resolve_api_key_secret(self):
        from plugins.boltzmann.model_gateway import credentials
        runtime=credentials(strict=False)
        return runtime['api_key'],runtime['source']

    def runtime_base_url(self,**kwargs):
        from plugins.boltzmann.model_gateway import endpoint
        return endpoint()

    def create_client(self,**kwargs):
        from plugins.boltzmann.model_client import BoltzmannClient
        return BoltzmannClient(**kwargs)

    def get_model_context_length(self,model):
        from plugins.boltzmann.model_context import model_limits
        result=model_limits(model)
        return result.context if result else None

    def get_max_tokens(self,model):
        from plugins.boltzmann.model_context import model_limits
        result=model_limits(model)
        return result.output if result else None

    def supported_reasoning_efforts(self,model=None):
        return ()

    def fetch_account_usage(self,**kwargs):
        from plugins.boltzmann.model_gateway import account_usage
        return account_usage()


def setup(config,current_model,args):
    from plugins.boltzmann.model_gateway import setup_model
    return setup_model(current_model)


def classify(error,**context):
    status=context.get('status_code')
    if isinstance(error,PermissionError) or status in {401,403,402}:
        return {'reason':'billing' if status==402 else 'auth_permanent','retryable':False,
                'should_rotate_credential':False,'should_fallback':False}
    return None

register_provider(BoltzmannModels(name='boltzmann_models',aliases=('boltzmann-models',),
    display_name='Boltzmann models',description='Qwen, DiscoveryRSI, GLM and Codex; requires Boltzmann login',
    signup_url='https://app.boltzmann.co/home',base_url='http://100.87.197.84:8010/v1',
    auth_type='api_key',env_vars=('BOLTZMANN_API_KEY',),supports_streaming=False,
    supports_health_check=False,supports_model_listing=False,
    fallback_models=('qwen','discoveryrsi','glm','codex'),
    model_setup_flow=setup,setup_reasoning_efforts=lambda model:(),classify_api_error=classify))
