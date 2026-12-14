// Version checks shared by the extension setup and its node test.

/**
 * True when a running server version differs from the loaded extension.
 */
export function versionMismatch(implementationVersion, packVersion) {
  return typeof implementationVersion === "string" && implementationVersion !== packVersion;
}

function versionParts(value) {
  if (typeof value !== "string") return null;
  const parts = value.split("-", 1)[0].split(".").slice(0, 3).map((part) => {
    const number = Number(part);
    return Number.isInteger(number) && number >= 0 ? number : null;
  });
  while (parts.length < 3) parts.push(0);
  return parts.every((part) => part !== null) ? parts : null;
}

/**
 * True when a ComfyUI version is older than the supported floor.
 */
export function versionBelow(version, floor) {
  const current = versionParts(version);
  const minimum = versionParts(floor);
  if (current === null || minimum === null) return false;
  for (let index = 0; index < 3; index += 1) {
    if (current[index] !== minimum[index]) return current[index] < minimum[index];
  }
  return false;
}
