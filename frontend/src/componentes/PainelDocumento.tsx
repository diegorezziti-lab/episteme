import { useCallback, useEffect, useState } from "react";
import { Check, ExternalLink, Globe, History, X } from "lucide-react";
import { api, formatarData } from "../api";
import { useEpisteme } from "../contexto";
import { linkDocumento } from "../rotas";
import { SeloIndexacao } from "../paginas/Biblioteca";
import { AbaAnotacoes, AbaDetalhesTecnicos, AbaOrganizacao } from "./AbasDocumento";
import { PaginacaoEditorial } from "./PaginacaoEditorial";
import {
  ROTULOS_CAMPO, ROTULOS_ORIGEM, ROTULOS_TIPO_DOCUMENTO, ROTULOS_VERSAO_DOCUMENTAL, type Documento, type Metadados, type Sugestao,
} from "../tipos";

const CAMPOS: { chave: keyof Metadados; rotulo: string; ajuda?: string }[] = [
  { chave: "titulo", rotulo: "Título" },
  { chave: "ano", rotulo: "Ano" },
  { chave: "edicao", rotulo: "Edição" },
  { chave: "idioma", rotulo: "Idioma" },
  { chave: "periodico", rotulo: "Periódico / série" },
  { chave: "volume", rotulo: "Volume" },
  { chave: "numero", rotulo: "Número / fascículo" },
  { chave: "paginas", rotulo: "Páginas (intervalo editorial)", ajuda: "Para artigo ou capítulo: intervalo na publicação, ex.: 45-67." },
  { chave: "numero_paginas", rotulo: "Total de páginas (livro)", ajuda: "Para livro, tese ou relatório: número total de páginas da obra, ex.: 320. Não é a contagem de páginas do PDF." },
  { chave: "editora", rotulo: "Editora" },
  { chave: "local_publicacao", rotulo: "Local de publicação" },
  { chave: "doi", rotulo: "DOI", ajuda: "Somente se constar no documento. Pode ser conferido no Crossref por ação explícita (consulta externa)." },
  { chave: "isbn", rotulo: "ISBN" },
  { chave: "url", rotulo: "URL" },
  { chave: "emissor", rotulo: "Emissor (normas)" },
  { chave: "numero_norma", rotulo: "Número da norma" },
  { chave: "issn", rotulo: "ISSN" },
  { chave: "outros_identificadores", rotulo: "Outros identificadores", ajuda: "PMID, PMCID, arXiv, handle etc., como constam no documento." },
  { chave: "data_publicacao", rotulo: "Data de publicação", ajuda: "Data da publicação editorial. Não confundir com a data de depósito em repositório nem com a data de registro do DOI." },
  { chave: "data_disponibilizacao", rotulo: "Data de disponibilização em repositório", ajuda: "Data de depósito ou disponibilização do preprint/manuscrito, quando houver." },
  { chave: "vigencia", rotulo: "Vigência conhecida", ajuda: "Registre o que é conhecido; a vigência não é presumida." },
  { chave: "observacoes", rotulo: "Observações" },
];

type Form = Record<string, string>;

function paraForm(m: Metadados): Form {
  const f: Form = {};
  for (const { chave } of CAMPOS) f[chave] = (m[chave] as string | null) ?? "";
  f.tipo_documento = m.tipo_documento ?? "";
  f.versao_documental = m.versao_documental ?? "";
  f.autores = (m.autores ?? []).join("\n");
  f.organizadores = (m.organizadores ?? []).join("\n");
  f.editores = (m.editores ?? []).join("\n");
  return f;
}

type AbaPainel = "metadados" | "organizacao" | "anotacoes" | "tecnicos";
const ABAS: { id: AbaPainel; rotulo: string }[] = [
  { id: "metadados", rotulo: "Metadados" },
  { id: "organizacao", rotulo: "Organização" },
  { id: "anotacoes", rotulo: "Anotações" },
  { id: "tecnicos", rotulo: "Detalhes técnicos" },
];
const CHAVE_ABA = "episteme.abaPainelDocumento";

export function PainelDocumento({ documento, aoAtualizar }: { documento: Documento; aoAtualizar: (d: Documento) => void }) {
  const { avisar, avisarErro } = useEpisteme();
  const [aba, setAba] = useState<AbaPainel>(() => (localStorage.getItem(CHAVE_ABA) as AbaPainel) || "metadados");
  useEffect(() => { localStorage.setItem(CHAVE_ABA, aba); }, [aba]);

  const recarregarDoc = useCallback(async () => {
    try { aoAtualizar(await api.get<Documento>(`/api/documentos/${documento.id}`)); } catch (e) { avisarErro(e); }
  }, [documento.id, aoAtualizar, avisarErro]);

  const ix = documento.indexacao;
  return (
    <div>
      <h3>Propriedades do documento</h3>
      <p className="nome-arquivo" title={documento.nome_original ?? undefined}>{documento.nome_original ?? "—"}</p>
      <div className="grupo-botoes" style={{ margin: "8px 0 12px" }}>
        <a className="botao" href={linkDocumento(documento.id)}>Visualizar</a>
        <button
          className="botao"
          onClick={() => api.post(`/api/documentos/${documento.id}/abrir-externo`).then(() => avisar("Abrindo no aplicativo padrão do sistema…", "informacao")).catch(avisarErro)}
        >
          <ExternalLink aria-hidden /> Abrir externamente
        </button>
      </div>

      <div className="linha-status">
        <SeloIndexacao d={documento} />
        <span className="subtitulo">
          {documento.num_paginas ?? "—"} páginas
          {ix && ix.estado === "concluido" && ix.paginas_sem_texto ? ` · ${ix.paginas_sem_texto} sem texto (não pesquisáveis)` : ""}
          {ix && ix.paginas_problema ? ` · ${ix.paginas_problema} com extração duvidosa` : ""}
        </span>
        {ix && ["pendente", "processando"].includes(ix.estado) && (
          <button className="botao discreto" onClick={() => api.post(`/api/indexacao/cancelar?documento_id=${documento.id}`).then(recarregarDoc).catch(avisarErro)}>Interromper</button>
        )}
        {ix && ["cancelado", "erro"].includes(ix.estado) && (
          <button className="botao discreto" onClick={() => api.post(`/api/indexacao/retomar?documento_id=${documento.id}`).then(recarregarDoc).catch(avisarErro)}>Retomar</button>
        )}
      </div>

      {documento.possiveis_duplicatas.length > 0 && (
        <div className="aviso atencao" role="note">
          Possível duplicata: mesmo DOI ou ISBN de{" "}
          {documento.possiveis_duplicatas.map((id, i) => <a key={id} href={linkDocumento(id)}>{i ? ", " : ""}outro documento</a>)}.
          Nada foi unido nem apagado; decida manualmente.
        </div>
      )}

      <div className="abas painel" role="tablist" aria-label="Seções das propriedades">
        {ABAS.map((a) => (
          <button key={a.id} role="tab" id={`aba-doc-${a.id}`} aria-selected={aba === a.id} aria-controls={`painel-doc-${a.id}`}
            className={`aba${aba === a.id ? " ativa" : ""}`} onClick={() => setAba(a.id)}>
            {a.rotulo}{a.id === "metadados" && documento.sugestoes_pendentes ? ` (${documento.sugestoes_pendentes})` : ""}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`painel-doc-${aba}`} aria-labelledby={`aba-doc-${aba}`}>
        {aba === "metadados" && <AbaMetadados documento={documento} aoAtualizar={aoAtualizar} aoMudar={recarregarDoc} />}
        {aba === "organizacao" && <AbaOrganizacao documento={documento} aoMudar={recarregarDoc} />}
        {aba === "anotacoes" && <AbaAnotacoes documento={documento} />}
        {aba === "tecnicos" && <AbaDetalhesTecnicos documento={documento} aoMudar={recarregarDoc} />}
      </div>
    </div>
  );
}

function AbaMetadados({ documento, aoAtualizar, aoMudar }: { documento: Documento; aoAtualizar: (d: Documento) => void; aoMudar: () => Promise<void> }) {
  const { avisar, avisarErro } = useEpisteme();
  const [form, setForm] = useState<Form>(() => paraForm(documento.metadados));
  const [salvando, setSalvando] = useState(false);
  const [versoes, setVersoes] = useState<Metadados[] | null>(null);
  // Só recarrega o formulário quando muda o documento ou a versão aprovada (não a cada atualização do estado de indexação)
  useEffect(() => { setForm(paraForm(documento.metadados)); setVersoes(null); }, [documento.id, documento.metadados.versao]); // eslint-disable-line react-hooks/exhaustive-deps

  const alterado = JSON.stringify(form) !== JSON.stringify(paraForm(documento.metadados));
  const definir = (k: string, v: string) => setForm((f) => ({ ...f, [k]: v }));

  const salvar = async () => {
    setSalvando(true);
    try {
      const linhas = (v: string) => v.split("\n").map((x) => x.trim()).filter(Boolean);
      const corpo: Record<string, unknown> = { ...form, autores: linhas(form.autores), organizadores: linhas(form.organizadores), editores: linhas(form.editores) };
      const d = await api.put<Documento>(`/api/documentos/${documento.id}/metadados`, corpo);
      aoAtualizar(d);
      avisar(`Metadados salvos (versão ${d.metadados.versao}).`);
    } catch (e) {
      avisarErro(e);
    } finally {
      setSalvando(false);
    }
  };

  const m = documento.metadados;
  return (
    <div>
      {(documento.alertas ?? []).map((a) => <div key={a} className="aviso atencao">{a}</div>)}
      <Sugestoes documento={documento} aoMudar={aoMudar} />
      <Crossref documento={documento} doiFormulario={form.doi} aoMudar={aoMudar} />

      <h4 className="secao-compacta">Metadados bibliográficos</h4>
      <p className="subtitulo">
        Metadados aprovados pelo pesquisador. Campos vazios permanecem em branco: o Episteme não presume metadados.
        {m.versao ? ` Versão ${m.versao}, editada em ${formatarData(m.editado_em)}.` : " Ainda não preenchidos."}
      </p>
      <form onSubmit={(e) => { e.preventDefault(); void salvar(); }}>
        <div className="campo">
          <label htmlFor="meta-tipo">Tipo de documento</label>
          <select id="meta-tipo" className="entrada" value={form.tipo_documento} onChange={(e) => definir("tipo_documento", e.target.value)}>
            <option value="">(não informado)</option>
            {Object.entries(ROTULOS_TIPO_DOCUMENTO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select>
        </div>
        <div className="campo">
          <label htmlFor="meta-versao-doc">Versão documental</label>
          <select id="meta-versao-doc" className="entrada" value={form.versao_documental} onChange={(e) => definir("versao_documental", e.target.value)}>
            <option value="">(não informada)</option>
            {Object.entries(ROTULOS_VERSAO_DOCUMENTAL).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select>
          <span className="ajuda">Qual versão do trabalho é este arquivo: a publicada pela editora, um manuscrito ou um preprint.</span>
        </div>
        <div className="campo">
          <label htmlFor="meta-autores">Autores</label>
          <textarea id="meta-autores" rows={3} value={form.autores} onChange={(e) => definir("autores", e.target.value)} placeholder="Um por linha: SOBRENOME, Nome" />
          <span className="ajuda">Um autor por linha, na forma SOBRENOME, Nome. Autor institucional: o nome completo da entidade, sem vírgula (ex.: Polícia Militar do Estado de São Paulo).</span>
        </div>
        <div className="linha-campos">
          <div className="campo">
            <label htmlFor="meta-organizadores">Organizadores (org.)</label>
            <textarea id="meta-organizadores" rows={2} value={form.organizadores} onChange={(e) => definir("organizadores", e.target.value)} placeholder="Um por linha" />
          </div>
          <div className="campo">
            <label htmlFor="meta-editores">Editores (ed.)</label>
            <textarea id="meta-editores" rows={2} value={form.editores} onChange={(e) => definir("editores", e.target.value)} placeholder="Um por linha" />
          </div>
        </div>
        <span className="ajuda">Organizadores e editores ficam separados dos autores. Sem autores, a referência ABNT entra pelo responsável com “(org.)” ou “(ed.)”.</span>
        {CAMPOS.map(({ chave, rotulo, ajuda }) => (
          <div className="campo" key={chave}>
            <label htmlFor={`meta-${chave}`}>{rotulo}</label>
            {chave === "titulo" || chave === "observacoes" ? (
              <textarea id={`meta-${chave}`} rows={chave === "titulo" ? 2 : 3} value={form[chave]} onChange={(e) => definir(chave, e.target.value)} />
            ) : (
              <input id={`meta-${chave}`} type="text" value={form[chave]} onChange={(e) => definir(chave, e.target.value)} />
            )}
            {ajuda && <span className="ajuda">{ajuda}</span>}
          </div>
        ))}
        <div className="grupo-botoes acoes-fixas">
          <button type="submit" className="botao primario" disabled={!alterado || salvando}>{salvando ? "Salvando…" : "Salvar metadados"}</button>
          <button type="button" className="botao" disabled={!alterado} onClick={() => setForm(paraForm(documento.metadados))}>Descartar alterações</button>
        </div>
      </form>

      {m.versao ? (
        <div className="secao-compacta">
          <button
            className="botao discreto"
            onClick={() => api.get<Metadados[]>(`/api/documentos/${documento.id}/metadados/versoes`).then(setVersoes).catch(avisarErro)}
          >
            <History aria-hidden /> Histórico de versões
          </button>
          {versoes && (
            <ol className="subtitulo">
              {versoes.map((v) => (
                <li key={v.versao}>Versão {v.versao} · {formatarData(v.editado_em)} · {ROTULOS_ORIGEM[v.origem ?? ""] ?? v.origem ?? "edição manual"} · {v.titulo ?? "(sem título)"}</li>
              ))}
            </ol>
          )}
        </div>
      ) : null}

      <details className="detalhes-tecnicos">
        <summary>Paginação editorial</summary>
        <PaginacaoEditorial documento={documento} />
      </details>
    </div>
  );
}

function valorTexto(v: string | string[] | null | undefined): string {
  if (v == null) return "";
  return Array.isArray(v) ? v.join("; ") : v;
}

interface Conflito { sugestao_id: string; campo: string; aprovado: string | string[]; sugerido: string | string[] }
interface ResultadoLote { aplicadas: number; conflitos: Conflito[]; versao: number | null; simulacao: boolean }

function Sugestoes({ documento, aoMudar }: { documento: Documento; aoMudar: () => Promise<void> }) {
  const { avisar, avisarErro, confirmar } = useEpisteme();
  const [itens, setItens] = useState<Sugestao[]>([]);
  const [marcadas, setMarcadas] = useState<string[]>([]);
  const carregar = useCallback(() => {
    api.get<Sugestao[]>(`/api/documentos/${documento.id}/sugestoes`).then((l) => { setItens(l); setMarcadas([]); }).catch(() => setItens([]));
  }, [documento.id]);
  useEffect(() => { carregar(); }, [carregar, documento.sugestoes_pendentes]);
  if (itens.length === 0) return null;

  // Duas sugestões para o mesmo campo não podem ser aceitas juntas: marcar uma desmarca a outra.
  const alternar = (s: Sugestao) => setMarcadas((atual) => atual.includes(s.id)
    ? atual.filter((x) => x !== s.id)
    : [...atual.filter((x) => itens.find((i) => i.id === x)?.campo !== s.campo), s.id]);

  const decidir = async (ids: string[], aceitar: boolean) => {
    if (ids.length === 0) return;
    try {
      let substituir = false;
      if (aceitar) {
        const previa = await api.post<ResultadoLote>(`/api/documentos/${documento.id}/sugestoes/lote`, { ids, aceitar: true, simular: true });
        if (previa.conflitos.length) {
          const linhas = previa.conflitos.map((c) => `• ${ROTULOS_CAMPO[c.campo] ?? c.campo}: “${valorTexto(c.aprovado)}” → “${valorTexto(c.sugerido)}”`).join("\n");
          const ok = await confirmar({
            titulo: "Substituir valores já aprovados?",
            mensagem: `${previa.conflitos.length} campo(s) já têm valor aprovado diferente:\n${linhas}\nOs valores anteriores ficam no histórico de versões.`,
            rotuloConfirmar: "Substituir",
          });
          if (!ok) return;
          substituir = true;
        }
      }
      const r = await api.post<ResultadoLote>(`/api/documentos/${documento.id}/sugestoes/lote`, { ids, aceitar, substituir });
      avisar(aceitar ? `${r.aplicadas} campo(s) aprovado(s) (versão ${r.versao} dos metadados).` : `${ids.length} sugestão(ões) rejeitada(s).`);
      carregar();
      await aoMudar();
    } catch (e) { avisarErro(e); }
  };

  return (
    <section className="secao-compacta" aria-labelledby="titulo-sugestoes">
      <h4 id="titulo-sugestoes">Sugestões ({itens.length})</h4>
      <p className="subtitulo">Não são metadados aprovados. Confira com o documento antes de aceitar. Cada sugestão pode ser aceita sozinha ou junto com outras selecionadas.</p>
      <ul className="lista-sugestoes">
        {itens.map((s) => (
          <li key={s.id}>
            <label className="caixa" style={{ whiteSpace: "normal", alignItems: "flex-start" }}>
              <input type="checkbox" checked={marcadas.includes(s.id)} onChange={() => alternar(s)} />
              <span><strong>{ROTULOS_CAMPO[s.campo] ?? s.campo}:</strong> {s.campo === "versao_documental" ? (ROTULOS_VERSAO_DOCUMENTAL[valorTexto(s.valor)] ?? valorTexto(s.valor)) : valorTexto(s.valor)}</span>
            </label>
            <div className="subtitulo">Origem: {ROTULOS_ORIGEM[s.origem] ?? s.origem}{s.detalhe ? ` — ${s.detalhe}` : ""}</div>
            <div className="grupo-botoes">
              <button className="botao" onClick={() => void decidir([s.id], true)}><Check aria-hidden /> Aceitar</button>
              <button className="botao discreto" onClick={() => void decidir([s.id], false)}><X aria-hidden /> Rejeitar</button>
            </div>
          </li>
        ))}
      </ul>
      <div className="grupo-botoes">
        <span className="subtitulo">{marcadas.length} selecionada(s)</span>
        <button className="botao primario" disabled={!marcadas.length} onClick={() => void decidir(marcadas, true)}>Aceitar selecionadas</button>
        <button className="botao discreto" disabled={!marcadas.length} onClick={() => void decidir(marcadas, false)}>Rejeitar selecionadas</button>
      </div>
    </section>
  );
}

interface Divergencia { campo: string; arquivo_ou_aprovado: string; crossref: string }
interface RespostaCrossref { doi: string; novas: number; divergencias: Divergencia[]; servico: string; data: string }

function Crossref({ documento, doiFormulario, aoMudar }: { documento: Documento; doiFormulario: string; aoMudar: () => Promise<void> }) {
  const { avisar, avisarErro, confirmar } = useEpisteme();
  const [consultando, setConsultando] = useState(false);
  const [resultado, setResultado] = useState<RespostaCrossref | null>(null);
  useEffect(() => setResultado(null), [documento.id]);
  const doi = (documento.metadados.doi || doiFormulario || "").trim();
  if (!doi) return null;

  const consultar = async () => {
    const ok = await confirmar({
      titulo: "Consultar o Crossref?",
      mensagem: `Será feita uma consulta externa, pela internet, ao serviço api.crossref.org. Será enviado somente o DOI “${doi}”. Nenhum PDF, texto, anotação ou dado da pesquisa é transmitido. O resultado chega como sugestões, que só valem depois de aprovadas por você.`,
      rotuloConfirmar: "Consultar",
    });
    if (!ok) return;
    setConsultando(true);
    try {
      const r = await api.post<RespostaCrossref>(`/api/documentos/${documento.id}/crossref`, { doi });
      setResultado(r);
      avisar(`Crossref: ${r.novas} sugestão(ões) nova(s)${r.divergencias.length ? `, ${r.divergencias.length} divergência(s)` : ""}.`);
      await aoMudar();
    } catch (e) { avisarErro(e); } finally { setConsultando(false); }
  };

  return (
    <section className="secao-compacta">
      <button className="botao" disabled={consultando} onClick={() => void consultar()} title="Consulta externa: envia apenas o DOI">
        <Globe aria-hidden /> {consultando ? "Consultando…" : "Consultar Crossref pelo DOI"}
      </button>
      <span className="ajuda" style={{ display: "block" }}>Opcional. O Episteme funciona inteiramente offline sem esta consulta.</span>
      {resultado && resultado.divergencias.length > 0 && (
        <div className="aviso atencao" role="note" style={{ marginTop: 8 }}>
          <strong>Divergências entre o Crossref e os dados do arquivo ou aprovados:</strong>
          <ul className="lista-compacta">
            {resultado.divergencias.map((d) => (
              <li key={d.campo}>{ROTULOS_CAMPO[d.campo] ?? d.campo}: arquivo/aprovado “{d.arquivo_ou_aprovado}” · Crossref “{d.crossref}”</li>
            ))}
          </ul>
          Confira no próprio documento antes de aceitar qualquer sugestão.
        </div>
      )}
      {resultado && resultado.divergencias.length === 0 && (
        <p className="subtitulo">Consulta feita em {resultado.data}: nenhuma divergência em título, ano ou número de autores.</p>
      )}
    </section>
  );
}
