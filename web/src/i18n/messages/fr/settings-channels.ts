import type { Translation } from "@/i18n/i18n";
import type { settingsChannelsMessages } from "@/i18n/messages/settings-channels";

export default {
  intro: "Où l'on peut parler à ai-os, et où les agents peuvent envoyer des messages. Les jetons et numéros sont stockés comme variables (une variable secrète chiffrée) ; une valeur de l'environnement (.env) est utilisée quand aucune n'est définie ici. Les changements s'appliquent après un redémarrage. Qui reçoit un message où, c'est le compte de canal de chaque utilisateur, sous {users}.",
  usersLink: "Utilisateurs",
  saved: "{title} enregistré. Redémarrez ai-os pour l'appliquer.",
  chat: "chat",
  sends: "envoie",
  posts: "publie",
  running: "actif",
  onAfterRestart: "activé après un redémarrage",
  offAfterRestart: "désactivé après un redémarrage",
  switchLabel: "{title} activé",
  tryValues: "Essayer les valeurs, saisies ou enregistrées, sans rien envoyer",
  test: "Tester",
  works: "Fonctionne : {detail}",
  doesNotWork: "Ne fonctionne pas : {detail}",
  notSavedYet: ". Pas encore enregistré.",
  howToSetUp: "Comment configurer {title}",
  commonProblems: "Problèmes fréquents",
} satisfies Translation<typeof settingsChannelsMessages>;
