
"""Retrieve an FAQ only when the question and supporting evidence agree."""

import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher

from app.config import settings
from app.services.knowledge import FAQ, normalize

logger = logging.getLogger(__name__)

STOP = set("""
a al algo ante asi como con cual cuales cuando de del donde el ella ellas en es esa ese esto
ha hay la las le les lo los me mi mis o para por porque puedo puede que se si su sus te tu un una
uno y yo ayuda hola favor quiero quisiera saber necesito penalolen chile comuna
tramite tramites tramitar hago hacer realiza realizar puede debo tenga tengo este esta municipal municipalidad encontrar atencion puedo servicio
tiene tienen son ser existe existen podria sabes dime dame
encuentro encuentras encuentran veo ves vemos conozco conoces
cuanto cuanta cuantos cuantas sobre tema temas hijo hija hijos hijas nino nina ninos ninas
actual actuales vigente vigentes municipales comunales vecino vecinos viejo vieja viejos viejas
cuentan

""".split())

SYNONYMS = {
    "papeles": "requisito", "documento": "requisito", "documentos": "requisito", "requisitos": "requisito",
    "pagar": "pago", "cancelo": "pago", "pagos": "pago", "pague": "pago",
    "vale": "costo", "cuesta": "costo", "precio": "costo", "valor": "costo", "costos": "costo",
    "renovar": "renovacion", "renuevo": "renovacion", "renovaciones": "renovacion",
    "agendar": "agenda", "agendo": "agenda", "agendamiento": "agenda", "reservar": "agenda",
    "reserva": "agenda", "cita": "agenda", "horas": "hora", "turno": "hora",
    "horarios": "horario", "abre": "horario", "abren": "horario", "apertura": "horario", "habilita": "horario",
    "licencias": "licencia", "permiso": "permiso", "permisos": "permiso",
    "talleres": "taller", "curso": "taller", "cursos": "taller", "mascotas": "mascota", "multas": "multa",
    "becas": "beca", "subsidios": "subsidio", "bicicletas": "bicicleta", "arboles": "arbol", "reciclar": "reciclaje",
    "esterilizar": "esterilizacion", "castrar": "esterilizacion",
    "ubicado": "ubicacion", "ubicada": "ubicacion",
    "queda": "ubicacion", "quedan": "ubicacion", "llegar": "ubicacion",
    "telefono": "contacto", "telefonos": "contacto", "email": "contacto", "correo": "contacto",
    "correos": "contacto", "contactar": "contacto", "contactarme": "contacto", "contactarte": "contacto",
    "comunicar": "contacto", "comunicarme": "contacto", "comunicarte": "contacto",
    "comunicacion": "contacto", "comunicaciones": "contacto",
    "medios": "canal", "medio": "canal", "canales": "canal", "vias": "canal",
    "muni": "municipalidad", "municipio": "municipalidad",
    "ver": "consulta", "veo": "consulta", "ves": "consulta", "vemos": "consulta",
    "revisar": "consulta", "reviso": "consulta", "revisa": "consulta", "revisan": "consulta",
    "consultar": "consulta", "consulto": "consulta",
    "averiguar": "consulta", "conocer": "consulta", "conozco": "consulta", "conoces": "consulta",
    "postulo": "postulacion", "postular": "postulacion", "postulacion": "postulacion",
    "postulaciones": "postulacion", "postulado": "postulacion", "postule": "postulacion",
    "postula": "postulacion",
    "comunico": "contacto", "comunica": "contacto", "comunican": "contacto",
    "comunicamos": "contacto", "comunicarse": "contacto",
    "sale": "costo", "salen": "costo", "necesita": "requisito", "necesitan": "requisito",
    "retiro": "retirar", "retira": "retirar", "retiran": "retirar",
    "trabaja": "trabajo", "trabajan": "trabajo", "paga": "pago", "pagan": "pago",
    "lavadora": "electrodomestico", "refrigerador": "electrodomestico",
    "refrigeradora": "electrodomestico", "nevera": "electrodomestico",
    "microondas": "electrodomestico", "televisor": "electrodomestico",
    "television": "electrodomestico", "electrodomesticos": "electrodomestico",
    "vence": "vencimiento", "vencen": "vencimiento", "vencido": "vencimiento",
    "vencida": "vencimiento", "vencidos": "vencimiento", "vencidas": "vencimiento",
    "actualizar": "renovacion", "actualiza": "renovacion", "actualizo": "renovacion",
    "actualizacion": "renovacion",
    "arreglar": "reparar", "arreglo": "reparar", "arreglan": "reparar", "arreglaron": "reparar",
    "instagram": "redes", "facebook": "redes", "twitter": "redes", "youtube": "redes",
    "tiktok": "redes", "rrss": "redes", "web": "pagina", "sitio": "pagina",
    "patentar": "patente", "patento": "patente", "patentando": "patente",
    "negocio": "comercial", "negocios": "comercial",
    "pido": "sacar", "pedir": "sacar", "pide": "sacar", "piden": "sacar",
    "solicito": "sacar", "solicita": "sacar", "solicitan": "sacar", "solicitamos": "sacar",
    "obtengo": "sacar", "obtiene": "sacar", "obtienen": "sacar", "obtenemos": "sacar",
    "tramito": "sacar", "tramita": "sacar", "tramitan": "sacar",
    "esterilizo": "esterilizacion", "esteriliza": "esterilizacion", "esterilizan": "esterilizacion",
    "reciclo": "reciclaje", "recicla": "reciclaje", "reciclan": "reciclaje",
    "denuncio": "denunciar", "denuncia": "denunciar", "denuncias": "denunciar", "denuncian": "denunciar",
    "auto": "autos", "autos": "autos", "automovil": "autos", "automoviles": "autos",
    "abandonado": "abandonados", "abandonada": "abandonados", "abandonadas": "abandonados",
    "escombro": "escombros", "cachureo": "cachureos",
    "renuevo": "renovacion", "renueva": "renovacion", "renuevan": "renovacion",
    "extravio": "duplicado", "perdi": "duplicado", "obtener": "sacar", "solicitar": "sacar",
    "primera": "primer", "saco": "sacar", "circulasion": "circulacion",
    "inscribo": "inscripcion", "inscribirme": "inscripcion", "inscribirse": "inscripcion",
    "inscribir": "inscripcion", "inscriben": "inscripcion",
    "patentes": "patente", "vacunas": "vacuna", "vacunacion": "vacuna",
    "consultorio": "cesfam", "consultorios": "cesfam",
    "puntos": "punto", "limpios": "limpio", "limpias": "limpio",
    "gratis": "gratuito", "gratuitos": "gratuito", "gratuitas": "gratuito", "gratuita": "gratuito",
    # "Botar" no es solo retirar: la consulta pide cómo deshacerse del objeto,
    # y la ficha que responde es la de solicitud de retiro.
    "botar": "sacar", "botadero": "sacar", "desechar": "sacar", "desecho": "sacar",
    "trabajar": "trabajo", "trabajos": "trabajo", "empleo": "trabajo", "empleos": "trabajo",
    "oficinas": "oficina", "mujeres": "mujer", "servicios": "servicio",
    "abstengo": "abstener", "abstenerme": "abstener", "abstenerse": "abstener",
    "evito": "exencion", "evitar": "exencion",
    "pega": "trabajo", "pegas": "trabajo",
    "cesante": "cesantia", "cesantes": "cesantia",
    "basura": "residuos", "basuras": "residuos",
}
INTENTS = {
    "requisito", "pago", "costo", "renovacion", "agenda", "horario", "ubicacion", "contacto",
    "duplicado", "vencida", "primer", "presencial", "examen", "tarjeta", "cuota", "traslado", "inscripcion",
    "consulta", "postulacion", "denunciar", "sacar",
}
# Cada intención puede estar expresada con distintas palabras en la ficha.
# Así "qué necesito para renovar" conecta con una ficha que dice "debe
# agendar", sin exigir que repita literalmente "requisito".
INTENT_TERMS = {
    "consulta": {"consulta", "consultar", "revisar", "ver", "conocer"},
    "requisito": {"requisito", "documento", "documentacion", "presentar", "entregar", "llevar",
                  "necesitar", "debe", "debera", "acreditar", "cuenta"},
    "pago": {"pago", "pagar", "pagan", "cobro", "cobranza", "cancelar", "monto"},
    "costo": {"costo", "valor", "precio", "pago", "pagar", "monto"},
    "horario": {"horario", "hora", "abre", "abren", "atencion", "lunes", "viernes", "sabado"},
    "ubicacion": {"ubicacion", "direccion", "queda", "quedan", "ubicado", "llegar", "dependencias"},
    "contacto": {"contacto", "telefono", "correo", "comunicarse", "email", "numeros", "mail"},
    "agenda": {"agenda", "agendar", "hora", "cupos", "reservar", "cita"},
    "renovacion": {"renovacion", "renovar", "actualiza"},
    "inscripcion": {"inscripcion", "inscribir", "postular", "registro"},
    "postulacion": {"postulacion", "postular", "postula", "postulo"},
    "denunciar": {"denunciar", "denuncia", "fiscalizacion", "reclamo"},
    "sacar": {"sacar", "solicitar", "solicitud", "pedir", "obtener", "tramitar", "inscribir", "postular", "retirar"},
}
# Un término que aparece pocas veces en las fichas identifica un tema concreto.
RARE_FREQUENCY = 8
SENSITIVE_CASE = re.compile(
    r"\b(?:estado de (?:mi|la) (?:solicitud|postulacion|causa|expediente|patente|tramite)|"
    r"mi (?:folio|expediente|rut|run)|(?:folio|expediente|causa|patente) (?:nro|numero|\d+)|"
    r"(?:confirmar|confirmame|averigua|revisar) (?:mi|el estado de mi)|"
    r"(?:por que|cuando) (?:me (?:rechazaron|responden|pagaran|depositan)|"
    r"(?:rechazaron|responden|pagan) mi))\b"
)
URL_WORDS = re.compile(r"\b(?:en linea|por internet|online|on line)\b")


def tokens(value: str) -> frozenset[str]:
    text = URL_WORDS.sub(" virtual ", normalize(value))
    text = re.sub(r"\b(?:soy de|vengo de|vivo en|resido en) otra comuna\b", "otra comuna", text)
    text = re.sub(r"\bir a (?=(?:(?:una?|la|las|los) )?ferias?\b)", "asistir a ", text)
    text = re.sub(r"\bferias? laborales?\b", "feria laboral", text)
    text = re.sub(r"\b(?:rsh|registro social)\b(?! de hogares)", "registro social de hogares", text)
    text = re.sub(r"\bpermiso (?:del? )?(?:auto|vehiculo|automovil)\b", "permiso circulacion", text)
    text = re.sub(r"\b(?:carnet|carne|licencia) (?:para|de) (?:manejar|conducir)\b", "licencia conducir", text)
    text = re.sub(r"\bpiscina (?:temperada municipal|temperada|municipal)\b", "piscina temperada", text)
    text = re.sub(r"\b(?:cual es la direccion|donde esta|como llego)\b", "ubicacion", text)
    text = re.sub(r"\b(?:que debo llevar|que tengo que llevar|que necesito para)\b", "requisito", text)
    text = re.sub(r"\b(?:cuando abre[n]? (?:la agenda|las horas)|cuando se habilita la agenda)\b",
                  "horario agenda hora", text)
    text = re.sub(r"\ba que hora(?:s)? (?:abre|abren|atiende|atienden|funciona|funcionan|empieza|empiezan)\b",
                  "horario", text)
    text = re.sub(r"\bred(?:es)? sociales?\b", "redes sociales", text)
    text = re.sub(r"\b(?:instagram|facebook|twitter|youtube|tiktok|rrss)\b", "redes sociales", text)
    text = re.sub(r"\badultos? mayores?\b", "personas mayores", text)
    # "Cerrar la patente" es el término del giro; "cerrar una calle" no.
    text = re.sub(
        r"\b(?:cerrar|cierra|cierro|cierran|cierre) (?:mi |la |el |de la |de mi )?patente\b",
        "termino patente", text,
    )
    # "Abrir una patente" significa obtenerla, no abrir un local.
    text = re.sub(
        r"\b(?:abrir|abro|abre|abren) (?:mi |una |la |el |de )?patente\b",
        "sacar patente", text,
    )
    text = re.sub(r"\bley de (?:la )?transparencia\b", "transparencia", text)
    text = re.sub(
        r"\b(?:roto|rota|rotos|rotas|quebrad[oa]s?|dañad[oa]s?|averiad[oa]s?|deteriorad[oa]s?)\b",
        "mal estado", text,
    )
    # Los sinónimos se aplican antes de descartar palabras vacías para que
    # "muni", "municipio" o "web" no sobrevivan como términos de búsqueda.
    return frozenset(
        term for word in text.split()
        if (term := SYNONYMS.get(word, word)) not in STOP
    )


def one_edit(first: str, second: str) -> bool:
    if len(first) == len(second):
        positions = [i for i, (left, right) in enumerate(zip(first, second)) if left != right]
        if len(positions) == 1:
            return True
        if len(positions) == 2:
            a, b = positions
            return b == a + 1 and first[a] == second[b] and first[b] == second[a]
        return False
    shorter, longer = sorted((first, second), key=len)
    if len(longer) - len(shorter) != 1:
        return False
    offset = next((i for i, (a, b) in enumerate(zip(shorter, longer)) if a != b), len(shorter))
    return shorter[offset:] == longer[offset + 1:]


# Raíces aproximadas del español. No se usa un lematizador externo: basta con
# unir inflexiones frecuentes (pago/pagar, patente/patentes, reciclaje/reciclar)
# para que una paráfrasis no dependa de una lista cerrada de sinónimos.
STEM_SUFFIXES = (
    "amientos", "imientos", "amiento", "imiento", "aciones", "uciones",
    "aciones", "acion", "uciones", "ucion", "encias", "encia", "ancias",
    "ancia", "idades", "idad", "mente", "adores", "adoras", "antes",
    "ando", "iendo", "ados", "adas", "idos", "idas", "ajes", "aje",
    "ado", "ada", "ido", "ida", "ciones", "cion", "siones", "sion",
    "es", "as", "os", "ar", "er", "ir", "o", "a", "e", "s",
)


def stem(word: str) -> str:
    """Reduce una palabra a una raíz estable para comparar inflexiones."""
    for suffix in STEM_SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


# Condiciones que cambian el sentido de una ficha. Si la ficha las menciona y
# la consulta no, la ficha es más específica que lo preguntado y no debe
# presentarse como respuesta directa. Ejemplo: "¿Puedo abstenerme de pagar
# aseo?" no responde "¿cómo pago el aseo?".
QUALIFIERS = {
    "abstencion": ({"abstener", "abstencion", "exencion", "eximir", "exento", "exenta", "evitar"},),
    "descuento": ({"descuento", "descontar", "rebaja", "rebajar"},),
    "duplicado": ({"duplicado", "duplicar", "extravio", "perder", "perdi", "reposicion"},),
    "prescripcion": ({"prescripcion", "prescribir"},),
    "error": ({"error", "erroneo", "indebido"},),
    "deuda": ({"deuda", "deudas", "deudor", "moroso", "morosidad"},),
    "contacto": ({"contacto", "telefono", "correo", "email", "mail", "whatsapp"},),
    "duracion": ({"duracion", "vigencia", "vence", "vencimiento", "tiempo", "plazo", "demora"},),
    "fecha": ({"fecha", "fechas", "calendario"},),
    "datos_personales": ({"datos"}, {"personales"}),
    "anticipada": ({"anticipada", "anticipado", "anticipar"},),
    "termino": ({"termino", "terminar", "cese"},),
    "profesional": ({"profesional"},),
    "alcohol": ({"alcohol"},),
}
QUESTION_MARKERS = frozenset({"donde", "cuando", "cuanto", "cuanta", "cuantos", "cuantas"})
# Palabras que acompañan a cualquier tema y no lo identifican por sí solas.
GENERIC_MODIFIERS = frozenset({"virtual", "gratuito", "vencimiento", "conducir"})
# Palabras que forman el marco de la pregunta (por ejemplo, "por qué se
# tardan tanto") y no distinguen el trámite. Se excluyen solo al comparar los
# temas de la consulta y el título; siguen participando en el puntaje léxico.
QUERY_FRAME_TERMS = frozenset({
    "desde", "tanto", "mucho", "muchos", "tardan", "tardaron", "tardarse",
    "demoran", "demoraron", "demora", "demoras", "retraso", "retrasos",
    "retrasan", "retrasaron", "llegan", "llegaron", "llegar",
})
# Grupos de vocabulario afín. Si la consulta usa una palabra del grupo, las
# demás sirven para encontrar la ficha aunque el vecino no las escriba. Es una
# expansión semántica local: funciona sin depender de un servicio externo.
TOPIC_GROUPS = (
    frozenset({"trabajo", "empleo", "cesantia", "desempleo", "laboral", "omil",
               "postulacion", "curriculum"}),
    frozenset({"ruido", "molestos", "musica", "convivencia", "denunciar",
               "fiscalizacion", "decibeles", "vecinos"}),
    frozenset({"vereda", "calzada", "bache", "reparar", "arreglos", "obras",
               "inundan", "calle"}),
    frozenset({"comercial", "patente", "negocio", "local", "emprendimiento",
               "funcionamiento", "alimentos"}),
    frozenset({"luz", "electrico", "alumbrado", "enel", "poste", "alcantarilla", "agua"}),
    frozenset({"ropa", "donar", "entregar", "elementos", "reutilizar",
               "juguetes", "muebles"}),
    frozenset({"mascota", "perro", "gato", "tenencia"}),
    frozenset({"esterilizacion", "castrar", "castracion"}),
    frozenset({"residuos", "escombros", "cachureos", "reciclaje", "retirar"}),
    frozenset({"arbol", "arbolado", "poda", "tala", "verdes"}),
    frozenset({"beca", "beneficio", "educacion", "estudiar"}),
    frozenset({"piscina", "temperada", "natacion", "deporte"}),
    frozenset({"cesfam", "consultorio", "salud", "medico"}),
    frozenset({"multa", "tag", "transito", "vehiculo", "deudores"}),
)
# Algunas palabras adquieren un significado más específico al aparecer juntas.
# Estas reglas amplían el tema compuesto, sin fijar una única pregunta ni una
# respuesta: el ranking aún exige evidencia en una ficha municipal.
CONTEXTUAL_TOPIC_EXPANSIONS = (
    (
        frozenset({"discapacidad", "dependencia"}),
        frozenset({"beneficio", "ayuda", "apoyo", "subsidio", "vivienda", "habitacional", "postular"}),
        frozenset({"subsidio", "vivienda", "habitacional", "minvu"}),
    ),
)


def topic_expansion(words: frozenset[str], frequency: Counter | None = None) -> frozenset[str]:
    """Términos afines que la consulta no nombró, para ampliar la búsqueda.

    Si la consulta toca varios grupos, se queda con el más específico (el que
    contiene la palabra más rara). Así "mi perro se murió en la calle" busca
    fichas de mascotas, no de arreglo de calles.
    """
    roots = {stem(word) for word in words}
    for subjects, context, expansion in CONTEXTUAL_TOPIC_EXPANSIONS:
        subject_roots = {stem(word) for word in subjects}
        context_roots = {stem(word) for word in context}
        if roots & subject_roots and roots & context_roots:
            return expansion
    total = sum(frequency.values()) if frequency else 0
    matched: list[tuple[float, frozenset[str]]] = []
    for group in TOPIC_GROUPS:
        hits = roots & {stem(word) for word in group}
        if not hits:
            continue
        if frequency:
            rarity = max(
                math.log((total + 1) / (frequency[hit] + 1)) for hit in hits
            )
        else:
            rarity = float(len(hits))
        matched.append((rarity, group))
    if not matched:
        return frozenset()
    matched.sort(key=lambda item: item[0], reverse=True)
    best = matched[0][0]
    terms: set[str] = set()
    for rarity, group in matched:
        # Una consulta puede combinar dos materias cercanas (por ejemplo,
        # "beneficios" y "discapacidad"). Se conservan los grupos con una
        # señal comparable; los temas accesorios mucho más comunes, como
        # "calle" en una consulta sobre mascotas, siguen fuera.
        if rarity < best * .8:
            break
        terms |= group
    return frozenset(terms)
# Marcadores que convierten un tema suelto en una consulta ("¿qué becas hay?").
QUERY_MARKERS = frozenset({
    "que", "cual", "cuales", "donde", "cuando", "cuanto", "cuanta", "cuantos",
    "cuantas", "como", "quien", "quienes", "hay", "quiero", "necesito", "deseo",
    "busco", "puedo", "podria", "debo", "sirve", "existe", "existen", "por", "porque",
})


def qualifiers(words: frozenset[str]) -> frozenset[str]:
    roots = {stem(word) for word in words}
    return frozenset(
        name for name, groups in QUALIFIERS.items()
        if all({stem(term) for term in group} & roots for group in groups)
    )


def signature(question: str) -> frozenset[str]:
    """Identifica la misma pregunta aunque cambie el tiempo verbal o el plural.

    Conserva además "dónde/cuándo/cuánto", que distinguen fichas con la misma
    materia pero distinta intención (por ejemplo, dónde vs. cuándo postular).
    """
    key = normalize(question)
    return tokens(question) | (frozenset(key.split()) & QUESTION_MARKERS)


@dataclass(frozen=True)
class Match:
    faq: FAQ
    score: float
    method: str
    eligible: bool
    title_hits: int = 0
    similarity: float = 0.0


def vector_scores(query: str, revision: str) -> dict[str, float]:
    if not settings.semantic_search:
        return {}
    try:
        from app.services.vector_store import embed, get_collection

        collection = get_collection(revision)
        metadata = collection.metadata or {}
        if metadata.get("faq_revision") != revision or metadata.get("embedding_model") != settings.embedding_model:
            return {}
        count = min(settings.top_k, collection.count())
        if not count:
            return {}
        result = collection.query(query_embeddings=embed([query]), n_results=count)
        return {
            key: max(0.0, min(1.0, 1.0 - distance))
            for key, distance in zip(result["ids"][0], result["distances"][0])
        }
    except Exception:
        logger.warning("Índice semántico no disponible. Se aplica búsqueda léxica.", exc_info=True)
        return {}


class Retriever:
    def __init__(self, faqs: tuple[FAQ, ...], revision: str) -> None:
        self.revision = revision
        self.faqs = {faq.key: faq for faq in faqs}
        self.index = tuple(
            (
                faq, normalize(faq.question), tokens(faq.question),
                tokens(faq.tags), tokens(faq.text),
            )
            for faq in faqs
        )
        self.exact_questions: dict[str, list[FAQ]] = {}
        for faq, key, _, _, _ in self.index:
            self.exact_questions.setdefault(key, []).append(faq)
        self.title_stems = tuple(frozenset(stem(word) for word in row[2]) for row in self.index)
        self.body_stems = tuple(frozenset(stem(word) for word in row[4]) for row in self.index)
        self.title_qualifiers = tuple(qualifiers(row[2]) for row in self.index)
        self.frequency = Counter(word for _, _, words, _, _ in self.index for word in words)
        self.stem_frequency = Counter(stem(word) for word in self.frequency.elements())
        vocabulary: dict[int, list[str]] = {}
        for word in self.frequency:
            if len(word) >= 5 and word.isalpha():
                vocabulary.setdefault(len(word), []).append(word)
        self.vocabulary = vocabulary

    def correct_keywords(self, words: frozenset[str]) -> frozenset[str]:
        corrected = set(words)
        for word in words:
            uses = self.frequency[word]
            if uses > 1 or len(word) < 5 or not word.isalpha():
                continue
            candidates = [
                term for length in (len(word) - 1, len(word), len(word) + 1)
                for term in self.vocabulary.get(length, ())
                if one_edit(word, term)
                and (not uses or (self.frequency[term] >= 4 and sorted(term) == sorted(word)))
            ]
            if len(candidates) == 1:
                corrected.remove(word)
                corrected.add(candidates[0])
        return frozenset(corrected)

    def rank(self, message: str, learned: dict[str, float]) -> list[Match]:
        query = normalize(message)
        exact = [
            Match(faq, 1.0, "exacta", True)
            for faq in self.exact_questions.get(query, ())
        ]
        if exact:
            return sorted(exact, key=lambda result: not result.faq.reviewed)
        raw_words = tokens(message)
        words = self.correct_keywords(raw_words)
        typo = words != raw_words
        if not words:
            return []
        weight = {word: 1 / (1 + self.stem_frequency[stem(word)]) ** 0.25 for word in words}
        total = sum(weight.values())
        ranked: list[Match] = []
        intents = words & INTENTS
        # "Virtual"/"en línea" describe la modalidad, no el tema. Si se cuenta
        # como tema, "permiso online" parece identificar la ficha de permiso de
        # circulación y se pierde la aclaración de que "permiso" es ambiguo.
        subjects = words - INTENTS - GENERIC_MODIFIERS - QUERY_FRAME_TERMS
        query_qualifiers = qualifiers(words)
        query_markers = frozenset(normalize(message).split()) & QUERY_MARKERS
        distinctive = (
            len(subjects) == 1 and bool(intents)
            and self.stem_frequency[stem(next(iter(subjects)))] <= 15
        )
        # Cuántas fichas contienen todos los temas juntos. Una combinación que
        # aparece en pocas fichas es tan identificadora como una palabra rara.
        subject_titles = 0
        if 2 <= len(subjects) <= 4:
            subject_titles = sum(
                1 for position, (_, _, title, _, _) in enumerate(self.index)
                if all(term in title or stem(term) in self.title_stems[position] for term in subjects)
            )
        for position, (faq, question, title, tags, body) in enumerate(self.index):
            title_stems = self.title_stems[position]
            body_stems = self.body_stems[position]
            text = title | body
            text_stems = title_stems | body_stems
            common = {word for word in words if word in title or stem(word) in title_stems}
            covered = {word for word in words if word in text or stem(word) in text_stems}
            if not common and not covered:
                continue
            # La intención puede estar en el cuerpo con otras palabras: una
            # ficha que dice "debe agendar" cubre la intención "requisito".
            covered |= {
                intent for intent in intents
                if any(term in text or stem(term) in text_stems for term in INTENT_TERMS.get(intent, {intent}))
            }
            coverage = sum(weight[word] for word in sorted(covered)) / total
            precision = len(common) / len(title) if title else 0
            tag_coverage = len((words - covered) & tags) / len(words)
            score = min(1.0, 0.67 * coverage + 0.33 * precision + 0.04 * tag_coverage)
            # La misma pregunta puede escribirse con otro plural o infinitivo:
            # "patentes comerciales" y "patente comercial" son equivalentes.
            equivalent = len(words) >= 2 and len(words) == len(title) and common == words
            intents_covered = intents <= covered
            intents_in_title = all(intent in title or stem(intent) in title_stems for intent in intents)
            # Pregunta enfocada: la ficha no agrega ningún tema que el vecino no
            # haya nombrado. "¿Qué becas hay en la muni?" identifica la ficha
            # "¿Cuáles son las becas municipales?"; "piscina" a secas no, porque
            # todas las fichas agregan "temperada".
            title_subjects = title - INTENTS - GENERIC_MODIFIERS - QUERY_FRAME_TERMS
            focused = (
                faq.reviewed and bool(subjects) and bool(query_markers or intents)
                and {stem(subject) for subject in title_subjects} == {stem(subject) for subject in subjects}
                and intents_in_title and score >= .55
            )
            # Solo una ficha revisada puede sostener una respuesta directa. Una
            # ficha histórica se ofrece únicamente ante una coincidencia exacta.
            independent = (
                faq.reviewed and len(subjects) >= 2 and len(common - INTENTS) >= 2
                and coverage >= .74 and intents_in_title and precision >= .43
            )
            keyword_match = faq.reviewed and distinctive and common == words and score >= .76
            learned_match = faq.reviewed and independent and score >= .68 and learned.get(faq.key, 0) >= .58
            # Consulta amplia ("la muni tiene redes sociales"): al menos dos
            # temas concretos de la consulta están en la ficha. La combinación
            # debe ser poco frecuente, aunque cada palabra por separado no lo
            # sea (por ejemplo "multa" + "tag").
            subject_match = (
                faq.reviewed and 2 <= len(subjects) <= 4
                and all(subject in title or stem(subject) in title_stems for subject in subjects)
                and intents_covered
                and (
                    subject_titles <= 4
                    or all(self.stem_frequency[stem(subject)] <= RARE_FREQUENCY for subject in subjects)
                )
                and score >= .45
            )
            eligible = (
                equivalent or keyword_match or (independent and score >= .72)
                or learned_match or subject_match or focused
            )
            method = (
                "equivalente" if equivalent else
                "palabras_clave" if keyword_match else
                "tema" if subject_match else
                "foco" if focused else
                "similar"
            )
            # Último recurso léxico: todos los temas de la consulta aparecen en
            # el título o en el cuerpo de la ficha, al menos dos están en el
            # título y la intención también está cubierta. Esto conecta
            # "cómo veo mis multas de TAG" con una ficha que dice "consultar
            # si posee multas de TAG", sin aceptar coincidencias parciales.
            body_match = (
                not eligible and faq.reviewed
                and (2 <= len(subjects) <= 5 or (len(subjects) == 1 and len(intents) >= 2))
                and all(subject in text or stem(subject) in text_stems for subject in subjects)
                and sum(
                    1 for subject in subjects
                    if subject in title or stem(subject) in title_stems
                ) >= min(2, len(subjects))
                and intents_covered
                and coverage >= .74
                and score >= .55
            )
            if body_match:
                eligible = True
                method = "concepto"
            if learned_match and score < .72:
                method = "aprendida"
            if typo and eligible:
                method = "difusa"
            # Una ficha que agrega una condición no mencionada (abstención,
            # descuento, error, correo, etc.) no responde la consulta general.
            if self.title_qualifiers[position] - query_qualifiers:
                eligible = False
                method = "similar"
            title_hits = sum(
                1 for subject in subjects
                if subject in title or stem(subject) in title_stems
            )
            similarity = SequenceMatcher(None, query, question, autojunk=False).ratio()
            ranked.append(Match(faq, score, method, eligible, title_hits, similarity))
        semantic = vector_scores(message, self.revision) if any(match.eligible for match in ranked) else {}
        ranked.sort(key=lambda match: (
            match.eligible,
            match.score + .035 * match.faq.reviewed + .04 * semantic.get(match.faq.key, 0)
            + .045 * learned.get(match.faq.key, 0) + .02 * match.similarity,
            match.faq.reviewed,
        ), reverse=True)
        return ranked


def same_answer(first: FAQ, second: FAQ) -> bool:
    if first.revision == second.revision:
        return True
    first_text, second_text = normalize(first.text), normalize(second.text)
    if first.links != second.links or re.findall(r"\d+", first_text) != re.findall(r"\d+", second_text):
        return False
    return SequenceMatcher(None, first_text, second_text, autojunk=False).ratio() >= .91


def confident_match(ranked: list[Match]) -> Match | None:
    if not ranked or not ranked[0].eligible:
        return None
    top = ranked[0]
    close = [
        match for match in ranked
        if match.eligible and match.faq.reviewed == top.faq.reviewed
        and round(abs(top.score - match.score), 3) <= .04
    ]
    if not close:
        return top
    exact = [match for match in close if match.method == "exacta"]
    if exact:
        best_exact = max(exact, key=lambda match: (match.similarity, match.score))
        if any(
            other.faq.key != best_exact.faq.key and not same_answer(best_exact.faq, other.faq)
            for other in exact
        ):
            # Dos fichas con la misma pregunta y respuestas distintas: no se
            # puede afirmar una sin ocultar la otra.
            return None
        return best_exact
    # La ficha que cubre más temas en su título y se parece más a la consulta
    # es la más específica. El desempate final prefiere el título más breve,
    # que evita agregar condiciones no preguntadas.
    best = max(
        close,
        key=lambda match: (
            match.title_hits, match.similarity,
            -len(tokens(match.faq.question)), match.score,
        ),
    )
    best_signature = signature(best.faq.question)
    for other in close:
        if other.faq.key == best.faq.key:
            continue
        if other.title_hits < best.title_hits:
            # La mejor ficha cubre más temas de la consulta en su título.
            continue
        if signature(other.faq.question) == best_signature:
            # Variantes oficiales de la misma pregunta normalizada (plural,
            # infinitivo, "en Peñalolén"). Cualquiera de sus respuestas es
            # válida; se conserva la más parecida al texto del vecino.
            continue
        if other.title_hits > best.title_hits:
            return None
        if same_answer(best.faq, other.faq):
            continue
        if best.method == "exacta" and other.method != "exacta":
            continue
        if best.method == "equivalente" and other.method == "similar":
            continue
        # Si la mejor ficha es claramente más parecida a la consulta, se elige;
        # si están empatadas y responden cosas distintas, se ofrecen opciones.
        if best.similarity >= other.similarity + .05:
            continue
        return None
    return best
