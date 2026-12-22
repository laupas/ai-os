import { useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Loader2, LogOut, Monitor, Moon, Sun, UserCog } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Hint, Input, Label } from "@/components/ui/input";
import { SessionsList } from "@/components/sessions-list";
import { OwnTokens } from "@/components/own-tokens";
import { OwnAuthenticator } from "@/components/own-authenticator";
import { OwnPasskeys } from "@/components/own-passkeys";
import { ActivateRightsButton } from "@/components/rights-activation";
import { useAiosUpdates } from "@/components/aios-updates-card";
import { useT } from "@/i18n/i18n";
import { accountBoxMessages } from "@/i18n/messages/account-box";
import { api, type Me, type PasswordState } from "@/lib/api";
import { useTheme, type Theme } from "@/lib/theme";
import { href } from "@/lib/router";
import { useLogin } from "@/lib/use-login";
import { cn } from "@/lib/utils";
import { can } from "@/lib/use-me";

/** Who is signed in; with the console's own login, also signing out and (password) changing one's password. */
export function AccountBox({ me }: { me: Me }) {
  const t = useT(accountBoxMessages);
  const queryClient = useQueryClient();
  const { data: login } = useLogin();
  const [changing, setChanging] = useState(false);
  const [browsers, setBrowsers] = useState(false);
  const { data: updates } = useAiosUpdates(can(me, "administer"));
  const hasPassword = Boolean(login?.logins?.some((l) => l.mode === "password"));
  // An authenticator app counts where any login asks for a second step after its first.
  const hasApp = Boolean(login?.logins?.some((l) => l.second_factor && l.second_factor !== "none"));
  const hasPasskey = Boolean(login?.logins?.some((l) => l.mode === "passkey"));
  const signOut = async () => {
    await api("POST", "/api/logout");
    await queryClient.resetQueries();
  };
  return (
    <div className="space-y-2">
      <div>
        <div className="font-medium text-foreground">{me.name}</div>
        <div className="truncate">{me.email}</div>
      </div>
      <div className="flex items-center gap-1">
        <div className="flex-1">
          <ThemeSwitch />
        </div>
        <Button size="icon-sm" variant="ghost" asChild>
          <a href={href("appearance")} aria-label={t("appearanceLink")} title={t("appearanceLinkTitle")}>
            <UserCog />
          </a>
        </Button>
      </div>
      <ActivateRightsButton />
      {login?.mode ? (
        <div className="flex flex-wrap gap-1">
          {hasPassword || hasApp || hasPasskey ? (
            <Button size="sm" variant="ghost" onClick={() => setChanging(true)}>
              <KeyRound /> {t("signInSettings")}
            </Button>
          ) : null}
          <Button size="sm" variant="ghost" onClick={() => setBrowsers(true)}>
            <Monitor /> {t("browsers")}
          </Button>
          <Button size="sm" variant="ghost" onClick={() => void signOut()}>
            <LogOut /> {t("signOut")}
          </Button>
        </div>
      ) : null}
      <div className="text-[11px]" title={t("versionTitle")}>
        ai-os {me.version}
        {updates?.last?.newer ? (
          <a href={href("settings", "updates")} className="ml-1.5 rounded bg-warning/20 px-1.5 py-0.5 font-medium text-foreground hover:bg-warning/30">
            {t("available", { version: updates.last.latest })}
          </a>
        ) : null}
      </div>
      <Dialog open={browsers} onOpenChange={setBrowsers}>
        <DialogContent className="max-h-[90dvh] overflow-y-auto">
          <DialogTitle>{t("browsersTitle")}</DialogTitle>
          <DialogDescription>{t("browsersDescription")}</DialogDescription>
          {browsers ? (
            <div className="space-y-4">
              <SessionsList />
              <OwnTokens />
            </div>
          ) : null}
        </DialogContent>
      </Dialog>
      <Dialog open={changing} onOpenChange={setChanging}>
        <DialogContent className="max-h-[90dvh] overflow-y-auto">
          {changing ? (
            <>
              {hasPassword ? <OwnPasswordForm onDone={() => setChanging(false)} /> : <DialogTitle>{t("signInSettings")}</DialogTitle>}
              {hasApp ? <OwnAuthenticator /> : null}
              {hasPasskey ? <OwnPasskeys /> : null}
            </>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}

const THEMES: { value: Theme; label: "themeSystem" | "themeLight" | "themeDark"; icon: typeof Sun }[] = [
  { value: "system", label: "themeSystem", icon: Monitor },
  { value: "light", label: "themeLight", icon: Sun },
  { value: "dark", label: "themeDark", icon: Moon },
];

/** Light, dark or like the device; kept with the account. */
function ThemeSwitch() {
  const t = useT(accountBoxMessages);
  const [theme, setTheme] = useTheme();
  return (
    <div role="radiogroup" aria-label={t("appearance")} className="flex gap-0.5 rounded-lg bg-muted p-0.5">
      {THEMES.map(({ value, label, icon: Icon }) => (
        <button
          key={value}
          role="radio"
          aria-checked={theme === value}
          aria-label={t(label)}
          title={t(label)}
          onClick={() => setTheme(value)}
          className={cn(
            "flex h-7 flex-1 items-center justify-center rounded-md text-muted-foreground transition-colors hover:text-foreground pointer-coarse:h-10",
            theme === value && "bg-background text-foreground shadow-xs",
          )}
        >
          <Icon className="size-3.5" />
        </button>
      ))}
    </div>
  );
}

function OwnPasswordForm({ onDone }: { onDone: () => void }) {
  const t = useT(accountBoxMessages);
  const { data } = useQuery({ queryKey: ["passwords"], queryFn: () => api<PasswordState>("GET", "/api/passwords") });
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      await api("PUT", "/api/me/password", { password, current: current || null });
      toast.success(t("passwordChanged"));
      onDone();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <DialogTitle>{t("changeTitle")}</DialogTitle>
      <DialogDescription>{t("changeDescription")}</DialogDescription>
      {data?.mine ? (
        <Label>
          {t("currentPassword")}
          <Input type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
        </Label>
      ) : null}
      <Label>
        {t("newPassword")}
        <Input type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
      </Label>
      <Label>
        {t("again")}
        <Input type="password" autoComplete="new-password" value={again} onChange={(e) => setAgain(e.target.value)} />
        {again && again !== password ? <Hint className="text-destructive">{t("notSame")}</Hint> : null}
      </Label>
      <Button type="submit" disabled={busy || password.length < 8 || password !== again}>
        {busy ? <Loader2 className="animate-spin" /> : null} {t("change")}
      </Button>
    </form>
  );
}
