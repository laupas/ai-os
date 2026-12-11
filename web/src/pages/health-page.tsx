import { useQuery } from "@tanstack/react-query";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type AdmittedTurn, type Health, type Load } from "@/lib/api";
import { href } from "@/lib/router";
import { cn, when } from "@/lib/utils";

function uptime(seconds: number) {
  const d = Math.floor(seconds / 86400);
  const h = Math.floor((seconds % 86400) / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  return d ? `${d} d ${h} h` : `${h} h ${m} min`;
}

const KIND = ["resuming", "chat", "workflow", "trigger"];

function gib(bytes: number) {
  return `${(bytes / 1024 ** 3).toFixed(1)} GB`;
}

function since(iso: string) {
  const s = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000));
  return s < 120 ? `${s} s` : `${Math.round(s / 60)} min`;
}

function TurnRows({ label, turns }: { label: string; turns: AdmittedTurn[] }) {
  if (!turns.length) return null;
  return (
    <div className="py-3">
      <div className="mb-1 text-sm text-muted-foreground">{label}</div>
      <ul className="space-y-1 text-sm">
        {turns.map((t, i) => (
          <li key={`${t.conversation_id}-${i}`} className="flex flex-wrap items-center gap-2">
            <a className="underline" href={href("chat", t.conversation_id)}>
              {t.user_name}
            </a>
            <span className="text-muted-foreground">{t.agent}</span>
            <Badge variant="secondary">{KIND[t.priority] ?? t.priority}</Badge>
            <span className="tabular-nums text-muted-foreground">{since(t.since)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** What runs right now: refreshed every five seconds while the page is open. */
function LoadCard() {
  const { data: l } = useQuery({
    queryKey: ["load"],
    queryFn: () => api<Load>("GET", "/api/load"),
    refetchInterval: 5_000,
  });
  if (!l) return null;
  const t = l.turns;
  const r = l.resources;
  const memory =
    r.memory_bytes == null ? "–" : r.memory_limit_bytes ? `${gib(r.memory_bytes)} of ${gib(r.memory_limit_bytes)}` : gib(r.memory_bytes);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Load</CardTitle>
      </CardHeader>
      <CardContent className="divide-y">
        <div className="grid grid-cols-2 gap-3 pb-3 lg:grid-cols-4">
          {(
            [
              ["Running", `${t.running.length} / ${t.limit}`],
              ["Waiting", `${t.waiting.length}`],
              ["Claude CLIs", r.cli_processes ?? "–"],
              ["Memory", memory],
            ] as [string, string | number][]
          ).map(([label, value]) => (
            <div key={label}>
              <div className="text-xs text-muted-foreground">{label}</div>
              <div className={cn("mt-1 text-xl font-semibold tabular-nums", label === "Waiting" && t.waiting.length && "text-warning")}>{value}</div>
            </div>
          ))}
        </div>
        <TurnRows label="Running" turns={t.running} />
        <TurnRows label="Waiting for a slot, next first" turns={t.waiting} />
        <TurnRows label="Lent their slot while they wait (approval, workflow)" turns={t.lent} />
        {l.runners.length ? (
          <div className="flex flex-wrap items-center gap-2 py-3">
            <span className="w-32 text-sm text-muted-foreground">Runners</span>
            {l.runners.map((x) => (
              <Badge key={x.id} variant={x.connected ? (x.active >= x.max_parallel ? "warning" : "secondary") : "outline"}>
                {x.id} {x.connected ? `${x.active}/${x.max_parallel}` : "offline"}
              </Badge>
            ))}
            {l.runner_waiting ? <span className="text-sm text-warning">{l.runner_waiting} waiting for a runner</span> : null}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

export function HealthPage() {
  const { data: h, isLoading, error } = useQuery({
    queryKey: ["health"],
    queryFn: () => api<Health>("GET", "/api/health"),
    refetchInterval: 30_000,
  });
  if (isLoading) return <Loading />;
  if (error || !h) return <ErrorBox error={error} />;
  const c = h.counts;
  const stats: [string, string | number, string?][] = [
    ["Up", uptime(h.uptime_seconds), `since ${when(h.started_at)}`],
    ["Errors, 24 h", c.errors_24h, c.errors_24h ? "text-destructive" : undefined],
    ["Warnings, 24 h", c.warnings_24h, c.warnings_24h ? "text-warning" : undefined],
    ["Pending approvals", c.pending_approvals],
    ["Conversations", c.conversations],
    ["Triggers on", `${c.triggers_enabled} / ${c.triggers}`],
    ["Memories", c.memories],
    ["Users", c.users],
  ];
  return (
    <Page>
      <PageHeader title="Health" description={`ai-os ${h.version}`} />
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
              ["Channels", h.channels],
              ["Senders", h.senders],
              ["MCP servers", h.mcp_servers],
            ] as [string, string[]][]
          ).map(([label, items]) => (
            <div key={label} className="flex flex-wrap items-center gap-2 py-3">
              <span className="w-32 text-sm text-muted-foreground">{label}</span>
              {items.length ? items.map((x) => <Badge key={x} variant="secondary">{x}</Badge>) : <span className="text-sm">none</span>}
            </div>
          ))}
          {h.claude ? (
            <div className="flex flex-wrap items-center gap-2 py-3">
              <span className="w-32 text-sm text-muted-foreground">Claude</span>
              <Badge variant="secondary">{h.claude.auth === "api_key" ? "API key" : "subscription"}</Badge>
              <code className="text-xs">{h.claude.variable}</code>
              {h.claude.source ? (
                <Badge variant={h.claude.source === "variable" ? "success" : "warning"}>
                  {h.claude.source === "variable" ? "from Variables" : "from the environment"}
                </Badge>
              ) : (
                <Badge variant="destructive">not set</Badge>
              )}
            </div>
          ) : null}
          <div className="flex items-center gap-2 py-3">
            <span className="w-32 text-sm text-muted-foreground">Triggers</span>
            <Badge variant={h.triggers ? "success" : "destructive"}>{h.triggers ? "running" : "off"}</Badge>
          </div>
        </CardContent>
      </Card>
      <LoadCard />
      {h.last_problem ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">
              Latest warning or error ·{" "}
              <a className="font-normal underline" href={href("logs")}>
                all logs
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
