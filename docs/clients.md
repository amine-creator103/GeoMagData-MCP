# Client configuration

GeoMagData MCP communicates over UTF-8 stdio and negotiates the MCP revision
with its host. SDK 1.30.0 negotiated revision `2025-11-25` in the Python
integration tests. Run the client on the machine where you installed the
server. Use an absolute executable path. On Windows this is normally
`.venv\Scripts\geomagdata-mcp.exe` under the checkout.

## Codex CLI

From the checkout on Linux or macOS:

```sh
codex mcp add geomagdata -- "$PWD/.venv/bin/geomagdata-mcp" serve
codex mcp list
```

[Codex MCP documentation](https://developers.openai.com/codex/mcp/)

## Claude Code

```sh
claude mcp add --transport stdio geomagdata -- "$PWD/.venv/bin/geomagdata-mcp" serve
claude mcp list
```

[Claude Code MCP documentation](https://code.claude.com/docs/en/mcp)

## Claude Desktop

Add a server entry to `claude_desktop_config.json` and restart the app.

```json
{
  "mcpServers": {
    "geomagdata": {
      "command": "/absolute/path/to/GeoMagData-MCP/.venv/bin/geomagdata-mcp",
      "args": ["serve"]
    }
  }
}
```

[Official Python SDK host configuration](https://py.sdk.modelcontextprotocol.io/get-started/real-host/)

## VS Code

Add a server to `.vscode/mcp.json` or the user MCP configuration.

```json
{
  "servers": {
    "geomagdata": {
      "type": "stdio",
      "command": "/absolute/path/to/GeoMagData-MCP/.venv/bin/geomagdata-mcp",
      "args": ["serve"]
    }
  }
}
```

[VS Code MCP documentation](https://code.visualstudio.com/docs/copilot/customization/mcp-servers)

These entries follow the host documentation. Runtime testing uses the Python
SDK client. Check that `geomagdata-mcp --version` and `doctor` work from the
same environment if a host fails to start it. `doctor --probe` checks WDC
separately. Expect `serve` to wait on stdin when run manually. If available
data change, rerun discovery and choose a short interval inside coverage.

GitHub hosts the source. Local clients launch their own server process. PyPI
publication, MCP registry listing, and remote hosting are separate operations.
