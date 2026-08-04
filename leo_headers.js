/**
 * leo_headers.js — Generador de headers de autenticación para LEO UdeG
 *
 * Replica la lógica del frontend de LEO para generar:
 *   - Authorization: Bearer <JWT RS256>
 *   - Authorization-Key: Bearer <token cifrado>
 *
 * Uso: node leo_headers.js <session_token>
 * Salida: JSON con { authorization, authorizationKey }
 */
"use strict";

const fs = require("fs");
const path = require("path");

// ── Módulo de cifrado (replica módulo 9988 del bundle LEO) ─────────────────
function makeCrypto(key) {
  const SEP = "~";
  const mirror = (e) => 122 - e + 1;
  const repeat = (times) => {
    let str = "";
    if (times > 0) {
      let r = Math.floor(times / key.length + 1);
      for (let i = 0; i < r; i++) str += key;
    }
    return str.substring(0, times);
  };
  return {
    dc(e = "") {
      if (!e || !e.includes(SEP)) return undefined;
      const prefix = e.substring(0, e.indexOf(SEP));
      const prefLen = prefix.length;
      const shift = e.substring(e.indexOf(SEP) + 1, e.indexOf(SEP) + 2).charCodeAt(0);
      const mod = mirror(shift);
      const pad = repeat(prefLen);
      let result = "";
      for (let i = 0; i < prefLen; i++) {
        let acc = prefix.charCodeAt(i) - pad.charCodeAt(i);
        if (acc < 0) acc = mod + acc;
        result += String.fromCharCode(acc + shift);
      }
      return result;
    },
    nc(e = "") {
      if (!e || e.length <= 0) return undefined;
      const len = e.length;
      const base = Math.floor(15 * Math.random() + 33);
      const mod = mirror(base);
      const pad = repeat(len);
      let result = "";
      for (let t = 0; t < len; t++) {
        const acc = e.charCodeAt(t) - base + pad.charCodeAt(t) - base;
        result += String.fromCharCode((acc % mod) + base);
      }
      return result + SEP + String.fromCharCode(base);
    },
    nd(e = "") {
      if (!e || !e.includes(SEP)) return undefined;
      const n = e.indexOf(SEP);
      const r = e.slice(0, n);
      const o = e.slice(n + 1, n + 2);
      const a = e.slice(n + 2);
      const i = r.slice(0, a);
      return r.slice(a) + i + SEP + o;
    },
  };
}

// ── Constantes del bundle ──────────────────────────────────────────────────
const MASTER_HASH = "b8d0343efc18fb979821e53db80b8496";
const OBF_AUTH_KEY = "yvICnGtE@IENOuAv$tIFLyABLAALnMBI~$4";

// Clave privada RSA en caché local
const CACHE_FILE = path.join(__dirname, ".leo_rsa_key_cache");

async function getPrivateKeyPem() {
  if (fs.existsSync(CACHE_FILE)) {
    const pem = fs.readFileSync(CACHE_FILE, "utf8");
    if (pem.includes("BEGIN PRIVATE KEY")) {
      return pem;
    }
  }
  throw new Error("Clave privada RSA no disponible en el caché (.leo_rsa_key_cache).");
}

// ── Generar Authorization-Key desde session token ─────────────────────────
function generateAuthorizationKey(sessionToken) {
  const c = makeCrypto(MASTER_HASH);
  const deobf = c.nd(OBF_AUTH_KEY);
  const realKey = c.dc(deobf);
  const c2 = makeCrypto(realKey);
  return "Bearer " + c2.nc(sessionToken);
}

// ── Generar JWT RS256 ─────────────────────────────────────────────────────
async function generateJWT(sessionToken) {
  const { importPKCS8, SignJWT } = await import("jose");
  const pem = await getPrivateKeyPem();
  const privateKey = await importPKCS8(pem, "RS256");
  const now = Math.floor(Date.now() / 1000);
  
  // El iss estático real extraído del bundle de LEO
  const iss = "I0wzMC00THVNbjBzKg==";

  const jwt = await new SignJWT({ iss })
    .setProtectedHeader({ alg: "RS256" })
    .setIssuedAt(now)
    .setExpirationTime(now + 60)
    .sign(privateKey);
  
  return "Bearer " + jwt;
}

// ── Main ──────────────────────────────────────────────────────────────────
async function main() {
  const sessionToken = process.argv[2];
  if (!sessionToken) {
    process.stderr.write("Uso: node leo_headers.js <session_token>\n");
    process.exit(1);
  }

  try {
    const [authorization, authorizationKey] = await Promise.all([
      generateJWT(sessionToken),
      Promise.resolve(generateAuthorizationKey(sessionToken)),
    ]);
    process.stdout.write(JSON.stringify({ authorization, authorizationKey }) + "\n");
  } catch (e) {
    process.stderr.write("Error: " + e.message + "\n");
    process.exit(1);
  }
}

main();
