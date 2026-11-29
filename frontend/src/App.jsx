import { useEffect, useState } from "react";
import HouseholdScreen from "./screens/HouseholdScreen";
import LandingScreen from "./screens/LandingScreen";
import { extractFragmentToken, saveHouseholdLocally } from "./services/storage";
import { parseRoute } from "./utils/routes";

function captureFragmentToken(pathname, hash) {
  const route = parseRoute(pathname);
  if (route.name !== "household") return;
  const fragmentToken = extractFragmentToken(hash);
  if (!fragmentToken) return;
  saveHouseholdLocally({
    household_id: route.householdId,
    token: fragmentToken,
  });
  window.history.replaceState(null, "", pathname);
}

export default function App() {
  const [pathname, setPathname] = useState(() => {
    captureFragmentToken(window.location.pathname, window.location.hash);
    return window.location.pathname;
  });

  useEffect(() => {
    function handlePopState() {
      captureFragmentToken(window.location.pathname, window.location.hash);
      setPathname(window.location.pathname);
    }
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  function navigate(targetPath) {
    if (targetPath === pathname) return;
    window.history.pushState(null, "", targetPath);
    setPathname(targetPath);
  }

  const route = parseRoute(pathname);
  if (route.name === "household") {
    return <HouseholdScreen key={route.householdId} householdId={route.householdId} onNavigate={navigate} />;
  }
  if (route.name === "not_found") {
    return (
      <main className="page">
        <section className="card">
          <h1>Page not found</h1>
          <p className="muted">
            No page exists at <code>{route.pathname}</code>. Check the address or return home.
          </p>
          <a
            href="/"
            className="btn btn-primary"
            onClick={(event) => {
              event.preventDefault();
              navigate("/");
            }}
          >
            Back to home
          </a>
        </section>
      </main>
    );
  }
  return <LandingScreen onNavigate={navigate} />;
}
