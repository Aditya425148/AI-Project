import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { join, resolve } from "node:path";
import { homedir } from "node:os";
import { createConnection, createServer } from "node:net";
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
await new Promise((ok, bad) => {
  const deadline = Date.now() + 30_000;
  const check = () => {
    if (api.exitCode !== null) {
      bad(Error("Backend exited before listening on port 8000."));
      return;
    }
    const socket = createConnection({ host: "127.0.0.1", port: 8000 });
    socket.once("connect", () => {
      socket.destroy();
      ok();
    });
    socket.once("error", () => {
      socket.destroy();
      if (Date.now() >= deadline) {
        bad(Error("Timed out waiting for backend on 127.0.0.1:8000."));
        return;
      }
      setTimeout(check, 200);
    });
  };
  check();
});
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
