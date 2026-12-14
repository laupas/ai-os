import type { Translation } from "@/i18n/i18n";
import type { iconsCardMessages } from "@/i18n/messages/icons-card";

export default {
  title: "Icônes",
  description: "Les emojis devant les messages qu'ai-os écrit lui-même, sur Slack et Teams. S'applique aussitôt.",
  hint: "Un shortcode Slack sans les deux-points, par exemple sparkles ou robot_face ; vide garde la valeur par défaut, désactivé retire l'icône. À droite, ce que Teams affiche ; un ? rouge est un nom que Teams ne peut pas afficher (un emoji propre à l'espace Slack : associez-le sous channels.teams.emoji dans aios.yaml).",
  saved: "Icônes enregistrées et committées. Elles s'appliquent aussitôt.",
  unknown: "Pas un emoji standard : Teams affiche le shortcode comme texte",
  show: "Afficher l'icône pour {label}",
  shortcode: "Shortcode pour {label}",
  started: "ai-os a démarré",
  trigger: "Exécution d'un déclencheur",
  webhook: "Exécution d'un déclencheur par webhook",
  workflow: "Exécution d'un workflow",
  backgroundAgent: "Agent lancé par un autre agent",
  updateAvailable: "Nouvelle version d'ai-os disponible",
  storeUpdated: "Store : mis à jour automatiquement",
  storeFailed: "Store : mise à jour échouée",
  storeAvailable: "Store : versions plus récentes",
  approval: "Question ou approbation",
  working: "En cours",
  done: "Terminé",
  voice: "Transcription d'un message vocal",
} satisfies Translation<typeof iconsCardMessages>;
