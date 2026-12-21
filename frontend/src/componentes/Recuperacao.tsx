/* 007 (§6): opções explícitas de recuperação e diagnósticos, compartilhados pela Busca e pela Investigação. */
import { useState, type ReactNode } from "react";
import { Copy } from "lucide-react";
import type { DiagnosticoRecuperacao, Filtragem, FiltrosRecuperacao, PalavrasFuncionais, Segmento, TipoPagina } from "../tipos";

export const ROTULO_TIPO_PAGINA: Record<string, string> = {
  referencias: "provável lista de referências",
  pre_textual: "provável página pré-textual",
};

export function ChipTipoPagina({ t }: { t?: TipoPagina | null }) {
  if (!t || t.tipo === "corpo") return null;
  return <span className="chip" title={`Identificação automática e conservadora (${t.motivo ?? "regra simples"}). A página continua no índice; o pesquisador decide se a oculta.`}>{ROTULO_TIPO_PAGINA[t.tipo]}</span>;
}

/** Copia o texto literal do trecho (sem as reticências de corte nem marcações). */
export function BotaoCopiar({ segs }: { segs: Segmento[] | null | undefined }) {
  const [ok, setOk] = useState(false);
  const texto = (segs ?? []).map((s) => s.texto).join("").replace(/^…|…$/g, "").trim();
  if (!texto) return null;
  return (
    <button type="button" className="link pequeno" title="Copia o trecho como está no índice (texto extraído). Confira no PDF antes de citar."
      onClick={() => { void navigator.clipboard?.writeText(texto).then(() => { setOk(true); setTimeout(() => setOk(false), 1500); }); }}>
      <Copy aria-hidden size={12} /> {ok ? "Copiado" : "Copiar trecho"}
    </button>
  );
}

export function OpcoesRecuperacao({ f, aoMudar, mecanismo }: { f: FiltrosRecuperacao; aoMudar: (f: FiltrosRecuperacao) => void; mecanismo: string }) {
  const tipos = new Set(f.ocultar_tipos ?? []);
  const alt = (t: string) => { const n = new Set(tipos); if (n.has(t)) n.delete(t); else n.add(t); aoMudar({ ...f, ocultar_tipos: [...n].sort() }); };
  const ativos = (f.ignorar_funcionais ? 1 : 0) + tipos.size + (f.exigir_termo ? 1 : 0) + (f.similaridade_minima != null ? 1 : 0);
  return (
    <details className="opcoes-recuperacao" open={ativos > 0}>
      <summary>Opções de recuperação{ativos ? ` (${ativos} ativa${ativos > 1 ? "s" : ""})` : " (nenhuma ativa)"}</summary>
      <p className="subtitulo">Nenhuma opção é aplicada por padrão. As escolhidas são informadas no resultado, com a contagem exata do que ocultaram; o índice não muda.</p>
      <div className="grade-opcoes">
        {mecanismo !== "semantico" && (
          <label className="caixa"><input type="checkbox" checked={!!f.ignorar_funcionais} onChange={(e) => aoMudar({ ...f, ignorar_funcionais: e.target.checked || undefined })} />
            {" "}Ignorar palavras funcionais (de, o, para, dos…) em consultas naturais <span className="subtitulo">— frases entre aspas, operadores e negações são preservados</span></label>
        )}
        <label className="caixa"><input type="checkbox" checked={tipos.has("referencias")} onChange={() => alt("referencias")} /> Ocultar prováveis listas de referências</label>
        <label className="caixa"><input type="checkbox" checked={tipos.has("pre_textual")} onChange={() => alt("pre_textual")} /> Ocultar prováveis páginas pré-textuais (ficha, sumário, agradecimentos)</label>
        {mecanismo !== "lexical" && (
          <>
            <label className="caixa"><input type="checkbox" checked={!!f.exigir_termo} onChange={(e) => aoMudar({ ...f, exigir_termo: e.target.checked || undefined })} />
              {" "}Nas páginas trazidas só pela parte semântica, exigir ao menos uma palavra da consulta</label>
            <label className="campo-em-linha">Similaridade mínima nas páginas só semânticas (opcional, sem padrão):
              <input className="entrada numero-curto" inputMode="decimal" placeholder="—" aria-label="Similaridade mínima"
                value={f.similaridade_minima ?? ""} onChange={(e) => { const v = e.target.value.replace(",", "."); const n = Number(v); aoMudar({ ...f, similaridade_minima: v && n > 0 && n < 1 ? n : undefined }); }} />
            </label>
          </>
        )}
      </div>
    </details>
  );
}

export function limparFiltros(f: FiltrosRecuperacao, mecanismo: string): FiltrosRecuperacao {
  const o: FiltrosRecuperacao = {};
  if (f.ignorar_funcionais && mecanismo !== "semantico") o.ignorar_funcionais = true;
  if (f.ocultar_tipos?.length) o.ocultar_tipos = f.ocultar_tipos;
  if (f.exigir_termo && mecanismo !== "lexical") o.exigir_termo = true;
  if (f.similaridade_minima != null && mecanismo !== "lexical") o.similaridade_minima = f.similaridade_minima;
  return o;
}

const ROTULO_OCULTADA: Record<string, string> = {
  referencias: "prováveis referências", pre_textual: "prováveis pré-textuais", sem_termo: "só semânticas sem termo da consulta",
  abaixo_similaridade: "só semânticas abaixo da similaridade mínima",
};

/** Resumo do que as opções e o mecanismo fizeram: palavras ignoradas, páginas ocultadas, composição da
 * híbrida, distribuição de similaridade e presença dos termos da consulta. Só descreve; não julga relevância. */
export function ResumoRecuperacao({ filtragem, funcionais, aviso_operadores, diagnostico, mecanismo }: {
  filtragem?: Filtragem | null; funcionais?: PalavrasFuncionais | null; aviso_operadores?: string | null; diagnostico?: DiagnosticoRecuperacao | null; mecanismo?: string;
}) {
  const oc = Object.entries(filtragem?.ocultadas ?? {});
  const d = diagnostico;
  if (!filtragem && !funcionais && !aviso_operadores && !d) return null;
  return (
    <div className="resumo-recuperacao" role="note">
      {aviso_operadores && <p className="aviso informacao">{aviso_operadores}</p>}
      {funcionais && (funcionais.aplicado
        ? <p>Palavras funcionais ignoradas: <strong>{funcionais.ignoradas.join(", ")}</strong>. Consulta lexical executada: <code className="mono">{funcionais.consulta}</code>.</p>
        : <p className="subtitulo">Palavras funcionais: nada retirado ({funcionais.motivo}).</p>)}
      {filtragem && oc.length > 0 && (
        <p>Opções aplicadas: {filtragem.antes} página(s) encontradas; <strong>{filtragem.depois}</strong> mostradas.{" "}
          {oc.map(([k, n]) => `${n} ${ROTULO_OCULTADA[k] ?? k}`).join("; ")} ocultada(s). Desmarque as opções para ver todas.</p>
      )}
      {d?.composicao && mecanismo === "hibrido" && (
        <p>Composição da híbrida: <strong>{d.composicao.ambos}</strong> página(s) encontradas pelos dois mecanismos, {d.composicao.so_lexical} só pela lexical e {d.composicao.so_semantico} só pela semântica (antes das opções).</p>
      )}
      {d?.similaridade && (
        <p className="subtitulo">Similaridade nas {d.similaridade.paginas} página(s) com trecho semântico: máxima {d.similaridade.maxima.toFixed(3)}, mediana {d.similaridade.mediana.toFixed(3)}, mínima {d.similaridade.minima.toFixed(3)}. Os valores dependem do modelo e do corpus; não há limiar universal de relevância.</p>
      )}
      {d?.termos_consulta && (
        <p className="subtitulo">Palavras da consulta nas {d.termos_consulta.paginas_semanticas} página(s) semânticas: {d.termos_consulta.por_termo.map((t) => `${t.termo} (${t.paginas})`).join(", ")}; {d.termos_consulta.com_algum_termo} página(s) com ao menos uma.</p>
      )}
      {d?.aviso_termos && <p className="aviso atencao">{d.aviso_termos}</p>}
    </div>
  );
}

/** Prévia do trecho: textos longos (trechos semânticos) aparecem recolhidos em poucas linhas, com
 * botão para ver o trecho inteiro. Nada é cortado no texto: a limitação é só visual. */
export function PreviaTrecho({ segs, children }: { segs: Segmento[] | null | undefined; children: ReactNode }) {
  const [aberto, setAberto] = useState(false);
  const longo = (segs ?? []).reduce((n, s) => n + s.texto.length, 0) > 420;
  return (
    <>
      <div className={`trecho-resultado${longo && !aberto ? " recolhido" : ""}`}>{children}</div>
      {longo && <button type="button" className="link pequeno" aria-expanded={aberto} onClick={() => setAberto((a) => !a)}>{aberto ? "Recolher trecho" : "Mostrar trecho inteiro"}</button>}
    </>
  );
}
