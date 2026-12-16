import { useQuery } from "@tanstack/react-query";
import { FolderInput } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Input, Label, NativeSelect } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { storagePageMessages } from "@/i18n/messages/storage-page";
import { api, type ArtifactRef, type StoragesData } from "@/lib/api";

/** Keeps a copy of an artifact in a storage the user may change, so it outlives the chat's cleanup.
 * Shown only where there is such a storage (never in an embedded chat, which has none). */
export function SaveToStorage({ artifact }: { artifact: ArtifactRef }) {
  const t = useT(storagePageMessages);
  const [open, setOpen] = useState(false);
  const { data } = useQuery({
    queryKey: ["storages"],
    queryFn: () => api<StoragesData>("GET", "/api/storages"),
    retry: false,
    staleTime: 60_000,
  });
  const writable = (data?.storages ?? []).filter((s) => s.can_write);
  if (!writable.length) return null;
  return (
    <>
      <Button size="icon-sm" variant="ghost" title={t("saveToStorage")} onClick={() => setOpen(true)}>
        <FolderInput />
      </Button>
      {open ? <SaveDialog artifact={artifact} storages={writable.map((s) => ({ name: s.name, title: s.title }))} onClose={() => setOpen(false)} /> : null}
    </>
  );
}

function SaveDialog({ artifact, storages, onClose }: { artifact: ArtifactRef; storages: { name: string; title: string }[]; onClose: () => void }) {
  const t = useT(storagePageMessages);
  const [storage, setStorage] = useState(storages[0].name);
  const [folder, setFolder] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      await api("POST", `/api/storages/${encodeURIComponent(storage)}/from-artifact`, {
        artifact: artifact.id,
        path: folder.trim(),
        name: name.trim() || null,
      });
      toast.success(t("savedTo", { storage }));
      onClose();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogTitle>{t("saveToStorage")}</DialogTitle>
        <DialogDescription>{t("saveToStorageDescription")}</DialogDescription>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            void save();
          }}
        >
          <Label>
            {t("storage")}
            <NativeSelect value={storage} onChange={(e) => setStorage(e.target.value)}>
              {storages.map((s) => (
                <option key={s.name} value={s.name}>
                  {s.title}
                </option>
              ))}
            </NativeSelect>
          </Label>
          <Label>
            {t("folder")}
            <Input value={folder} onChange={(e) => setFolder(e.target.value)} placeholder={t("folderPlaceholder")} />
          </Label>
          <Label>
            {t("fileName")}
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder={artifact.title} />
          </Label>
          <Button type="submit" disabled={busy}>
            {t("saveToStorage")}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
