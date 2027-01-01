import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { CheckRow } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Hint, Input, Label, NativeSelect } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { approvalRulesMessages } from "@/i18n/messages/approval-rules";
import { api, type ActivationState, type Permission } from "@/lib/api";

const HOURS = [1, 4, 8];

function useActivation() {
  return useQuery({
    queryKey: ["activation"],
    queryFn: () => api<ActivationState>("GET", "/api/me/activation"),
    staleTime: 30_000,
  });
}

/** Everything the console knows may change with the rights: asked again. */
function useRefreshRights() {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries();
}

/** The "Switch on rights" dialog on its own, for whatever opens it (a locked menu item). */
export function ActivateRightsDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const { data } = useActivation();
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        {open && data?.activatable.length ? <ActivateForm activatable={data.activatable} onDone={() => onOpenChange(false)} /> : null}
      </DialogContent>
    </Dialog>
  );
}

/** "Switch on rights…" in the account box, for whoever's groups give a powerful
 * right: which, for how long, and why (rights on demand, like PIM). */
export function ActivateRightsButton() {
  const t = useT(approvalRulesMessages);
  const { data } = useActivation();
  const [open, setOpen] = useState(false);
  // While rights are on, the banner shows them and switches them off.
  if (!data?.activatable.length || data.activation) return null;
  return (
    <>
      <Button size="sm" variant="ghost" onClick={() => setOpen(true)}>
        <ShieldCheck /> {t("activate")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          {open ? <ActivateForm activatable={data.activatable} onDone={() => setOpen(false)} /> : null}
        </DialogContent>
      </Dialog>
    </>
  );
}

function ActivateForm({ activatable, onDone }: { activatable: Permission[]; onDone: () => void }) {
  const t = useT(approvalRulesMessages);
  const refresh = useRefreshRights();
  const [chosen, setChosen] = useState<Set<Permission>>(new Set(activatable));
  const [hours, setHours] = useState(1);
  const [reason, setReason] = useState("");
  const activate = useMutation({
    mutationFn: () =>
      api("POST", "/api/me/activation", { permissions: [...chosen], hours, reason: reason.trim() }),
    onSuccess: async () => {
      toast.success(t("activated"));
      await refresh();
      onDone();
    },
    onError: (e) => toast.error(e.message),
  });
  return (
    <div className="space-y-3">
      <DialogTitle>{t("activateTitle")}</DialogTitle>
      <DialogDescription>{t("activateDescription")}</DialogDescription>
      <div>
        {activatable.map((p) => (
          <CheckRow
            key={p}
            label={<code>{p}</code>}
            checked={chosen.has(p)}
            onChange={(on) => {
              const next = new Set(chosen);
              if (on) next.add(p);
              else next.delete(p);
              setChosen(next);
            }}
          />
        ))}
      </div>
      <Label>
        {t("activateFor")}
        <NativeSelect className="w-auto" value={hours} onChange={(e) => setHours(Number(e.target.value))}>
          {HOURS.map((h) => (
            <option key={h} value={h}>
              {t("activateHours", { count: h })}
            </option>
          ))}
        </NativeSelect>
      </Label>
      <Label>
        {t("activateReason")}
        <Input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} />
        <Hint>{t("activateReasonHint")}</Hint>
      </Label>
      <div className="flex gap-2">
        <Button disabled={!chosen.size || reason.trim().length < 5 || activate.isPending} onClick={() => activate.mutate()}>
          {t("activateConfirm")}
        </Button>
        <Button variant="outline" onClick={onDone}>
          {t("cancelActivate")}
        </Button>
      </div>
    </div>
  );
}

/** While powerful rights are on: which, until when, and switching them off. Asks
 * again when they run out, so the console drops what they opened. */
export function ActivationBanner() {
  const t = useT(approvalRulesMessages);
  const { data } = useActivation();
  const refresh = useRefreshRights();
  const activation = data?.activation;
  useEffect(() => {
    if (!activation) return;
    const left = new Date(activation.ends_at).getTime() - Date.now();
    const timer = window.setTimeout(() => void refresh(), Math.max(left, 0) + 1000);
    return () => window.clearTimeout(timer);
  }, [activation, refresh]);
  const end = useMutation({
    mutationFn: () => api("DELETE", "/api/me/activation"),
    onSuccess: async () => {
      toast.success(t("switchedOff"));
      await refresh();
    },
    onError: (e) => toast.error(e.message),
  });
  if (!activation) return null;
  const time = new Date(activation.ends_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  return (
    <div className="flex flex-wrap items-center justify-center gap-2 border-b border-warning/40 bg-warning/15 px-4 py-1.5 text-sm">
      <ShieldCheck className="size-4" />
      <span>{t("activeUntil", { rights: activation.permissions.join(", "), time })}</span>
      <Button size="sm" variant="outline" disabled={end.isPending} onClick={() => end.mutate()}>
        {t("activeEnd")}
      </Button>
    </div>
  );
}
