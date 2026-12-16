// Visualizador básico com PDF.js: navegação entre páginas e zoom.
// Sem destaques, anotações, OCR ou extração de texto (fora do escopo do Incremento A).
import { useCallback, useEffect, useRef, useState } from "react";
import * as pdfjs from "pdfjs-dist";
import type { PDFDocumentProxy, RenderTask } from "pdfjs-dist";
import urlTrabalhador from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import { ChevronLeft, ChevronRight, ExternalLink, Maximize2, ZoomIn, ZoomOut } from "lucide-react";

pdfjs.GlobalWorkerOptions.workerSrc = urlTrabalhador;

const ZOOM_MIN = 0.25;
const ZOOM_MAX = 4;

export function VisualizadorPdf({ url, titulo, aoAbrirExterno }: { url: string; titulo: string; aoAbrirExterno: () => void }) {
  const [pdf, setPdf] = useState<PDFDocumentProxy | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [pagina, setPagina] = useState(1);
  const [entradaPagina, setEntradaPagina] = useState("1");
  const [zoom, setZoom] = useState<number | "largura">("largura");
  const [renderizando, setRenderizando] = useState(false);
  const canvas = useRef<HTMLCanvasElement>(null);
  const area = useRef<HTMLDivElement>(null);
  const tarefa = useRef<RenderTask | null>(null);
  const [escalaEfetiva, setEscalaEfetiva] = useState(1);
  const [larguraArea, setLarguraArea] = useState(0);

  useEffect(() => {
    let cancelado = false;
    setPdf(null);
    setErro(null);
    setPagina(1);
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

  useEffect(() => {
    const el = area.current;
    if (!el) return;
    const obs = new ResizeObserver(() => setLarguraArea(el.clientWidth));
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  const renderizar = useCallback(async () => {
    if (!pdf || !canvas.current) return;
    tarefa.current?.cancel();
    setRenderizando(true);
    try {
      const pag = await pdf.getPage(pagina);
      const base = pag.getViewport({ scale: 1 });
      const escala =
        zoom === "largura" ? Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, (Math.max(larguraArea, 300) - 64) / base.width)) : zoom;
      setEscalaEfetiva(escala);
      const vp = pag.getViewport({ scale: escala });
      const dpr = window.devicePixelRatio || 1;
      const c = canvas.current;
      c.width = Math.floor(vp.width * dpr);
      c.height = Math.floor(vp.height * dpr);
      c.style.width = `${Math.floor(vp.width)}px`;
      c.style.height = `${Math.floor(vp.height)}px`;
      const t = pag.render({ canvas: c, viewport: vp, transform: dpr !== 1 ? [dpr, 0, 0, dpr, 0, 0] : undefined });
      tarefa.current = t;
      await t.promise;
    } catch (e) {
      if ((e as Error)?.name !== "RenderingCancelledException") setErro("Falha ao desenhar a página.");
    } finally {
      setRenderizando(false);
    }
  }, [pdf, pagina, zoom, larguraArea]);

  useEffect(() => { void renderizar(); }, [renderizar]);
  useEffect(() => setEntradaPagina(String(pagina)), [pagina]);

  const total = pdf?.numPages ?? 0;
  const irPagina = (n: number) => { if (total) setPagina(Math.min(total, Math.max(1, n))); };
  const mudarZoom = (fator: number) =>
    setZoom(Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, Math.round(escalaEfetiva * fator * 100) / 100)));

  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      const alvo = e.target as HTMLElement;
      if (["INPUT", "TEXTAREA", "SELECT"].includes(alvo.tagName)) return;
      if (e.key === "PageDown" || (e.key === "ArrowRight" && e.altKey)) { e.preventDefault(); irPagina(pagina + 1); }
      if (e.key === "PageUp" || (e.key === "ArrowLeft" && e.altKey)) { e.preventDefault(); irPagina(pagina - 1); }
      if ((e.ctrlKey || e.metaKey) && (e.key === "=" || e.key === "+")) { e.preventDefault(); mudarZoom(1.2); }
      if ((e.ctrlKey || e.metaKey) && e.key === "-") { e.preventDefault(); mudarZoom(1 / 1.2); }
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  });

  return (
    <div className="visualizador">
      <div className="visualizador-barra" role="toolbar" aria-label="Controles do visualizador">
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
        <button className="botao" onClick={() => irPagina(pagina + 1)} disabled={!total || pagina >= total} aria-label="Próxima página" title="Próxima página (PageDown)">
          <ChevronRight aria-hidden />
        </button>
        <span style={{ width: 12 }} />
        <button className="botao" onClick={() => mudarZoom(1 / 1.2)} aria-label="Diminuir zoom" title="Diminuir zoom (Ctrl −)"><ZoomOut aria-hidden /></button>
        <span className="subtitulo" style={{ minWidth: 48, textAlign: "center" }}>{Math.round(escalaEfetiva * 100)}%</span>
        <button className="botao" onClick={() => mudarZoom(1.2)} aria-label="Aumentar zoom" title="Aumentar zoom (Ctrl +)"><ZoomIn aria-hidden /></button>
        <button className="botao" onClick={() => setZoom("largura")} aria-pressed={zoom === "largura"} title="Ajustar à largura"><Maximize2 aria-hidden /> Largura</button>
        <button className="botao" onClick={() => setZoom(1)} aria-pressed={zoom === 1}>100%</button>
        <button className="botao" onClick={aoAbrirExterno} title="Abrir o original no aplicativo padrão do Windows"><ExternalLink aria-hidden /> Abrir externamente</button>
      </div>
      <div className="visualizador-area" ref={area} aria-busy={renderizando}>
        {erro ? (
          <div className="aviso erro" role="alert" style={{ maxWidth: 560, margin: "40px auto", textAlign: "left" }}>{erro}</div>
        ) : !pdf ? (
          <p className="subtitulo">Carregando documento…</p>
        ) : null}
        <canvas ref={canvas} aria-label={`Página ${pagina} de ${total}`} role="img" hidden={!!erro || !pdf} />
      </div>
    </div>
  );
}
