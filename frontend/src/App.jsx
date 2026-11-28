import { useEffect, useState } from "react";
import HouseholdScreen from "./screens/HouseholdScreen";
import LandingScreen from "./screens/LandingScreen";
import { extractFragmentToken, saveHouseholdLocally } from "./services/storage";

function parseRoute(pathname) {
  const match = pathname.match(/^\/h\/([A-Za-z0-9_-]+)\/?$/);
  if (match) return { name: "household", householdId: match[1] };
  return { name: "landing" };
}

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
  return <LandingScreen onNavigate={navigate} />;
}
