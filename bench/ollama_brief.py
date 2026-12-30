"""Isolated two-call experiment for trusted benchmark requests. No tools."""
import json
from pathlib import Path
import sys

if __package__:
    from . import ollama_local
else:
    import ollama_local


def answer(request):
    messages = request["messages"]
    if [m["role"] for m in messages] != ["system", "user"]:
        raise ValueError("Use one question and the brief instruction")
    brief = ollama_local.chat(request)
    system = (Path(__file__).parent / "frozen" / "current.md").read_text(encoding="utf-8")
    task = (messages[1]["content"] + "\n\nProvisional task brief (check against the original request above):\n"
            + brief["content"] + "\n\nComplete the original request. Return only the finished answer.")
    final = ollama_local.chat(dict(model=request["model"], messages=[
        dict(role="system", content=system), dict(role="user", content=task)]))
    final["metadata"].update(brief=brief["content"], first_call=brief["metadata"],
                             placement="brief-then-current")
    return final


if __name__ == "__main__":
    print(json.dumps(answer(json.load(sys.stdin.buffer))))
