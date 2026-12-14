import { CopyPlus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Hint, Input, Label } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { duplicateButtonMessages } from "@/i18n/messages/duplicate-button";

const NAME = /^[a-z][a-z0-9_-]{0,40}$/;

/** Makes a copy of an agent or a skill under a new name, through the same create
 * call as a new one, so every check of a save applies. */
export function DuplicateButton({
  what,
  original,
  create,
  onDone,
}: {
  what: string;
  original: string;
  create: (name: string) => Promise<unknown>;
  onDone?: (name: string) => void;
}) {
  const t = useT(duplicateButtonMessages);
  const common = useT(commonMessages);
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    const chosen = name.trim();
    if (!NAME.test(chosen)) return toast.error(t("badName"));
    setBusy(true);
    try {
      await create(chosen);
      toast.success(t("copied", { name: chosen, original }));
      setOpen(false);
      onDone?.(chosen);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <Button
        type="button"
        size="sm"
        variant="outline"
        onClick={() => {
          setName(`${original}-copy`);
          setOpen(true);
        }}
      >
        <CopyPlus /> {common("duplicate")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-md">
          <form
            className="grid gap-4"
            onSubmit={(e) => {
              e.preventDefault();
              void submit();
            }}
          >
            <div className="space-y-1">
              <DialogTitle>{t("title", { original })}</DialogTitle>
              <DialogDescription>
                {t("description", { what, original })}
              </DialogDescription>
            </div>
            <Label>
              {common("name")}
              <Input value={name} onChange={(e) => setName(e.target.value)} autoFocus spellCheck={false} />
              <Hint>{t("nameHint")}</Hint>
            </Label>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setOpen(false)}>
                {common("cancel")}
              </Button>
              <Button type="submit" disabled={busy}>
                <CopyPlus /> {busy ? t("copying") : common("duplicate")}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}
