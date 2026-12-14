import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/installed-version.ts. */
export const installedVersionMessages = defineMessages("installed-version", {
  aAgent: "an agent",
  aSkill: "a skill",
  aConnector: "a connector",
  aTrigger: "a trigger",
  aWorkflow: "a workflow",
  notLinked: "Not installed from the Store, but {url} offers {kind} {id} too. Link it to the Store to show where it came from and get its updates.",
  alsoIn: "also in {where}",
  fromStore: "From the Store: {url}",
  template: ", template {name}",
  installed: ", installed {when} by {by}",
  copyOf: "from {name}",
  newer: "A newer version is in the Store",
  available: "{version} available",
});
