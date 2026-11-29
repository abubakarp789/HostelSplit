/**
 * Parse a browser pathname into a route descriptor.
 */
export function parseRoute(pathname) {
  if (pathname === "/" || pathname === "") {
    return { name: "landing" };
  }
  const match = pathname.match(/^\/h\/([A-Za-z0-9_-]+)\/?$/);
  if (match) {
    return { name: "household", householdId: match[1] };
  }
  return { name: "not_found", pathname };
}
