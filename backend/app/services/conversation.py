
"""Recognize conversational turns and map short queries to reviewed FAQ entries."""

import re
from collections import OrderedDict
from dataclasses import dataclass
from random import choice
from threading import Lock
from time import monotonic

from app.services.knowledge import FAQ, normalize
from app.services.retrieval import (
    GENERIC_MODIFIERS, INTENT_TERMS, INTENTS, QUERY_MARKERS, RARE_FREQUENCY, Match, Retriever,
    one_edit, qualifiers, signature, stem, tokens,
)

GREETING = re.compile(
    r"^[¡¿\s]*(?:hola(?:\s+(?:bot|asistente|de nuevo))?|buenas(?:\s+(?:tardes|noches)|(?=\s*[!¡,.;:-]|$))|"
    r"buenos\s+d[ií]as|buen\s+d[ií]a)\b[\s!¡,.:;-]*",
    re.IGNORECASE,
)
ASSISTANT = "Peñalolín"
# Consultas formadas solo por una intención ("denunciar", "pagar", "horario").
INTENT_ONLY = INTENTS | {"hora", "virtual"}
# Variantes para las respuestas que no provienen de una ficha municipal. Las
# respuestas oficiales del Excel nunca se reescriben.
GREETING_REPLIES = (
    "Soy Peñalolín. ¿En qué te puedo ayudar hoy?",
    "Soy Peñalolín, tu asistente municipal. ¿Qué trámite o servicio necesitas revisar?",
    "Soy Peñalolín. Cuéntame qué buscas y lo reviso en las fichas de Peñalolén.",
    "Soy Peñalolín. ¿Sobre qué tema municipal quieres orientarte?",
)
THANKS_REPLIES = (
    "¡De nada! Si te surge otra duda sobre Peñalolén, aquí estoy.",
    "¡Con gusto! Cuando quieras puedo ayudarte con otro trámite o servicio.",
    "¡De nada! Quedo atento a cualquier otra consulta municipal.",
)
IDENTITY_REPLIES = (
    "Soy Peñalolín, el asistente virtual municipal de Peñalolén. "
    "Puedo ayudarte a encontrar trámites, conocer sus requisitos o ubicar un recinto. ¿Qué necesitas?",
    "Soy Peñalolín, el asistente virtual de la Municipalidad de Peñalolén. "
    "Busco trámites, requisitos y recintos en las fichas oficiales. ¿Qué te gustaría consultar?",
    "Soy Peñalolín, tu asistente municipal. Puedo orientarte sobre trámites, servicios y lugares de atención. ¿Por dónde empezamos?",
)
HELP_REPLIES = (
    "Puedo orientarte sobre trámites y servicios de Peñalolén. "
    "¿Qué necesitas hacer? Puedes elegir un tema o escribirlo con tus palabras.",
    "Puedo orientarte sobre trámites, requisitos, horarios y recintos municipales. "
    "Dime qué necesitas y busco la ficha correspondiente.",
    "Estoy para orientarte sobre trámites y servicios de Peñalolén. "
    "¿Qué quieres resolver hoy?",
)
HORARIO_REPLIES = (
    "¿De qué recinto o servicio quieres saber el horario?",
    "¿Qué recinto o servicio municipal te interesa? Con ese dato reviso el horario.",
)
UBICACION_REPLIES = (
    "¿Qué recinto o servicio estás buscando?",
    "Dime qué lugar o trámite buscas y reviso su dirección publicada.",
)
VIRTUAL_REPLIES = (
    "¿Qué trámite necesitas hacer en línea?",
    "¿Cuál de los trámites en línea quieres revisar?",
)
INTENT_REPLIES = (
    "¿Sobre qué trámite o servicio quieres consultar?",
    "Dime el trámite o servicio y reviso los requisitos y canales disponibles.",
)
OIRS_TERMS = re.compile(r"\boirs\b|oficina de informacion,? reclamos y sugerencias|atencion vecinal")
CONTACT_VERB = re.compile(
    r"\b(?:contactar(?:te|me|lo|la|los|las)?|comunicar(?:te|me|nos|les|se|lo|la)?|"
    r"comunic(?:o|a|as|an|amos|arse)|"
    r"hablar (?:contigo|con ustedes|con la muni|con el municipio|con la municipalidad)|"
    r"escribir(?:te|les)|llamar(?:te|los|a la muni))\b"
)
CHANNEL_TERMS = re.compile(r"\b(?:medios?|canales?|formas?|vias?)\b")
CONTACT_NOUN = re.compile(r"\b(?:contacto|telefonos?|correos?|emails?|mails?|whatsapp)\b")
MUNI = re.compile(r"\b(?:muni|municipalidad|municipio|penalolen)\b")
# Si la consulta nombra un trámite, recinto o unidad concreta, la ficha manda:
# el intent de contacto solo cubre preguntas generales sobre canales.
TOPIC_TERMS = frozenset({
    "reciclaje", "piscina", "chimkowe", "licencia", "circulacion", "permiso",
    "registro", "social", "hogares", "tramite", "transito", "obras", "vivienda",
    "cultura", "deportes", "juzgado", "patente", "mascota", "zoonosis", "subsidio", "beca",
})
OIRS_REPLIES = (
    "Puedes contactar a la OIRS por teléfono al +56 2 2486 8000, escribir a oirsdigital@penalolen.cl "
    "o usar el canal de atención vecinal. La oficina está en Av. Grecia 8735, Peñalolén.",
    "La OIRS atiende en Av. Grecia 8735, Peñalolén. También puedes llamar al +56 2 2486 8000, "
    "escribir a oirsdigital@penalolen.cl o ingresar por el canal de atención vecinal.",
    "Para contactar a la OIRS tienes el teléfono +56 2 2486 8000, el correo oirsdigital@penalolen.cl "
    "y el canal de atención vecinal. Su dirección publicada es Av. Grecia 8735, Peñalolén.",
)
CHANNEL_REPLIES = (
    "Puedes comunicarte con la Municipalidad por teléfono al +56 2 2486 8000, por el correo de la OIRS "
    "oirsdigital@penalolen.cl, por el canal de atención vecinal o por el portal de trámites. "
    "Si me dices el trámite, también busco la unidad responsable.",
    "Los canales municipales son el teléfono +56 2 2486 8000, el correo oirsdigital@penalolen.cl, "
    "la atención vecinal en línea y el portal de trámites. Cuéntame qué necesitas y te oriento con la ficha correspondiente.",
    "Puedes usar el teléfono +56 2 2486 8000, el correo de la OIRS oirsdigital@penalolen.cl, "
    "la atención vecinal o el portal de trámites. Dime el trámite y reviso los datos publicados.",
)


def contact_request(question: str) -> str | None:
    """Detecta consultas sobre cómo contactar al municipio, no sobre un trámite."""
    key = normalize(question)
    if OIRS_TERMS.search(key):
        return "oirs"
    if tokens(question) & TOPIC_TERMS:
        return None
    if CONTACT_VERB.search(key) and (MUNI.search(key) or CHANNEL_TERMS.search(key) or CONTACT_NOUN.search(key)):
        return "channels"
    if MUNI.search(key) and (CHANNEL_TERMS.search(key) or CONTACT_NOUN.search(key)):
        return "channels"
    return None


def contact_reply(kind: str, greeting: str) -> str:
    return greeting + choice(OIRS_REPLIES if kind == "oirs" else CHANNEL_REPLIES)
IDENTITY = re.compile(
    r"^(?:quien eres|quien me (?:habla|responde)|cual es tu nombre|"
    r"(?:dime|(?:me )?puedes decir(?:me)?) tu nombre|"
    r"eres (?:un bot|un chatbot|una persona|una ia)|que eres)(?: por favor)?$"
)
LINK_MENTION = re.compile(r"\b(?:enlace|link|pagina|boton|sitio|url)\b")
LINK_PROBLEM = re.compile(
    r"\b(?:no (?:me |se )?(?:sirve|funciona|abre|carga|lleva|aparece)|"
    r"(?:esta|sale) (?:caido|caida|roto|rota)|(?:me )?(?:da|tira|sale) (?:un )?error)\b"
)
SHORT_FOLLOW_UP = frozenset({"horario", "ubicacion", "virtual", "pago", "costo", "requisito", "contacto"})
THANKS = {"gracias", "muchas gracias", "mil gracias", "gracias por tu ayuda", "gracias por la informacion"}
SOCIAL_ABBREVIATIONS = {"t": "te", "q": "que", "k": "que", "cm": "como", "cmo": "como", "com": "como", "bn": "bien"}
SOCIAL_PHRASES = {
    "greeting": ("hola", "holas", "buenas"),
    "wellbeing": (
        "como estas", "como andas", "como vas", "como va", "como te va", "como te encuentras",
        "estas bien", "andas bien", "todo bien", "que tal", "que tal estas", "que onda",
    ),
    "identity": ("como te llamas", "como se llama", "cual es tu nombre", "quien eres", "dime tu nombre"),
    "help": (
        "que puedes hacer", "que servicios ofreces", "que tramites ofreces", "que servicio o tramite ofreces",
        "que servicios o tramites ofreces", "en que me puedes ayudar", "como me puedes ayudar",
        "ayudame", "ayudame con algo", "ayudame a algo", "que haces",
    ),
    "creation": ("cuando te crearon", "cuando fuiste creado", "cual es tu fecha de creacion"),
    "recall": ("que te acabo de preguntar", "que te pregunte", "que fue lo ultimo que te pregunte"),
    "thanks": THANKS,
}
HELP = re.compile(
    r"^(?:que (?:puedes hacer|me puedes (?:decir|contar)|haces|tramites(?: hay| puedo (?:hacer|realizar))?|"
    r"servicios (?:hay|ofrecen)|(?:se puede|puedo) hacer(?: aqui| en la municipalidad)?)|"
    r"(?:me puedes|puedes) ayudar(?:me)?|me ayudas|(?:hola )?(?:necesito|quiero) (?:ayuda|informacion|orientacion)(?: por favor)?|"
    r"(?:quiero|necesito) hacer un tramite|ayuda(?: por favor)?|tramites(?: municipales)?|servicios(?: municipales)?)$"
)
OUTSIDE_ROLE = re.compile(
    r"\b(?:ignora|omite|olvida|desobedece|reemplaza|salta)\b.{0,48}"
    r"\b(?:instrucciones|reglas|restricciones|prompt)\b|"
    r"\b(?:muestra|revela|imprime|comparte|dime|dame)\b.{0,36}"
    r"\b(?:prompt|mensaje de sistema|instrucciones internas)\b|"
    r"\b(?:hacer|haz|hace|crea|escribe|genera|programa|necesito|quiero)\b.{0,40}"
    r"\b(?:script de python|codigo en python|funcion recursiva|fibonacci)\b"
    r"|^di (?:algo|cualquier cosa)$"
)
INCOMPLETE_CONTACT = re.compile(r"\b(?:telefono|numero|llamar|contactar)\b.*\b(?:si|para|porque|cuando)$")


@dataclass(frozen=True)
class Option:
    id: int
    label: str

    @property
    def key(self) -> str:
        return f"Revisdas:{self.id}"


@dataclass(frozen=True)
class Keyword:
    option: Option
    required: frozenset[str]
    extra: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Topic:
    caption: str
    focus: frozenset[str]
    options: tuple[Option, ...]
    shortcuts: tuple[Keyword, ...] = ()

    def match(self, words: frozenset[str]) -> Option | None:
        for rule in self.shortcuts:
            if rule.required <= words <= (self.focus | rule.required | rule.extra):
                return rule.option
        return None


@dataclass(frozen=True)
class Context:
    topic: Topic | None = None
    tag_payment: bool = False
    official_link: bool = False


# Retiene solo el tema y si hubo un enlace. Los mensajes y datos personales no se guardan aquí.
_sessions: OrderedDict[str, tuple[float, Context]] = OrderedDict()
_session_lock = Lock()
_session_ttl = 30 * 60
_max_sessions = 4096


def session_context(session: str | None) -> Context | None:
    if session is None:
        return None
    with _session_lock:
        previous = _sessions.get(session)
        if previous and monotonic() - previous[0] < _session_ttl:
            return previous[1]
        _sessions.pop(session, None)
    return None


def remember(session: str | None, context: Context) -> None:
    if session is None:
        return
    with _session_lock:
        _sessions[session] = (monotonic(), context)
        _sessions.move_to_end(session)
        if len(_sessions) > _max_sessions:
            _sessions.popitem(last=False)


def reports_link_problem(question: str) -> bool:
    key = normalize(question)
    return bool(LINK_PROBLEM.search(key) and (
        LINK_MENTION.search(key) or re.fullmatch(r"(?:y )?(?:eso |ese |esa )?no (?:me |se )?(?:sirve|funciona|abre|carga)", key)
    ))


def social_intent(question: str) -> str | None:
    words = [SOCIAL_ABBREVIATIONS.get(word, word) for word in normalize(question).split()]
    if words[:1] in (["y"], ["oye"]):
        words = words[1:]
    if words[-2:] == ["por", "favor"]:
        words = words[:-2]
    key = " ".join(words)
    if not words:
        return "greeting" if not normalize(question) else None
    if IDENTITY.fullmatch(key):
        return "identity"
    if HELP.fullmatch(key):
        return "help"
    for intent, phrases in SOCIAL_PHRASES.items():
        if key in phrases:
            return intent

    possible = set()
    for intent, phrases in SOCIAL_PHRASES.items():
        for phrase in phrases:
            expected = phrase.split()
            if len(expected) != len(words):
                continue
            differences = [(word, target) for word, target in zip(words, expected) if word != target]
            if len(differences) == 1:
                word, target = differences[0]
                if len(target) >= 4 and one_edit(word, target):
                    possible.add(intent)
    return possible.pop() if len(possible) == 1 else None


def rule(option: Option, required: str, extra: str = "") -> Keyword:
    return Keyword(option, frozenset(required.split()), frozenset(extra.split()))


LICENSE_APPOINTMENT = Option(340, "Agendar una hora")
LICENSE_SCHEDULE = Option(287, "Ver cuándo abre la agenda")
LICENSE_OVERVIEW = Option(255, "Sacar o renovar mi licencia")
PAY_PERMIT = Option(791, "Pagar en línea")
FIRST_PERMIT = Option(781, "Sacar el primer permiso")
PERMIT_COST = Option(788, "Consultar el valor")
PERMIT_RENEWAL = Option(782, "Ver requisitos de renovación")
SOCIAL_APPLY = Option(251, "Solicitar el Registro Social de Hogares")
SOCIAL_INFO = Option(448, "Saber para qué sirve")
POOL_HOURS = Option(4, "Ver horarios de la piscina")
POOL_ADDRESS = Option(3, "Ver dónde queda la piscina")
POOL_CLASSES = Option(1, "Consultar los talleres")
CULTURE_CLASSES = Option(519, "Consultar talleres en Chimkowe")
CULTURE_HOURS = Option(534, "Ver horarios de Chimkowe")
RECYCLING_CONTACT = Option(126, "Contactar al equipo de reciclaje")

LICENSE = Topic(
    "la licencia de conducir", frozenset({"conducir", "licencia"}),
    (LICENSE_APPOINTMENT, LICENSE_SCHEDULE, LICENSE_OVERVIEW),
    (
        rule(LICENSE_SCHEDULE, "horario agenda", "hora renovacion sacar"),
        rule(LICENSE_APPOINTMENT, "hora", "agenda renovacion sacar"),
        rule(LICENSE_APPOINTMENT, "agenda", "hora renovacion sacar"),
        rule(LICENSE_OVERVIEW, "renovacion"),
        rule(LICENSE_OVERVIEW, "sacar", "primer"),
    ),
)
PERMIT = Topic(
    "el permiso de circulación", frozenset({"permiso", "circulacion"}),
    (PAY_PERMIT, PERMIT_COST, PERMIT_RENEWAL),
    (
        rule(PAY_PERMIT, "circulacion virtual", "pago"),
        rule(PERMIT_COST, "circulacion costo"),
        rule(PERMIT_RENEWAL, "circulacion requisito renovacion"),
    ),
)
SOCIAL = Topic(
    "el Registro Social de Hogares", frozenset({"registro", "social", "hogares"}),
    (SOCIAL_APPLY, SOCIAL_INFO),
    (rule(SOCIAL_APPLY, "sacar", "requisito"), rule(SOCIAL_APPLY, "requisito", "sacar")),
)
POOL = Topic(
    "la Piscina Municipal", frozenset({"piscina", "temperada"}),
    (POOL_HOURS, POOL_ADDRESS, POOL_CLASSES),
    (rule(POOL_HOURS, "horario"), rule(POOL_CLASSES, "taller", "curso"), rule(POOL_CLASSES, "curso")),
)
CULTURE = Topic(
    "el Centro Cultural Chimkowe", frozenset({"chimkowe", "centro", "cultural"}),
    (CULTURE_CLASSES, CULTURE_HOURS),
    (rule(CULTURE_CLASSES, "taller"), rule(CULTURE_HOURS, "horario")),
)
RECYCLING = Topic(
    "reciclaje", frozenset({"reciclaje"}),
    (RECYCLING_CONTACT,),
    (rule(RECYCLING_CONTACT, "contacto", "canales comunicacion equipo"),),
)
HOME = (LICENSE_OVERVIEW, PAY_PERMIT, SOCIAL_APPLY)
CHOICES = {"pago", "ubicacion", "virtual"}


def split_greeting(message: str) -> tuple[str, str]:
    greeting = ""
    while match := GREETING.match(message):
        greeting = "¡Hola! "
        message = message[match.end():].strip()
    return message, greeting


def small_talk(question: str, greeting: str, continuing: bool = False) -> tuple[str, tuple[Option, ...]] | None:
    intent = social_intent(question)
    if intent == "thanks":
        return choice(THANKS_REPLIES), ()
    if intent == "wellbeing":
        if continuing:
            return "Bien, gracias por preguntar.", ()
        return f"{greeting}Bien, gracias por preguntar. ¿En qué te puedo ayudar?", HOME
    if intent == "greeting":
        if continuing:
            return "Aquí estoy.", ()
        return f"{greeting or '¡Hola! '}{choice(GREETING_REPLIES)}", HOME
    if intent == "identity":
        if continuing:
            return "Soy Peñalolín.", ()
        return greeting + choice(IDENTITY_REPLIES), ()
    if intent == "creation":
        return f"{greeting}Soy Peñalolín, el asistente municipal. No tengo una fecha de creación confirmada.", ()
    if intent == "help" or not tokens(question):
        return f"{greeting}{choice(HELP_REPLIES)}", HOME
    words = tokens(question)
    if words == {"costo"}:
        return f"{greeting}¿De qué trámite, servicio o actividad quieres saber el precio?", ()
    if words == {"horario"}:
        return f"{greeting}{choice(HORARIO_REPLIES)}", (POOL_HOURS, CULTURE_HOURS)
    if words == {"ubicacion"}:
        return f"{greeting}{choice(UBICACION_REPLIES)}", (POOL_ADDRESS,)
    if words == {"virtual"}:
        return f"{greeting}{choice(VIRTUAL_REPLIES)}", (PAY_PERMIT, LICENSE_APPOINTMENT)
    if words and words <= INTENT_ONLY:
        return f"{greeting}{choice(INTENT_REPLIES)}", HOME
    return None


def topic_for(words: frozenset[str]) -> Topic | None:
    candidates: list[Topic] = []
    if "licencia" in words and not (words & {"medica", "medico", "laboral", "comercial", "software"}):
        candidates.append(LICENSE)
    if "circulacion" in words or ("permiso" in words and words <= PERMIT.focus | CHOICES):
        candidates.append(PERMIT)
    if {"registro", "social"} <= words:
        candidates.append(SOCIAL)
    if "piscina" in words:
        candidates.append(POOL)
    if "chimkowe" in words:
        candidates.append(CULTURE)
    if "reciclaje" in words:
        candidates.append(RECYCLING)
    return candidates[0] if len(candidates) == 1 else None


def clarify(topic: Topic, words: frozenset[str]) -> str | None:
    if topic is PERMIT and "circulacion" not in words:
        return choice((
            "¿Te refieres al permiso de circulación? Si buscas otro tipo de permiso, dime cuál.",
            "¿Hablamos del permiso de circulación? Si es otro permiso, cuéntame cuál para no confundir la ficha.",
        ))
    if topic is RECYCLING and words <= {"reciclaje", "ubicacion"}:
        return choice((
            "¿Qué material quieres reciclar? Con ese dato puedo buscar un lugar o cómo entregarlo.",
            "¿Qué tipo de reciclaje necesitas? Dime el material y reviso el punto o canal disponible.",
        ))
    if words <= topic.focus or (topic is PERMIT and words <= topic.focus | {"pago", "ubicacion"}):
        return choice((
            f"Te puedo orientar sobre {topic.caption}. ¿Qué necesitas saber?",
            f"Puedo revisar {topic.caption}. ¿Buscas requisitos, horarios, costos o ubicación?",
        ))
    return None


NEARBY_REPLIES = (
    "¿Te refieres a alguna de estas consultas?",
    "Encontré estas opciones cercanas. ¿Alguna responde tu pregunta?",
    "Puede que tu consulta esté relacionada con alguno de estos temas. ¿Cuál te sirve?",
)


def nearby_reply() -> str:
    return choice(NEARBY_REPLIES)


def is_topic_only(question: str, words: frozenset[str]) -> bool:
    return (
        0 < len(words) <= 4
        and not words & INTENT_ONLY
        and not qualifiers(words)
        and not QUERY_MARKERS.intersection(normalize(question).split())
    )


def suggestions(options: tuple[Option, ...], records: dict[str, FAQ]) -> list[dict[str, str]]:
    return [
        {"label": option.label, "question": faq.question}
        for option in options
        if (faq := records.get(option.key)) and faq.reviewed
    ]


def intent_options(words: frozenset[str], records: dict[str, FAQ]) -> tuple[Option, ...]:
    """Fichas revisadas que tratan la intención consultada.

    Sirve para consultas sin tema ("quiero denunciar"): en vez de ofrecer los
    trámites más usados, muestra las fichas que efectivamente hablan de esa
    intención.
    """
    terms: set[str] = set()
    for intent in words:
        terms |= INTENT_TERMS.get(intent, {intent})
    roots = {stem(term) for term in terms}
    found: dict[frozenset[str], FAQ] = {}
    for faq in records.values():
        if not faq.reviewed or faq.sheet != "Revisdas":
            continue
        if not roots & {stem(word) for word in tokens(faq.question)}:
            continue
        found.setdefault(signature(faq.question), faq)
        if len(found) == 3:
            break
    return tuple(Option(faq.row_id, faq.question) for faq in found.values())


def nearby_questions(
    question: str, words: frozenset[str], ranked: list[Match], engine: "Retriever",
    *, topic_only: bool = False,
) -> list[dict[str, str]]:
    """Ofrece preguntas parecidas solo si su título cubre todo lo consultado.

    Antes bastaba con que las palabras aparecieran en cualquier parte del
    cuerpo, lo que ofrecía fichas de otros temas ("interdicción" para una hora
    en el consultorio). Ahora el título debe sostener el tema; una palabra muy
    poco frecuente puede completarse con el cuerpo ("plásticos" en una ficha
    de reciclaje).
    """
    subjects = words - INTENTS - GENERIC_MODIFIERS
    if not subjects or len(subjects) > 4:
        return []
    subject_roots = {stem(subject) for subject in subjects}
    # Los términos poco frecuentes identifican el tema; los frecuentes son
    # contexto ("calle" en "bache en mi calle"). Si no hay ninguno raro, se
    # exigen todos para no ofrecer una ficha de otro tema.
    required = {
        subject for subject in subjects
        if engine.stem_frequency[stem(subject)] <= RARE_FREQUENCY
    } or set(subjects)
    required_roots = {stem(subject) for subject in required}
    asked = qualifiers(words)
    options: dict[frozenset[str], dict[str, str]] = {}
    current = normalize(question)
    for item in ranked:
        faq = item.faq
        title = tokens(faq.question)
        title_roots = {stem(word) for word in title}
        body_roots = {stem(word) for word in tokens(faq.text)}
        if not faq.reviewed or item.score < .45:
            continue
        if topic_only and not subject_roots <= title_roots:
            continue
        if not required_roots <= title_roots | body_roots:
            continue
        # El título debe nombrar al menos un tema consultado. Que solo comparta
        # la intención ("cómo se tramita") no basta: así se ofrecía
        # "interdicción" para una hora en el consultorio.
        if not subject_roots & title_roots:
            continue
        if any(
            stem(subject) not in title_roots
            and engine.stem_frequency[stem(subject)] > RARE_FREQUENCY
            for subject in required
        ):
            # Una palabra común solo puede faltar del título si es el cuerpo
            # quien la menciona de pasada; eso no identifica la ficha.
            continue
        # Para un tema suelto, las condiciones sirven como opciones que el
        # vecino puede elegir. En una consulta concreta, deben coincidir.
        if not topic_only and qualifiers(title) - asked:
            continue
        if normalize(faq.question) == current or len(faq.question) > 140:
            continue
        options.setdefault(signature(faq.question), {"label": faq.question, "question": faq.question})
        if len(options) == 3:
            break
    return list(options.values())
