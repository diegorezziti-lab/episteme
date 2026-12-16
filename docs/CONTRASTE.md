# Verificação de contraste (WCAG 2.x)

Gerado por `scripts/verificar_contraste.py` a partir de `frontend/src/estilos/tokens.css`.
Mínimos: 4,5:1 para texto normal (AA); 3:1 para elementos não-textuais.

## Tema claro

| Uso | Primeiro plano | Fundo | Razão | Mínimo | Resultado |
|---|---|---|---|---|---|
| texto principal | `#1b2a30` | `#f4f2ed` | 13.21:1 | 4.5:1 | aprovado |
| texto em cartões e painéis | `#1b2a30` | `#fbfaf7` | 14.16:1 | 4.5:1 | aprovado |
| texto secundário | `#4f5d6e` | `#f4f2ed` | 6.01:1 | 4.5:1 | aprovado |
| texto secundário em painéis | `#4f5d6e` | `#fbfaf7` | 6.44:1 | 4.5:1 | aprovado |
| cabeçalhos de tabela | `#4f5d6e` | `#ebe7de` | 5.45:1 | 4.5:1 | aprovado |
| botão primário | `#f4f2ed` | `#132a32` | 13.36:1 | 4.5:1 | aprovado |
| barra superior | `#f4f2ed` | `#132a32` | 13.36:1 | 4.5:1 | aprovado |
| rótulos da barra superior | `#c9d3d6` | `#132a32` | 9.80:1 | 4.5:1 | aprovado |
| texto em bronze (etiquetas) | `#6e5a2f` | `#fbfaf7` | 6.35:1 | 4.5:1 | aprovado |
| links | `#244650` | `#f4f2ed` | 9.08:1 | 4.5:1 | aprovado |
| mensagens de erro | `#9b2c2c` | `#f8e7e5` | 6.29:1 | 4.5:1 | aprovado |
| mensagens de sucesso | `#276749` | `#e3f1e8` | 5.77:1 | 4.5:1 | aprovado |
| mensagens de atenção | `#7a5a12` | `#f7efd9` | 5.55:1 | 4.5:1 | aprovado |
| botão de exclusão | `#9b2c2c` | `#fbfaf7` | 7.21:1 | 4.5:1 | aprovado |
| contorno de foco (não-texto) | `#244650` | `#f4f2ed` | 9.08:1 | 3.0:1 | aprovado |
| contorno de foco em painéis (não-texto) | `#244650` | `#fbfaf7` | 9.73:1 | 3.0:1 | aprovado |
| filete bronze sob a barra (não-texto) | `#bba47a` | `#132a32` | 6.20:1 | 3.0:1 | aprovado |

## Tema escuro

| Uso | Primeiro plano | Fundo | Razão | Mínimo | Resultado |
|---|---|---|---|---|---|
| texto principal | `#ece8df` | `#0d1c21` | 14.25:1 | 4.5:1 | aprovado |
| texto em cartões e painéis | `#ece8df` | `#132a32` | 12.22:1 | 4.5:1 | aprovado |
| texto secundário | `#a9b4c0` | `#0d1c21` | 8.28:1 | 4.5:1 | aprovado |
| texto secundário em painéis | `#a9b4c0` | `#132a32` | 7.10:1 | 4.5:1 | aprovado |
| cabeçalhos de tabela | `#a9b4c0` | `#1a3640` | 6.06:1 | 4.5:1 | aprovado |
| botão primário | `#132a32` | `#bba47a` | 6.20:1 | 4.5:1 | aprovado |
| barra superior | `#ece8df` | `#0a171b` | 14.92:1 | 4.5:1 | aprovado |
| rótulos da barra superior | `#a9b4c0` | `#0a171b` | 8.67:1 | 4.5:1 | aprovado |
| texto em bronze (etiquetas) | `#d4c29c` | `#132a32` | 8.54:1 | 4.5:1 | aprovado |
| links | `#8fb3bd` | `#0d1c21` | 7.76:1 | 4.5:1 | aprovado |
| mensagens de erro | `#f1a7a0` | `#3b1e1e` | 7.75:1 | 4.5:1 | aprovado |
| mensagens de sucesso | `#9fd8b5` | `#173328` | 8.41:1 | 4.5:1 | aprovado |
| mensagens de atenção | `#e8cf8f` | `#3a3018` | 8.51:1 | 4.5:1 | aprovado |
| botão de exclusão | `#f1a7a0` | `#132a32` | 7.67:1 | 4.5:1 | aprovado |
| contorno de foco (não-texto) | `#d4c29c` | `#0d1c21` | 9.95:1 | 3.0:1 | aprovado |
| contorno de foco em painéis (não-texto) | `#d4c29c` | `#132a32` | 8.54:1 | 3.0:1 | aprovado |
| filete bronze sob a barra (não-texto) | `#bba47a` | `#0a171b` | 7.56:1 | 3.0:1 | aprovado |

Nota: bronze `#BBA47A` sobre marfim `#F4F2ED` = 2.16:1, por isso não é usado como texto no tema claro.
