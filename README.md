# SERVIIA

Plataforma que procura na internet pessoas que querem **contratar serviços** (limpeza, babá, cuidador de idosos,
jardinagem, reformas, mudanças…), entende o texto em espanhol, português e inglês, descarta o que é antigo,
repetido ou propaganda, e organiza tudo num painel.

- **Painel web**: robô (iniciar, pausar, reiniciar), oportunidades com filtros, fontes, descoberta de fontes,
  categorias, localidades, automação do Facebook, extensão, histórico e erros, descartes, configurações e usuários.
- **Motor no servidor**: roda 24h, independente do navegador.
- **Extensão Chrome**: lê os grupos do Facebook com a conta logada e manda para o painel.
- **Automação do Facebook**: grupos, modelos de texto, rotinas com horário e fila de publicações.

A análise técnica completa está em `docs/ANALISE_TECNICA.md`.

## Dois robôs no mesmo servidor

| Robô | Porta | Banco | O que faz |
|---|---|---|---|
| **SERVIA Serviços** | 8000 | PostgreSQL (`.env`) | pedidos de serviço (parado por enquanto) |
| **SERVIA Home** | 8001 | `data/home.db` (SQLite) | aluguéis de particulares em 22 cidades, com painel do cliente |

O mesmo código roda nos dois; a variável `APP_MODE=home` liga o SERVIA Home. O serviço `serviia-home` é criado
sozinho (`scripts/post_update.sh`) na primeira vez que o SERVIA Serviços sobe com esta versão, e o **Atualizar sistema**
de qualquer um dos painéis atualiza e reinicia os dois.

SERVIA Home:
- `http://IP:8001/` — painel do cliente (espanhol, com bandeiras PT/EN): cadastro, aguarda aprovação, vê os anúncios.
- `http://IP:8001/admin` — administrador: visão geral, **Clientes** (aprovar depois do pagamento), fontes, grupos,
  extensão, configurações. `http://IP:8001/admin/anuncios` — todos os anúncios encontrados.
- Rodadas às 9h, 15h e 20h (Espanha). A 1ª rodada busca a última semana; as seguintes param numa lista depois de
  10 anúncios já conhecidos seguidos.
- Só entram anúncios de **particulares** e **com telefone** (a extensão entra no anúncio e clica em "Ver teléfono"/"Llamar").
- Extensão própria: `web/serviia-home-extensao.zip` (ícone "SH" vermelho), gerada por `python scripts/build_extensions.py`.

## Instalar no VPS (Ubuntu / Contabo)

```bash
# envie a pasta para o servidor, por exemplo:
scp -r serviia root@IP-DO-SERVIDOR:/opt/
ssh root@IP-DO-SERVIDOR
cd /opt/serviia && bash install.sh
```

O script instala PostgreSQL e Python, cria o banco, gera o `.env` com uma senha de admin (mostrada na tela) e
liga o serviço `serviia`, que reinicia sozinho se cair.

Painel: `http://IP-DO-SERVIDOR:8000`, usuário `admin`.

Comandos úteis:
```bash
systemctl status serviia        # está rodando?
journalctl -u serviia -f        # ver o log ao vivo
systemctl restart serviia       # reiniciar
```

Alternativa com Docker: `cp .env.example .env` (ajuste), depois `docker compose up -d`.

## Testar no computador (sem PostgreSQL)

```bash
pip install -r requirements.txt
DATABASE_URL=sqlite:///data/serviia.db python -m app.main
# abrir http://localhost:8000  (admin / admin123)
python -m pytest -q tests
```

## Extensão Chrome

1. `chrome://extensions` → ligar **Modo do desenvolvedor** → **Carregar sem compactação** → pasta `extension`.
2. No painel: **Extensão Chrome › Nova chave** e copie a chave.
3. No ícone da extensão: endereço do painel + chave → **Salvar e testar**.
4. No painel: **Automação Facebook › Grupos**, cadastre os grupos (link de cada um).
5. **Iniciar** o robô no painel. A extensão percorre os grupos sozinha a cada ciclo (intervalo, rolagens e pausas
   ficam em Configurações).

O Chrome precisa ficar aberto e logado no Facebook para a coleta dos grupos. O resto do motor roda no servidor.

## Primeiros passos no painel

1. **Configurações**: confira intervalos, dias da carga inicial, limites de duplicidade e retenção.
2. **Fontes**: ative as que quiser (Reddit e buscador já vêm ativos; Telegram e RSS pedem que você informe canais
   ou feeds na configuração JSON da fonte).
3. **Categorias / Localidades**: acrescente termos e bairros sem mexer no código.
4. **Iniciar**. A primeira rodada é a **carga inicial** (hoje, ontem, anteontem). Depois o robô entra no modo
   **contínuo** e passa a trazer só as publicações novas.

## IA (opcional)

Sem chave, a classificação usa regras em ES/PT/EN, sem custo. Com chave no `.env`, a IA entra nos casos duvidosos:
```
AI_PROVIDER=openai          # ou anthropic
AI_API_KEY=...
AI_MODEL=gpt-4o-mini        # ou claude-haiku-5-5
```
