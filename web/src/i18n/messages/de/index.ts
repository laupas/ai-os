import type { Catalog } from "@/i18n/i18n";
import accountBox from "./account-box";
import agentHelp from "./agent-help";
import agentsPage from "./agents-page";
import aiNotice from "./ai-notice";
import aiosToolGroups from "./aios-tool-groups";
import aiosUpdatesCard from "./aios-updates-card";
import appShell from "./app-shell";
import app from "./app";
import appearancePage from "./appearance-page";
import approvalPreview from "./approval-preview";
import approvalRules from "./approval-rules";
import approvalsPage from "./approvals-page";
import audienceBadge from "./audience-badge";
import audiencePicker from "./audience-picker";
import auditPage from "./audit-page";
import budgets from "./budgets";
import chatComposer from "./chat-composer";
import chatImageFiles from "./chat-image-files";
import chatMessageViews from "./chat-message-views";
import chatPage from "./chat-page";
import cleanupCard from "./cleanup-card";
import collapsibleCard from "./collapsible-card";
import memoryConsolidation from "./memory-consolidation";
import iconsCard from "./icons-card";
import commandPalette from "./command-palette";
import common from "./common";
import configReference from "./config-reference";
import confirm from "./confirm";
import connectPage from "./connect-page";
import connectorSignInPage from "./connector-sign-in-page";
import connectorsPage from "./connectors-page";
import cronSchedule from "./cron-schedule";
import duplicateButton from "./duplicate-button";
import embedApp from "./embed-app";
import gitPage from "./git-page";
import goalsPage from "./goals-page";
import healthPage from "./health-page";
import historyButton from "./history-button";
import installedVersion from "./installed-version";
import storagePage from "./storage-page";
import knowledgePage from "./knowledge-page";
import listView from "./list-view";
import loginPage from "./login-page";
import logsPage from "./logs-page";
import memoriesPage from "./memories-page";
import memoryHelp from "./memory-help";
import renameButton from "./rename-button";
import repositoryPanel from "./repository-panel";
import restartBanner from "./restart-banner";
import restart from "./restart";
import router from "./router";
import saveBar from "./save-bar";
import scheduleBuilder from "./schedule-builder";
import schemaForm from "./schema-form";
import securityBanner from "./security-banner";
import sessionsList from "./sessions-list";
import tokensList from "./tokens-list";
import settingsTokens from "./settings-tokens";
import mcpToolPicker from "./mcp-tool-picker";
import settingsBackup from "./settings-backup";
import settingsFolders from "./settings-folders";
import settingsChannels from "./settings-channels";
import settingsClaude from "./settings-claude";
import settingsEmbeds from "./settings-embeds";
import settingsFiles from "./settings-files";
import settingsLogin from "./settings-login";
import settingsPage from "./settings-page";
import settingsPeople from "./settings-people";
import settingsRunners from "./settings-runners";
import settingsSections from "./settings-sections";
import settingsSecurity from "./settings-security";
import settingsShell from "./settings-shell";
import settingsTeams from "./settings-teams";
import settingsMail from "./settings-mail";
import settingsWebhooks from "./settings-webhooks";
import skillsPage from "./skills-page";
import storePage from "./store-page";
import storeUpdateButton from "./store-update-button";
import storeUpdatesCard from "./store-updates-card";
import theme from "./theme";
import triggersPage from "./triggers-page";
import uiHelpTip from "./ui-help-tip";
import usagePage from "./usage-page";
import useSecurity from "./use-security";
import variableFieldInput from "./variable-field-input";
import variablesPage from "./variables-page";
import voicePage from "./voice-page";
import workflowsAnswerFormat from "./workflows-answer-format";
import workflowsConditionBuilder from "./workflows-condition-builder";
import workflowsConditions from "./workflows-conditions";
import workflowsDataField from "./workflows-data-field";
import workflowsDataPaths from "./workflows-data-paths";
import workflowsRunDialog from "./workflows-run-dialog";
import workflowsRunStatusBadge from "./workflows-run-status-badge";
import workflowsRunView from "./workflows-run-view";
import workflowsStepPanel from "./workflows-step-panel";
import workflowsSteps from "./workflows-steps";
import workflowsWorkflowCanvas from "./workflows-workflow-canvas";
import workflowsWorkflowEditor from "./workflows-workflow-editor";
import workflowsWorkflowsPage from "./workflows-workflows-page";

/** Every namespace in this language: loaded as one chunk when the console needs it. */
export default {
  "account-box": accountBox,
  "agent-help": agentHelp,
  "agents-page": agentsPage,
  "ai-notice": aiNotice,
  "aios-tool-groups": aiosToolGroups,
  "aios-updates-card": aiosUpdatesCard,
  "app-shell": appShell,
  app: app,
  "appearance-page": appearancePage,
  "approval-preview": approvalPreview,
  "approval-rules": approvalRules,
  "approvals-page": approvalsPage,
  "audience-badge": audienceBadge,
  "audience-picker": audiencePicker,
  "audit-page": auditPage,
  budgets,
  "chat-composer": chatComposer,
  "chat-image-files": chatImageFiles,
  "chat-message-views": chatMessageViews,
  "chat-page": chatPage,
  "cleanup-card": cleanupCard,
  "collapsible-card": collapsibleCard,
  "memory-consolidation": memoryConsolidation,
  "icons-card": iconsCard,
  "command-palette": commandPalette,
  common: common,
  "config-reference": configReference,
  confirm: confirm,
  "connect-page": connectPage,
  "connector-sign-in-page": connectorSignInPage,
  "connectors-page": connectorsPage,
  "cron-schedule": cronSchedule,
  "duplicate-button": duplicateButton,
  "embed-app": embedApp,
  "git-page": gitPage,
  "goals-page": goalsPage,
  "health-page": healthPage,
  "history-button": historyButton,
  "installed-version": installedVersion,
  "storage-page": storagePage,
  "knowledge-page": knowledgePage,
  "list-view": listView,
  "login-page": loginPage,
  "logs-page": logsPage,
  "memories-page": memoriesPage,
  "memory-help": memoryHelp,
  "rename-button": renameButton,
  "repository-panel": repositoryPanel,
  "restart-banner": restartBanner,
  restart: restart,
  router: router,
  "save-bar": saveBar,
  "schedule-builder": scheduleBuilder,
  "schema-form": schemaForm,
  "security-banner": securityBanner,
  "sessions-list": sessionsList,
  "tokens-list": tokensList,
  "settings-tokens": settingsTokens,
  "mcp-tool-picker": mcpToolPicker,
  "settings-backup": settingsBackup,
  "settings-folders": settingsFolders,
  "settings-channels": settingsChannels,
  "settings-claude": settingsClaude,
  "settings-embeds": settingsEmbeds,
  "settings-files": settingsFiles,
  "settings-login": settingsLogin,
  "settings-page": settingsPage,
  "settings-people": settingsPeople,
  "settings-runners": settingsRunners,
  "settings-sections": settingsSections,
  "settings-security": settingsSecurity,
  "settings-shell": settingsShell,
  "settings-teams": settingsTeams,
  "settings-mail": settingsMail,
  "settings-webhooks": settingsWebhooks,
  "skills-page": skillsPage,
  "store-page": storePage,
  "store-update-button": storeUpdateButton,
  "store-updates-card": storeUpdatesCard,
  theme: theme,
  "triggers-page": triggersPage,
  "ui-help-tip": uiHelpTip,
  "usage-page": usagePage,
  "use-security": useSecurity,
  "variable-field-input": variableFieldInput,
  "variables-page": variablesPage,
  "voice-page": voicePage,
  "workflows-answer-format": workflowsAnswerFormat,
  "workflows-condition-builder": workflowsConditionBuilder,
  "workflows-conditions": workflowsConditions,
  "workflows-data-field": workflowsDataField,
  "workflows-data-paths": workflowsDataPaths,
  "workflows-run-dialog": workflowsRunDialog,
  "workflows-run-status-badge": workflowsRunStatusBadge,
  "workflows-run-view": workflowsRunView,
  "workflows-step-panel": workflowsStepPanel,
  "workflows-steps": workflowsSteps,
  "workflows-workflow-canvas": workflowsWorkflowCanvas,
  "workflows-workflow-editor": workflowsWorkflowEditor,
  "workflows-workflows-page": workflowsWorkflowsPage,
} satisfies Catalog;
