// Single-load guard shared by the extension setup and its node test.

export const DOUBLE_LOAD_MESSAGE =
  "Unplatform AI Provider loaded twice, remove the duplicate custom_nodes folder";

/**
 * True when this copy of the extension should install its hooks.
 * Reports one error when another copy already claimed the page.
 */
export function beginLoad(scope, report) {
  if (scope.__upaiLoaded) {
    report(DOUBLE_LOAD_MESSAGE);
    return false;
  }
  return true;
}

export function finishLoad(scope) {
  scope.__upaiLoaded = true;
}
