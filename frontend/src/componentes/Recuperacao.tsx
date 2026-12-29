/* 007 (§6): opções explícitas de recuperação e diagnósticos, compartilhados pela Busca e pela Investigação. */
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { Copy } from "lucide-react";
import type { DiagnosticoRecuperacao, Filtragem, FiltrosRecuperacao, PalavrasFuncionais, Segmento, TipoPagina } from "../tipos";

export const ROTULO_TIPO_PAGINA: Record<string, string> = {
  referencias: "provável lista de referências",
  pre_textual: "provável página pré-textual",
  mista: "provável página mista (texto e referências)",
};

export function ChipTipoPagina({ t }: { t?: TipoPagina | null }) {
  if (!t || t.tipo === "corpo") return null;
  return <span className="chip" title={`Identificação automática e conservadora (${t.motivo ?? "regra simples"}). A página continua no índice; o pesquisador decide se a oculta.`}>{ROTULO_TIPO_PAGINA[t.tipo]}</span>;
}

/** Copia o texto literal do trecho (sem as reticências de corte nem marcações). */
export function BotaoCopiar({ segs }: { segs: Segmento[] | null | undefined }) {
  const [estado, setEstado] = useState<"" | "ok" | "erro">("");
  const texto = (segs ?? []).map((s) => s.texto).join("").replace(/^…|…$/g, "").trim();
  if (!texto) return null;
  const copiar = async () => {
    try {
      // 008 (§5.2): "Copiado" só depois da confirmação da área de transferência; falha é dita como falha
      if (!navigator.clipboard?.writeText) throw new Error("área de transferência indisponível");
      await navigator.clipboard.writeText(texto);
      setEstado("ok");
    } catch {
      setEstado("erro");
    }
    setTimeout(() => setEstado(""), 2500);
  };
  return (
    <button type="button" className="link pequeno" title="Copia o trecho como está no índice (texto extraído). Confira no PDF antes de citar."
      onClick={() => { void copiar(); }}>
      <Copy aria-hidden size={12} /> <span aria-live="polite">{estado === "ok" ? "Copiado" : estado === "erro" ? "Não foi possível copiar (selecione o texto e use Ctrl+C)" : "Copiar trecho"}</span>
    </button>
  );
}

/** 008 (§5.1): texto em edição separado do número confirmado. Aceita "0", "0.", "0,85", colar e apagar.
 * Só um número 0 < v < 1 completo vale como limiar; enquanto incompleto ou vazio, nenhum limiar é aplicado
 * e isso é dito ao lado do campo. Não existe limiar padrão. */
export function analisarSimilaridade(texto: string): { valor: number | undefined; erro: string | null } {
  const t = texto.trim().replace(",", ".");
  if (!t) return { valor: undefined, erro: null };
  if (!/^\d*\.?\d*$/.test(t)) return { valor: undefined, erro: "Use só números, com vírgula ou ponto (ex.: 0,85)." };
  const n = Number(t);
  if (t === "." || t.endsWith(".") || Number.isNaN(n)) return { valor: undefined, erro: "Valor incompleto: complete as casas decimais (ex.: 0,85)." };
  if (n === 0) return { valor: undefined, erro: "Valor incompleto: digite as casas decimais (ex.: 0,85)." };
  if (!(n > 0 && n < 1)) return { valor: undefined, erro: "Use um valor maior que 0 e menor que 1 (ex.: 0,85)." };
  return { valor: n, erro: null };
}

const formatarSimilaridade = (v: number | undefined) => v == null ? "" : String(v).replace(".", ",");

export function CampoSimilaridade({ valor, aoMudar }: { valor: number | undefined; aoMudar: (v: number | undefined) => void }) {
  const [texto, setTexto] = useState(formatarSimilaridade(valor));
  // valor trocado de fora (estratégia restaurada, opções limpas): atualiza o texto se ele representa outro número
  useEffect(() => {
    if (analisarSimilaridade(texto).valor !== valor) setTexto(formatarSimilaridade(valor));
  }, [valor]); // eslint-disable-line react-hooks/exhaustive-deps
  const { erro } = analisarSimilaridade(texto);
  const mudar = (t: string) => {
    setTexto(t);
    const a = analisarSimilaridade(t);
    if (a.valor !== valor) aoMudar(a.valor);
  };
  return (
    <span className="campo-similaridade">
      <input className={`entrada numero-curto${erro ? " invalida" : ""}`} inputMode="decimal" placeholder="sem limiar" aria-label="Similaridade mínima"
        aria-invalid={!!erro} aria-describedby="similaridade-situacao" value={texto} onChange={(e) => mudar(e.target.value)} />
      {texto && <button type="button" className="link pequeno" onClick={() => mudar("")}>Remover limiar</button>}
      <span id="similaridade-situacao" className={erro ? "erro-campo" : "subtitulo"} role="status">
        {erro ? `${erro} Nenhum limiar será aplicado até corrigir.` : valor != null ? `Limiar aplicado: ${formatarSimilaridade(valor)}.` : "Nenhum limiar aplicado."}
      </span>
    </span>
  );
}

export function OpcoesRecuperacao({ f, aoMudar, mecanismo }: { f: FiltrosRecuperacao; aoMudar: (f: FiltrosRecuperacao) => void; mecanismo: string }) {
  const tipos = new Set(f.ocultar_tipos ?? []);
  const alt = (t: string) => { const n = new Set(tipos); if (n.has(t)) n.delete(t); else n.add(t); aoMudar({ ...f, ocultar_tipos: [...n].sort() }); };
  const ativos = (f.ignorar_funcionais ? 1 : 0) + tipos.size + (f.exigir_termo ? 1 : 0) + (f.termos_discriminativos ? 1 : 0) + (f.similaridade_minima != null ? 1 : 0);
  const [aberto, setAberto] = useState(ativos > 0);
  useEffect(() => { if (ativos > 0) setAberto(true); }, [ativos > 0]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    // 008: abrir/fechar é do pesquisador; o painel não se fecha sozinho quando a última opção é desmarcada
    <details className="opcoes-recuperacao" open={aberto} onToggle={(e) => setAberto((e.currentTarget as HTMLDetailsElement).open)}>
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
            <label className="caixa"><input type="checkbox" checked={!!f.termos_discriminativos} onChange={(e) => aoMudar({ ...f, termos_discriminativos: e.target.checked || undefined })} />
              {" "}…exigir ao menos um termo <strong>discriminativo</strong> da consulta (presente em até 5% das páginas da biblioteca) <span className="subtitulo">— palavras muito comuns no acervo não bastam; oculta também resultados em outro idioma</span></label>
            <div className="campo-em-linha">Similaridade mínima nas páginas só semânticas (opcional, sem padrão):
              <CampoSimilaridade valor={f.similaridade_minima} aoMudar={(v) => aoMudar({ ...f, similaridade_minima: v })} />
            </div>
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
  if (f.termos_discriminativos && mecanismo !== "lexical") o.termos_discriminativos = true;
  if (f.similaridade_minima != null && mecanismo !== "lexical") o.similaridade_minima = f.similaridade_minima;
  return o;
}

const ROTULO_OCULTADA: Record<string, string> = {
  referencias: "prováveis referências", pre_textual: "prováveis pré-textuais", sem_termo: "só semânticas sem termo da consulta",
  abaixo_similaridade: "só semânticas abaixo da similaridade mínima", sem_termo_discriminativo: "só semânticas sem termo discriminativo",
};

/** Resumo do que as opções e o mecanismo fizeram: palavras ignoradas, páginas ocultadas, composição da
 * híbrida, distribuição de similaridade e presença dos termos da consulta. Só descreve; não julga relevância. */
export function ResumoRecuperacao({ filtragem, funcionais, aviso_operadores, diagnostico, mecanismo, historico = false }: {
  filtragem?: Filtragem | null; funcionais?: PalavrasFuncionais | null; aviso_operadores?: string | null; diagnostico?: DiagnosticoRecuperacao | null; mecanismo?: string;
  /** registro de uma execução já feita: as opções não podem ser desmarcadas, só usadas numa nova execução */
  historico?: boolean;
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
      {funcionais?.preservadas && funcionais.preservadas.length > 0 && (
        <p className="subtitulo">Preservadas pela sintaxe da consulta: {funcionais.preservadas.map((p) => `“${p.palavra}” (${p.motivo})`).join("; ")}.</p>
      )}
      {filtragem && oc.length > 0 && (
        <p>Opções aplicadas, nesta ordem: {filtragem.antes} página(s) encontradas pelo mecanismo; {oc.map(([k, n]) => `${n} ${ROTULO_OCULTADA[k] ?? k}`).join("; ")} ocultada(s)
          {" "}(total {filtragem.antes - filtragem.depois}); <strong>{filtragem.depois}</strong> mostrada(s).{" "}
          {historico ? "Este é o registro da execução: para ver as páginas ocultadas, faça uma nova execução sem essas opções (este registro não muda)."
            : "Para ver todas, desmarque as opções e pesquise de novo."}</p>
      )}
      {d?.composicao && mecanismo === "hibrido" && (
        <p>Composição da híbrida: <strong>{d.composicao.ambos}</strong> página(s) encontradas pelos dois mecanismos, {d.composicao.so_lexical} só pela lexical e {d.composicao.so_semantico} só pela semântica (antes das opções).</p>
      )}
      {d?.similaridade && (
        <p className="subtitulo">Similaridade nas {d.similaridade.paginas} página(s) com trecho semântico: máxima {d.similaridade.maxima.toFixed(3)}, mediana {d.similaridade.mediana.toFixed(3)}, mínima {d.similaridade.minima.toFixed(3)}. Os valores dependem do modelo e do corpus; não há limiar universal de relevância.</p>
      )}
      {d?.termos_consulta && (
        <p className="subtitulo">Palavras da consulta nas {d.termos_consulta.paginas_semanticas} página(s) semânticas: {d.termos_consulta.por_termo.map((t) => `${t.termo} (${t.paginas})`).join(", ")}; {d.termos_consulta.com_algum_termo} página(s) com ao menos uma.
          {d.termos_consulta.paginas_biblioteca != null && <> Frequência na biblioteca ({d.termos_consulta.paginas_biblioteca} páginas com texto): {d.termos_consulta.por_termo.map((t) => `${t.termo} em ${t.paginas_biblioteca ?? "?"}${t.discriminativo ? " (discriminativo)" : ""}`).join(", ")}; {d.termos_consulta.com_termo_discriminativo} página(s) semânticas com termo discriminativo. Só descreve; nada é ocultado sem a opção.</>}</p>
      )}
      {d?.aviso_termos && <p className="aviso atencao">{d.aviso_termos}</p>}
      {filtragem?.aviso_discriminativos && <p className="aviso informacao">{filtragem.aviso_discriminativos}</p>}
    </div>
  );
}

/** Prévia do trecho: recolhida em poucas linhas; o botão para ver o trecho inteiro só aparece quando o
 * texto de fato não cabe (medido no próprio elemento, também ao redimensionar). Nada é cortado no texto. */
export function PreviaTrecho({ segs, children }: { segs: Segmento[] | null | undefined; children: ReactNode }) {
  const [aberto, setAberto] = useState(false);
  const [transborda, setTransborda] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const chave = (segs ?? []).map((s) => s.texto).join("");
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el || aberto) return;
    const medir = () => setTransborda(el.scrollHeight > el.clientHeight + 1);
    medir();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(medir);
    ro.observe(el);
    return () => ro.disconnect();
  }, [chave, aberto]);
  return (
    <>
      <div ref={ref} className={`trecho-resultado${!aberto ? " recolhido" : ""}`}>{children}</div>
      {(transborda || aberto) && <button type="button" className="link pequeno" aria-expanded={aberto} onClick={() => setAberto((a) => !a)}>{aberto ? "Recolher trecho" : "Mostrar trecho inteiro"}</button>}
    </>
  );
}
