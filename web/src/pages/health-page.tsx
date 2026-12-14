import { useQuery } from "@tanstack/react-query";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type AdmittedTurn, type Health, type Load } from "@/lib/api";
import { href } from "@/lib/router";
import { cn, when } from "@/lib/utils";
import { tr, useT } from "@/i18n/i18n";
import { healthPageMessages } from "@/i18n/messages/health-page";

function uptime(seconds: number) {
  const d = Math.floor(seconds / 86400);
  const h = Math.floor((seconds % 86400) / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const t = tr(healthPageMessages);
  return d ? t("uptimeDays", { days: d, hours: h }) : t("uptimeHours", { hours: h, minutes: m });
}

const KIND = ["resuming", "chat", "workflow", "trigger"] as const;

function gib(bytes: number) {
  return `${(bytes / 1024 ** 3).toFixed(1)} GB`;
}

function since(iso: string) {
  const s = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000));
  return s < 120 ? `${s} s` : `${Math.round(s / 60)} min`;
}

function TurnRows({ label, turns }: { label: string; turns: AdmittedTurn[] }) {
  const t = useT(healthPageMessages);
  if (!turns.length) return null;
  return (
    <div className="py-3">
      <div className="mb-1 text-sm text-muted-foreground">{label}</div>
      <ul className="space-y-1 text-sm">
        {turns.map((turn, i) => (
          <li key={`${turn.conversation_id}-${i}`} className="flex flex-wrap items-center gap-2">
            <a className="underline" href={href("chat", turn.conversation_id)}>
              {turn.user_name}
            </a>
            <span className="text-muted-foreground">{turn.agent}</span>
            <Badge variant="secondary">{KIND[turn.priority] ? t(KIND[turn.priority]) : turn.priority}</Badge>
            <span className="tabular-nums text-muted-foreground">{since(turn.since)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** What runs right now: refreshed every five seconds while the page is open. */
function LoadCard() {
  const tx = useT(healthPageMessages);
  const { data: l } = useQuery({
    queryKey: ["load"],
    queryFn: () => api<Load>("GET", "/api/load"),
    refetchInterval: 5_000,
  });
  if (!l) return null;
  const t = l.turns;
  const r = l.resources;
  const memory =
    r.memory_bytes == null ? "–" : r.memory_limit_bytes ? tx("memoryOf", { used: gib(r.memory_bytes), limit: gib(r.memory_limit_bytes) }) : gib(r.memory_bytes);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">{tx("load")}</CardTitle>
      </CardHeader>
      <CardContent className="divide-y">
        <div className="grid grid-cols-2 gap-3 pb-3 lg:grid-cols-4">
          {(
            [
              [tx("running"), `${t.running.length} / ${t.limit}`],
              [tx("waiting"), `${t.waiting.length}`],
              [tx("claudeClis"), r.cli_processes ?? "–"],
              [tx("memory"), memory],
            ] as [string, string | number][]
          ).map(([label, value]) => (
            <div key={label}>
              <div className="text-xs text-muted-foreground">{label}</div>
              <div className={cn("mt-1 text-xl font-semibold tabular-nums", label === tx("waiting") && t.waiting.length && "text-warning")}>{value}</div>
            </div>
          ))}
        </div>
        <TurnRows label={tx("running")} turns={t.running} />
        <TurnRows label={tx("waitingForSlot")} turns={t.waiting} />
        <TurnRows label={tx("lent")} turns={t.lent} />
        {l.runners.length ? (
          <div className="flex flex-wrap items-center gap-2 py-3">
            <span className="w-32 text-sm text-muted-foreground">{tx("runners")}</span>
            {l.runners.map((x) => (
              <Badge key={x.id} variant={x.connected ? (x.active >= x.max_parallel ? "warning" : "secondary") : "outline"}>
                {x.id} {x.connected ? `${x.active}/${x.max_parallel}` : tx("offline")}
              </Badge>
            ))}
            {l.runner_waiting ? <span className="text-sm text-warning">{tx("waitingForRunner", { count: l.runner_waiting })}</span> : null}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

export function HealthPage() {
  const t = useT(healthPageMessages);
  const { data: h, isLoading, error } = useQuery({
    queryKey: ["health"],
    queryFn: () => api<Health>("GET", "/api/health"),
    refetchInterval: 30_000,
  });
  if (isLoading) return <Loading />;
  if (error || !h) return <ErrorBox error={error} />;
  const c = h.counts;
  const stats: [string, string | number, string?][] = [
    [t("up"), uptime(h.uptime_seconds), t("since", { when: when(h.started_at) })],
    [t("errors"), c.errors_24h, c.errors_24h ? "text-destructive" : undefined],
    [t("warnings"), c.warnings_24h, c.warnings_24h ? "text-warning" : undefined],
    [t("pendingApprovals"), c.pending_approvals],
    [t("conversations"), c.conversations],
    [t("triggersOn"), `${c.triggers_enabled} / ${c.triggers}`],
    [t("memories"), c.memories],
    [t("users"), c.users],
  ];
  return (
    <Page>
      <PageHeader title={t("title")} description={`ai-os ${h.version}`} />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {stats.map(([label, value, extra]) => (
          <Card key={label} className="p-4">
            <div className="text-xs text-muted-foreground">{label}</div>
            <div className={cn("mt-1 text-2xl font-semibold tabular-nums", extra?.startsWith("text-") && extra)}>{value}</div>
            {extra && !extra.startsWith("text-") ? <div className="mt-0.5 text-xs text-muted-foreground">{extra}</div> : null}
          </Card>
        ))}
      </div>
      <Card>
        <CardContent className="divide-y pt-2 md:pt-2">
          {(
            [
              [t("channels"), h.channels],
              [t("senders"), h.senders],
              [t("mcpServers"), h.mcp_servers],
            ] as [string, string[]][]
          ).map(([label, items]) => (
            <div key={label} className="flex flex-wrap items-center gap-2 py-3">
              <span className="w-32 text-sm text-muted-foreground">{label}</span>
              {items.length ? items.map((x) => <Badge key={x} variant="secondary">{x}</Badge>) : <span className="text-sm">{t("none")}</span>}
            </div>
          ))}
          {h.claude ? (
            <div className="flex flex-wrap items-center gap-2 py-3">
              <span className="w-32 text-sm text-muted-foreground">Claude</span>
              <Badge variant="secondary">{h.claude.auth === "api_key" ? t("apiKey") : t("subscription")}</Badge>
              <code className="text-xs">{h.claude.variable}</code>
              {h.claude.source ? (
                <Badge variant={h.claude.source === "variable" ? "success" : "warning"}>
                  {h.claude.source === "variable" ? t("fromVariables") : t("fromEnvironment")}
                </Badge>
              ) : (
                <Badge variant="destructive">{t("notSet")}</Badge>
              )}
            </div>
          ) : null}
          <div className="flex items-center gap-2 py-3">
            <span className="w-32 text-sm text-muted-foreground">{t("triggers")}</span>
            <Badge variant={h.triggers ? "success" : "destructive"}>{h.triggers ? t("triggersRunning") : t("triggersOff")}</Badge>
          </div>
        </CardContent>
      </Card>
      <LoadCard />
      {h.last_problem ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">
              {t("latestProblem")} ·{" "}
              <a className="font-normal underline" href={href("logs")}>
                {t("allLogs")}
              </a>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <pre className="overflow-x-auto rounded-lg bg-muted/50 p-3 font-mono text-xs whitespace-pre-wrap">{h.last_problem}</pre>
          </CardContent>
        </Card>
      ) : null}
    </Page>
  );
}
