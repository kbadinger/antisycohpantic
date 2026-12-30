"""Use the model's native reasoning mode. Save only the final answer and usage."""
import json
import sys

if __package__:
    from . import ollama_local
else:
    import ollama_local

if __name__ == "__main__":
    print(json.dumps(ollama_local.chat(json.load(sys.stdin.buffer), think=True)))
