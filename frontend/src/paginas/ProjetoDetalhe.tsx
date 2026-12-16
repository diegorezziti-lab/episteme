import { useCallback, useEffect, useState } from "react";
import { FileText, StickyNote } from "lucide-react";
import { api, ErroApi, formatarData } from "../api";
import { useEpisteme } from "../contexto";
import { irPara } from "../rotas";
import { ROTULOS_TIPO_PROJETO, type Documento, type Nota, type Projeto } from "../tipos";
import { FormularioProjeto, Modal } from "../componentes/FormularioProjeto";

export function ProjetoDetalhe({ id }: { id: string }) {
  const { avisar, avisarErro, confirmar, recarregarProjetos, projetoAtivoId, definirProjetoAtivo } = useEpisteme();
  const [projeto, setProjeto] = useState<Projeto | null>(null);
  const [naoEncontrado, setNaoEncontrado] = useState(false);
  const [notas, setNotas] = useState<Nota[]>([]);
  const [docs, setDocs] = useState<Documento[]>([]);
  const [editando, setEditando] = useState(false);

  const carregar = useCallback(async () => {
    try {
      const [p, n, d] = await Promise.all([
        api.get<Projeto>(`/api/projetos/${id}`),
        api.get<Nota[]>(`/api/projetos/${id}/notas`),
        api.get<Documento[]>(`/api/documentos?projeto_id=${id}`),
      ]);
      setProjeto(p);
      setNotas(n);
      setDocs(d);
    } catch (e) {
      if (e instanceof ErroApi && e.status === 404) setNaoEncontrado(true);
      else avisarErro(e);
    }
  }, [id, avisarErro]);
  useEffect(() => { void carregar(); }, [carregar]);

  if (naoEncontrado) return <div className="aviso erro">Projeto não encontrado. <a href="#/projetos">Voltar aos projetos</a></div>;
  if (!projeto) return <p className="subtitulo">Carregando…</p>;

  const salvar = async (d: Partial<Projeto>) => {
    const p = await api.put<Projeto>(`/api/projetos/${id}`, { titulo: projeto.titulo, tipo: projeto.tipo, descricao: projeto.descricao, nome_curto: projeto.nome_curto, arquivado: projeto.arquivado, ...d });
    setProjeto(p);
    await recarregarProjetos();
  };

  const excluir = async () => {
    const ok = await confirmar({
      titulo: "Excluir projeto?",
      mensagem: `"${projeto.titulo}" e suas ${notas.length} nota(s) serão excluídos. Os ${docs.length} documento(s) vinculados permanecem na biblioteca central. Esta ação não pode ser desfeita (exceto por restauração de backup).`,
      rotuloConfirmar: "Excluir projeto",
      perigo: true,
    });
    if (!ok) return;
    try {
      await api.del(`/api/projetos/${id}?confirmar=true`);
      if (projetoAtivoId === id) definirProjetoAtivo(null);
      await recarregarProjetos();
      avisar("Projeto excluído.");
      irPara("/projetos");
    } catch (e) {
      avisarErro(e);
    }
  };

  return (
    <>
      <div className="cabecalho-pagina">
        <div style={{ flex: 1 }}>
          <div className="subtitulo"><a href="#/projetos">Projetos</a> / {ROTULOS_TIPO_PROJETO[projeto.tipo] ?? projeto.tipo}</div>
          <h1>{projeto.titulo} {projeto.nome_curto && <span className="chip acento">{projeto.nome_curto}</span>} {projeto.arquivado && <span className="chip">arquivado</span>}</h1>
          <div className="subtitulo">Criado em {formatarData(projeto.criado_em)} · atualizado em {formatarData(projeto.atualizado_em)}</div>
        </div>
        <div className="grupo-botoes">
          {projetoAtivoId === id ? (
            <span className="chip acento">Projeto ativo</span>
          ) : (
            <button className="botao primario" onClick={() => definirProjetoAtivo(id)}>Tornar ativo</button>
          )}
          <button className="botao" onClick={() => setEditando(true)}>Editar</button>
          <button
            className="botao"
            onClick={() => salvar({ arquivado: !projeto.arquivado }).then(() => avisar(projeto.arquivado ? "Projeto reativado." : "Projeto arquivado.")).catch(avisarErro)}
          >
            {projeto.arquivado ? "Desarquivar" : "Arquivar"}
          </button>
          <button className="botao perigo" onClick={excluir}>Excluir</button>
        </div>
      </div>
      {projeto.descricao && <p style={{ whiteSpace: "pre-wrap", maxWidth: 900 }}>{projeto.descricao}</p>}

      <div className="duas-colunas secao">
        <SecaoNotas projetoId={id} notas={notas} recarregar={carregar} />
        <section>
          <div className="cabecalho-pagina">
            <h2 style={{ flex: 1, margin: 0 }}>Documentos do projeto ({docs.length})</h2>
            <button className="botao" onClick={() => { definirProjetoAtivo(id); irPara("/biblioteca"); }}>Adicionar pela biblioteca</button>
          </div>
          {docs.length === 0 ? (
            <div className="estado-vazio"><FileText aria-hidden /><p>Nenhum documento vinculado.</p></div>
          ) : (
            <table className="tabela">
              <thead><tr><th>Documento</th><th>Páginas</th><th></th></tr></thead>
              <tbody>
                {docs.map((d) => (
                  <tr key={d.id} onClick={() => irPara(`/documentos/${d.id}`)}>
                    <td><a href={`#/documentos/${d.id}`}>{d.metadados.titulo ?? d.nome_original}</a></td>
                    <td>{d.num_paginas ?? "—"}</td>
                    <td style={{ textAlign: "right" }}>
                      <button
                        className="botao discreto"
                        onClick={async (e) => {
                          e.stopPropagation();
                          try {
                            await api.del(`/api/projetos/${id}/documentos/${d.id}`);
                            avisar("Documento desvinculado do projeto (continua na biblioteca).");
                            await carregar();
                          } catch (er) { avisarErro(er); }
                        }}
                      >
                        Desvincular
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>

      {editando && (
        <Modal titulo="Editar projeto" aoFechar={() => setEditando(false)}>
          <FormularioProjeto
            inicial={projeto}
            rotulo="Salvar"
            aoCancelar={() => setEditando(false)}
            aoSalvar={async (d) => {
              await salvar(d);
              avisar("Projeto atualizado.");
              setEditando(false);
            }}
          />
        </Modal>
      )}
    </>
  );
}

function SecaoNotas({ projetoId, notas, recarregar }: { projetoId: string; notas: Nota[]; recarregar: () => Promise<void> }) {
  const { avisar, avisarErro, confirmar } = useEpisteme();
  const [editandoId, setEditandoId] = useState<string | "nova" | null>(null);
  const [titulo, setTitulo] = useState("");
  const [corpo, setCorpo] = useState("");

  const abrir = (n?: Nota) => {
    setEditandoId(n ? n.id : "nova");
    setTitulo(n?.titulo ?? "");
    setCorpo(n?.corpo ?? "");
  };

  const salvar = async () => {
    if (!titulo.trim()) return avisar("Informe um título para a nota.", "atencao");
    try {
      if (editandoId === "nova") await api.post(`/api/projetos/${projetoId}/notas`, { titulo, corpo });
      else await api.put(`/api/notas/${editandoId}`, { titulo, corpo });
      setEditandoId(null);
      avisar("Nota salva.");
      await recarregar();
    } catch (e) { avisarErro(e); }
  };

  const formulario = (
    <div className="nota">
      <div className="campo">
        <label htmlFor="nota-titulo">Título da nota</label>
        <input id="nota-titulo" type="text" value={titulo} onChange={(e) => setTitulo(e.target.value)} autoFocus />
      </div>
      <div className="campo">
        <label htmlFor="nota-corpo">Texto</label>
        <textarea id="nota-corpo" rows={6} value={corpo} onChange={(e) => setCorpo(e.target.value)} />
      </div>
      <div className="grupo-botoes">
        <button className="botao primario" onClick={salvar}>Salvar nota</button>
        <button className="botao" onClick={() => setEditandoId(null)}>Cancelar</button>
      </div>
    </div>
  );

  return (
    <section>
      <div className="cabecalho-pagina">
        <h2 style={{ flex: 1, margin: 0 }}>Notas ({notas.length})</h2>
        <button className="botao" onClick={() => abrir()} disabled={editandoId !== null}>Nova nota</button>
      </div>
      <div className="lista-notas">
        {editandoId === "nova" && formulario}
        {notas.length === 0 && editandoId === null && (
          <div className="estado-vazio"><StickyNote aria-hidden /><p>Sem notas neste projeto.</p></div>
        )}
        {notas.map((n) =>
          editandoId === n.id ? (
            <div key={n.id}>{formulario}</div>
          ) : (
            <article key={n.id} className="nota">
              <div className="grupo-botoes">
                <strong style={{ flex: 1 }}>{n.titulo}</strong>
                <span className="subtitulo">{formatarData(n.atualizado_em)}</span>
                <button className="botao discreto" onClick={() => abrir(n)}>Editar</button>
                <button
                  className="botao discreto"
                  onClick={async () => {
                    const ok = await confirmar({ titulo: "Excluir nota?", mensagem: `A nota "${n.titulo}" será excluída.`, rotuloConfirmar: "Excluir", perigo: true });
                    if (!ok) return;
                    try { await api.del(`/api/notas/${n.id}`); avisar("Nota excluída."); await recarregar(); } catch (e) { avisarErro(e); }
                  }}
                >
                  Excluir
                </button>
              </div>
              {n.corpo && <div className="nota-corpo">{n.corpo}</div>}
            </article>
          ),
        )}
      </div>
    </section>
  );
}
