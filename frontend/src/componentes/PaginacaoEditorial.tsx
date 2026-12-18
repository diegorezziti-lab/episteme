// Paginação editorial (INT-001): cadastro manual da correspondência entre página física do PDF e
// página editorial (impressa). Nada é inferido: o pesquisador registra regras por intervalo ou
// página a página; os rótulos declarados pelo arquivo são mostrados à parte e só passam a valer
// como paginação confirmada se o pesquisador os confirmar. Destaques já existentes não mudam.
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useEpisteme } from "../contexto";
import { linkDocumento } from "../rotas";
import type { Documento, PaginaEditorialInfo, Paginacao } from "../tipos";
import { intervalo, ROTULOS_ORIGEM_PAGINACAO } from "../util/paginacao";

export function PaginacaoEditorial({ documento }: { documento: Documento }) {
  const { avisar, avisarErro, confirmar } = useEpisteme();
  const [dados, setDados] = useState<Paginacao | null>(null);
  const [regra, setRegra] = useState({ de: "1", ate: "1", tipo: "sequencia", inicio: "1", por_pagina: "1" });
  const [mostrarTodas, setMostrarTodas] = useState(false);

  const carregar = useCallback(() => {
    api.get<Paginacao>(`/api/documentos/${documento.id}/paginacao`).then(setDados).catch(avisarErro);
  }, [documento.id, avisarErro]);
  useEffect(() => { carregar(); }, [carregar]);

  if (!dados) return <p className="subtitulo">Carregando paginação…</p>;
  if (dados.total === 0) return <p className="subtitulo">O número de páginas físicas ainda não é conhecido (aguarde a indexação).</p>;

  const aplicar = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const r = await api.post<{ paginas_cadastradas: number }>(`/api/documentos/${documento.id}/paginacao/regra`, {
        de: Number(regra.de), ate: Number(regra.ate), tipo: regra.tipo,
        inicio: regra.tipo === "sequencia" ? regra.inicio : null, por_pagina: Number(regra.por_pagina),
      });
      avisar(`${r.paginas_cadastradas} página(s) física(s) cadastrada(s). Destaques já existentes não foram alterados.`);
      carregar();
    } catch (err) { avisarErro(err); }
  };

  const limpar = async () => {
    const ok = await confirmar({
      titulo: "Remover toda a paginação cadastrada?",
      mensagem: "As correspondências registradas pelo pesquisador serão apagadas. Páginas editoriais gravadas em destaques individuais não são afetadas.",
      rotuloConfirmar: "Remover",
    });
    if (!ok) return;
    try { await api.del(`/api/documentos/${documento.id}/paginacao`); carregar(); } catch (err) { avisarErro(err); }
  };

  const c = dados.contagem;
  const visiveis = mostrarTodas ? dados.paginas : dados.paginas.slice(0, 40);
  return (
    <div>
      <p className="subtitulo">
        Página física é a posição no arquivo PDF; página editorial é o número impresso, usado na citação.
        O Episteme não deduz a página editorial: registre-a aqui quando for necessária.
      </p>
      <p className="subtitulo">
        {dados.total} páginas físicas · {c.pesquisador} registradas pelo pesquisador · {c.declarada_arquivo} com rótulo
        declarado no arquivo (não confirmado) · {c.nao_identificada} não identificadas.
      </p>
      <form className="grade-form" onSubmit={aplicar} aria-label="Cadastrar paginação por intervalo">
        <label>Da página física<input className="entrada" type="number" min={1} max={dados.total} value={regra.de} onChange={(e) => setRegra({ ...regra, de: e.target.value })} /></label>
        <label>Até a página física<input className="entrada" type="number" min={1} max={dados.total} value={regra.ate} onChange={(e) => setRegra({ ...regra, ate: e.target.value })} /></label>
        <label>Tipo
          <select className="entrada" value={regra.tipo} onChange={(e) => setRegra({ ...regra, tipo: e.target.value })}>
            <option value="sequencia">Numeração em sequência</option>
            <option value="sem_numero">Sem numeração (capa, preliminares)</option>
            <option value="rotulos_do_arquivo">Confirmar rótulos do arquivo</option>
          </select>
        </label>
        {regra.tipo === "sequencia" && (
          <>
            <label>Página editorial inicial<input className="entrada" value={regra.inicio} onChange={(e) => setRegra({ ...regra, inicio: e.target.value })} placeholder="ex.: 1, 25 ou iii" /></label>
            <label>Páginas editoriais por página física
              <select className="entrada" value={regra.por_pagina} onChange={(e) => setRegra({ ...regra, por_pagina: e.target.value })}>
                <option value="1">1</option><option value="2">2 (página dupla)</option><option value="3">3</option><option value="4">4</option>
              </select>
            </label>
          </>
        )}
        <div className="grupo-botoes"><button className="botao primario" type="submit">Aplicar</button></div>
      </form>

      <table className="tabela-paginacao secao-compacta">
        <thead><tr><th>Física</th><th>Editorial</th><th>Origem</th><th></th></tr></thead>
        <tbody>
          {visiveis.map((p) => <LinhaPagina key={p.pagina_fisica} documento={documento} p={p} aoMudar={carregar} />)}
        </tbody>
      </table>
      <div className="grupo-botoes" style={{ marginTop: 8 }}>
        {dados.paginas.length > 40 && (
          <button className="botao discreto" onClick={() => setMostrarTodas((v) => !v)}>
            {mostrarTodas ? "Mostrar só as primeiras 40" : `Mostrar todas as ${dados.paginas.length}`}
          </button>
        )}
        {c.pesquisador > 0 && <button className="botao discreto perigo" onClick={() => void limpar()}>Remover paginação cadastrada</button>}
      </div>
    </div>
  );
}

const ROTULOS_CURTOS: Record<string, string> = { pesquisador: "Pesquisador", declarada_arquivo: "Arquivo (não confirmada)", nao_identificada: "Não identificada" };

function LinhaPagina({ documento, p, aoMudar }: { documento: Documento; p: PaginaEditorialInfo; aoMudar: () => void }) {
  const { avisarErro } = useEpisteme();
  const [editando, setEditando] = useState(false);
  const [ini, setIni] = useState(p.inicio ?? "");
  const [fim, setFim] = useState(p.fim ?? "");
  const salvar = async (semNumero: boolean) => {
    try {
      await api.put(`/api/documentos/${documento.id}/paginacao/${p.pagina_fisica}`, { inicio: ini || null, fim: fim || null, sem_numero: semNumero });
      setEditando(false); aoMudar();
    } catch (e) { avisarErro(e); }
  };
  const remover = async () => {
    try { await api.del(`/api/documentos/${documento.id}/paginacao/${p.pagina_fisica}`); aoMudar(); } catch (e) { avisarErro(e); }
  };
  const editorial = p.sem_numero ? "sem número" : intervalo(p.inicio, p.fim) || "—";
  return (
    <tr>
      <td><a href={linkDocumento(documento.id, p.pagina_fisica)}>{p.pagina_fisica}</a></td>
      <td>
        {editando ? (
          <span className="grupo-botoes">
            <input aria-label={`Página editorial inicial da física ${p.pagina_fisica}`} value={ini} onChange={(e) => setIni(e.target.value)} />
            –
            <input aria-label={`Página editorial final da física ${p.pagina_fisica}`} value={fim} onChange={(e) => setFim(e.target.value)} placeholder="(opcional)" />
          </span>
        ) : editorial}
      </td>
      <td><span className={`chip${p.origem === "pesquisador" ? " sucesso" : p.origem === "declarada_arquivo" ? " atencao" : ""}`} title={ROTULOS_ORIGEM_PAGINACAO[p.origem]}>{ROTULOS_CURTOS[p.origem]}</span></td>
      <td>
        {editando ? (
          <span className="grupo-botoes">
            <button className="botao" onClick={() => void salvar(false)}>Salvar</button>
            <button className="botao discreto" onClick={() => void salvar(true)}>Sem número</button>
            <button className="botao discreto" onClick={() => setEditando(false)}>Cancelar</button>
          </span>
        ) : (
          <span className="grupo-botoes">
            <button className="botao discreto" onClick={() => setEditando(true)}>Editar</button>
            {p.origem === "pesquisador" && <button className="botao discreto" onClick={() => void remover()}>Limpar</button>}
          </span>
        )}
      </td>
    </tr>
  );
}
