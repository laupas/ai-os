import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, PencilLine } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Hint, Input, Label } from "@/components/ui/input";
import { api } from "@/lib/api";

export type RenameKind = "agent" | "skill" | "connector" | "webhook" | "workflow";

interface RenameReport {
  uses: string[];
  mentions: string[];
}

const RULE: Record<RenameKind, { pattern: string; hint: string }> = {
  agent: { pattern: "[a-z][a-z0-9-]{0,40}", hint: "Lower-case letters, digits and dashes." },
  skill: { pattern: "[a-z][a-z0-9-]{0,40}", hint: "Lower-case letters, digits and dashes." },
  connector: { pattern: "[a-z][a-z0-9_\\-]{0,40}", hint: "Lower-case letters, digits, dashes and _." },
  webhook: { pattern: "[a-z][a-z0-9-]*", hint: "Lower-case letters, digits and dashes." },
  workflow: { pattern: "[a-z0-9][a-z0-9_\\-]{0,63}", hint: "Lower-case letters, digits, dashes and _." },
};

/** Renames something whose name is its id, with everything that refers to it, in
 * one commit; first says what that is, and which text only mentions the old name. */
export function RenameButton({
  kind,
  name,
  onRenamed,
  size = "sm",
}: {
  kind: RenameKind;
  name: string;
  onRenamed: (name: string) => void;
  size?: "sm" | "icon";
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button type="button" size={size} variant="ghost" onClick={() => setOpen(true)} title={`Rename this ${kind}`} aria-label={`Rename ${name}`}>
        <PencilLine /> {size === "sm" ? "Rename" : null}
      </Button>
      {open ? <RenameDialog kind={kind} name={name} onClose={() => setOpen(false)} onRenamed={onRenamed} /> : null}
    </>
  );
}

function RenameDialog({ kind, name, onClose, onRenamed }: { kind: RenameKind; name: string; onClose: () => void; onRenamed: (name: string) => void }) {
  const queryClient = useQueryClient();
  const [value, setValue] = useState(name);
  const path = `/api/rename/${kind}/${encodeURIComponent(name)}`;
  const { data, error } = useQuery({ queryKey: ["rename", kind, name], queryFn: () => api<RenameReport>("GET", path) });
  const rename = useMutation({
    mutationFn: () => api<RenameReport & { name: string }>("POST", path, { name: value.trim() }),
    onSuccess: (result) => {
      toast.success(`Renamed to ${result.name}.`);
      void queryClient.invalidateQueries();
      onClose();
      onRenamed(result.name);
    },
    onError: (e) => toast.error(e.message),
  });
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogTitle>Rename {name}</DialogTitle>
        <DialogDescription>Everything that refers to it by name changes with it, in one commit.</DialogDescription>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            rename.mutate();
          }}
        >
          <Label>
            New name
            <Input autoFocus required pattern={RULE[kind].pattern} value={value} onChange={(e) => setValue(e.target.value)} />
            <Hint>{RULE[kind].hint}</Hint>
          </Label>
          {error ? <p className="text-sm text-destructive">{(error as Error).message}</p> : null}
          {data ? (
            <div className="space-y-3 text-sm">
              <div>
                <div className="font-medium">Changes with it</div>
                {data.uses.length ? (
                  <ul className="list-disc pl-5 text-muted-foreground">
                    {data.uses.map((u) => (
                      <li key={u}>{u}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-muted-foreground">Nothing else refers to it.</p>
                )}
              </div>
              {data.mentions.length ? (
                <div>
                  <div className="font-medium">Only mentioned in text, change it yourself</div>
                  <ul className="list-disc pl-5 text-muted-foreground">
                    {data.mentions.map((m) => (
                      <li key={m}>{m}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </div>
          ) : !error ? (
            <Loader2 className="size-4 animate-spin" />
          ) : null}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={rename.isPending || !data || value.trim() === name}>
              {rename.isPending ? <Loader2 className="animate-spin" /> : null} Rename
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
