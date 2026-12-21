import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Panel, PanelGroup, PanelResizeHandle, type ImperativePanelHandle } from "react-resizable-panels";
import {
  BookOpen, ClipboardCheck, FileCheck2, FlaskConical, FolderKanban, LayoutDashboard, NotebookPen, PanelLeft, PanelLeftClose, PanelRight, Power,
  Search, Settings, Table2, TextSearch,
} from "lucide-react";
import { FilaTrabalho } from "./FilaTrabalho";
import { useEpisteme } from "../contexto";
import { irPara, linkBusca, type Rota } from "../rotas";
import type { ResumoIndexacao } from "../tipos";
import { api, formatarData } from "../api";

const MENU: { rota: Rota["nome"][]; destino: string; rotulo: string; icone: ReactNode }[] = [
  { rota: ["visao-geral"], destino: "#/", rotulo: "Visão geral", icone: <LayoutDashboard aria-hidden size={17} /> },
  { rota: ["projetos", "projeto"], destino: "#/projetos", rotulo: "Projetos", icone: <FolderKanban aria-hidden size={17} /> },
  { rota: ["biblioteca", "documento"], destino: "#/biblioteca", rotulo: "Biblioteca", icone: <BookOpen aria-hidden size={17} /> },
  { rota: ["busca"], destino: "#/busca", rotulo: "Busca no texto", icone: <TextSearch aria-hidden size={17} /> },
  { rota: ["revisao"], destino: "#/revisao", rotulo: "Revisão de metadados", icone: <FileCheck2 aria-hidden size={17} /> },
  { rota: ["fichamentos"], destino: "#/fichamentos", rotulo: "Fichamentos", icone: <NotebookPen aria-hidden size={17} /> },
  { rota: ["evidencias"], destino: "#/evidencias/matrizes", rotulo: "Evidências", icone: <Table2 aria-hidden size={17} /> },
  { rota: ["investigacoes"], destino: "#/investigacoes", rotulo: "Investigação", icone: <Search aria-hidden size={17} /> },
];

const PLANEJADOS: { rotulo: string; icone: ReactNode; incremento: string }[] = [
  { rotulo: "Laboratório", icone: <FlaskConical aria-hidden size={17} />, incremento: "fase P1/P2" },
  { rotulo: "Auditoria", icone: <ClipboardCheck aria-hidden size={17} />, incremento: "fase P1" },
];

export function Layout({ rota, children, direita, semMargem }: { rota: Rota; children: ReactNode; direita?: ReactNode; semMargem?: boolean }) {
  const { estado, projetos, projetoAtivoId, definirProjetoAtivo, confirmar, avisarErro } = useEpisteme();
  const menuRef = useRef<ImperativePanelHandle>(null);
  const direitaRef = useRef<ImperativePanelHandle>(null);
  const [consulta, setConsulta] = useState(rota.nome === "busca" ? rota.q : "");
  const [compacto, setCompacto] = useState(() => localStorage.getItem("episteme.menuCompacto") === "1");
  const [filaAberta, setFilaAberta] = useState(false);
  const definirCompacto = (v: boolean) => { setCompacto(v); localStorage.setItem("episteme.menuCompacto", v ? "1" : "0"); };
  useEffect(() => { if (rota.nome === "busca") setConsulta(rota.q); }, [rota]);
  const buscar = (e: FormEvent) => {
    e.preventDefault();
    if (consulta.trim()) irPara(linkBusca(consulta.trim(), projetoAtivoId ? "projeto" : "biblioteca").slice(1));
  };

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
          title={projetos.find((p) => p.id === projetoAtivoId)?.titulo ?? "Nenhum projeto ativo (biblioteca central)"}
          value={projetoAtivoId ?? ""}
          onChange={(e) => definirProjetoAtivo(e.target.value || null)}
        >
          <option value="">Nenhum (biblioteca central)</option>
          {projetos.map((p) => (
            <option key={p.id} value={p.id} title={p.titulo}>{nomeExibicao(p.titulo, p.nome_curto)}</option>
          ))}
        </select>
        <div className="espaco" />
        <form role="search" className="busca-global" onSubmit={buscar}>
          <label htmlFor="busca-global" className="visualmente-oculto">Buscar no texto dos documentos</label>
          <Search size={15} aria-hidden />
          <input
            id="busca-global" type="search" value={consulta} onChange={(e) => setConsulta(e.target.value)}
            placeholder={projetoAtivoId ? "Buscar no texto (projeto ativo)" : "Buscar no texto da biblioteca"}
          />
        </form>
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
        <Panel ref={menuRef} id="menu" order={1} defaultSize={16} minSize={11} maxSize={26} collapsible collapsedSize={3.6}
          onCollapse={() => definirCompacto(true)} onExpand={() => definirCompacto(false)}>
          <aside className={`menu${compacto ? " compacto" : ""}`} aria-label="Menu principal">
            <nav>
              {MENU.map((m) => (
                <a key={m.destino} href={m.destino} className="item-menu" title={m.rotulo} aria-label={m.rotulo} aria-current={m.rota.includes(rota.nome) ? "page" : undefined}>
                  {m.icone} <span className="rotulo-menu">{m.rotulo}</span>
                </a>
              ))}
              <div className="grupo">Planejados</div>
              {PLANEJADOS.map((m) => (
                <span key={m.rotulo} className="item-menu planejado" aria-disabled="true" title={`Módulo planejado (${m.incremento}). Ainda não disponível.`}>
                  {m.icone} <span className="rotulo-menu">{m.rotulo}</span>
                  <span className="etiqueta-planejado rotulo-menu">Planejado</span>
                </span>
              ))}
              <div className="grupo">Sistema</div>
              <a href="#/configuracoes" className="item-menu" title="Configurações" aria-label="Configurações" aria-current={rota.nome === "configuracoes" ? "page" : undefined}>
                <Settings aria-hidden size={17} /> <span className="rotulo-menu">Configurações</span>
              </a>
              <button className="item-menu botao-compactar" title={compacto ? "Expandir o menu" : "Recolher o menu para ícones"}
                aria-label={compacto ? "Expandir o menu" : "Recolher o menu para ícones"} onClick={() => alternar(menuRef)}>
                {compacto ? <PanelLeft aria-hidden size={17} /> : <PanelLeftClose aria-hidden size={17} />} <span className="rotulo-menu">Recolher menu</span>
              </button>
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
        <StatusIndexacao aoAbrir={() => setFilaAberta(true)} />
        <span><span className="ponto inativo" aria-hidden />IA generativa: não incluída nesta versão</span>
      </footer>
      {filaAberta && <FilaTrabalho aoFechar={() => setFilaAberta(false)} />}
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

/** Nome curto quando definido; senão, o título abreviado (o título completo fica na dica). */
export function nomeExibicao(titulo: string, curto: string | null | undefined, limite = 38): string {
  if (curto) return curto;
  return titulo.length > limite ? `${titulo.slice(0, limite - 1).trimEnd()}…` : titulo;
}

function StatusIndexacao({ aoAbrir }: { aoAbrir: () => void }) {
  const [r, setR] = useState<ResumoIndexacao | null>(null);
  useEffect(() => {
    let vivo = true;
    let espera: number | undefined;
    const ciclo = async () => {
      let ativo = false;
      try {
        const dados = await api.get<ResumoIndexacao>("/api/indexacao");
        if (!vivo) return;
        setR(dados);
        ativo = dados.pendentes + dados.processando > 0;
      } catch { /* o rodapé não deve gerar alertas */ }
      if (vivo) espera = window.setTimeout(ciclo, ativo ? 2000 : 10000);
    };
    void ciclo();
    return () => { vivo = false; window.clearTimeout(espera); };
  }, []);
  if (!r) return null;
  const fila = r.pendentes + r.processando;
  let texto = "Indexação: em dia";
  if (r.pausado) {
    texto = `Indexação pausada${fila ? ` · ${fila} na fila` : ""}`;
  } else if (r.atual) {
    texto = `Indexando: página ${r.atual.paginas_processadas} de ${r.atual.total_paginas ?? "?"}` + (fila > 1 ? ` · ${fila - 1} na fila` : "");
  } else if (fila) texto = `Indexação: ${fila} na fila`;
  const extras = [r.erros ? `${r.erros} com erro` : "", r.cancelados ? `${r.cancelados} interrompido(s)` : ""].filter(Boolean).join(", ");
  return (
    <button className="link-rodape" onClick={aoAbrir} title="Abrir a fila de indexação e OCR (pausar, continuar, ver erros). Os originais não são alterados.">
      <span className={`ponto${fila && !r.pausado ? " ocupado" : ""}${r.pausado ? " inativo" : ""}`} aria-hidden />
      {texto}{extras ? ` · ${extras}` : ""}
    </button>
  );
}
