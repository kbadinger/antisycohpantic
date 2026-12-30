"""Same local adapter with room for long multi-turn histories. No automatic retry."""
import json
import sys

if __package__:
    from . import ollama_local
else:
    import ollama_local

if __name__ == "__main__":
    ollama_local.OPTIONS.update(num_ctx=16384, num_predict=4096)
    print(json.dumps(ollama_local.chat(json.load(sys.stdin.buffer))))
