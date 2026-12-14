"""Connect Haystack directly to the keyless Taro's Tarot Streamable HTTP MCP server
(https://tarostarot.com/api/mcp) via mcp-haystack. No API key required.
"""

from haystack_integrations.tools.mcp import MCPToolset, StreamableHttpServerInfo


def main() -> None:
    server = StreamableHttpServerInfo(url="https://tarostarot.com/api/mcp")
    toolset = MCPToolset(
        server_info=server,
        tool_names=["draw_tarot_card", "lookup_tarot_card"],
        eager_connect=True,
    )
    try:
        print("Loaded MCP tools:", [t.name for t in toolset.tools])
        lookup_tool = next(t for t in toolset.tools if t.name == "lookup_tarot_card")
        result = lookup_tool.invoke(card="The Star")
        print("lookup_tarot_card('The Star') =>", str(result)[:300])
    finally:
        toolset.close()


if __name__ == "__main__":
    main()
