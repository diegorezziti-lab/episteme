import { useRef, type ReactNode } from "react";
import { Panel, PanelGroup, PanelResizeHandle, type ImperativePanelHandle } from "react-resizable-panels";
import {
  BookOpen, ClipboardCheck, FlaskConical, FolderKanban, LayoutDashboard, PanelLeft, PanelRight, Power,
  Search, Settings, Table2,
} from "lucide-react";
import { useEpisteme } from "../contexto";
import { irPara, type Rota } from "../rotas";
import { api, formatarData } from "../api";

const MENU: { rota: Rota["nome"][]; destino: string; rotulo: string; icone: ReactNode }[] = [
  { rota: ["visao-geral"], destino: "#/", rotulo: "Visão geral", icone: <LayoutDashboard aria-hidden size={17} /> },
  { rota: ["projetos", "projeto"], destino: "#/projetos", rotulo: "Projetos", icone: <FolderKanban aria-hidden size={17} /> },
  { rota: ["biblioteca", "documento"], destino: "#/biblioteca", rotulo: "Biblioteca", icone: <BookOpen aria-hidden size={17} /> },
];

const PLANEJADOS: { rotulo: string; icone: ReactNode; incremento: string }[] = [
  { rotulo: "Investigação", icone: <Search aria-hidden size={17} />, incremento: "Incremento C" },
  { rotulo: "Evidências", icone: <Table2 aria-hidden size={17} />, incremento: "Incremento D" },
  { rotulo: "Laboratório", icone: <FlaskConical aria-hidden size={17} />, incremento: "fase P1/P2" },
  { rotulo: "Auditoria", icone: <ClipboardCheck aria-hidden size={17} />, incremento: "fase P1" },
];

export function Layout({ rota, children, direita, semMargem }: { rota: Rota; children: ReactNode; direita?: ReactNode; semMargem?: boolean }) {
  const { estado, projetos, projetoAtivoId, definirProjetoAtivo, confirmar, avisarErro } = useEpisteme();
  const menuRef = useRef<ImperativePanelHandle>(null);
  const direitaRef = useRef<ImperativePanelHandle>(null);

  const alternar = (ref: React.RefObject<ImperativePanelHandle | null>) => {
    const p = ref.current;
    if (!p) return;
    if (p.isCollapsed()) p.expand();
    else p.collapse();
  };

  const encerrar = async () => {
    const ok = await confirmar({
      titulo: "Encerrar o Episteme?",
      mensagem: "O serviço local será desligado. Seus dados ficam salvos. Para voltar, use o atalho da área de trabalho.",
      rotuloConfirmar: "Encerrar",
    });
    if (!ok) return;
    try {
      await api.post("/api/sistema/encerrar");
      document.body.innerHTML =
        '<main style="font-family:Segoe UI,system-ui,sans-serif;padding:48px;max-width:640px;margin:auto">' +
        "<h1>Episteme encerrado</h1><p>O serviço local foi desligado. Você pode fechar esta aba.</p></main>";
    } catch (e) {
      avisarErro(e);
    }
  };

  return (
    <div className="app">
      <a href="#conteudo" className="visualmente-oculto">Ir para o conteúdo</a>
      <header className="barra">
        <div className="marca" aria-label="Episteme">
          <svg viewBox="0 0 64 64" aria-hidden><rect width="64" height="64" rx="12" fill="#244650" /><path d="M20 18h24v5H26v7h15v5H26v7h18v5H20z" fill="#BBA47A" /></svg>
          Episteme
        </div>
        <button className="botao-barra" onClick={() => alternar(menuRef)} title="Mostrar ou ocultar o menu" aria-label="Mostrar ou ocultar o menu">
          <PanelLeft size={16} aria-hidden />
        </button>
        <label htmlFor="seletor-projeto">Projeto ativo</label>
        <select
          id="seletor-projeto"
          value={projetoAtivoId ?? ""}
          onChange={(e) => definirProjetoAtivo(e.target.value || null)}
        >
          <option value="">Nenhum (biblioteca central)</option>
          {projetos.map((p) => (
            <option key={p.id} value={p.id}>{p.titulo}</option>
          ))}
        </select>
        <div className="espaco" />
        <button className="botao-barra" onClick={() => alternar(direitaRef)} title="Mostrar ou ocultar o painel lateral" aria-label="Mostrar ou ocultar o painel lateral">
          <PanelRight size={16} aria-hidden />
        </button>
        {estado?.encerramento_disponivel && (
          <button className="botao-barra" onClick={encerrar}>
            <Power size={15} aria-hidden /> Encerrar
          </button>
        )}
      </header>

      <PanelGroup direction="horizontal" className="corpo" autoSaveId="episteme-paineis">
        <Panel ref={menuRef} id="menu" order={1} defaultSize={16} minSize={11} maxSize={26} collapsible collapsedSize={0}>
          <aside className="menu" aria-label="Menu principal">
            <nav>
              {MENU.map((m) => (
                <a key={m.destino} href={m.destino} className="item-menu" aria-current={m.rota.includes(rota.nome) ? "page" : undefined}>
                  {m.icone} {m.rotulo}
                </a>
              ))}
              <div className="grupo">Planejados</div>
              {PLANEJADOS.map((m) => (
                <span key={m.rotulo} className="item-menu planejado" aria-disabled="true" title={`Módulo planejado (${m.incremento}). Ainda não disponível.`}>
                  {m.icone} {m.rotulo}
                  <span className="etiqueta-planejado">Planejado</span>
                </span>
              ))}
              <div className="grupo">Sistema</div>
              <a href="#/configuracoes" className="item-menu" aria-current={rota.nome === "configuracoes" ? "page" : undefined}>
                <Settings aria-hidden size={17} /> Configurações
              </a>
            </nav>
          </aside>
        </Panel>
        <PanelResizeHandle className="alca" />
        <Panel id="centro" order={2} minSize={35}>
          <main id="conteudo" className={`centro${semMargem ? " sem-margem" : ""}`} tabIndex={-1}>
            {children}
          </main>
        </Panel>
        <PanelResizeHandle className="alca" />
        <Panel ref={direitaRef} id="direita" order={3} defaultSize={26} minSize={18} maxSize={45} collapsible collapsedSize={0}>
          <aside className="painel-direito" aria-label="Painel de propriedades">
            {direita ?? <PainelPadrao />}
          </aside>
        </Panel>
      </PanelGroup>

      <footer className="rodape">
        <span><span className="ponto" aria-hidden />Serviço local ativo · v{estado?.versao ?? "—"}</span>
        <span title={estado?.pasta_dados}>Dados: {estado?.pasta_dados ?? "—"}</span>
        <span>Último backup: {estado?.ultimo_backup ? formatarData(estado.ultimo_backup.modificado_em) : "nenhum"}</span>
        <span><span className="ponto inativo" aria-hidden />IA local: não incluída nesta versão</span>
      </footer>
    </div>
  );
}

function PainelPadrao() {
  return (
    <div>
      <h3>Propriedades</h3>
      <p className="subtitulo">Selecione um documento na biblioteca para ver e editar seus metadados aqui.</p>
      <button className="botao discreto" onClick={() => irPara("/biblioteca")}>Abrir a biblioteca</button>
    </div>
  );
}
