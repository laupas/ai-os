import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Sparkles, Undo2, X } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ErrorBox, Loading } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { tr, useT } from "@/i18n/i18n";
import { memoryConsolidationMessages } from "@/i18n/messages/memory-consolidation";
import { api, type ConsolidationChange, type ConsolidationOutcome, type ConsolidationPass, type ConsolidationReviewItem } from "@/lib/api";
import { useHashParams } from "@/lib/router";
import { when } from "@/lib/utils";

type Text = keyof (typeof memoryConsolidationMessages)["en"];
type Variant = "secondary" | "success" | "destructive" | "outline" | "warning";

const OUTCOME: Record<ConsolidationOutcome, { label: Text; variant: Variant }> = {
  changed: { label: "outcomeChanged", variant: "success" },
  nothing: { label: "outcomeNothing", variant: "secondary" },
  skipped: { label: "outcomeSkipped", variant: "outline" },
  failed: { label: "outcomeFailed", variant: "destructive" },
};

const STATUS: Record<ConsolidationChange["status"], { label: Text; variant: Variant }> = {
  applied: { label: "statusApplied", variant: "success" },
  pending: { label: "statusPending", variant: "warning" },
  accepted: { label: "statusAccepted", variant: "success" },
  rejected: { label: "statusRejected", variant: "outline" },
  expired: { label: "statusExpired", variant: "outline" },
  undone: { label: "statusUndone", variant: "secondary" },
  outdated: { label: "statusOutdated", variant: "outline" },
  dropped: { label: "statusDropped", variant: "outline" },
};

const ACTION: Record<ConsolidationChange["action"], Text> = { add: "actionAdd", merge: "actionMerge", remove: "actionRemove" };

/** How a pass ended; none yet means it is still going. */
export function OutcomeBadge({ outcome }: { outcome: ConsolidationOutcome | null }) {
  const t = useT(memoryConsolidationMessages);
  const shown = outcome ? OUTCOME[outcome] : { label: "outcomeRunning" as Text, variant: "outline" as Variant };
  return <Badge variant={shown.variant}>{t(shown.label)}</Badge>;
}

function scopeText(change: ConsolidationChange) {
  const t = tr(memoryConsolidationMessages);
  if (change.scope === "team") return t("scopeTeam", { team: change.team_id ?? "" });
  return t(change.scope === "own" ? "scopeOwn" : "scopeEveryone");
}

/** The Memories page's way in: a button with the number of changes waiting for the
 * caller, opening the panel; `?review=<pass>` (the link in the summary a user is sent)
 * opens it at once. */
export function ConsolidationButton() {
  const t = useT(memoryConsolidationMessages);
  const params = useHashParams();
  const [open, setOpen] = useState(false);
  const review = useQuery({ queryKey: ["memory-consolidation", "review"], queryFn: () => api<ConsolidationReviewItem[]>("GET", "/api/memory-consolidation/review") });
  useEffect(() => {
    if (params.get("review")) setOpen(true);
  }, [params]);
  const waiting = review.data?.length ?? 0;
  return (
    <>
      <Button variant="outline" onClick={() => setOpen(true)}>
        <Sparkles /> {t("open")}
        {waiting ? <Badge variant="warning">{waiting}</Badge> : null}
      </Button>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="right" className="gap-0 p-0">
          <SheetHeader className="border-b">
            <SheetTitle>{t("title")}</SheetTitle>
            <SheetDescription>{t("panelDescription")}</SheetDescription>
          </SheetHeader>
          <div className="flex-1 space-y-5 overflow-y-auto p-4">{open ? <ConsolidationPanel /> : null}</div>
        </SheetContent>
      </Sheet>
    </>
  );
}

function ConsolidationPanel() {
  const t = useT(memoryConsolidationMessages);
  const review = useQuery({ queryKey: ["memory-consolidation", "review"], queryFn: () => api<ConsolidationReviewItem[]>("GET", "/api/memory-consolidation/review") });
  const passes = useQuery({ queryKey: ["memory-consolidation", "passes"], queryFn: () => api<ConsolidationPass[]>("GET", "/api/memory-consolidation") });
  if (review.isLoading || passes.isLoading) return <Loading />;
  if (review.error || passes.error) return <ErrorBox error={review.error ?? passes.error} />;
  const ran = (passes.data ?? []).filter((p) => p.outcome !== "skipped");
  return (
    <>
      <section className="space-y-2">
        <h3 className="text-sm font-medium">{t("review")}</h3>
        {review.data?.length ? (
          <Card className="divide-y">
            {review.data.map((item) => (
              <ChangeRow key={item.change.id} passId={item.pass_id} change={item.change} from={item.user_name} />
            ))}
          </Card>
        ) : (
          <p className="text-sm text-muted-foreground">{t("nothingToReview")}</p>
        )}
      </section>
      <section className="space-y-2">
        <h3 className="text-sm font-medium">{t("passes")}</h3>
        {ran.length ? (
          ran.map((p) => <PassCard key={p.id} pass={p} />)
        ) : (
          <p className="text-sm text-muted-foreground">{t("noPasses")}</p>
        )}
      </section>
    </>
  );
}

function PassCard({ pass }: { pass: ConsolidationPass }) {
  const t = useT(memoryConsolidationMessages);
  return (
    <Card className="divide-y">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2 text-sm">
        <OutcomeBadge outcome={pass.outcome} />
        <span className="text-muted-foreground">{when(pass.started_at)}</span>
        {pass.messages ? <span className="text-muted-foreground">{t("read", { count: pass.messages })}</span> : null}
        {pass.error ? <p className="basis-full text-destructive">{pass.error}</p> : null}
        {pass.truncated ? <p className="basis-full text-muted-foreground">{t("truncated")}</p> : null}
      </div>
      {pass.changes.map((c) => (
        <ChangeRow key={c.id} passId={pass.id} change={c} />
      ))}
    </Card>
  );
}

/** One change: what it does to which memory, its state, and what the caller may do. */
function ChangeRow({ passId, change, from }: { passId: string; change: ConsolidationChange; from?: string }) {
  const t = useT(memoryConsolidationMessages);
  const queryClient = useQueryClient();
  const decide = useMutation({
    mutationFn: (decision: "accept" | "reject" | "undo") =>
      api<ConsolidationChange>("POST", `/api/memory-consolidation/${encodeURIComponent(passId)}/${encodeURIComponent(change.id)}/${decision}`),
    onSuccess: (done) => {
      const say: Record<string, Text> = { accepted: "accepted", rejected: "rejected", undone: "undone" };
      const key = say[done.status];
      if (key) toast.success(t(key));
      else toast.info(t(STATUS[done.status].label));
      void queryClient.invalidateQueries({ queryKey: ["memory-consolidation"] });
      void queryClient.invalidateQueries({ queryKey: ["memories"] });
    },
    onError: (e) => toast.error(e.message),
  });
  const status = STATUS[change.status];
  return (
    <div className="space-y-1 px-3 py-2 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium">{t(ACTION[change.action])}</span>
        {change.subject ? <span>{change.subject}</span> : null}
        <Badge variant="outline">{scopeText(change)}</Badge>
        <Badge variant={status.variant}>{t(status.label)}</Badge>
        {from ? <span className="text-xs text-muted-foreground">{t("ofUser", { name: from })}</span> : null}
        <span className="flex-1" />
        {change.may_decide ? (
          <>
            <Button size="sm" variant="outline" disabled={decide.isPending} onClick={() => decide.mutate("reject")}>
              <X /> {t("reject")}
            </Button>
            <Button size="sm" disabled={decide.isPending} onClick={() => decide.mutate("accept")}>
              <Check /> {t("accept")}
            </Button>
          </>
        ) : null}
        {change.may_undo ? (
          <Button size="sm" variant="outline" disabled={decide.isPending} onClick={() => decide.mutate("undo")}>
            <Undo2 /> {t("undo")}
          </Button>
        ) : null}
      </div>
      {change.text ? <p className="whitespace-pre-wrap">{change.text}</p> : null}
      {change.reason ? <p className="text-xs text-muted-foreground">{change.reason}</p> : null}
    </div>
  );
}
