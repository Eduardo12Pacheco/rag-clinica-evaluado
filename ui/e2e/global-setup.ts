import { spawn, spawnSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { E2E_BASE_URL, E2E_PORT, PASSWORD_ENV } from "./config";

const REPO_ROOT = resolve(fileURLToPath(new URL(".", import.meta.url)), "..", "..");

function run(command: string, args: string[], home: string): void {
  const result = spawnSync(command, args, {
    cwd: REPO_ROOT,
    env: { ...process.env, CLINIC_HOME: home, CLINIC_FAKE: "1", CLINIC_E2E_PASSWORDS: PASSWORD_ENV },
    encoding: "utf8",
  });
  if (result.status !== 0) {
    throw new Error(`${command} ${args.join(" ")} failed:\n${result.stdout}\n${result.stderr}`);
  }
}

async function waitForReady(timeoutMs = 30_000): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(`${E2E_BASE_URL}/api/v1/ready`);
      if (response.ok) {
        return;
      }
    } catch {
      // server still starting
    }
    await new Promise((resolvePromise) => setTimeout(resolvePromise, 250));
  }
  throw new Error(`serve did not become ready at ${E2E_BASE_URL}/api/v1/ready`);
}

/** Seed a temp home with demo users and a quick experiment, then boot `serve`. */
export default async function globalSetup(): Promise<() => Promise<void>> {
  const home = mkdtempSync(join(tmpdir(), "clinic-rag-e2e-"));
  run("uv", ["run", "clinic-rag", "--home", home, "--fake", "seed", "--demo-users"], home);
  run(
    "uv",
    ["run", "clinic-rag", "--home", home, "--fake", "experiment", "run", "--preset", "quick"],
    home,
  );
  const server = spawn(
    "uv",
    ["run", "clinic-rag", "--home", home, "--fake", "serve", "--port", String(E2E_PORT)],
    {
      cwd: REPO_ROOT,
      env: { ...process.env, CLINIC_HOME: home, CLINIC_FAKE: "1", CLINIC_E2E_PASSWORDS: PASSWORD_ENV },
      stdio: "ignore",
    },
  );
  await waitForReady();

  return async () => {
    server.kill("SIGTERM");
    await new Promise<void>((resolvePromise) => {
      server.once("exit", () => resolvePromise(undefined));
      setTimeout(() => resolvePromise(undefined), 5_000);
    });
    rmSync(home, { recursive: true, force: true });
  };
}
