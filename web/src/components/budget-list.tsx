import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useT } from "@/i18n/i18n";
import { budgetsMessages } from "@/i18n/messages/budgets";
import type { BudgetsData, BudgetStatus } from "@/lib/api";
import { cn } from "@/lib/utils";

// The budgets as they stand (GET /api/budgets): spent of allowed per period, with
// what running turns hold, coloured from the warning level on. On the Usage page
// and in Settings → Budgets.

const usd = (n: number) => `$${n.toFixed(2)}`;

/** Who a budget is for, as the console says it: "Group family · per member, anna". */
export function BudgetName({ status }: { status: BudgetStatus }) {
  const t = useT(budgetsMessages);
  return (
    <>
      <span className="text-muted-foreground">{t(`scope_${status.scope}`)}</span> <span className="font-medium">{status.target_name || status.target}</span>
      {status.user_id ? (
        <span className="text-muted-foreground">
          {" "}
          · {t("perMember")}, {status.user_name || status.user_id}
        </span>
      ) : null}
    </>
  );
}

function Meter({ status, warnAt }: { status: BudgetStatus; warnAt: number }) {
  const t = useT(budgetsMessages);
  const spent = Math.min(status.fraction, 1);
  const held = status.allowance_usd > 0 ? Math.min(status.reserved_usd / status.allowance_usd, 1 - spent) : 0;
  const color = status.fraction >= 1 ? "bg-destructive" : status.fraction >= warnAt ? "bg-warning" : "bg-primary";
  const notes = [
    status.extension_usd ? t("extended", { amount: usd(status.extension_usd) }) : null,
    status.reserved_usd ? t("held", { amount: usd(status.reserved_usd) }) : null,
  ].filter(Boolean);
  return (
    <div className="space-y-1">
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className="text-xs text-muted-foreground">{t(status.period)}</span>
        <span className={cn("tabular-nums", status.fraction >= 1 && "font-medium text-destructive")}>
          {t("spentOf", { spent: usd(status.spent_usd), limit: usd(status.allowance_usd) })}
        </span>
      </div>
      <div
        className="flex h-2 overflow-hidden rounded-full bg-muted"
        role="meter"
        aria-valuemin={0}
        aria-valuemax={status.allowance_usd}
        aria-valuenow={status.spent_usd}
        aria-label={status.label}
      >
        <div className={color} style={{ width: `${spent * 100}%` }} />
        <div className={cn(color, "opacity-40")} style={{ width: `${held * 100}%` }} />
      </div>
      {notes.length ? <div className="text-xs text-muted-foreground">{notes.join(" · ")}</div> : null}
    </div>
  );
}

/** Every budget, grouped by whom it is for, day and month side by side. */
export function BudgetList({ data, bare }: { data: BudgetsData; bare?: boolean }) {
  const t = useT(budgetsMessages);
  const groups = new Map<string, BudgetStatus[]>();
  for (const status of data.budgets) {
    const key = `${status.scope}:${status.target}:${status.user_id ?? ""}`;
    groups.set(key, [...(groups.get(key) ?? []), status]);
  }
  const body = (
    <div className="space-y-3">
      {data.estimated ? <p className="text-xs text-muted-foreground">{t("estimated")}</p> : null}
      {groups.size === 0 ? <p className="text-sm text-muted-foreground">{t("none")}</p> : null}
      <div className="grid gap-3 md:grid-cols-2">
        {[...groups.entries()].map(([key, statuses]) => (
          <div key={key} className="space-y-2 rounded-lg border p-3">
            <div className="truncate text-sm">
              <BudgetName status={statuses[0]} />
            </div>
            {statuses.map((s) => (
              <Meter key={s.period} status={s} warnAt={data.warn_at} />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
  if (bare) return body;
  return (
    <Card>
      <CardHeader className="flex-row flex-wrap items-center gap-2">
        <CardTitle>{t("usageTitle")}</CardTitle>
        <span className="text-xs text-muted-foreground">{t("usageHint")}</span>
        {data.estimated ? <Badge variant="outline">{t("estimatedBadge")}</Badge> : null}
      </CardHeader>
      <CardContent>{body}</CardContent>
    </Card>
  );
}
