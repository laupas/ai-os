import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/settings-folders.ts. */
export const settingsFoldersMessages = defineMessages("settings-folders", {
  title: "Folders",
  description: "The three folders ai-os keeps its data in, how large they are and how much room their disks have left. Open a folder to see what takes the space. Names and sizes only: nothing here opens or changes a file.",
  refresh: "Refresh",
  rootData: "Data",
  rootDataHint: "users, conversations, memories, sign-ins, logs, indexes",
  rootConfig: "Configuration",
  rootConfigHint: "the configuration repository with its history",
  rootStorages: "Storages",
  rootStoragesHint: "the storages' files and versions",
  insideData: "inside Data",
  diskFree: "{free} free of {total} on its disk",
  where: "Where",
  empty: "This folder is empty.",
  link: "link",
  files: {
    one: "{count} file",
    other: "{count} files",
  },
});
