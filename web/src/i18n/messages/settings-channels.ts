import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/settings-channels.ts. */
export const settingsChannelsMessages = defineMessages("settings-channels", {
  intro: "Where ai-os can be talked to, and where agents can send messages. Tokens and numbers are stored as Variables (a secret one encrypted); a value in the environment (.env) is used when none is set here. Changes apply after a restart. Who gets a message where is each user's channel account, under {users}.",
  usersLink: "Users",
  saved: "{title} saved. Restart ai-os to apply it.",
  chat: "chat",
  sends: "sends",
  posts: "posts",
  running: "running",
  onAfterRestart: "on after a restart",
  offAfterRestart: "off after a restart",
  switchLabel: "{title} on",
  tryValues: "Try the values, typed or stored, without sending anything",
  test: "Test",
  works: "Works: {detail}",
  doesNotWork: "Does not work: {detail}",
  notSavedYet: ". Not saved yet.",
  howToSetUp: "How to set up {title}",
  commonProblems: "Common problems",
});
