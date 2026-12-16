// Config patches for the settings panel, shared by the extension and its node test.

/**
 * Write-only token patch. A blank value keeps the stored token.
 */
export function tokenPatch(value) {
  const trimmed = typeof value === "string" ? value.trim() : "";
  return trimmed === "" ? {} : { token: trimmed };
}

/**
 * Parse the comma separated allowed hosts field into the stored list shape.
 */
export function hostsPatch(value) {
  const entries = (typeof value === "string" ? value : "")
    .split(",")
    .map((item) => item.trim().toLowerCase())
    .filter((item) => item !== "");
  return { allowed_hosts: entries };
}

export function allowLanPatch(value) {
  return { allow_lan: value === true };
}

export function allowRemotePatch(value) {
  return { allow_remote: value === true };
}

export function tokenStatus(authRequired) {
  return authRequired ? "Token set" : "No token";
}
