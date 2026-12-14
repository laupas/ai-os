import { useQuery } from "@tanstack/react-query";
import { ListView } from "@/components/list-view";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { api, type Approval } from "@/lib/api";
import { href } from "@/lib/router";
import { when } from "@/lib/utils";
import { useT } from "@/i18n/i18n";
import { approvalsPageMessages } from "@/i18n/messages/approvals-page";
import { AskCard } from "./chat/message-views";

export function ApprovalsPage() {
  const t = useT(approvalsPageMessages);
  const { data, isLoading, error } = useQuery({
    queryKey: ["approvals"],
    queryFn: () => api<{ approvals: Approval[] }>("GET", "/api/approvals"),
    refetchInterval: 10_000,
  });
  return (
    <Page className="max-w-3xl">
      <PageHeader title={t("title")} description={t("description")} />
      {isLoading ? <Loading /> : null}
      {error ? <ErrorBox error={error} /> : null}
      {data ? (
        <ListView
          items={data.approvals}
          noun={t("noun")}
          keyOf={(a) => a.id}
          text={(a) => a.question}
          facets={[{ label: t("channels"), value: (a) => a.channel }]}
          empty={t("empty")}
        >
          {(a) => (
        <AskCard
          id={a.id}
          question={a.question}
          options={a.options}
          preview={a.preview}
          context={
            <span className="font-normal">
              · {a.channel} · {when(a.created_at)} ·{" "}
              <a className="underline" href={href("chat", a.conversation_id)}>
                {t("conversation")}
              </a>
            </span>
          }
        />
          )}
        </ListView>
      ) : null}
    </Page>
  );
}
