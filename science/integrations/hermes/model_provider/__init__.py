"""Boltzmann provider implemented against upstream's public provider methods."""
from providers import register_provider
from providers.base import ProviderProfile

class BoltzmannModels(ProviderProfile):
    credential_scope="profile"
    model_cache_ttl=180

    def fetch_models(self,*,api_key=None,base_url=None,timeout=8.0):
        from plugins.boltzmann.model_gateway import catalog_models,credentials,owner_scope
        with owner_scope():
            current=credentials()
            if base_url and str(base_url).rstrip('/')!=current['base_url']:return []
            if api_key and api_key!=current['api_key']:return []
            return catalog_models(force_refresh=True,timeout=timeout)

    def missing_credentials_hint(self):
        return "Run /boltzmann_login in this profile to authenticate it, or choose another provider."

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
        if result and result.source=='estimate':
            from agent.context_default_record import mark_context_defaulted
            mark_context_defaulted()
        return result.context if result else None

    def get_output_reservation(self,model,max_tokens):
        from plugins.boltzmann.model_context import output_reservation
        return output_reservation(model,max_tokens)

    def get_max_tokens(self,model):
        from plugins.boltzmann.model_context import model_limits
        result=model_limits(model)
        return result.output if result else None

    def supported_reasoning_efforts(self,model=None):
        from plugins.boltzmann.model_gateway import reasoning_efforts
        return reasoning_efforts(model)

    def build_api_kwargs_extras(self,*,reasoning_config=None,model=None,**kwargs):
        from agent.reasoning_effort import clamp_effort,requested_effort
        supported=self.supported_reasoning_efforts(model)
        effort=clamp_effort(requested_effort(reasoning_config),supported) if supported else None
        return {},{'reasoning_effort':effort} if effort else {}

    def fetch_account_usage(self,**kwargs):
        from plugins.boltzmann.model_gateway import account_usage
        return account_usage()


def setup(config,current_model,args):
    from plugins.boltzmann.model_gateway import setup_model
    return setup_model(current_model)

def setup_efforts(model):
    from plugins.boltzmann.model_gateway import reasoning_efforts
    return reasoning_efforts(model)


# The verification pre-check never reaches the model API, so a failed check takes the agent's
# own recovery paths instead of reading as "the gateway answered". Unreachable and slow checks
# stay in its transient set: a turn that has delivered no answer yet parks and retries instead
# of ending. Everything unlisted is a service-side failure.
_VERIFICATION_REASONS={'timeout':'timeout','connection':'timeout','rate_limit':'rate_limit'}


def classify(error,**context):
    from plugins.boltzmann.authentication import VerificationUnavailable
    if isinstance(error,VerificationUnavailable):
        if not error.retryable:
            # Retrying cannot change the answer, and nothing is known to be wrong with the key.
            reason='ssl_cert_verification' if error.failure_kind=='tls' else 'unknown'
        elif error.http_status in {503,529}:reason='overloaded'
        else:reason=_VERIFICATION_REASONS.get(error.failure_kind,'server_error')
        # The key was not judged: no other credential or provider is tried in its place.
        return {'reason': reason, 'retryable': error.retryable,
                'should_rotate_credential':False, 'should_fallback':False}
    status=context.get('status_code')
    if isinstance(error,PermissionError) or status in {401,403,402}:
        return {'reason':'billing' if status==402 else 'auth_permanent','retryable':False,
                'should_rotate_credential':False,'should_fallback':False}
    return None

register_provider(BoltzmannModels(name='boltzmann_models',aliases=('boltzmann-models',),
    display_name='Boltzmann models',description='Boltzmann models — Inkling, Qwen, DiscoveryRSI, GLM and Codex; requires Boltzmann login',
    signup_url='https://app.boltzmann.co/home',base_url='https://sciagent.boltzmann.co.in/v1',
    auth_type='api_key',env_vars=('BOLTZMANN_API_KEY',),supports_streaming=False,
    supports_health_check=False,supports_model_listing=True,
    fallback_models=(),
    model_setup_flow=setup,setup_reasoning_efforts=setup_efforts,classify_api_error=classify))
