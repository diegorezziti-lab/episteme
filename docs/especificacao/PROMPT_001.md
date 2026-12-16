# Prompt 001 — Avaliação técnica e plano do primeiro incremento

Leia os documentos de especificação anexados ao projeto Episteme e as instruções permanentes já cadastradas. Eles constituem a baseline conceitual aprovada. PRD descreve o horizonte completo; ROADMAP separa MVP e funcionalidades futuras. Não implemente o produto inteiro.

O objetivo é obter uma ferramenta científica simples, local e utilizável no hardware atual: Windows, Ryzen 7 5800H, 16 GB RAM, GTX 1650 4 GB, SSD com 350 GB livres. Word continua como editor. Nenhuma IA externa. Não exigir atualização de hardware. Não buscar sofisticação desnecessária.

Nesta primeira interação, NÃO escreva código de produção nem instale dependências. Apresente uma proposta técnica objetiva:
1. Sua compreensão do fluxo MVP e dos limites científicos/privacidade.
2. Arquitetura mínima recomendada, justificativas e alternativas somente quando relevantes; licenças e compatibilidade Windows.
3. Modelo de dados inicial, estratégia de arquivos, migrações e backup/restore.
4. Plano incremental A–D, especificando exatamente o primeiro incremento de fundação e o que fica fora dele. Evitar microserviços, orquestração complexa e placeholders enganosos.
5. Estratégia de IA local compacta e teste no hardware, sem assumir qualidade ou velocidade não medidas; biblioteca independente da IA.
6. Estratégia de verificação de citações e isolamento de corpus, com testes determinísticos e revisão humana.
7. Estratégia de testes e critérios de aceitação do primeiro incremento, instruções de instalação e execução propostas.
8. Riscos, dependências, ambiguidades e decisões que realmente exigem aprovação do Product Owner.

Se uma proposta anterior for excessiva, sugira simplificação sem eliminar requisitos aprovados do horizonte. Diferencie fatos testados de hipóteses de engenharia. Não invente informações, testes ou resultados. Ao final, aguarde aprovação do plano antes de implementar.
