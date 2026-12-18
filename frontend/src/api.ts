// Cliente da API local. Todas as chamadas vão para a mesma origem (127.0.0.1).

export class ErroApi extends Error {
  constructor(public status: number, mensagem: string, public dados: unknown = null) {
    super(mensagem);
  }
}

async function requisitar<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  const init: RequestInit = { method: metodo, credentials: "same-origin", headers: {} };
  const cabecalhos = init.headers as Record<string, string>;
  if (metodo !== "GET") cabecalhos["X-Episteme"] = "1";
  if (corpo instanceof FormData) {
    init.body = corpo;
  } else if (corpo !== undefined) {
    cabecalhos["Content-Type"] = "application/json";
    init.body = JSON.stringify(corpo);
  }
  let resp: Response;
  try {
    resp = await fetch(caminho, init);
  } catch {
    throw new ErroApi(0, "Não foi possível falar com o serviço local do Episteme. Ele pode ter sido encerrado.");
  }
  const tipo = resp.headers.get("content-type") ?? "";
  const dados = tipo.includes("application/json") ? await resp.json() : null;
  if (!resp.ok) {
    const msg = (dados && (dados as { detalhe?: string }).detalhe) || `Erro ${resp.status}`;
    throw new ErroApi(resp.status, msg, dados);
  }
  return dados as T;
}

export const api = {
  get: <T>(c: string) => requisitar<T>("GET", c),
  post: <T>(c: string, corpo?: unknown) => requisitar<T>("POST", c, corpo),
  put: <T>(c: string, corpo?: unknown) => requisitar<T>("PUT", c, corpo),
  del: <T>(c: string) => requisitar<T>("DELETE", c),
};

export function formatarData(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

export function formatarTamanho(bytes: number | null | undefined): string {
  if (bytes == null) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1).replace(".", ",")} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1).replace(".", ",")} MB`;
}
