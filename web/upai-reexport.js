export const EXPORT_ROUTE = "/upai/internal/export";
export const WORKFLOW_DIR = "workflows";

let isRunning = false;

export function workflowPaths(entries) {
  const paths = [];

  for (const entry of Array.isArray(entries) ? entries : []) {
    let path = entry?.path;
    if (typeof path !== "string" || !path.endsWith(".json")) continue;

    if (path.startsWith(`${WORKFLOW_DIR}/`)) path = path.slice(WORKFLOW_DIR.length + 1);
    if (path) paths.push(path);
  }

  return paths.sort();
}

export function exportSummary({ exported, invalid, failed }) {
  return `Exported ${exported}, invalid ${invalid}, failed ${failed}`;
}

export function exportRequest(source, prompt, savedAtMs) {
  return { source, prompt, saved_at: Math.floor(savedAtMs / 1000) };
}

async function listWorkflows(api) {
  if (typeof api?.listUserDataFullInfo === "function") {
    return workflowPaths(await api.listUserDataFullInfo(WORKFLOW_DIR));
  }

  // comfyui_frontend_package 1.58.5 api.ts:1739-1751 calls this exact route.
  const response = await api.fetchApi(
    `/userdata?dir=${WORKFLOW_DIR}&recurse=true&split=false&full_info=true`,
  );
  if (!response.ok) throw new Error(`workflow list failed (${response.status})`);
  return workflowPaths(await response.json());
}

async function loadPrompt(api, app, relative) {
  const response = await api.getUserData(`${WORKFLOW_DIR}/${relative}`);
  if (!response.ok) throw new Error(`read failed (${response.status})`);

  const graph = await response.json();
  await app.loadGraphData(graph, true, false);

  const result = await app.graphToPrompt();
  if (!result || typeof result.output !== "object" || result.output === null) {
    throw new Error("ComfyUI returned no API prompt");
  }

  return result.output;
}

async function postWorkflow(api, source, prompt) {
  const response = await api.fetchApi(EXPORT_ROUTE, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(exportRequest(source, prompt, Date.now())),
  });

  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (!response.ok) {
    const message = body?.error?.message;
    throw new Error(typeof message === "string" ? message : `export failed (${response.status})`);
  }

  return body;
}

/**
 * Exports every saved workflow, one same-origin request per file.
 * 1.58.5 has no public API to deserialize into a detached LGraph, so the loop
 * loads each file on the open graph and reloads the snapshot when it ends.
 */
export async function reexportAll({ api, app, toast }) {
  if (isRunning) return null;
  isRunning = true;

  try {
    return await runReexport({ api, app, toast });
  } finally {
    isRunning = false;
  }
}

async function runReexport({ api, app, toast }) {
  let paths = [];
  try {
    paths = await listWorkflows(api);
  } catch (error) {
    toast("error", "Unplatform AI: workflow list failed", {
      description: errorText(error),
    });
    return null;
  }

  const snapshot = app.graph?.serialize?.();
  const activeWorkflow = app.extensionManager?.workflow?.activeWorkflow ?? null;
  const counts = { exported: 0, invalid: 0, failed: 0 };
  const reasons = [];

  for (const relative of paths) {
    const source = `${WORKFLOW_DIR}/${relative}`;
    try {
      const prompt = await loadPrompt(api, app, relative);
      const body = await postWorkflow(api, source, prompt);
      if (body?.status === "invalid") {
        counts.invalid += 1;
        if (typeof body.status_reason === "string") {
          reasons.push(`${source}: ${body.status_reason}`);
        }
        continue;
      }
      counts.exported += 1;
    } catch {
      counts.failed += 1;
    }
  }

  try {
    await restoreGraph(app, snapshot, activeWorkflow);
  } catch (error) {
    counts.failed += 1;
    reasons.push(`restore: ${errorText(error)}`);
  }

  toast("info", exportSummary(counts), { description: reasons.slice(0, 3).join("\n") });
  return counts;
}

async function restoreGraph(app, snapshot, activeWorkflow) {
  if (snapshot) await app.loadGraphData(snapshot);

  const service = app.extensionManager?.workflow;
  if (!activeWorkflow || typeof service?.setWorkflow !== "function") return;

  await service.setWorkflow(activeWorkflow);
}

function errorText(error) {
  return error instanceof Error ? error.message : String(error);
}
