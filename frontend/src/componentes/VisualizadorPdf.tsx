// Visualizador com PDF.js: páginas, zoom (largura, página inteira, %), seleção e cópia de texto
// (camada de texto do PDF.js), busca interna com navegação entre ocorrências, destaques coloridos
// e anotações. O PDF original NUNCA é modificado: destaques e anotações ficam no banco do Episteme,
// vinculados ao documento, ao arquivo (SHA-256), à página física e ao projeto ativo.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as pdfjs from "pdfjs-dist";
import type { PDFDocumentProxy, RenderTask } from "pdfjs-dist";
import urlTrabalhador from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import {
  BookMarked, ChevronLeft, ChevronRight, ExternalLink, Maximize2, NotebookPen, PanelLeft, RectangleVertical, ZoomIn, ZoomOut,
} from "lucide-react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import type { Anotacao, Destaque, Documento, ItemBusca, Paginacao } from "../tipos";
import { Modal } from "./FormularioProjeto";
import { NovoFichamento } from "./NovoFichamento";
import { PaginacaoEditorial } from "./PaginacaoEditorial";
import { intervalo } from "../util/paginacao";
import { PainelLeitura, type AbaLeitura, type ResultadoBuscaDoc } from "./PainelLeitura";

pdfjs.GlobalWorkerOptions.workerSrc = urlTrabalhador;

const ZOOM_MIN = 0.25;
const ZOOM_MAX = 4;
type Zoom = number | "largura" | "pagina";

interface Retangulo { x: number; y: number; w: number; h: number }
interface Ocorrencia { rets: Retangulo[] }

/** Dobra como o índice (sem acentos, sem maiúsculas, ligaduras decompostas), com mapa para o original. */
function dobrarComMapa(s: string): { texto: string; mapa: number[] } {
  let texto = "";
  const mapa: number[] = [];
  for (let i = 0; i < s.length; i++) {
    const base = s[i].normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("pt-BR");
    for (const c of base) { texto += c; mapa.push(i); }
  }
  return { texto, mapa };
}

const dobrar = (s: string) => dobrarComMapa(s).texto;

interface Fichas { valor: string; no: Text; ini: number; fim: number; quebraHifen: boolean }

/** Palavras da camada de texto da página, na ordem, com posição no nó de texto de origem.
 *  ``quebraHifen`` marca a palavra que termina um trecho com hífen seguido de outro trecho
 *  começando por letra (hifenização de fim de linha possível). */
function fichasDaCamada(cont: HTMLElement): Fichas[] {
  const out: Fichas[] = [];
  const nos: Text[] = [];
  cont.querySelectorAll("span").forEach((span) => {
    const no = span.firstChild;
    if (no && no.nodeType === Node.TEXT_NODE) nos.push(no as Text);
  });
  nos.forEach((no) => {
    const bruto = no.textContent ?? "";
    const { texto, mapa } = dobrarComMapa(bruto);
    const re = /[\p{L}\p{N}]+/gu;
    let m: RegExpExecArray | null;
    let ultima: Fichas | null = null;
    while ((m = re.exec(texto))) {
      ultima = { valor: m[0], no, ini: mapa[m.index], fim: mapa[m.index + m[0].length - 1] + 1, quebraHifen: false };
      out.push(ultima);
    }
    if (ultima && /^[-\u00ad\u2010\u2011]\s*$/.test(bruto.slice(ultima.fim))) ultima.quebraHifen = true;
  });
  return out;
}

function localizarNaCamada(cont: HTMLElement, itens: ItemBusca[], base: DOMRect): Retangulo[][] {
  const fichas = fichasDaCamada(cont);
  const achadas: { ordem: number; rets: Retangulo[] }[] = [];
  for (const it of itens) {
    const alvo = it.palavras.map(dobrar).filter(Boolean);
    if (!alvo.length) continue;
    // Tenta casar alvo[k..] a partir da ficha j; devolve o índice da última ficha usada ou -1.
    const casar = (j: number, k: number): number => {
      if (j >= fichas.length) return -1;
      const ultimo = k === alvo.length - 1;
      const igual = (v: string) => (ultimo && it.prefixo ? v.startsWith(alvo[k]) : v === alvo[k]);
      if (igual(fichas[j].valor)) {
        if (ultimo) return j;
        const r = casar(j + 1, k + 1);
        if (r >= 0) return r;
      }
      if (fichas[j].quebraHifen && j + 1 < fichas.length && igual(fichas[j].valor + fichas[j + 1].valor)) {
        if (ultimo) return j + 1;
        return casar(j + 2, k + 1);
      }
      return -1;
    };
    for (let j = 0; j < fichas.length; j++) {
      const fim = casar(j, 0);
      if (fim < 0) continue;
      const r = document.createRange();
      r.setStart(fichas[j].no, fichas[j].ini);
      r.setEnd(fichas[fim].no, fichas[fim].fim);
      achadas.push({ ordem: j, rets: retangulosRelativos(r.getClientRects(), base) });
    }
  }
  achadas.sort((a, b) => a.ordem - b.ordem);
  return achadas.map((a) => a.rets);
}

function retangulosRelativos(rects: DOMRectList | DOMRect[], base: DOMRect): Retangulo[] {
  const out: Retangulo[] = [];
  for (const r of Array.from(rects)) {
    if (r.width < 1 || r.height < 1) continue;
    out.push({ x: (r.left - base.left) / base.width, y: (r.top - base.top) / base.height, w: r.width / base.width, h: r.height / base.height });
  }
  return out;
}

/** Une retângulos da mesma linha (a seleção do navegador gera um por trecho de texto). */
function unirPorLinha(rets: Retangulo[]): Retangulo[] {
  const ordenados = [...rets].sort((a, b) => a.y - b.y || a.x - b.x);
  const out: Retangulo[] = [];
  for (const r of ordenados) {
    const u = out[out.length - 1];
    if (u && Math.abs(u.y - r.y) < u.h * 0.5 && r.x <= u.x + u.w + 0.01) {
      const fim = Math.max(u.x + u.w, r.x + r.w);
      u.y = Math.min(u.y, r.y);
      u.h = Math.max(u.h, r.h);
      u.w = fim - u.x;
    } else out.push({ ...r });
  }
  return out.slice(0, 500);
}

export function VisualizadorPdf({
  documentoId, url, titulo, paginaInicial, buscaInicial, projetoId, aoAbrirExterno,
}: {
  documentoId: string; url: string; titulo: string; paginaInicial?: number; buscaInicial?: string;
  projetoId: string | null; aoAbrirExterno: () => void;
}) {
  const { avisar, avisarErro } = useEpisteme();
  const [pdf, setPdf] = useState<PDFDocumentProxy | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [pagina, setPagina] = useState(paginaInicial ?? 1);
  const [entradaPagina, setEntradaPagina] = useState(String(paginaInicial ?? 1));
  const [zoom, setZoom] = useState<Zoom>("largura");
  const [estadoCarregado, setEstadoCarregado] = useState(false);
  const [renderizando, setRenderizando] = useState(false);
  const [escalaEfetiva, setEscalaEfetiva] = useState(1);
  const [dimArea, setDimArea] = useState({ w: 0, h: 0 });
  const [versaoTexto, setVersaoTexto] = useState(0); // muda quando a camada de texto termina de desenhar
  const [painelAberto, setPainelAberto] = useState(true);
  const [aba, setAba] = useState<AbaLeitura>(buscaInicial ? "busca" : "destaques");

  const canvas = useRef<HTMLCanvasElement>(null);
  const camadaTexto = useRef<HTMLDivElement>(null);
  const paginaEl = useRef<HTMLDivElement>(null);
  const area = useRef<HTMLDivElement>(null);
  const tarefa = useRef<RenderTask | null>(null);
  const textoTarefa = useRef<pdfjs.TextLayer | null>(null);

  // Busca interna
  const [busca, setBusca] = useState<ResultadoBuscaDoc | null>(null);
  const [paginacao, setPaginacao] = useState<Paginacao | null>(null);
  const [versaoPaginacao, setVersaoPaginacao] = useState(0);
  useEffect(() => { api.get<Paginacao>(`/api/documentos/${documentoId}/paginacao`).then(setPaginacao).catch(() => setPaginacao(null)); }, [documentoId, versaoPaginacao]);
  // UX-014: paginação editorial acessível direto do visualizador
  const [docPaginacao, setDocPaginacao] = useState<Documento | null>(null);
  const abrirPaginacao = () => api.get<Documento>(`/api/documentos/${documentoId}`).then(setDocPaginacao).catch(avisarErro);
  // FIC-001: fichar o trecho selecionado
  const [fichando, setFichando] = useState<{ texto: string; pagina: number } | null>(null);
  const editorialAtual = useMemo(() => {
    const p = paginacao?.paginas.find((x) => x.pagina_fisica === pagina);
    if (!p) return null;
    if (p.origem === "pesquisador") {
      return p.sem_numero
        ? { texto: "sem número editorial", titulo: "Registrado pelo pesquisador" }
        : { texto: intervalo(p.inicio, p.fim), titulo: "Página editorial registrada pelo pesquisador" };
    }
    if (p.origem === "declarada_arquivo") return { texto: `rótulo: ${p.inicio}`, titulo: "Rótulo declarado no arquivo PDF, não confirmado pelo pesquisador" };
    return null;
  }, [paginacao, pagina]);
  const [ocorrencias, setOcorrencias] = useState<Ocorrencia[]>([]);
  const [ocorrenciaAtual, setOcorrenciaAtual] = useState(0);
  const irParaUltimaOcorrencia = useRef(false);

  // Destaques e anotações (do projeto ativo, ou da biblioteca central se nenhum projeto estiver ativo)
  const [destaques, setDestaques] = useState<Destaque[]>([]);
  const [anotacoes, setAnotacoes] = useState<Anotacao[]>([]);
  const [destaqueSelecionado, setDestaqueSelecionado] = useState<string | null>(null);
  const [selecao, setSelecao] = useState<{ texto: string; rets: Retangulo[]; topo: number; esquerda: number } | null>(null);

  const qProjeto = projetoId ? `?projeto_id=${encodeURIComponent(projetoId)}` : "";
  const recarregarMarcacoes = useCallback(async () => {
    try {
      const [h, a] = await Promise.all([
        api.get<Destaque[]>(`/api/documentos/${documentoId}/destaques${qProjeto}`),
        api.get<Anotacao[]>(`/api/documentos/${documentoId}/anotacoes${qProjeto}`),
      ]);
      setDestaques(h);
      setAnotacoes(a);
    } catch (e) { avisarErro(e); }
  }, [documentoId, qProjeto, avisarErro]);
  useEffect(() => { void recarregarMarcacoes(); }, [recarregarMarcacoes]);

  // Carrega o documento
  useEffect(() => {
    let cancelado = false;
    setPdf(null);
    setErro(null);
    const carregamento = pdfjs.getDocument({
      url,
      withCredentials: true,
      enableXfa: false,
      standardFontDataUrl: "/pdfjs/standard_fonts/",
      cMapUrl: "/pdfjs/cmaps/",
      cMapPacked: true,
      wasmUrl: "/pdfjs/wasm/",
      iccUrl: "/pdfjs/iccs/",
    });
    carregamento.promise.then(
      (doc) => { if (!cancelado) setPdf(doc); },
      (e: Error) => { if (!cancelado) setErro(`Não foi possível exibir este PDF no visualizador interno (${e.name}). Use “Abrir externamente”.`); },
    );
    return () => {
      cancelado = true;
      void carregamento.destroy();
    };
  }, [url]);

  // Última página e zoom (P1). Um link com página explícita (ex.: resultado de busca) tem prioridade.
  useEffect(() => {
    setEstadoCarregado(false);
    api.get<{ pagina: number; zoom: string }>(`/api/documentos/${documentoId}/leitura`).then((e) => {
      if (!paginaInicial) setPagina(e.pagina);
      setZoom(e.zoom === "largura" || e.zoom === "pagina" ? e.zoom : Number(e.zoom) || "largura");
    }).catch(() => undefined).finally(() => setEstadoCarregado(true));
  }, [documentoId]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (paginaInicial) setPagina(paginaInicial); }, [paginaInicial]);
  // Grava com atraso (evita uma gravação por tecla) e garante a gravação pendente ao sair do documento.
  const leituraPendente = useRef<{ pagina: number; zoom: string } | null>(null);
  const gravarLeitura = useCallback(() => {
    const dados = leituraPendente.current;
    if (!dados) return;
    leituraPendente.current = null;
    void api.put(`/api/documentos/${documentoId}/leitura`, dados).catch(() => undefined);
  }, [documentoId]);
  useEffect(() => {
    if (!estadoCarregado) return;
    leituraPendente.current = { pagina, zoom: String(zoom) };
    const t = window.setTimeout(gravarLeitura, 800);
    return () => window.clearTimeout(t);
  }, [pagina, zoom, estadoCarregado, gravarLeitura]);
  useEffect(() => {
    window.addEventListener("pagehide", gravarLeitura);
    return () => { window.removeEventListener("pagehide", gravarLeitura); gravarLeitura(); };
  }, [gravarLeitura]);

  useEffect(() => {
    const el = area.current;
    if (!el) return;
    const obs = new ResizeObserver(() => setDimArea({ w: el.clientWidth, h: el.clientHeight }));
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  const total = pdf?.numPages ?? 0;
  useEffect(() => { if (total && pagina > total) setPagina(total); }, [total, pagina]);

  const renderizar = useCallback(async () => {
    if (!pdf || !canvas.current || !camadaTexto.current || !paginaEl.current || pagina > pdf.numPages) return;
    tarefa.current?.cancel();
    textoTarefa.current?.cancel();
    setRenderizando(true);
    setSelecao(null);
    try {
      const pag = await pdf.getPage(pagina);
      const base = pag.getViewport({ scale: 1 });
      const larg = Math.max(dimArea.w, 300) - 48;
      const alt = Math.max(dimArea.h, 300) - 48;
      const escala = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX,
        zoom === "largura" ? larg / base.width : zoom === "pagina" ? Math.min(larg / base.width, alt / base.height) : zoom));
      setEscalaEfetiva(escala);
      const vp = pag.getViewport({ scale: escala });
      const dpr = window.devicePixelRatio || 1;
      const c = canvas.current;
      c.width = Math.floor(vp.width * dpr);
      c.height = Math.floor(vp.height * dpr);
      c.style.width = `${Math.floor(vp.width)}px`;
      c.style.height = `${Math.floor(vp.height)}px`;
      paginaEl.current.style.width = `${Math.floor(vp.width)}px`;
      paginaEl.current.style.height = `${Math.floor(vp.height)}px`;
      paginaEl.current.style.setProperty("--total-scale-factor", String(escala));
      paginaEl.current.style.setProperty("--scale-factor", String(escala));
      const t = pag.render({ canvas: c, viewport: vp, transform: dpr !== 1 ? [dpr, 0, 0, dpr, 0, 0] : undefined });
      tarefa.current = t;
      await t.promise;
      camadaTexto.current.replaceChildren();
      const tl = new pdfjs.TextLayer({ textContentSource: pag.streamTextContent(), container: camadaTexto.current, viewport: vp });
      textoTarefa.current = tl;
      await tl.render();
      setVersaoTexto((v) => v + 1);
    } catch (e) {
      const nome = (e as Error)?.name;
      if (nome !== "RenderingCancelledException" && nome !== "AbortException") setErro("Falha ao desenhar a página.");
    } finally {
      setRenderizando(false);
    }
  }, [pdf, pagina, zoom, dimArea]);

  useEffect(() => { void renderizar(); }, [renderizar]);
  useEffect(() => setEntradaPagina(String(pagina)), [pagina]);

  const irPagina = useCallback((n: number) => { if (total) setPagina(Math.min(total, Math.max(1, n))); }, [total]);
  const mudarZoom = (fator: number) =>
    setZoom(Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, Math.round(escalaEfetiva * fator * 100) / 100)));

  // ---------- Busca interna ----------
  const executarBusca = useCallback(async (q: string) => {
    if (!q.trim()) { setBusca(null); return; }
    try {
      const r = await api.get<ResultadoBuscaDoc>(`/api/documentos/${documentoId}/busca?q=${encodeURIComponent(q)}`);
      setBusca({ ...r, consulta: q });
      if (r.paginas.length && !r.paginas.some((p) => p.pagina === pagina) && !paginaInicial) irPagina(r.paginas[0].pagina);
    } catch (e) { avisarErro(e); }
  }, [documentoId, pagina, paginaInicial, irPagina, avisarErro]);
  useEffect(() => { if (buscaInicial) void executarBusca(buscaInicial); }, [buscaInicial, documentoId]); // eslint-disable-line react-hooks/exhaustive-deps

  // Localiza as ocorrências na camada de texto da página atual, pelas mesmas regras do servidor
  // (INT-003): expressão entre aspas = sequência exata de palavras, mesmo atravessando quebras de
  // linha e trechos distintos da camada de texto; a hifenização de fim de linha é reconhecida.
  useEffect(() => {
    const cont = camadaTexto.current;
    const pg = paginaEl.current;
    if (!cont || !pg || !busca?.itens?.length) { setOcorrencias([]); return; }
    const achadas = localizarNaCamada(cont, busca.itens, pg.getBoundingClientRect());
    setOcorrencias(achadas.map((rets) => ({ rets: unirPorLinha(rets) })));
    setOcorrenciaAtual(irParaUltimaOcorrencia.current ? Math.max(0, achadas.length - 1) : 0);
    irParaUltimaOcorrencia.current = false;
  }, [versaoTexto, busca]);

  const paginasComResultado = useMemo(() => busca?.paginas.map((p) => p.pagina) ?? [], [busca]);
  const proximaOcorrencia = (direcao: 1 | -1) => {
    if (!busca) return;
    const alvo = ocorrenciaAtual + direcao;
    if (alvo >= 0 && alvo < ocorrencias.length) { setOcorrenciaAtual(alvo); return; }
    const outras = direcao === 1 ? paginasComResultado.filter((p) => p > pagina) : paginasComResultado.filter((p) => p < pagina).reverse();
    if (outras.length) {
      irParaUltimaOcorrencia.current = direcao === -1;
      setPagina(outras[0]);
    } else avisar(direcao === 1 ? "Última ocorrência do documento." : "Primeira ocorrência do documento.", "informacao");
  };

  // Rola até a ocorrência atual
  useEffect(() => {
    const oc = ocorrencias[ocorrenciaAtual];
    const pg = paginaEl.current;
    const ar = area.current;
    if (!oc || !pg || !ar || !oc.rets[0]) return;
    const y = pg.offsetTop + oc.rets[0].y * pg.offsetHeight;
    if (y < ar.scrollTop + 40 || y > ar.scrollTop + ar.clientHeight - 60) ar.scrollTo({ top: Math.max(0, y - ar.clientHeight / 3), behavior: "smooth" });
  }, [ocorrencias, ocorrenciaAtual]);

  // ---------- Seleção → destaque ----------
  const aoSoltar = (e: React.MouseEvent) => {
    const sel = window.getSelection();
    const pg = paginaEl.current;
    if (!pg) return;
    if (!sel || sel.isCollapsed) {
      // Clique simples: seleciona o destaque sob o cursor, se houver
      const b = pg.getBoundingClientRect();
      const px = (e.clientX - b.left) / b.width;
      const py = (e.clientY - b.top) / b.height;
      const alvo = destaques.find((h) => h.pagina === pagina && h.retangulos.some(([x, y, w, hh]) => px >= x && px <= x + w && py >= y && py <= y + hh));
      if (alvo) { setDestaqueSelecionado(alvo.id); setPainelAberto(true); setAba("destaques"); }
      setSelecao(null);
      return;
    }
    if (!camadaTexto.current?.contains(sel.anchorNode)) { setSelecao(null); return; }
    const texto = sel.toString().replace(/\s+/g, " ").trim();
    if (!texto) { setSelecao(null); return; }
    const baseRect = pg.getBoundingClientRect();
    const rets = unirPorLinha(retangulosRelativos(sel.getRangeAt(0).getClientRects(), baseRect));
    if (!rets.length) return;
    const ultimo = rets[rets.length - 1];
    setSelecao({ texto, rets, topo: (ultimo.y + ultimo.h) * baseRect.height + 6, esquerda: Math.min(ultimo.x * baseRect.width, baseRect.width - 260) });
  };

  const criarDestaque = async (cor: string, anotar = false) => {
    if (!selecao) return;
    try {
      const h = await api.post<Destaque>(`/api/documentos/${documentoId}/destaques`, {
        projeto_id: projetoId, pagina, cor, trecho: selecao.texto,
        retangulos: selecao.rets.map((r) => [r.x, r.y, r.w, r.h].map((v) => Math.min(1, Math.max(0, v)))),
      });
      window.getSelection()?.removeAllRanges();
      setSelecao(null);
      await recarregarMarcacoes();
      setDestaqueSelecionado(h.id);
      setPainelAberto(true);
      setAba("destaques");
      if (anotar) window.setTimeout(() => document.getElementById(`anotar-${h.id}`)?.focus(), 50);
    } catch (e) { avisarErro(e); }
  };

  const copiar = async () => {
    if (!selecao) return;
    try { await navigator.clipboard.writeText(selecao.texto); avisar("Trecho copiado.", "informacao"); } catch { avisar("Use Ctrl+C para copiar.", "informacao"); }
  };

  // ---------- Teclado ----------
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      const alvo = e.target as HTMLElement;
      const emCampo = ["INPUT", "TEXTAREA", "SELECT"].includes(alvo.tagName);
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "f") {
        e.preventDefault();
        setPainelAberto(true);
        setAba("busca");
        window.setTimeout(() => document.getElementById("busca-no-documento")?.focus(), 30);
        return;
      }
      if (e.key === "F3") { e.preventDefault(); proximaOcorrencia(e.shiftKey ? -1 : 1); return; }
      if (emCampo) return;
      if (e.key === "PageDown" || (e.key === "ArrowRight" && e.altKey)) { e.preventDefault(); irPagina(pagina + 1); }
      if (e.key === "PageUp" || (e.key === "ArrowLeft" && e.altKey)) { e.preventDefault(); irPagina(pagina - 1); }
      if ((e.ctrlKey || e.metaKey) && (e.key === "=" || e.key === "+")) { e.preventDefault(); mudarZoom(1.2); }
      if ((e.ctrlKey || e.metaKey) && e.key === "-") { e.preventDefault(); mudarZoom(1 / 1.2); }
      if (e.key === "Escape") setSelecao(null);
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  });

  const destaquesPagina = destaques.filter((h) => h.pagina === pagina);
  const rotuloZoom = zoom === "largura" ? "Largura" : zoom === "pagina" ? "Página" : `${Math.round(escalaEfetiva * 100)}%`;

  return (
    <div className={`visualizador${painelAberto ? " com-painel" : ""}`}>
      <div className="visualizador-barra" role="toolbar" aria-label="Controles do visualizador">
        <button className="botao discreto" onClick={() => setPainelAberto((v) => !v)} aria-pressed={painelAberto} title="Mostrar ou ocultar o painel de leitura (busca, sumário, destaques)">
          <PanelLeft aria-hidden />
        </button>
        <span className="titulo-doc" title={titulo}>{titulo}</span>
        <button className="botao" onClick={() => irPagina(pagina - 1)} disabled={pagina <= 1} aria-label="Página anterior" title="Página anterior (PageUp)">
          <ChevronLeft aria-hidden />
        </button>
        <label className="visualmente-oculto" htmlFor="pagina-atual">Página atual</label>
        <input
          id="pagina-atual" type="number" min={1} max={total || 1} value={entradaPagina}
          onChange={(e) => setEntradaPagina(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") irPagina(parseInt(entradaPagina, 10) || 1); }}
          onBlur={() => irPagina(parseInt(entradaPagina, 10) || pagina)}
        />
        <span className="subtitulo" aria-live="polite">de {total || "—"}</span>
        {editorialAtual && <span className="chip" title={editorialAtual.titulo}>{editorialAtual.texto}</span>}
        <button className="botao discreto" onClick={() => void abrirPaginacao()} title="Cadastrar ou conferir a paginação editorial (página impressa) deste documento" aria-label="Paginação editorial">
          <BookMarked aria-hidden /><span className="rotulo-opcional">Pág. editorial</span>
        </button>
        <button className="botao" onClick={() => irPagina(pagina + 1)} disabled={!total || pagina >= total} aria-label="Próxima página" title="Próxima página (PageDown)">
          <ChevronRight aria-hidden />
        </button>
        <span className="separador" />
        <button className="botao" onClick={() => mudarZoom(1 / 1.2)} aria-label="Diminuir zoom" title="Diminuir zoom (Ctrl −)"><ZoomOut aria-hidden /></button>
        <span className="subtitulo" style={{ minWidth: 48, textAlign: "center" }} title={`${Math.round(escalaEfetiva * 100)}%`}>{rotuloZoom}</span>
        <button className="botao" onClick={() => mudarZoom(1.2)} aria-label="Aumentar zoom" title="Aumentar zoom (Ctrl +)"><ZoomIn aria-hidden /></button>
        <button className="botao" onClick={() => setZoom("largura")} aria-pressed={zoom === "largura"} title="Ajustar à largura" aria-label="Ajustar à largura"><Maximize2 aria-hidden /><span className="rotulo-opcional">Largura</span></button>
        <button className="botao" onClick={() => setZoom("pagina")} aria-pressed={zoom === "pagina"} title="Página inteira" aria-label="Página inteira"><RectangleVertical aria-hidden /><span className="rotulo-opcional">Página</span></button>
        <button className="botao" onClick={() => setZoom(1)} aria-pressed={zoom === 1}>100%</button>
        <button className="botao" onClick={aoAbrirExterno} title="Abrir o original no aplicativo padrão do Windows" aria-label="Abrir externamente"><ExternalLink aria-hidden /><span className="rotulo-opcional">Externo</span></button>
      </div>
      {painelAberto && (
        <PainelLeitura
          aba={aba} aoMudarAba={setAba} documentoId={documentoId} pagina={pagina} irPagina={irPagina}
          busca={busca} aoBuscar={executarBusca} aoLimparBusca={() => setBusca(null)}
          ocorrencias={ocorrencias.length} ocorrenciaAtual={ocorrenciaAtual} aoNavegar={proximaOcorrencia}
          destaques={destaques} anotacoes={anotacoes} destaqueSelecionado={destaqueSelecionado}
          aoSelecionarDestaque={(h) => { setDestaqueSelecionado(h.id); irPagina(h.pagina); }}
          aoMudarMarcacoes={recarregarMarcacoes} projetoId={projetoId} buscaInicial={buscaInicial}
        />
      )}
      <div className="visualizador-area" ref={area} aria-busy={renderizando}>
        {erro ? (
          <div className="aviso erro" role="alert" style={{ maxWidth: 560, margin: "40px auto", textAlign: "left" }}>{erro}</div>
        ) : !pdf ? (
          <p className="subtitulo">Carregando documento…</p>
        ) : null}
        <div className="pagina-pdf" ref={paginaEl} hidden={!!erro || !pdf} onMouseUp={aoSoltar}>
          <canvas ref={canvas} aria-label={`Página ${pagina} de ${total}`} role="img" />
          <div className="camada-destaques" aria-hidden>
            {destaquesPagina.map((h) =>
              h.retangulos.map(([x, y, w, hh], i) => (
                <div
                  key={`${h.id}-${i}`}
                  className={`destaque cor-${h.cor}${destaqueSelecionado === h.id ? " selecionado" : ""}`}
                  style={{ left: `${x * 100}%`, top: `${y * 100}%`, width: `${w * 100}%`, height: `${hh * 100}%` }}
                />
              )),
            )}
            {ocorrencias.map((o, i) =>
              o.rets.map((r, j) => (
                <div key={`o${i}-${j}`} className={`ocorrencia${i === ocorrenciaAtual ? " atual" : ""}`}
                  style={{ left: `${r.x * 100}%`, top: `${r.y * 100}%`, width: `${r.w * 100}%`, height: `${r.h * 100}%` }} />
              )),
            )}
          </div>
          <div className="textLayer" ref={camadaTexto} />
          {selecao && (
            <div className="barra-selecao" role="toolbar" aria-label="Ações para o trecho selecionado" style={{ top: selecao.topo, left: Math.max(0, selecao.esquerda) }} onMouseUp={(e) => e.stopPropagation()}>
              <span className="subtitulo">Destacar:</span>
              {(["amarelo", "verde", "azul", "rosa"] as const).map((cor) => (
                <button key={cor} className={`amostra cor-${cor}`} aria-label={`Destacar em ${cor}`} title={`Destacar em ${cor}`} onClick={() => void criarDestaque(cor)} />
              ))}
              <button className="botao discreto" onClick={() => void criarDestaque("amarelo", true)}>Destacar e anotar</button>
              <button className="botao discreto" onClick={() => void copiar()}>Copiar</button>
              <button className="botao discreto" title="Criar um fichamento com este trecho, com documento e página registrados" onClick={() => { setFichando({ texto: selecao.texto, pagina }); setSelecao(null); }}>
                <NotebookPen aria-hidden size={14} /> Fichar
              </button>
            </div>
          )}
        </div>
      </div>
      {fichando && <NovoFichamento documentoId={documentoId} pagina={fichando.pagina} trecho={fichando.texto} aoFechar={() => setFichando(null)} />}
      {docPaginacao && (
        <Modal titulo="Paginação editorial" aoFechar={() => { setDocPaginacao(null); setVersaoPaginacao((v) => v + 1); }} largo>
          <PaginacaoEditorial documento={docPaginacao} />
        </Modal>
      )}
    </div>
  );
}
