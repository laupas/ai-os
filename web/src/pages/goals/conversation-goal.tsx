import { useQueryClient } from "@tanstack/react-query";
import { Target } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { api } from "@/lib/api";
import { href } from "@/lib/router";
import { useGoals } from "@/lib/use-goals";
import { cn } from "@/lib/utils";
import { useT } from "@/i18n/i18n";
import { goalsPageMessages } from "@/i18n/messages/goals-page";

/** The goal a conversation belongs to, as a link, and the button that attaches it
 * to one (or takes it off). Only a participant may; the server says so otherwise. */
export function ConversationGoal({ id, goalId }: { id: string; goalId: string | null | undefined }) {
  const t = useT(goalsPageMessages);
  const queryClient = useQueryClient();
  const { data } = useGoals(true);
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState(goalId ?? null);
  const goal = data?.goals.find((g) => g.id === current);
  const choices = (data?.goals ?? []).filter((g) => g.may_change && (g.id === current || (g.state !== "done" && g.state !== "dropped")));
  const attach = async (goal_id: string | null) => {
    try {
      await api("PUT", `/api/conversations/${encodeURIComponent(id)}/goal`, { goal_id });
      setCurrent(goal_id);
      setOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["conversations"] });
      void queryClient.invalidateQueries({ queryKey: ["goals"] });
      toast.success(goal_id ? t("attached") : t("detached"));
    } catch (error) {
      toast.error((error as Error).message);
    }
  };
  return (
    <>
      {current ? (
        <a href={href("goals", current)} className="hidden max-w-48 sm:block" title={t("belongsToGoal", { title: goal?.title ?? current })}>
          <Badge variant="outline" className="max-w-full gap-1 font-normal">
            <Target className="size-3 shrink-0" />
            <span className="truncate">{goal?.title ?? t("goal")}</span>
          </Badge>
        </a>
      ) : null}
      <Button
        variant="ghost"
        size="icon"
        className={cn(current && "text-primary")}
        onClick={() => setOpen(true)}
        aria-label={t("attachToGoal")}
        title={current ? t("belongsToGoal", { title: goal?.title ?? current }) : t("attachToGoal")}
      >
        <Target />
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-md">
          <DialogTitle>{t("attachToGoal")}</DialogTitle>
          <DialogDescription>{t("attachDescription")}</DialogDescription>
          <div className="max-h-80 space-y-1 overflow-y-auto">
            {choices.map((g) => (
              <Button key={g.id} variant={g.id === current ? "secondary" : "ghost"} className="w-full justify-start" onClick={() => attach(g.id)}>
                <Target />
                <span className="truncate">{g.title}</span>
                <span className="ml-auto text-xs text-muted-foreground">{g.owner_name}</span>
              </Button>
            ))}
            {current ? (
              <Button variant="ghost" className="w-full justify-start text-muted-foreground" onClick={() => attach(null)}>
                {t("noGoal")}
              </Button>
            ) : null}
            {!choices.length && !current ? <p className="text-sm text-muted-foreground">{t("noGoals")}</p> : null}
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
