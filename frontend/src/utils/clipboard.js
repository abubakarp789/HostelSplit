/**
 * Copy text via Clipboard API; return "copied" on success or "manual" when unavailable.
 */
export async function copyTextToClipboard(text) {
  if (!text) return "manual";
  try {
    if (
      typeof navigator === "undefined" ||
      !navigator.clipboard ||
      typeof navigator.clipboard.writeText !== "function"
    ) {
      return "manual";
    }
    await navigator.clipboard.writeText(text);
    return "copied";
  } catch {
    return "manual";
  }
}
