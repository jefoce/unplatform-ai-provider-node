export const MODEL_CLASS = "UPAIModel";
export const MODE_ACTIVE = 0;
export const MODE_BYPASS = 4;
const SHARED_GROUP = "SHARED";

const bypassedByModel = new WeakMap();

function classOf(node) {
  return node?.comfyClass ?? node?.type ?? "";
}

export function isModelNode(node) {
  return classOf(node) === MODEL_CLASS;
}

function findWidget(node, name) {
  const widgets = Array.isArray(node?.widgets) ? node.widgets : [];
  return widgets.find((widget) => widget?.name === name) ?? null;
}

export function isModelEnabled(node) {
  return findWidget(node, "enabled")?.value !== false;
}

function linkValues(links) {
  if (links instanceof Map) return [...links.values()];
  if (Array.isArray(links)) return links;
  return Object.values(links ?? {});
}

export function linkPairs(graph) {
  const pairs = [];
  for (const link of linkValues(graph?.links)) {
    if (Array.isArray(link)) {
      // Saved UI links are [id, origin, slot, target, slot, type], live links skip the id.
      const offset = link.length >= 6 ? 1 : 0;
      pairs.push({ origin: link[offset], target: link[offset + 2] });
      continue;
    }
    if (link && typeof link === "object") {
      pairs.push({ origin: link.origin_id, target: link.target_id });
    }
  }
  return pairs;
}

function nodeMap(graph) {
  return new Map((graph?.nodes ?? []).map((node) => [node.id, node]));
}

function incomingMap(graph) {
  const incoming = new Map();
  for (const { origin, target } of linkPairs(graph)) {
    if (!incoming.has(target)) incoming.set(target, new Set());
    incoming.get(target).add(origin);
  }
  return incoming;
}

export function ancestorsOf(graph, node) {
  const byId = nodeMap(graph);
  const incoming = incomingMap(graph);
  const result = new Set();
  const stack = [...(incoming.get(node?.id) ?? [])];
  while (stack.length > 0) {
    const id = stack.pop();
    if (result.has(id)) continue;
    const parent = byId.get(id);
    if (parent) result.add(parent);
    for (const next of incoming.get(id) ?? []) stack.push(next);
  }
  return result;
}

export function modelAncestors(graph, model) {
  const byId = nodeMap(graph);
  const result = new Set();
  for (const { origin, target } of linkPairs(graph)) {
    if (origin !== model?.id) continue;
    const output = byId.get(target);
    if (!output) continue;
    for (const node of ancestorsOf(graph, output)) result.add(node);
  }
  result.delete(model);
  return result;
}

export function otherEnabledAncestors(graph, model) {
  const guard = new Set();
  for (const node of graph?.nodes ?? []) {
    if (node === model || !isModelNode(node) || !isModelEnabled(node)) continue;
    for (const ancestor of modelAncestors(graph, node)) guard.add(ancestor);
  }
  return guard;
}

function modelId(node) {
  const value = findWidget(node, "id")?.value;
  return typeof value === "string" ? value : null;
}

export function groupForModel(graph, model) {
  const titles = new Set([modelId(model), model?.title]);
  return (graph?.groups ?? []).find((group) => titles.has(group?.title)) ?? null;
}

export function isInsideGroup(node, group) {
  const rect = group?.bounding;
  if (!Array.isArray(rect) || rect.length < 4) return false;
  const pos = node?.pos ?? [0, 0];
  const size = node?.size ?? [0, 0];
  const x = (pos[0] ?? 0) + (size[0] ?? 0) / 2;
  const y = (pos[1] ?? 0) + (size[1] ?? 0) / 2;
  return x >= rect[0] && x <= rect[0] + rect[2] && y >= rect[1] && y <= rect[1] + rect[3];
}

function sharedNodes(graph) {
  const group = (graph?.groups ?? []).find((entry) => entry?.title === SHARED_GROUP);
  if (!group) return [];

  return (graph?.nodes ?? []).filter((node) => isInsideGroup(node, group));
}

function neededByModels(graph) {
  const needed = new Set();
  for (const node of graph?.nodes ?? []) {
    if (!isModelNode(node)) continue;
    for (const ancestor of modelAncestors(graph, node)) needed.add(ancestor);
  }
  return needed;
}

export function bypassTargets(graph, model) {
  const deps = modelAncestors(graph, model);
  const group = groupForModel(graph, model);
  const own = group
    ? (graph?.nodes ?? []).filter((node) => isInsideGroup(node, group))
    : [...deps];
  // Toggle only the shared nodes this model uses, plus ones no model uses at all.
  const needed = neededByModels(graph);
  const shared = sharedNodes(graph).filter((node) => deps.has(node) || !needed.has(node));
  const guard = otherEnabledAncestors(graph, model);
  const candidates = new Set([...own, ...shared]);

  return [...candidates].filter((node) => {
    if (guard.has(node)) return false;
    return node === model || !isModelNode(node) || !isModelEnabled(node);
  });
}

export function toggleModel(graph, model, enabled) {
  const targets = bypassTargets(graph, model);
  if (!enabled) {
    for (const node of targets) node.mode = MODE_BYPASS;
    bypassedByModel.set(model, targets);
    return targets;
  }
  for (const node of targets) node.mode = MODE_ACTIVE;
  bypassedByModel.delete(model);
  return targets;
}

// Reapply a saved enabled state after a workflow loads.
export function syncModel(model, app) {
  if (!isModelNode(model)) return [];
  const graph = model.graph ?? app?.graph;
  if (!graph) return [];

  const targets = bypassTargets(graph, model);
  const mode = isModelEnabled(model) ? MODE_ACTIVE : MODE_BYPASS;
  for (const node of targets) node.mode = mode;
  return targets;
}

// The missing-model scan skips NEVER and BYPASS (comfyui_frontend_package 1.58.5, modelRequirements.ts 63-65, missingModelScan.ts 178) and app.refreshMissingModels is public (app.ts 1692-1702).
function refreshMissingModels(app, showToast) {
  if (typeof app?.refreshMissingModels === "function") {
    app.refreshMissingModels({ silent: true });
    return;
  }
  showToast?.("info", "Unplatform AI: reload the workflow to refresh missing models");
}

export function attachModelToggle(node, app, showToast) {
  if (!isModelNode(node)) return;
  const widget = findWidget(node, "enabled");
  if (!widget || widget.__upaiToggle) return;

  const original = widget.callback;
  widget.callback = function (value, ...rest) {
    const result = original?.apply(this, [value, ...rest]);
    const graph = node.graph ?? app?.graph;
    if (graph) {
      toggleModel(graph, node, value !== false);
      refreshMissingModels(app, showToast);
    }
    return result;
  };
  Object.defineProperty(widget, "__upaiToggle", { value: true });
}
