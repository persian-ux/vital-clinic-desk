import { cpSync, existsSync } from "node:fs";
import { spawn } from "node:child_process";
import { resolve } from "node:path";
const root = process.cwd();
if (!existsSync(resolve(root, ".next/standalone/server.js")))
  throw new Error("Run npm run build before npm start.");
cpSync(resolve(root, "public"), resolve(root, ".next/standalone/public"), {
  recursive: true,
});
cpSync(
  resolve(root, ".next/static"),
  resolve(root, ".next/standalone/.next/static"),
  { recursive: true },
);
const child = spawn(
  process.execPath,
  [resolve(root, ".next/standalone/server.js")],
  {
    stdio: "inherit",
    env: {
      ...process.env,
      HOSTNAME: process.env.HOSTNAME_OVERRIDE || "127.0.0.1",
      PORT: process.env.PORT || "3000",
    },
  },
);
for (const signal of ["SIGINT", "SIGTERM"])
  process.on(signal, () => child.kill(signal));
child.on("exit", (code) => process.exit(code ?? 0));
