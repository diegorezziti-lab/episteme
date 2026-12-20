// Fonte documental rastreável (FIC-003/004, EVI-002): documento, página física, página editorial
// com a origem da informação, origem do texto, conferência automática e conferência humana.
import { useState } from "react";
import { CheckCircle2, Copy, ExternalLink, RefreshCw } from "lucide-react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import { linkDocumento } from "../rotas";
import { ROTULOS_EDITORIAL, ROTULOS_VERIFICACAO, type Fonte, type Integridade } from "../tipos";
import { AvisoIntegridade, ConferenciaHumana, SeloIntegridade } from "./Integridade";

const CLASSE_VERIF: Record<string, string> = {
  localizada: "chip sucesso", localizada_normalizada: "chip acento", ambigua: "chip atencao", ocr: "chip atencao",
  nao_localizada: "chip perigo", nao_verificada: "chip",
};

export function SeloVerificacao({ f }: { f: Fonte }) {
  return (
    <span className={CLASSE_VERIF[f.verificacao] ?? "chip"} title={(f.verificacao_detalhe ?? "") + " A conferência automática não substitui a conferência no original."}>
      {ROTULOS_VERIFICACAO[f.verificacao] ?? f.verificacao}
    </span>
  );
}

export function FonteInfo({ f, aoMudar, compacta, integridade, tipo }: {
  f: Fonte; aoMudar?: (f: Fonte) => void; compacta?: boolean; integridade?: Integridade;
  /** natureza do conteúdo que usa a fonte: decide o formato da cópia e se há teste literal */
  tipo?: "citacao_direta" | "indireta";
}) {
  const { avisar, avisarErro } = useEpisteme();
  const [editorial, setEditorial] = useState("");
  const [editando, setEditando] = useState(false);
  const [corrigindo, setCorrigindo] = useState(false);
  const [pagCorr, setPagCorr] = useState(String(f.pagina ?? ""));
  const [trechoCorr, setTrechoCorr] = useState(f.trecho);
  const integ = integridade ?? f.integridade;
  const bloqueada = integ?.estado === "bloqueada";
  const atualizar = async (p: Promise<Fonte>) => { try { const n = await p; aoMudar?.({ ...f, ...n }); } catch (e) { avisarErro(e); } };
  const copiar = async (modo: "final" | "rascunho") => {
    try {
      const r = await api.get<{ citacao: string; referencia: string; avisos: string[]; rascunho: boolean }>(
        `/api/fontes/${f.id}/citacao?tipo=${tipo === "indireta" ? "indireta" : "citacao_direta"}&modo=${modo}`);
      await navigator.clipboard.writeText(`${r.citacao}\n\n${r.referencia}`);
      if (r.rascunho) avisar("Copiado como RASCUNHO, com a marca de citação não verificada.", "atencao");
      else avisar(r.avisos.length ? `Copiado, com pendências: ${r.avisos.join("; ")}.` : "Citação e referência copiadas.", r.avisos.length ? "atencao" : "sucesso");
    } catch (e) { avisarErro(e); }
  };
  const ambigua = f.pagina_editorial_origem === "ambigua";
  return (
    <div className={`fonte-info${compacta ? " compacta" : ""}`}>
      <div className="linha-chips">
        {f.documento_id ? (
          <a href={linkDocumento(f.documento_id, f.pagina ?? undefined)} title="Abrir o documento nesta página para conferir no original">
            <ExternalLink aria-hidden size={12} /> {f.documento_titulo ?? "Documento"}
          </a>
        ) : <span className="vazio-campo">Sem documento</span>}
        <span className="chip" title="Página física: posição no arquivo PDF">pág. física {f.pagina ?? "—"}</span>
        <span className={`chip${ambigua || f.pagina_editorial_origem === "nao_identificada" || f.pagina_editorial_origem === "declarada_arquivo" ? " atencao" : ""}`}
          title={`Página editorial: ${ROTULOS_EDITORIAL[f.pagina_editorial_origem] ?? f.pagina_editorial_origem}`}>
          pág. editorial {f.pagina_editorial ?? "—"} · {ROTULOS_EDITORIAL[f.pagina_editorial_origem] ?? f.pagina_editorial_origem}
        </span>
        <span className="chip" title="Origem do texto do trecho">{f.origem_texto === "ocr" ? "texto de OCR" : f.origem_texto === "manual" ? "digitado" : "camada de texto do PDF"}</span>
        {tipo !== "indireta" && f.trecho && <SeloVerificacao f={f} />}
        {f.conferido_em
          ? <span className={`chip ${f.conferencia_resultado === "diverge" ? "perigo" : "sucesso"}`} title={[f.conferencia_justificativa, f.conferencia_nota].filter(Boolean).join(" · ") || undefined}>
              <CheckCircle2 aria-hidden size={11} /> {f.conferencia_resultado === "diverge" ? "pesquisador: não confere" : "conferido no original"}
            </span>
          : <span className="chip" title="Ainda não conferido pelo pesquisador no original">não conferido pelo pesquisador</span>}
        <SeloIntegridade integ={integ} />
        {f.origem_fonte_id && <span className="chip" title="Fonte reaproveitada de outro registro (cópia vinculada)">fonte reaproveitada</span>}
        {(f.versao ?? 1) > 1 && <span className="chip" title="A fonte foi corrigida; as versões anteriores ficam no histórico">versão {f.versao}</span>}
        {tipo !== "indireta" && f.trecho && f.formato && (
          <span className={`chip${f.formato.limitrofe ? " atencao" : ""}`} title={f.formato.descricao}>
            {f.formato.longa ? "citação longa" : "citação curta"}{f.formato.criterio === "pesquisador" ? " (sua decisão)" : f.formato.limitrofe ? " (a confirmar)" : ""}
          </span>
        )}
      </div>
      {!compacta && aoMudar && tipo !== "indireta" && f.trecho && f.formato && (f.formato.limitrofe || f.formato.criterio === "pesquisador") && (
        <div className="grupo-botoes pequeno" role="group" aria-label="Formato da citação direta">
          <span className="subtitulo">{f.formato.descricao}. Formato na ABNT (NBR 10520:2023): até três linhas no texto, entre aspas; mais de três, em parágrafo recuado, sem aspas.</span>
          <button className={`botao discreto${f.formato_citacao === "curta" ? " ativo" : ""}`} aria-pressed={f.formato_citacao === "curta"} onClick={() => void atualizar(api.put<Fonte>(`/api/fontes/${f.id}`, { formato_citacao: "curta" }))}>Curta</button>
          <button className={`botao discreto${f.formato_citacao === "longa" ? " ativo" : ""}`} aria-pressed={f.formato_citacao === "longa"} onClick={() => void atualizar(api.put<Fonte>(`/api/fontes/${f.id}`, { formato_citacao: "longa" }))}>Longa</button>
          {f.formato_citacao && <button className="botao discreto" onClick={() => void atualizar(api.put<Fonte>(`/api/fontes/${f.id}`, { formato_citacao: "" }))}>Critério automático</button>}
        </div>
      )}
      {!compacta && <AvisoIntegridade integ={integ} />}
      {f.conferencia_justificativa && !compacta && <p className="subtitulo">Justificativa da conferência: {f.conferencia_justificativa}</p>}
      {!compacta && aoMudar && (
        <div className="grupo-botoes pequeno" style={{ marginTop: 4 }}>
          {tipo !== "indireta" && f.trecho && <ConferenciaHumana f={f} aoMudar={(n) => aoMudar({ ...f, ...n })} />}
          {editando ? (
            <form onSubmit={(e) => { e.preventDefault(); setEditando(false); void atualizar(api.put<Fonte>(`/api/fontes/${f.id}/editorial`, { pagina_editorial: editorial })); }} className="grupo-botoes">
              <input aria-label="Página editorial deste trecho" placeholder={ambigua ? `ex.: ${f.pagina_editorial?.split("–")[0]}` : "ex.: 108"} value={editorial}
                onChange={(e) => setEditorial(e.target.value)} style={{ flex: "0 1 120px" }} autoFocus />
              <button className="botao" type="submit">Confirmar</button>
              <button className="botao discreto" type="button" onClick={() => setEditando(false)}>Cancelar</button>
            </form>
          ) : (
            <button className="botao discreto" onClick={() => { setEditorial(""); setEditando(true); }}>
              {f.pagina_editorial_origem === "pesquisador_trecho" ? "Alterar página editorial" : "Confirmar página editorial"}
            </button>
          )}
          <button className="botao discreto" onClick={() => { setPagCorr(String(f.pagina ?? "")); setTrechoCorr(f.trecho); setCorrigindo(!corrigindo); }}>Corrigir fonte</button>
          <button className="botao discreto" title="Conferir de novo o trecho com o texto do documento" onClick={() => void atualizar(api.post<Fonte>(`/api/fontes/${f.id}/verificar`))}><RefreshCw aria-hidden size={13} /> Reverificar</button>
          {f.documento_id && (tipo === "indireta"
            ? <button className="botao discreto" onClick={() => void copiar("final")}><Copy aria-hidden size={13} /> Copiar chamada (ABNT)</button>
            : bloqueada
              ? <button className="botao discreto" title="A citação não pode ser copiada como válida enquanto não for conferida" onClick={() => void copiar("rascunho")}><Copy aria-hidden size={13} /> Copiar como rascunho</button>
              : <button className="botao discreto" onClick={() => void copiar("final")}><Copy aria-hidden size={13} /> Copiar citação (ABNT)</button>)}
        </div>
      )}
      {corrigindo && aoMudar && (
        <form className="conferencia-form" onSubmit={(e) => {
          e.preventDefault(); setCorrigindo(false);
          void atualizar(api.put<Fonte>(`/api/fontes/${f.id}`, { pagina: parseInt(pagCorr, 10) || null, trecho: trechoCorr, motivo: "correção pelo pesquisador" }));
        }}>
          <span className="rotulo-natureza">Corrigir trecho ou página física</span>
          <p className="subtitulo" style={{ margin: 0 }}>A correção gera uma nova versão da fonte, refaz a conferência automática e desfaz a conferência no original. Registros que reaproveitaram esta fonte não mudam.</p>
          <div className="linha-campos">
            <label className="campo">Página física<input type="number" min={1} value={pagCorr} onChange={(e) => setPagCorr(e.target.value)} /></label>
          </div>
          <label className="campo">Trecho<textarea rows={4} value={trechoCorr} onChange={(e) => setTrechoCorr(e.target.value)} /></label>
          <div className="grupo-botoes"><button className="botao primario" type="submit">Salvar correção</button><button className="botao discreto" type="button" onClick={() => setCorrigindo(false)}>Cancelar</button></div>
        </form>
      )}
    </div>
  );
}
