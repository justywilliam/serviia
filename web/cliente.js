/* SERVIA Home — painel do cliente (espanhol por padrão; bandeiras traduzem a interface).
   Os anúncios ficam sempre no idioma original. */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));

const T = {
  es: {
    salir: "Salir", lema: "Alquileres sin la burocracia de las inmobiliarias",
    lema2: "Sin comisiones abusivas. Aquí negocias directamente con el propietario.",
    perk1: "Solo anuncios de particulares, sin agencias", perk2: "Teléfono del propietario en cada anuncio",
    perk3: "Habitaciones, estudios y pisos, actualizados cada día", perk4: "22 ciudades de España",
    entrar: "Entrar", crear: "Crear cuenta", email: "Correo electrónico", pass: "Contraseña", pass2: "Repite la contraseña",
    nombre: "Nombre completo", tel: "Teléfono / WhatsApp", tel_hint: "Tu WhatsApp, de cualquier país.", otro_pais: "🌍 Otro (escribe +código)",
    r_min8: "Mínimo 8 caracteres", r_mayus: "Una letra mayúscula", r_minus: "Una letra minúscula", r_numero: "Un número", r_simbolo: "Un símbolo (!@#$…)",
    pend_t: "Tu cuenta está en revisión",
    pend_p: "Hemos recibido tu registro. En cuanto confirmemos el pago, activaremos tu acceso y podrás ver todos los anuncios.",
    pend_b: "Comprobar de nuevo", ciudad: "Ciudad", pmax: "Precio máx. (€/mes)", orden: "Ordenar", o_rec: "Más recientes",
    o_pasc: "Precio: menor a mayor", o_pdesc: "Precio: mayor a menor", buscar: "Buscar", buscar_ph: "amueblado, terraza, gastos incluidos…",
    soporte_mail: "Soporte:", foot: "Los anuncios se muestran en su idioma original.",
    todas: "Todas las ciudades", principales: "Ciudades principales", otras: "Otras ciudades",
    t_todos: "Todos", t_habitacion: "Habitación", t_estudio: "Estudio", t_1: "1 dormitorio", t_2: "2 dormitorios", t_3: "3 dormitorios", t_4: "4+ dormitorios", t_piso: "Piso / casa",
    b_habitacion: "Habitación", b_estudio: "Estudio", b_piso: "Piso", b_dorm: "dorm.", temporada: "Temporada",
    mes: "al mes", sin_precio: "Precio a consultar", ver_mas: "Ver más ▾", ver_menos: "Ver menos ▴",
    llamar: "Llamar", whatsapp: "WhatsApp", propietario: "Propietario", particular: "Particular",
    anuncios: n => `${n} anuncio${n === 1 ? "" : "s"}`, todos_anuncios: "Todos los anuncios",
    vacio: "No hay anuncios con estos filtros todavía. Prueba otra ciudad o vuelve más tarde: buscamos nuevos anuncios varias veces al día.",
    anterior: "‹ Anterior", siguiente: "Siguiente ›", pagina: (a, b) => `Página ${a} de ${b}`,
    hace_min: n => `hace ${n} min`, hace_h: n => `hace ${n} h`, ayer: "ayer", hace_d: n => `hace ${n} días`, sin_fecha: "fecha no indicada",
    e_credenciales: "Correo o contraseña incorrectos.", e_bloqueado: "Tu cuenta está bloqueada. Contáctanos.",
    e_email_existe: "Ya existe una cuenta con este correo. Entra con tu contraseña.", e_demasiados: "Demasiados intentos. Espera unos minutos.",
    e_nombre: "Escribe tu nombre y apellidos.", e_email: "Correo no válido.", e_tel: "Teléfono no válido.", codigo: "Código de invitación (opcional)", e_codigo: "Código de invitación no válido.",
    e_pass: "La contraseña no cumple los requisitos.", e_pass2: "Las contraseñas no coinciden.", e_gen: "Algo ha fallado. Inténtalo de nuevo.",
    aun_pendiente: "Tu cuenta sigue en revisión.",
    como_t: "Cómo funciona",
    como_s: "Encontrar casa sin intermediarios, en tres pasos.",
    p1_t: "Crea tu cuenta",
    p1_p: "Regístrate en un minuto con tu nombre, teléfono y correo.",
    p2_t: "Activa tu acceso",
    p2_p: "Escríbenos por WhatsApp, realiza el pago y activamos tu cuenta al momento.",
    p3_t: "Llama al propietario",
    p3_p: "Ves cada anuncio con el teléfono del dueño y negocias directamente con él.",
    cmp_t: "¿Por qué alquilar sin inmobiliaria?",
    cmp_s: "La ley prohíbe cobrar al inquilino los honorarios de la agencia, pero algunas los disfrazan de «gestión» o «estudio de solvencia». Con un propietario particular no hay intermediarios ni cargos de agencia.",
    cmp_a: "Con inmobiliaria",
    cmp_a1: "Cargos de «gestión» o «estudio de solvencia»",
    cmp_a2: "Intermediarios entre tú y el dueño",
    cmp_a3: "Más papeleo y más espera",
    cmp_a4: "Condiciones poco flexibles",
    cmp_b1: "Sin comisiones de agencia",
    cmp_b2: "Hablas directamente con el propietario",
    cmp_b3: "Anuncios nuevos varias veces al día",
    cmp_b4: "Negocias tú: precio, fechas y condiciones",
    ciu_t: "Alquiler de particulares en 22 ciudades",
    ciu_s: "Pisos, estudios y habitaciones publicados por sus dueños.",
    op_t: "Lo que dicen nuestros clientes",
    faq_t: "Preguntas frecuentes",
    f1_q: "¿Los anuncios son de particulares?",
    f1_a: "Sí. Solo mostramos anuncios publicados por propietarios particulares. Los anuncios de inmobiliarias y agencias se descartan.",
    f2_q: "¿Cómo activo mi cuenta?",
    f2_a: "Crea tu cuenta, elige tu plan y paga con Bizum, Wise o Revolut. Escríbenos por WhatsApp para confirmar el pago y activamos tu acceso en el momento.",
    f3_q: "¿Cada cuánto hay anuncios nuevos?",
    f3_a: "Buscamos anuncios nuevos tres veces al día, todos los días. Con el plan de 1 mes recibes los nuevos una vez al día; con los planes de 2 y 3 meses, tres veces al día.",
    f4_q: "¿Todos los anuncios tienen teléfono?",
    f4_a: "Sí. Solo publicamos anuncios con el teléfono del propietario, para que puedas llamar o escribir por WhatsApp directamente.",
    f5_q: "¿Hay que pagar comisión al propietario o a SERVIA Home?",
    f5_a: "No pagas comisión de agencia. Solo pagas tu acceso a la plataforma; lo que acuerdes con el propietario es entre vosotros.",
    cta_t: "Tu próxima casa, directamente con su dueño",
    cta_wa: "Hablar por WhatsApp",
    wa_float: "¿Dudas? Escríbenos",
    activar_wa: "Activar mi acceso por WhatsApp",
    wa_msg: "Hola, vengo de la página de SERVIA Home y quiero información para activar mi acceso.",
    wa_msg_reg: "Hola, soy {n} ({e}). Me acabo de registrar en SERVIA Home y quiero activar mi acceso.",
    ref_l: "Referencia",
    ref: "Ref.",
    alq_link: "¿Ya está alquilado? Avísanos",
    alq_t: "¿Ya está alquilado?",
    alq_p: "Confírmalo solo si has hablado con el propietario y te ha dicho que ya está alquilado. Si no es cierto, puedes perjudicar a otra persona que está buscando casa.",
    alq_no: "No, volver",
    alq_si: "Sí, ya está alquilado",
    alq_ok: "Gracias por avisar. Ya no verás este anuncio.",
    ref_none: "No hay ningún anuncio con esa referencia.",
    ciudades: "Ciudades",
    pr_t: "Precios",
    pr_s: "Un solo pago, sin permanencia ni renovación automática. IVA incluido.",
    pr_pago: "Pagas con",
    pr_como: "Elige tu plan, escríbenos por WhatsApp para confirmar el pago y activamos tu cuenta en el momento.",
    ver_precios: "Ver precios →", cta_q: "¿Por qué pagar un mes de alquiler a una agencia?", cta_t: "Con SERVIA Home accedes a pisos y habitaciones de particulares desde <b>{min} €/mes</b>. Pago único, sin permanencia.", ver_planes: "Ver planes y precios", reg_note: "Acceso de pago: después de registrarte eliges tu plan y te activamos por WhatsApp.",
    mas_elegido: "Más elegido",
    ahorras: "Ahorras {d} %",
    por_mes: "{p} € al mes",
    quiero: "Quiero este plan",
    inc1: "Anuncios de particulares",
    inc2: "Teléfono del propietario",
    inc3: "22 ciudades",
    inc4_1: "Anuncios nuevos 1 vez al día",
    inc4: "Anuncios nuevos 3 veces al día",
    wa_plan: "Hola, quiero el plan de {m} de SERVIA Home ({p} €). ¿Cómo hago el pago?",
    wa_plan_reg: "Hola, soy {n} ({e}). Quiero el plan de {m} de SERVIA Home ({p} €). ¿Cómo hago el pago?",
    elige: "Elige tu plan y confirma el pago por WhatsApp:",
    promo_dic: "Promoción de diciembre",
    wa_hint: "Si no tiene WhatsApp, llama por teléfono.",
    foto_con: "📷 Fotos del anuncio. Pide más fotos o un vídeo directamente al propietario por WhatsApp.",
    foto_sin: "📷 Fotos solo con el propietario: pídelas por WhatsApp o llamada.",
    tab_tel: "Con teléfono del propietario",
    tab_ter: "Anuncios de terceros",
    ter_info: "Anuncios de particulares publicados en otras webs, sin teléfono visible. El contacto se hace en la web del anuncio.",
    ver_anuncio: "Ver anuncio y contactar ↗",
    ter_tipo: "Contacto en la web del anuncio",
    foto_sin_ter: "📷 Más fotos en la web del anuncio.",
    soporte: "Hablar con soporte", hasta: d => `Acceso hasta ${d}`,
    venc_t: "Tu acceso ha caducado",
    venc_p: "Comprueba que tu mensualidad está al día. Si crees que es un error, contacta con nuestro soporte y lo resolvemos.",
    rech_t: "No hemos podido activar tu cuenta", rech_p: "Si crees que es un error, contacta con nuestro soporte.",
    e_rechazado: "Tu registro no fue aprobado. Contacta con soporte.",
  },
  pt: {
    salir: "Sair", lema: "Aluguéis sem a burocracia das imobiliárias",
    lema2: "Sem comissões abusivas. Aqui você negocia direto com o proprietário.",
    perk1: "Só anúncios de particulares, sem imobiliárias", perk2: "Telefone do proprietário em cada anúncio",
    perk3: "Quartos, estúdios e apartamentos, atualizados todo dia", perk4: "22 cidades da Espanha",
    entrar: "Entrar", crear: "Criar conta", email: "E-mail", pass: "Senha", pass2: "Repita a senha",
    nombre: "Nome completo", tel: "Telefone / WhatsApp", tel_hint: "Seu WhatsApp, de qualquer país.", otro_pais: "🌍 Outro (escreva +código)",
    r_min8: "Mínimo 8 caracteres", r_mayus: "Uma letra maiúscula", r_minus: "Uma letra minúscula", r_numero: "Um número", r_simbolo: "Um símbolo (!@#$…)",
    pend_t: "Sua conta está em análise",
    pend_p: "Recebemos seu cadastro. Assim que confirmarmos o pagamento, liberamos seu acesso e você verá todos os anúncios.",
    pend_b: "Verificar de novo", ciudad: "Cidade", pmax: "Preço máx. (€/mês)", orden: "Ordenar", o_rec: "Mais recentes",
    o_pasc: "Preço: menor para maior", o_pdesc: "Preço: maior para menor", buscar: "Buscar", buscar_ph: "mobiliado, terraço, contas incluídas…",
    soporte_mail: "Suporte:", foot: "Os anúncios aparecem no idioma original.",
    todas: "Todas as cidades", principales: "Cidades principais", otras: "Outras cidades",
    t_todos: "Todos", t_habitacion: "Quarto", t_estudio: "Estúdio", t_1: "1 quarto", t_2: "2 quartos", t_3: "3 quartos", t_4: "4+ quartos", t_piso: "Apto / casa",
    b_habitacion: "Quarto", b_estudio: "Estúdio", b_piso: "Apartamento", b_dorm: "quartos", temporada: "Temporada",
    mes: "por mês", sin_precio: "Preço a consultar", ver_mas: "Ver mais ▾", ver_menos: "Ver menos ▴",
    llamar: "Ligar", whatsapp: "WhatsApp", propietario: "Proprietário", particular: "Particular",
    anuncios: n => `${n} anúncio${n === 1 ? "" : "s"}`, todos_anuncios: "Todos os anúncios",
    vacio: "Ainda não há anúncios com esses filtros. Tente outra cidade ou volte mais tarde: buscamos anúncios novos várias vezes por dia.",
    anterior: "‹ Anterior", siguiente: "Próxima ›", pagina: (a, b) => `Página ${a} de ${b}`,
    hace_min: n => `há ${n} min`, hace_h: n => `há ${n} h`, ayer: "ontem", hace_d: n => `há ${n} dias`, sin_fecha: "data não informada",
    e_credenciales: "E-mail ou senha incorretos.", e_bloqueado: "Sua conta está bloqueada. Fale conosco.",
    e_email_existe: "Já existe uma conta com este e-mail. Entre com sua senha.", e_demasiados: "Muitas tentativas. Espere alguns minutos.",
    e_nombre: "Escreva seu nome e sobrenome.", e_email: "E-mail inválido.", e_tel: "Telefone inválido.", codigo: "Código de convite (opcional)", e_codigo: "Código de convite inválido.",
    e_pass: "A senha não cumpre os requisitos.", e_pass2: "As senhas não são iguais.", e_gen: "Algo deu errado. Tente de novo.",
    aun_pendiente: "Sua conta ainda está em análise.",
    como_t: "Como funciona",
    como_s: "Encontrar casa sem intermediários, em três passos.",
    p1_t: "Crie sua conta",
    p1_p: "Cadastre-se em um minuto com seu nome, telefone e e-mail.",
    p2_t: "Ative seu acesso",
    p2_p: "Fale com a gente pelo WhatsApp, faça o pagamento e ativamos sua conta na hora.",
    p3_t: "Ligue para o proprietário",
    p3_p: "Você vê cada anúncio com o telefone do dono e negocia direto com ele.",
    cmp_t: "Por que alugar sem imobiliária?",
    cmp_s: "A lei proíbe cobrar do inquilino os honorários da imobiliária, mas algumas disfarçam como «gestão» ou «estudo de solvência». Com um proprietário particular não há intermediário nem taxa de imobiliária.",
    cmp_a: "Com imobiliária",
    cmp_a1: "Taxas de «gestão» ou «estudo de solvência»",
    cmp_a2: "Intermediários entre você e o dono",
    cmp_a3: "Mais papelada e mais espera",
    cmp_a4: "Condições pouco flexíveis",
    cmp_b1: "Sem comissão de imobiliária",
    cmp_b2: "Você fala direto com o proprietário",
    cmp_b3: "Anúncios novos várias vezes por dia",
    cmp_b4: "Você negocia: preço, datas e condições",
    ciu_t: "Aluguel de particulares em 22 cidades",
    ciu_s: "Apartamentos, estúdios e quartos anunciados pelos próprios donos.",
    op_t: "O que dizem nossos clientes",
    faq_t: "Perguntas frequentes",
    f1_q: "Os anúncios são de particulares?",
    f1_a: "Sim. Só mostramos anúncios publicados por proprietários particulares. Os anúncios de imobiliárias são descartados.",
    f2_q: "Como ativo minha conta?",
    f2_a: "Crie sua conta, escolha seu plano e pague com Bizum, Wise ou Revolut. Fale com a gente pelo WhatsApp para confirmar o pagamento e ativamos seu acesso na hora.",
    f3_q: "Com que frequência aparecem anúncios novos?",
    f3_a: "Buscamos anúncios novos três vezes por dia, todos os dias. No plano de 1 mês você recebe os novos uma vez por dia; nos planos de 2 e 3 meses, três vezes por dia.",
    f4_q: "Todos os anúncios têm telefone?",
    f4_a: "Sim. Só publicamos anúncios com o telefone do proprietário, para você ligar ou mandar WhatsApp direto.",
    f5_q: "Tenho que pagar comissão ao proprietário ou ao SERVIA Home?",
    f5_a: "Você não paga comissão de imobiliária. Paga só o acesso à plataforma; o que combinar com o proprietário é entre vocês.",
    cta_t: "Sua próxima casa, direto com o dono",
    cta_wa: "Falar pelo WhatsApp",
    wa_float: "Dúvidas? Fale com a gente",
    activar_wa: "Ativar meu acesso pelo WhatsApp",
    wa_msg: "Olá, vim da página do SERVIA Home e quero informações para ativar meu acesso.",
    wa_msg_reg: "Olá, sou {n} ({e}). Acabei de me cadastrar no SERVIA Home e quero ativar meu acesso.",
    ref_l: "Referência",
    ref: "Ref.",
    alq_link: "Já foi alugado? Avise",
    alq_t: "Já foi alugado?",
    alq_p: "Confirme só se você falou com o proprietário e ele disse que já alugou. Se não for verdade, você pode atrapalhar outra pessoa que está procurando casa.",
    alq_no: "Não, voltar",
    alq_si: "Sim, já foi alugado",
    alq_ok: "Obrigado por avisar. Você não verá mais este anúncio.",
    ref_none: "Nenhum anúncio com essa referência.",
    ciudades: "Cidades",
    pr_t: "Preços",
    pr_s: "Pagamento único, sem fidelidade nem renovação automática. IVA incluído.",
    pr_pago: "Pague com",
    pr_como: "Escolha seu plano, fale com a gente pelo WhatsApp para confirmar o pagamento e ativamos sua conta na hora.",
    ver_precios: "Ver preços →", cta_q: "Por que pagar um mês de aluguel a uma imobiliária?", cta_t: "Com a SERVIA Home você acessa apartamentos e quartos de particulares a partir de <b>{min} €/mês</b>. Pagamento único, sem fidelidade.", ver_planes: "Ver planos e preços", reg_note: "Acesso pago: depois de se cadastrar você escolhe seu plano e ativamos pelo WhatsApp.",
    mas_elegido: "Mais escolhido",
    ahorras: "Economize {d} %",
    por_mes: "{p} € por mês",
    quiero: "Quero este plano",
    inc1: "Anúncios de particulares",
    inc2: "Telefone do proprietário",
    inc3: "22 cidades",
    inc4_1: "Anúncios novos 1 vez por dia",
    inc4: "Anúncios novos 3 vezes por dia",
    wa_plan: "Olá, quero o plano de {m} do SERVIA Home ({p} €). Como faço o pagamento?",
    wa_plan_reg: "Olá, sou {n} ({e}). Quero o plano de {m} do SERVIA Home ({p} €). Como faço o pagamento?",
    elige: "Escolha seu plano e confirme o pagamento pelo WhatsApp:",
    promo_dic: "Promoção de dezembro",
    wa_hint: "Se não tiver WhatsApp, faça a ligação.",
    foto_con: "📷 Fotos do anúncio. Peça mais fotos ou um vídeo direto ao proprietário pelo WhatsApp.",
    foto_sin: "📷 Fotos só com o proprietário: peça pelo WhatsApp ou por ligação.",
    tab_tel: "Com telefone do proprietário",
    tab_ter: "Anúncios de terceiros",
    ter_info: "Anúncios de particulares publicados em outros sites, sem telefone visível. O contato é feito no site do anúncio.",
    ver_anuncio: "Ver anúncio e contatar ↗",
    ter_tipo: "Contato no site do anúncio",
    foto_sin_ter: "📷 Mais fotos no site do anúncio.",
    soporte: "Falar com o suporte", hasta: d => `Acesso até ${d}`,
    venc_t: "Seu acesso expirou",
    venc_p: "Confira se a sua mensalidade está em dia. Se isso for um engano, fale com o nosso suporte que resolvemos.",
    rech_t: "Não conseguimos ativar sua conta", rech_p: "Se isso for um engano, fale com o nosso suporte.",
    e_rechazado: "Seu cadastro não foi aprovado. Fale com o suporte.",
  },
  en: {
    salir: "Log out", lema: "Rentals without the real-estate agency hassle",
    lema2: "No outrageous fees. Here you deal directly with the owner.",
    perk1: "Private landlords only, no agencies", perk2: "Owner's phone number on every listing",
    perk3: "Rooms, studios and flats, updated every day", perk4: "22 cities across Spain",
    entrar: "Log in", crear: "Sign up", email: "Email", pass: "Password", pass2: "Repeat password",
    nombre: "Full name", tel: "Phone / WhatsApp", tel_hint: "Your WhatsApp, from any country.", otro_pais: "🌍 Other (type +code)",
    r_min8: "At least 8 characters", r_mayus: "One uppercase letter", r_minus: "One lowercase letter", r_numero: "One number", r_simbolo: "One symbol (!@#$…)",
    pend_t: "Your account is under review",
    pend_p: "We've received your sign-up. As soon as we confirm your payment, we'll activate your access and you'll see every listing.",
    pend_b: "Check again", ciudad: "City", pmax: "Max price (€/month)", orden: "Sort by", o_rec: "Newest",
    o_pasc: "Price: low to high", o_pdesc: "Price: high to low", buscar: "Search", buscar_ph: "furnished, terrace, bills included…",
    soporte_mail: "Support:", foot: "Listings are shown in their original language.",
    todas: "All cities", principales: "Main cities", otras: "Other cities",
    t_todos: "All", t_habitacion: "Room", t_estudio: "Studio", t_1: "1 bedroom", t_2: "2 bedrooms", t_3: "3 bedrooms", t_4: "4+ bedrooms", t_piso: "Flat / house",
    b_habitacion: "Room", b_estudio: "Studio", b_piso: "Flat", b_dorm: "bed", temporada: "Short-term",
    mes: "per month", sin_precio: "Price on request", ver_mas: "Show more ▾", ver_menos: "Show less ▴",
    llamar: "Call", whatsapp: "WhatsApp", propietario: "Owner", particular: "Private landlord",
    anuncios: n => `${n} listing${n === 1 ? "" : "s"}`, todos_anuncios: "All listings",
    vacio: "No listings match these filters yet. Try another city or come back later: we look for new listings several times a day.",
    anterior: "‹ Previous", siguiente: "Next ›", pagina: (a, b) => `Page ${a} of ${b}`,
    hace_min: n => `${n} min ago`, hace_h: n => `${n} h ago`, ayer: "yesterday", hace_d: n => `${n} days ago`, sin_fecha: "date not given",
    e_credenciales: "Wrong email or password.", e_bloqueado: "Your account is blocked. Please contact us.",
    e_email_existe: "An account with this email already exists. Log in with your password.", e_demasiados: "Too many attempts. Please wait a few minutes.",
    e_nombre: "Enter your first and last name.", e_email: "Invalid email.", e_tel: "Invalid phone number.", codigo: "Invitation code (optional)", e_codigo: "Invalid invitation code.",
    e_pass: "The password doesn't meet the requirements.", e_pass2: "Passwords don't match.", e_gen: "Something went wrong. Please try again.",
    aun_pendiente: "Your account is still under review.",
    como_t: "How it works",
    como_s: "Find a home without middlemen, in three steps.",
    p1_t: "Create your account",
    p1_p: "Sign up in a minute with your name, phone and email.",
    p2_t: "Activate your access",
    p2_p: "Message us on WhatsApp, make the payment and we activate your account right away.",
    p3_t: "Call the owner",
    p3_p: "Every listing shows the owner's phone so you can deal with them directly.",
    cmp_t: "Why rent without an agency?",
    cmp_s: "The law bans charging tenants the agency's fees, but some agencies disguise them as 'management' or 'credit check' fees. With a private landlord there are no middlemen and no agency charges.",
    cmp_a: "With an agency",
    cmp_a1: "'Management' or 'credit check' fees",
    cmp_a2: "Middlemen between you and the owner",
    cmp_a3: "More paperwork and more waiting",
    cmp_a4: "Rigid conditions",
    cmp_b1: "No agency fees",
    cmp_b2: "You talk directly to the owner",
    cmp_b3: "New listings several times a day",
    cmp_b4: "You negotiate price, dates and terms",
    ciu_t: "Private rentals in 22 cities",
    ciu_s: "Flats, studios and rooms listed by their owners.",
    op_t: "What our clients say",
    faq_t: "Frequently asked questions",
    f1_q: "Are the listings from private landlords?",
    f1_a: "Yes. We only show listings posted by private owners. Agency listings are filtered out.",
    f2_q: "How do I activate my account?",
    f2_a: "Create your account, choose your plan and pay with Bizum, Wise or Revolut. Message us on WhatsApp to confirm the payment and we activate your access right away.",
    f3_q: "How often are there new listings?",
    f3_a: "We look for new listings three times a day, every day. On the 1-month plan you get new listings once a day; on the 2- and 3-month plans, three times a day.",
    f4_q: "Do all listings have a phone number?",
    f4_a: "Yes. We only publish listings with the owner's phone, so you can call or WhatsApp them directly.",
    f5_q: "Do I pay a commission to the owner or to SERVIA Home?",
    f5_a: "You pay no agency commission. You only pay for access to the platform; whatever you agree with the owner is between you.",
    cta_t: "Your next home, straight from its owner",
    cta_wa: "Chat on WhatsApp",
    wa_float: "Questions? Message us",
    activar_wa: "Activate my access on WhatsApp",
    wa_msg: "Hi, I'm coming from the SERVIA Home page and I'd like information to activate my access.",
    wa_msg_reg: "Hi, I'm {n} ({e}). I just signed up on SERVIA Home and want to activate my access.",
    ref_l: "Reference",
    ref: "Ref.",
    alq_link: "Already rented? Let us know",
    alq_t: "Already rented?",
    alq_p: "Only confirm if you spoke to the owner and they told you it's already rented. If it isn't true, you could hurt someone else who is looking for a home.",
    alq_no: "No, go back",
    alq_si: "Yes, it's rented",
    alq_ok: "Thanks for letting us know. You won't see this listing again.",
    ref_none: "No listing with that reference.",
    ciudades: "Cities",
    pr_t: "Pricing",
    pr_s: "One-off payment, no commitment and no automatic renewal. VAT included.",
    pr_pago: "Pay with",
    pr_como: "Choose your plan, message us on WhatsApp to confirm your payment and we activate your account right away.",
    ver_precios: "See pricing →", cta_q: "Why pay a month\u2019s rent to an agency?", cta_t: "With SERVIA Home you get flats and rooms from private owners from <b>{min} €/month</b>. One-time payment, no commitment.", ver_planes: "See plans and prices", reg_note: "Paid access: after signing up, choose your plan and we activate you via WhatsApp.",
    mas_elegido: "Most popular",
    ahorras: "Save {d} %",
    por_mes: "{p} € per month",
    quiero: "I want this plan",
    inc1: "Private landlord listings",
    inc2: "Owner's phone number",
    inc3: "22 cities",
    inc4_1: "New listings once a day",
    inc4: "New listings 3 times a day",
    wa_plan: "Hi, I want the {m} SERVIA Home plan ({p} €). How do I pay?",
    wa_plan_reg: "Hi, I'm {n} ({e}). I want the {m} SERVIA Home plan ({p} €). How do I pay?",
    elige: "Choose your plan and confirm your payment on WhatsApp:",
    promo_dic: "December offer",
    wa_hint: "No WhatsApp? Call the number instead.",
    foto_con: "📷 Listing photos. Ask the owner for more photos or a video on WhatsApp.",
    foto_sin: "📷 Photos available from the owner: ask on WhatsApp or by phone.",
    tab_tel: "With owner's phone",
    tab_ter: "Third-party listings",
    ter_info: "Private listings published on other websites, with no phone shown. You contact the owner on the listing's website.",
    ver_anuncio: "View listing and contact ↗",
    ter_tipo: "Contact via the listing's website",
    foto_sin_ter: "📷 More photos on the listing's website.",
    soporte: "Contact support", hasta: d => `Access until ${d}`,
    venc_t: "Your access has expired",
    venc_p: "Please check that your monthly payment is up to date. If you think this is a mistake, contact our support team.",
    rech_t: "We couldn't activate your account", rech_p: "If you think this is a mistake, contact our support team.",
    e_rechazado: "Your sign-up was not approved. Please contact support.",
  },
};
let LANG = (() => { try { return localStorage.getItem("sh_lang") || "es"; } catch { return "es"; } })();
if (!T[LANG]) LANG = "es";
const t = (k, ...a) => { const v = T[LANG][k] ?? T.es[k] ?? k; return typeof v === "function" ? v(...a) : v; };

const TYPES = [["", "t_todos"], ["habitacion", "t_habitacion"], ["estudio", "t_estudio"], ["1", "t_1"], ["2", "t_2"], ["3", "t_3"], ["4", "t_4"], ["piso", "t_piso"]];
const BADGE = {"home-quarto": "b_habitacion", "home-estudio": "b_estudio"};
let F = {ciudad: "", tipo: "", precio_max: "", orden: "", q: "", ref: "", lista: "", page: 1};
let CITIES = [], LAST = null, ME = null;
const WA = "34622818963";
const waLink = msg => `https://wa.me/${WA}?text=${encodeURIComponent(msg)}`;
// Opiniões de clientes: só textos reais, autorizados pelo cliente. Formato: {nombre, pais, bandera, ciudad, texto}
let OPINIONES = [];
const FLAGS = {
  es: '<svg viewBox="0 0 30 20"><rect width="30" height="20" fill="#AA151B"/><rect y="5" width="30" height="10" fill="#F1BF00"/></svg>',
  br: '<svg viewBox="0 0 30 20"><rect width="30" height="20" fill="#009C3B"/><path d="M15 2.2 27.4 10 15 17.8 2.6 10z" fill="#FFDF00"/><circle cx="15" cy="10" r="4.6" fill="#002776"/></svg>',
  dz: '<svg viewBox="0 0 30 20"><rect width="15" height="20" fill="#006233"/><rect x="15" width="15" height="20" fill="#fff"/><circle cx="15.5" cy="10" r="5" fill="#D21034"/><circle cx="16.8" cy="10" r="4" fill="#fff"/><path d="M17.2 10l3.2-1.1-2 2.7V8.2l2 2.7z" fill="#D21034"/></svg>',
  ma: '<svg viewBox="0 0 30 20"><rect width="30" height="20" fill="#C1272D"/><path d="M15 5.5l1.1 3.4h3.5l-2.8 2.1 1 3.4-2.8-2.1-2.8 2.1 1-3.4-2.8-2.1h3.5z" fill="none" stroke="#006233" stroke-width=".9"/></svg>',
};
let PLANES = null;
const MESES = {es: n => n === 1 ? "1 mes" : `${n} meses`, pt: n => n === 1 ? "1 mês" : `${n} meses`, en: n => n === 1 ? "1 month" : `${n} months`};
const eur = v => (Math.round(v * 100) / 100).toLocaleString("es-ES", {maximumFractionDigits: 2});
function planMsg(p) {
  const m = MESES[LANG](p.meses);
  return ME ? t("wa_plan_reg").replace("{n}", ME.name).replace("{e}", ME.email).replace("{m}", m).replace("{p}", eur(p.precio))
            : t("wa_plan").replace("{m}", m).replace("{p}", eur(p.precio));
}
async function loadPlans() { if (!PLANES) PLANES = (await api("/planes")).d; return PLANES; }
// texto do depoimento no idioma escolhido (cai para o espanhol se faltar)
const tr = v => (v && typeof v === "object") ? (v[LANG] || v.es || "") : (v || "");
function renderQuotes() {
  $("#opiniones").classList.toggle("hidden", !OPINIONES.length);
  $("#quotes").innerHTML = OPINIONES.map(o => `<div class="quote"><div class="stars">★★★★★</div><p>“${esc(tr(o.texto))}”</p>
    <div class="q-who"><span class="q-flag">${FLAGS[o.codigo] || ""}</span><div><div class="who">${esc(o.nombre)}</div><div class="where">${esc(tr(o.pais))}</div></div></div></div>`).join("");
}
function renderPlans() {
  if (!PLANES) return;
  $("#promo").textContent = PLANES.promo === "Promoción de diciembre" ? t("promo_dic") : (PLANES.promo || ""); $("#promo").classList.toggle("hidden", !PLANES.promo);
  $("#plans").innerHTML = PLANES.planes.map(p => `<div class="plan ${p.destacado ? "top" : ""}">
    ${p.destacado ? `<div class="tag-top">${esc(t("mas_elegido"))}</div>` : ""}
    <h3>${esc(MESES[LANG](p.meses))}</h3>
    <div class="old">${p.descuento ? eur(p.sin_descuento) + " €" : ""}</div>
    <div class="pr">${eur(p.precio)}<small> €</small></div>
    <div class="pm">${p.meses > 1 ? esc(t("por_mes").replace("{p}", eur(p.por_mes))) : "&nbsp;"}</div>
    <div class="save ${p.descuento ? "" : "none"}">${p.descuento ? esc(t("ahorras").replace("{d}", p.descuento)) : ""}</div>
    <ul><li>${esc(t("inc1"))}</li><li>${esc(t("inc2"))}</li><li>${esc(t("inc3"))}</li><li>${esc(t(p.actualizaciones === 1 ? "inc4_1" : "inc4"))}</li></ul>
    <a class="btn primary" target="_blank" rel="noopener" href="${waLink(planMsg(p))}">${esc(t("quiero"))}</a></div>`).join("");
  const min = Math.min(...PLANES.planes.map(p => p.por_mes));
  $("#ctaT").innerHTML = t("cta_t").replace("{min}", eur(min));
  $("#payMethods").innerHTML = (PLANES.pagos || []).map(x => `<span>${esc(x)}</span>`).join("");
  // tela "em revisão": escolhe o plano e já abre o WhatsApp
  $("#pendPlans").innerHTML = `<p style="margin:0 0 4px;color:var(--navy);font-weight:600">${esc(t("elige"))}</p>` + PLANES.planes.map(p =>
    `<a class="pmini ${p.destacado ? "top" : ""}" target="_blank" rel="noopener" href="${waLink(planMsg(p))}"><b>${esc(MESES[LANG](p.meses))}${p.descuento ? `<em>-${p.descuento} %</em>` : ""}</b><span>${eur(p.precio)} € →</span></a>`).join("");
}


function toast(m) { const e = $("#toast"); e.textContent = m; e.classList.remove("hidden"); clearTimeout(e._h); e._h = setTimeout(() => e.classList.add("hidden"), 3200); }
async function api(path, opt = {}) {
  const r = await fetch("/api/c" + path, {method: opt.method || "GET", credentials: "same-origin",
    headers: {"Content-Type": "application/json"}, body: opt.body ? JSON.stringify(opt.body) : undefined});
  const d = await r.json().catch(() => ({}));
  return {ok: r.ok, status: r.status, d};
}

/* ---------------- idioma ---------------- */
function applyLang() {
  document.documentElement.lang = LANG;
  $$("[data-i18n]").forEach(e => { e.textContent = t(e.dataset.i18n); });
  $$("[data-i18n-ph]").forEach(e => { e.placeholder = t(e.dataset.i18nPh); });
  $$(".flag").forEach(b => b.classList.toggle("on", b.dataset.lang === LANG));
  if (CITIES.length) renderFilters();
  if (LAST) renderList(LAST);
  if (ME && ME.status !== "aprobado") renderState();
  waTexts();
  renderPlans();
  renderQuotes();
}
$$(".flag").forEach(b => b.onclick = () => { LANG = b.dataset.lang; try { localStorage.setItem("sh_lang", LANG); } catch {} applyLang(); });

/* ---------------- telas ---------------- */
function show(v) {
  ["vAuth", "vPending", "vApp"].forEach(id => $("#" + id).classList.toggle("hidden", id !== v));
  $("#vLanding").classList.toggle("hidden", v !== "vAuth");
  document.body.classList.toggle("in-app", v === "vApp");
  $("#meBox").classList.toggle("hidden", v === "vAuth");
  if (v === "vAuth") renderLanding();
}
async function renderLanding() {
  await loadPlans(); renderPlans();
  if (!CITIES.length) CITIES = (await api("/ciudades")).d || [];
  renderFootCities();
  $("#cityChips").innerHTML = cityGroups().map(g => `<div class="cg"><b>${esc(g.name)}</b>${g.pueblos.length ? `<small>${g.pueblos.map(esc).join(" · ")}</small>` : ""}</div>`).join("");
  try { OPINIONES = (await api("/opiniones" + (new URLSearchParams(location.search).get("preview") === "1" ? "?preview=1" : ""))).d.items || []; } catch { OPINIONES = []; }
  renderQuotes();
}
// cidade principal + os pueblos da mesma província ("Madrid: Móstoles · Getafe ...")
function cityGroups() {
  return CITIES.filter(c => c.principal).map(m => ({name: m.name,
    pueblos: CITIES.filter(c => !c.principal && c.province === (m.province === "Baleares" ? "Baleares" : m.name === "Alicante" ? "Alicante" : m.province)).map(c => c.name)}));
}
function renderFootCities() {
  if (!CITIES.length) return;
  $("#footCities").innerHTML = cityGroups().map(g => `<div><b>${esc(g.name)}</b>${g.pueblos.map(esc).join(", ")}</div>`).join("");
}
function waTexts() {
  $("#waFloat").href = ME ? waLink(t("wa_msg_reg").replace("{n}", ME.name).replace("{e}", ME.email)) : waLink(t("wa_msg"));
  $("#ctaWa").href = waLink(t("wa_msg"));
}
async function boot() {
  applyLang();
  const r = await api("/me");
  if (!r.ok) return show("vAuth");
  ME = r.d;
  waTexts();
  $("#meName").textContent = ME.name.split(" ")[0];
  $("#meUntil").textContent = ME.status === "aprobado" && ME.expires_at ? t("hasta", new Date(ME.expires_at).toLocaleDateString(LANG === "en" ? "en-GB" : LANG === "pt" ? "pt-BR" : "es-ES", {timeZone: "Europe/Madrid"})) : "";
  if (ME.status !== "aprobado") { renderState(); return show("vPending"); }
  show("vApp");
  if (!CITIES.length) CITIES = (await api("/ciudades")).d || [];
  renderFootCities();
  renderFilters();
  load();
}

function renderState() {
  if (!ME) return;
  const st = ME.status;
  const [ic, tt, pp] = st === "vencido" ? ["🔒", "venc_t", "venc_p"] : st === "rechazado" ? ["✋", "rech_t", "rech_p"] : ["⏳", "pend_t", "pend_p"];
  $("#pendIc").textContent = ic; $("#pendT").textContent = t(tt); $("#pendP").textContent = t(pp);
  // pendente: o botão leva ao WhatsApp para pagar e ativar; vencido/rejeitado: suporte
  $("#pendPlans").classList.toggle("hidden", st !== "pendiente" && st !== "vencido");
  loadPlans().then(renderPlans);
  $("#pendWa").textContent = t(st === "pendiente" ? "activar_wa" : "soporte");
  $("#pendWa").href = st === "pendiente" ? waLink(t("wa_msg_reg").replace("{n}", ME.name).replace("{e}", ME.email))
    : waLink(`Hola, soy ${ME.name} (${ME.email}). Escribo desde la plataforma SERVIA Home.`);
}

/* ---------------- entrar / criar conta ---------------- */
$$(".tab").forEach(b => b.onclick = () => {
  $$(".tab").forEach(x => x.classList.toggle("on", x === b));
  $("#fLogin").classList.toggle("hidden", b.dataset.tab !== "login");
  $("#fReg").classList.toggle("hidden", b.dataset.tab !== "reg");
});
const ERR = {credenciales: "e_credenciales", bloqueado: "e_bloqueado", rechazado: "e_rechazado", email_existe: "e_email_existe", demasiados_intentos: "e_demasiados", codigo_invalido: "e_codigo"};
$("#fLogin").onsubmit = async e => {
  e.preventDefault();
  const f = new FormData(e.target);
  const r = await api("/login", {method: "POST", body: {email: f.get("email"), password: f.get("password"), codigo: (f.get("codigo") || "").trim()}});
  $("#loginErr").textContent = r.ok ? "" : t(ERR[r.d.error] || "e_gen");
  if (r.ok) boot();
};
function pwProblems(pw) {
  const p = [];
  if (pw.length < 8) p.push("min8");
  if (!/[A-Z]/.test(pw)) p.push("mayus");
  if (!/[a-z]/.test(pw)) p.push("minus");
  if (!/\d/.test(pw)) p.push("numero");
  if (!/[^A-Za-z0-9]/.test(pw)) p.push("simbolo");
  return p;
}
$("#fReg [name=password]").oninput = e => { const p = pwProblems(e.target.value); $$("#rules li").forEach(li => li.classList.toggle("ok", !p.includes(li.dataset.r))); };
// junta o código do país com o número (se a pessoa já escreveu "+código", vale o que ela escreveu)
function fullTel(cc, n) {
  n = (n || "").trim();
  if (n.startsWith("+") || n.startsWith("00")) return n.replace(/^00/, "+");
  n = n.replace(/\D/g, "");
  if (cc && cc !== "+34" && cc !== "+351") n = n.replace(/^0+/, "");
  return (cc || "+") + n;
}
$("#fPais").onchange = e => { $("#fReg [name=telefono]").placeholder = e.target.value ? "600 000 000" : "+00 000 000 000"; };
$("#fReg").onsubmit = async e => {
  e.preventDefault();
  const f = new FormData(e.target);
  const err = $("#regErr");
  if ((f.get("nombre") || "").trim().split(/\s+/).length < 2) return err.textContent = t("e_nombre");
  if (pwProblems(f.get("password")).length) return err.textContent = t("e_pass");
  if (f.get("password") !== f.get("password2")) return err.textContent = t("e_pass2");
  const r = await api("/register", {method: "POST", body: {nombre: f.get("nombre"), telefono: fullTel(f.get("pais"), f.get("telefono")), email: f.get("email"), password: f.get("password"), codigo: (f.get("codigo") || "").trim()}});
  if (!r.ok) {
    const fl = r.d.fields || {};
    err.textContent = t(ERR[r.d.error] || (fl.nombre ? "e_nombre" : fl.email ? "e_email" : fl.telefono ? "e_tel" : fl.password ? "e_pass" : "e_gen"));
    return;
  }
  err.textContent = "";
  boot();
};
$("#pendCheck").onclick = async () => { await boot(); if (ME && ME.status !== "aprobado") toast(t("aun_pendiente")); };
$("#logout").onclick = async () => { await api("/logout", {method: "POST"}); ME = null; LAST = null; waTexts(); show("vAuth"); };
$("#seePrices").onclick = e => { e.preventDefault(); $("#precios").scrollIntoView({behavior: "smooth"}); };
// convite: código guardado pelo link /invite/CODIGO (60 dias) → campo já preenchido
(() => {
  const m = document.cookie.match(/(?:^|; )sh_ref=([^;]+)/);
  if (m) $("#fReg [name=codigo]").value = decodeURIComponent(m[1]);
  if (/[?&]registro=1/.test(location.search)) {
    $('.tab[data-tab="reg"]').click();
    history.replaceState(null, "", location.pathname);
  }
})();
$("#ctaReg").onclick = e => { e.preventDefault(); scrollTo({top: 0, behavior: "smooth"}); $('.tab[data-tab="reg"]').click(); };

/* ---------------- filtros ---------------- */
function renderFilters() {
  const main = CITIES.filter(c => c.principal), other = CITIES.filter(c => !c.principal);
  const opt = c => `<option value="${esc(c.name)}" ${F.ciudad === c.name ? "selected" : ""}>${esc(c.label)}</option>`;
  $("#fCity").innerHTML = `<option value="">${esc(t("todas"))}</option>
    <optgroup label="${esc(t("principales"))}">${main.map(opt).join("")}</optgroup>
    <optgroup label="${esc(t("otras"))}">${other.map(opt).join("")}</optgroup>`;
  $("#fTypes").innerHTML = TYPES.map(([v, k]) => `<button class="chip ${F.tipo === v ? "on" : ""}" data-t="${v}">${esc(t(k))}</button>`).join("");
}
$("#fCity").onchange = e => { F.ciudad = e.target.value; F.page = 1; load(); };
$("#fTypes").onclick = e => { const b = e.target.closest("[data-t]"); if (!b) return; F.tipo = b.dataset.t; F.page = 1; renderFilters(); load(); };
$("#fOrder").onchange = e => { F.orden = e.target.value; F.page = 1; load(); };
let deb;
$("#fPrice").oninput = e => { clearTimeout(deb); deb = setTimeout(() => { F.precio_max = e.target.value; F.page = 1; load(); }, 450); };
$("#fRef").oninput = e => { clearTimeout(deb); deb = setTimeout(() => { F.ref = e.target.value.replace(/\D/g, ""); F.page = 1; load(); }, 450); };
$("#fQ").oninput = e => { clearTimeout(deb); deb = setTimeout(() => { F.q = e.target.value.trim(); F.page = 1; load(); }, 450); };

/* ---------------- anúncios ---------------- */
let LOADING = false;
async function load(append = false) {
  if (!append) F.page = F.page || 1;
  const q = new URLSearchParams(Object.entries(F).filter(([, v]) => v !== "" && v != null));
  LOADING = true;
  const r = await api("/anuncios?" + q);
  LOADING = false;
  if (r.status === 401) return show("vAuth");
  if (r.status === 403) return boot();
  if (append && LAST) { LAST = {...r.d, items: LAST.items.concat(r.d.items)}; appendList(r.d.items); return; }
  LAST = r.d;
  renderList(r.d);
}
// cidade escolhida: uma lista só, que vai carregando sozinha ao descer a tela
const SENT = new IntersectionObserver(es => {
  if (!es.some(e => e.isIntersecting) || LOADING || !LAST || !F.ciudad) return;
  if (LAST.items.length >= LAST.total) return;
  F.page = (F.page || 1) + 1; load(true);
}, {rootMargin: "800px"});
function appendList(items) { $("#grid").insertAdjacentHTML("beforeend", items.map(card).join("")); }
function ago(iso) {
  if (!iso) return t("sin_fecha");
  const m = Math.round((Date.now() - new Date(iso)) / 60000);
  if (m < 60) return t("hace_min", Math.max(1, m));
  if (m < 1440) return t("hace_h", Math.round(m / 60));
  const d = Math.round(m / 1440);
  return d === 1 ? t("ayer") : t("hace_d", d);
}
function badge(o) {
  if (BADGE[o.category_slug]) return t(BADGE[o.category_slug]);
  const n = (o.category_slug || "").match(/home-(\d)/);
  return n ? `${t("b_piso")} · ${n[1]}${n[1] === "4" ? "+" : ""} ${t("b_dorm")}` : t("b_piso");
}
const prettyTel = p => { const d = (p || "").replace(/[^\d+]/g, ""); const m = d.match(/^\+34(\d{3})(\d{3})(\d{3})$/); return m ? `${m[1]} ${m[2]} ${m[3]}` : d; };
function photos(o) {
  const imgs = (o.images || []).slice(0, 2);
  // imagem da cidade (com a logo SERVIA Home): uma só, sem setinhas; embaixo a frase de pedir as fotos ao proprietário
  if (o.illus && imgs.length) return `<div class="ph ph-illus"><img class="on" src="${esc(imgs[0])}" loading="lazy" alt="${esc(o.ciudad || "")}" draggable="false"></div>
    <div class="ph-note">${esc(t("foto_sin"))}</div>`;
  if (!imgs.length) return `<div class="ph-empty">?</div><div class="ph-note">${esc(t(o.third_party ? "foto_sin_ter" : "foto_sin"))}</div>`;
  // uma foto por vez, no mesmo quadro; as setinhas (ou tocar na foto) passam para a próxima
  const nav = imgs.length > 1 ? `<button type="button" class="ph-prev" data-ph="-1" aria-label="Anterior">‹</button>
      <button type="button" class="ph-next" data-ph="1" aria-label="Siguiente">›</button><span class="ph-count">1/${imgs.length}</span>` : "";
  const logo = o.logo_over ? `<img class="ph-logo" src="/static/img/logo-overlay.png" alt="" draggable="false">` : "";
  return `<div class="ph" data-i="0">${imgs.map((u, i) => `<img class="${i ? "" : "on"}" src="${esc(u)}" loading="lazy" alt="" draggable="false" onerror="phBroken(this)">`).join("")}${logo}${nav}</div>
    <div class="ph-note">${esc(t(o.third_party ? "foto_sin_ter" : "foto_con"))}</div>`;
}
function phShow(box, step) {
  const imgs = [...box.querySelectorAll("img:not(.ph-logo)")]; if (!imgs.length) return;
  const i = ((+box.dataset.i || 0) + step + imgs.length) % imgs.length;
  box.dataset.i = i;
  imgs.forEach((im, k) => im.classList.toggle("on", k === i));
  const c = box.querySelector(".ph-count"); if (c) c.textContent = `${i + 1}/${imgs.length}`;
}
window.phBroken = img => {
  const box = img.closest(".ph"); img.remove();
  const imgs = box.querySelectorAll("img:not(.ph-logo)");
  if (imgs.length < 2) box.querySelectorAll(".ph-prev,.ph-next,.ph-count").forEach(e => e.remove());
  if (!imgs.length) { box.outerHTML = `<div class="ph-empty">?</div>`; return; }
  box.dataset.i = -1; phShow(box, 1);
};
document.addEventListener("click", e => {
  const b = e.target.closest("[data-ph]");
  if (b) { e.preventDefault(); phShow(b.closest(".ph"), +b.dataset.ph); return; }
  const im = e.target.closest(".ph img");
  if (im) phShow(im.closest(".ph"), 1);
});
// no celular: arrastar a foto para o lado também passa
let phX = null;
document.addEventListener("touchstart", e => { if (e.target.closest(".ph")) phX = e.touches[0].clientX; }, {passive: true});
document.addEventListener("touchend", e => {
  const box = e.target.closest(".ph"); if (!box || phX == null) return;
  const dx = e.changedTouches[0].clientX - phX; phX = null;
  if (Math.abs(dx) > 40) phShow(box, dx < 0 ? 1 : -1);
}, {passive: true});
function card(o) {
  const tel = (o.phone || "").replace(/[^\d+]/g, "");
  const name = o.author_name || t("propietario");
  const long = (o.text || "").length > 300;
  return `<article class="ad">
    <div class="ad-media">${photos(o)}</div>
    <div class="ad-body">
    <div class="ad-top">
      <div>
        <span class="badge">${esc(badge(o))}</span>${o.rental_term === "temporada" ? `<span class="badge temp">${esc(t("temporada"))}</span>` : ""}
        <div class="where">📍 ${esc(o.ciudad || "")}<span class="ref">${esc(t("ref"))} ${o.ref}</span></div>
      </div>
      <div class="price">${o.price ? `<div class="v">${o.price.toLocaleString("es-ES")} €</div><div class="u">${esc(t("mes"))}</div>` : `<div class="none">${esc(t("sin_precio"))}</div>`}</div>
    </div>
    <div class="txt ${long ? "long" : ""}" lang="es">${esc(o.text)}</div>
    ${long ? `<button class="link more" data-more>${esc(t("ver_mas"))}</button>` : ""}
    ${o.third_party ? `<div class="contact">
      <div class="who"><div class="av">${esc(name.trim()[0] || "?").toUpperCase()}</div>
        <div><div class="nm">${esc(name)}</div><div class="ty">${esc(t("ter_tipo"))}</div></div></div>
      <div class="cbtns one"><a class="cb call" target="_blank" rel="noopener" href="${esc(o.url)}">${esc(t("ver_anuncio"))}</a></div>
    </div>` : `<div class="contact">
      <div class="who"><div class="av">${esc(name.trim()[0] || "?").toUpperCase()}</div>
        <div><div class="nm">${esc(name)}</div><div class="ty">${esc(t("particular"))}</div></div></div>
      <div class="cbtns">
        <a class="cb call" href="tel:${esc(tel)}">📞 ${esc(prettyTel(o.phone))}</a>
        <a class="cb wa" target="_blank" rel="noopener" href="https://wa.me/${esc(tel.replace("+", ""))}">${esc(t("whatsapp"))}</a>
      </div>
    </div>
    <div class="wa-hint">ℹ️ ${esc(t("wa_hint"))}</div>`}
    <button class="rented" data-rented="${o.id}">${esc(t("alq_link"))}</button>
    </div>
  </article>`;
}
function renderTabs() {
  $("#listTabs").innerHTML = `<button class="ltab ${F.lista ? "" : "on"}" data-l="">📞 ${esc(t("tab_tel"))}</button>
    <button class="ltab ${F.lista === "terceros" ? "on" : ""}" data-l="terceros">🔗 ${esc(t("tab_ter"))}</button>`;
  $("#terInfo").textContent = F.lista === "terceros" ? t("ter_info") : "";
}
function renderList(d) {
  renderTabs();
  const c = CITIES.find(x => x.name === F.ciudad);
  $("#resTitle").textContent = c ? c.label : t("todos_anuncios");
  $("#resCount").textContent = t("anuncios", d.total);
  $("#grid").innerHTML = d.items.map(card).join("") || `<div class="empty">🏠<br><br>${esc(t(F.ref ? "ref_none" : "vacio"))}</div>`;
  const pages = Math.max(1, Math.ceil(d.total / d.size));
  if (F.ciudad) { $("#pager").innerHTML = `<div id="sentinel" style="height:1px"></div>`; SENT.disconnect(); SENT.observe($("#sentinel")); return; }
  $("#pager").innerHTML = pages > 1 ? `<button class="btn" id="pp" ${F.page <= 1 ? "disabled" : ""}>${esc(t("anterior"))}</button>
    <span class="muted">${esc(t("pagina", F.page, pages))}</span><button class="btn" id="pn" ${F.page >= pages ? "disabled" : ""}>${esc(t("siguiente"))}</button>` : "";
  if ($("#pp")) { $("#pp").onclick = () => { F.page--; load(); scrollTo(0, 0); }; $("#pn").onclick = () => { F.page++; load(); scrollTo(0, 0); }; }
}
let RENTED = null;
$("#dlgNo").onclick = () => { $("#dlg").classList.add("hidden"); RENTED = null; };
$("#dlg").onclick = e => { if (e.target.id === "dlg") $("#dlgNo").click(); };
$("#dlgYes").onclick = async () => {
  const id = RENTED; $("#dlg").classList.add("hidden"); if (!id) return;
  const r = await api(`/anuncios/${id}/alquilado`, {method: "POST"});
  if (r.ok) { const el = $(`[data-rented="${id}"]`); if (el) el.closest(".ad").remove(); toast(t("alq_ok")); }
  else toast(t("e_gen"));
};
$("#listTabs").onclick = e => { const b = e.target.closest("[data-l]"); if (!b) return; F.lista = b.dataset.l; F.page = 1; load(); };
$("#grid").onclick = e => {
  const rb = e.target.closest("[data-rented]");
  if (rb) { RENTED = rb.dataset.rented; $("#dlg").classList.remove("hidden"); return; }
  const b = e.target.closest("[data-more]"); if (!b) return;
  const tx = b.previousElementSibling; const open = tx.classList.toggle("open");
  b.textContent = t(open ? "ver_menos" : "ver_mas");
};

boot();
