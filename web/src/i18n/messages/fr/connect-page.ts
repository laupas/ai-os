import type { Translation } from "@/i18n/i18n";
import type { connectPageMessages } from "@/i18n/messages/connect-page";

export default {
  title: "Connecter un chat intégré",
  warning: "Ne continuez que si vous venez vous-même de cliquer sur « Se connecter » dans ce chat.",
  chat: "Chat",
  shownOn: "Affiché sur",
  codeLabel: "Le code affiché par le chat",
  code: "Code",
  signIn: "Se connecter",
  done: "Connecté. Cette fenêtre se ferme ; revenez au chat.",
} satisfies Translation<typeof connectPageMessages>;
