import { useCallback, useEffect, useState } from "react";
import { Archive, FolderOpen } from "lucide-react";
import { api, formatarData, formatarTamanho } from "../api";
import { useEpisteme } from "../contexto";
import type { Backup, Tema } from "../tipos";
import { DesempenhoSemantica } from "../componentes/DesempenhoSemantica";

interface RelatorioRestauracao {
  destino: string;
  versao_episteme_do_backup: string;
  arquivos_verificados: number;
  contagens_restauradas: Record<string, number>;
  contagens_conferem: boolean;
  integridade: string;
}

export function Configuracoes() {
  const { estado, recarregarEstado, tema, definirTema, avisar, avisarErro, confirmar } = useEpisteme();
  const [backups, setBackups] = useState<Backup[] | null>(null);
  const [ocupado, setOcupado] = useState<string | null>(null);
  const [relatorio, setRelatorio] = useState<RelatorioRestauracao | null>(null);
  const [novaPasta, setNovaPasta] = useState("");

  const carregar = useCallback(() => api.get<Backup[]>("/api/backups").then(setBackups).catch(avisarErro), [avisarErro]);
  useEffect(() => { void carregar(); }, [carregar]);

  const criarBackup = async () => {
    setOcupado("backup");
    try {
      const r = await api.post<{ nome: string; tamanho: number }>("/api/backups");
      avisar(`Backup criado: ${r.nome} (${formatarTamanho(r.tamanho)}).`);
      await carregar();
      await recarregarEstado();
    } catch (e) { avisarErro(e); } finally { setOcupado(null); }
  };

  const restaurar = async (b: Backup) => {
    const ok = await confirmar({
      titulo: "Restaurar este backup?",
      mensagem: "O backup será restaurado em uma pasta NOVA e verificado. Seus dados atuais não serão alterados. Depois você poderá decidir se passa a usar a pasta restaurada.",
      rotuloConfirmar: "Restaurar em pasta nova",
    });
    if (!ok) return;
    setOcupado(b.nome);
    setRelatorio(null);
    try {
      setRelatorio(await api.post<RelatorioRestauracao>("/api/backups/restaurar", { nome_backup: b.nome }));
      avisar("Backup restaurado e verificado em pasta nova.");
    } catch (e) { avisarErro(e); } finally { setOcupado(null); }
  };

  const ativar = async () => {
    if (!relatorio) return;
    const ok = await confirmar({
      titulo: "Usar a pasta restaurada?",
      mensagem: "Na próxima vez que o Episteme for iniciado, ele usará a pasta restaurada. A pasta atual continuará intacta no disco. É preciso encerrar e abrir o Episteme novamente.",
      rotuloConfirmar: "Usar na próxima inicialização",
    });
    if (!ok) return;
    try {
      await api.post("/api/backups/ativar", { pasta: relatorio.destino });
      avisar("Configuração salva. Encerre e abra o Episteme novamente.", "atencao");
      await recarregarEstado();
    } catch (e) { avisarErro(e); }
  };

  const alterarPasta = async () => {
    const ok = await confirmar({
      titulo: "Alterar a pasta de dados?",
      mensagem: "A mudança vale a partir da próxima inicialização. Os dados atuais NÃO são movidos: para levá-los, crie um backup e restaure-o. Evite pastas sincronizadas pelo OneDrive.",
      rotuloConfirmar: "Alterar",
    });
    if (!ok) return;
    try {
      const r = await api.put<{ pasta_sincronizada: boolean; aviso: string }>("/api/sistema/pasta-dados", { caminho: novaPasta });
      avisar(r.pasta_sincronizada ? "Atenção: a pasta parece sincronizada (OneDrive ou similar)." : "Pasta salva. Reinicie o Episteme para usá-la.", r.pasta_sincronizada ? "atencao" : "sucesso");
      await recarregarEstado();
    } catch (e) { avisarErro(e); }
  };

  return (
    <>
      <div className="cabecalho-pagina"><h1>Configurações</h1></div>
      {estado?.reinicio_necessario && (
        <div className="aviso atencao">Há uma alteração que só vale após reiniciar: encerre o Episteme e abra-o novamente pelo atalho.</div>
      )}

      <div className="duas-colunas">
        <section className="cartao">
          <h2>Aparência</h2>
          <fieldset style={{ border: 0, padding: 0, margin: 0 }}>
            <legend className="subtitulo">Tema</legend>
            {(["claro", "escuro", "automatico"] as Tema[]).map((t) => (
              <label key={t} style={{ display: "block", margin: "6px 0" }}>
                <input type="radio" name="tema" checked={tema === t} onChange={() => void definirTema(t)} />{" "}
                {t === "claro" ? "Claro" : t === "escuro" ? "Escuro" : "Automático (segue o Windows)"}
              </label>
            ))}
          </fieldset>
        </section>

        <section className="cartao">
          <h2>Pasta de dados</h2>
          <p className="mono" style={{ overflowWrap: "anywhere" }}>{estado?.pasta_dados}</p>
          {estado?.pasta_sincronizada && <div className="aviso atencao">Esta pasta parece sincronizada (OneDrive ou similar). Recomenda-se uma pasta local.</div>}
          <div className="campo">
            <label htmlFor="nova-pasta">Nova pasta (vale na próxima inicialização)</label>
            <input id="nova-pasta" type="text" value={novaPasta} onChange={(e) => setNovaPasta(e.target.value)} placeholder="Ex.: D:\Pesquisa\Episteme" />
            <span className="ajuda">Precisa estar vazia ou já conter dados do Episteme. Os dados atuais não são movidos.</span>
          </div>
          <button className="botao" disabled={!novaPasta.trim()} onClick={alterarPasta}>Alterar pasta</button>
        </section>
      </div>

      <section className="cartao secao">
        <div className="cabecalho-pagina">
          <div style={{ flex: 1 }}>
            <h2 style={{ margin: 0 }}>Backup e restauração</h2>
            <div className="subtitulo">
              O backup reúne banco de dados, PDFs originais e um manifesto com o SHA-256 de cada arquivo em um único .zip.
              Guarde cópias fora deste computador (por exemplo, em um disco externo).
            </div>
          </div>
          <button className="botao" onClick={() => api.post("/api/sistema/abrir-pasta-backups").catch(avisarErro)}>
            <FolderOpen aria-hidden /> Abrir pasta de backups
          </button>
          <button className="botao primario" onClick={criarBackup} disabled={ocupado !== null}>
            <Archive aria-hidden /> {ocupado === "backup" ? "Criando…" : "Criar backup agora"}
          </button>
        </div>

        {backups === null ? <p className="subtitulo">Carregando…</p> : backups.length === 0 ? (
          <div className="estado-vazio"><Archive aria-hidden /><p>Nenhum backup encontrado nesta pasta de dados.</p></div>
        ) : (
          <table className="tabela">
            <thead><tr><th>Arquivo</th><th>Data</th><th>Tamanho</th><th></th></tr></thead>
            <tbody>
              {backups.map((b) => (
                <tr key={b.nome} style={{ cursor: "default" }}>
                  <td className="mono">{b.nome}</td>
                  <td>{formatarData(b.modificado_em)}</td>
                  <td>{formatarTamanho(b.tamanho)}</td>
                  <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                    <a className="botao discreto" href={`/api/backups/${encodeURIComponent(b.nome)}`} download>Baixar cópia</a>
                    <button className="botao discreto" onClick={() => restaurar(b)} disabled={ocupado !== null}>
                      {ocupado === b.nome ? "Restaurando…" : "Restaurar em pasta nova"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <p className="subtitulo" style={{ marginTop: 12 }}>
          Para restaurar um backup guardado em outro lugar, copie o .zip para a pasta de backups e atualize esta página,
          ou use o comando descrito em docs/BACKUP_E_RESTAURACAO.md.
        </p>

        {relatorio && (
          <div className={`aviso ${relatorio.contagens_conferem ? "sucesso" : "atencao"}`} role="status">
            <strong>Restauração verificada</strong>
            <ul style={{ margin: "6px 0", paddingLeft: 20 }}>
              <li>Pasta: <span className="mono">{relatorio.destino}</span></li>
              <li>Arquivos com hash conferido: {relatorio.arquivos_verificados}</li>
              <li>Integridade do banco: {relatorio.integridade}</li>
              <li>
                Conteúdo: {relatorio.contagens_restauradas.projetos} projeto(s), {relatorio.contagens_restauradas.notas} nota(s),{" "}
                {relatorio.contagens_restauradas.documentos} documento(s) — {relatorio.contagens_conferem ? "confere com o manifesto" : "DIFERE do manifesto"}
              </li>
            </ul>
            <button className="botao" onClick={ativar}>Usar esta pasta na próxima inicialização</button>
          </div>
        )}
      </section>

      <DesempenhoSemantica />

      <Manutencao />

      <section className="cartao secao">
        <h2>Sobre esta versão</h2>
        <dl className="propriedades">
          <dt>Versão</dt><dd>Episteme {estado?.versao}</dd>
          <dt>Revisão do esquema do banco</dt><dd className="mono">{estado?.revisao_esquema ?? "—"}</dd>
          <dt>Busca textual (SQLite FTS5)</dt><dd>{estado?.fts5_disponivel ? "disponível (em uso pela busca no texto)" : "indisponível neste sistema"}</dd>
          <dt>Inteligência artificial local</dt><dd>{estado?.ia.motivo}</dd>
        </dl>
        <h3 className="secao-compacta">Atualizar para uma nova versão</h3>
        <p className="subtitulo">
          O Episteme não se atualiza pela internet. Para instalar uma nova versão recebida como arquivo ZIP, feche o
          Episteme e execute <code>atualizar.cmd</code> na pasta do programa. O procedimento pede o ZIP, confere a
          identidade, a versão e a integridade (SHA-256) do pacote, faz um backup completo, instala a nova versão em
          pasta própria, migra os dados e verifica o funcionamento. Se algo falhar, os dados do backup são restaurados.
        </p>
      </section>
    </>
  );
}

interface Verificacao { verificados: number; completo: boolean; problemas: { documento_id: string; nome: string; problema: string }[] }

const PROBLEMAS: Record<string, string> = {
  ausente: "arquivo original ausente no disco",
  tamanho_divergente: "tamanho diferente do registrado",
  hash_divergente: "conteúdo diferente do registrado (SHA-256 não confere)",
};

function Manutencao() {
  const { avisarErro } = useEpisteme();
  const [r, setR] = useState<Verificacao | null>(null);
  const [rodando, setRodando] = useState(false);
  const verificar = async (completo: boolean) => {
    setRodando(true);
    try { setR(await api.get<Verificacao>(`/api/sistema/verificar-originais?completo=${completo}`)); } catch (e) { avisarErro(e); } finally { setRodando(false); }
  };
  return (
    <section className="cartao secao">
      <h2>Manutenção</h2>
      <p className="subtitulo">Confere se cada original registrado está presente na pasta de dados. A conferência completa recalcula o SHA-256 de todos os arquivos (mais lenta).</p>
      <div className="grupo-botoes">
        <button className="botao" disabled={rodando} onClick={() => void verificar(false)}>Verificar originais</button>
        <button className="botao" disabled={rodando} onClick={() => void verificar(true)}>Conferência completa (SHA-256)</button>
        {rodando && <span className="subtitulo">Verificando…</span>}
      </div>
      {r && (
        r.problemas.length === 0 ? (
          <div className="aviso sucesso secao-compacta" role="status">{r.verificados} original(is) verificado(s){r.completo ? " com SHA-256" : ""}: nenhum problema.</div>
        ) : (
          <div className="aviso erro secao-compacta" role="alert">
            {r.problemas.length} problema(s) em {r.verificados} original(is). Restaure um backup ou reimporte o arquivo.
            <ul className="lista-compacta">
              {r.problemas.map((x) => <li key={x.documento_id}><a href={`#/documentos/${x.documento_id}`}>{x.nome}</a>: {PROBLEMAS[x.problema] ?? x.problema}</li>)}
            </ul>
          </div>
        )
      )}
    </section>
  );
}
