import { useEffect, useState } from "react";
import { FolderKanban } from "lucide-react";
import { api, formatarData } from "../api";
import { useEpisteme } from "../contexto";
import { irPara } from "../rotas";
import { ROTULOS_TIPO_PROJETO, type Projeto } from "../tipos";
import { FormularioProjeto, Modal } from "../componentes/FormularioProjeto";

export function Projetos({ novo }: { novo?: boolean }) {
  const { avisar, avisarErro, recarregarProjetos, definirProjetoAtivo } = useEpisteme();
  const [lista, setLista] = useState<Projeto[] | null>(null);
  const [arquivados, setArquivados] = useState(false);
  const [criando, setCriando] = useState(!!novo);

  const carregar = () =>
    api.get<Projeto[]>(`/api/projetos?incluir_arquivados=${arquivados}`).then(setLista).catch(avisarErro);
  useEffect(() => { void carregar(); }, [arquivados]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => setCriando(!!novo), [novo]);

  const fecharCriacao = () => {
    setCriando(false);
    if (novo) irPara("/projetos");
  };

  return (
    <>
      <div className="cabecalho-pagina">
        <div style={{ flex: 1 }}>
          <h1>Projetos</h1>
          <div className="subtitulo">Cada projeto tem suas próprias notas e seu conjunto de documentos da biblioteca central.</div>
        </div>
        <label className="grupo-botoes" style={{ fontSize: "0.9rem" }}>
          <input type="checkbox" checked={arquivados} onChange={(e) => setArquivados(e.target.checked)} /> Mostrar arquivados
        </label>
        <button className="botao primario" onClick={() => setCriando(true)}>Novo projeto</button>
      </div>

      {lista === null ? (
        <p className="subtitulo">Carregando…</p>
      ) : lista.length === 0 ? (
        <div className="estado-vazio">
          <FolderKanban aria-hidden />
          <p>Nenhum projeto{arquivados ? "" : " ativo"}.</p>
          <button className="botao primario" onClick={() => setCriando(true)}>Criar projeto</button>
        </div>
      ) : (
        <table className="tabela">
          <thead>
            <tr><th>Título</th><th>Tipo</th><th>Notas</th><th>Documentos</th><th>Atualizado</th></tr>
          </thead>
          <tbody>
            {lista.map((p) => (
              <tr key={p.id} onClick={() => irPara(`/projetos/${p.id}`)}>
                <td>
                  <a href={`#/projetos/${p.id}`}>{p.titulo}</a>{" "}
                  {p.arquivado && <span className="chip">arquivado</span>}
                </td>
                <td>{ROTULOS_TIPO_PROJETO[p.tipo] ?? p.tipo}</td>
                <td>{p.num_notas}</td>
                <td>{p.num_documentos}</td>
                <td>{formatarData(p.atualizado_em)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {criando && (
        <Modal titulo="Novo projeto" aoFechar={fecharCriacao}>
          <FormularioProjeto
            rotulo="Criar projeto"
            aoCancelar={fecharCriacao}
            aoSalvar={async (d) => {
              const p = await api.post<Projeto>("/api/projetos", d);
              avisar("Projeto criado.");
              await recarregarProjetos();
              definirProjetoAtivo(p.id);
              setCriando(false);
              irPara(`/projetos/${p.id}`);
            }}
          />
        </Modal>
      )}
    </>
  );
}
