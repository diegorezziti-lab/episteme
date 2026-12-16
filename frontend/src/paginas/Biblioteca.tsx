import { useCallback, useEffect, useRef, useState } from "react";
import { BookOpen, Upload } from "lucide-react";
import { api, formatarData, ErroApi } from "../api";
import { useEpisteme } from "../contexto";
import { irPara } from "../rotas";
import type { Documento, ResultadoImportacao } from "../tipos";

export function Biblioteca({ selecionado, aoSelecionar }: { selecionado: Documento | null; aoSelecionar: (d: Documento | null) => void }) {
  const { avisar, avisarErro, confirmar, projetos, projetoAtivoId, recarregarProjetos } = useEpisteme();
  const [docs, setDocs] = useState<Documento[] | null>(null);
  const [filtro, setFiltro] = useState<"todos" | "projeto">("todos");
  const [importando, setImportando] = useState(false);
  const [resultados, setResultados] = useState<ResultadoImportacao[] | null>(null);
  const [busca, setBusca] = useState("");
  const entrada = useRef<HTMLInputElement>(null);
  const projetoAtivo = projetos.find((p) => p.id === projetoAtivoId) ?? null;

  const carregar = useCallback(async () => {
    try {
      const url = filtro === "projeto" && projetoAtivoId ? `/api/documentos?projeto_id=${projetoAtivoId}` : "/api/documentos";
      setDocs(await api.get<Documento[]>(url));
    } catch (e) { avisarErro(e); }
  }, [filtro, projetoAtivoId, avisarErro]);
  useEffect(() => { void carregar(); }, [carregar]);
  useEffect(() => { if (!projetoAtivoId) setFiltro("todos"); }, [projetoAtivoId]);
  // Mantém a lista coerente com edições feitas no painel de propriedades
  useEffect(() => {
    if (selecionado) setDocs((ds) => ds?.map((d) => (d.id === selecionado.id ? selecionado : d)) ?? ds);
  }, [selecionado]);

  const importar = async (arquivos: FileList | null) => {
    if (!arquivos || arquivos.length === 0) return;
    const fd = new FormData();
    for (const a of Array.from(arquivos)) fd.append("arquivos", a, a.name);
    if (projetoAtivoId) fd.append("projeto_id", projetoAtivoId);
    setImportando(true);
    setResultados(null);
    try {
      const r = await api.post<{ resultados: ResultadoImportacao[] }>("/api/documentos/importar", fd);
      setResultados(r.resultados);
      const ok = r.resultados.filter((x) => x.status !== "erro").length;
      avisar(`${ok} de ${r.resultados.length} arquivo(s) processado(s).`, ok === r.resultados.length ? "sucesso" : "atencao");
      await carregar();
      await recarregarProjetos();
    } catch (e) {
      avisarErro(e);
    } finally {
      setImportando(false);
      if (entrada.current) entrada.current.value = "";
    }
  };

  const excluir = async (d: Documento) => {
    const nome = d.metadados.titulo ?? d.nome_original ?? "documento";
    const ok = await confirmar({
      titulo: "Excluir documento da biblioteca?",
      mensagem: `"${nome}" será removido da biblioteca central${d.projetos.length ? ` e de ${d.projetos.length} projeto(s)` : ""}, junto com seus metadados. A cópia guardada pelo Episteme será apagada (o arquivo que você importou, na pasta de origem, não é afetado).`,
      rotuloConfirmar: "Excluir documento",
      perigo: true,
    });
    if (!ok) return;
    try {
      await api.del(`/api/documentos/${d.id}?confirmar=true`);
      if (selecionado?.id === d.id) aoSelecionar(null);
      avisar("Documento excluído.");
      await carregar();
      await recarregarProjetos();
    } catch (e) { avisarErro(e); }
  };

  const alternarVinculo = async (d: Documento) => {
    if (!projetoAtivoId) return;
    const vinculado = d.projetos.includes(projetoAtivoId);
    try {
      if (vinculado) await api.del(`/api/projetos/${projetoAtivoId}/documentos/${d.id}`);
      else await api.put(`/api/projetos/${projetoAtivoId}/documentos/${d.id}`);
      avisar(vinculado ? "Removido do projeto ativo." : "Adicionado ao projeto ativo.");
      await carregar();
      await recarregarProjetos();
      const atualizado = await api.get<Documento>(`/api/documentos/${d.id}`);
      if (selecionado?.id === d.id) aoSelecionar(atualizado);
    } catch (e) { if (!(e instanceof ErroApi && e.status === 404)) avisarErro(e); }
  };

  const termo = busca.trim().toLocaleLowerCase("pt-BR");
  const visiveis = (docs ?? []).filter((d) =>
    !termo ||
    [d.metadados.titulo, d.nome_original, ...(d.metadados.autores ?? []), d.metadados.ano]
      .some((v) => v?.toLocaleLowerCase("pt-BR").includes(termo)),
  );

  return (
    <>
      <div className="cabecalho-pagina">
        <div style={{ flex: 1 }}>
          <h1>Biblioteca</h1>
          <div className="subtitulo">
            Biblioteca central de PDFs. Os originais são preservados sem alteração e identificados pelo hash SHA-256.
            {projetoAtivo ? ` Novas importações também serão vinculadas ao projeto “${projetoAtivo.titulo}”.` : ""}
          </div>
        </div>
        <input ref={entrada} id="entrada-pdf" type="file" accept="application/pdf,.pdf" multiple hidden onChange={(e) => void importar(e.target.files)} />
        <button className="botao primario" onClick={() => entrada.current?.click()} disabled={importando}>
          <Upload aria-hidden /> {importando ? "Importando…" : "Importar PDFs"}
        </button>
      </div>

      <div className="grupo-botoes" style={{ marginBottom: 12 }}>
        <label htmlFor="filtro-docs" className="visualmente-oculto">Filtro</label>
        <select id="filtro-docs" className="entrada" style={{ width: "auto" }} value={filtro} onChange={(e) => setFiltro(e.target.value as "todos" | "projeto")}>
          <option value="todos">Todos os documentos</option>
          <option value="projeto" disabled={!projetoAtivoId}>Somente do projeto ativo</option>
        </select>
        <label htmlFor="filtro-lista" className="visualmente-oculto">Filtrar lista por título, autor, ano ou nome de arquivo</label>
        <input
          id="filtro-lista" type="search" style={{ maxWidth: 360 }} value={busca} onChange={(e) => setBusca(e.target.value)}
          placeholder="Filtrar por título, autor, ano ou nome do arquivo"
        />
        <span className="subtitulo" title="A busca no texto dos documentos será implementada no Incremento B.">
          Filtra apenas metadados; busca no conteúdo dos PDFs: Incremento B.
        </span>
      </div>

      {resultados && (
        <div className="aviso informacao" role="status">
          <strong>Resultado da importação</strong>
          <ul style={{ margin: "6px 0 0", paddingLeft: 20 }}>
            {resultados.map((r, i) => (
              <li key={i}>
                {r.nome}: {r.status === "importado" ? `importado (${r.num_paginas} pág.)` : r.status === "duplicado" ? "já existia" : "erro"}
                {r.mensagem ? ` — ${r.mensagem}` : ""}
              </li>
            ))}
          </ul>
          <button className="botao discreto" onClick={() => setResultados(null)}>Fechar</button>
        </div>
      )}

      {docs === null ? (
        <p className="subtitulo">Carregando…</p>
      ) : visiveis.length === 0 ? (
        <div className="estado-vazio">
          <BookOpen aria-hidden />
          <p>{docs.length === 0 ? "Nenhum documento nesta visualização." : "Nenhum documento corresponde ao filtro."}</p>
          {docs.length === 0 && <button className="botao primario" onClick={() => entrada.current?.click()}>Importar PDFs</button>}
        </div>
      ) : (
        <table className="tabela" aria-label="Documentos">
          <thead>
            <tr><th>Título / arquivo</th><th>Autores</th><th>Ano</th><th>Pág.</th><th>Importado</th><th></th></tr>
          </thead>
          <tbody>
            {visiveis.map((d) => (
              <tr
                key={d.id}
                aria-selected={selecionado?.id === d.id}
                tabIndex={0}
                onClick={() => aoSelecionar(d)}
                onDoubleClick={() => irPara(`/documentos/${d.id}`)}
                onKeyDown={(e) => { if (e.key === "Enter") irPara(`/documentos/${d.id}`); if (e.key === " ") { e.preventDefault(); aoSelecionar(d); } }}
              >
                <td>
                  {d.metadados.titulo ?? <span className="vazio-campo">(sem título)</span>}
                  <div className="subtitulo">{d.nome_original}</div>
                </td>
                <td>{d.metadados.autores?.join("; ") ?? <span className="vazio-campo">—</span>}</td>
                <td>{d.metadados.ano ?? <span className="vazio-campo">—</span>}</td>
                <td>{d.num_paginas ?? "—"}</td>
                <td>{formatarData(d.criado_em)}</td>
                <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                  <a className="botao discreto" href={`#/documentos/${d.id}`} onClick={(e) => e.stopPropagation()}>Abrir</a>
                  {projetoAtivoId && (
                    <button className="botao discreto" onClick={(e) => { e.stopPropagation(); void alternarVinculo(d); }}>
                      {d.projetos.includes(projetoAtivoId) ? "Remover do projeto" : "Adicionar ao projeto"}
                    </button>
                  )}
                  <button className="botao discreto" onClick={(e) => { e.stopPropagation(); void excluir(d); }}>Excluir</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
