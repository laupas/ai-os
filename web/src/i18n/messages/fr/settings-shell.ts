import type { Translation } from "@/i18n/i18n";
import type { settingsShellMessages } from "@/i18n/messages/settings-shell";

export default {
  title: "Shell",
  description: "Un terminal dans le conteneur d'ai-os, pour les administrateurs. Chaque session figure dans le journal d'audit ; une session sans frappe pendant 30 minutes (shell.idle_minutes) est fermée.",
  warning: "Le shell tourne avec le même utilisateur qu'ai-os : il peut lire le répertoire de données et tous les secrets d'ai-os. Ne l'activez que le temps nécessaire.",
  switchedOn: "Shell activé.",
  switchedOff: "Shell désactivé. Les sessions ouvertes restent jusqu'à leur fin.",
  terminal: "Terminal",
  connect: "Se connecter",
  disconnect: "Se déconnecter",
  status_idle: "Non connecté.",
  status_connecting: "Connexion…",
  status_open: "Connecté.",
  status_closed: "Session terminée.",
  ended: "Session terminée.",
  failed: "Connexion impossible.",
} satisfies Translation<typeof settingsShellMessages>;
