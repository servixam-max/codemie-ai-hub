import http from "http";
import { execSync, spawn } from "child_process";
import os from "os";
import path from "path";
import fs from "fs";

function checkCli(cmd) {
  try {
    execSync(process.platform === "win32" ? `where ${cmd}` : `which ${cmd}`, { stdio: "ignore" });
    return true;
  } catch {
    return false;
  }
}

async function testAuth() {
  console.log("Comprobando si CodeMie CLI está instalado...");
  const hasCli = checkCli("codemie");
  console.log("¿CodeMie CLI presente?:", hasCli);

  if (hasCli) {
    try {
      const statusOut = execSync("codemie profile status", { encoding: "utf8" });
      console.log("Status output:", statusOut.trim());
    } catch (e) {
      console.log("Status error/output:", (e.stdout || e.message || "").trim());
    }
  }
}

testAuth();
