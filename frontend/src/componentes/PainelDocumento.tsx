import { useCallback, useEffect, useState } from "react";
import { Check, ExternalLink, History, RefreshCw, X } from "lucide-react";
import { api, ErroApi, formatarData, formatarTamanho } from "../api";
import { useEpisteme } from "../contexto";
import { linkDocumento } from "../rotas";
import { avisarAgrupadoresAlterados, SeloIndexacao, useAgrupadores } from "../paginas/Biblioteca";
import {
  ROTULOS_CAMPO, ROTULOS_ORIGEM, ROTULOS_TIPO_DOCUMENTO, type Documento, type Metadados, type Sugestao,
} from "../tipos";

const CAMPOS: { chave: keyof Metadados; rotulo: string; ajuda?: string }[] = [
  { chave: "titulo", rotulo: "Título" },
  { chave: "ano", rotulo: "Ano" },
  { chave: "edicao", rotulo: "Edição" },
  { chave: "idioma", rotulo: "Idioma" },
  { chave: "periodico", rotulo: "Periódico / série" },
  { chave: "volume", rotulo: "Volume" },
  { chave: "numero", rotulo: "Número / fascículo" },
  { chave: "paginas", rotulo: "Páginas (intervalo editorial)" },
  { chave: "editora", rotulo: "Editora" },
  { chave: "local_publicacao", rotulo: "Local de publicação" },
  { chave: "doi", rotulo: "DOI", ajuda: "Somente se constar no documento. Não é verificado nesta versão." },
  { chave: "isbn", rotulo: "ISBN" },
  { chave: "url", rotulo: "URL" },
  { chave: "emissor", rotulo: "Emissor (normas)" },
  { chave: "numero_norma", rotulo: "Número da norma" },
  { chave: "data_publicacao", rotulo: "Data de publicação" },
  { chave: "vigencia", rotulo: "Vigência conhecida", ajuda: "Registre o que é conhecido; a vigência não é presumida." },
  { chave: "observacoes", rotulo: "Observações" },
];

type Form = Record<string, string>;

function paraForm(m: Metadados): Form {
  const f: Form = {};
  for (const { chave } of CAMPOS) f[chave] = (m[chave] as string | null) ?? "";
  f.tipo_documento = m.tipo_documento ?? "";
  f.autores = (m.autores ?? []).join("\n");
  return f;
}

export function PainelDocumento({ documento, aoAtualizar }: { documento: Documento; aoAtualizar: (d: Documento) => void }) {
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
      const corpo: Record<string, unknown> = { ...form, autores: form.autores.split("\n") };
      const d = await api.put<Documento>(`/api/documentos/${documento.id}/metadados`, corpo);
      aoAtualizar(d);
      avisar(`Metadados salvos (versão ${d.metadados.versao}).`);
    } catch (e) {
      avisarErro(e);
    } finally {
      setSalvando(false);
    }
  };

  const recarregarDoc = useCallback(async () => {
    try { aoAtualizar(await api.get<Documento>(`/api/documentos/${documento.id}`)); } catch (e) { avisarErro(e); }
  }, [documento.id, aoAtualizar, avisarErro]);

  const m = documento.metadados;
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
      <Sugestoes documento={documento} aoMudar={recarregarDoc} />
      <Organizacao documento={documento} aoMudar={recarregarDoc} />

      <details className="detalhes-tecnicos">
        <summary>Detalhes técnicos</summary>
        <dl className="propriedades">
          <dt>Tamanho</dt>
          <dd>{formatarTamanho(documento.tamanho)}</dd>
          <dt>SHA-256 (identidade do original)</dt>
          <dd className="mono">{documento.sha256 ?? "—"}</dd>
          <dt>Importado em</dt>
          <dd>{formatarData(documento.criado_em)}</dd>
          <dt>Extração de texto</dt>
          <dd>{ix?.extrator ?? "—"}{ix?.mensagem ? ` · ${ix.mensagem}` : ""}</dd>
        </dl>
        <button
          className="botao discreto"
          title="Apaga apenas o texto extraído e extrai de novo. O PDF original não é tocado."
          onClick={() => api.post(`/api/documentos/${documento.id}/reindexar`).then(() => { avisar("Reindexação enfileirada."); void recarregarDoc(); }).catch(avisarErro)}
        >
          <RefreshCw aria-hidden /> Reindexar texto
        </button>
      </details>

      <h3 className="secao">Metadados bibliográficos</h3>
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
          <label htmlFor="meta-autores">Autores</label>
          <textarea id="meta-autores" rows={3} value={form.autores} onChange={(e) => definir("autores", e.target.value)} placeholder="Um por linha: SOBRENOME, Nome" />
          <span className="ajuda">Um autor por linha, na forma SOBRENOME, Nome.</span>
        </div>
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
        <div className="grupo-botoes" style={{ position: "sticky", bottom: 0, background: "var(--cor-superficie)", padding: "8px 0" }}>
          <button type="submit" className="botao primario" disabled={!alterado || salvando}>{salvando ? "Salvando…" : "Salvar metadados"}</button>
          <button type="button" className="botao" disabled={!alterado} onClick={() => setForm(paraForm(documento.metadados))}>Descartar alterações</button>
        </div>
      </form>

      {m.versao ? (
        <div className="secao">
          <button
            className="botao discreto"
            onClick={() => api.get<Metadados[]>(`/api/documentos/${documento.id}/metadados/versoes`).then(setVersoes).catch(avisarErro)}
          >
            <History aria-hidden /> Histórico de versões
          </button>
          {versoes && (
            <ol className="subtitulo">
              {versoes.map((v) => (
                <li key={v.versao}>Versão {v.versao} · {formatarData(v.editado_em)} · {v.titulo ?? "(sem título)"}</li>
              ))}
            </ol>
          )}
        </div>
      ) : null}
    </div>
  );
}

function valorTexto(v: string | string[]): string {
  return Array.isArray(v) ? v.join("; ") : v;
}

function Sugestoes({ documento, aoMudar }: { documento: Documento; aoMudar: () => Promise<void> }) {
  const { avisar, avisarErro, confirmar } = useEpisteme();
  const [itens, setItens] = useState<Sugestao[]>([]);
  const carregar = useCallback(() => {
    api.get<Sugestao[]>(`/api/documentos/${documento.id}/sugestoes`).then(setItens).catch(() => setItens([]));
  }, [documento.id]);
  useEffect(() => { carregar(); }, [carregar, documento.sugestoes_pendentes]);
  if (itens.length === 0) return null;

  const decidir = async (s: Sugestao, aceitar: boolean, substituir = false) => {
    try {
      await api.post(`/api/sugestoes/${s.id}/decidir`, { aceitar, substituir });
      avisar(aceitar ? `${ROTULOS_CAMPO[s.campo] ?? s.campo} aprovado (nova versão dos metadados).` : "Sugestão rejeitada.");
      carregar();
      await aoMudar();
    } catch (e) {
      if (e instanceof ErroApi && e.status === 409) {
        const atual = documento.metadados[s.campo as keyof Metadados];
        const ok = await confirmar({
          titulo: "Substituir valor aprovado?",
          mensagem: `O campo “${ROTULOS_CAMPO[s.campo] ?? s.campo}” já tem o valor “${Array.isArray(atual) ? atual.join("; ") : atual}”. Substituir por “${valorTexto(s.valor)}”? O valor anterior fica no histórico de versões.`,
          rotuloConfirmar: "Substituir",
        });
        if (ok) await decidir(s, true, true);
      } else avisarErro(e);
    }
  };

  return (
    <section className="secao-compacta" aria-labelledby="titulo-sugestoes">
      <h3 id="titulo-sugestoes">Sugestões extraídas do arquivo</h3>
      <p className="subtitulo">Não são metadados aprovados. Confira com o documento antes de aceitar.</p>
      <ul className="lista-sugestoes">
        {itens.map((s) => (
          <li key={s.id}>
            <div><strong>{ROTULOS_CAMPO[s.campo] ?? s.campo}:</strong> {valorTexto(s.valor)}</div>
            <div className="subtitulo">Origem: {ROTULOS_ORIGEM[s.origem] ?? s.origem}{s.detalhe ? ` — ${s.detalhe}` : ""}</div>
            <div className="grupo-botoes">
              <button className="botao" onClick={() => void decidir(s, true)}><Check aria-hidden /> Aceitar</button>
              <button className="botao discreto" onClick={() => void decidir(s, false)}><X aria-hidden /> Rejeitar</button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Organizacao({ documento, aoMudar }: { documento: Documento; aoMudar: () => Promise<void> }) {
  const { avisarErro } = useEpisteme();
  const { colecoes, etiquetas } = useAgrupadores();
  if (colecoes.length === 0 && etiquetas.length === 0) {
    return <p className="subtitulo secao-compacta">Crie coleções e etiquetas na biblioteca para organizar os documentos.</p>;
  }
  const alternar = async (tipo: "colecoes" | "etiquetas", id: string, marcado: boolean) => {
    try {
      if (marcado) await api.del(`/api/${tipo}/${id}/documentos/${documento.id}`);
      else await api.put(`/api/${tipo}/${id}/documentos/${documento.id}`);
      await aoMudar();
      avisarAgrupadoresAlterados();
    } catch (e) { avisarErro(e); }
  };
  return (
    <section className="secao-compacta">
      {colecoes.length > 0 && (
        <fieldset className="grupo-chips">
          <legend>Coleções</legend>
          {colecoes.map((c) => {
            const marcado = documento.colecoes.includes(c.id);
            return <button key={c.id} className={`chip alternavel${marcado ? " marcado" : ""}`} aria-pressed={marcado} onClick={() => void alternar("colecoes", c.id, marcado)}>{c.nome}</button>;
          })}
        </fieldset>
      )}
      {etiquetas.length > 0 && (
        <fieldset className="grupo-chips">
          <legend>Etiquetas</legend>
          {etiquetas.map((c) => {
            const marcado = documento.etiquetas.includes(c.id);
            return <button key={c.id} className={`chip alternavel etiqueta-${c.cor}${marcado ? " marcado" : ""}`} aria-pressed={marcado} onClick={() => void alternar("etiquetas", c.id, marcado)}>{c.nome}</button>;
          })}
        </fieldset>
      )}
    </section>
  );
}
