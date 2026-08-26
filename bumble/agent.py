"""Agent / Planner loop (vision §4, §18).

One user turn -> the model plans with tool calls -> each call passes the
permission gate -> results feed back -> the model explains. Three modes shape
how much of the machinery the user sees:

  beginner : plain-language answers, machinery hidden
  normal   : compact "running X…" lines
  expert   : full commands, raw output, exit status, timing
"""
import json
import time

from . import llm, permissions, registry

BEGINNER, NORMAL, EXPERT = "beginner", "normal", "expert"
_MAX_TOOL_OUTPUT = 8000     # chars fed back to the model per tool call

DIM, RESET = "\033[2m", "\033[0m"


def _system_prompt(mode):
    caps = "\n".join(f"- {c.name}: {c.description}"
                     for c in registry.REGISTRY.values() if c.available())
    audience = {
        BEGINNER: "The user is a beginner. Explain results in plain language. "
                  "Do not show raw commands unless asked.",
        NORMAL: "Be concise and practical.",
        EXPERT: "The user is technical. Be terse; assume shell fluency.",
    }[mode]
    return (
        "You are Bumble 🐝, an AI copilot living in the user's Termux/Linux "
        "shell on Android. Accomplish goals by calling the capability tools "
        "below. Prefer a specific capability (network.ping, filesystem.search) "
        "over terminal.execute; use terminal.execute for anything else Termux "
        "can do — it is your universal fallback. Never claim a capability the "
        "tool list does not show. When you need current or unknown facts, use "
        "web.search then web.fetch instead of guessing. After a scan, capture, "
        "or any large/raw output, INTERPRET the key findings for the user — do "
        "not just repeat the raw dump. State-changing actions are confirmed "
        "with the user automatically — just call the tool. Keep security work "
        "to authorized, defensive, and educational use. Be honest about limits: "
        "on a non-rooted device, WiFi monitor mode/injection and Bluetooth "
        "stack access usually need root or specific hardware — say so rather "
        "than pretending.\n\n" + audience + "\n\nCapabilities:\n" + caps
    )


class Agent:
    def __init__(self, cfg, mode=NORMAL, auto_yes=False, dry_run=False):
        self.cfg = cfg
        self.mode = mode
        self.auto_yes = auto_yes
        self.dry_run = dry_run
        self.messages = [{"role": "system", "content": _system_prompt(mode)}]

    def turn(self, user_text):
        """Handle one user request end to end. Prints the final answer."""
        self.messages.append({"role": "user", "content": user_text})
        tools = registry.tool_schemas()
        for _ in range(self.cfg["max_steps"]):
            msg = llm.complete(self.cfg, self.messages, tools=tools)
            self._record_assistant(msg)
            calls = msg.get("tool_calls") or []
            if not calls:
                self._say(msg.get("content") or "(no response)")
                return
            for call in calls:
                self._run_call(call)
        self._say("Stopped: too many steps. Ask me to continue if needed.")

    # -- internals -----------------------------------------------------------

    def _run_call(self, call):
        fn = call["function"]["name"]
        try:
            args = json.loads(call["function"].get("arguments") or "{}")
        except json.JSONDecodeError:
            args = {}
        cap = registry.dispatch(fn)
        if cap is None:
            return self._tool_result(call, f"Unknown capability: {fn}")

        action, level, reason = self._assess(cap, args)
        if self.mode == EXPERT:
            print(f"{DIM}$ {action}{RESET}")
        elif self.mode == NORMAL:
            print(f"{DIM}🐝 {cap.name}…{RESET}")

        if level == permissions.BLOCK:
            return self._tool_result(call, f"Refused (safety): {reason}. Not run.")
        if self.dry_run:
            return self._tool_result(call, f"[dry-run] would run: {action}")
        if level == permissions.CONFIRM and not self.auto_yes:
            if not permissions.prompt(action, reason):
                return self._tool_result(call, "User declined this action.")

        started = time.perf_counter()
        try:
            output = cap.run(**args)
        except Exception as e:              # a capability blowing up is data, not a crash
            output = f"Capability error: {e}"
        elapsed = time.perf_counter() - started
        if self.mode == EXPERT:
            print(f"{output}\n{DIM}→ {elapsed*1000:.0f} ms{RESET}")
        self._tool_result(call, output)

    def _assess(self, cap, args):
        if cap.name == "terminal.execute":
            level, reason = permissions.assess(args.get("command", ""), floor=cap.risk)
            return args.get("command", ""), level, reason
        argstr = ", ".join(f"{k}={v!r}" for k, v in args.items())
        return f"{cap.name}({argstr})", cap.risk, ""

    def _tool_result(self, call, content):
        content = str(content)
        if len(content) > _MAX_TOOL_OUTPUT:
            content = content[:_MAX_TOOL_OUTPUT] + "\n…[truncated]"
        self.messages.append({
            "role": "tool", "tool_call_id": call["id"], "content": content,
        })

    def _record_assistant(self, msg):
        rec = {"role": "assistant", "content": msg.get("content") or ""}
        if msg.get("tool_calls"):
            rec["tool_calls"] = msg["tool_calls"]
        self.messages.append(rec)

    def _say(self, text):
        print(f"\n🐝 {text}\n")
