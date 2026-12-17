import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/mcp-tool-picker.ts. */
export const mcpToolPickerMessages = defineMessages("mcp-tool-picker", {
  title: "MCP tools",
  inactive: "This group does not give the mcp right, so these tools are not offered to anyone through it. Tick mcp above to make them count.",
  hint: "Connector tools members with the mcp right may call directly from an MCP client, without an agent's turn. A member gets those of all their groups, only when the connector is on and available to them; permissions still apply, and a tool set to ask waits for their approval.",
  all: "All tools",
  noTools: "No tools known yet: start the connector once (Connectors page) to list them.",
  off: "switched off",
  none: "No connectors.",
});
