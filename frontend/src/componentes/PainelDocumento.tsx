import { useEffect, useState } from "react";
import { ExternalLink, History } from "lucide-react";
import { api, formatarData, formatarTamanho } from "../api";
import { useEpisteme } from "../contexto";
import { ROTULOS_TIPO_DOCUMENTO, type Documento, type Metadados } from "../tipos";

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
  useEffect(() => { setForm(paraForm(documento.metadados)); setVersoes(null); }, [documento]);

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

  const m = documento.metadados;
  return (
    <div>
      <h3>Propriedades do documento</h3>
      <dl className="propriedades">
        <dt>Arquivo original</dt>
        <dd>{documento.nome_original ?? "—"}</dd>
        <dt>Páginas · tamanho</dt>
        <dd>{documento.num_paginas ?? "—"} · {formatarTamanho(documento.tamanho)}</dd>
        <dt>SHA-256 (identidade do original)</dt>
        <dd className="mono">{documento.sha256 ?? "—"}</dd>
        <dt>Importado em</dt>
        <dd>{formatarData(documento.criado_em)}</dd>
      </dl>
      <div className="grupo-botoes" style={{ margin: "12px 0" }}>
        <a className="botao" href={`#/documentos/${documento.id}`}>Visualizar</a>
        <button
          className="botao"
          onClick={() => api.post(`/api/documentos/${documento.id}/abrir-externo`).then(() => avisar("Abrindo no aplicativo padrão do sistema…", "informacao")).catch(avisarErro)}
        >
          <ExternalLink aria-hidden /> Abrir externamente
        </button>
      </div>

      <h3 className="secao">Metadados bibliográficos</h3>
      <p className="subtitulo">
        Preenchimento manual. Campos vazios permanecem em branco: o Episteme não presume metadados.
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
