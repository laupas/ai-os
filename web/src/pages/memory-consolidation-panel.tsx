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
import { memoriesPageMessages } from "@/i18n/messages/memories-page";
import { memoryConsolidationMessages } from "@/i18n/messages/memory-consolidation";
import { api, type ConsolidationChange, type ConsolidationOutcome, type ConsolidationPass, type ConsolidationReviewItem, type MemoryKind, type TouchedMemory } from "@/lib/api";
import { useHashParams } from "@/lib/router";
import { cn, when } from "@/lib/utils";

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

const KIND: Record<MemoryKind, "kindPreference" | "kindPerson" | "kindTopic" | "kindNote"> = {
  preference: "kindPreference",
  person: "kindPerson",
  topic: "kindTopic",
  note: "kindNote",
};

/** What the change does, in one sentence: a merge of one memory rewrites it. */
function summary(change: ConsolidationChange) {
  const t = tr(memoryConsolidationMessages);
  if (change.action === "add") return t("summaryAdd");
  if (change.action === "remove") return t("summaryRemove");
  return change.memory_ids.length > 1 ? t("summaryMerge", { count: change.memory_ids.length }) : t("summaryRewrite");
}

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
        <SheetContent side="right" className="gap-0 p-0 sm:max-w-3xl">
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
        <span className="font-medium">{summary(change)}</span>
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
      <BeforeAfter change={change} />
      {change.reason ? <p className="text-xs text-muted-foreground">{t("why", { reason: change.reason })}</p> : null}
    </div>
  );
}

/** The memories as they are (or were, once applied) beside what the change leaves:
 * for a merge, which one is kept and which are folded into it. */
function BeforeAfter({ change }: { change: ConsolidationChange }) {
  const t = useT(memoryConsolidationMessages);
  const merging = change.action === "merge" && change.touched.length > 1;
  const result =
    change.status === "dropped" ? (
      <p className="text-muted-foreground italic">{t("afterDropped")}</p>
    ) : change.action === "remove" ? (
      <p className="text-muted-foreground italic">{t("afterRemove")}</p>
    ) : (
      <MemoryBox kind={change.kind} subject={change.subject} text={change.text ?? ""} tone="after" />
    );
  return (
    <div className="grid gap-2 pt-1 sm:grid-cols-2">
      <div className="min-w-0 space-y-1.5">
        <div className="text-xs font-medium text-muted-foreground uppercase">{t("before")}</div>
        {change.action === "add" ? (
          <p className="text-muted-foreground italic">{t("nothingBefore")}</p>
        ) : (
          change.touched.map((m, i) => (
            <Touched key={m.id} memory={m} tag={merging ? t(i === 0 ? "tagKept" : "tagFolded") : undefined} gone={change.action === "remove" || (merging && i > 0)} />
          ))
        )}
      </div>
      <div className="min-w-0 space-y-1.5">
        <div className="text-xs font-medium text-muted-foreground uppercase">{t("after")}</div>
        {result}
      </div>
    </div>
  );
}

function Touched({ memory, tag, gone }: { memory: TouchedMemory; tag?: string; gone: boolean }) {
  const t = useT(memoryConsolidationMessages);
  if (!memory.visible) {
    return <p className="rounded-md border border-dashed px-2 py-1.5 text-muted-foreground italic">{t(memory.found ? "hiddenMemory" : "missingMemory")}</p>;
  }
  return <MemoryBox kind={memory.kind ?? null} subject={memory.subject ?? null} text={memory.text ?? ""} tone={gone ? "gone" : "before"} tag={tag} />;
}

function MemoryBox({ kind, subject, text, tone, tag }: { kind: MemoryKind | null; subject: string | null; text: string; tone: "before" | "after" | "gone"; tag?: string }) {
  const kinds = useT(memoriesPageMessages);
  return (
    <div className={cn("space-y-1 rounded-md border px-2 py-1.5", tone === "after" && "border-success/40 bg-success/5", tone === "gone" && "border-destructive/30 bg-destructive/5")}>
      <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
        {kind ? <Badge variant="secondary">{kinds(KIND[kind])}</Badge> : null}
        {subject ? <span className="font-medium text-foreground">{subject}</span> : null}
        {tag ? <span>· {tag}</span> : null}
      </div>
      <p className={cn("whitespace-pre-wrap", tone === "gone" && "text-muted-foreground line-through decoration-destructive/40")}>{text}</p>
    </div>
  );
}
