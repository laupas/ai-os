import type { Translation } from "@/i18n/i18n";
import type { mcpToolPickerMessages } from "@/i18n/messages/mcp-tool-picker";

export default {
  title: "Outils MCP",
  inactive: "Ce groupe ne donne pas le droit mcp : il ne propose donc ces outils à personne. Cochez mcp ci-dessus pour qu'ils comptent.",
  hint: "Les outils des connecteurs que les membres ayant le droit mcp peuvent appeler directement depuis un client MCP, sans tour d'agent. Un membre obtient ceux de tous ses groupes, seulement si le connecteur est activé et lui est disponible ; les permissions s'appliquent toujours, et un outil réglé sur ask attend son approbation.",
  all: "Tous les outils",
  noTools: "Aucun outil connu : démarrez le connecteur une fois (page Connecteurs) pour les lister.",
  off: "désactivé",
  none: "Aucun connecteur.",
} satisfies Translation<typeof mcpToolPickerMessages>;
