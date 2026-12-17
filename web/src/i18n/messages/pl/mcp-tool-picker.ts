import type { Translation } from "@/i18n/i18n";
import type { mcpToolPickerMessages } from "@/i18n/messages/mcp-tool-picker";

export default {
  title: "Narzędzia MCP",
  inactive: "Ta grupa nie daje uprawnienia mcp, więc nikomu nie udostępnia tych narzędzi. Zaznacz mcp powyżej, aby się liczyły.",
  hint: "Narzędzia konektorów, które członkowie z uprawnieniem mcp mogą wywoływać bezpośrednio z klienta MCP, bez tury agenta. Członek dostaje narzędzia wszystkich swoich grup, tylko gdy konektor jest włączony i dla niego dostępny; uprawnienia nadal obowiązują, a narzędzie ustawione na ask czeka na jego zatwierdzenie.",
  all: "Wszystkie narzędzia",
  noTools: "Nie znamy jeszcze narzędzi: uruchom konektor raz (strona Konektory), aby je wyświetlić.",
  off: "wyłączony",
  none: "Brak konektorów.",
} satisfies Translation<typeof mcpToolPickerMessages>;
