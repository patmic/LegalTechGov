# ──────────────────────────────────────────────────────────────────────
#  Frontera ontológica — verificación determinista. Código puro:
#  sin IA, sin red, sin estado. Toda propuesta del proponente pasa por
#  V1 (vocabulario cerrado), V2 (evidencia literal) y V3 (compatibilidad
#  procesal). Ninguna salida que falle una verificación es aceptada.
# ──────────────────────────────────────────────────────────────────────
import re, unicodedata

MIN_CITA = 15   # caracteres mínimos de la cita textual

def _norm(s):
    """Normaliza para comparar: sin acentos, espacios colapsados, casefold."""
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().casefold()

def v1_vocabulario(prop, actos_ids):
    acto = prop.get("acto_id")
    ok = acto in actos_ids or acto == "ninguno"
    detalle = ("acto_id «%s» pertenece al vocabulario cerrado de la KB" % acto) if ok \
         else ("acto_id «%s» NO pertenece al vocabulario de la KB" % acto)
    conf = prop.get("confianza")
    if not (isinstance(conf, (int, float)) and 0 <= conf <= 1):
        ok = False
        detalle += "; confianza fuera del rango [0,1]"
    return {"id": "V1", "nombre": "Vocabulario cerrado", "ok": ok, "detalle": detalle}

def v2_evidencia(prop, texto):
    if prop.get("acto_id") == "ninguno":
        return {"id": "V2", "nombre": "Evidencia literal", "ok": None,
                "detalle": "no aplica: el proponente declaró el documento fuera de la frontera (ninguno)"}
    cita = (prop.get("cita_textual") or "").strip()
    if len(cita) < MIN_CITA:
        return {"id": "V2", "nombre": "Evidencia literal", "ok": False,
                "detalle": "cita ausente o menor a %d caracteres" % MIN_CITA}
    ok = _norm(cita) in _norm(texto)
    return {"id": "V2", "nombre": "Evidencia literal", "ok": ok,
            "detalle": "la cita existe verbatim en el documento (comparación normalizada)" if ok
                  else "la cita NO aparece en el documento: evidencia alucinada, propuesta descartada"}

# Actos transversales a cualquier procedimiento (no atados a una regla de término)
ACTOS_GENERICOS = {"act_recepcion", "act_notificacion", "act_archivo", "act_ejecutoria"}

def v3_secuencia(prop, kb, procedimiento_id):
    acto = prop.get("acto_id")
    if acto == "ninguno":
        return {"id": "V3", "nombre": "Compatibilidad procesal", "ok": None,
                "detalle": "no aplica (ninguno)"}
    if not procedimiento_id:
        return {"id": "V3", "nombre": "Compatibilidad procesal", "ok": None,
                "detalle": "no evaluable: sin expediente/procedimiento de contexto"}
    permitidos = set(ACTOS_GENERICOS)
    for r in kb.get("reglas", []):
        if procedimiento_id in r.get("procedimientos", []):
            permitidos.add(r.get("acto_desde")); permitidos.add(r.get("acto_hasta"))
    ok = acto in permitidos
    det = ("«%s» participa en las reglas del procedimiento %s" % (acto, procedimiento_id)) if ok \
     else ("«%s» no participa en ninguna regla del procedimiento %s" % (acto, procedimiento_id))
    return {"id": "V3", "nombre": "Compatibilidad procesal", "ok": ok, "detalle": det}

def frontera(prop, texto, kb, procedimiento_id=""):
    """Aplica V1-V3. Devuelve (verificaciones, aceptada). ok=None cuenta
    como no-aplicable y no bloquea; ok=False bloquea siempre."""
    actos_ids = [a["id"] for a in kb.get("actos", [])]
    checks = [v1_vocabulario(prop, actos_ids),
              v2_evidencia(prop, texto),
              v3_secuencia(prop, kb, procedimiento_id)]
    return checks, all(c["ok"] is not False for c in checks)
