import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { useT } from "@/i18n/i18n";
import { approvalRulesMessages } from "@/i18n/messages/approval-rules";
import { api, type BatchOutcome } from "@/lib/api";

/** "Approve all / review each" over several pending approvals the caller sees
 * together. Each is still answered, checked and audited on its own on the server;
 * what is reviewed by itself (`configuration`: a configuration change, an agent's
 * question, a skill proposal) is never part of it. */
export function ApproveAllBar({
  approvals,
  onDone,
}: {
  approvals: { id: string; configuration?: boolean }[];
  /** After the server answered: what it approved (`outcome.approved_ids`). */
  onDone?: (outcome: BatchOutcome) => void;
}) {
  const t = useT(approvalRulesMessages);
  const [reviewing, setReviewing] = useState(false);
  const [busy, setBusy] = useState(false);
  const plain = approvals.filter((a) => !a.configuration);
  if (approvals.length < 2 || reviewing || !plain.length) return null;
  const approveAll = async () => {
    setBusy(true);
    try {
      // Only what may be approved together; the rest stays for review one by one.
      const ids = plain.map((a) => a.id);
      const outcome = await api<BatchOutcome>("POST", "/api/approvals/approve-all", { ids });
      toast.success(
        t("outcome", { approved: outcome.approved, left: outcome.left_for_review, skipped: outcome.skipped }),
      );
      onDone?.(outcome);
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-xl border border-warning/60 bg-warning/10 p-3 text-sm">
      <span className="font-medium">{t("waiting", { count: approvals.length })}</span>
      <Button size="sm" disabled={busy} onClick={approveAll}>
        {t("approveAll", { count: plain.length })}
      </Button>
      <Button size="sm" variant="outline" onClick={() => setReviewing(true)}>
        {t("reviewEach")}
      </Button>
      {plain.length < approvals.length ? (
        <span className="w-full text-xs text-muted-foreground">{t("configurationLeft")}</span>
      ) : null}
    </div>
  );
}
