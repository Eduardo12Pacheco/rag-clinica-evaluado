import { spawn, spawnSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { E2E_BASE_URL, E2E_PASSWORDS, E2E_PORT, PASSWORD_ENV } from "./config";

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

interface Session {
  cookie: string;
  csrf: string;
}

async function loginAdmin(): Promise<Session> {
  const response = await fetch(`${E2E_BASE_URL}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username: "admin", password: E2E_PASSWORDS.admin }),
  });
  if (!response.ok) {
    throw new Error(`admin login failed with HTTP ${response.status}`);
  }
  const setCookie = response.headers.get("set-cookie") ?? "";
  const cookie = setCookie.split(";")[0];
  const payload = (await response.json()) as { csrf_token: string };
  return { cookie: cookie ?? "", csrf: payload.csrf_token };
}

async function waitForJob(session: Session, jobId: string, label: string): Promise<void> {
  const deadline = Date.now() + 120_000;
  while (Date.now() < deadline) {
    const job = await fetch(`${E2E_BASE_URL}/api/v1/jobs/${jobId}`, {
      headers: { Cookie: session.cookie },
    });
    if (job.ok) {
      const status = (await job.json()) as { status: string; error: string | null };
      if (status.status === "done") {
        return;
      }
      if (status.status === "failed") {
        throw new Error(`${label} job failed: ${status.error ?? "unknown"}`);
      }
    }
    await new Promise((resolvePromise) => setTimeout(resolvePromise, 250));
  }
  throw new Error(`${label} job did not finish within 120 s`);
}

async function createEvaluationRun(session: Session): Promise<void> {
  const started = await fetch(`${E2E_BASE_URL}/api/v1/eval/runs`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Cookie: session.cookie,
      "X-CSRF-Token": session.csrf,
    },
    body: JSON.stringify({
      kind: "quick",
      fake: true,
      judge: "deterministic",
      categories: [],
    }),
  });
  if (!started.ok) {
    throw new Error(`eval start failed with HTTP ${started.status}`);
  }
  const payload = (await started.json()) as { job_id: string };
  await waitForJob(session, payload.job_id, "eval");
}

async function createExperimentRun(session: Session): Promise<void> {
  const started = await fetch(`${E2E_BASE_URL}/api/v1/experiments`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Cookie: session.cookie,
      "X-CSRF-Token": session.csrf,
    },
    body: JSON.stringify({ preset: "quick", fake: true }),
  });
  if (!started.ok) {
    throw new Error(`experiment start failed with HTTP ${started.status}`);
  }
  const payload = (await started.json()) as { job_id: string };
  await waitForJob(session, payload.job_id, "experiment");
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
  const admin = await loginAdmin();
  await createExperimentRun(admin);
  await createEvaluationRun(admin);

  return async () => {
    server.kill("SIGTERM");
    await new Promise<void>((resolvePromise) => {
      server.once("exit", () => resolvePromise(undefined));
      setTimeout(() => resolvePromise(undefined), 5_000);
    });
    rmSync(home, { recursive: true, force: true });
  };
}
