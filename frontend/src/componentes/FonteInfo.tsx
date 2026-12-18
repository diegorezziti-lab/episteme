// Fonte documental rastreável (FIC-003/004, EVI-002): documento, página física, página editorial
// com a origem da informação, origem do texto, conferência automática e conferência humana.
import { useState } from "react";
import { CheckCircle2, Copy, ExternalLink, RefreshCw } from "lucide-react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import { linkDocumento } from "../rotas";
import { ROTULOS_EDITORIAL, ROTULOS_VERIFICACAO, type Fonte } from "../tipos";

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

export function FonteInfo({ f, aoMudar, compacta }: { f: Fonte; aoMudar?: (f: Fonte) => void; compacta?: boolean }) {
  const { avisar, avisarErro } = useEpisteme();
  const [editorial, setEditorial] = useState("");
  const [editando, setEditando] = useState(false);
  const atualizar = async (p: Promise<Fonte>) => { try { const n = await p; aoMudar?.({ ...f, ...n }); } catch (e) { avisarErro(e); } };
  const copiar = async () => {
    try {
      const r = await api.get<{ citacao: string; referencia: string; avisos: string[] }>(`/api/fontes/${f.id}/citacao`);
      await navigator.clipboard.writeText(`${r.citacao}\n\n${r.referencia}`);
      avisar(r.avisos.length ? `Copiado, com pendências: ${r.avisos.join("; ")}.` : "Citação e referência copiadas.", r.avisos.length ? "atencao" : "sucesso");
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
        <SeloVerificacao f={f} />
        {f.conferido_em ? <span className="chip sucesso" title={f.conferencia_nota ?? undefined}><CheckCircle2 aria-hidden size={11} /> conferido no original</span>
          : <span className="chip" title="Ainda não conferido pelo pesquisador no original">não conferido</span>}
      </div>
      {!compacta && aoMudar && (
        <div className="grupo-botoes pequeno" style={{ marginTop: 4 }}>
          <label className="caixa">
            <input type="checkbox" checked={!!f.conferido_em}
              onChange={(e) => void atualizar(api.put<Fonte>(`/api/fontes/${f.id}/conferencia`, { conferida: e.target.checked }))} />
            Conferi no original
          </label>
          {editando ? (
            <form onSubmit={(e) => { e.preventDefault(); setEditando(false); void atualizar(api.put<Fonte>(`/api/fontes/${f.id}/editorial`, { pagina_editorial: editorial })); }} className="grupo-botoes">
              <input aria-label="Página editorial deste trecho" placeholder={ambigua ? `ex.: ${f.pagina_editorial?.split("–")[0]}` : "ex.: 108"} value={editorial}
                onChange={(e) => setEditorial(e.target.value)} style={{ width: 90 }} autoFocus />
              <button className="botao" type="submit">Confirmar</button>
              <button className="botao discreto" type="button" onClick={() => setEditando(false)}>Cancelar</button>
            </form>
          ) : (
            <button className="botao discreto" onClick={() => { setEditorial(""); setEditando(true); }}>
              {f.pagina_editorial_origem === "pesquisador_trecho" ? "Alterar página editorial" : "Confirmar página editorial"}
            </button>
          )}
          <button className="botao discreto" title="Conferir de novo o trecho com o texto do documento" onClick={() => void atualizar(api.post<Fonte>(`/api/fontes/${f.id}/verificar`))}><RefreshCw aria-hidden size={13} /> Reverificar</button>
          {f.documento_id && <button className="botao discreto" onClick={() => void copiar()}><Copy aria-hidden size={13} /> Copiar citação (ABNT)</button>}
        </div>
      )}
    </div>
  );
}
