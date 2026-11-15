from yikes import ai


def test_pulls_text_out_of_sse():
    lines = [
        "",
        ": ping",
        'data: {"choices": [{"delta": {"content": "hel"}}]}',
        'data: {"choices": [{"delta": {"content": "lo"}}]}',
        "data: [DONE]",
        'data: {"choices": [{"delta": {"content": "ignored"}}]}',
    ]
    assert "".join(ai._iter_tokens(lines)) == "hello"


def test_ask_streams_and_returns_the_whole_thing():
    def handler(request):
        body = (
            'data: {"choices": [{"delta": {"content": "its "}}]}\n\n'
            'data: {"choices": [{"delta": {"content": "a dict"}}]}\n\n'
            "data: [DONE]\n\n"
        )
        return ai.httpx.Response(200, content=body.encode())

    config = ai.Config(api_key="nope", model="some/free-model")
    seen = []

    answer = ai.ask(
        config,
        [{"role": "user", "content": "hi"}],
        on_token=seen.append,
        transport=ai.httpx.MockTransport(handler),
    )

    assert answer == "its a dict"
    assert "".join(seen) == "its a dict"


def test_401_is_explained():
    error = ai._http_error(401, "")
    assert "401" in str(error)
    assert "key" in str(error)


def test_rate_limit_is_retryable():
    error = ai._http_error(429, "")
    assert error.retryable
    assert "rate limited" in str(error)
