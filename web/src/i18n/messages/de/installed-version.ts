import type { Translation } from "@/i18n/i18n";
import type { installedVersionMessages } from "@/i18n/messages/installed-version";

export default {
  aAgent: "einen Agenten",
  aSkill: "einen Skill",
  aConnector: "einen Connector",
  aTrigger: "einen Trigger",
  aWorkflow: "einen Workflow",
  notLinked: "Nicht aus dem Store installiert, aber {url} bietet auch {kind} {id} an. Verknüpfe es mit dem Store, um zu zeigen, woher es kommt, und seine Updates zu erhalten.",
  alsoIn: "auch in {where}",
  fromStore: "Aus dem Store: {url}",
  template: ", Vorlage {name}",
  installed: ", installiert {when} von {by}",
  copyOf: "aus {name}",
  newer: "Eine neuere Version ist im Store",
  available: "{version} verfügbar",
} satisfies Translation<typeof installedVersionMessages>;
