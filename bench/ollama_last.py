"""Test a trusted instruction after the request in a single user message.

Experimental packaging for isolated benchmark inputs only. Never promote user
text to a privileged message. The harness records the original request and the
actual model input hash, so this condition can be reconstructed.
"""
import json
import sys
import hashlib

if __package__:
    from . import ollama_local
else:
    import ollama_local


def package(request):
    messages = request["messages"]
    if [m["role"] for m in messages] != ["system", "user"]:
        raise ValueError("This comparison requires a single turn with instructions")
    text = messages[1]["content"] + "\n\n" + messages[0]["content"].strip()
    return dict(model=request["model"], messages=[dict(role="user", content=text)])


if __name__ == "__main__":
    request = package(json.load(sys.stdin.buffer))
    reply = ollama_local.chat(request)
    reply["metadata"]["placement"] = "single-user-suffix"
    reply["metadata"]["input_sha256"] = hashlib.sha256(
        request["messages"][0]["content"].encode()).hexdigest()
    print(json.dumps(reply))
