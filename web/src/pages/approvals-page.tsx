import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AllowRulesList } from "@/components/allow-rules-list";
import { ApproveAllBar } from "@/components/approve-all-bar";
import { ListView } from "@/components/list-view";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, type Approval } from "@/lib/api";
import { useMe } from "@/lib/use-me";
import { href } from "@/lib/router";
import { when } from "@/lib/utils";
import { useT } from "@/i18n/i18n";
import { approvalRulesMessages } from "@/i18n/messages/approval-rules";
import { approvalsPageMessages } from "@/i18n/messages/approvals-page";
import { AskCard } from "./chat/message-views";

type Reach = "mine" | "team" | "all";
const REACHES: Reach[] = ["mine", "team", "all"];

/** The questions the caller may answer, by how they come to: their own, their
 * teams' (`approve_team`), everyone's (as an administrator, or holding the right a
 * question names). A tab with nothing in it is left out. */
export function ApprovalsPage() {
  const t = useT(approvalsPageMessages);
  const rules = useT(approvalRulesMessages);
  const me = useMe().data;
  const queryClient = useQueryClient();
  const [chosen, setChosen] = useState<Reach | null>(null);
  const { data, isLoading, error } = useQuery({
    queryKey: ["approvals"],
    queryFn: () => api<{ approvals: Approval[] }>("GET", "/api/approvals"),
    refetchInterval: 10_000,
  });
  const reachOf = (a: Approval): Reach => a.reach ?? "all";
  const tabs = REACHES.filter((r) => data?.approvals.some((a) => reachOf(a) === r));
  const tab = chosen && tabs.includes(chosen) ? chosen : (tabs[0] ?? "mine");
  const shown = (data?.approvals ?? []).filter((a) => reachOf(a) === tab);
  const label = { mine: rules("tabMine"), team: rules("tabTeam"), all: rules("tabAll") };
  return (
    <Page className="max-w-3xl">
      <PageHeader title={t("title")} description={t("description")} />
      {isLoading ? <Loading /> : null}
      {error ? <ErrorBox error={error} /> : null}
      {tabs.length > 1 ? (
        <Tabs value={tab} onValueChange={(v) => setChosen(v as Reach)}>
          <TabsList>
            {tabs.map((r) => (
              <TabsTrigger key={r} value={r}>
                {label[r]} ({data?.approvals.filter((a) => reachOf(a) === r).length})
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
      ) : null}
      {data ? (
        <ApproveAllBar
          approvals={shown}
          onDone={() => queryClient.invalidateQueries({ queryKey: ["approvals"] })}
        />
      ) : null}
      {data ? (
        <ListView
          items={shown}
          noun={t("noun")}
          keyOf={(a) => a.id}
          text={(a) => `${a.question} ${a.requester?.name ?? ""}`}
          facets={[{ label: t("channels"), value: (a) => a.channel }]}
          empty={t("empty")}
        >
          {(a) => (
            <AskCard
              id={a.id}
              question={a.question}
              options={a.options}
              preview={a.preview}
              choices={a}
              reaches={a.reaches}
              askedFor={a.requester && a.requester.name !== me?.name ? a.requester.name : null}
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
      <AllowRulesList filter="mine=1" description={rules("mineDescription")} hideWhenEmpty />
    </Page>
  );
}
