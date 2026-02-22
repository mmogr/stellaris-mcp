"""Test the MCP server over stdio with proper JSON-RPC protocol exchange."""

import json
import select
import subprocess
import sys
import time


def main() -> None:
    proc = subprocess.Popen(
        [sys.executable, "stellaris_server.py"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert proc.stdin and proc.stdout

    # Send initialize
    init = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "0.1"},
        },
    })
    proc.stdin.write(init + "\n")
    proc.stdin.flush()

    # Send initialized notification
    notif = json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"})
    proc.stdin.write(notif + "\n")
    proc.stdin.flush()

    # Send tools/list
    tools_req = json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    proc.stdin.write(tools_req + "\n")
    proc.stdin.flush()

    # Read responses
    responses = []
    for _ in range(20):
        time.sleep(0.2)
        while select.select([proc.stdout], [], [], 0.1)[0]:
            line = proc.stdout.readline()
            if line:
                responses.append(json.loads(line))
        if len(responses) >= 2:
            break

    proc.terminate()

    for r in responses:
        if r.get("id") == 1:
            print("✅ Initialize response received")
            print(f'   Server: {r["result"]["serverInfo"]["name"]}')
            print(f'   Protocol: {r["result"]["protocolVersion"]}')
        elif r.get("id") == 2:
            tools = r["result"]["tools"]
            print(f"✅ Tools listed: {len(tools)} tools")
            for t in tools:
                print(f'   - {t["name"]}: {t["description"][:60]}...')

    if not responses:
        print("❌ No responses received — check stderr:")
        print(proc.stderr.read() if proc.stderr else "(no stderr)")
        sys.exit(1)


if __name__ == "__main__":
    main()
