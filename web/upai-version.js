// Version check shared by the extension setup and its node test.

/**
 * True when a running server version differs from the loaded extension.
 */
export function versionMismatch(implementationVersion, packVersion) {
  return typeof implementationVersion === "string" && implementationVersion !== packVersion;
}
