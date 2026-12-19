import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Label, NativeSelect } from "@/components/ui/input";
import { SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { api, type Goal, type GoalOwnerChoice } from "@/lib/api";
import { go } from "@/lib/router";
import { useT } from "@/i18n/i18n";
import { goalsPageMessages } from "@/i18n/messages/goals-page";
import { bodyOf, fieldsOf, GoalFields } from "./goal-fields";

/** A new goal, for the caller, a team of theirs, or (approvers) anyone. */
export function GoalForm({ owners, onDone }: { owners: GoalOwnerChoice[]; onDone: () => void }) {
  const t = useT(goalsPageMessages);
  const queryClient = useQueryClient();
  const [values, setValues] = useState(fieldsOf());
  const [owner, setOwner] = useState("");
  const [busy, setBusy] = useState(false);
  const create = async () => {
    setBusy(true);
    try {
      // A goal waiting on something starts as waiting (the server decides).
      const goal = await api<Goal>("POST", "/api/goals", { ...bodyOf(values), owner });
      void queryClient.invalidateQueries({ queryKey: ["goals"] });
      toast.success(t("created"));
      onDone();
      go("goals", goal.id);
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <SheetHeader className="border-b">
        <SheetTitle>{t("newGoal")}</SheetTitle>
        <SheetDescription>{t("description")}</SheetDescription>
      </SheetHeader>
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {owners.length > 1 ? (
          <div className="space-y-1.5">
            <Label htmlFor="goal-owner">{t("owner")}</Label>
            <NativeSelect id="goal-owner" value={owner} onChange={(e) => setOwner(e.target.value)}>
              {owners.map((o) => (
                <option key={o.key} value={o.key}>
                  {o.kind === "me" ? `${t("me")} (${o.label})` : o.label}
                </option>
              ))}
            </NativeSelect>
          </div>
        ) : null}
        <GoalFields values={values} onChange={setValues} />
      </div>
      <div className="flex justify-end gap-2 border-t p-4">
        <Button onClick={create} disabled={busy || !values.title.trim()}>
          {t("create")}
        </Button>
      </div>
    </>
  );
}
