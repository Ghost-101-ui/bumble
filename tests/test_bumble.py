import json

import bumble.registry as registry
import bumble.permissions as permissions
from bumble import agent, config, llm
from bumble.capabilities import web


def test_all_capabilities_import_and_register():
    registry.load_all()
    names = set(registry.REGISTRY)
    # one representative per §27 branch must be present
    for expected in ("terminal.execute", "filesystem.search", "network.ping",
                     "device.info", "android.battery", "security.web",
                     "web.search", "web.fetch", "remote.exec", "hardware.usb",
                     "packages.install", "security.traceroute"):
        assert expected in names, f"missing capability {expected}"


def test_tool_schemas_are_wellformed():
    registry.load_all()
    for tool in registry.tool_schemas(only_available=False):
        fn = tool["function"]
        assert "." not in fn["name"], "tool name must not contain '.'"
        assert fn["parameters"]["type"] == "object"
        # every required field is declared in properties
        props = fn["parameters"]["properties"]
        for req in fn["parameters"]["required"]:
            assert req in props


def test_fn_name_roundtrip():
    registry.load_all()
    for name in registry.REGISTRY:
        assert registry._cap_name(registry._fn_name(name)) == name


def _mock_llm(scripted):
    it = iter(scripted)
    return lambda cfg, msgs, tools=None: next(it)


def test_agent_runs_safe_capability():
    registry.load_all()
    orig = llm.complete
    agent.llm.complete = _mock_llm([
        {"role": "assistant", "content": None, "tool_calls": [
            {"id": "c1", "type": "function",
             "function": {"name": "filesystem__list", "arguments": json.dumps({"path": "."})}}]},
        {"role": "assistant", "content": "That's your folder."},
    ])
    try:
        a = agent.Agent(config.load(), mode=agent.EXPERT, auto_yes=True)
        a.turn("list the current directory")
        tool_msgs = [m for m in a.messages if m.get("role") == "tool"]
        assert tool_msgs and "bumble" in tool_msgs[0]["content"]
    finally:
        agent.llm.complete = orig


def test_agent_refuses_declined_confirm():
    registry.load_all()
    orig_complete, orig_prompt = llm.complete, permissions.prompt
    permissions.prompt = lambda action, reason, ask=None: False   # user cancels
    try:
        agent.llm.complete = _mock_llm([
            {"role": "assistant", "content": None, "tool_calls": [
                {"id": "c2", "type": "function",
                 "function": {"name": "terminal__execute", "arguments": json.dumps({"command": "rm notes.txt"})}}]},
            {"role": "assistant", "content": "Didn't delete anything."},
        ])
        b = agent.Agent(config.load(), mode=agent.NORMAL, auto_yes=False)
        b.turn("delete notes.txt")
        tm = [m for m in b.messages if m.get("role") == "tool"][0]["content"]
        assert "declined" in tm
    finally:
        agent.llm.complete, permissions.prompt = orig_complete, orig_prompt


def test_ddg_parser_extracts_and_decodes():
    html = (
        '<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2F'
        'example.com%2Fpage&amp;rut=x">Example Title</a>'
        '<a class="result__snippet">A snippet about example.</a>'
    )
    results = web._parse_ddg(html)
    assert results[0]["title"] == "Example Title"
    assert results[0]["url"] == "https://example.com/page"     # uddg decoded
    assert results[0]["snippet"] == "A snippet about example."


def test_readable_strips_tags_and_scripts():
    text = web._readable("<p>Hello <b>world</b></p><script>evil()</script>")
    assert "world" in text
    assert "evil" not in text          # script contents dropped


def test_instant_answer_fallback_parses():
    data = {"Heading": "Python", "AbstractText": "A programming language.",
            "AbstractURL": "https://python.org",
            "RelatedTopics": [{"FirstURL": "https://x.org", "Text": "Xyz - a thing"},
                              {"Name": "cat", "Topics": [
                                  {"FirstURL": "https://y.org", "Text": "Nested topic"}]}]}
    out = web._parse_instant(data)
    assert out[0]["snippet"] == "A programming language."          # abstract first
    assert any(r["url"] == "https://y.org" for r in out)           # nested topic flattened


def test_llm_retries_transient_then_succeeds():
    cfg = {"api_key": "x", "model": "m", "temperature": 0, "base_url": "http://x"}
    calls = {"n": 0}

    def fake_post(_cfg, _data):
        calls["n"] += 1
        if calls["n"] == 1:            # first hit: Nvidia-style overload in a 200 body
            return {"error": {"message": "Upstream error from Nvidia: "
                              "Service temporarily overloaded", "code": 502}}
        return {"choices": [{"message": {"role": "assistant", "content": "hi"}}]}

    orig_post, orig_sleep = llm._post, llm.time.sleep
    llm._post, llm.time.sleep = fake_post, lambda _s: None
    try:
        msg = llm.complete(cfg, [])
        assert msg["content"] == "hi"
        assert calls["n"] == 2                       # retried exactly once
        # a non-transient error surfaces cleanly, no retry
        llm._post = lambda _c, _d: {"error": {"message": "bad key", "code": 401}}
        try:
            llm.complete(cfg, [])
            assert False, "should have raised"
        except llm.LLMError as e:
            assert "401" in str(e) and "bad key" in str(e)
    finally:
        llm._post, llm.time.sleep = orig_post, orig_sleep


if __name__ == "__main__":
    test_all_capabilities_import_and_register()
    test_tool_schemas_are_wellformed()
    test_fn_name_roundtrip()
    test_agent_runs_safe_capability()
    test_agent_refuses_declined_confirm()
    test_ddg_parser_extracts_and_decodes()
    test_readable_strips_tags_and_scripts()
    test_instant_answer_fallback_parses()
    test_llm_retries_transient_then_succeeds()
    permissions.demo()
    print("test_bumble OK")
