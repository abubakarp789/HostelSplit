const STORAGE_KEY = "hostelsplit_households";
const PENDING_SAVE_KEY = "hostelsplit_pending_link_saves";

function readPendingSet() {
  try {
    const raw = JSON.parse(sessionStorage.getItem(PENDING_SAVE_KEY) || "[]");
    return Array.isArray(raw) ? raw.filter((id) => typeof id === "string" && id.length > 0) : [];
  } catch {
    return [];
  }
}

function writePendingSet(ids) {
  try {
    sessionStorage.setItem(PENDING_SAVE_KEY, JSON.stringify(ids));
  } catch {
    // Ignore storage quota or private-browsing errors.
  }
}

export function markLinkPromptPending(householdId) {
  if (!householdId) return;
  const current = readPendingSet();
  if (!current.includes(householdId)) {
    writePendingSet([...current, householdId]);
  }
}

export function isLinkPromptPending(householdId) {
  if (!householdId) return false;
  return readPendingSet().includes(householdId);
}

export function clearLinkPromptPending(householdId) {
  if (!householdId) return;
  writePendingSet(readPendingSet().filter((id) => id !== householdId));
}

function readList() {
  try {
    const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    if (!Array.isArray(raw)) return [];
    return raw.filter(
      (item) =>
        item &&
        typeof item.household_id === "string" &&
        typeof item.token === "string" &&
        item.household_id.length > 0 &&
        item.token.length > 0
    );
  } catch {
    return [];
  }
}

function writeList(items) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
  } catch {
    // Ignore storage quota or private-browsing errors.
  }
}

export function listSavedHouseholds() {
  return readList();
}

export function getSavedToken(householdId) {
  const match = readList().find((item) => item.household_id === householdId);
  return match ? match.token : "";
}

export function saveHouseholdLocally({ household_id, name, token }) {
  if (!household_id || !token) return;
  const existing = readList();
  const prev = existing.find((item) => item.household_id === household_id);
  const nextEntry = {
    household_id,
    name: name || prev?.name || "Saved household",
    token,
    saved_at: new Date().toISOString(),
  };
  const rest = existing.filter((item) => item.household_id !== household_id);
  writeList([nextEntry, ...rest]);
}

export function removeSavedHousehold(householdId) {
  writeList(readList().filter((item) => item.household_id !== householdId));
}

export function extractFragmentToken(hashString) {
  if (!hashString) return "";
  const cleaned = hashString.startsWith("#") ? hashString.slice(1) : hashString;
  const params = new URLSearchParams(cleaned);
  return (params.get("token") || "").trim();
}

export function parseInviteLinkInput(rawInput, expectedHouseholdId) {
  const trimmed = (rawInput || "").trim();
  if (!trimmed) {
    return { error: "Paste your invite link or token." };
  }

  if (trimmed.includes("://") || trimmed.includes("/h/")) {
    try {
      const normalized = trimmed.startsWith("http")
        ? trimmed
        : `${window.location.origin}${trimmed.startsWith("/") ? "" : "/"}${trimmed}`;
      const url = new URL(normalized);
      const match = url.pathname.match(/^\/h\/([A-Za-z0-9_-]+)\/?$/);
      const pastedId = match ? match[1] : "";
      const token = extractFragmentToken(url.hash);
      if (pastedId && expectedHouseholdId && pastedId !== expectedHouseholdId) {
        return { error: `That invite link is for a different household (${pastedId}).` };
      }
      if (!token) {
        return { error: "This link is missing the #token=... part. Copy the full invite link." };
      }
      return { token, householdId: pastedId || expectedHouseholdId };
    } catch {
      return { error: "Could not read that invite link. Check that you pasted the full link." };
    }
  }

  if (trimmed.startsWith("#")) {
    const token = extractFragmentToken(trimmed);
    if (!token) return { error: "Missing token value." };
    return { token, householdId: expectedHouseholdId };
  }

  return { token: trimmed, householdId: expectedHouseholdId };
}
