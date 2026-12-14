import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/use-security.ts. */
export const useSecurityMessages = defineMessages("use-security", {
  dataDir: "The secrets key is in the data dir, where every copy of the data carries it. Move it into AIOS_SECRETS_KEY.",
  unreadable: {
    one: "{count} stored secret cannot be opened with the key in use.",
    other: "{count} stored secrets cannot be opened with the key in use.",
  },
  rotated: "Every secret is on the new key: remove AIOS_SECRETS_KEY_PREVIOUS and restart.",
});
