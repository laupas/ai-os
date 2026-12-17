class McpRefusal(Exception):
    """An MCP tool call that is not allowed or makes no sense: answered to the
    client as a tool error, never raised to it (`McpTools`)."""
