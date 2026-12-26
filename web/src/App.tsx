import { AppShell, useNav } from "@/components/app-shell";
import { ErrorBox, Loading } from "@/components/page";
import { lazy, Suspense, useEffect } from "react";
import { restoreRoute, useRoute } from "@/lib/router";
import { loadAccountAppearance } from "@/lib/theme";
import { applyAccountLanguage } from "@/lib/language";
import { useLogin } from "@/lib/use-login";
import { useMe } from "@/lib/use-me";
import { useT } from "@/i18n/i18n";
import { appMessages } from "@/i18n/messages/app";
import { AgentsPage } from "@/pages/agents-page";
import { AppearancePage } from "@/pages/appearance-page";
import { ApprovalsPage } from "@/pages/approvals-page";
import { AuditPage } from "@/pages/audit-page";
import { ChatPage } from "@/pages/chat/chat-page";
import { ConnectPage } from "@/pages/connect-page";
import { ConnectorSignInPage } from "@/pages/connector-sign-in-page";
import { ConnectorsPage, useSignInResult } from "@/pages/connectors-page";
import { StoragePage } from "@/pages/storage/storage-page";
import { HealthPage } from "@/pages/health-page";
import { KnowledgePage } from "@/pages/knowledge-page";
import { LoginScreen } from "@/pages/login-page";
import { LogsPage } from "@/pages/logs-page";
import { GoalsPage } from "@/pages/goals/goals-page";
import { MemoriesPage } from "@/pages/memories-page";
import { TriggersPage } from "@/pages/triggers-page";
import { UsagePage } from "@/pages/usage-page";
import { SettingsPage } from "@/pages/settings-page";
import { StorePage } from "@/pages/store-page";
import { VariablesPage } from "@/pages/variables-page";
import { SkillsPage } from "@/pages/skills-page";

// The canvas (React Flow) is loaded only when the page is opened.
const WorkflowsPage = lazy(() => import("@/pages/workflows/workflows-page").then((m) => ({ default: m.WorkflowsPage })));

export function App() {
  const t = useT(appMessages);
  const me = useMe();
  const email = me.data?.email;
  useEffect(() => {
    if (me.data) applyAccountLanguage(me.data);
  }, [me.data]);
  useEffect(() => {
    if (!email) return;
    void loadAccountAppearance();
    restoreRoute();
  }, [email]);
  const [route = "chat", routeArg, routeRest] = useRoute();
  useSignInResult();
  // Git moved into Settings; an old #/git link still lands there.
  // Voice is a mode of the chat; #/voice, where the installed app starts, opens a new one in it.
  const [page, arg] = route === "git" ? ["settings", "git"] : route === "voice" ? ["chat", "new"] : [route, routeArg];
  // Appearance is everyone's, reached from the account box rather than the menu.
  const allowed = [...useNav().map((n) => n.id), "appearance"];
  // Not signed in: the console's own login page, if it has one.
  const login = useLogin(Boolean(me.error));
  if (me.isLoading || (me.error && login.isLoading)) return <Loading />;
  if (me.error && login.data?.mode) return <LoginScreen info={login.data} />;
  if (me.error) {
    return (
      <div className="flex h-dvh items-center justify-center p-6">
        <div className="max-w-sm space-y-2 text-center">
          <h1 className="text-lg font-semibold">{t("notSignedIn")}</h1>
          <ErrorBox error={me.error} />
        </div>
      </div>
    );
  }
  // An embedded chat's sign-in, in a window of its own: no menu around it.
  if (page === "connect") return <ConnectPage embed={arg} handoff={routeRest} />;
  // An agent's sign-in link: straight on to the connector's sign-in, no menu around it.
  if (page === "sign-in") return <ConnectorSignInPage connector={arg} conversation={routeRest} />;
  const current = allowed.includes(page) ? page : "chat";
  const body = {
    chat: <ChatPage id={arg} talk={route === "voice"} />,
    approvals: <ApprovalsPage />,
    goals: <GoalsPage id={arg} />,
    triggers: <TriggersPage />,
    workflows: (
      <Suspense fallback={<Loading />}>
        <WorkflowsPage name={arg} run={routeRest} />
      </Suspense>
    ),
    memories: <MemoriesPage />,
    storage: <StoragePage storage={arg} />,
    agents: <AgentsPage name={arg} />,
    skills: <SkillsPage />,
    knowledge: <KnowledgePage />,
    connectors: <ConnectorsPage />,
    store: <StorePage />,
    variables: <VariablesPage />,
    usage: <UsagePage />,
    audit: <AuditPage />,
    logs: <LogsPage />,
    health: <HealthPage />,
    settings: <SettingsPage tab={arg} />,
    appearance: <AppearancePage />,
  }[current];
  // In a chat thread the composer takes the bottom of a phone's screen, not the tab bar.
  return (
    <AppShell current={current} hideTabBar={current === "chat" && Boolean(arg)}>
      {body}
    </AppShell>
  );
}
