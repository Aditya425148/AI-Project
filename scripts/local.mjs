import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { join, resolve } from "node:path";
import { homedir } from "node:os";
import { createServer } from "node:net";
const demo = process.argv.includes("--demo");
const windows = process.platform === "win32";
const python = resolve(
  "backend/.venv",
  windows ? "Scripts/python.exe" : "bin/python",
);
if (!existsSync(python))
  throw Error(
    "Install backend/requirements.txt into backend/.venv first. See README.md.",
  );
Object.assign(process.env, {
  NEXT_TELEMETRY_DISABLED: "1",
  HF_HUB_DISABLE_TELEMETRY: "1",
  HF_HUB_OFFLINE: "1",
});
if (demo)
  Object.assign(process.env, {
    SAMVAY_HOME: join(homedir(), ".samvay-demo"),
    SAMVAY_MODE: "local",
    OLLAMA_MODEL: "",
  });
for (const port of [3000, 8000]) {
  await new Promise((ok, bad) => {
    const server = createServer();
    server.once("error", () =>
      bad(
        Error("Port " + port + " is busy. Stop the other local server first."),
      ),
    );
    server.listen(port, "127.0.0.1", () => server.close(ok));
  });
}
const api = spawn(
  python,
  [
    "-m",
    "uvicorn",
    "app.main:app",
    "--host",
    "127.0.0.1",
    "--port",
    "8000",
    "--no-access-log",
  ],
  { cwd: "backend", stdio: "inherit", windowsHide: true },
);
const web = spawn(
  process.execPath,
  [
    "node_modules/next/dist/bin/next",
    "dev",
    "--hostname",
    "127.0.0.1",
    "--port",
    "3000",
  ],
  { stdio: "inherit", windowsHide: true },
);
let closing = false;
function close(code = 0) {
  if (closing) return;
  closing = true;
  for (const s of [api, web]) if (s.exitCode === null) s.kill();
  process.exitCode = code;
}
for (const s of [api, web]) s.on("exit", (code) => close(code ?? 1));
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => close());
console.log(
  "SAMVAY AI · " +
    (demo ? "Fictional demo" : "Private local workspace") +
    " · http://127.0.0.1:3000",
);
