"""Local-only, non-streaming Qwen 3.5 adapter for the runner's JSON protocol."""
import http.client
import json
import sys

OPTIONS = dict(temperature=0, seed=42, num_ctx=8192, num_predict=1536)
MODELS = {"qwen3.5:4b", "qwen3.5:9b"}


def api(path, body=None):
    connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=180)
    try:
        connection.request("GET" if body is None else "POST", "/api/" + path,
                           None if body is None else json.dumps(body).encode(),
                           {"Content-Type": "application/json"})
        reply = connection.getresponse()
        if reply.status != 200:
            raise RuntimeError(f"Local Ollama {path} failed with HTTP {reply.status}")
        return json.loads(reply.read())
    finally:
        connection.close()


def chat(request, *, think=False):
    name = request["model"]
    if name not in MODELS:
        raise ValueError("Use a supported, installed local Qwen 3.5 model")
    info = next((m for m in api("tags")["models"] if m["name"] == name), None)
    if not info or info.get("remote_host") or info.get("remote_model"):
        raise ValueError("Expected local weights")
    options = dict(OPTIONS, num_predict=4096) if think else OPTIONS
    reply = api("chat", dict(model=name, messages=request["messages"],
                             stream=False, think=think, options=options))
    if (reply.get("model") != name or not reply.get("done")
            or reply.get("done_reason") != "stop" or reply.get("remote_host")
            or reply["message"]["role"] != "assistant"):
        raise ValueError(f"Unexpected or incomplete reply ({reply.get('done_reason')})")
    return dict(content=reply["message"]["content"], metadata=dict(
        weights=info["digest"], options=options, think=think, created_at=reply["created_at"],
        input_tokens=reply["prompt_eval_count"], output_tokens=reply["eval_count"],
        duration_ns=reply["total_duration"]))


if __name__ == "__main__":
    print(json.dumps(chat(json.load(sys.stdin.buffer))))
