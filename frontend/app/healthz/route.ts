// Liveness of the web server alone: must not depend on the API or on sign-in.
export function GET(): Response {
  return new Response("ok");
}
