import { useEffect, useState } from "react";
import { BookOpen, FolderKanban } from "lucide-react";
import { api, formatarData } from "../api";
import { useEpisteme } from "../contexto";
import type { Documento, Projeto, Backup } from "../tipos";
import { ROTULOS_TIPO_PROJETO } from "../tipos";
import { irPara } from "../rotas";

interface DadosVisao {
  contagens: { projetos_ativos: number; projetos_arquivados: number; documentos: number; notas: number };
  projetos_recentes: Projeto[];
  documentos_recentes: Documento[];
  ultimo_backup: Backup | null;
}

export function VisaoGeral() {
  const { avisarErro, estado } = useEpisteme();
  const [dados, setDados] = useState<DadosVisao | null>(null);

  useEffect(() => {
    api.get<DadosVisao>("/api/visao-geral").then(setDados).catch(avisarErro);
  }, [avisarErro]);

  if (!dados) return <p className="subtitulo">Carregando…</p>;
  const c = dados.contagens;
  return (
    <>
      <div className="cabecalho-pagina">
        <div style={{ flex: 1 }}>
          <h1>Visão geral</h1>
          <div className="subtitulo">Estado atual dos seus projetos e da biblioteca central.</div>
        </div>
        <button className="botao primario" onClick={() => irPara("/projetos/novo")}>Novo projeto</button>
        <button className="botao" onClick={() => irPara("/biblioteca")}>Importar PDFs</button>
      </div>

      {estado?.pasta_sincronizada && (
        <div className="aviso atencao">
          A pasta de dados parece estar em uma pasta sincronizada (OneDrive, Dropbox ou Google Drive). Isso pode corromper o banco de dados. Recomenda-se usar uma pasta local.
        </div>
      )}
      {!dados.ultimo_backup && (c.projetos_ativos > 0 || c.documentos > 0) && (
        <div className="aviso atencao">
          Ainda não há backup. Crie um em <a href="#/configuracoes">Configurações</a>.
        </div>
      )}

      <div className="grade">
        <Indicador valor={c.projetos_ativos} rotulo="projetos ativos" extra={c.projetos_arquivados ? `${c.projetos_arquivados} arquivado(s)` : undefined} />
        <Indicador valor={c.documentos} rotulo="documentos na biblioteca" />
        <Indicador valor={c.notas} rotulo="notas de projeto" />
        <Indicador
          valor={dados.ultimo_backup ? formatarData(dados.ultimo_backup.modificado_em) : "—"}
          rotulo="último backup"
          pequeno
        />
      </div>

      <div className="duas-colunas secao">
        <section>
          <h2>Projetos recentes</h2>
          {dados.projetos_recentes.length === 0 ? (
            <div className="estado-vazio">
              <FolderKanban aria-hidden />
              <p>Nenhum projeto ainda.</p>
              <button className="botao primario" onClick={() => irPara("/projetos/novo")}>Criar o primeiro projeto</button>
            </div>
          ) : (
            <table className="tabela">
              <thead><tr><th>Projeto</th><th>Tipo</th><th>Atualizado</th></tr></thead>
              <tbody>
                {dados.projetos_recentes.map((p) => (
                  <tr key={p.id} onClick={() => irPara(`/projetos/${p.id}`)}>
                    <td><a href={`#/projetos/${p.id}`}>{p.titulo}</a></td>
                    <td>{ROTULOS_TIPO_PROJETO[p.tipo] ?? p.tipo}</td>
                    <td>{formatarData(p.atualizado_em)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
        <section>
          <h2>Documentos recentes</h2>
          {dados.documentos_recentes.length === 0 ? (
            <div className="estado-vazio">
              <BookOpen aria-hidden />
              <p>A biblioteca está vazia.</p>
              <button className="botao" onClick={() => irPara("/biblioteca")}>Ir para a biblioteca</button>
            </div>
          ) : (
            <table className="tabela">
              <thead><tr><th>Documento</th><th>Páginas</th><th>Importado</th></tr></thead>
              <tbody>
                {dados.documentos_recentes.map((d) => (
                  <tr key={d.id} onClick={() => irPara(`/documentos/${d.id}`)}>
                    <td><a href={`#/documentos/${d.id}`}>{d.metadados.titulo ?? d.nome_original}</a></td>
                    <td>{d.num_paginas ?? "—"}</td>
                    <td>{formatarData(d.criado_em)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>
    </>
  );
}

function Indicador({ valor, rotulo, extra, pequeno }: { valor: number | string; rotulo: string; extra?: string; pequeno?: boolean }) {
  return (
    <div className="cartao">
      <div className="indicador" style={pequeno ? { fontSize: "1.2rem", paddingTop: 8 } : undefined}>{valor}</div>
      <div className="indicador-rotulo">{rotulo}{extra ? ` · ${extra}` : ""}</div>
    </div>
  );
}
