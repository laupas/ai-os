import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, RefreshCw, Trash2, X } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";
import { Empty, ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/input";
import { BudgetList } from "@/components/budget-list";
import { CollapsibleCard } from "@/components/collapsible-card";
import { api, type BudgetsData, type UsageReport, type UsageTotals, type UserUsage } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { can, useMe } from "@/lib/use-me";
import { cn } from "@/lib/utils";
import { locale, tr, useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { memoryConsolidationMessages } from "@/i18n/messages/memory-consolidation";
import { usagePageMessages } from "@/i18n/messages/usage-page";

const PERIODS = {
  "7": "period7",
  "30": "period30",
  "90": "period90",
  "365": "period365",
  month: "periodMonth",
  last: "periodLast",
} as const;
type Period = keyof typeof PERIODS;

const METRICS = { cost: "cost", tokens: "tokens", turns: "turns" } as const;
type Metric = keyof typeof METRICS;

/** One colour per user in the chart, the same in light and dark mode. */
const COLORS = [
  "oklch(0.62 0.19 277)",
  "oklch(0.70 0.15 162)",
  "oklch(0.75 0.16 70)",
  "oklch(0.64 0.21 18)",
  "oklch(0.66 0.14 230)",
  "oklch(0.68 0.18 320)",
  "oklch(0.72 0.12 120)",
  "oklch(0.60 0.05 280)",
];

const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

function range(period: Period): [string, string] {
  const today = new Date();
  if (period === "month") return [iso(new Date(today.getFullYear(), today.getMonth(), 1)), iso(today)];
  if (period === "last") {
    return [iso(new Date(today.getFullYear(), today.getMonth() - 1, 1)), iso(new Date(today.getFullYear(), today.getMonth(), 0))];
  }
  const start = new Date(today);
  start.setDate(start.getDate() - Number(period) + 1);
  return [iso(start), iso(today)];
}

// Built on each use, so numbers follow the console's language.
const compact = { format: (n: number) => new Intl.NumberFormat(locale(), { notation: "compact", maximumFractionDigits: 1 }).format(n) };
const whole = { format: (n: number) => new Intl.NumberFormat(locale()).format(n) };
const dollars = (n: number) => (n > 0 && n < 0.01 ? "<$0.01" : `$${n.toFixed(2)}`);
const tokensOf = (t: UsageTotals) => t.tokens.input + t.tokens.output + t.tokens.cache_read + t.tokens.cache_write;
const seconds = (t: UsageTotals) => (t.turns ? `${(t.duration_ms / t.turns / 1000).toFixed(1)} s` : "–");
const when = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString(locale(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "–";
const format = (metric: Metric, n: number) => (metric === "cost" ? dollars(n) : compact.format(n));

/** Tokens, cost and activity per user. Everyone sees their own numbers;
 * view_usage everyone's, and administrators may delete what is recorded. */
export function UsagePage() {
  const t = useT(usagePageMessages);
  const c = useT(commonMessages);
  const { data: me } = useMe();
  const admin = can(me, "administer");
  const [period, setPeriod] = useState<Period>("30");
  const [metric, setMetric] = useState<Metric>("cost");
  const [chosen, setChosen] = useState<string | null>(null);
  const [from, to] = range(period);
  const { data, error, isLoading, isFetching, refetch } = useQuery({
    queryKey: ["usage", from, to],
    queryFn: () => api<UsageReport>("GET", `/api/usage?from=${from}&to=${to}`),
  });
  const budgets = useQuery({ queryKey: ["budgets"], queryFn: () => api<BudgetsData>("GET", "/api/budgets") });
  const colors = useMemo(() => new Map((data?.users ?? []).map((u, i) => [u.user_id, COLORS[i % COLORS.length]])), [data]);
  const person = data?.users.find((u) => u.user_id === chosen) ?? (data && !data.everyone ? data.users[0] : undefined);
  return (
    <Page className="max-w-6xl">
      <PageHeader
        title={t("title")}
        description={
          data?.everyone
            ? t("descriptionEveryone")
            : t("descriptionMine")
        }
        actions={
          <>
            <NativeSelect aria-label={t("period")} value={period} onChange={(e) => setPeriod(e.target.value as Period)} className="w-auto">
              {Object.entries(PERIODS).map(([value, label]) => (
                <option key={value} value={value}>
                  {t(label)}
                </option>
              ))}
            </NativeSelect>
            <Button
              variant="outline"
              size="icon"
              onClick={() => {
                void refetch();
                void budgets.refetch();
              }}
              aria-label={t("reload")}
            >
              <RefreshCw className={cn(isFetching && "animate-spin")} />
            </Button>
          </>
        }
      />
      {error ? <ErrorBox error={error} /> : null}
      {isLoading ? <Loading /> : null}
      {data ? (
        <>
          {data.everyone && person ? (
            <div className="flex items-center gap-2 text-sm">
              <span className="size-2.5 rounded-full" style={{ background: colors.get(person.user_id) }} />
              <span className="font-medium">{person.name}</span>
              <Button variant="ghost" size="sm" onClick={() => setChosen(null)}>
                <X /> {c("everyone")}
              </Button>
            </div>
          ) : null}
          {budgets.data && budgets.data.budgets.length ? <BudgetList data={budgets.data} /> : null}
          <Kpis
            totals={person?.totals ?? data.totals}
            triggered={person?.triggered}
            users={person ? [person] : data.users}
            days={data.days}
            services={person ? undefined : data.services}
            estimated={Boolean(data.estimated)}
          />
          <Card>
            <CardHeader className="flex-row flex-wrap items-center justify-between gap-2">
              <CardTitle>{t("perDay")}</CardTitle>
              <div className="flex rounded-lg border p-0.5">
                {(Object.keys(METRICS) as Metric[]).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setMetric(m)}
                    aria-pressed={metric === m}
                    className={cn("rounded-md px-2.5 py-1 text-xs font-medium text-muted-foreground", metric === m && "bg-accent text-foreground")}
                  >
                    {t(METRICS[m])}
                  </button>
                ))}
              </div>
            </CardHeader>
            <CardContent>
              <DayChart report={data} metric={metric} colors={colors} only={person?.user_id} />
            </CardContent>
          </Card>
          {data.everyone && data.users.length > 1 ? (
            <UserTable users={data.users} colors={colors} chosen={person?.user_id} onChoose={(id) => setChosen(id === chosen ? null : id)} />
          ) : null}
          <div className="grid gap-4 md:grid-cols-2">
            <Bars title={t("agents")} hint={t("byTokens")} values={person?.agents ?? data.agents} show={(n) => compact.format(n)} />
            <Bars title={t("connectorsAndTools")} hint={t("byCalls")} values={person?.connectors ?? data.connectors} show={(n) => whole.format(n)} />
            <Bars title={t("models")} hint={t("byCost")} values={person?.models ?? data.models} show={dollars} />
            <Bars title={t("channels")} hint={t("byTurns")} values={person?.channels ?? data.channels} show={(n) => whole.format(n)} />
          </div>
          <TriggerList report={data} only={person?.user_id} />
          <WorkflowUsageList report={data} only={person?.user_id} />
          {admin ? <DeleteCard /> : null}
        </>
      ) : null}
    </Page>
  );
}

function Kpis({
  totals,
  triggered,
  users,
  days,
  services,
  estimated,
}: {
  totals: UsageTotals;
  triggered?: UsageTotals;
  users: UserUsage[];
  days: UsageReport["days"];
  services?: Record<string, number>;
  estimated: boolean;
}) {
  const t = useT(usagePageMessages);
  const sum = (f: (u: UserUsage) => number) => users.reduce((n, u) => n + f(u), 0);
  const triggerCost = triggered ? triggered.cost_usd : sum((u) => u.triggered.cost_usd);
  const rerankCost = services?.reranking ?? 0;
  const serviceCost = Object.values(services ?? {}).reduce((n, v) => n + v, 0) - rerankCost;
  const costNote = [
    totals.cost_usd ? t("byTriggersAmount", { amount: dollars(triggerCost) }) : null,
    serviceCost ? t("servicesAmount", { amount: dollars(serviceCost) }) : null,
    rerankCost ? t("rerankingAmount", { amount: dollars(rerankCost) }) : null,
    estimated ? t("estimatedShort") : null,
  ]
    .filter(Boolean)
    .join(" · ");
  const tiles: [string, string, string?][] = [
    [t("cost"), dollars(totals.cost_usd), costNote || undefined],
    [t("tokens"), compact.format(tokensOf(totals)), t("written", { amount: compact.format(totals.tokens.output) })],
    [t("turns"), whole.format(totals.turns), totals.errors ? t("failed", { count: totals.errors }) : t("perTurn", { time: seconds(totals) })],
    [t("conversations"), whole.format(sum((u) => u.conversations_new)), t("newActive", { count: whole.format(sum((u) => u.conversations_active)) })],
    [t("triggers"), whole.format(sum((u) => u.triggers_enabled)), t("onOf", { count: whole.format(sum((u) => u.triggers)) })],
    [t("memories"), whole.format(sum((u) => u.memories)), t("keptNow")],
  ];
  const queued = days.reduce((n, d) => n + (d.queued_turns ?? 0), 0);
  if (queued) {
    const waited = days.reduce((n, d) => n + (d.queued_seconds_total ?? 0), 0);
    const longest = Math.max(...days.map((d) => d.queued_seconds_max ?? 0));
    tiles.push([t("waited"), whole.format(queued), t("waitedNote", { average: (waited / queued).toFixed(0), longest: longest.toFixed(0) })]);
  }
  return (
    <div className={cn("grid grid-cols-2 gap-3 md:grid-cols-3", tiles.length > 6 ? "xl:grid-cols-7" : "xl:grid-cols-6")}>
      {tiles.map(([label, value, note]) => (
        <Card key={label} className="p-4">
          <div className="text-xs font-medium text-muted-foreground">{label}</div>
          <div className="mt-1 text-2xl font-semibold tabular-nums">{value}</div>
          {note ? <div className="mt-0.5 truncate text-xs text-muted-foreground">{note}</div> : null}
        </Card>
      ))}
    </div>
  );
}

/** Stacked bars, one segment per user. */
function DayChart({ report, metric, colors, only }: { report: UsageReport; metric: Metric; colors: Map<string, string>; only?: string }) {
  const t = useT(usagePageMessages);
  const field = { cost: "cost_usd", tokens: "tokens", turns: "turns" } as const;
  const days = report.days.map((d) => {
    const values = Object.entries(d[field[metric]]).filter(([uid]) => !only || uid === only);
    return { day: d.day, values, total: values.reduce((n, [, v]) => n + v, 0) };
  });
  const max = Math.max(0, ...days.map((d) => d.total));
  if (max === 0) return <Empty>{t("nothingInPeriod")}</Empty>;
  const names = new Map(report.users.map((u) => [u.user_id, u.name]));
  const label = (day: string) => new Date(`${day}T00:00`).toLocaleDateString(locale(), { day: "numeric", month: "short" });
  const every = Math.ceil(days.length / 8);
  return (
    <div>
      <div className="flex h-48 items-end gap-px border-b">
        {days.map((d) => (
          <div
            key={d.day}
            className="group relative flex h-full min-w-0 flex-1 flex-col-reverse"
            title={[`${label(d.day)}: ${format(metric, d.total)}`, ...d.values.map(([uid, v]) => `${names.get(uid) ?? uid}: ${format(metric, v)}`)].join("\n")}
          >
            {d.values.map(([uid, v]) => (
              <div key={uid} style={{ height: `${(v / max) * 100}%`, background: colors.get(uid) ?? COLORS[7] }} className="w-full first:rounded-b-none last:rounded-t-sm" />
            ))}
            <div className="absolute inset-0 rounded-t-sm group-hover:bg-foreground/5" />
          </div>
        ))}
      </div>
      <div className="mt-1 flex gap-px text-[10px] text-muted-foreground">
        {days.map((d, i) => (
          <div key={d.day} className="min-w-0 flex-1 overflow-visible whitespace-nowrap">
            {i % every === 0 ? label(d.day) : ""}
          </div>
        ))}
      </div>
      <div className="mt-2 text-xs text-muted-foreground">{t("highestDay", { value: format(metric, max) })}</div>
    </div>
  );
}

function UserTable({
  users,
  colors,
  chosen,
  onChoose,
}: {
  users: UserUsage[];
  colors: Map<string, string>;
  chosen?: string;
  onChoose: (id: string) => void;
}) {
  const t = useT(usagePageMessages);
  const head = "px-3 py-2 text-right font-medium whitespace-nowrap";
  const cell = "px-3 py-2 text-right tabular-nums whitespace-nowrap";
  return (
    <Card className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="border-b text-xs text-muted-foreground">
          <tr>
            <th className="px-3 py-2 text-left font-medium">{t("user")}</th>
            <th className={head}>{t("cost")}</th>
            <th className={head}>{t("tokens")}</th>
            <th className={head}>{t("turns")}</th>
            <th className={head}>{t("byTriggers")}</th>
            <th className={head}>{t("conversations")}</th>
            <th className={head}>{t("triggers")}</th>
            <th className={head}>{t("memories")}</th>
            <th className={head}>{t("lastActive")}</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {users.map((u) => (
            <tr key={u.user_id} onClick={() => onChoose(u.user_id)} className={cn("cursor-pointer hover:bg-accent/50", chosen === u.user_id && "bg-accent")}>
              <td className="px-3 py-2">
                {/* The row takes the click; the button makes it reachable by keyboard. */}
                <button
                  type="button"
                  className="flex items-center gap-2 rounded text-left font-medium focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                  aria-pressed={chosen === u.user_id}
                  onClick={(e) => {
                    e.stopPropagation();
                    onChoose(u.user_id);
                  }}
                >
                  <span className="size-2.5 shrink-0 rounded-full" style={{ background: colors.get(u.user_id) }} />
                  {u.name}
                </button>
              </td>
              <td className={cell}>{dollars(u.totals.cost_usd)}</td>
              <td className={cell}>{compact.format(tokensOf(u.totals))}</td>
              <td className={cell}>
                {whole.format(u.totals.turns)}
                {u.totals.errors ? <span className="text-destructive"> ({t("failed", { count: u.totals.errors })})</span> : null}
              </td>
              <td className={cell}>{u.totals.turns ? `${Math.round((u.triggered.turns / u.totals.turns) * 100)}%` : "–"}</td>
              <td className={cell}>
                {t("newOfTotal", { new: u.conversations_new, total: u.conversations_total })}
              </td>
              <td className={cell}>
                {u.triggers_enabled} / {u.triggers}
              </td>
              <td className={cell}>{u.memories}</td>
              <td className={cell}>{when(u.last_active)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

function Bars({ title, hint, values, show }: { title: string; hint: string; values: Record<string, number>; show: (n: number) => string }) {
  const t = useT(usagePageMessages);
  const rows = Object.entries(values)
    .filter(([, v]) => v > 0)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 10);
  const max = rows[0]?.[1] ?? 0;
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          {title} <span className="text-xs font-normal text-muted-foreground">{hint}</span>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-2">
        {rows.length === 0 ? <div className="text-sm text-muted-foreground">{t("nothingYet")}</div> : null}
        {rows.map(([name, v]) => (
          <div key={name} className="space-y-1">
            <div className="flex justify-between gap-3 text-sm">
              <span className="min-w-0 truncate">{name}</span>
              <span className="shrink-0 tabular-nums text-muted-foreground">{show(v)}</span>
            </div>
            <div className="h-1.5 rounded-full bg-muted">
              <div className="h-full rounded-full bg-primary" style={{ width: `${(v / max) * 100}%` }} />
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

/** What a memory consolidation pass's turn is recorded under: not a trigger, one row per user. */
const CONSOLIDATION = "aios:memory-consolidation";

function TriggerList({ report, only }: { report: UsageReport; only?: string }) {
  const t = useT(usagePageMessages);
  const consolidation = useT(memoryConsolidationMessages);
  const rows = report.triggers.filter((t) => !only || t.user_id === only);
  const names = new Map(report.users.map((u) => [u.user_id, u.name]));
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          {t("triggerRuns")} <span className="text-xs font-normal text-muted-foreground">{t("triggerRunsHint")}</span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        {rows.length === 0 ? (
          <div className="text-sm text-muted-foreground">{t("noTriggerRan")}</div>
        ) : (
          <div className="divide-y text-sm">
            {rows.map((r) => (
              <div key={`${r.trigger_id}:${r.user_id}`} className="flex flex-wrap items-center gap-x-4 gap-y-0.5 py-2">
                <span className="min-w-0 flex-1 truncate font-medium">{r.trigger_id === CONSOLIDATION ? consolidation("title") : r.name}</span>
                {report.everyone ? <span className="text-muted-foreground">{names.get(r.user_id) ?? r.user_id}</span> : null}
                <span className="tabular-nums text-muted-foreground">{t("runs", { count: r.totals.turns })}</span>
                <span className="tabular-nums text-muted-foreground">{t("tokensAmount", { amount: compact.format(tokensOf(r.totals)) })}</span>
                <span className="w-16 text-right tabular-nums">{dollars(r.totals.cost_usd)}</span>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function WorkflowUsageList({ report, only }: { report: UsageReport; only?: string }) {
  const t = useT(usagePageMessages);
  const rows = (report.workflows ?? []).filter((w) => !only || w.user_id === only);
  const names = new Map(report.users.map((u) => [u.user_id, u.name]));
  if (!rows.length) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          {t("workflowRuns")} <span className="text-xs font-normal text-muted-foreground">{t("workflowRunsHint")}</span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="divide-y text-sm">
          {rows.map((w) => (
            <div key={`${w.workflow} ${w.user_id}`} className="flex flex-wrap items-center gap-x-4 gap-y-0.5 py-2">
              <span className="min-w-0 flex-1 truncate font-medium">{w.workflow}</span>
              {report.everyone ? <span className="text-muted-foreground">{names.get(w.user_id) ?? w.user_id}</span> : null}
              <span className="tabular-nums text-muted-foreground">{t("agentTurns", { count: w.totals.turns })}</span>
              <span className="tabular-nums text-muted-foreground">{t("tokensAmount", { amount: compact.format(tokensOf(w.totals)) })}</span>
              <span className="w-16 text-right tabular-nums">{dollars(w.totals.cost_usd)}</span>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

const DELETE_OPTIONS = { "12": "older12", "6": "older6", "3": "older3", all: "all" } as const;

/** For administrators, folded away below the figures: deletes recorded usage by
 * whole months, or all of it. */
function DeleteCard() {
  const t = useT(usagePageMessages);
  const c = useT(commonMessages);
  const confirm = useConfirm();
  const queryClient = useQueryClient();
  const [choice, setChoice] = useState<keyof typeof DELETE_OPTIONS>("12");
  const remove = useMutation({
    mutationFn: (before: string) => api("DELETE", `/api/usage?before=${before}`),
    onSuccess: () => {
      toast.success(tr(usagePageMessages)("deleted"));
      void queryClient.invalidateQueries({ queryKey: ["usage"] });
    },
    onError: (e) => toast.error((e as Error).message),
  });
  const run = async () => {
    const today = new Date();
    const before = choice === "all" ? "all" : iso(new Date(today.getFullYear(), today.getMonth() - Number(choice) + 1, 1));
    const ok = await confirm({
      title: t("deleteTitle", { what: t(DELETE_OPTIONS[choice]) }),
      body:
        choice === "all"
          ? t("deleteAllBody")
          : t("deleteBeforeBody", { month: before.slice(0, 7) }),
      action: c("delete"),
      destructive: true,
    });
    if (ok) remove.mutate(before);
  };
  return (
    <CollapsibleCard storageKey="usage-delete" title={t("deleteUsage")}>
    <div className="flex flex-wrap items-center gap-2">
      <NativeSelect aria-label={t("whatToDelete")} value={choice} onChange={(e) => setChoice(e.target.value as keyof typeof DELETE_OPTIONS)} className="w-auto">
        {Object.entries(DELETE_OPTIONS).map(([value, label]) => (
          <option key={value} value={value}>
            {t("deleteOption", { what: t(label) })}
          </option>
        ))}
      </NativeSelect>
      <Button variant="outline" className="text-destructive" onClick={run} disabled={remove.isPending}>
        {remove.isPending ? <Loader2 className="animate-spin" /> : <Trash2 />} {c("delete")}
      </Button>
    </div>
    </CollapsibleCard>
  );
}
