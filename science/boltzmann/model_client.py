"""Guarded OpenAI SDK clients for a gateway which currently supports JSON only."""

from types import SimpleNamespace

from .model_gateway import catalog_models, endpoint, owner_home, owner_scope, reasoning_efforts
from .model_response import remember_response, split_usage_suffix


def _single_system_prefix(messages):
    """Normalize the wire copy; retain the original history and cached instructions."""
    messages=list(messages)
    count=0
    for message in messages:
        if message.get('role')!='system':break
        count+=1
    if count<2:return messages
    contents=[row.get('content') or '' for row in messages[:count]]
    if all(isinstance(value,str) for value in contents):
        combined='\n\n'.join(contents)
    else:
        combined=[]
        for index,value in enumerate(contents):
            if index:combined.append({'type':'text','text':'\n\n'})
            combined.extend([{'type':'text','text':value}] if isinstance(value,str) else value)
    return [{**messages[0],'content':combined},*messages[count:]]

def _request(home, base_url, kwargs):
    from .auth import require_authorized
    from science_layer.shared_provider_lifecycle import enforce_runtime_access

    with owner_scope(home):
        enforce_runtime_access('boltzmann_models')
        if str(base_url).rstrip("/") != endpoint():
            raise PermissionError(
                "Boltzmann model endpoint changed. Re-select the provider before sending messages."
            )
        key = require_authorized()
        models = catalog_models()
    kwargs = dict(kwargs)
    if 'messages' in kwargs:kwargs['messages']=_single_system_prefix(kwargs['messages'])
    model = kwargs.get("model")
    if not isinstance(model, str) or model not in (models or []):
        raise ValueError("Boltzmann model is unavailable in this account's gateway catalog. Refresh Models and check connectivity.")
    extra = dict(kwargs.get("extra_body") or {})
    if "model" in extra and extra["model"] != model:
        raise ValueError("extra_body cannot override the reviewed Boltzmann model.")
    extra.pop("model", None)
    streaming = bool(kwargs.pop("stream", False))
    kwargs.pop("stream_options", None)
    extra.pop("stream", None)
    extra.pop("stream_options", None)
    effort=kwargs.pop('reasoning_effort',extra.pop('reasoning_effort',None))
    reasoning=kwargs.pop('reasoning',extra.pop('reasoning',None))
    if effort is None and isinstance(reasoning,dict) and reasoning.get('enabled') is not False:
        effort=reasoning.get('effort')
    supported=reasoning_efforts(model)
    if supported and effort is not None:
        from agent.reasoning_effort import clamp_effort
        effort=clamp_effort(str(effort).lower(),supported)
        if effort not in supported:raise ValueError('Unknown Boltzmann reasoning effort; choose low, medium or high.')
        kwargs['reasoning_effort']=effort
    if model == "codex":
        kwargs.pop("max_tokens", None)
        extra.pop("max_tokens", None)
    kwargs["extra_body"] = extra
    kwargs["stream"] = False
    headers = {
        name: value
        for name, value in (kwargs.get("extra_headers") or {}).items()
        if name.lower() != "authorization"
    }
    kwargs["extra_headers"] = {**headers, "Authorization": "Bearer " + key}
    return kwargs, streaming


def _forget_refused_key(home, kwargs, error):
    """The gateway refusing a key is newer evidence than its trusted verification check."""
    if getattr(error, "status_code", None) in {401, 403}:
        from .auth import forget_verified

        with owner_scope(home):
            forget_verified(kwargs["extra_headers"]["Authorization"].removeprefix("Bearer "))


def _chunks(response):
    from agent.acp_openai_bridge import completion_to_stream_chunks

    chunks = completion_to_stream_chunks(response)
    for chunk in chunks:
        chunk.id, chunk.created = response.id, response.created
        chunk.object = "chat.completion.chunk"
    return chunks


def _remove_echoed_usage(response):
    """Only structured gateway metadata supplies the displayed usage footer."""
    if not any(isinstance(getattr(response, key, None), dict) for key in ("billing", "account")):
        return
    for choice in response.choices:
        message = choice.message
        if not isinstance(message.content, str):
            continue
        body, footer = split_usage_suffix(message.content.rstrip())
        while footer:
            message.content = body
            body, footer = split_usage_suffix(body.rstrip())


class BoltzmannClient:
    completion_response_mode='complete'

    def __init__(self, **kwargs):
        from openai import OpenAI
        from httpx import Timeout

        self._home = owner_home()
        self._kwargs = {**kwargs, "max_retries": 0}
        self._kwargs.setdefault('timeout',Timeout(None,connect=30,write=1800,pool=30))
        self._kwargs.setdefault("api_key", "boltzmann-login-required")
        with owner_scope(self._home):
            self._kwargs.setdefault("base_url", endpoint())
        from .model_endpoints import canonical_endpoint
        self._kwargs['base_url'] = canonical_endpoint(self._kwargs['base_url'])
        self._sdk = OpenAI(**self._kwargs)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def __getattr__(self, name):
        return getattr(self._sdk, name)

    def _create(self, **kwargs):
        kwargs, stream = _request(self._home, self._sdk.base_url, kwargs)
        try:
            response = self._sdk.chat.completions.create(**kwargs)
        except Exception as error:
            _forget_refused_key(self._home, kwargs, error)
            raise
        _remove_echoed_usage(response)
        remember_response(
            self._home,
            self._sdk.base_url,
            kwargs["extra_headers"]["Authorization"].removeprefix("Bearer "),
            kwargs["model"],
            response,
        )
        return _chunks(response) if stream else response

    def with_options(self, **kwargs):
        with owner_scope(self._home):
            return type(self)(**{**self._kwargs, **kwargs})

    def to_async_client(self):
        kwargs = dict(self._kwargs)
        kwargs.pop(
            "http_client", None
        )  # A synchronous HTTP transport cannot be borrowed by AsyncOpenAI.
        return AsyncBoltzmannClient(owner=self._home, **kwargs)


class AsyncChunks:
    def __init__(self, chunks):
        self.chunks = chunks

    async def __aiter__(self):
        for chunk in self.chunks:
            yield chunk

    async def aclose(self):
        pass


class AsyncBoltzmannClient:
    completion_response_mode='complete'

    def __init__(self, *, owner=None, **kwargs):
        from openai import AsyncOpenAI
        from httpx import Timeout

        self._home = owner or owner_home()
        self._kwargs = {**kwargs, "max_retries": 0}
        self._kwargs.setdefault('timeout',Timeout(None,connect=30,write=1800,pool=30))
        from .model_endpoints import canonical_endpoint
        self._kwargs.setdefault('api_key','boltzmann-login-required')
        with owner_scope(self._home):
            self._kwargs.setdefault('base_url', endpoint())
        self._kwargs['base_url'] = canonical_endpoint(self._kwargs['base_url'])
        self._sdk = AsyncOpenAI(**self._kwargs)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def __getattr__(self, name):
        return getattr(self._sdk, name)

    def with_options(self, **kwargs):
        with owner_scope(self._home):
            return type(self)(owner=self._home, **{**self._kwargs, **kwargs})

    async def _create(self, **kwargs):
        import asyncio

        kwargs, stream = await asyncio.to_thread(
            _request, self._home, self._sdk.base_url, kwargs
        )
        try:
            response = await self._sdk.chat.completions.create(**kwargs)
        except Exception as error:
            _forget_refused_key(self._home, kwargs, error)
            raise
        _remove_echoed_usage(response)
        remember_response(
            self._home,
            self._sdk.base_url,
            kwargs["extra_headers"]["Authorization"].removeprefix("Bearer "),
            kwargs["model"],
            response,
        )
        return AsyncChunks(_chunks(response)) if stream else response
