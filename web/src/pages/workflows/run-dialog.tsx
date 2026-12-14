import { useMutation } from "@tanstack/react-query";
import { Play } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { prune, SettingsFields } from "@/components/schema-form";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { tr, useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { workflowsRunDialogMessages } from "@/i18n/messages/workflows-run-dialog";
import { api, type WorkflowRunSummary } from "@/lib/api";
import { go } from "@/lib/router";

/** Starts a workflow as the signed-in user, asking for its inputs first when it has
 * any, and opens the run. */
export function RunDialog({
  workflow,
  inputs,
  open,
  onOpenChange,
}: {
  workflow: string;
  inputs: Record<string, any>;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const t = useT(workflowsRunDialogMessages);
  const tc = useT(commonMessages);
  const [values, setValues] = useState<Record<string, unknown>>({});
  const start = useMutation({
    mutationFn: () =>
      api<{ run: WorkflowRunSummary }>("POST", `/api/workflows/${encodeURIComponent(workflow)}/runs`, { inputs: prune(values) }),
    onSuccess: ({ run }) => {
      onOpenChange(false);
      toast.success(tr(workflowsRunDialogMessages)("started"));
      go("workflows", workflow, run.id);
    },
    onError: (e) => toast.error(e.message),
  });
  const fields = Object.keys(inputs?.properties ?? {}).length > 0;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogTitle>{t("title", { workflow })}</DialogTitle>
        <DialogDescription>{t("description")}</DialogDescription>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            start.mutate();
          }}
        >
          {fields ? <SettingsFields schema={inputs} values={values} onChange={setValues} /> : <p className="text-sm text-muted-foreground">{t("noInputs")}</p>}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              {tc("cancel")}
            </Button>
            <Button type="submit" disabled={start.isPending}>
              <Play /> {t("run")}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
