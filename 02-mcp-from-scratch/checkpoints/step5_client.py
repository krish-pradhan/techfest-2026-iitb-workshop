#!/usr/bin/env python3
"""
MCP client from scratch - TechFest 2026, IIT Bombay
Author: Vinayak Gavariya (https://github.com/vinayakgavariya)

Starts an MCP server as a child process and talks to it over stdin/stdout.
Usage:  python3 client.py server.py
"""
import json
import subprocess
import sys


class MCPClient:
    def __init__(self, server_script):
        # The server's stderr is not captured, so its logs show up in our terminal.
        self.process = subprocess.Popen(
            [sys.executable, server_script],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        self.next_id = 1

    def _write(self, message):
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def request(self, method, params=None):
        """Send a request (has an id) and wait for the matching response."""
        message = {"jsonrpc": "2.0", "id": self.next_id, "method": method}
        if params is not None:
            message["params"] = params
        self.next_id += 1
        self._write(message)

        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError("Server closed the connection (did it crash?)")
        response = json.loads(line)
        if "error" in response:
            raise RuntimeError(f"{response['error']['code']}: {response['error']['message']}")
        return response["result"]

    def notify(self, method, params=None):
        """Send a notification (no id, no response)."""
        message = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        self._write(message)

    def connect(self):
        result = self.request("initialize", {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "techfest-client", "version": "1.0.0"},
        })
        self.notify("notifications/initialized")
        return result

    def close(self):
        self.process.stdin.close()
        self.process.wait()


def main():
    server_script = sys.argv[1] if len(sys.argv) > 1 else "server.py"
    client = MCPClient(server_script)

    info = client.connect()
    print(f"Connected to {info['serverInfo']['name']} (protocol {info['protocolVersion']})")

    tools = client.request("tools/list")["tools"]
    print("\nTools:")
    for t in tools:
        print(f"  - {t['name']}: {t['description']}")

    print('\nCall a tool like:  add {"a": 2, "b": 3}     (or "quit")')
    while True:
        try:
            line = input("\n> ").strip()
        except EOFError:
            break
        if line in {"quit", "exit", "q"}:
            break
        if not line:
            continue
        name, _, raw_args = line.partition(" ")
        try:
            arguments = json.loads(raw_args) if raw_args else {}
            result = client.request("tools/call", {"name": name, "arguments": arguments})
            for block in result["content"]:
                print(("ERROR: " if result.get("isError") else "") + block["text"])
        except (json.JSONDecodeError, RuntimeError) as error:
            print(f"Oops: {error}")

    client.close()


if __name__ == "__main__":
    main()
