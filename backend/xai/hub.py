# ──────────────────────────────────────────────────────────────────────
#  Hub XAI — orquestador determinista (código, no IA).
#  1. Garantiza el encuadre jurídico declarativo (/data/encuadre/*.md):
#     los .md derivados de la KB se regeneran cuando la KB cambia
#     (cogep_kb.json es la ÚNICA fuente de verdad del dominio).
#  2. Invoca al proponente (adapter) y somete TODA propuesta a la
#     frontera (verify V1-V3). Lo rechazado cae al matcher léxico.
#  3. Solo lo aceptado llega al agente explicador; la traza simbólica
#     acompaña siempre a la redacción.
#  4. Asienta cada corrida en la bitácora hash-encadenada del proyecto
#     (config_hash del encuadre + kb_hash + modelo).
# ──────────────────────────────────────────────────────────────────────
import hashlib
from pathlib import Path
from . import adapter, verify

MAX_CHARS = 12000                       # tope de texto enviado al proponente
GEN_MARK  = "<!-- GENERADO desde cogep_kb.json"
MD_SYSTEM = ("clasificador.md", "politica_frontera.md",
             "actos_procesales.md", "requisitos_legales.md")

def _sha_text(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

# ── 1 · Encuadre jurídico declarativo ────────────────────────────────
def ensure_encuadre(enc_dir, kb, kb_hash):
    """(Re)genera las proyecciones .md derivadas de la KB cuando faltan o
    la KB cambió. Los .md manuales (política y agentes) nunca se tocan."""
    enc_dir = Path(enc_dir); enc_dir.mkdir(parents=True, exist_ok=True)
    mark = "%s · kb_hash=%s · NO EDITAR A MANO -->" % (GEN_MARK, kb_hash)

    p = enc_dir / "actos_procesales.md"
    if not p.exists() or mark not in p.read_text(encoding="utf-8", errors="replace"):
        L = [mark, "", "# Vocabulario cerrado: actos procesales COGEP", "",
             "`acto_id` admite ÚNICAMENTE los valores siguientes, más `ninguno`",
             "(documento que no corresponde a ningún acto de esta lista).", ""]
        for a in kb.get("actos", []):
            L.append("## `%s` — %s" % (a["id"], a.get("nombre", "")))
            if a.get("articulo"):
                L.append("- Base legal: %s" % a["articulo"])
            if a.get("keywords"):
                L.append("- Indicios léxicos habituales: %s" % ", ".join(a["keywords"]))
            L.append("")
        p.write_text("\n".join(L), encoding="utf-8")

    p = enc_dir / "requisitos_legales.md"
    if not p.exists() or mark not in p.read_text(encoding="utf-8", errors="replace"):
        L = [mark, "", "# Requisitos y términos legales por acto (COGEP)", ""]
        for a in kb.get("actos", []):
            reqs = a.get("requisitos") or []
            if not reqs:
                continue
            L.append("## `%s` — %s" % (a["id"], a.get("nombre", "")))
            for q in reqs:
                L.append("- [%s] %s (%s)" % (q.get("severidad", ""),
                                             q.get("descripcion", ""), q.get("articulo", "")))
            L.append("")
        L.append("## Términos entre actos (reglas del razonador)")
        for r in kb.get("reglas", []):
            L.append("- %s: %s → %s · %s días de término (%s) · procedimientos: %s"
                     % (r.get("id"), r.get("acto_desde"), r.get("acto_hasta"),
                        r.get("termino_dias", "?"), r.get("articulo", ""),
                        ", ".join(r.get("procedimientos", []))))
        p.write_text("\n".join(L), encoding="utf-8")

def _md_inventory(enc_dir):
    inv = []
    for name in MD_SYSTEM + ("explicador.md", "redactor_providencia.md"):
        f = Path(enc_dir) / name
        if f.exists():
            txt = f.read_text(encoding="utf-8", errors="replace")
            inv.append({"file": name, "sha256": _sha_text(txt),
                        "origen": "generado (KB)" if txt.startswith(GEN_MARK) else "manual"})
    return inv

def _system_prompt(enc_dir):
    parts = []
    for name in MD_SYSTEM:
        f = Path(enc_dir) / name
        if f.exists():
            parts.append("<!-- ARCHIVO: %s -->\n%s"
                         % (name, f.read_text(encoding="utf-8", errors="replace")))
    return "\n\n".join(parts)

# ── 2 · Estado del componente ────────────────────────────────────────
def estado(enc_dir, kb, kb_hash):
    ensure_encuadre(enc_dir, kb, kb_hash)
    inv = _md_inventory(enc_dir)
    cfg = _sha_text("".join(i["sha256"] for i in inv) + kb_hash)
    return {"componente": "XAI · Frontera Ontológica v1.0",
            "api_key": adapter.api_key_present(),
            "modelo": adapter.model_id(),
            "encuadre": inv, "config_hash": cfg, "kb_hash": kb_hash,
            "verificadores": [
                "V1 vocabulario cerrado (actos de cogep_kb.json + ninguno)",
                "V2 evidencia literal (la cita debe existir verbatim en el documento)",
                "V3 compatibilidad procesal (el acto participa en las reglas del procedimiento)"],
            "garantia": ("Ninguna salida fuera de la frontera ontológica es aceptada "
                         "(por construcción). El error de clasificación dentro del "
                         "vocabulario se mide con F1/kappa contra el gold standard; "
                         "no se promete su eliminación.")}

# ── 3 · Explicación de plantilla (siempre disponible, determinista) ──
def _plantilla(acto_final, fuente, checks, veredicto, prop, kb):
    nom = {a["id"]: a.get("nombre", a["id"]) for a in kb.get("actos", [])}
    L = []
    if veredicto == "ACEPTADO" and prop:
        if prop.get("acto_id") == "ninguno":
            L.append("El proponente declaró el documento FUERA de la frontera ontológica "
                     "(no corresponde a ningún acto procesal de la KB) y la frontera lo admitió.")
        else:
            L.append("Acto procesal identificado: %s (`%s`), confianza declarada %s."
                     % (nom.get(prop["acto_id"], prop["acto_id"]), prop["acto_id"],
                        prop.get("confianza")))
            if prop.get("cita_textual"):
                L.append("Evidencia textual verificada: «%s»" % prop["cita_textual"][:220])
    elif veredicto == "RECHAZADO":
        malos = [c for c in checks if c["ok"] is False]
        L.append("La frontera ontológica RECHAZÓ la propuesta del modelo: "
                 + "; ".join("%s — %s" % (c["id"], c["detalle"]) for c in malos) + ".")
    elif veredicto == "SIN_PROPONENTE":
        L.append("No hubo propuesta del modelo, así que la clasificación la resolvió "
                 "el matcher léxico determinista. La frontera no tuvo nada que verificar: "
                 "V1-V3 solo se aplican sobre una propuesta del proponente.")
    if fuente == "keywords" and acto_final:
        L.append("Resultado de respaldo (matcher léxico determinista): %s (`%s`)."
                 % (nom.get(acto_final["acto_id"], acto_final["acto_id"]),
                    acto_final["acto_id"]))
    if fuente is None and veredicto != "ACEPTADO":
        L.append("Ningún mecanismo identificó un acto procesal: resultado «ninguno».")
    for c in checks:
        sym = "OK" if c["ok"] else ("n/a" if c["ok"] is None else "FALLA")
        L.append("%s [%s] %s" % (c["id"], sym, c["detalle"]))
    return "\n".join(L)

# ── 4 · Clasificación completa ───────────────────────────────────────
def clasificar(texto, kb, kb_hash, enc_dir, procedimiento_id="", deps=None, redactar=True):
    deps = deps or {}
    ensure_encuadre(enc_dir, kb, kb_hash)
    est = estado(enc_dir, kb, kb_hash)
    texto_env = texto[:MAX_CHARS]
    truncado = len(texto) > MAX_CHARS
    nom = {a["id"]: a.get("nombre", a["id"]) for a in kb.get("actos", [])}

    prop, error_api, checks = None, "", []
    veredicto, acto_final, fuente = "SIN_PROPONENTE", None, None

    if not adapter.api_key_present():
        error_api = ("ANTHROPIC_API_KEY no está configurada en el contenedor: "
                     "el componente opera en modo fallback simbólico.")
    else:
        try:
            prop = adapter.proponer_acto(_system_prompt(enc_dir), texto_env,
                                         [a["id"] for a in kb.get("actos", [])])
            checks, ok = verify.frontera(prop, texto_env, kb, procedimiento_id)
            veredicto = "ACEPTADO" if ok else "RECHAZADO"
        except Exception as e:
            error_api, prop = str(e)[:300], None

    if veredicto == "ACEPTADO" and prop and prop.get("acto_id") != "ninguno":
        aid = prop["acto_id"]
        acto_final = {"acto_id": aid, "nombre": nom.get(aid),
                      "articulo": next((a.get("articulo", "") for a in kb.get("actos", [])
                                        if a["id"] == aid), "")}
        fuente = "xai"
    elif veredicto == "ACEPTADO":
        fuente = "xai"                                     # «ninguno» validado
    else:                                                  # RECHAZADO o SIN_PROPONENTE
        mk = deps.get("match_acto")
        acto = mk(texto_env) if mk else None
        if acto:
            acto_final = {"acto_id": acto["id"], "nombre": acto.get("nombre"),
                          "articulo": acto.get("articulo", "")}
            fuente = "keywords"

    explic = _plantilla(acto_final, fuente, checks, veredicto, prop, kb)
    explic_fuente = "plantilla determinista"
    if redactar and veredicto == "ACEPTADO" and adapter.api_key_present():
        try:
            f = Path(enc_dir) / "explicador.md"
            sys_md = f.read_text(encoding="utf-8", errors="replace") if f.exists() else ""
            traza = {"propuesta": prop, "verificaciones": checks, "veredicto": veredicto,
                     "acto_final": acto_final, "procedimiento": procedimiento_id}
            texto_exp = adapter.redactar_explicacion(sys_md, traza)
            if texto_exp:
                explic = (texto_exp + "\n\n--- Traza simbólica (fuente de verdad) ---\n" + explic)
                explic_fuente = "agente explicador (sobre traza validada)"
        except Exception:
            pass                                           # la plantilla ya cubre

    out = {"modo": "xai" if prop else "fallback",
           "veredicto": veredicto, "propuesta": prop, "verificaciones": checks,
           "acto_final": acto_final, "fuente_acto": fuente,
           "procedimiento_contexto": procedimiento_id or None,
           "explicacion": explic, "explicacion_fuente": explic_fuente,
           "truncado": truncado, "error_api": error_api or None,
           "config": {"modelo": est["modelo"], "api_key": est["api_key"],
                      "config_hash": est["config_hash"], "kb_hash": kb_hash,
                      "encuadre": est["encuadre"]},
           "motor": ("XAI · Frontera Ontológica v1.0 — proponente LLM restringido por la "
                     "ontología COGEP; verificación determinista V1-V3; cero salidas "
                     "aceptadas fuera de la frontera (por construcción)")}
    bit = deps.get("bitacora")
    if bit:
        try:
            bit(actor="sistema/xai", accion="clasificacion_xai",
                detalle=("veredicto=%s acto=%s fuente=%s modelo=%s config=%s kb=%s"
                         % (veredicto, (acto_final or {}).get("acto_id", "ninguno"),
                            fuente or "n/a", est["modelo"],
                            est["config_hash"][:12], kb_hash[:12])),
                refs=["/api/xai/clasificar"], tipo="sistema")
        except Exception:
            pass
    return out
