import { useEffect, useState } from "react";

const STORAGE_KEY = "hostelsplit_households";

function saveHouseholdLocally(entry) {
  try {
    const existing = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    const filtered = Array.isArray(existing)
      ? existing.filter((item) => item.household_id !== entry.household_id)
      : [];
    localStorage.setItem(STORAGE_KEY, JSON.stringify([entry, ...filtered]));
  } catch {
    // Ignore storage quota/privacy-mode errors; the link is still displayed once.
  }
}

export default function App() {
  const [health, setHealth] = useState("Checking...");
  const [householdName, setHouseholdName] = useState("");
  const [members, setMembers] = useState(["", "", ""]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState(null);

  useEffect(() => {
    let active = true;
    fetch("/api/health")
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data) => {
        if (active) setHealth(data.status === "ok" ? "API connected (ok)" : "Unexpected response");
      })
      .catch(() => {
        if (active) setHealth("API unreachable");
      });
    return () => {
      active = false;
    };
  }, []);

  function updateMember(index, value) {
    setMembers((prev) => prev.map((m, i) => (i === index ? value : m)));
  }

  function addMemberRow() {
    if (members.length < 8) {
      setMembers((prev) => [...prev, ""]);
    }
  }

  function removeMemberRow(index) {
    if (members.length > 2) {
      setMembers((prev) => prev.filter((_, i) => i !== index));
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (submitting) return;
    setError("");

    const trimmedName = householdName.trim();
    const cleanedMembers = members.map((m) => m.trim()).filter(Boolean);
    if (!trimmedName) {
      setError("Enter a household name.");
      return;
    }
    if (cleanedMembers.length < 2) {
      setError("Enter at least 2 roommate names.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await fetch("/api/households", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: trimmedName,
          member_names: cleanedMembers,
        }),
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        const msg =
          typeof body.detail === "string"
            ? body.detail
            : Array.isArray(body.detail) && body.detail[0]?.msg
              ? body.detail[0].msg
              : `Request failed (HTTP ${res.status})`;
        setError(msg);
        return;
      }

      saveHouseholdLocally({
        household_id: body.household_id,
        name: body.name,
        token: body.token,
      });
      setCreated(body);
    } catch {
      setError("Network error while creating household.");
    } finally {
      setSubmitting(false);
    }
  }

  const inviteUrl = created
    ? `${window.location.origin}/h/${created.household_id}#token=${created.token}`
    : "";

  return (
    <main
      style={{
        fontFamily: "system-ui, -apple-system, sans-serif",
        maxWidth: "480px",
        margin: "1.5rem auto",
        padding: "0 1rem 2rem",
        lineHeight: 1.5,
      }}
    >
      <h1>HostelSplit</h1>
      <p>Shared roommate PKR expenses, explained. No money moves here.</p>
      <p>
        <strong>Backend health:</strong> {health}
      </p>

      <section style={{ marginTop: "1.5rem" }}>
        <h2>Create Household</h2>
        <p style={{ fontSize: "0.9rem", color: "#444" }}>
          Anyone with your private link can view and edit this household. Use nicknames; do not enter bank details.
        </p>

        <form onSubmit={handleSubmit}>
          <div style={{ marginBottom: "1rem" }}>
            <label htmlFor="household-name" style={{ display: "block", fontWeight: 600 }}>
              Household name
            </label>
            <input
              id="household-name"
              type="text"
              maxLength={60}
              value={householdName}
              onChange={(e) => setHouseholdName(e.target.value)}
              placeholder="e.g. Flat 4B"
              style={{ width: "100%", minHeight: "44px", padding: "0.5rem", boxSizing: "border-box" }}
            />
          </div>

          <fieldset style={{ border: "1px solid #ccc", padding: "0.75rem", marginBottom: "1rem" }}>
            <legend style={{ fontWeight: 600 }}>Roommates (2–8)</legend>
            {members.map((member, index) => (
              <div key={index} style={{ display: "flex", gap: "0.5rem", marginBottom: "0.5rem" }}>
                <input
                  type="text"
                  maxLength={40}
                  aria-label={`Roommate ${index + 1}`}
                  value={member}
                  onChange={(e) => updateMember(index, e.target.value)}
                  placeholder={`Roommate ${index + 1}`}
                  style={{ flex: 1, minHeight: "44px", padding: "0.5rem", boxSizing: "border-box" }}
                />
                {members.length > 2 && (
                  <button
                    type="button"
                    onClick={() => removeMemberRow(index)}
                    style={{ minWidth: "44px", minHeight: "44px" }}
                  >
                    Remove
                  </button>
                )}
              </div>
            ))}
            {members.length < 8 && (
              <button
                type="button"
                onClick={addMemberRow}
                style={{ minHeight: "44px", padding: "0.5rem 0.75rem" }}
              >
                + Add roommate
              </button>
            )}
          </fieldset>

          {error && (
            <p role="alert" style={{ color: "#b00020", fontWeight: 600 }}>
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={submitting}
            style={{ width: "100%", minHeight: "44px", fontWeight: 600, padding: "0.65rem" }}
          >
            {submitting ? "Creating..." : "Create household"}
          </button>
        </form>
      </section>

      {created && (
        <section
          aria-live="polite"
          style={{ marginTop: "1.5rem", padding: "1rem", border: "1px solid #2e7d32", background: "#f4fbf4" }}
        >
          <h2>Household created in Firestore</h2>
          <p>
            <strong>Name:</strong> {created.name}
          </p>
          <p>
            <strong>Short ID:</strong> <code>{created.household_id}</code>
          </p>
          <p>
            <strong>Members:</strong> {created.members.map((m) => `${m.display_name} (${m.id})`).join(", ")}
          </p>
          <p>
            <strong>One-time invite link:</strong>
            <br />
            <code style={{ wordBreak: "break-all" }}>{inviteUrl}</code>
          </p>
          <p style={{ fontSize: "0.85rem", color: "#444" }}>
            Saved to this browser&apos;s localStorage for convenience (not a vault). Keep this link safe.
          </p>
        </section>
      )}
    </main>
  );
}
