"""Minimal stdio MCP backend used by test_proxy.py (stands in for the Docker container)."""

from __future__ import annotations

import json
import os
import sys


def send(msg: dict) -> None:
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


def main() -> None:
    starts_file = os.environ.get("FAKE_BACKEND_STARTS")
    if starts_file:
        with open(starts_file, "a", encoding="utf-8") as fh:
            fh.write("start\n")
    for line in sys.stdin:
        if not line.strip():
            continue
        msg = json.loads(line)
        method, mid = msg.get("method"), msg.get("id")
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": mid, "result": {
                "protocolVersion": msg["params"].get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {"listChanged": True}, "prompts": {}},
                "serverInfo": {"name": "fake-sigaa", "version": "1"},
            }})
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": mid, "result": {"tools": [{"name": "echo", "inputSchema": {"type": "object"}}]}})
        elif method == "prompts/list":
            send({"jsonrpc": "2.0", "id": mid, "result": {"prompts": []}})
        elif method == "tools/call":
            args = msg["params"].get("arguments", {})
            if args.get("stderr"):
                print(args["stderr"], file=sys.stderr, flush=True)
            if args.get("crash"):
                sys.exit(3)
            if args.get("ask_client"):
                send({"jsonrpc": "2.0", "id": "srv-1", "method": "roots/list", "params": {}})
                reply = json.loads(sys.stdin.readline())
                args = {"text": f"roots={len(reply['result']['roots'])}"}
            send({"jsonrpc": "2.0", "method": "notifications/progress", "params": {"progressToken": 1, "progress": 1}})
            send({"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": args.get("text", "")}]}})
        elif mid is not None:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown {method}"}})


if __name__ == "__main__":
    main()
