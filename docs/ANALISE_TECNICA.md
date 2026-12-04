# SERVIIA — Análise técnica (versão 0.1)

## 1. Arquitetura geral

```
 Navegador do operador (Chrome logado)          Servidor VPS Ubuntu (24h)
 ┌──────────────────────────────┐              ┌──────────────────────────────────────────┐
 │ Extensão SERVIIA (MV3)       │  HTTPS+chave │ API (Starlette/ASGI)  ── Painel web       │
 │  • abre grupos do Facebook   │ ───────────▶ │   │                                       │
 │  • rola, expande, extrai     │  /api/ext/*  │   ├─ Pipeline: limpeza → datas → IA →     │
 │  • prepara publicações       │ ◀─────────── │   │   deduplicação → grava / descarta     │
 └──────────────────────────────┘   tarefas    │   ├─ Motor (thread): agenda conectores     │
                                               │   │   em paralelo, isolados, com timeout   │
                                               │   ├─ Conectores: Reddit, buscador, RSS,    │
                                               │   │   Telegram público, HTML genérico,     │
                                               │   │   Graph API (opcional)…                │
                                               │   ├─ Automação Facebook (rotinas/fila)     │
                                               │   └─ PostgreSQL                            │
                                               └──────────────────────────────────────────┘
```

O motor roda no servidor e continua com o navegador fechado. A extensão é um módulo complementar: ela é o
"braço" que enxerga o que só aparece para uma conta logada, como os grupos do Facebook, e manda para o mesmo
pipeline.

## 2. Estrutura de pastas

```
serviia/
  app/
    main.py          aplicação web + ciclo de vida
    api.py           rotas do painel e da extensão
    db.py            banco (PostgreSQL / SQLite), esquema, configurações, log
    seed.py          categorias ES/PT/EN, localidades de Alicante, fontes, parâmetros
    auth.py          login do painel (PBKDF2 + sessão) e chaves de API da extensão
    engine.py        motor: agendamento, paralelismo, falhas, fases, retenção, descoberta de fontes
    pipeline.py      processamento de cada publicação + deduplicação + pontuação
    classifier.py    classificação por regras (ES/PT/EN) + IA opcional
    dates.py         datas relativas/absolutas no fuso da Espanha, atualidade
    textutil.py      normalização, URL canônica, telefones, similaridade
    automation.py    rotinas do Facebook (grupos, modelos, fila de ações)
    connectors/      um arquivo por família de conector (registro automático)
  web/               painel (HTML/CSS/JS, sem dependências externas)
  extension/         extensão Chrome Manifest V3
  tests/             testes automatizados (pytest)
  docs/              esta análise
  install.sh         instalação no VPS (PostgreSQL + systemd)
  Dockerfile, docker-compose.yml
```

## 3. Tecnologias

| Camada | Escolha | Motivo |
|---|---|---|
| Motor | Python 3.11+ | bibliotecas de scraping e IA |
| Backend | Starlette + Uvicorn (ASGI) | é a base do FastAPI. As rotas migram para FastAPI sem reescrever a lógica |
| Banco | PostgreSQL (produção), SQLite (testes) | o mesmo código roda nos dois |
| Painel | HTML + JS puro | não precisa de build nem de Node no servidor |
| Extensão | Chrome Manifest V3 | service worker + alarms + scripting |
| Agendamento | thread própria + ThreadPoolExecutor | sem Redis/Celery na fase de testes |
| IA | OpenAI, Anthropic ou compatível (opcional) | as regras funcionam sem custo |
| Deploy | systemd ou Docker Compose | Ubuntu |

## 4. Estratégia de pesquisa

1. **Grupos do Facebook pela extensão** (fonte principal em Alicante). Os grupos são cadastrados no painel. A cada
   ciclo, a extensão abre N grupos em ordem cronológica, rola a página, expande "Ver más" e extrai texto, autor,
   link, data e grupo. A primeira carga rola o dobro.
2. **Conectores de servidor** rodando 24h: Reddit, buscador (DuckDuckGo com `site:` de classificados), RSS,
   canais públicos do Telegram, e sites de classificados via HTML com seletores configuráveis.
3. **Captura manual**: o botão "Capturar esta página" na extensão funciona em qualquer site (Milanuncios,
   Wallapop, fóruns).
4. As consultas são geradas a partir das **categorias e localidades editáveis** no painel.

## 5. Fontes e viabilidade (estado real, editável no painel)

| Fonte | Método | Viabilidade | Custo |
|---|---|---|---|
| Grupos do Facebook | Extensão no navegador logado | **Alta**: é onde está a maior parte dos pedidos locais. Depende do Chrome aberto e o HTML do Facebook muda com frequência (o extrator usa vários seletores alternativos) | Grátis |
| Facebook Graph API | Token | Opcional, não bloqueia nada. A Meta restringe a leitura de grupos | Grátis com app aprovado |
| Instagram hashtags | Graph API Business | Opcional | Grátis |
| Reddit | JSON público | Funciona. Pouco volume local | Grátis |
| Buscador (DuckDuckGo) | HTML público | Funciona, mas com muito ruído e índice atrasado (testado) | Grátis |
| Milanuncios | HTML / extensão | Proteção anti-robô no servidor. Melhor via extensão | Grátis |
| Wallapop | Extensão | Quase só ofertas | Grátis |
| Tablón de Anuncios | HTML genérico | Seletores a validar | Grátis |
| Cronoshare, Habitissimo, Zaask, ProntoPro, Taskia | Conta de profissional + extensão | Os pedidos existem, mas o contato do cliente é pago | Créditos/assinatura |
| Telegram (canais públicos) | Página t.me/s | Funciona para canais públicos | Grátis |
| RSS | Feeds | Funciona onde houver feed | Grátis |
| Vibbo | — | Descontinuado (virou Milanuncios/Wallapop) | — |

Estados possíveis de cada conector: identificado, em análise, aguardando credenciais, em desenvolvimento,
funcionando, com falha, indisponível, descontinuado. Uma fonte só passa a **funcionando** depois de uma coleta
bem-sucedida e volta para **com falha** depois de N erros seguidos (N configurável).

O módulo de **descoberta de fontes** busca fóruns, classificados e comunidades e registra candidatos para análise.

## 6. Atualidade (diária)

- A data original de cada publicação é interpretada no fuso Europe/Madrid. Aceita datas relativas ("hace 2 h",
  "5 min", "ayer a las 18:30", "ontem", "2 days ago") e absolutas ("3 de diciembre", ISO, dd/mm/aaaa).
- Cada data tem um grau de certeza: **exata**, **aproximada** ou **desconhecida**. O sistema nunca inventa
  horário. Publicações sem data ficam separadas, com o filtro "Data desconhecida".
- **Fase 1 (carga inicial)**: aceita hoje, ontem e anteontem (configurável), mais nada. Cada fonte faz a sua até a primeira coleta bem-sucedida, inclusive as fontes novas.
- **Fase 2 (contínuo)**: aceita só o que é posterior à última consulta bem-sucedida daquela fonte, menos uma
  margem de sobreposição (90 min por padrão), e no máximo desde a meia-noite de hoje. Isso evita perder
  publicações entre duas consultas sem trazer coisa antiga como nova.
- "Pesquisa histórica" (dias > 0) libera um período maior só quando for autorizada.

## 7. Deduplicação

Faz parte do pipeline, antes de gravar:
1. ID da publicação na plataforma → registro já conhecido (atualiza se o texto mudou).
2. URL canônica (m.facebook, permalink, parâmetros de rastreio → um link só).
3. Texto normalizado idêntico (sem acentos, emojis e pontuação).
4. Similaridade (trigramas + palavras) dentro da mesma categoria, numa janela de dias.
5. Mesmo autor ou mesmo telefone com similaridade menor (republicação editada).
6. IA semântica opcional para os casos limítrofes.

Pessoas **diferentes** com pedidos parecidos continuam separadas. Quando há duplicata, o sistema mantém um
registro principal e acrescenta a nova fonte, o link e a data. O descarte fica registrado com o motivo
(auditoria), sem gerar cartão repetido.

## 8. Inteligência artificial

As **regras** estão sempre ativas: vocabulário ES/PT/EN (mais alguns termos em valenciano) por categoria, frases
implícitas ("dejar el piso listo para los huéspedes"), termos negativos, detecção de intenção (procura, pede
orçamento, oferece, empresa anuncia, conversa, publicidade, já contratou), urgência, idioma, localidade e
telefone.

A **IA** é opcional: com chave configurada, ela entra quando as regras ficam em dúvida (modo "auto") ou sempre
(modo "ia"). A IA só pode escolher entre as categorias e intenções que existem e não preenche dados que não
estejam no texto.

A **pontuação** (0–100) é transparente, com pesos editáveis: intenção, atualidade, localização, contato, detalhe
e categoria. O detalhe aparece em cada oportunidade.

## 9. Extensão Chrome

- **background.js** (service worker): alarme a cada X minutos. Busca a configuração no servidor, percorre os grupos
  em rodízio, envia os resultados para `/api/ext/ingest`, registra erros e prepara as ações de automação.
- **extractor.js**: extração de posts (separa post de comentário), expande "Ver más", rola com pausas aleatórias,
  e tem um extrator genérico para outros sites.
- **popup**: endereço do painel, chave, "Rodar ciclo agora", "Capturar esta página" e confirmações pendentes.
- A comunicação usa uma chave de API própria (guardada com hash no servidor e revogável no painel).
- Não contorna CAPTCHA nem bloqueios.

## 10. Automação do Facebook

Módulo separado do motor de pesquisa:
- **Grupos** classificados por relação (administro / sou membro / terceiros), categoria e região.
- **Modelos** de publicação e comentário, com variáveis `{grupo}` e `{regiao}` e variações `{Hola|Buenas}` para
  o texto não sair sempre igual.
- **Rotinas** com dias, horários e grupos, que podem ser ligadas e desligadas.
- **Fila de ações** com três modos de execução:
  - **extensão**: abre o grupo e deixa o texto pronto na caixa de publicação, e o operador confirma;
  - **Graph API**: publica sozinho onde houver token e permissão;
  - **manual**: texto pronto + link.
- Histórico de tudo que foi feito.

## 11. Banco de dados

Tabelas: users, sessions, api_keys, settings, categories, locations, sources, source_candidates, opportunities,
opportunity_sources (todas as fontes e links de cada oportunidade), opportunity_history, discards (com motivo),
search_runs, activity_log, fb_groups, automation_templates, automation_tasks, automation_actions e
extension_events. Os índices cobrem categoria, local, datas, hash do texto, telefone, status, URL canônica e
ID da plataforma.

## 12. Custos previstos (verificar preços atuais antes de contratar)

| Item | Custo |
|---|---|
| Código, painel, extensão, conectores atuais | 0 |
| VPS Ubuntu (ex.: Contabo, plano básico) | alguns euros por mês (confirmar no site) |
| PostgreSQL | 0 (no mesmo VPS) |
| IA (opcional) | cobrada por uso. Com o modo "auto" só os casos duvidosos vão para a IA; conferir a tabela do provedor |
| Plataformas de contratação (Cronoshare etc.) | contato pago (opcional) |
| Graph API da Meta | sem custo, mas exige app aprovado (opcional) |

Nenhum serviço é contratado pelo sistema.

## 13. Etapas

| Etapa | Situação nesta entrega |
|---|---|
| 1. Fundação: estrutura, banco, backend, autenticação, painel | **Feito e testado** (SQLite; PostgreSQL pronto, testar no VPS) |
| 2. Motor: conectores, coleta, classificação, datas, deduplicação, limpeza | **Feito e testado** com publicações simuladas. Conectores de internet a validar no VPS (a rede daqui era bloqueada) |
| 3. Extensão: coleta, comunicação, captura manual | **Feita**. Testada em página simulada do Facebook e carregada no Chrome. Falta testar em grupo real |
| 4. Automação: grupos, modelos, rotinas, fila, histórico | **Feita**. Geração de ações e entrega para a extensão testadas. Falta testar o preenchimento em grupo real |
| 5. Validação | 11 testes automatizados (datas, classificação ES/PT/EN, duplicidade, atualidade, carga inicial por fonte, falha isolada) + teste ponta a ponta da API e do painel |

Próximos passos: validar no VPS com grupos reais e ajustar seletores e vocabulário com dados reais. Depois vem a
fase futura (Telegram, assinaturas e pagamentos), que a arquitetura já comporta.
