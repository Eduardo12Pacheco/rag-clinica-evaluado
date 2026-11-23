/** Shared Playwright e2e constants (T16). */
export const E2E_PORT = 24021;
export const E2E_BASE_URL = `http://127.0.0.1:${E2E_PORT}`;

export const E2E_PASSWORDS = {
  recepcion: "e2e-recepcion-pw",
  clinician: "e2e-clinician-pw",
  admin: "e2e-admin-pw",
} as const;

export const PASSWORD_ENV = Object.entries(E2E_PASSWORDS)
  .map(([user, password]) => `${user}=${password}`)
  .join(",");
