"""Dados iniciais: categorias (ES/PT/EN), localidades de Alicante, fontes e configurações padrão.
Tudo isso é editável depois pelo painel — aqui é só o ponto de partida."""
from . import config, db

DEFAULT_SETTINGS = {
    "engine_state": "parado",              # parado | rodando | pausado
    "phase": "carga_inicial",              # carga_inicial | continuo
    "initial_days": 3,                     # janela da carga inicial (hoje, ontem, anteontem)
    "default_interval_minutes": 15,
    "overlap_minutes": 90,                 # margem para não perder posts entre duas consultas
    "max_workers": 4,
    "source_timeout_seconds": 90,
    "failures_to_mark_failed": 3,
    "accept_unknown_dates": False,         # sem data confirmada não entra (máximo 3 dias)
    "historical_search_days": 0,           # >0 autoriza pesquisa histórica além da carga inicial
    "min_intent_confidence": 0.45,
    "accepted_intents": ["procura_profissional", "pedido_orcamento"],
    "keep_offers_as_discard": True,
    "dedup_similarity": 0.72,
    "dedup_similarity_same_author": 0.35,
    "dedup_window_days": 10,
    "dedup_use_ai": False,
    "store_phones": True,
    "retention_days": 180,
    "search_queries_per_run": 12,
    "search_engine_freshness": "d",        # d=dia, w=semana
    "languages": ["es", "pt", "en"],
    "score_weights": {"intencao": 30, "atualidade": 25, "localizacao": 20, "contato": 10,
                      "detalhe": 10, "categoria": 5},
    "ai_classification": "auto",           # auto (usa IA se houver chave) | regras | ia
    "extension_scroll_rounds": 6,               # visitas seguintes: só o que é novo
    "extension_initial_scroll_rounds": 25,
    "extension_deep_visits": 3,                 # nº de leituras completas (3 dias) por grupo antes de passar a ler só o dia
    "extension_max_rounds_deep": 300,            # limite de rolagens numa leitura de 3 dias
    "extension_max_rounds_today": 150,           # limite de rolagens na leitura do dia
    "extension_delay_seconds": [2.5, 5],
    "extension_groups_per_cycle": 100,
    "extension_pages_per_cycle": 100,
    "feedback_similarity": 0.6,
    "extension_cycle_minutes": 2,
    "ui_page_size": 30,
    "automation_enabled": False,
    # intenções aceitas por categoria (sobrepõe accepted_intents), se precisar
    "category_intents": {},
    "home_accept_unknown_dates": True,
    "home_days": 7,                      # Home: aluguéis da última semana
    "run_modules": ["servicos", "home"], # o que o robô percorre (o teste "só aluguéis" deixa só ["home"])   # portais de aluguel: lista ordenada por data, a extensão lê só o topo
}

# slug, nome, pai, palavras-chave (ES/PT/EN/VAL), frases implícitas, termos negativos
CATEGORIES = [
    ("limpeza", "Limpeza", None,
     ["limpieza", "limpiar", "limpiadora", "limpiador", "asistenta", "empleada de hogar", "interna",
      "externa", "por horas", "señora de la limpieza", "chica de la limpieza", "limpieza de hogar",
      "neteja", "netejadora", "limpeza", "faxina", "faxineira", "diarista", "empregada domestica",
      "diarista", "cleaning", "cleaner", "housekeeper", "maid", "house cleaning"],
     ["dejar el piso listo", "piso listo para", "preparar el apartamento", "recibir a los huespedes",
      "entre huespedes", "cambio de inquilinos", "deixar o apartamento pronto", "arrumar a casa",
      "get the apartment ready", "between guests", "airbnb turnover", "repasar la casa"],
     ["productos de limpieza", "maquina de limpieza", "vendo"]),
    ("limpeza-residencial", "Limpeza de casas e apartamentos", "limpeza",
     ["limpieza de piso", "limpieza de casa", "limpieza de chalet", "limpieza domestica",
      "limpeza de casa", "limpeza de apartamento", "house cleaning", "apartment cleaning"], [], []),
    ("limpeza-turistica", "Limpeza de apartamentos turísticos", "limpeza",
     ["apartamento turistico", "piso turistico", "airbnb", "booking", "alquiler vacacional",
      "vivienda turistica", "huespedes", "check out", "check-out", "alojamento local",
      "holiday rental", "vacation rental", "guests"], ["recibir a los huespedes", "entre huespedes"], []),
    ("limpeza-pos-obra", "Limpeza pós-obra / pós-reforma", "limpeza",
     ["limpieza fin de obra", "limpieza final de obra", "limpieza de obra", "despues de la reforma",
      "post obra", "limpeza pos obra", "limpeza pos-obra", "pos reforma", "after construction",
      "post construction"], [], []),
    ("limpeza-comercial", "Limpeza comercial, escritórios e condomínios", "limpeza",
     ["limpieza de oficina", "limpieza de oficinas", "limpieza de local", "limpieza de comunidad",
      "limpieza de escaleras", "zonas comunes", "limpieza de garaje", "limpieza de nave",
      "limpeza de escritorio", "limpeza de condominio", "office cleaning", "commercial cleaning"], [], []),
    ("limpeza-especial", "Limpeza profunda, vidros, cozinha", "limpeza",
     ["limpieza a fondo", "limpieza profunda", "limpiar cristales", "limpieza de cristales",
      "limpiar ventanas", "limpieza de cocina", "limpeza pesada", "limpeza profunda", "deep clean",
      "window cleaning"], [], []),
    ("criancas", "Cuidados com crianças", None,
     ["canguro", "niñera", "ninera", "nanny", "au pair", "cuidar niños", "cuidar a mi hijo",
      "cuidar a mis hijos", "cuidar bebe", "recoger del colegio", "recoger a los niños",
      "baba", "babá", "cuidadora de crianças", "cuidar do bebe", "buscar na escola",
      "babysitter", "babysitting", "childminder", "school pick up", "cuidar de los peques",
      "cuidar de mi bebe", "cuidar a mi bebe", "cuidar de mi hijo", "cuidar a mi hija", "cuidar de los niños",
      "cuidar do meu bebe", "cuidar de bebe", "cuidar do meu filho", "cuidar da minha filha", "cuidar de crianca",
      "cuidar das crianças", "ficar com meu filho", "look after my baby", "look after my child", "look after my kids"],
     ["quedarse con los niños", "ficar com as crianças", "look after my kids", "con mis hijos por la tarde"],
     ["juguetes", "carrito", "vendo"]),
    ("idosos", "Cuidados com idosos", None,
     ["cuidadora", "cuidador", "cuidar a mi madre", "cuidar a mi padre", "persona mayor", "personas mayores",
      "anciano", "anciana", "ayuda a domicilio", "interna", "acompañante", "acompañar al medico",
      "cuidador de idosos", "cuidadora de idosos", "cuidar da minha mae", "acompanhante de idosos",
      "caregiver", "elderly care", "carer", "home care", "dependiente", "cuidar a mi abuela", "cuidar a mi abuelo",
      "cuidar da minha avo", "cuidar do meu avo", "cuidar do meu pai", "look after my mother", "look after my father",
      "elderly mother", "elderly father", "senior care"],
     ["quedarse con mi madre", "ficar com a minha mae", "stay with my mother", "señora de confianza"],
     ["residencia vende", "silla de ruedas vendo"]),
    ("jardinagem", "Jardinagem e áreas externas", None,
     ["jardinero", "jardineria", "jardín", "jardin", "cortar cesped", "cortar el cesped", "podar", "poda",
      "desbrozar", "limpiar parcela", "limpieza de parcela", "piscina", "mantenimiento de piscina",
      "riego", "paisajismo", "jardineiro", "jardinagem", "cortar grama", "gardener", "gardening",
      "lawn", "pool maintenance", "pool cleaning", "jardiner"], [], ["vendo cortacesped"]),
    ("reformas", "Reformas, reparos e manutenção", None,
     ["reforma", "reformar", "albañil", "albanil", "pintor", "pintar", "electricista", "fontanero",
      "carpintero", "montador", "montar muebles", "manitas", "chapuzas", "reparar", "reparacion",
      "impermeabilizar", "goteras", "tejado", "persiana", "instalar", "instalador", "aire acondicionado",
      "pedreiro", "pintor", "eletricista", "encanador", "canalizador", "marceneiro", "montador de moveis",
      "handyman", "plumber", "electrician", "painter", "builder", "renovation", "repair"],
     ["se me ha roto", "no funciona el", "tengo una fuga", "need someone to fix"], ["vendo", "se vende"]),
    ("mudancas", "Mudanças e transporte", None,
     ["mudanza", "mudanzas", "porte", "portes", "transportar", "transporte de muebles", "furgoneta con conductor",
      "llevar un sofa", "trasladar", "mudança", "mudanças", "frete", "carreto", "transporte de moveis",
      "moving", "removal", "man with a van", "movers"],
     ["ayuda para subir", "bajar unos muebles"], ["vendo furgoneta"]),
    ("animais", "Cuidadores de animais", None,
     ["paseador de perros", "pasear a mi perro", "cuidar mi perro", "cuidar a mi gato", "pet sitter",
      "dog walker", "passeador de caes", "cuidar do meu cachorro"], [], ["vendo cachorro", "regalo gatitos"]),
    ("emprego", "Vagas de trabalho", None,
     ["operario", "operaria", "operario de fabrica", "peon", "mozo de almacen", "mozo", "almacen", "carretillero",
      "camarero", "camarera", "ayudante de cocina", "cocinero", "friegaplatos", "dependiente", "dependienta",
      "reponedor", "cajera", "repartidor", "conductor", "chofer", "recolector", "campo", "naves", "fabrica",
      "envasado", "manipulador de alimentos", "alimentaria", "limpieza industrial", "jornada completa",
      "media jornada", "incorporacion inmediata", "se busca personal", "se necesita personal", "oferta de empleo",
      "oferta de trabajo", "vacante", "contrato", "sueldo", "salario", "€/h", "euros la hora",
      "vaga", "vagas", "garcom", "ajudante", "operador", "waiter", "warehouse", "kitchen porter", "job offer"],
     ["se busca personal", "buscamos personal", "se necesitan trabajadores", "precisamos de funcionarios"],
     ["busco trabajo", "busco empleo"]),
    ("outros", "Outros serviços", None,
     ["cocinera", "cocinero particular", "planchar", "plancha", "costurera", "arreglos de ropa",
      "informatico", "tecnico informatico", "arreglar ordenador", "passadeira", "costureira",
      "cozinheira", "tecnico de informatica", "ironing", "seamstress", "computer repair", "cook"], [], []),
]

# nome, tipo, pai, aliases
LOCATIONS = [
    ("Alicante", "municipio", "Alicante (província)", ["alicante", "alacant", "alicante capital", "alc"]),
    ("San Vicente del Raspeig", "municipio", "Alicante (província)", ["san vicente", "sant vicent", "san vicente del raspeig", "sant vicent del raspeig"]),
    ("San Juan de Alicante", "municipio", "Alicante (província)", ["san juan", "sant joan", "sant joan d alacant", "san juan de alicante"]),
    ("Playa de San Juan", "bairro", "Alicante", ["playa san juan", "playa de san juan", "pau 5"]),
    ("El Campello", "municipio", "Alicante (província)", ["campello", "el campello"]),
    ("Mutxamel", "municipio", "Alicante (província)", ["mutxamel", "muchamiel"]),
    ("Elche", "municipio", "Alicante (província)", ["elche", "elx"]),
    ("Santa Pola", "municipio", "Alicante (província)", ["santa pola"]),
    ("Gran Alacant", "bairro", "Santa Pola", ["gran alacant", "gran alicante"]),
    ("Benidorm", "municipio", "Alicante (província)", ["benidorm"]),
    ("Villajoyosa", "municipio", "Alicante (província)", ["villajoyosa", "la vila joiosa", "la vila"]),
    ("Torrevieja", "municipio", "Alicante (província)", ["torrevieja"]),
    ("Orihuela", "municipio", "Alicante (província)", ["orihuela", "orihuela costa"]),
    ("Guardamar del Segura", "municipio", "Alicante (província)", ["guardamar"]),
    ("Elda", "municipio", "Alicante (província)", ["elda"]),
    ("Petrer", "municipio", "Alicante (província)", ["petrer", "petrel"]),
    ("Novelda", "municipio", "Alicante (província)", ["novelda"]),
    ("Aspe", "municipio", "Alicante (província)", ["aspe"]),
    ("Crevillent", "municipio", "Alicante (província)", ["crevillent", "crevillente"]),
    ("Alcoy", "municipio", "Alicante (província)", ["alcoy", "alcoi"]),
    ("Xàbia", "municipio", "Alicante (província)", ["javea", "xabia"]),
    ("Dénia", "municipio", "Alicante (província)", ["denia"]),
    ("Calp", "municipio", "Alicante (província)", ["calpe", "calp"]),
    ("Altea", "municipio", "Alicante (província)", ["altea"]),
    ("L'Alfàs del Pi", "municipio", "Alicante (província)", ["alfaz del pi", "l alfas del pi", "alfas"]),
    ("Sant Joan / Busot / Xixona", "regiao", "Alicante (província)", ["busot", "xixona", "jijona"]),
    ("Centro", "bairro", "Alicante", ["centro de alicante", "centro alicante"]),
    ("Benalúa", "bairro", "Alicante", ["benalua"]),
    ("Carolinas", "bairro", "Alicante", ["carolinas", "carolinas altas", "carolinas bajas"]),
    ("San Blas", "bairro", "Alicante", ["san blas"]),
    ("Florida", "bairro", "Alicante", ["florida alicante", "la florida"]),
    ("Babel", "bairro", "Alicante", ["babel"]),
    ("Altozano", "bairro", "Alicante", ["altozano"]),
    ("Garbinet", "bairro", "Alicante", ["garbinet"]),
    ("Vistahermosa", "bairro", "Alicante", ["vistahermosa"]),
    ("Albufereta", "bairro", "Alicante", ["albufereta"]),
    ("Cabo de las Huertas", "bairro", "Alicante", ["cabo de las huertas", "cabo huertas"]),
    ("Ensanche Diputación", "bairro", "Alicante", ["ensanche diputacion", "diputacion"]),
    ("Juan XXIII", "bairro", "Alicante", ["juan xxiii"]),
    ("Virgen del Remedio", "bairro", "Alicante", ["virgen del remedio"]),
    ("Rabasa", "bairro", "Alicante", ["rabasa"]),
    ("San Gabriel", "bairro", "Alicante", ["san gabriel"]),
    ("Pla del Bon Repós", "bairro", "Alicante", ["pla del bon repos", "el pla"]),
    ("Tómbola", "bairro", "Alicante", ["tombola"]),
    # região num raio de ~30-40 km de Alicante
    ("Agost", "municipio", "Alicante (província)", ["agost"]),
    ("Monforte del Cid", "municipio", "Alicante (província)", ["monforte del cid", "monforte"]),
    ("Busot", "municipio", "Alicante (província)", ["busot"]),
    ("Aigües", "municipio", "Alicante (província)", ["aigues"]),
    ("Xixona", "municipio", "Alicante (província)", ["xixona", "jijona"]),
    ("Tibi", "municipio", "Alicante (província)", ["tibi"]),
    ("Ibi", "municipio", "Alicante (província)", ["ibi"]),
    ("Castalla", "municipio", "Alicante (província)", ["castalla"]),
    ("Onil", "municipio", "Alicante (província)", ["onil"]),
    ("Monòver", "municipio", "Alicante (província)", ["monovar", "monover"]),
    ("Sax", "municipio", "Alicante (província)", ["sax"]),
    ("La Romana", "municipio", "Alicante (província)", ["la romana"]),
    ("Hondón de las Nieves", "municipio", "Alicante (província)", ["hondon de las nieves", "el fondo de les neus"]),
    ("Hondón de los Frailes", "municipio", "Alicante (província)", ["hondon de los frailes"]),
    ("Relleu", "municipio", "Alicante (província)", ["relleu"]),
    ("Orxeta", "municipio", "Alicante (província)", ["orxeta"]),
    ("Sella", "municipio", "Alicante (província)", ["sella"]),
    ("Finestrat", "municipio", "Alicante (província)", ["finestrat"]),
    ("La Nucía", "municipio", "Alicante (província)", ["la nucia"]),
    ("Polop", "municipio", "Alicante (província)", ["polop"]),
    ("Torrellano", "bairro", "Elche", ["torrellano"]),
    ("El Altet", "bairro", "Elche", ["el altet", "altet"]),
    ("Arenales del Sol", "bairro", "Elche", ["arenales del sol", "arenales"]),
    ("La Marina (Elche)", "bairro", "Elche", ["la marina elche", "la marina"]),
    ("Los Balcones", "bairro", "Torrevieja", ["los balcones"]),
    ("Rojales", "municipio", "Alicante (província)", ["rojales", "ciudad quesada", "quesada"]),
    ("Benijófar", "municipio", "Alicante (província)", ["benijofar"]),
    ("Formentera del Segura", "municipio", "Alicante (província)", ["formentera del segura"]),
    ("San Fulgencio", "municipio", "Alicante (província)", ["san fulgencio", "la marina urbanizacion"]),
    ("Daya Nueva", "municipio", "Alicante (província)", ["daya nueva"]),
    ("Daya Vieja", "municipio", "Alicante (província)", ["daya vieja"]),
    ("Dolores", "municipio", "Alicante (província)", ["dolores"]),
    ("Catral", "municipio", "Alicante (província)", ["catral"]),
    ("Almoradí", "municipio", "Alicante (província)", ["almoradi"]),
    ("Callosa de Segura", "municipio", "Alicante (província)", ["callosa de segura", "callosa"]),
    ("Albatera", "municipio", "Alicante (província)", ["albatera"]),
    ("Cox", "municipio", "Alicante (província)", ["cox"]),
    ("Granja de Rocamora", "municipio", "Alicante (província)", ["granja de rocamora"]),
    ("San Isidro", "municipio", "Alicante (província)", ["san isidro"]),
    ("Rafal", "municipio", "Alicante (província)", ["rafal"]),
    ("Redován", "municipio", "Alicante (província)", ["redovan"]),
    ("Isla de Tabarca", "bairro", "Alicante", ["tabarca", "isla de tabarca"]),
    ("Bacarot", "bairro", "Alicante", ["bacarot"]),
    ("El Moralet", "bairro", "Alicante", ["el moralet", "moralet"]),
    ("La Alcoraya", "bairro", "Alicante", ["alcoraya"]),
    ("Villafranqueza", "bairro", "Alicante", ["villafranqueza"]),
    ("El Palamó", "bairro", "Alicante", ["palamo"]),
    ("Alicante (província)", "provincia", "Comunidad Valenciana", ["provincia de alicante", "costa blanca"]),
]

# nome, conector, url, config, ativo, status, ficha da fonte
SOURCES = [
    ("Facebook — grupos (extensão Chrome)", "extension", "https://www.facebook.com/groups/",
     {"platform": "facebook"}, 1, "funcionando",
     dict(content_type="Posts de grupos e páginas", categories="todas", access="Via extensão no navegador logado",
          method="Extensão Chrome lê os grupos abertos e envia ao backend", auth_required="Conta do Facebook logada no Chrome",
          api_required="Não", est_cost="Grátis", restrictions="Depende do Chrome aberto; Facebook muda o HTML com frequência",
          features="Texto, autor, link do post, data relativa, grupo")),
    ("Facebook — Graph API (opcional)", "facebook_graph", "https://graph.facebook.com",
     {"group_ids": [], "page_ids": []}, 0, "aguardando_credenciais",
     dict(content_type="Feed de grupos/páginas", categories="todas", access="Token da Meta", method="Graph API",
          auth_required="Sim (token)", api_required="Sim", est_cost="Grátis (com app aprovado)",
          restrictions="Acesso a grupos depende de permissões da Meta", features="Texto, autor, data exata, link")),
    ("Instagram — hashtags (opcional)", "instagram_graph", "https://graph.facebook.com",
     {"hashtags": ["limpiezaalicante", "alicante"], "ig_user_id": ""}, 0, "aguardando_credenciais",
     dict(content_type="Posts públicos por hashtag", categories="todas", access="Token Meta + conta Business",
          method="Graph API (ig_hashtag_search)", auth_required="Sim", api_required="Sim", est_cost="Grátis",
          restrictions="30 hashtags por semana por conta", features="Legenda, link, data")),
    ("Reddit — r/Alicante e similares", "reddit", "https://www.reddit.com",
     {"subreddits": ["Alicante", "askspain", "GoingToSpain", "SpainExpats", "Spain", "valencia"]}, 1, "em_analise",
     dict(content_type="Posts de comunidade", categories="todas", access="JSON público", method="Endpoints .json",
          auth_required="Não", api_required="Não (API oficial opcional)", est_cost="Grátis",
          restrictions="Limite de requisições; volume baixo de pedidos locais", features="Texto, autor, data exata")),
    ("Telegram — canais públicos", "telegram_public", "https://t.me/s/",
     {"channels": []}, 0, "identificado",
     dict(content_type="Mensagens de canais públicos", categories="todas", access="Prévia pública t.me/s",
          method="Leitura da página pública", auth_required="Não", api_required="Não", est_cost="Grátis",
          restrictions="Só canais públicos (não grupos)", features="Texto, data exata, link")),
    ("Buscador (DuckDuckGo)", "search_ddg", "https://html.duckduckgo.com/html/",
     {"sites": ["", "site:milanuncios.com", "site:tablondeanuncios.com", "site:wallapop.com",
                "site:habitissimo.es", "site:cronoshare.com", "site:forocoches.com", "site:reddit.com"]},
     1, "em_analise",
     dict(content_type="Resultados de busca", categories="todas", access="HTML público do buscador",
          method="Consultas por categoria x localidade", auth_required="Não", api_required="Não",
          est_cost="Grátis", restrictions="Índice atrasa; muito ruído; data quase sempre desconhecida",
          features="Título, trecho, link")),
    ("Milanuncios — demandas", "html_generic", "https://www.milanuncios.com",
     {"urls": ["https://www.milanuncios.com/servicios-de-limpieza-en-alicante/?demanda=s"],
      "item": "article", "title": "h2", "text": "p", "link": "a", "date": "time"}, 0, "em_analise",
     dict(content_type="Classificados (demanda)", categories="limpeza, reformas, cuidados", access="Página pública",
          method="Leitura de HTML / extensão", auth_required="Não", api_required="Não", est_cost="Grátis",
          restrictions="Proteção anti-robô forte no servidor; melhor via extensão", features="Título, texto, data, zona")),
    ("Milanuncios / Wallapop — buscas (extensão)", "extension", "https://www.milanuncios.com",
     {"platform": "classificados", "urls": [
        "https://www.milanuncios.com/anuncios-en-alicante/?s=limpieza&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=ni%C3%B1era&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=canguro&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=cuidadora&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=interna&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=fontanero&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=electricista&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=pintor&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=alba%C3%B1il&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=reformas&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=manitas&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=jardinero&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=piscina&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=mudanza&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=portes&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=montador&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=planchadora&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=camarero&orden=date&fromSearch=1",
        "https://www.milanuncios.com/anuncios-en-alicante/?s=operario&orden=date&fromSearch=1",
        "https://es.wallapop.com/app/search?keywords=limpieza&latitude=38.3452&longitude=-0.4810&distance=40000&order_by=newest",
        "https://es.wallapop.com/app/search?keywords=canguro&latitude=38.3452&longitude=-0.4810&distance=40000&order_by=newest",
        "https://es.wallapop.com/app/search?keywords=mudanza&latitude=38.3452&longitude=-0.4810&distance=40000&order_by=newest"]},
     1, "em_analise",
     dict(content_type="Classificados (buscas salvas)", categories="limpeza, cuidados, reformas, mudanças", access="Navegador",
          method="Extensão abre as buscas e lê os anúncios", auth_required="Não", api_required="Não", est_cost="Grátis",
          restrictions="Edite as URLs de busca na configuração desta fonte", features="Título, texto, link, data")),
    ("Wallapop — serviços", "extension", "https://es.wallapop.com",
     {"platform": "wallapop"}, 0, "em_analise",
     dict(content_type="Anúncios", categories="todas", access="App/Web", method="Extensão", auth_required="Não",
          api_required="API não pública", est_cost="Grátis", restrictions="Quase só ofertas, poucos pedidos",
          features="Título, descrição, zona")),
    ("Tablón de Anuncios", "html_generic", "https://www.tablondeanuncios.com",
     {"urls": [], "item": ".item", "title": "a", "text": ".descripcion", "link": "a", "date": ".fecha"}, 0, "identificado",
     dict(content_type="Classificados", categories="todas", access="Página pública", method="HTML",
          auth_required="Não", api_required="Não", est_cost="Grátis", restrictions="Seletores a validar",
          features="Título, texto, data")),
    ("Cronoshare", "html_generic", "https://www.cronoshare.com", {"urls": []}, 0, "identificado",
     dict(content_type="Pedidos de orçamento", categories="todas", access="Pedidos visíveis para profissionais cadastrados",
          method="Extensão (conta de profissional)", auth_required="Sim", api_required="Não", est_cost="Pago por contato",
          restrictions="Contato do cliente é pago", features="Serviço, zona, data")),
    ("Habitissimo", "html_generic", "https://www.habitissimo.es", {"urls": []}, 0, "identificado",
     dict(content_type="Pedidos de reforma", categories="reformas, limpeza", access="Conta de profissional",
          method="Extensão", auth_required="Sim", api_required="Não", est_cost="Assinatura",
          restrictions="Pedidos vendidos a profissionais", features="Serviço, zona, orçamento")),
    ("Zaask / ProntoPro / Taskia", "html_generic", "https://www.zaask.es", {"urls": []}, 0, "identificado",
     dict(content_type="Pedidos de serviço", categories="todas", access="Conta de profissional",
          method="Extensão", auth_required="Sim", api_required="Não", est_cost="Créditos pagos",
          restrictions="Contato pago", features="Serviço, zona")),
    ("Feeds RSS", "rss", "", {"feeds": []}, 0, "identificado",
     dict(content_type="Feeds", categories="todas", access="Público", method="RSS/Atom", auth_required="Não",
          api_required="Não", est_cost="Grátis", restrictions="Depende de existir feed", features="Título, texto, data exata")),
]


HOME_GROUPS = [('habitacionesenalicante', 'Alquiler habitaciones en Alicante', 'Alicante'), ('526221087822123', 'Alquiler pisos y habitaciones Alicante', 'Alicante'), ('151857665492', 'Alquileres en Alicante', 'Alicante'), ('1606997213422616', 'Alquiler habitaciones Alicante para estudiantes', 'Alicante'), ('1475066603164660', 'Alquiler de pisos, habitaciones, estudios Alicante', 'Alicante'), ('2511841125877775', 'Alquiler de habitaciones Alicante', 'Alicante'), ('347504991424419', 'Pisos Alicante 2026', 'Alicante'), ('1796800464477064', 'Alquiler de habitaciones en Alicante - Rooms for rent', 'Alicante'), ('1555240085215378', 'Anuncios Alicante', 'Alicante'), ('2707148146256033', 'Venta & alquiler de inmuebles Alicante', 'Alicante'), ('PisosyCasasAlicante', 'Pisos y casas en venta y alquiler Alicante', 'Alicante'), ('403704786635648', 'Vendo, alquilo o busco piso en Alicante', 'Alicante'), ('CasasPisosInmueblesVentaAlquilerAlicante', 'Casas, pisos e inmuebles alquiler Alicante', 'Alicante'), ('3340499052761077', 'Piso alquiler Alicante', 'Alicante'), ('3399711440146649', 'Alquiler habitaciones Benidorm, Elche, Alicante', 'Elche'), ('1101274891385477', 'Habitaciones en Alicante, Elche y alrededores', 'Elche'), ('960619725318945', 'Alquileres en Elche de casas y pisos', 'Elche'), ('959290719520746', 'Se alquilan viviendas y habitaciones en Elche', 'Elche'), ('8928668187176142', 'Alquilamos habitación Elche', 'Elche'), ('alquilerelche', 'Elche - Alquiler de pisos y habitaciones', 'Elche'), ('946880528696917', 'Venta y alquiler de pisos en Elche', 'Elche'), ('127414347865723', 'Elche alquiler habitaciones', 'Elche'), ('oportunidadeselche', 'Oportunidades viviendas Elche (venta y alquiler)', 'Elche'), ('108272998913886', 'Alquileres y venta en Torrevieja y alrededores', 'Torrevieja'), ('3717638971618521', 'Alquileres Torrevieja', 'Torrevieja'), ('1105616896143526', 'Alquileres Torrevieja particulares', 'Torrevieja'), ('5516466051782346', 'Alquiler en Torrevieja y Orihuela Costa', 'Torrevieja'), ('2017512801875188', 'Torrevieja - Orihuela Costa alquiler larga temporada', 'Torrevieja'), ('1049453796189150', 'Alquiler y venta de propiedades en Torrevieja', 'Torrevieja')]

HOME_PORTAL_URLS = [
    "https://www.idealista.com/alquiler-habitacion/alicante-alacant-alicante/?ordenado-por=fecha-publicacion-desc",
    "https://www.idealista.com/alquiler-viviendas/alicante-alacant-alicante/?ordenado-por=fecha-publicacion-desc",
    "https://www.idealista.com/alquiler-habitacion/elche-elx-alicante/?ordenado-por=fecha-publicacion-desc",
    "https://www.idealista.com/alquiler-viviendas/elche-elx-alicante/?ordenado-por=fecha-publicacion-desc",
    "https://www.idealista.com/alquiler-habitacion/torrevieja-alicante/?ordenado-por=fecha-publicacion-desc",
    "https://www.idealista.com/alquiler-viviendas/torrevieja-alicante/?ordenado-por=fecha-publicacion-desc",
    "https://www.idealista.com/alquiler-habitacion/el-campello-alicante/?ordenado-por=fecha-publicacion-desc",
    "https://www.idealista.com/alquiler-viviendas/el-campello-alicante/?ordenado-por=fecha-publicacion-desc",
    "https://www.fotocasa.es/es/alquiler/habitaciones/alicante-alacant/todas-las-zonas/l?sortType=publicationDate",
    "https://www.fotocasa.es/es/alquiler/viviendas/alicante-alacant/todas-las-zonas/l?sortType=publicationDate",
    "https://www.fotocasa.es/es/alquiler/habitaciones/elche-elx/todas-las-zonas/l?sortType=publicationDate",
    "https://www.fotocasa.es/es/alquiler/viviendas/elche-elx/todas-las-zonas/l?sortType=publicationDate",
    "https://www.fotocasa.es/es/alquiler/habitaciones/torrevieja/todas-las-zonas/l?sortType=publicationDate",
    "https://www.fotocasa.es/es/alquiler/viviendas/torrevieja/todas-las-zonas/l?sortType=publicationDate",
    "https://es.wallapop.com/inmobiliaria/alquilar-habitacion/alicante",
    "https://es.wallapop.com/inmobiliaria/alquilar-piso/alicante",
    "https://es.wallapop.com/inmobiliaria/alquilar-casa/alicante",
    "https://www.milanuncios.com/alquiler-de-habitaciones-en-alicante/?orden=date",
    "https://www.milanuncios.com/alquiler-de-pisos-en-alicante/?orden=date",
    "https://www.milanuncios.com/alquiler-de-casas-en-alicante/?orden=date",
    "https://www.habitaclia.com/alquiler-alicante.htm?ordenar=mas_recientes",
    "https://www.habitaclia.com/alquiler-elche_elx.htm?ordenar=mas_recientes",
    "https://www.habitaclia.com/alquiler-torrevieja.htm?ordenar=mas_recientes",
    "https://www.pisos.com/alquiler/pisos-alicante_alacant/fechareciente/",
    "https://www.pisos.com/alquiler/casas-alicante_alacant/fechareciente/",
    "https://www.enalquiler.com/alquiler-pisos-alicante.html",
    "https://www.spotahome.com/es/s/alicante",
    "https://rentyournest.com/es/ciudades/alicante-alacant/",
]
# URLs antigas que foram trocadas (ex.: Spotahome só quartos) — saem da lista no servidor
HOME_PORTAL_URLS_OLD = ["https://www.spotahome.com/es/s/alicante/for-rent:rooms",
                        "https://www.idealista.com/alquiler-habitacion/sant-vicent-del-raspeig-san-vicente-del-raspeig-alicante/?ordenado-por=fecha-publicacion-desc",  # não existe no Idealista
                        "https://www.idealista.com/alquiler-viviendas/sant-vicent-del-raspeig-san-vicente-del-raspeig-alicante/?ordenado-por=fecha-publicacion-desc",  # não existe no Idealista
                        "https://www.idealista.com/alquiler-habitacion/sant-joan-d-alacant-alicante/?ordenado-por=fecha-publicacion-desc",  # não existe no Idealista
                        "https://www.idealista.com/alquiler-viviendas/sant-joan-d-alacant-alicante/?ordenado-por=fecha-publicacion-desc",  # não existe no Idealista
                        ]

HOME_SOURCES = [
    ("Home — portais de aluguel (extensão)", {"platform": "portais-home", "urls": HOME_PORTAL_URLS},
     1, "em_analise", "Idealista, Fotocasa, Wallapop, Milanuncios, Habitaclia, pisos.com, enalquiler, Spotahome, RentYourNest. "
     "Todos os tipos: quarto, estúdio, piso (1 a 4+ quartos) e casa. Listas pelas mais recentes. Edite/acrescente URLs aqui."),
    ("WhatsApp — grupos (Home)", {"platform": "whatsapp", "groups": []}, 0, "identificado",
     "DESATIVADO. Para ligar: abra o WhatsApp Web (web.whatsapp.com) logado no número dedicado, escreva em 'groups' "
     "o nome exato de cada grupo (ex.: [\"Alquiler Alicante\", \"Pisos Elche\"]) e ative esta fonte."),
]

FB_GROUPS = [('1801833164332530', 'Trabajo Alicante', 'Alicante'), ('403813377970090', 'Trabajos en Alicante', 'Alicante'), ('1800609933775401', 'Sin trabajo en Alicante (y sin documentos)', 'Alicante'), ('483413056485168', 'Busco trabajo en Alicante', 'Alicante'), ('956340825991088', 'Empleo Alicante', 'Alicante'), ('849302235176881', 'Ofertas De Trabajo Para Alicante', 'Alicante'), ('430898902535631', 'Búsqueda de empleo Alicante capital', 'Alicante'), ('26482789768033538', 'Ofertas y Demandas de Empleo en Alicante', 'Alicante'), ('7371162849615095', 'Ofertas de empleo Alicante', 'Alicante'), ('180436728121862', 'Ofertas de trabajo 24Hs Alicante y Elche', 'Alicante/Elche'), ('2022184765263806', 'Trabajo en Torrevieja', 'Torrevieja'), ('1762085770768243', 'Bolsa Empleo Vega Baja', 'Vega Baja'), ('275992686135911', 'Ofertas de Trabajo Benidorm y Provincia', 'Benidorm'), ('2067302643498586', 'Busca trabajo/trabajador Benidorm, Altea, Calpe', 'Benidorm'), ('1062367637210370', 'Empleo en Ibi y cercanías', 'Ibi'), ('139175639886030', 'Empleo Santa Pola y Gran Alacant', 'Santa Pola'), ('190429971163189', 'Oferta y demanda de empleo Gran Alacant y Santa Pola', 'Santa Pola'), ('1048856912621211', 'Elche Oferta y Demanda', 'Elche'), ('2822319858096398', 'Apoyo entre latinos en Alicante', 'Alicante'), ('1312927320012886', 'Latinos en Alicante y provincia', 'Alicante'), ('argentinosalicante', 'Argentinos en Alicante', 'Alicante'), ('934935086944651', 'Amigos de Alicante', 'Alicante'), ('185092038347338', 'Brasileiros em Alicante', 'Alicante'), ('1515445760272474', 'Brasileiros em Alicante, Elche e Região', 'Alicante/Elche'), ('398908930827210', 'Brasileiros em Elche e região', 'Elche'), ('349928329196038', 'Brasileiros em Torrevieja', 'Torrevieja'), ('alicantemilanuncios', 'Alicante MilAnuncios', 'Alicante'), ('1152257574806642', 'Compra, Venta, Cambio, Regalo (Alicante)', 'Alicante'), ('368684870145529', 'Compro, Vendo, Cambio, Dono en Alicante', 'Alicante'), ('1411186912525892', 'Compra/Venta Foia de Castalla y Alicante', 'Castalla'), ('816658810377716', 'Wallapop Alicante', 'Alicante'), ('345352484072033', 'Compra y vende en Elche y alrededores', 'Elche'), ('833414913399623', 'Santa Pola, Gran Alacant, Arenales, El Altet', 'Santa Pola'), ('2289576501369357', 'Gran Alacant. Santa Pola', 'Santa Pola'), ('237140594443793', 'Elche, Santa Pola, Aspe, Monforte, Novelda y Elda', 'Elche')]


# ---------------------------------------------------------------- SERVIA Home (robô separado, porta 8001)
HOME_SETTINGS = dict(DEFAULT_SETTINGS, **{
    "run_modules": ["home"],
    "home_days": 7,                          # 1ª rodada: última semana; depois só o que é novo
    "home_check_time": "07:00",       # checagem diária dos anúncios (ainda no ar?)
    "home_check_enabled": False,      # desligada até o administrador ativar
    "home_schedule": ["10:00", "18:00"],   # horário da Espanha; uma rodada completa em cada horário
    "home_known_stop": 10,                   # numa lista, depois de 10 anúncios já conhecidos seguidos, para de descer
    "home_max_details": 40,                  # máximo de anúncios abertos (clique no telefone) por página, por rodada
    "home_page_scroll_rounds": 10,
    "home_require_phone": True,              # sem telefone não entra
    "home_only_private": True,               # imobiliária não entra
    "extension_delay_seconds": [3, 6],
    "extension_pages_per_cycle": 1000,       # a rodada lê todas as páginas
    "extension_groups_per_cycle": 1000,
    "extension_deep_visits": 1,
    "home_accept_unknown_dates": True,
    "client_default_months": 2,
    "home_third_party": True,                # sem telefone: vai para "Anuncios de terceros" (com o link do anúncio)
    "home_rented_threshold": 5,
    # preços do painel do cliente (editáveis em Configurações). O desconto é calculado sobre o preço de 1 mês.
    # actualizaciones = só o texto mostrado no cartão do plano (o robô busca 3 vezes por dia para todos)
    "home_plans": [{"meses": 1, "precio": 20, "actualizaciones": 1}, {"meses": 2, "precio": 25, "actualizaciones": 3},
                   {"meses": 3, "precio": 27, "destacado": True, "actualizaciones": 3}],
    "home_promo_label": "Promoción de diciembre",
    "home_payments": ["Bizum", "Wise", "Revolut"],
    # depoimentos na página inicial (dá para desligar em Configurações)
    "home_show_testimonials": True,
    "home_testimonials": [{"nombre": "Camila Rodrigues", "pais": {"es": "Brasil", "pt": "Brasil", "en": "Brazil"}, "codigo": "br", "texto": {"es": "Encontré un piso directamente con el propietario y me ahorré las comisiones de la inmobiliaria. ¡La experiencia fue mucho más sencilla de lo que esperaba!", "pt": "Encontrei um apartamento direto com o proprietário e economizei as comissões da imobiliária. A experiência foi muito mais simples do que eu esperava!", "en": "I found a flat directly with the owner and saved the agency fees. The experience was much simpler than I expected!"}}, {"nombre": "Rafael Martins", "pais": {"es": "Brasil", "pt": "Brasil", "en": "Brazil"}, "codigo": "br", "texto": {"es": "Me gustó mucho la facilidad para encontrar anuncios y contactar directamente con los propietarios. Una alternativa que realmente facilita la búsqueda.", "pt": "Gostei muito da facilidade para encontrar anúncios e falar direto com os proprietários. Uma alternativa que realmente facilita a busca.", "en": "I really liked how easy it was to find listings and contact the owners directly. An alternative that truly makes the search easier."}}, {"nombre": "Laura Martínez", "pais": {"es": "España", "pt": "Espanha", "en": "Spain"}, "codigo": "es", "texto": {"es": "Llevaba semanas buscando alquiler y con SERVIA HOME encontré una opción interesante sin tener que pagar comisiones inmobiliarias. ¡Muy recomendable!", "pt": "Eu estava há semanas procurando aluguel e com o SERVIA HOME encontrei uma opção interessante sem pagar comissão de imobiliária. Super recomendo!", "en": "I'd been looking for a rental for weeks and with SERVIA HOME I found a great option without paying agency fees. Highly recommended!"}}, {"nombre": "Yacine Benali", "pais": {"es": "Argelia", "pt": "Argélia", "en": "Algeria"}, "codigo": "dz", "texto": {"es": "Una forma práctica de encontrar alojamiento y contactar directamente con propietarios. Me ahorró tiempo y muchas complicaciones.", "pt": "Uma forma prática de encontrar moradia e falar direto com os proprietários. Me poupou tempo e muitas complicações.", "en": "A practical way to find accommodation and contact owners directly. It saved me time and a lot of hassle."}}, {"nombre": "Amine El Amrani", "pais": {"es": "Marruecos", "pt": "Marrocos", "en": "Morocco"}, "codigo": "ma", "texto": {"es": "Encontré varias opciones de alquiler sin complicarme con intermediarios. Me parece una iniciativa excelente para quienes buscan ahorrar.", "pt": "Encontrei várias opções de aluguel sem complicação com intermediários. Acho uma iniciativa excelente para quem quer economizar.", "en": "I found several rental options without dealing with middlemen. I think it's an excellent initiative for anyone looking to save money."}}],              # avisos de "já alugado" de clientes diferentes para o anúncio sair sozinho              # aprovação padrão do cliente: 2 meses (~60 dias)
})

HOME_EXTRA_SOURCES = [
    ("Home — portais de aluguel (extensão)",
     {"platform": "portais-home", "builtin": ["idealista", "milanuncios", "wallapop", "fotocasa", "habitaclia"], "urls": []}, 1, "em_analise",
     "Idealista (22 cidades), Milanuncios (só particulares, por província) e Wallapop. As páginas das cidades já vêm "
     "prontas (campo 'builtin'); em 'urls' dá para acrescentar outras páginas de lista, ordenadas pelas mais novas."),
    ("WhatsApp — grupos (Home)", {"platform": "whatsapp", "groups": []}, 0, "identificado",
     "DESATIVADO. Para ligar: abra o WhatsApp Web logado no número dedicado, escreva em 'groups' o nome exato de cada "
     "grupo e ative esta fonte."),
]


def reclass_rooms():
    """Corrige anúncios de QUARTO que tinham ido para as abas de pisos ('Habitación en … 3 hab.' = piso de 3 quartos)."""
    from .home import CATEGORIES as HC, is_room_listing, parse_price
    from .textutil import normalize
    n = 0
    for o in db.query("SELECT id, title, text, price FROM opportunities WHERE COALESCE(module,'servicos')='home' "
                      "AND category_slug<>'home-quarto'"):
        full = f"{o['title'] or ''}\n{o['text'] or ''}"
        if is_room_listing(normalize(full), o["price"] or parse_price(full)):
            db.update("opportunities", o["id"], {"category_slug": "home-quarto", "service_label": dict(HC)["home-quarto"]})
            n += 1
    db.set_setting("home_reclass_rooms_v1", n)
    if n:
        db.log("info", "home", f"{n} anúncios de quarto corrigidos (estavam nas abas de pisos)")


def run_home():
    for k, v in HOME_SETTINGS.items():
        if db.get_setting(k) is None:
            db.set_setting(k, v)
    if db.get_setting("alert_emails") is None:
        db.set_setting("alert_emails", ["william.justy@hotmail.com", "william.justy@gmail.com"])
    if not db.get_setting("home_schedule_2x_v1"):
        db.set_setting("home_schedule", ["10:00", "18:00"])     # pedido: 2 rodadas por dia
        db.set_setting("home_schedule_2x_v1", True)
    if not db.get_setting("home_reclass_rooms_v1"):
        reclass_rooms()
    if db.get_setting("home_fix_idealista_imgs_v4") is None:
        # anúncios do idealista revisados com o leitor antigo (só 1 foto): revisa de novo com a galeria completa
        try:
            n = db.execute("UPDATE opportunities SET images='[]', reviewed_at=NULL WHERE COALESCE(module,'servicos')='home' "
                           "AND platform LIKE '%idealista%' AND reviewed_at IS NOT NULL AND (images IS NULL OR images NOT LIKE '%,%')")
            db.set_setting("home_fix_idealista_imgs_v4", n or 0)
            db.set_setting("home_fix_idealista_imgs_v3", 0)
        except Exception:
            pass
    if db.get_setting("home_fix_idealista_imgs_v3") is None:
        # as primeiras fotos do idealista eram o "esqueleto" cinza de carregamento: limpa e revisa de novo
        try:
            n = db.execute("UPDATE opportunities SET images='[]', reviewed_at=NULL WHERE COALESCE(module,'servicos')='home' "
                           "AND platform LIKE '%idealista%' AND images IS NOT NULL AND images != '[]'")
            db.set_setting("home_fix_idealista_imgs_v3", n or 0)
        except Exception:
            pass   # banco novo: colunas de fotos ainda não existem
    # servidor já instalado: inclui Fotocasa e Habitaclia na fonte de portais
    for src in db.query("SELECT id, config FROM sources WHERE connector='extension' AND COALESCE(module,'servicos')='home'"):
        cfg = db.jload(src["config"], {}) or {}
        if cfg.get("platform") == "portais-home" and cfg.get("builtin") and "fotocasa" not in cfg["builtin"]:
            cfg["builtin"] = list(cfg["builtin"]) + ["fotocasa", "habitaclia"]
            db.update("sources", src["id"], {"config": cfg})
    # servidor já instalado: completa planos e depoimentos com os campos novos, sem apagar o que foi editado
    plans = db.get_setting("home_plans") or []
    if any("actualizaciones" not in p for p in plans):
        dflt = {p["meses"]: p.get("actualizaciones", 3) for p in HOME_SETTINGS["home_plans"]}
        db.set_setting("home_plans", [dict(p, actualizaciones=p.get("actualizaciones", dflt.get(int(p.get("meses", 0)), 3))) for p in plans])
    tst = db.get_setting("home_testimonials") or []
    if any(isinstance(t.get("texto"), str) for t in tst):
        by_name = {t["nombre"]: t for t in HOME_SETTINGS["home_testimonials"]}
        db.set_setting("home_testimonials", [by_name.get(t["nombre"], t) if isinstance(t.get("texto"), str) else t for t in tst])
    from .home import CATEGORIES as HOME_CATS
    for slug, name in HOME_CATS:
        if not db.one("SELECT id FROM categories WHERE slug=?", (slug,)):
            db.insert("categories", {"slug": slug, "name": name, "keywords": [], "phrases": [], "negative": [],
                                     "priority": 5, "active": 1, "module": "home"})
    if not db.one("SELECT id FROM fb_groups LIMIT 1"):
        for gid, name, region in HOME_GROUPS:
            db.insert("fb_groups", {"name": name, "url": f"https://www.facebook.com/groups/{gid}/", "group_id": gid,
                                    "membership": "terceiro", "region": region,
                                    "active": 1, "module": "home", "created_at": db.now_iso()})
    for name, cfg, active, status, notes in HOME_EXTRA_SOURCES:
        if not db.one("SELECT id FROM sources WHERE name=?", (name,)):
            db.insert("sources", {"name": name, "connector": "extension", "url": "", "config": cfg, "active": active,
                                  "status": status, "notes": notes, "module": "home", "created_at": db.now_iso(),
                                  "content_type": "Anúncios de aluguel de particulares", "method": "Extensão Chrome",
                                  "est_cost": "Grátis", "categories": "quartos, estúdios, pisos 1-4 quartos"})


def run():
    if config.IS_HOME:
        return run_home()
    for k, v in DEFAULT_SETTINGS.items():
        if db.get_setting(k) is None:
            db.set_setting(k, v)
    for i, (slug, name, parent, kw, phrases, neg) in enumerate(CATEGORIES):
        if not db.one("SELECT id FROM categories WHERE slug=?", (slug,)):
            db.insert("categories", {"slug": slug, "name": name, "parent_slug": parent, "keywords": kw,
                                     "phrases": phrases, "negative": neg,
                                     "priority": 10 if slug.startswith("limpeza") or slug == "renda-extra" else 5,
                                     "active": 1})
    if not db.one("SELECT id FROM locations LIMIT 1"):
        for name, kind, parent, aliases in LOCATIONS:
            db.insert("locations", {"name": name, "kind": kind, "parent": parent, "aliases": aliases,
                                    "country": "ES", "province": "Alicante", "active": 1,
                                    "priority": 10 if name == "Alicante" else 5})
    for name, conn, url, cfg, active, status, info in SOURCES:
        if not db.one("SELECT id FROM sources WHERE name=?", (name,)):
            db.insert("sources", {"name": name, "connector": conn, "url": url, "config": cfg,
                                  "active": active, "status": status, "created_at": db.now_iso(), **info})
    if not db.one("SELECT id FROM fb_groups LIMIT 1"):
        for gid, name, region in FB_GROUPS:
            db.insert("fb_groups", {"name": name, "url": f"https://www.facebook.com/groups/{gid}/", "group_id": gid,
                                    "membership": "terceiro", "region": region, "active": 1, "created_at": db.now_iso()})
    # ---------- SERVIIA Home ----------
    from .home import CATEGORIES as HOME_CATS
    for slug, name in HOME_CATS:
        if not db.one("SELECT id FROM categories WHERE slug=?", (slug,)):
            db.insert("categories", {"slug": slug, "name": name, "keywords": [], "phrases": [], "negative": [],
                                     "priority": 5, "active": 1, "module": "home"})
    for gid, name, region in HOME_GROUPS:
        if not db.one("SELECT id FROM fb_groups WHERE group_id=? AND COALESCE(module,'servicos')='home'", (gid,)):
            db.insert("fb_groups", {"name": name, "url": f"https://www.facebook.com/groups/{gid}/", "group_id": gid,
                                    "membership": "terceiro", "region": region, "active": 1, "module": "home",
                                    "created_at": db.now_iso()})
    # servidor já instalado: acrescenta as URLs novas dos portais (todos os tipos de imóvel), mantendo as extras do usuário
    src = db.one("SELECT id, config FROM sources WHERE name=?", (HOME_SOURCES[0][0],))
    if src:
        cfg = db.jload(src["config"], {}) or {}
        cur = [u for u in (cfg.get("urls") or []) if u not in HOME_PORTAL_URLS_OLD]
        merged = HOME_PORTAL_URLS + [u for u in cur if u not in HOME_PORTAL_URLS]
        if merged != (cfg.get("urls") or []):
            cfg["urls"] = merged
            db.update("sources", src["id"], {"config": cfg})
    for name, cfg, active, status, notes in HOME_SOURCES:
        if not db.one("SELECT id FROM sources WHERE name=?", (name,)):
            db.insert("sources", {"name": name, "connector": "extension", "url": "", "config": cfg, "active": active,
                                  "status": status, "notes": notes, "module": "home", "created_at": db.now_iso(),
                                  "content_type": "Anúncios de aluguel", "method": "Extensão Chrome",
                                  "est_cost": "Grátis", "categories": "quartos, estúdios, pisos 1-4 quartos"})
