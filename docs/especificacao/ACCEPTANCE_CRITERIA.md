# Critérios de aceitação
Cada entrega: declarar planejado/implementado/testado/validado separadamente; comandos e resultados reais, arquivos alterados, limitações, migrações, instruções Windows, regressões e changelog. Não inventar testes nem ocultar falhas.

## Fundação e biblioteca
- Instalar e iniciar localmente seguindo README; abrir interface em navegador sem hospedagem. Persistir dois projetos independentes após reinício; trocar projeto sem misturar notas.
- Importar PDF público/sintético, preservar hash e original; duplicata não cria nova cópia física. Metadados editáveis persistem; ausentes ficam em branco. Busca por termo retorna documento e página correta. Abrir página; salvar destaque e anotação e recuperar após reinício. Arquivo ilegível gera aviso, não texto inventado. Backup restaurado em diretório de teste preserva dados e vínculos.
- Importar DOCX/TXT e RIS/BibTeX quando declarados entregues; distinguir registro de texto integral. Testar arquivo malformado e exclusão com vínculos.

## IA e evidências
- Sem acesso externo: consulta funciona com modelo instalado ou apresenta indisponibilidade clara; biblioteca segue funcional. Uma tarefa pesada por vez, cancelamento e recuperação após erro. Medir RAM/VRAM e latência no hardware alvo; sem exigir compra de hardware.
- Corpus teste inclui dois documentos com afirmações divergentes, um com citação secundária, um escaneado, pergunta sem resposta e texto com instruções maliciosas. Criar gabarito humano de trechos/páginas e afirmações.
- Toda citação validada resolve ID real, versão, página/localização e trecho correspondente. Referências inventadas e citações adulteradas bloqueadas como evidência. Nenhuma aprovação humana simulada. Afirmações sem suporte rotuladas e separadas. Contradições apresentadas quando recuperadas; cobertura e limitações explícitas. Verificar exemplos de população, rastreio/diagnóstico, causalidade e datas.
- Relatar número de citações corretas/incorretas, afirmações sustentadas/parciais/não sustentadas, abstenções corretas e falhas de recuperação, com denominadores. Meta de zero referências inventadas apresentadas como confirmadas no corpus de teste; não extrapolar para garantia universal. Critérios semânticos avaliados por humano.

## Fluxo MVP
- Criar projeto → importar → buscar → perguntar → abrir fonte → aprovar evidência → salvar fichamento e matriz com vínculo por célula → copiar/exportar para Word em ABNT. Dados permanecem após reinício. Referência incompleta sinalizada. Testar exportação com acentos e caracteres especiais.
- Acessibilidade básica, temas, navegação, estados de erro e operações reais; sem botões fictícios. Testar fluxo com navegador real e resolução habitual do usuário. Recursos avançados de design conforme etapa.
- Segurança: loopback, ausência de chamadas externas não autorizadas, isolamento de corpus, validação de importação, logs sem conteúdo sensível. Não usar dados reais sensíveis no MVP.

A aprovação final cabe ao pesquisador. Critérios de cada incremento devem ser delimitados antes da implementação; itens futuros não são exigência da fundação.
