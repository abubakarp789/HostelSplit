export default function SavedHouseholdsCard({ households, onOpen, onForget }) {
  return (
    <section className="card" aria-labelledby="saved-households-heading">
      <h2 id="saved-households-heading">Households on this device</h2>
      {households.length === 0 ? (
        <p className="muted" style={{ marginBottom: 0 }}>
          No saved households on this browser yet. Create one below or open an invite link.
        </p>
      ) : (
        <ul className="list-plain">
          {households.map((item) => (
            <li key={item.household_id} className="member-item row">
              <div className="grow" style={{ fontWeight: 600 }}>
                {item.name}
              </div>
              <button
                type="button"
                className="btn-primary"
                onClick={() => onOpen(item.household_id)}
              >
                Open
              </button>
              <button
                type="button"
                aria-label={`Remove ${item.name} from this device`}
                onClick={() => onForget(item.household_id)}
              >
                Forget
              </button>
            </li>
          ))}
        </ul>
      )}
      <p className="muted" style={{ marginBottom: 0, marginTop: "0.75rem", fontSize: "0.82rem" }}>
        Stored in this browser&apos;s localStorage for convenience (not a secure vault).
      </p>
    </section>
  );
}
