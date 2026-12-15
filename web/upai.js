import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { beginLoad, finishLoad } from "./upai-load.js";
import { remapWidgets } from "./upai-order.js";
import { exportedPathFor, savedWorkflowPath } from "./upai-paths.js";
import { reexportAll } from "./upai-reexport.js";
import {
  allowLanPatch,
  allowRemotePatch,
  hostsPatch,
  tokenPatch,
  tokenStatus,
} from "./upai-settings.js";
import { staleCount, staleMessage } from "./upai-stale.js";
import { versionBelow, versionMismatch } from "./upai-version.js";

const EXTENSION_NAME = "unplatform-ai-provider";
const MODEL_NODE_CLASS = "UPAIModel";
const PACK_VERSION = "0.2.0";
const COMFYUI_MIN_VERSION = "0.43.0";
const EXPORT_ROUTE = "/upai/internal/export";
const CONFIG_ROUTE = "/userdata/upai%2Fconfig.json";
const HEALTH_ROUTE = "/upai/api/v1/health";
const WRAP_MARK = Symbol.for(`${EXTENSION_NAME}.wrapped`);
const ORDER_WRAP_MARK = Symbol.for(`${EXTENSION_NAME}.widgetOrder`);
const ORDERED_NODES = new Set(["UPAIMask", "UPAIModel", "UPAIOutput"]);

let toggle = null;
try {
  toggle = await import("./upai-toggle.js");
} catch (error) {
  console.warn("[upai] model toggle unavailable", errorText(error));
}

const SETTING_TOKEN = "UnplatformAI.Token";
const SETTING_ALLOW_LAN = "UnplatformAI.AllowLan";
const SETTING_ALLOW_REMOTE = "UnplatformAI.AllowRemote";
const SETTING_ALLOWED_HOSTS = "UnplatformAI.AllowedHosts";
const SETTING_MAX_RUNNING = "UnplatformAI.MaxRunning";
const SETTING_CATEGORY = ["Unplatform AI", "Server"];
const MODEL_ROUTES = [
  "/upai/api/v1/images/models",
  "/upai/api/v1/videos/models",
  "/upai/api/v1/tools/models",
];
const STALE_DEBOUNCE_MS = 2000;

let isSyncingSettings = false;
let authRequired = false;
let configWriteChain = Promise.resolve();
let storeSaveDepth = 0;
let staleTimer = null;
let staleToastShown = false;

function errorText(error) {
  return error instanceof Error ? error.message : String(error);
}

function showToast(kind, title, options = {}) {
  const body = options.description ?? "";
  try {
    const toast = app.extensionManager?.toast;
    const notify = toast?.[kind];

    if (typeof notify === "function") {
      notify.call(toast, title, options);
      return;
    }
  } catch {
    // Fall through to the console so a broken toast cannot hide the message.
  }

  console.warn(`[upai] ${title}`, body);
}

function observeSave(route) {
  const source = savedWorkflowPath(route);
  if (!source) return;

  void exportCurrentWorkflow(source);
  scheduleStaleCheck();
}

function installSaveHook() {
  let installed = false;

  if (typeof api?.fetchApi === "function" && !api.fetchApi[WRAP_MARK]) {
    const original = api.fetchApi;
    const wrapped = async function (route, options) {
      const response = await original.call(this, route, options);
      const method = String(options?.method ?? "GET").toUpperCase();

      if (method === "POST" && response?.ok && storeSaveDepth === 0) observeSave(route);
      return response;
    };

    Object.defineProperty(wrapped, WRAP_MARK, { value: true });
    api.fetchApi = wrapped;
    installed = true;
  }

  // The frontend saves through this leaf (comfyui_frontend_package 1.58.5,
  // src/scripts/api.ts:1654-1680), so wrapping it catches every save path.
  if (typeof api?.storeUserData === "function" && !api.storeUserData[WRAP_MARK]) {
    const original = api.storeUserData;
    const wrapped = async function (...args) {
      storeSaveDepth += 1;
      try {
        const response = await original.apply(this, args);
        const file = args[0];
        if (response?.ok !== false && typeof file === "string") {
          const route = file.startsWith("/userdata/") ? file : `/userdata/${file}`;
          observeSave(route);
        }
        return response;
      } finally {
        storeSaveDepth -= 1;
      }
    };

    Object.defineProperty(wrapped, WRAP_MARK, { value: true });
    api.storeUserData = wrapped;
    installed = true;
  }

  return installed || Boolean(api?.fetchApi?.[WRAP_MARK]) || Boolean(api?.storeUserData?.[WRAP_MARK]);
}

async function publishWorkflow() {
  const workflow = app.extensionManager?.workflow?.activeWorkflow;
  const source = exportedPathFor(typeof workflow?.path === "string" ? workflow.path : "");

  if (!source) {
    showToast("warning", "Unplatform AI: save the workflow first");
    return;
  }

  await exportCurrentWorkflow(source);
}

async function currentPrompt() {
  if (typeof app.graphToPrompt !== "function") {
    throw new Error("ComfyUI graphToPrompt is unavailable");
  }

  const result = await app.graphToPrompt();
  if (!result || typeof result.output !== "object" || result.output === null) {
    throw new Error("ComfyUI returned no API prompt");
  }

  return result.output;
}

async function postExport(source, prompt) {
  const response = await api.fetchApi(EXPORT_ROUTE, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      source,
      prompt,
      saved_at: Math.floor(Date.now() / 1000),
    }),
  });

  let result = null;
  try {
    result = await response.json();
  } catch {
    result = null;
  }

  if (!response.ok) {
    const serverMessage = result?.error?.message;
    const message =
      typeof serverMessage === "string"
        ? serverMessage
        : `export failed (${response.status})`;
    showToast("warning", "Unplatform AI: export failed", {
      description: message,
    });
    return;
  }

  if (result?.status === "invalid" && typeof result.status_reason === "string") {
    showToast("error", "Unplatform AI: workflow not published", {
      description: result.status_reason,
    });
  }
}

async function exportCurrentWorkflow(source) {
  try {
    await postExport(source, await currentPrompt());
  } catch (error) {
    showToast("warning", "Unplatform AI: export failed", {
      description: errorText(error),
    });
  }
}

function addPublishButton(node) {
  if (node?.constructor?.comfyClass !== MODEL_NODE_CLASS) return;
  if (node.__upaiPublishButton || typeof node.addWidget !== "function") return;

  node.addWidget("button", "Publish workflow", null, () => {
    void publishWorkflow();
  });
  node.__upaiPublishButton = true;
}

async function readServerConfig(includeToken = false) {
  const response = await api.fetchApi(CONFIG_ROUTE);
  if (response.status === 404) return {};
  if (!response.ok) {
    throw new Error(`config read failed (${response.status})`);
  }

  let body;
  try {
    body = await response.json();
  } catch {
    throw new Error("config.json is not valid JSON");
  }

  if (!body || typeof body !== "object" || Array.isArray(body)) {
    throw new Error("config.json is not a JSON object");
  }

  if (!includeToken) delete body.token;
  return body;
}

async function writeServerConfig(patch) {
  // Keep the stored token in the file. It never reaches a setting value.
  const config = { ...(await readServerConfig(true)), ...patch };
  const response = await api.fetchApi(CONFIG_ROUTE, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(config),
  });

  if (!response.ok) {
    throw new Error(`config save failed (${response.status})`);
  }
}

function saveSettings(patch) {
  if (isSyncingSettings) return Promise.resolve();

  configWriteChain = configWriteChain
    .catch(() => undefined)
    .then(() => writeServerConfig(patch))
    .then(() => {
      showToast("info", "Unplatform AI settings saved", {
        description: "Restart ComfyUI to apply them.",
      });
    })
    .catch((error) => {
      showToast("error", "Unplatform AI settings not saved", {
        description: errorText(error),
      });
    });

  return configWriteChain;
}

/** Skip the registration-time onChange call; only user edits write config. */
function persistOnChange(patchForValue) {
  return (value, oldValue) => {
    if (oldValue === undefined) return undefined;
    return saveSettings(patchForValue(value));
  };
}

async function loadHealth() {
  try {
    const response = await api.fetchApi(HEALTH_ROUTE);
    if (!response.ok) return null;
    const body = await response.json();
    if (typeof body?.auth_required === "boolean") authRequired = body.auth_required;
    return body;
  } catch {
    return null;
  }
}

function scheduleStaleCheck() {
  if (staleTimer !== null) clearTimeout(staleTimer);
  staleTimer = setTimeout(() => {
    staleTimer = null;
    void refreshStale();
  }, STALE_DEBOUNCE_MS);
}

async function refreshStale() {
  const lists = await Promise.all(
    MODEL_ROUTES.map(async (route) => {
      try {
        const response = await api.fetchApi(route);
        return response.ok ? await response.json() : null;
      } catch {
        return null;
      }
    }),
  );
  const count = staleCount(lists);

  if (count === 0) {
    staleToastShown = false;
    return;
  }
  if (staleToastShown) return;

  staleToastShown = true;
  showToast("warning", staleMessage(count), {
    description: "Re-export the workflows so the app sees the current models.",
    action: { label: "Re-export", onClick: runReexportAll },
  });
}

function runReexportAll() {
  void reexportAll({ api, app, toast: showToast });
}

/**
 * Renders the settings row button. 1.58.5 FormItem.vue forwards a function
 * setting type to CustomFormValue, which appends the returned element.
 */
function reexportButton() {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Re-export all workflows";
  button.addEventListener("click", () => runReexportAll());
  return button;
}

/**
 * Renders the write-only token row with set and clear actions.
 */
function tokenRow() {
  const row = document.createElement("div");
  const status = document.createElement("span");
  status.textContent = tokenStatus(authRequired);

  const setButton = document.createElement("button");
  setButton.type = "button";
  setButton.textContent = "Set token";
  setButton.addEventListener("click", () => {
    const value = window.prompt("New token");
    if (value === null) return;

    const patch = tokenPatch(value);
    if (Object.keys(patch).length === 0) return;

    void saveSettings(patch);
  });

  const clearButton = document.createElement("button");
  clearButton.type = "button";
  clearButton.textContent = "Clear token";
  clearButton.addEventListener("click", () => {
    void saveSettings({ token: "" });
  });

  row.append(status, setButton, clearButton);
  return row;
}

async function syncSettingsFromHealth(health) {
  const setting = app.extensionManager?.setting;
  if (!health || typeof setting?.set !== "function") return;

  isSyncingSettings = true;
  try {
    if (typeof health.lan_allowed === "boolean") {
      await setting.set(SETTING_ALLOW_LAN, health.lan_allowed);
    }
    if (Number.isInteger(health.max_running)) {
      await setting.set(SETTING_MAX_RUNNING, health.max_running);
    }
  } finally {
    isSyncingSettings = false;
  }
}

const settings = [
  {
    id: SETTING_TOKEN,
    category: SETTING_CATEGORY,
    name: "API token",
    tooltip:
      "Write-only bearer token for the pack routes. Set or clear it with the buttons. Stored in upai config.json and never logged.",
    type: tokenRow,
    defaultValue: null,
  },
  {
    id: SETTING_ALLOW_LAN,
    category: SETTING_CATEGORY,
    name: "Allow LAN clients",
    tooltip:
      "Let LAN peers reach the pack routes. Without a token this lets anyone on the network run workflows.",
    type: "boolean",
    defaultValue: false,
    onChange: persistOnChange(allowLanPatch),
  },
  {
    id: SETTING_ALLOW_REMOTE,
    category: SETTING_CATEGORY,
    name: "Allow remote clients",
    tooltip:
      "Let public peers reach the pack routes, and LAN peers when a token is set.",
    type: "boolean",
    defaultValue: false,
    onChange: persistOnChange(allowRemotePatch),
  },
  {
    id: SETTING_ALLOWED_HOSTS,
    category: SETTING_CATEGORY,
    name: "Allowed host names",
    tooltip:
      "Extra Host header names that pass the Host check, comma separated. IP literals, localhost and .local names always pass.",
    type: "string",
    defaultValue: "",
    onChange: persistOnChange(hostsPatch),
  },
  {
    id: SETTING_MAX_RUNNING,
    category: SETTING_CATEGORY,
    name: "Maximum running jobs",
    tooltip: "Pack jobs that run at the same time, from 1 to 8.",
    type: "number",
    attrs: { min: 1, max: 8, step: 1 },
    defaultValue: 1,
    onChange: persistOnChange((value) => {
      const number = Number(value);
      const clamped = Number.isFinite(number)
        ? Math.min(8, Math.max(1, Math.round(number)))
        : 1;
      return { max_running: clamped };
    }),
  },
  {
    id: "UnplatformAI.ReexportAll",
    category: ["Unplatform AI", "Workflows"],
    name: "Re-export all workflows",
    tooltip: "Export every saved workflow to the pack again, one request per file.",
    type: reexportButton,
    defaultValue: null,
  },
];

app.registerExtension({
  name: EXTENSION_NAME,
  settings,
  commands: [
    {
      id: "upai.publishWorkflow",
      label: "Unplatform: Publish workflow",
      category: "Unplatform",
      function: () => publishWorkflow(),
    },
    {
      id: "upai.reexportAll",
      label: "Unplatform: Re-export all workflows",
      category: "Unplatform",
      function: () => runReexportAll(),
    },
  ],
  beforeRegisterNodeDef(nodeType, nodeData, _app) {
    const nodeName = nodeData?.name;
    const prototype = nodeType?.prototype;
    if (!ORDERED_NODES.has(nodeName) || !prototype || prototype.onConfigure?.[ORDER_WRAP_MARK]) {
      return;
    }

    const original = prototype.onConfigure;
    const wrapped = function (info) {
      if (info && Array.isArray(info.widgets_values)) {
        info.widgets_values = remapWidgets(nodeName, info.widgets_values);
      }
      return typeof original === "function" ? original.apply(this, arguments) : undefined;
    };
    Object.defineProperty(wrapped, ORDER_WRAP_MARK, { value: true });
    prototype.onConfigure = wrapped;
  },
  nodeCreated(node) {
    addPublishButton(node);
    toggle?.attachModelToggle(node, app, showToast);
  },
  loadedGraphNode(node) {
    toggle?.attachModelToggle(node, app, showToast);
    toggle?.syncModel(node, app);
  },
  async setup() {
    if (!beginLoad(globalThis, console.error)) return;
    try {
      const isSaveHookInstalled = installSaveHook();
      console.info(
        `Unplatform AI Provider ${PACK_VERSION} loaded, save hook ${
          isSaveHookInstalled ? "installed" : "failed"
        }`,
      );

      const health = await loadHealth();
      await syncSettingsFromHealth(health);
      if (versionMismatch(health?.implementation_version, PACK_VERSION)) {
        showToast("warning", "Unplatform AI Provider changed, hard reload the page (Ctrl+Shift+R)");
      }
      if (versionBelow(health?.server_version, COMFYUI_MIN_VERSION)) {
        showToast(
          "warning",
          `ComfyUI ${health.server_version} is older than the supported ${COMFYUI_MIN_VERSION}, update ComfyUI`,
        );
      }
      await refreshStale();
    } finally {
      finishLoad(globalThis);
    }
  },
});
