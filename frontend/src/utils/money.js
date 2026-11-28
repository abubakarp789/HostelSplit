export const MAX_AMOUNT_PAISA = 100_000_000;

const DECIMAL_PATTERN = /^\d+(?:\.\d{1,2})?$/;

/**
 * Parse unambiguous decimal PKR text into integer paisa without float multiplication.
 * Throws an Error on empty, negative, >2 decimals, commas, scientific notation, or >1,000,000 PKR.
 */
export function parseAmountToPaisa(text) {
  if (typeof text !== "string") {
    throw new Error("Enter a valid PKR amount.");
  }
  const cleaned = text.trim();
  if (!DECIMAL_PATTERN.test(cleaned)) {
    throw new Error("Enter a positive PKR amount with at most two decimal places.");
  }
  const [rupeesPart, fracPart = ""] = cleaned.split(".");
  const rupees = Number.parseInt(rupeesPart, 10);
  const paisaPart = Number.parseInt(fracPart.padEnd(2, "0"), 10);
  const total = rupees * 100 + paisaPart;
  if (!Number.isSafeInteger(total) || total < 1 || total > MAX_AMOUNT_PAISA) {
    throw new Error("Amount must be between PKR 0.01 and PKR 1,000,000.");
  }
  return total;
}

/**
 * Format integer paisa with comma grouping; drops .00 for whole rupees.
 */
export function formatPkr(paisa) {
  if (!Number.isInteger(paisa)) {
    throw new Error("Paisa must be an integer.");
  }
  const sign = paisa < 0 ? "−" : "";
  const abs = Math.abs(paisa);
  const rupees = Math.floor(abs / 100);
  const rem = abs % 100;
  const formattedRupees = rupees.toLocaleString("en-US");
  if (rem === 0) {
    return `${sign}PKR ${formattedRupees}`;
  }
  return `${sign}PKR ${formattedRupees}.${String(rem).padStart(2, "0")}`;
}

/**
 * Format integer paisa as plain editable decimal text (no commas or currency prefix).
 */
export function paisaToInputString(paisa) {
  if (!Number.isInteger(paisa) || paisa <= 0) return "";
  const rupees = Math.floor(paisa / 100);
  const rem = paisa % 100;
  return rem === 0 ? String(rupees) : `${rupees}.${String(rem).padStart(2, "0")}`;
}

/**
 * Format a member balance using explicit sign and plain words, never color alone.
 */
export function formatBalanceLabel(paisa) {
  if (paisa > 0) return `+${formatPkr(paisa)} — gets back`;
  if (paisa < 0) return `${formatPkr(paisa)} — owes`;
  return "PKR 0 — settled";
}

/**
 * Format signed paisa with explicit + / − sign (or PKR 0).
 */
export function formatSignedPkr(paisa) {
  if (paisa > 0) return `+${formatPkr(paisa)}`;
  return formatPkr(paisa);
}

/**
 * Mirror backend non-blocking repayment warnings for live dialog feedback.
 */
export function repaymentWarning(senderId, recipientId, amountPaisa, balances) {
  if (!senderId || !recipientId || senderId === recipientId) return [];
  if (!Number.isInteger(amountPaisa) || amountPaisa < 1 || amountPaisa > MAX_AMOUNT_PAISA) return [];

  const warnings = [];
  const senderBal = balances?.[senderId] ?? 0;
  const recipientBal = balances?.[recipientId] ?? 0;

  if (senderBal >= 0) {
    warnings.push("Sender does not currently owe anything; recording this will advance credit.");
  } else if (amountPaisa > Math.abs(senderBal)) {
    warnings.push(
      `Amount exceeds what sender currently owes (${formatPkr(Math.abs(senderBal))}); remaining balance will shift.`
    );
  }

  if (recipientBal <= 0) {
    warnings.push("Recipient is not currently owed money; recording this may reverse balances.");
  } else if (amountPaisa > recipientBal) {
    warnings.push(`Amount exceeds what recipient is currently owed (${formatPkr(recipientBal)}).`);
  }

  return warnings;
}

/**
 * Mirror backend equal-split logic for live UI preview only (server remains authoritative).
 */
export function splitEqual(amountPaisa, participantIds, members) {
  if (!Number.isInteger(amountPaisa) || amountPaisa < 1 || amountPaisa > MAX_AMOUNT_PAISA) {
    throw new Error("Invalid amount.");
  }
  if (!Array.isArray(participantIds) || participantIds.length === 0) {
    throw new Error("Select at least one participant.");
  }
  const uniqueIds = new Set(participantIds);
  if (uniqueIds.size !== participantIds.length) {
    throw new Error("Duplicate participant IDs.");
  }

  const byId = new Map(members.map((m) => [m.id, m]));
  const selected = participantIds.map((id) => {
    const member = byId.get(id);
    if (!member) throw new Error(`Unknown member: ${id}`);
    return member;
  });

  selected.sort((a, b) => a.join_order - b.join_order);
  const quotient = Math.floor(amountPaisa / selected.length);
  const remainder = amountPaisa % selected.length;

  const shares = selected.map((member, index) => ({
    member_id: member.id,
    display_name: member.display_name,
    share_paisa: quotient + (index < remainder ? 1 : 0),
  }));

  const sum = shares.reduce((acc, s) => acc + s.share_paisa, 0);
  if (sum !== amountPaisa) {
    throw new Error("Share sum mismatch.");
  }
  return shares;
}

/**
 * Return current YYYY-MM-DD date in PKT (fixed UTC+5 offset).
 */
export function todayPktDate() {
  const pktMs = Date.now() + 5 * 60 * 60 * 1000;
  return new Date(pktMs).toISOString().slice(0, 10);
}
