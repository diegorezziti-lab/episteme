// Copia fontes padrão, cmaps e wasm do PDF.js para public/pdfjs (servidos localmente, sem CDN).
import { cpSync, rmSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const raiz = join(dirname(fileURLToPath(import.meta.url)), "..");
const origem = join(raiz, "node_modules", "pdfjs-dist");
const destino = join(raiz, "public", "pdfjs");
rmSync(destino, { recursive: true, force: true });
mkdirSync(destino, { recursive: true });
for (const pasta of ["standard_fonts", "cmaps", "wasm", "iccs"]) {
  cpSync(join(origem, pasta), join(destino, pasta), { recursive: true });
}
cpSync(join(origem, "LICENSE"), join(destino, "LICENSE"));
console.log("PDF.js: recursos copiados para public/pdfjs");
