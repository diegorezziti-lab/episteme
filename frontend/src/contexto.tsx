import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api, ErroApi } from "./api";
import type { EstadoSistema, Projeto, Tema } from "./tipos";

type TipoAviso = "sucesso" | "erro" | "atencao" | "informacao";
interface Aviso { id: number; texto: string; tipo: TipoAviso }
interface PedidoConfirmacao {
  titulo: string;
  mensagem: string;
  rotuloConfirmar?: string;
  perigo?: boolean;
  resolver: (ok: boolean) => void;
}

interface ValorContexto {
  estado: EstadoSistema | null;
  erroConexao: string | null;
  recarregarEstado: () => Promise<void>;
  projetos: Projeto[];
  recarregarProjetos: () => Promise<void>;
  projetoAtivoId: string | null;
  definirProjetoAtivo: (id: string | null) => void;
  avisar: (texto: string, tipo?: TipoAviso) => void;
  avisarErro: (e: unknown) => void;
  confirmar: (opcoes: Omit<PedidoConfirmacao, "resolver">) => Promise<boolean>;
  tema: Tema;
  definirTema: (t: Tema) => Promise<void>;
}

const Contexto = createContext<ValorContexto | null>(null);
const CHAVE_PROJETO = "episteme.projetoAtivo";
const CHAVE_TEMA = "episteme.tema";

function aplicarTema(t: Tema) {
  const escuroSistema = window.matchMedia("(prefers-color-scheme: dark)").matches;
  const efetivo = t === "automatico" ? (escuroSistema ? "escuro" : "claro") : t;
  document.documentElement.dataset.tema = efetivo;
}

export function ProvedorEpisteme({ children }: { children: ReactNode }) {
  const [estado, setEstado] = useState<EstadoSistema | null>(null);
  const [erroConexao, setErroConexao] = useState<string | null>(null);
  const [projetos, setProjetos] = useState<Projeto[]>([]);
  const [projetoAtivoId, setProjetoAtivoId] = useState<string | null>(() => localStorage.getItem(CHAVE_PROJETO));
  const [avisos, setAvisos] = useState<Aviso[]>([]);
  const [pedido, setPedido] = useState<PedidoConfirmacao | null>(null);
  const [tema, setTema] = useState<Tema>(() => (localStorage.getItem(CHAVE_TEMA) as Tema) || "automatico");
  const contador = useRef(0);

  useEffect(() => {
    aplicarTema(tema);
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const ouvir = () => aplicarTema(tema);
    mq.addEventListener("change", ouvir);
    return () => mq.removeEventListener("change", ouvir);
  }, [tema]);

  const avisar = useCallback((texto: string, tipo: TipoAviso = "sucesso") => {
    const id = ++contador.current;
    setAvisos((a) => [...a, { id, texto, tipo }].slice(-3));
    window.setTimeout(() => setAvisos((a) => a.filter((x) => x.id !== id)), tipo === "erro" ? 9000 : 5000);
  }, []);

  const avisarErro = useCallback(
    (e: unknown) => avisar(e instanceof Error ? e.message : "Erro inesperado.", "erro"),
    [avisar],
  );

  const recarregarEstado = useCallback(async () => {
    try {
      const e = await api.get<EstadoSistema>("/api/sistema/estado");
      setEstado(e);
      setErroConexao(null);
      if (!localStorage.getItem(CHAVE_TEMA)) setTema(e.tema);
    } catch (e) {
      setErroConexao(
        e instanceof ErroApi && e.status === 401
          ? "Sessão inválida. Abra o Episteme pelo atalho da área de trabalho ou pelo script iniciar."
          : e instanceof Error ? e.message : "Serviço indisponível.",
      );
    }
  }, []);

  const recarregarProjetos = useCallback(async () => {
    try {
      const lista = await api.get<Projeto[]>("/api/projetos");
      setProjetos(lista);
      setProjetoAtivoId((atual) => (atual && !lista.some((p) => p.id === atual) ? null : atual));
    } catch {
      /* erro de conexão já é exibido pelo estado */
    }
  }, []);

  useEffect(() => {
    void recarregarEstado();
    void recarregarProjetos();
  }, [recarregarEstado, recarregarProjetos]);

  useEffect(() => {
    if (projetoAtivoId) localStorage.setItem(CHAVE_PROJETO, projetoAtivoId);
    else localStorage.removeItem(CHAVE_PROJETO);
  }, [projetoAtivoId]);

  const confirmar = useCallback(
    (opcoes: Omit<PedidoConfirmacao, "resolver">) =>
      new Promise<boolean>((resolver) => setPedido({ ...opcoes, resolver })),
    [],
  );

  const definirTema = useCallback(async (t: Tema) => {
    setTema(t);
    localStorage.setItem(CHAVE_TEMA, t);
    try {
      await api.put("/api/sistema/preferencias", { tema: t });
    } catch {
      /* a preferência local continua valendo */
    }
  }, []);

  const valor = useMemo<ValorContexto>(
    () => ({
      estado, erroConexao, recarregarEstado, projetos, recarregarProjetos,
      projetoAtivoId, definirProjetoAtivo: setProjetoAtivoId,
      avisar, avisarErro, confirmar, tema, definirTema,
    }),
    [estado, erroConexao, recarregarEstado, projetos, recarregarProjetos, projetoAtivoId, avisar, avisarErro, confirmar, tema, definirTema],
  );

  return (
    <Contexto.Provider value={valor}>
      {children}
      <div className="avisos-flutuantes" role="status" aria-live="polite">
        {avisos.map((a) => (
          <div key={a.id} className={`aviso ${a.tipo}`} onClick={() => setAvisos((l) => l.filter((x) => x.id !== a.id))} title="Clique para fechar">
            {a.texto}
          </div>
        ))}
      </div>
      {pedido && (
        <DialogoConfirmacao
          pedido={pedido}
          fechar={(ok) => {
            pedido.resolver(ok);
            setPedido(null);
          }}
        />
      )}
    </Contexto.Provider>
  );
}

function DialogoConfirmacao({ pedido, fechar }: { pedido: PedidoConfirmacao; fechar: (ok: boolean) => void }) {
  const cancelarRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    cancelarRef.current?.focus();
    const tecla = (e: KeyboardEvent) => e.key === "Escape" && fechar(false);
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, [fechar]);
  return (
    <div className="fundo-modal" onMouseDown={(e) => e.target === e.currentTarget && fechar(false)}>
      <div className="modal" role="alertdialog" aria-modal="true" aria-labelledby="titulo-confirmacao" aria-describedby="texto-confirmacao">
        <h2 id="titulo-confirmacao">{pedido.titulo}</h2>
        <div className="modal-corpo">
          <p id="texto-confirmacao">{pedido.mensagem}</p>
          <div className="acoes">
            <button ref={cancelarRef} className="botao" onClick={() => fechar(false)}>Cancelar</button>
            <button className={`botao ${pedido.perigo ? "perigo" : "primario"}`} onClick={() => fechar(true)}>
              {pedido.rotuloConfirmar ?? "Confirmar"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

export function useEpisteme(): ValorContexto {
  const c = useContext(Contexto);
  if (!c) throw new Error("useEpisteme fora do provedor");
  return c;
}
