import type { Translation } from "@/i18n/i18n";
import type { installedVersionMessages } from "@/i18n/messages/installed-version";

export default {
  aAgent: "un agent",
  aSkill: "une compétence",
  aConnector: "un connecteur",
  aTrigger: "un déclencheur",
  aWorkflow: "un workflow",
  notLinked: "Pas installé depuis le Store, mais {url} propose aussi {kind} {id}. Liez-le au Store pour montrer d'où il vient et recevoir ses mises à jour.",
  alsoIn: "aussi dans {where}",
  fromStore: "Depuis le Store : {url}",
  template: ", modèle {name}",
  installed: ", installé {when} par {by}",
  copyOf: "de {name}",
  newer: "Une version plus récente est dans le Store",
  available: "{version} disponible",
} satisfies Translation<typeof installedVersionMessages>;
