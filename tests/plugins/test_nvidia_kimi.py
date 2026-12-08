"""The bundled NVIDIA provider sends native Kimi vision requests through the existing transport."""

import json

import httpx
from openai import OpenAI

from agent.image_routing import decide_image_input_mode
from agent.transports.chat_completions import ChatCompletionsTransport
from hermes_cli.main_provider_setup import _main_model_reasoning_efforts
from hermes_cli.models import merge_profile_catalog
from providers import get_provider_profile


def test_nvidia_kimi_streams_native_image_input():
    model = "moonshotai/kimi-k3.1-pro"
    provider = get_provider_profile("nvidia")
    assert model in merge_profile_catalog("nvidia", provider, None)
    assert decide_image_input_mode("nvidia", model, {}) == "native"
    assert _main_model_reasoning_efforts(model, "nvidia") == ["low", "high", "max"]
    parts = [
        {"type": "text", "text": "Describe this image."},
        {"type": "image_url", "image_url": {"url": "https://example.test/image.jpg"}},
    ]
    messages = [{"role": "user", "content": parts}]
    kwargs = ChatCompletionsTransport().build_kwargs(
        model,
        messages,
        provider_profile=provider,
        base_url=provider.base_url,
        reasoning_config=provider.default_reasoning_config(model),
        max_tokens_param_fn=lambda n: {"max_tokens": n},
    )

    def respond(request):
        assert str(request.url) == "https://integrate.api.nvidia.com/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer fixture-key"
        body = json.loads(request.content)
        assert body["model"] == model
        assert body["messages"] == messages
        assert body["max_tokens"] == 16_384
        assert body["seed"] == 0
        assert body["reasoning_effort"] == "low"
        assert body["stream"] is True
        chunk = {"id": "fixture", "model": model, "object": "chat.completion.chunk", "created": 1,
                 "choices": [{"index": 0, "delta": {"content": "An image."}, "finish_reason": None}]}
        return httpx.Response(200, headers={"Content-Type": "text/event-stream"},
                              text=f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n")

    http = httpx.Client(transport=httpx.MockTransport(respond))
    with OpenAI(api_key="fixture-key", base_url=provider.base_url, http_client=http) as client:
        with client.chat.completions.create(**kwargs, stream=True) as reply:
            assert [chunk.choices[0].delta.content for chunk in reply] == ["An image."]


def test_nvidia_reasoning_and_seed_are_scoped_to_kimi_k31_pro():
    provider = get_provider_profile("nvidia")
    model = "moonshotai/kimi-k3.1-pro"
    assert provider.build_api_kwargs_extras(
        model=model, reasoning_config={"enabled": True, "effort": "medium"},
    ) == ({}, {"seed": 0, "reasoning_effort": "low"})
    assert provider.build_api_kwargs_extras(
        model=model, reasoning_config={"enabled": False},
    ) == ({}, {"seed": 0})
    assert provider.build_api_kwargs_extras(
        model="moonshotai/kimi-k2.6", reasoning_config={"enabled": True, "effort": "high"},
    ) == ({}, {})
