import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, CheckCircle2, ChevronRight, Cloud, Fingerprint, MessageSquareLock, KeyRound, Loader2, LockKeyhole, Network, PlugZap, Plus, Save, ShieldCheck, Trash2, Users, XCircle } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ErrorBox, Loading } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CheckRow } from "@/components/ui/checkbox";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { settingsLoginMessages, type SettingsLoginKey } from "@/i18n/messages/settings-login";
import { api, isGuarded, type Settings } from "@/lib/api";
import { cn } from "@/lib/utils";

type Mode = "cloudflare" | "jwt" | "header" | "pick" | "password" | "code" | "sso" | "passkey" | "dev";

const PROXIES: Mode[] = ["cloudflare", "jwt", "header"];

type ProviderKind = "microsoft" | "google" | "oidc";
/** One single sign-on button, as `web.auth.providers` holds it. */
type Provider = { kind: ProviderKind } & Record<string, unknown>;
type Auth = Record<string, unknown> & { mode: Mode | null };

interface WebAuthState {
  auth: Auth | null;
  older_form: boolean;
  public_url: string | null;
  port: number;
  you: string;
  /** Group values each sign-in provider sent lately, by provider id. */
  seen_groups?: Record<string, string[]>;
}

interface Tried {
  ok: boolean;
  email: string | null;
  detail: string;
}

/** One field of a mode: the key in `web.auth`, and how to ask for it. */
interface FieldSpec {
  key: string;
  label: SettingsLoginKey;
  hint?: SettingsLoginKey;
  /** A literal example, shown as it is. */
  placeholder?: string;
  /** A placeholder in words, translated. */
  placeholderKey?: SettingsLoginKey;
  lines?: boolean;
}

const SESSION_DAYS: FieldSpec = { key: "session_days", label: "sessionDays", placeholder: "30", hint: "sessionDaysHint" };
const IDLE: FieldSpec = { key: "idle_minutes", label: "idle", placeholderKey: "idlePlaceholder", hint: "idleHint" };

const MODES: { mode: Exclude<Mode, "dev">; title: SettingsLoginKey; body: SettingsLoginKey; icon: typeof Cloud; fields: FieldSpec[]; warning?: SettingsLoginKey }[] = [
  {
    mode: "pick",
    title: "modePickTitle",
    body: "modePickBody",
    icon: Users,
    fields: [SESSION_DAYS, IDLE],
    warning: "modePickWarning",
  },
  {
    mode: "password",
    title: "modePasswordTitle",
    body: "modePasswordBody",
    icon: LockKeyhole,
    fields: [SESSION_DAYS, IDLE],
    warning: "modePasswordWarning",
  },
  {
    mode: "code",
    title: "modeCodeTitle",
    body: "modeCodeBody",
    icon: MessageSquareLock,
    fields: [SESSION_DAYS, IDLE],
    warning: "modeCodeWarning",
  },
  {
    mode: "sso",
    title: "modeSsoTitle",
    body: "modeSsoBody",
    icon: ShieldCheck,
    fields: [SESSION_DAYS, IDLE],
    warning: "modeSsoWarning",
  },
  {
    mode: "passkey",
    title: "modePasskeyTitle",
    body: "modePasskeyBody",
    icon: Fingerprint,
    fields: [SESSION_DAYS, IDLE],
    warning: "modePasskeyWarning",
  },
  {
    mode: "cloudflare",
    title: "modeCloudflareTitle",
    body: "modeCloudflareBody",
    icon: Cloud,
    fields: [
      { key: "team_domain", label: "teamDomain", placeholder: "example.cloudflareaccess.com", hint: "teamDomainHint" },
      { key: "audience", label: "audienceTag", hint: "audienceTagHint" },
    ],
  },
  {
    mode: "jwt",
    title: "modeJwtTitle",
    body: "modeJwtBody",
    icon: KeyRound,
    fields: [
      { key: "header", label: "tokenHeader", placeholder: "X-Auth-Request-Access-Token" },
      { key: "jwks_url", label: "jwksUrl", placeholder: "https://auth.example.com/.well-known/jwks.json" },
      { key: "issuer", label: "issuer", placeholder: "https://auth.example.com/" },
      { key: "audience", label: "audience" },
      { key: "email_claim", label: "emailClaim", placeholder: "email" },
    ],
  },
  {
    mode: "header",
    title: "modeHeaderTitle",
    body: "modeHeaderBody",
    icon: Network,
    fields: [
      { key: "header", label: "addressHeader", placeholder: "Remote-Email" },
      {
        key: "trusted_proxies",
        label: "proxyAddresses",
        lines: true,
        placeholder: "172.18.0.0/16",
        hint: "proxyAddressesHint",
      },
      {
        key: "secret_env",
        label: "secretEnv",
        placeholder: "AIOS_PROXY_SECRET",
        hint: "secretEnvHint",
      },
      { key: "secret_header", label: "secretHeader", placeholder: "X-Aios-Proxy-Secret" },
    ],
  },
];

export function LoginPanel() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["settings-web-auth"],
    queryFn: () => api<WebAuthState>("GET", "/api/settings/web-auth"),
  });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  return <LoginForm key={JSON.stringify(data)} data={data} />;
}

/** The console's own logins that can be offered side by side; the rest stand alone. */
const OWN: Mode[] = ["password", "code", "sso", "passkey"];
type SecondFactor = "totp_or_chat" | "totp" | "none";
const SECOND_FACTORS: { value: SecondFactor; label: SettingsLoginKey }[] = [
  { value: "totp_or_chat", label: "secondFactorTotpOrChat" },
  { value: "totp", label: "secondFactorTotp" },
  { value: "none", label: "secondFactorNone" },
];

/** Settings of the own logins, kept while a proxy is tried. */
const KEPT = ["providers", "password", "sso", "session_days", "idle_minutes"];

/** The own logins a setting offers, in order: `mode` first when it is one, then `logins`. */
function ownOf(a: Auth | null): Mode[] {
  if (!a) return [];
  const first = a.mode && OWN.includes(a.mode) ? [a.mode] : [];
  return [...new Set([...first, ...((a.logins as Mode[] | undefined) ?? [])])];
}

/** The second step after a login's first: the password's defaults to app or chat, single sign-on's to none. */
function secondFactorOf(a: Auth, key: "password" | "sso" = "password"): SecondFactor {
  return ((a[key] as { second_factor?: SecondFactor } | undefined)?.second_factor ?? (key === "password" ? "totp_or_chat" : "none"));
}

/** What is sent: only what is filled in, so what is left out gets its default. */
function bodyOf(auth: Auth, own: Mode[], alone: Mode | null, publicUrl: string) {
  const out: Record<string, unknown> = {};
  const spec = alone ? MODES.find((m) => m.mode === alone) : undefined;
  const fields = spec ? spec.fields : [SESSION_DAYS, IDLE];
  if (alone) out.mode = alone;
  else out.logins = own;
  for (const f of fields) {
    const v = auth[f.key];
    if (Array.isArray(v) ? v.length : typeof v === "string" ? v.trim() : v != null) out[f.key] = typeof v === "string" ? v.trim() : v;
  }
  if (!alone && own.includes("sso")) out.providers = ((auth.providers as Provider[] | undefined) ?? []).map(cleanProvider);
  if (!alone && own.includes("password") && secondFactorOf(auth) !== "totp_or_chat") out.password = { second_factor: secondFactorOf(auth) };
  if (!alone && own.includes("sso") && secondFactorOf(auth, "sso") !== "none") out.sso = { second_factor: secondFactorOf(auth, "sso") };
  if (alone && PROXIES.includes(alone) && auth.create_users === true) {
    out.create_users = true;
    out.domains = (auth.domains as string[] | undefined) ?? [];
    if (auth.default_group && auth.default_group !== "member") out.default_group = auth.default_group;
  }
  return { auth: out, public_url: publicUrl.trim() || null };
}

function LoginForm({ data }: { data: WebAuthState }) {
  const t = useT(settingsLoginMessages);
  const c = useT(commonMessages);
  const queryClient = useQueryClient();
  const initial: Auth = data.auth && data.auth.mode !== "dev" ? data.auth : { mode: null, logins: ["password"] };
  const inUse = data.auth ? ownOf(data.auth) : [];
  const [auth, setAuth] = useState<Auth>(initial);
  const [own, setOwn] = useState<Mode[]>(ownOf(initial));
  const [alone, setAlone] = useState<Mode | null>(ownOf(initial).length ? null : initial.mode);
  const [publicUrl, setPublicUrl] = useState(data.public_url ?? "");
  const [busy, setBusy] = useState<"check" | "save" | null>(null);
  const [tried, setTried] = useState<Tried | null>(null);
  const [initialBody] = useState(() => JSON.stringify(bodyOf(initial, ownOf(initial), ownOf(initial).length ? null : initial.mode, data.public_url ?? "")));
  const body = () => bodyOf(auth, own, alone, publicUrl);
  const [lastOwn, setLastOwn] = useState<Mode[]>(ownOf(initial).length ? ownOf(initial) : ["password"]);
  const dirty = data.older_form || JSON.stringify(body()) !== initialBody;
  const empty = !alone && own.length === 0;

  const set = (key: string, value: unknown) => {
    setAuth((a) => ({ ...a, [key]: value }));
    setTried(null);
  };
  const toggle = (mode: Mode) => {
    setTried(null);
    const next = own.includes(mode) ? own.filter((m) => m !== mode) : [...own, mode];
    setOwn(next);
    setLastOwn(next);
  };
  const useOwn = () => {
    setTried(null);
    setAlone(null);
    setOwn(lastOwn);
  };
  const chooseAlone = (mode: Mode) => {
    setTried(null);
    setAlone(mode);
    setOwn([]);
    // What the own logins had is kept, so going back loses nothing; the proxy's fields start fresh.
    const kept = Object.fromEntries(Object.entries(auth).filter(([k]) => KEPT.includes(k)));
    setAuth(mode === initial.mode ? { ...initial, ...kept } : { ...kept, mode });
  };
  const check = async () => {
    setBusy("check");
    try {
      setTried(await api<Tried>("POST", "/api/settings/web-auth/check", body()));
    } catch (e) {
      setTried({ ok: false, email: null, detail: (e as Error).message });
    } finally {
      setBusy(null);
    }
  };
  const save = async () => {
    setBusy("save");
    try {
      const r = await api<{ detail: string }>("PUT", "/api/settings/web-auth", body());
      void queryClient.invalidateQueries({ queryKey: ["settings-web-auth"] });
      void queryClient.invalidateQueries({ queryKey: ["restart-needed"] });
      void queryClient.invalidateQueries({ queryKey: ["settings"] });
      toast.success(t("savedRestart", { detail: r.detail }));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  if (data.auth?.mode === "dev") {
    return (
      <Card className="max-w-3xl">
        <CardHeader>
          <CardTitle>{t("consoleLogin")}</CardTitle>
          <CardDescription>{t.rich("devMode", { dev: <code>dev</code>, email: String(data.auth.dev_email) })}</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const field = (f: FieldSpec) => (
    <Label key={f.key}>
      {t(f.label)}
      {f.lines ? (
        <Textarea
          rows={3}
          className="font-mono text-xs md:text-xs"
          placeholder={f.placeholderKey ? t(f.placeholderKey) : f.placeholder}
          value={((auth[f.key] as string[] | undefined) ?? []).join("\n")}
          onChange={(e) => set(f.key, e.target.value.split("\n").map((l) => l.trim()).filter(Boolean))}
        />
      ) : (
        <Input className="font-mono" placeholder={f.placeholderKey ? t(f.placeholderKey) : f.placeholder} value={String(auth[f.key] ?? "")} onChange={(e) => set(f.key, e.target.value)} />
      )}
      {f.hint ? <Hint>{t(f.hint)}</Hint> : null}
    </Label>
  );
  // What each way of signing in asks for, shown inside its own box.
  const settingsOf = (m: Mode) => {
    const spec = MODES.find((x) => x.mode === m);
    return (
      <>
        {spec?.warning ? <p className="rounded-lg bg-warning/15 p-3 text-sm">{t(spec.warning)}</p> : null}
        {m === "password" ? (
          <Label>
            {t("secondFactor")}
            <NativeSelect value={secondFactorOf(auth)} onChange={(e) => set("password", { second_factor: e.target.value })}>
              {SECOND_FACTORS.map((f) => (
                <option key={f.value} value={f.value}>
                  {t(f.label)}
                </option>
              ))}
            </NativeSelect>
            <Hint className={secondFactorOf(auth) === "none" ? "text-destructive" : undefined}>
              {secondFactorOf(auth) === "none" ? t("secondFactorNoneWarning") : t("secondFactorHint")}
            </Hint>
          </Label>
        ) : null}
        {m === "sso" ? (
          <Label>
            {t("ssoSecondFactor")}
            <NativeSelect value={secondFactorOf(auth, "sso")} onChange={(e) => set("sso", { second_factor: e.target.value })}>
              <option value="none">{t("ssoSecondFactorNone")}</option>
              {SECOND_FACTORS.filter((f) => f.value !== "none").map((f) => (
                <option key={f.value} value={f.value}>
                  {t(f.label)}
                </option>
              ))}
            </NativeSelect>
            <Hint>{t("ssoSecondFactorHint")}</Hint>
          </Label>
        ) : null}
        {m === "sso" ? (
          <ProvidersEditor
            providers={(auth.providers as Provider[] | undefined) ?? []}
            seen={data.seen_groups ?? {}}
            onChange={(providers) => set("providers", providers)}
            callback={`${(publicUrl.trim() || window.location.origin).replace(/\/$/, "")}/api/login/sso/callback`}
          />
        ) : null}
        {!OWN.includes(m) && m !== "pick" ? (spec?.fields ?? []).map(field) : null}
        {PROXIES.includes(m) ? <NewPeople value={auth} set={set} withDomains hint={t("proxyNewPeopleHint")} /> : null}
      </>
    );
  };

  return (
    <Card className="max-w-3xl">
      <CardHeader>
        <CardTitle>{t("consoleLogin")}</CardTitle>
        <CardDescription>{t("description", { you: data.you })}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        {data.older_form ? (
          <p className="rounded-lg bg-muted/60 p-3 text-sm">
            {t.rich("olderForm", { team: <code>access_team_domain</code>, aud: <code>access_aud</code>, auth: <code>web.auth</code> })}
          </p>
        ) : null}
        {!data.auth ? <p className="rounded-lg bg-destructive/15 p-3 text-sm text-destructive">{t("noLogin")}</p> : null}

        <Section number={1} title={t("whoTitle")}>
          <div role="radiogroup" className="grid gap-3 sm:grid-cols-2">
            <Choice selected={!alone} icon={LockKeyhole} title={t("whoOwnTitle")} body={t("whoOwnBody")} onClick={useOwn} />
            <Choice selected={Boolean(alone)} icon={Network} title={t("whoOtherTitle")} body={t("whoOtherBody")} onClick={() => chooseAlone(alone ?? (data.auth && !inUse.length ? (data.auth.mode as Mode) : "cloudflare"))} />
          </div>
        </Section>

        {!alone ? (
          <>
            <Section number={2} title={t("ownLogins")} hint={t("ownLoginsHint")}>
              <div className="space-y-3">
                {MODES.filter((m) => OWN.includes(m.mode)).map((m) => (
                  <LoginBox key={m.mode} spec={m} kind="checkbox" selected={own.includes(m.mode)} inUse={inUse.includes(m.mode)} onClick={() => toggle(m.mode)}>
                    {settingsOf(m.mode)}
                  </LoginBox>
                ))}
              </div>
              {empty ? <p className="rounded-lg bg-destructive/15 p-3 text-sm text-destructive">{t("pickOne")}</p> : null}
            </Section>
            <Section number={3} title={t("sessionsTitle")} hint={t("sessionsHint")}>
              <div className="grid gap-3 sm:grid-cols-2">{[SESSION_DAYS, IDLE].map(field)}</div>
            </Section>
          </>
        ) : (
          <Section number={2} title={t("aloneLogins")} hint={t("aloneLoginsHint")}>
            <div role="radiogroup" className="space-y-3">
              {MODES.filter((m) => !OWN.includes(m.mode)).map((m) => (
                <LoginBox key={m.mode} spec={m} kind="radio" selected={alone === m.mode} inUse={!inUse.length && data.auth?.mode === m.mode} onClick={() => chooseAlone(m.mode)}>
                  {settingsOf(m.mode)}
                  {m.mode === "pick" ? <div className="grid gap-3 sm:grid-cols-2">{m.fields.map(field)}</div> : null}
                </LoginBox>
              ))}
            </div>
          </Section>
        )}

        <Section number={alone ? 3 : 4} title={t("addressTitle")}>
          <Label>
            {t("publicAddress")}
            <Input className="font-mono" placeholder="https://ai-os.example.com" value={publicUrl} onChange={(e) => setPublicUrl(e.target.value)} />
            <Hint>{t("publicAddressHint")}</Hint>
          </Label>
          <Hint>{t("portHint", { port: String(data.port) })}</Hint>
        </Section>

        <div className="flex flex-wrap items-center gap-2 border-t pt-4">
          <Button variant="outline" onClick={check} disabled={busy !== null || empty}>
            {busy === "check" ? <Loader2 className="animate-spin" /> : <PlugZap />} {t("testBrowser")}
          </Button>
          <Button onClick={save} disabled={!dirty || empty || busy !== null}>
            {busy === "save" ? <Loader2 className="animate-spin" /> : <Save />} {c("save")}
          </Button>
        </div>
        {tried ? (
          <div role="status" className={cn("flex items-start gap-2 rounded-lg p-3 text-sm", tried.ok ? "bg-success/15 text-success" : "bg-destructive/15 text-destructive")}>
            {tried.ok ? <CheckCircle2 className="mt-0.5 size-4 shrink-0" /> : <XCircle className="mt-0.5 size-4 shrink-0" />}
            <span>{tried.ok ? t("works", { detail: tried.detail }) : t("wouldNotWork", { detail: tried.detail })}</span>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

/** A numbered step of the form, with its title and what it is for. */
function Section({ number, title, hint, children }: { number: number; title: string; hint?: string; children: React.ReactNode }) {
  return (
    <section className="space-y-3">
      <div className="space-y-1">
        <h3 className="flex items-center gap-2 text-sm font-semibold">
          <span className="flex size-5 items-center justify-center rounded-full bg-primary text-[11px] text-primary-foreground">{number}</span>
          {title}
        </h3>
        {hint ? <Hint>{hint}</Hint> : null}
      </div>
      {children}
    </section>
  );
}

/** One of the two big answers to who signs people in. */
function Choice({ selected, icon: Icon, title, body, onClick }: { selected: boolean; icon: typeof Cloud; title: string; body: string; onClick: () => void }) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      onClick={onClick}
      className={cn("flex flex-col gap-1.5 rounded-lg border p-3 text-left transition-colors hover:bg-muted/50", selected && "border-primary ring-2 ring-primary/30")}
    >
      <span className="flex items-center gap-2 text-sm font-medium">
        <Icon className="size-4" /> {title}
      </span>
      <span className="text-xs text-muted-foreground">{body}</span>
    </button>
  );
}

/** One way of signing in: a box with a checkbox (combinable) or radio (stands alone) in its head, and its own settings inside once chosen. */
function LoginBox({ spec, kind, selected, inUse, onClick, children }: { spec: (typeof MODES)[number]; kind: "checkbox" | "radio"; selected: boolean; inUse: boolean; onClick: () => void; children: React.ReactNode }) {
  const t = useT(settingsLoginMessages);
  return (
    <div className={cn("rounded-lg border transition-colors", selected && "border-primary ring-1 ring-primary/30")}>
      <button type="button" role={kind} aria-checked={selected} onClick={onClick} className="flex w-full items-start gap-3 p-3 text-left hover:bg-muted/40">
        <span
          aria-hidden="true"
          className={cn(
            "mt-0.5 flex size-4 shrink-0 items-center justify-center border",
            kind === "checkbox" ? "rounded" : "rounded-full",
            selected ? "border-primary bg-primary text-primary-foreground" : "border-muted-foreground/50",
          )}
        >
          {selected ? (kind === "checkbox" ? <Check className="size-3" /> : <span className="size-1.5 rounded-full bg-primary-foreground" />) : null}
        </span>
        <span className="flex min-w-0 flex-1 flex-col gap-1">
          <span className="flex flex-wrap items-center gap-2 text-sm font-medium">
            <spec.icon className="size-4" /> {t(spec.title)}
            {inUse ? <Badge variant="secondary">{t("inUse")}</Badge> : null}
          </span>
          <span className="text-xs text-muted-foreground">{t(spec.body)}</span>
        </span>
      </button>
      {selected ? <div className="space-y-3 border-t bg-muted/20 p-3">{children}</div> : null}
    </div>
  );
}

const PROVIDER_KINDS: { kind: ProviderKind; title: string; secret: string }[] = [
  { kind: "microsoft", title: "Microsoft 365", secret: "AIOS_SSO_MICROSOFT_SECRET" },
  { kind: "google", title: "Google", secret: "AIOS_SSO_GOOGLE_SECRET" },
  { kind: "oidc", title: "OpenID Connect", secret: "AIOS_SSO_SECRET" },
];

/** What a provider's form asks for, by kind. */
const PROVIDER_FIELDS: Record<ProviderKind, FieldSpec[]> = {
  microsoft: [
    {
      key: "tenant",
      label: "tenant",
      placeholderKey: "tenantPlaceholder",
      hint: "tenantHint",
    },
    { key: "client_id", label: "appClientId", hint: "appClientIdHint" },
  ],
  google: [{ key: "client_id", label: "clientId", placeholder: "….apps.googleusercontent.com", hint: "googleClientIdHint" }],
  oidc: [
    { key: "issuer", label: "issuer", placeholder: "https://auth.example.com/application/o/ai-os/", hint: "oidcIssuerHint" },
    { key: "client_id", label: "clientId" },
  ],
};

const COMMON_FIELDS: FieldSpec[] = [
  { key: "client_secret_variable", label: "secretVariable", hint: "secretVariableHint" },
  { key: "domains", label: "onlyDomains", lines: true, placeholder: "example.com", hint: "onlyDomainsHint" },
  { key: "label", label: "buttonText", placeholder: "Microsoft", hint: "buttonTextHint" },
  { key: "id", label: "id", placeholder: "work", hint: "idHint" },
];

function cleanProvider(p: Provider): Provider {
  const out: Provider = { kind: p.kind };
  for (const [k, v] of Object.entries(p)) {
    if (k === "kind") continue;
    if (Array.isArray(v) ? v.length : typeof v === "string" ? v.trim() : v != null) out[k] = typeof v === "string" ? v.trim() : v;
  }
  return out;
}

function ProvidersEditor({ providers, seen, onChange, callback }: { providers: Provider[]; seen: Record<string, string[]>; onChange: (p: Provider[]) => void; callback: string }) {
  const t = useT(settingsLoginMessages);
  const c = useT(commonMessages);
  const update = (i: number, key: string, value: unknown) => onChange(providers.map((p, j) => (j === i ? { ...p, [key]: value } : p)));
  // Providers already set up start folded; a new one opens, to be filled in.
  const [open, setOpen] = useState<boolean[]>(() => providers.map(() => false));
  const toggle = (i: number) => setOpen((o) => providers.map((_, j) => (j === i ? !(o[j] ?? true) : (o[j] ?? true))));
  return (
    <div className="space-y-3">
      <div className="rounded-lg bg-muted/60 p-3 text-sm">
        {t("redirectRegister")}
        <code className="mt-1 block break-all font-mono text-xs">{callback}</code>
      </div>
      {providers.map((p, i) => {
        const kind = PROVIDER_KINDS.find((k) => k.kind === p.kind) ?? PROVIDER_KINDS[2];
        const expanded = open[i] ?? true;
        const summary = [p.label, p.tenant, p.issuer, ...((p.domains as string[] | undefined) ?? [])].filter((x) => typeof x === "string" && x.trim()).join(" · ");
        return (
          <div key={i} className="rounded-lg border">
            <div className="flex items-center gap-2 p-2 pl-3">
              <button type="button" aria-expanded={expanded} onClick={() => toggle(i)} className="flex min-w-0 flex-1 items-center gap-2 text-left">
                <ChevronRight className={cn("size-4 shrink-0 transition-transform", expanded && "rotate-90")} />
                <span className="text-sm font-medium">{kind.title}</span>
                {summary ? <span className="truncate text-xs text-muted-foreground">{summary}</span> : null}
              </button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  onChange(providers.filter((_, j) => j !== i));
                  setOpen((o) => o.filter((_, j) => j !== i));
                }}
              >
                <Trash2 /> {c("remove")}
              </Button>
            </div>
            {expanded ? (
              <div className="space-y-3 border-t p-3">
                {[...PROVIDER_FIELDS[p.kind], ...COMMON_FIELDS].map((f) => (
                  <Label key={f.key}>
                    {t(f.label)}
                    {f.lines ? (
                      <Textarea
                        rows={2}
                        className="font-mono text-xs md:text-xs"
                        placeholder={f.placeholderKey ? t(f.placeholderKey) : f.placeholder}
                        value={((p[f.key] as string[] | undefined) ?? []).join("\n")}
                        onChange={(e) => update(i, f.key, e.target.value.split("\n").map((l) => l.trim()).filter(Boolean))}
                      />
                    ) : (
                      <Input className="font-mono" placeholder={f.placeholderKey ? t(f.placeholderKey) : f.placeholder} value={String(p[f.key] ?? "")} onChange={(e) => update(i, f.key, e.target.value)} />
                    )}
                    {f.hint ? <Hint>{t(f.hint)}</Hint> : null}
                  </Label>
                ))}
                <GroupMap
                  provider={p}
                  seen={seen[String(p.id ?? p.kind)] ?? []}
                  set={(key, value) => update(i, key, value)}
                  patch={(values) => onChange(providers.map((x, j) => (j === i ? { ...x, ...values } : x)))}
                />
                <NewPeople
                  value={p}
                  set={(key, value) => update(i, key, value)}
                  hint={t("providerNewPeopleHint")}
                />
              </div>
            ) : null}
          </div>
        );
      })}
      <div className="flex flex-wrap gap-2">
        {PROVIDER_KINDS.map((k) => (
          <Button
            key={k.kind}
            variant="outline"
            size="sm"
            onClick={() => {
              setOpen((o) => [...providers.map((_, j) => o[j] ?? true), true]);
              onChange([...providers, { kind: k.kind, client_secret_variable: k.secret }]);
            }}
          >
            <Plus /> {k.title}
          </Button>
        ))}
      </div>
    </div>
  );
}

/** Whether, and as what, someone a login vouches for and nobody has yet becomes a user. */
function NewPeople({ value, set, hint, withDomains }: { value: Record<string, unknown>; set: (key: string, value: unknown) => void; hint: string; withDomains?: boolean }) {
  const t = useT(settingsLoginMessages);
  // Groups such a user may go into: those that chat and hold no powerful right (the server checks it again).
  const { data: settings } = useQuery({ queryKey: ["settings"], queryFn: () => api<Settings>("GET", "/api/settings") });
  const groups = (settings?.groups ?? []).filter((g) => g.permissions.includes("chat") && !isGuarded(g.permissions));
  const on = value.create_users === true;
  return (
    <div className="space-y-2 rounded-lg bg-muted/40 p-3">
      <CheckRow label={t("addNewPeople")} checked={on} onChange={(v) => set("create_users", v || undefined)} />
      <Hint>{hint}</Hint>
      {on && withDomains ? (
        <Label>
          {t("onlyDomains")}
          <Textarea
            rows={2}
            className="font-mono text-xs md:text-xs"
            placeholder="example.com"
            value={((value.domains as string[] | undefined) ?? []).join("\n")}
            onChange={(e) => set("domains", e.target.value.split("\n").map((l) => l.trim()).filter(Boolean))}
          />
          <Hint>{t("onePerLine")}</Hint>
        </Label>
      ) : null}
      {on ? (
        <Label>
          {t("theirGroup")}
          <NativeSelect className="max-w-xs" value={String(value.default_group ?? "member")} onChange={(e) => set("default_group", e.target.value === "member" ? undefined : e.target.value)}>
            {(groups.length ? groups : [{ id: "member", name: t("members") }]).map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </NativeSelect>
          <Hint>{t("theirGroupHint")}</Hint>
        </Label>
      ) : null}
    </div>
  );
}

/** Which ai-os group or team a value of the provider's groups claim puts someone in, kept in step on every
 * sign-in. Groups go to `group_map`, teams to `team_map`; a row's target is `group:<id>` or `team:<id>`. */
function GroupMap({
  provider: p,
  seen,
  set,
  patch,
}: {
  provider: Provider;
  seen: string[];
  set: (key: string, value: unknown) => void;
  patch: (values: Record<string, unknown>) => void;
}) {
  const t = useT(settingsLoginMessages);
  const c = useT(commonMessages);
  const { data: settings } = useQuery({ queryKey: ["settings"], queryFn: () => api<Settings>("GET", "/api/settings") });
  // Groups with a powerful right are never filled from a token (the server refuses them too).
  const groups = (settings?.groups ?? []).filter((g) => !isGuarded(g.permissions));
  const teams = settings?.teams ?? [];
  const map: [string, string][] = [
    ...Object.entries((p.group_map as Record<string, string> | undefined) ?? {}).map(([v, g]): [string, string] => [v, `group:${g}`]),
    ...Object.entries((p.team_map as Record<string, string> | undefined) ?? {}).map(([v, t]): [string, string] => [v, `team:${t}`]),
  ];
  const write = (entries: [string, string][]) => {
    const part = (prefix: string) => {
      const picked = entries.filter(([, target]) => target.startsWith(prefix)).map(([v, target]): [string, string] => [v, target.slice(prefix.length)]);
      return picked.length ? Object.fromEntries(picked) : undefined;
    };
    // One change for both maps: two separate ones would each start from the same provider.
    patch({ group_map: part("group:"), team_map: part("team:") });
  };
  const listId = `seen-${String(p.id ?? p.kind)}`;
  if (p.kind === "google") {
    return <Hint>{t("googleNoGroups")}</Hint>;
  }
  return (
    <div className="space-y-2 rounded-lg bg-muted/40 p-3">
      <div className="text-sm font-medium">{p.kind === "microsoft" ? t("groupsFromMicrosoft") : t("groupsFromProvider")}</div>
      <Label>
        {t("groupsClaim")}
        <Input className="max-w-xs font-mono" placeholder="groups" value={String(p.groups_claim ?? "")} onChange={(e) => set("groups_claim", e.target.value || undefined)} />
        <Hint>
          {p.kind === "microsoft" ? t("groupsClaimHintMicrosoft") : t("groupsClaimHintOther")}
        </Hint>
      </Label>
      <datalist id={listId}>
        {seen.map((v) => (
          <option key={v} value={v} />
        ))}
      </datalist>
      {map.map(([value, group], j) => (
        <div key={j} className="flex items-center gap-2">
          <Input
            className="min-w-0 flex-1 font-mono text-xs"
            list={listId}
            placeholder={t("valuePlaceholder")}
            value={value}
            onChange={(e) => write(map.map((m, k) => (k === j ? [e.target.value, m[1]] : m)))}
          />
          <span className="text-sm text-muted-foreground">{t("putsThemIn")}</span>
          <NativeSelect className="w-40" value={group} onChange={(e) => write(map.map((m, k) => (k === j ? [m[0], e.target.value] : m)))}>
            <optgroup label={t("groups")}>
              {groups.map((g) => (
                <option key={g.id} value={`group:${g.id}`}>
                  {g.name}
                </option>
              ))}
            </optgroup>
            {teams.length ? (
              <optgroup label={t("teams")}>
                {teams.map((team) => (
                  <option key={team.id} value={`team:${team.id}`}>
                    {t("teamName", { name: team.name })}
                  </option>
                ))}
              </optgroup>
            ) : null}
          </NativeSelect>
          <Button type="button" size="icon-sm" variant="ghost" aria-label={c("remove")} onClick={() => write(map.filter((_, k) => k !== j))}>
            <Trash2 />
          </Button>
        </div>
      ))}
      <Button type="button" size="sm" variant="outline" onClick={() => write([...map, [seen.find((v) => !map.some((m) => m[0] === v)) ?? "", `group:${groups[0]?.id ?? "member"}`]])}>
        <Plus /> {t("mapGroup")}
      </Button>
      <Hint>
        {seen.length ? t("seenLately", { values: seen.join(", ") }) : t("noneSeen")}
        {t("mapHint")}
      </Hint>
    </div>
  );
}
