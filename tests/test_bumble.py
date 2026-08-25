import json

import bumble.registry as registry
import bumble.permissions as permissions
from bumble import agent, config


def test_all_capabilities_import_and_register():
    registry.load_all()
    names = set(registry.REGISTRY)
    # one representative per §27 branch must be present
    for expected in ("terminal.execute", "filesystem.search", "network.ping",
                     "device.info", "android.battery", "security.web"):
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
    agent.llm.complete = _mock_llm([
        {"role": "assistant", "content": None, "tool_calls": [
            {"id": "c1", "type": "function",
             "function": {"name": "filesystem__list", "arguments": json.dumps({"path": "."})}}]},
        {"role": "assistant", "content": "That's your folder."},
    ])
    a = agent.Agent(config.load(), mode=agent.EXPERT, auto_yes=True)
    a.turn("list the current directory")
    tool_msgs = [m for m in a.messages if m.get("role") == "tool"]
    assert tool_msgs and "bumble" in tool_msgs[0]["content"]


def test_agent_refuses_declined_confirm():
    registry.load_all()
    original = permissions.prompt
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
        permissions.prompt = original


if __name__ == "__main__":
    test_all_capabilities_import_and_register()
    test_tool_schemas_are_wellformed()
    test_fn_name_roundtrip()
    test_agent_runs_safe_capability()
    test_agent_refuses_declined_confirm()
    permissions.demo()
    print("test_bumble OK")
