import type { Translation } from "@/i18n/i18n";
import type { mcpToolPickerMessages } from "@/i18n/messages/mcp-tool-picker";

export default {
  title: "Strumenti MCP",
  inactive: "Questo gruppo non dà il diritto mcp, quindi non offre questi strumenti a nessuno. Seleziona mcp sopra perché contino.",
  hint: "Gli strumenti dei connettori che i membri con il diritto mcp possono chiamare direttamente da un client MCP, senza un turno di agente. Un membro ottiene quelli di tutti i suoi gruppi, solo se il connettore è attivo e gli è disponibile; i permessi valgono comunque, e uno strumento impostato su ask attende la sua approvazione.",
  all: "Tutti gli strumenti",
  noTools: "Nessuno strumento noto: avvia il connettore una volta (pagina Connettori) per elencarli.",
  off: "disattivato",
  none: "Nessun connettore.",
} satisfies Translation<typeof mcpToolPickerMessages>;
