// The "?" texts of the Memories page: longer explanations kept out of the page.

import { useT } from "@/i18n/i18n";
import { memoriesPageMessages } from "@/i18n/messages/memories-page";
import { memoryHelpMessages } from "@/i18n/messages/memory-help";

function Kinds() {
  const t = useT(memoryHelpMessages);
  const kind = useT(memoriesPageMessages);
  return (
    <>
      <p>{t.rich("preference", { kind: <strong>{kind("kindPreference")}</strong> })}</p>
      <p>{t.rich("person", { kind: <strong>{kind("kindPerson")}</strong> })}</p>
      <p>{t.rich("topic", { kind: <strong>{kind("kindTopic")}</strong> })}</p>
      <p>{t("named")}</p>
      <p>{t.rich("note", { kind: <strong>{kind("kindNote")}</strong> })}</p>
    </>
  );
}

function Page() {
  const t = useT(memoryHelpMessages);
  return (
    <>
      <p>{t("page1")}</p>
      <Kinds />
      <p>{t("page2")}</p>
      <p>{t("page3")}</p>
    </>
  );
}

function Owner() {
  const t = useT(memoryHelpMessages);
  return (
    <>
      <p>{t("owner1")}</p>
      <p>{t("owner2")}</p>
    </>
  );
}

function Subject() {
  const t = useT(memoryHelpMessages);
  return (
    <>
      <p>{t("subject1")}</p>
      <p>{t("subject2")}</p>
    </>
  );
}

// Elements rather than components' output, so each text is translated when it is shown.
export const MEMORY_HELP = {
  page: <Page />,
  kind: <Kinds />,
  owner: <Owner />,
  subject: <Subject />,
};
