// Integridade das citações (006-A): selo, conferência humana no original (separada da automática)
// e exportação que respeita as pendências. As regras valem também no servidor; aqui só se mostra
// e se pede o que falta.
import { useState } from "react";
import { AlertTriangle, CheckCircle2, FileDown, ShieldAlert } from "lucide-react";
import { ErroApi, api } from "../api";
import { useEpisteme } from "../contexto";
import type { Fonte, Integridade } from "../tipos";
import { Modal } from "./FormularioProjeto";

export function SeloIntegridade({ integ }: { integ?: Integridade }) {
  if (!integ || integ.estado === "nao_se_aplica") return null;
  if (integ.estado === "valida") {
    return <span className="chip sucesso" title="Pode ser usada como citação direta"><CheckCircle2 aria-hidden size={11} /> citação válida</span>;
  }
  return <span className="chip perigo" title={integ.motivos.join("; ")}><ShieldAlert aria-hidden size={11} /> citação não verificada</span>;
}

export function AvisoIntegridade({ integ }: { integ?: Integridade }) {
  if (!integ || integ.estado !== "bloqueada") return null;
  return (
    <div className="bloco-integridade bloqueada" role="note">
      <strong>Não pode ser usada como citação direta:</strong> {integ.motivos.join("; ")}. A cópia e a exportação definitivas ficam
      bloqueadas; o rascunho sai com esta pendência marcada.
    </div>
  );
}

/** Conferência HUMANA no original: confere / não confere / desfazer, com justificativa quando a
 *  conferência automática não sustenta o trecho. */
export function ConferenciaHumana({ f, aoMudar }: { f: Fonte; aoMudar: (f: Fonte) => void }) {
  const { avisarErro } = useEpisteme();
  const [aberto, setAberto] = useState(false);
  const [justificativa, setJustificativa] = useState(f.conferencia_justificativa ?? "");
  const [nota, setNota] = useState(f.conferencia_nota ?? "");
  const enviar = async (corpo: Record<string, unknown>) => {
    try { aoMudar(await api.put<Fonte>(`/api/fontes/${f.id}/conferencia`, corpo)); setAberto(false); } catch (e) { avisarErro(e); }
  };
  if (!aberto) {
    return (
      <button className="botao discreto" type="button" onClick={() => setAberto(true)}>
        {f.conferido_em ? (f.conferencia_resultado === "diverge" ? "Conferência: não confere — rever" : "Conferido no original — rever") : "Conferir no original"}
      </button>
    );
  }
  return (
    <div className="conferencia-form">
      <span className="rotulo-natureza">Conferência no original (pelo pesquisador)</span>
      <p className="subtitulo" style={{ margin: 0 }}>Abra o documento na página indicada e compare o trecho letra a letra.</p>
      {f.divergente && (
        <label className="campo">Justificativa (obrigatória: a conferência automática não sustenta este trecho)
          <textarea rows={3} value={justificativa} onChange={(e) => setJustificativa(e.target.value)}
            placeholder="ex.: página digitalizada sem texto; OCR com erros; colunas lidas fora de ordem" />
        </label>
      )}
      <label className="campo">Nota (opcional)
        <input value={nota} onChange={(e) => setNota(e.target.value)} />
      </label>
      <div className="grupo-botoes">
        <button className="botao primario" type="button" disabled={!!f.divergente && !justificativa.trim()}
          onClick={() => void enviar({ conferida: true, resultado: "confere", justificativa: justificativa || null, nota: nota || null })}>
          Confere com o original
        </button>
        <button className="botao perigo" type="button" onClick={() => void enviar({ conferida: true, resultado: "diverge", nota: nota || null })}>Não confere</button>
        {f.conferido_em && <button className="botao discreto" type="button" onClick={() => void enviar({ conferida: false })}>Desfazer conferência</button>}
        <button className="botao discreto" type="button" onClick={() => setAberto(false)}>Cancelar</button>
      </div>
    </div>
  );
}

interface Pendencia { motivos: string[]; trecho?: string; fichamento?: string; conceito?: string; argumento?: string; linha?: number; coluna?: string }

async function baixar(url: string) {
  const resp = await fetch(url, { credentials: "same-origin" });
  if (!resp.ok) {
    const dados = (resp.headers.get("content-type") ?? "").includes("json") ? await resp.json() : null;
    throw new ErroApi(resp.status, (dados && dados.detalhe) || `Erro ${resp.status}`, dados);
  }
  const blob = await resp.blob();
  const cd = resp.headers.get("content-disposition") ?? "";
  const m = /filename\*=UTF-8''([^;]+)/.exec(cd) ?? /filename="([^"]+)"/.exec(cd);
  const nome = m ? decodeURIComponent(m[1]) : "exportacao";
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = nome;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}

/** Exportação definitiva; se o servidor recusar por citações não verificadas, mostra as pendências
 *  e oferece o rascunho (com as pendências marcadas no arquivo). */
export function BotaoExportar({ url, rotulo, icone = true, discreto = false }: { url: string; rotulo: string; icone?: boolean; discreto?: boolean }) {
  const { avisarErro, avisar } = useEpisteme();
  const [pend, setPend] = useState<{ msg: string; itens: Pendencia[] } | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const exportar = async (u: string) => {
    setOcupado(true);
    try { await baixar(u); } catch (e) {
      if (e instanceof ErroApi && e.status === 409 && e.dados && (e.dados as { pendencias?: Pendencia[] }).pendencias) {
        setPend({ msg: e.message, itens: (e.dados as { pendencias: Pendencia[] }).pendencias });
      } else avisarErro(e);
    } finally { setOcupado(false); }
  };
  const sep = url.includes("?") ? "&" : "?";
  return (
    <>
      <button className={`botao${discreto ? " discreto" : ""}`} type="button" disabled={ocupado} onClick={() => void exportar(url)}>
        {icone && <FileDown aria-hidden size={14} />} {rotulo}
      </button>
      {pend && (
        <Modal titulo="Há citações diretas não verificadas" aoFechar={() => setPend(null)} largo>
          <div className="aviso atencao"><AlertTriangle aria-hidden size={14} /> {pend.msg}</div>
          <ol className="lista-compacta">
            {pend.itens.map((p, i) => (
              <li key={i}>
                <strong>{p.fichamento ?? p.conceito ?? p.argumento ?? (p.linha ? `Linha ${p.linha} · ${p.coluna}` : "Item")}</strong>
                {p.trecho && <blockquote className="citacao-previa">{p.trecho}</blockquote>}
                <span className="texto-atencao">{p.motivos.join("; ")}</span>
              </li>
            ))}
          </ol>
          <div className="acoes">
            <button className="botao" type="button" onClick={() => setPend(null)}>Voltar e conferir</button>
            <button className="botao primario" type="button" onClick={async () => {
              setPend(null); await exportar(url + sep + "modo=rascunho"); avisar("Rascunho exportado, com as pendências marcadas no arquivo.", "atencao");
            }}>Exportar como rascunho</button>
          </div>
        </Modal>
      )}
    </>
  );
}
