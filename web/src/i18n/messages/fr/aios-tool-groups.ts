import type { Translation } from "@/i18n/i18n";
import type { aiosToolGroupsMessages } from "@/i18n/messages/aios-tool-groups";

export default {
  searchLabel: "Chercher dans les conversations",
  searchHint: "Chercher dans les conversations précédentes de l'utilisateur actuel.",
  askLabel: "Demander à l'utilisateur",
  askHint: "Poser à l'utilisateur une question à choix et attendre la réponse.",
  sendLabel: "Envoyer des messages",
  sendHint: "Écrire à des personnes sur un canal, ou appeler un webhook. Peut d'abord demander une approbation.",
  goalsLabel: "Objectifs",
  goalsHint: "Suivre des objectifs d'une conversation à l'autre et noter les progrès. En créer ou en terminer un est confirmé par l'utilisateur.",
  artifactsLabel: "Créer des artefacts",
  artifactsHint: "Créer un fichier, une page ou un classeur Excel que l'utilisateur peut ouvrir.",
  codeLabel: "Exécuter Python",
  codeHint: "Exécuter un script Python dans un bac à sable sur les données des connecteurs, pour des totaux exacts et des classeurs Excel mis en forme. Pas de réseau, pas d’accès à ai-os.",
  imagesLabel: "Créer des images",
  imagesHint: "Dessiner des images avec le service d'images de Paramètres → Images, ou modifier une image du chat. Chaque image coûte de l'argent.",
  logsLabel: "Lire les journaux",
  logsHint: "Lire le journal d'ai-os lui-même.",
  waitLabel: "Attendre",
  waitHint: "Faire une pause de 10 minutes au plus, puis continuer, p. ex. pour revérifier une tâche.",
  configLabel: "Modifier la configuration",
  configHint: "Lister et lire les agents, compétences, déclencheurs, etc. ; une modification demande toujours à un administrateur.",
  otherLabel: "Autres",
  someOf: "({on} sur {total})",
} satisfies Translation<typeof aiosToolGroupsMessages>;
