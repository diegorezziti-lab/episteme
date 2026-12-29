# Homologação da v0.4.3 no Windows (roteiro para o Product Owner)

Nada desta lista foi executado no Windows nem no Microsoft Office pela engenharia. Cada passo diz o resultado esperado; anote o que for diferente (com captura de tela quando possível). Use o Smart App Control **ativado**, como na homologação da v0.4.2.

## 1. Atualização e preservação

1. Antes de atualizar, anote na v0.4.2: número de documentos, páginas indexadas, trechos semânticos (Configurações → Desempenho e busca semântica), número de execuções de uma investigação e o total de páginas de duas delas.
2. Atualize por `scripts\atualizar.cmd` (ver `ATUALIZACAO_v0.4.3.md`).
3. Esperado: versão `0.4.3`, revisão `0008`; os mesmos números anotados no passo 1; nada reindexado; o modelo e o índice semântico continuam ativos; a fila de indexação, se havia, continua.
4. `scripts\testar.cmd` e `scripts\diagnosticar.cmd`: envie os dois relatórios.

## 2. Cenários de reprodução dos achados da homologação

### 2.1 Similaridade digitada (0,85)
1. Busca no conteúdo → modalidade **Híbrida** → abra "Opções de recuperação".
2. No campo "Similaridade mínima", digite devagar `0`, `.`, `8`, `5`.
   - Esperado: o campo mostra `0`, `0.`, `0.8`, `0.85` sem apagar nada; ao lado, "Valor incompleto… Nenhum limiar será aplicado até corrigir" com `0` e `0.`, e "Limiar aplicado: 0,85" no fim.
3. Apague tudo (Backspace): "Nenhum limiar aplicado". Digite `0,85` com vírgula: aplicado. Cole `0.9`: aplicado. Clique em "Remover limiar": vazio.
4. Com `0,85` no campo, clique em **Buscar** sem sair do campo: o resumo das opções informa o filtro aplicado.
5. Investigação → estratégia híbrida → digite `0,85` → **Salvar** → recarregue a página (F5): o campo continua `0,85`.

### 2.2 Execuções 53 × 67 (v2 × v3 da homologação)
Execuções da 0.4.2 continuam como foram gravadas. Para reproduzir com registro completo, faça duas execuções novas da estratégia híbrida da homologação ("Fatores de risco para o adoecimento mental dos policiais"):
- **v2**: ocultar referências e pré-textuais, similaridade `0,85`;
- **v3**: tipos desligados, similaridade `0,85`.

Esperado:
- No "Registro técnico da execução" de v2: "Páginas antes das opções" (ex.: 67), "Páginas depois das opções" (ex.: 53) e "Ocultadas, por motivo", com os números de pré-textuais, referências e abaixo da similaridade. A soma das ocultadas é igual a antes − depois.
- Os números podem diferir da 0.4.2 porque a heurística passou à versão 2, que **não** oculta páginas mistas. O registro mostra "Versão da heurística de tipo de página: 2".
- Em v3: "Ocultar tipos de página: desligado" e "Similaridade mínima…: 0,850".
- Comparador A = v2, B = v3:
  - em "Configuração da estratégia e do mecanismo", "Ocultar tipos de página" aparece com os valores de A e B, e "Páginas depois das opções" com 53 × 67 (ou os números novos);
  - nenhuma chave interna (`ocultar_tipos`, `similaridade_minima`, `ignorar_funcionais`);
  - as contagens "Só em B" são as páginas que as opções de v2 ocultaram.
- No resumo das opções de v2: "faça uma nova execução sem essas opções" (e não mais "desmarque as opções").

### 2.3 Conteúdo exportado
1. Investigação → **Exportar (DOCX)** e **Markdown**.
2. Esperado no Word:
   - em "Histórico de execuções", uma tabela-resumo (Nº, Data, Estratégia, Mecanismo, Opções, Resultados, Corpus);
   - depois, "Execução 1…", "Execução 2…", cada uma com as seções Identificação, Consulta, Escopo/corpus/cobertura, Mecanismo e parâmetros, Opções de recuperação, Diagnóstico registrado e Resultados, em tabelas de duas colunas;
   - a data com fuso (ex.: UTC-03:00);
   - em execuções feitas pela 0.4.2: "não registrado nesta execução" nos campos que ela não gravava, e "versão 0.4.2 só gravava opções ativas" quando não havia opção;
   - no fim, o aviso de que as contagens não certificam relevância.
3. Matriz → Exportar XLSX, aberto no **Excel**. Esperado na aba Rastreabilidade:
   - colunas "Papel da célula", "Fonte (n de N)" e "Estado de verificação";
   - "Camada de texto do PDF" em vez de `camada_texto`;
   - a célula Documento marcada "não exige fonte";
   - uma célula com texto iniciado por `=` aparece como texto, não como fórmula.

### 2.4 Controle negativo
1. Busca **Semântica** em toda a biblioteca (25 documentos): `Fotossíntese e desenvolvimento radicular de plantas tropicais`.
2. Esperado no resumo:
   - similaridade máxima/mediana/mínima, como antes (ex.: 0,869/0,838/0,834);
   - nova linha "Frequência na biblioteca" com o número de páginas de cada termo; "desenvolvimento" deve aparecer em muitas páginas e **não** como discriminativo.
3. Marque "exigir ao menos um termo **discriminativo**" e busque de novo. Esperado: as páginas trazidas só por "desenvolvimento" são ocultadas (o resumo dá a contagem). Anote quantas sobram.
4. Repita com a consulta positiva da homologação e anote quantas páginas a opção oculta. A opção é explícita e pode ocultar resultados relevantes (inclusive em outro idioma); a decisão de usá-la é do pesquisador.

### 2.5 Página mista de referências
Busque, com "Ocultar prováveis listas de referências", um termo que apareça nas páginas 17 e 18 de "Effects of Psychological Interventions…Meta-Analysis".

Esperado (não verificado sem o PDF):
- se a página 17 tem texto do artigo e o começo das referências, ela continua visível com a marca "provável página mista";
- se a página 18 é só a continuação da lista, ela é ocultada com o motivo "continuação da lista de referências da página 17".

Anote o que ocorrer.

## 3. Interface
- Prévia de trecho: "Mostrar trecho inteiro" só aparece em trechos cortados.
- Copiar trecho: "Copiado" só quando a cópia ocorreu.
- Busca híbrida sem agrupar: o seletor "Ordenar" está habilitado ("pela fusão (RRF)" / "por documento e página").
- Busca lexical `"saúde mental dos policiais"` com "Ignorar palavras funcionais": o resumo diz "Preservadas pela sintaxe da consulta: “dos” (dentro de frase entre aspas)".
- Booleana `"saúde mental" AND policiais NOT bombeiros`: nenhuma página com "bombeiros" no resultado.
- Zoom de 100% a 200%: sem rolagem horizontal na Busca, na Investigação (comparador incluído) e nas Configurações.

## 4. Usuário sem administrador e caminhos com acentos
- Os scripts não pedem elevação. Se possível, repita a atualização numa conta de usuário padrão e com o ZIP numa pasta com espaços e acentos (ex.: `C:\Users\<você>\Documentos\Pesquisa de Ação\`).
