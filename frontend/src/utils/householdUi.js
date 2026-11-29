/**
 * Compute "+ Add expense" button availability and helper notice when all members are archived.
 */
export function getAddExpenseAvailability(members) {
  const list = Array.isArray(members) ? members : [];
  const activeCount = list.filter((m) => !m.archived_at).length;
  if (activeCount === 0) {
    return {
      activeCount: 0,
      disabled: true,
      reason: "Add or restore a member to record expenses.",
    };
  }
  return {
    activeCount,
    disabled: false,
    reason: "",
  };
}

/**
 * Return true when an API error indicates the household is missing/deleted (HTTP 404).
 */
export function isUnavailableError(err) {
  return Number(err?.status) === 404;
}

/**
 * Route a dialog mutation failure either to the household-unavailable transition (404) or inline error.
 */
export function applyDialogMutationError(err, onUnavailable, onInlineError) {
  if (isUnavailableError(err)) {
    if (typeof onUnavailable === "function") onUnavailable();
    return "unavailable";
  }
  if (typeof onInlineError === "function") onInlineError(err);
  return "inline_error";
}
