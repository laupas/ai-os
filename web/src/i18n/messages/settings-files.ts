import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/settings-files.ts. */
export const settingsFilesMessages = defineMessages("settings-files", {
  savedCommitted: "Saved and committed. Restart ai-os to apply it.",
  title: "Files",
  description: "The folders agents' file tools (Read, Grep, Glob, Edit, Write) may reach; nothing else is. A folder that would reach ai-os's own data, code or the system is refused. In Docker, a folder must be mounted into the container to be there. Applies at once.",
  readWrite: "Read and write",
  readWriteHint: "Agents may read and change files here.",
  readOnly: "Read only",
  readOnlyHint: "Agents may read files here, not change them.",
  mounted: "Mounted into the container",
  read: "read",
  write: "write",
  noMounts: "No other folder is mounted into the container; add one under volumes in docker-compose.yml to share it.",
  neverReachable: "Never reachable: {paths}.",
  none: "none",
  notThere: "not there",
  removePath: "Remove {path}",
});
