// Identificação offline. Os descritores não expõem métodos de leitura ou gravação.
import { DEVICE_DRIVERS } from "@openmouse/protocol/drivers/registry";
import { readFileSync } from "node:fs";

const marcas = {};
const encontrados = {};
const dispositivos = JSON.parse(readFileSync(0, "utf8"));
for (const driver of DEVICE_DRIVERS) {
  marcas[driver.brand] = (marcas[driver.brand] || 0) + 1;
  for (const item of dispositivos) {
    try {
      if (!driver.supports(item)) continue;
      const client = driver.create(item);
      const nome = client?.displayName?.() || driver.brand;
      if (typeof nome === "string") {
        const lista = encontrados[item.id] ??= [];
        if (!lista.includes(nome)) lista.push(nome);
      }
    } catch {
      // Algumas famílias exigem dados do próprio aparelho para identificar o modelo.
    }
  }
}
process.stdout.write(JSON.stringify({marcas,encontrados}));
