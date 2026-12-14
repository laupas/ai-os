import { useQuery } from "@tanstack/react-query";
import { TriangleAlert } from "lucide-react";
import { useT } from "@/i18n/i18n";
import { gitPageMessages } from "@/i18n/messages/git-page";
import { api, type GitUncommitted } from "@/lib/api";
import { href } from "@/lib/router";
import { can, useMe } from "@/lib/use-me";

export const useUncommitted = () => {
  const { data: me } = useMe();
  return useQuery({
    queryKey: ["git-uncommitted"],
    queryFn: () => api<GitUncommitted>("GET", "/api/git/uncommitted"),
    enabled: can(me, "administer"),
    refetchInterval: 60_000,
  });
};

/** For administrators, on every page: files of the running branch that differ from its last commit, which ai-os ignores. */
export function UncommittedBanner() {
  const t = useT(gitPageMessages);
  const { data } = useUncommitted();
  if (!data?.branch || !data.edits.length) return null;
  const deleted = data.edits.filter((e) => e.status === "D").length;
  const fresh = data.edits.filter((e) => e.status === "?").length;
  const changed = data.edits.length - deleted - fresh;
  const summary = [
    deleted ? t("bannerDeleted", { count: deleted }) : null,
    changed ? t("bannerChanged", { count: changed }) : null,
    fresh ? t("bannerNew", { count: fresh }) : null,
  ]
    .filter(Boolean)
    .join(", ");
  return (
    <div role="alert" className="flex shrink-0 items-center gap-2 border-b border-destructive/40 bg-destructive/15 px-4 py-2 text-sm">
      <TriangleAlert className="size-4 shrink-0 text-destructive" />
      <span className="flex-1">{t("bannerText", { branch: data.branch, summary })}</span>
      <a className="shrink-0 font-medium underline" href={href("settings", "git")}>
        {t("bannerReview")}
      </a>
    </div>
  );
}
