import { useQueryClient } from "@tanstack/react-query";
import { Copy, Fingerprint, KeyRound, Loader2, LogIn, MessageSquareLock, ShieldCheck, Sparkles, User as UserIcon } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { api, type LoginInfo, type LoginOption, type TotpSetup } from "@/lib/api";
import { forgetPendingLogin, keepCode, keepStep, pendingCode, pendingStep, type PendingStep } from "@/lib/pending-login";
import { rememberRoute } from "@/lib/router";
import { answerWithPasskey, passkeysSupported } from "@/lib/webauthn";
import { useT } from "@/i18n/i18n";
import { loginPageMessages } from "@/i18n/messages/login-page";

/** Why a single sign-on came back without signing in, from `?login_error=`; read once and taken off the address. */
function takeLoginError(): string | null {
  const params = new URLSearchParams(window.location.search);
  const message = params.get("login_error");
  if (message) {
    params.delete("login_error");
    const rest = params.toString();
    window.history.replaceState(null, "", `${window.location.pathname}${rest ? `?${rest}` : ""}${window.location.hash}`);
  }
  return message;
}

/** A passkey: the browser lets one pick and confirm it (Touch ID, Windows Hello, a phone). No name to type. */
function PasskeyLogin({ onError }: { onError: (e: string | null) => void }) {
  const t = useT(loginPageMessages);
  const signedIn = useSignedIn();
  const [busy, setBusy] = useState(false);
  const go = async () => {
    setBusy(true);
    onError(null);
    try {
      const step = await post({ mode: "passkey" });
      const credential = await answerWithPasskey(step.options ?? {});
      await api("POST", "/api/login", { mode: "passkey", ticket: step.ticket, credential });
      await signedIn();
    } catch (e) {
      // Cancelling the browser's dialog is no error worth showing.
      if ((e as Error).name !== "NotAllowedError") onError((e as Error).message);
      setBusy(false);
    }
  };
  if (!passkeysSupported()) return <p className="text-sm text-muted-foreground">{t("passkeyUnsupported")}</p>;
  return (
    <Button variant="outline" className="w-full" disabled={busy} onClick={() => void go()}>
      {busy ? <Loader2 className="animate-spin" /> : <Fingerprint />} {t("passkeySignIn")}
    </Button>
  );
}

type Answer = {
  ok: boolean;
  pending?: boolean;
  detail?: string;
  ticket?: string;
  methods?: string[];
  sent?: boolean;
  enroll?: TotpSetup;
  recovery_codes?: string[];
  options?: Record<string, unknown>;
};

/** A second step to go on with: a single sign-on's from `?login_step=` (read once and
 * taken off the address), or one this tab had begun before the page was reloaded. */
function takeLoginStep(): PendingStep | null {
  const params = new URLSearchParams(window.location.search);
  const ticket = params.get("login_step");
  if (ticket) {
    params.delete("login_step");
    const rest = params.toString();
    window.history.replaceState(null, "", `${window.location.pathname}${rest ? `?${rest}` : ""}${window.location.hash}`);
    const step = { mode: "sso", ticket };
    keepStep(step);
    return step;
  }
  return pendingStep();
}

/** Sends one step of a sign-in; a 202 comes back as `pending`. */
function post(body: Record<string, string>) {
  return api<Answer>("POST", "/api/login", body);
}

/** The console's own login page: every way it offers, one under the other (pick a user stands alone). */
export function LoginScreen({ info }: { info: LoginInfo }) {
  const t = useT(loginPageMessages);
  const [error, setError] = useState<string | null>(takeLoginError);
  const [resumed, setResumed] = useState<PendingStep | null>(takeLoginStep);
  const endResumed = useCallback(() => {
    keepStep(null);
    setResumed(null);
  }, []);
  const logins = info.logins ?? [];
  const only = logins.length === 1 ? logins[0].mode : null;
  return (
    <div className="flex min-h-dvh items-center justify-center p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <span className="flex size-7 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Sparkles className="size-4" />
            </span>
            {t("title")}
          </CardTitle>
          <CardDescription>{only ? t(only) : t("several")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {resumed ? <ResumedStep step={resumed} onError={setError} onRestart={endResumed} /> : null}
          {resumed ? null : logins.map((option, i) => (
            <div key={option.mode} className="space-y-3">
              {i > 0 ? (
                <div className="flex items-center gap-3 text-xs text-muted-foreground">
                  <span className="h-px flex-1 bg-border" /> {t("or")} <span className="h-px flex-1 bg-border" />
                </div>
              ) : null}
              {option.mode === "pick" ? (
                <PickLogin option={option} onError={setError} />
              ) : option.mode === "sso" ? (
                <SsoLogin option={option} />
              ) : option.mode === "passkey" ? (
                <PasskeyLogin onError={setError} />
              ) : option.mode === "code" ? (
                <CodeLogin mode={only ? undefined : "code"} onError={setError} />
              ) : (
                <PasswordLogin mode={only ? undefined : "password"} onError={setError} />
              )}
            </div>
          ))}
          {error ? <p role="alert" className="text-sm text-destructive">{error}</p> : null}
        </CardContent>
      </Card>
    </div>
  );
}

/** Signed in: everything is loaded anew, now as the user. */
function useSignedIn() {
  const queryClient = useQueryClient();
  return () => {
    forgetPendingLogin();
    return queryClient.resetQueries();
  };
}

function PickLogin({ option, onError }: { option: LoginOption; onError: (e: string | null) => void }) {
  const t = useT(loginPageMessages);
  const signedIn = useSignedIn();
  const [busy, setBusy] = useState<string | null>(null);
  const pick = async (id: string) => {
    setBusy(id);
    onError(null);
    try {
      await post({ user_id: id });
      await signedIn();
    } catch (e) {
      onError((e as Error).message);
      setBusy(null);
    }
  };
  return (
    <div className="grid gap-2">
      {(option.users ?? []).map((u) => (
        <Button key={u.id} variant="outline" className="justify-start" disabled={busy !== null} onClick={() => void pick(u.id)}>
          {busy === u.id ? <Loader2 className="animate-spin" /> : <UserIcon />} {u.name}
        </Button>
      ))}
      {option.users?.length ? null : <p className="text-sm text-muted-foreground">{t("nobody")}</p>}
    </div>
  );
}

function SsoLogin({ option }: { option: LoginOption }) {
  const t = useT(loginPageMessages);
  const [busy, setBusy] = useState<string | null>(null);
  return (
    <div className="grid gap-2">
      {(option.providers ?? []).map((p) => (
        <Button key={p.id} asChild variant="outline" className="justify-start" onClick={() => {
          setBusy(p.id);
          rememberRoute();
        }}>
          <a href={`/api/login/sso/start/${encodeURIComponent(p.id)}`}>
            {busy === p.id ? <Loader2 className="animate-spin" /> : p.kind === "oidc" ? <KeyRound /> : <ProviderMark kind={p.kind} />}{" "}
            {t("signInWith", { provider: p.label })}
          </a>
        </Button>
      ))}
    </div>
  );
}

/** `mode` is sent only where more than one login is offered. */
function CodeLogin({ mode, onError }: { mode?: string; onError: (e: string | null) => void }) {
  const t = useT(loginPageMessages);
  const signedIn = useSignedIn();
  const [busy, setBusy] = useState(false);
  const [kept] = useState(() => {
    const c = pendingCode();
    return c && c.mode === mode ? c : null;
  });
  const [username, setUsername] = useState(kept?.username ?? "");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState<string | null>(kept?.sent ?? null);
  const submit = async () => {
    setBusy(true);
    onError(null);
    try {
      const r = await post({ ...(mode ? { mode } : {}), username, ...(sent ? { code } : {}) });
      if (r.pending) {
        const detail = r.detail ?? t("codeOnItsWay");
        setSent(detail);
        keepCode({ mode, username, sent: detail });
        setBusy(false);
        return;
      }
      await signedIn();
    } catch (e) {
      onError((e as Error).message);
      setBusy(false);
    }
  };
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        void submit();
      }}
    >
      <Label>
        {t("nameOrAddress")}
        <Input autoComplete="username" value={username} disabled={Boolean(sent)} onChange={(e) => setUsername(e.target.value)} />
      </Label>
      {sent ? (
        <>
          <p className="text-sm text-muted-foreground">{sent.charAt(0).toUpperCase() + sent.slice(1)}.</p>
          <Label>
            {t("codeLabel")}
            <Input autoFocus inputMode="numeric" autoComplete="one-time-code" className="font-mono tracking-widest" value={code} onChange={(e) => setCode(e.target.value)} />
          </Label>
        </>
      ) : null}
      <Button type="submit" variant={mode ? "outline" : "default"} className="w-full" disabled={busy || !username.trim() || (Boolean(sent) && !code.trim())}>
        {busy ? <Loader2 className="animate-spin" /> : <MessageSquareLock />} {sent ? t("signIn") : t("sendCode")}
      </Button>
      {sent ? (
        <Button
          type="button"
          variant="ghost"
          className="w-full"
          onClick={() => {
            keepCode(null);
            setSent(null);
            setCode("");
          }}
        >
          {t("another")}
        </Button>
      ) : null}
    </form>
  );
}

/** Name and password, then the second step the answer asks for. */
function PasswordLogin({ mode, onError }: { mode?: string; onError: (e: string | null) => void }) {
  const t = useT(loginPageMessages);
  const signedIn = useSignedIn();
  const [busy, setBusy] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [step, setStep] = useState<Answer | null>(null);
  const submit = async () => {
    setBusy(true);
    onError(null);
    try {
      const r = await post({ ...(mode ? { mode } : {}), username, password });
      setBusy(false);
      if (r.pending) {
        if (r.ticket) keepStep({ mode, ticket: r.ticket });
        setStep(r);
        return;
      }
      await signedIn();
    } catch (e) {
      onError((e as Error).message);
      setBusy(false);
    }
  };
  if (step?.ticket) {
    return (
      <SecondStep
        mode={mode}
        first={step}
        onError={onError}
        onRestart={() => {
          keepStep(null);
          setStep(null);
          setPassword("");
        }}
      />
    );
  }
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        void submit();
      }}
    >
      <Label>
        {t("nameOrAddress")}
        <Input autoFocus autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} />
      </Label>
      <Label>
        {t("passwordLabel")}
        <Input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
      </Label>
      <Button type="submit" className="w-full" disabled={busy || !username.trim() || !password}>
        {busy ? <Loader2 className="animate-spin" /> : <LogIn />} {t("signIn")}
      </Button>
    </form>
  );
}

/** A second step begun elsewhere (the provider's sign-in came back asking for one, or
 * the page was reloaded halfway): asks the server what it wants, then goes on there. */
function ResumedStep({ step, onError, onRestart }: { step: PendingStep; onError: (e: string | null) => void; onRestart: () => void }) {
  const signedIn = useSignedIn();
  const [first, setFirst] = useState<Answer | null>(null);
  const { mode, ticket } = step;
  useEffect(() => {
    post({ ...(mode ? { mode } : {}), ticket, method: "status" })
      // A step already passed (the app set up, its recovery codes shown) just signs in.
      .then((r) => (r.pending ? setFirst(r) : signedIn()))
      .catch((e: Error) => {
        onError(e.message);
        onRestart();
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- asked once per ticket
  }, [mode, ticket, onError, onRestart]);
  if (!first) return <Loader2 className="mx-auto animate-spin" />;
  return <SecondStep mode={mode} first={first} kept={step} onError={onError} onRestart={onRestart} />;
}

type Method = "totp" | "chat" | "recovery" | "enroll";

/** After the password: a code from the app, the chat or a recovery code; or the app set up right here. */
function SecondStep({ mode, first, kept, onError, onRestart }: { mode?: string; first: Answer; kept?: PendingStep; onError: (e: string | null) => void; onRestart: () => void }) {
  const t = useT(loginPageMessages);
  const signedIn = useSignedIn();
  const methods = (first.methods ?? []) as Method[];
  const keptMethod = methods.find((m) => m === kept?.method);
  const [method, setMethod] = useState<Method>(keptMethod ?? (methods.includes("enroll") ? "enroll" : methods.includes("totp") ? "totp" : "chat"));
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(Boolean(keptMethod === "chat" && kept?.sent));
  const ticket = first.ticket ?? "";
  // What is on screen, so a reload (a phone switching to the chat app) comes back here.
  useEffect(() => {
    if (ticket) keepStep({ mode, ticket, method, sent });
  }, [mode, ticket, method, sent]);
  const [recovery, setRecovery] = useState<string[] | null>(null);
  const send = async (body: Record<string, string>) => {
    setBusy(true);
    onError(null);
    try {
      const r = await post({ ...(mode ? { mode } : {}), ticket, ...body });
      setBusy(false);
      if (r.recovery_codes) setRecovery(r.recovery_codes);
      else if (r.sent) setSent(true);
      else if (!r.pending) await signedIn();
    } catch (e) {
      onError((e as Error).message);
      setBusy(false);
    }
  };

  if (recovery) {
    return (
      <div className="space-y-3">
        <p className="text-sm">{t("recoveryShown")}</p>
        <ul className="grid grid-cols-2 gap-1 rounded-lg bg-muted/60 p-3 font-mono text-sm">
          {recovery.map((c) => (
            <li key={c}>{c}</li>
          ))}
        </ul>
        <Button
          variant="outline"
          className="w-full"
          onClick={() => {
            void navigator.clipboard?.writeText(recovery.join("\n"));
          }}
        >
          <Copy /> {t("copy")}
        </Button>
        <Button className="w-full" disabled={busy} onClick={() => void send({ method: "done" })}>
          {busy ? <Loader2 className="animate-spin" /> : <LogIn />} {t("savedThem")}
        </Button>
      </div>
    );
  }

  const asks = method === "chat" && !sent;
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        void send(asks ? { method } : { method, code });
      }}
    >
      {method === "enroll" && first.enroll ? (
        <div className="space-y-2">
          <p className="text-sm">{t("enroll")}</p>
          <img src={first.enroll.qr} alt={t("qrAlt")} className="mx-auto size-44 rounded bg-white p-1" />
          <p className="text-xs text-muted-foreground">
            {t("enrollKey")} <code className="break-all font-mono">{first.enroll.secret}</code>
          </p>
        </div>
      ) : (
        <p className="text-sm">{method === "totp" ? t("totp") : method === "recovery" ? t("recovery") : sent ? t("chatSent") : t("chat")}</p>
      )}
      {asks ? null : (
        <Label>
          {method === "recovery" ? t("recoveryLabel") : t("codeLabel")}
          <Input
            autoFocus
            inputMode={method === "recovery" ? "text" : "numeric"}
            autoComplete="one-time-code"
            className="font-mono tracking-widest"
            value={code}
            onChange={(e) => setCode(e.target.value)}
          />
        </Label>
      )}
      <Button type="submit" className="w-full" disabled={busy || (!asks && !code.trim())}>
        {busy ? <Loader2 className="animate-spin" /> : asks ? <MessageSquareLock /> : <ShieldCheck />} {asks ? t("sendCode") : t("confirm")}
      </Button>
      <div className="flex flex-wrap justify-center gap-x-3 text-xs">
        {methods
          .filter((m) => m !== method && m !== "enroll")
          .map((m) => (
            <button
              key={m}
              type="button"
              className="text-muted-foreground underline-offset-2 hover:underline"
              onClick={() => {
                setMethod(m);
                setCode("");
                onError(null);
              }}
            >
              {m === "totp" ? t("useTotp") : m === "chat" ? t("useChat") : t("useRecovery")}
            </button>
          ))}
        <button type="button" className="text-muted-foreground underline-offset-2 hover:underline" onClick={onRestart}>
          {t("startAgain")}
        </button>
      </div>
    </form>
  );
}

/** Microsoft's four squares or Google's G, drawn small, so the buttons look like what people know. */
function ProviderMark({ kind }: { kind: "microsoft" | "google" }) {
  if (kind === "microsoft") {
    return (
      <svg viewBox="0 0 16 16" aria-hidden="true" className="size-4">
        <rect x="0" y="0" width="7.5" height="7.5" fill="#F25022" />
        <rect x="8.5" y="0" width="7.5" height="7.5" fill="#7FBA00" />
        <rect x="0" y="8.5" width="7.5" height="7.5" fill="#00A4EF" />
        <rect x="8.5" y="8.5" width="7.5" height="7.5" fill="#FFB900" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 48 48" aria-hidden="true" className="size-4">
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z" />
      <path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" />
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z" />
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z" />
    </svg>
  );
}
