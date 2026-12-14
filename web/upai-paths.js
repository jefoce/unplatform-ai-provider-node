// Pure save route parsing. No imports so the node tests can load it alone.

const MAX_DECODE = 3;
const WORKFLOW_ROUTE = /^\/userdata\/(workflows\/(?:.+\/)?[^/]+\.json)$/;
const WORKFLOW_PATH = /^\/?(?:userdata\/)?(workflows\/(?:.+\/)?[^/]+\.json)$/;

/**
 * Match a userdata move route and capture the old and new path.
 */
export const MOVE_ROUTE = /^\/userdata\/(.+?)\/move\/(.+)$/;

function normalizeRoute(input) {
  if (typeof input !== "string" || input === "") return null;

  let route = input.split("#", 1)[0].split("?", 1)[0].replaceAll("\\", "/");
  if (!route.startsWith("/")) route = `/${route}`;
  if (route.startsWith("/api/")) route = route.slice(4);

  for (let index = 0; index < MAX_DECODE; index += 1) {
    let decoded;
    try {
      decoded = decodeURIComponent(route);
    } catch {
      return null;
    }
    if (decoded === route) break;
    route = decoded;
  }

  return route.replaceAll("\\", "/");
}

/**
 * Return the workflows path for a save route, or null when it is not a save.
 */
export function savedWorkflowPath(input) {
  const route = normalizeRoute(input);
  if (route === null || MOVE_ROUTE.test(route)) return null;

  const match = WORKFLOW_ROUTE.exec(route);
  return match ? match[1] : null;
}

/**
 * Return the workflows path for an active workflow path, or null.
 */
export function exportedPathFor(path) {
  const route = normalizeRoute(path);
  if (route === null || MOVE_ROUTE.test(route)) return null;

  const match = WORKFLOW_PATH.exec(route);
  return match ? match[1] : null;
}
