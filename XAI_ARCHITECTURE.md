# XAI · Frontera Ontológica — Arquitectura y funcionalidad

Componente neuro-simbólico del validador MALTG, acoplado al **módulo 06
(Workflow · Flujo procesal COGEP)**. Un proponente LLM (vía API, **sin
entrenamiento ni fine-tuning**) sugiere la clasificación de un acto procesal;
una **frontera ontológica determinista** construida sobre `cogep_kb.json` la
verifica o la rechaza; y toda decisión queda trazada en la bitácora
hash-encadenada del proyecto.

## 1. Principio y claim verificable

- **Lo que la frontera garantiza por construcción:** ninguna salida aceptada
  está fuera del vocabulario de la ontología, carece de evidencia textual
  verificable o contradice la secuencia procesal. Es decir: **cero
  alucinación ontológica en la salida aceptada**.
- **Lo que no promete:** la eliminación del error de clasificación *dentro*
  del vocabulario válido. Ese error se mide con F1/kappa contra el gold
  standard (que debe ser humano; el actual es simulado).

El endpoint `/api/xai/estado` publica esta garantía textualmente para que la
demo no sobrevenda.

## 2. Diagrama

```
                 ┌─────────────────────────────────────────┐
                 │ ENCUADRE JURÍDICO DECLARATIVO (.md)     │
                 │ /data/encuadre/                         │
                 │  clasificador.md        (manual)        │
                 │  politica_frontera.md   (manual)        │
                 │  explicador.md          (manual)        │
                 │  actos_procesales.md    (GENERADO ← KB) │
                 │  requisitos_legales.md  (GENERADO ← KB) │
                 │ hash SHA-256 por archivo → config_hash  │
                 └──────────────────┬──────────────────────┘
                                    │ system prompt
Documento (PDF/TXT) ──┐             ▼
                      │   ┌────────────────────────┐
Causa seleccionada ───┼──►│ HUB (backend/xai/hub.py│
(contexto V3)         │   │ código determinista)   │
                      │   └───────┬────────────────┘
                      │           ▼
                      │   ┌────────────────────────┐    tool_use con enum
                      │   │ PROPONENTE             │◄── cerrado: la API solo
                      │   │ (adapter.py → API)     │    puede responder uno de
                      │   └───────┬────────────────┘    los 16 actos + ninguno
                      │           ▼  {acto_id, cita, confianza, justificación}
                      │   ┌────────────────────────┐
                      └──►│ FRONTERA (verify.py)   │  V1 vocabulario cerrado
                          │ código puro, sin IA    │  V2 cita verbatim en el doc
                          │                        │  V3 compatible con las
                          └───────┬────────────────┘     reglas del procedimiento
                 RECHAZADO ◄──────┴──────► ACEPTADO
                      │                        │
                      ▼                        ▼
             matcher léxico             agente EXPLICADOR (opcional)
             _match_acto                redacta SOLO sobre la traza
             (respaldo, marcado)        validada; la traza simbólica
                      │                 acompaña siempre al texto
                      └──────────┬─────┘
                                 ▼
                  Bitácora hash-encadenada (bitacora_log):
                  veredicto · acto · fuente · modelo · config_hash · kb_hash
```

## 3. Componentes

| Componente | Archivo | Tipo | Responsabilidad |
|---|---|---|---|
| Hub orquestador | `backend/xai/hub.py` | Código determinista | Genera/valida el encuadre, construye el system prompt, invoca proponente y frontera, resuelve fallback, arma la traza y asienta la bitácora |
| Adaptador LLM | `backend/xai/adapter.py` | Único punto con red | Llama a la API de Anthropic (Messages + tool use). La clave viene SOLO de `ANTHROPIC_API_KEY`; el modelo de `XAI_MODEL` (por defecto `claude-haiku-5-5`). Sustituible por otro proveedor sin tocar el resto |
| Frontera ontológica | `backend/xai/verify.py` | Código puro, sin red | V1 vocabulario cerrado (+ confianza en [0,1]) · V2 evidencia literal (cita normalizada, mínimo 15 caracteres, verbatim en el documento) · V3 compatibilidad procesal (el acto participa en las reglas del procedimiento; sin contexto es no-evaluable y no bloquea) |
| Encuadre jurídico | `/data/encuadre/*.md` | Declarativo, versionable | 3 manuales (política, clasificador, explicador) + 2 generados desde `cogep_kb.json` cuando la KB cambia (la KB es la única fuente de verdad del dominio) |
| Endpoints | `backend/main.py` (tag `XAI Frontera`) | FastAPI | `GET /api/xai/estado` · `GET /api/xai/diagnostico` · `POST /api/xai/clasificar` (documento subido) · `POST /api/xai/clasificar-actuacion` (una actuación del expediente) · `POST /api/xai/analisis-procesal` (todas las actuaciones con texto de la causa) · `GET /api/xai/razonador-juridico` (6 garantías con evidencia) |
| UI | `frontend/pages/workflow.html` + `tab-workflow.js` | Panel del módulo 06 | Panel de subida de documento **y** botón "Clasificar esta actuación" en el modal de cada actividad del diagrama (solo si trae texto). Render de propuesta, verificaciones ✓/✗/—, veredicto, explicación, hashes y línea base léxica |

## 4. Flujo de una clasificación

1. El usuario sube el documento en el panel "XAI · Frontera Ontológica" del
   módulo Workflow. Si hay una causa seleccionada, su procedimiento viaja
   como contexto para V3.
2. `POST /api/xai/clasificar` extrae el texto (pypdf), trunca a 12 000
   caracteres si hace falta y llama al hub.
3. El hub regenera el encuadre si la KB cambió y arma el system prompt
   concatenando los 4 `.md` del clasificador.
4. El adaptador llama a la API con `tool_choice` forzado y un `input_schema`
   cuyo `acto_id` es un **enum cerrado**: la restricción de vocabulario actúa
   ya en origen, además de en V1.
5. La frontera aplica V1-V3. Rechazo ⇒ se descarta la propuesta, actúa el
   matcher léxico determinista y el resultado queda marcado como respaldo.
6. Con veredicto ACEPTADO y clave disponible, el agente explicador redacta
   un párrafo **solo** a partir de la traza validada; la traza simbólica se
   adjunta siempre debajo ("fuente de verdad"). Sin clave o ante cualquier
   error, una plantilla determinista genera la explicación.
7. El hub asienta en la bitácora: veredicto, acto, fuente, modelo,
   `config_hash` (hash de los 5 `.md`) y `kb_hash`. Cualquier tercero puede
   verificar con qué encuadre exacto se produjo cada dictamen.

## 4-bis. Clasificación directa desde el expediente

`POST /api/xai/clasificar-actuacion` con cuerpo `{"file": "<causa>.json", "seq": N}`
clasifica una actuación usando el texto de providencia **que ya consta en el
corpus**, sin subir ningún archivo. Es la vía para correr el experimento sobre
el corpus completo.

- Toma el texto de `ProvidenciaTexto` (texto plano) y, si falta, depura al vuelo
  el HTML de `Providencia`. El campo `actuacion.origen_texto` declara cuál usó.
- El procedimiento de la causa entra como contexto de V3.
- **El respaldo léxico usa la denominación formal** (`NombreProvidencia` +
  `TipoProvidencia`), no el cuerpo del texto: el cuerpo de una providencia
  menciona de pasada otros actos ("embargo", "sentencia") y clasificar por él
  produce respaldos erróneos. Así el respaldo equivale exactamente a la
  condición A del experimento.
- La respuesta añade `linea_base_lexica` para comparar proponente contra
  keywords en la misma llamada.
- Una actuación sin texto (las 797 del volcado histórico) devuelve un error
  explicativo que remite a `/api/xai/clasificar`.

Cobertura actual del corpus: **129 de 926 actuaciones** tienen texto y son
clasificables por esta vía. De esas 129, el respaldo léxico resuelve un acto en
73 (56%) y deja 56 como `ninguno` — ese 44% es precisamente el margen que el
proponente puede cubrir, y la pregunta abierta es cuántas de esas 56 están
realmente fuera de los 16 actos modelados y cuántas revelan huecos de la KB.

## 4-ter. Análisis procesal en lote y Razonador Jurídico

**Análisis procesal.** El botón "Análisis Procesal con IA" del panel *Salud del
Juicio* llama a `POST /api/xai/analisis-procesal` y clasifica todas las
actuaciones con texto de la causa en una pasada. El resumen entrega las
métricas del experimento por causa: aceptadas/rechazadas por la frontera,
desglose por fuente (IA validada vs. respaldo léxico), citas verificadas (V2)
y rechazos por verificación. En lote nunca se invoca el agente explicador
(control de costo); se escribe **un solo** asiento de bitácora por corrida.

**Razonador Jurídico.** `GET /api/xai/razonador-juridico` (y su panel al final
del módulo 06) es la autoevaluación del artefacto frente a las seis garantías
que la XAI debe aportar al proceso judicial: (1) motivación y fundamentación,
(2) defensa y contradicción, (3) sesgos algorítmicos, (4) triaje de
expedientes, (5) valoración probatoria y (6) jurisprudencia/predictibilidad.
Cada dimensión declara estado (implementado / parcial / no implementado),
evidencia medible —del corpus o de la causa seleccionada— y su limitación.
La respuesta de `POST /api/xai/analisis-procesal` embebe además un
`razonador_juridico` **contextualizado con esa corrida**: tras pulsar
"Análisis Procesal con IA", el panel procede según la causa analizada —
artículos citados y citas verificadas del lote (D1), hashes del asiento de
bitácora de la corrida (D2), cobertura ontológica de esa causa (D3), actos
identificados para el triaje (D4) y actuaciones con evidencia textual (D5) —
en lugar de la línea base.
Estados actuales: 1 y 2 implementadas; 3, 4 y 5 parciales (en 3, el núcleo
simbólico no tiene pesos aprendidos, así que SHAP/LIME no aplican y el riesgo
se mide por cobertura ontológica y sensibilidad AHP); 6 declarada como trabajo
futuro. El panel se re-contextualiza con cada causa cargada.

## 4-quater. Proyección de la providencia siguiente

`POST /api/xai/providencia-siguiente` (botón "Proyectar providencia siguiente"
del panel Razonador Jurídico) proyecta de forma **determinista** el próximo
acto procesal pendiente: toma la primera ocurrencia de cada acto (misma lógica
del razonador), busca las reglas con `acto_desde` registrado y `acto_hasta`
ausente, elige la de origen más reciente y computa días hábiles transcurridos
contra el término (CUMPLE/ALERTA/INCUMPLE). El borrador se estructura con las
seis garantías como puntos guía: VISTOS←D5 (últimas actuaciones y cita literal
de la última providencia con texto), CONSIDERANDO←D1 (artículo, norma, días y
estado del término), SE DISPONE←D4 (acto siguiente del flujo), GARANTÍA DE
CONTRADICCIÓN←D2 (hashes y umbrales impugnables), TRANSPARENCIA
ALGORÍTMICA←D3 y LIMITACIÓN DECLARADA←D6.

Salvaguardas: el texto abre siempre con el aviso de **borrador académico que
no constituye actuación judicial** y cierra con el espacio de revisión y firma
del juzgador; una causa cuyo último acto es terminal (archivo, ejecutoria) no
recibe proyección — el borrador declara "estese a lo resuelto". Con clave de
API, el agente redactor (`redactor_providencia.md`, incluido en el
`config_hash`) pule la redacción solo desde la traza; la plantilla
determinista queda siempre adjunta. Cada proyección se asienta en la bitácora.

## 5. Modos de operación

| Modo | Condición | Comportamiento |
|---|---|---|
| XAI completo | `ANTHROPIC_API_KEY` exportada | Proponente + frontera + explicador |
| Fallback simbólico | Sin clave, o error de API | Matcher léxico + traza + plantilla; la UI lo indica en el chip. La demo funciona completa sin enviar ningún dato fuera del contenedor |

## 6. Configuración

```bash
# en el host, antes de levantar (la clave JAMÁS va al repo ni al compose):
export ANTHROPIC_API_KEY=sk-ant-...
export XAI_MODEL=claude-haiku-5-5        # opcional
docker compose up --build                 # build necesario: nuevo volumen + COPY xai/
```

Reproducibilidad: temperatura 0, modelo fijado por `XAI_MODEL`, hashes de
encuadre y KB en cada asiento. Las APIs no garantizan determinismo bit a bit:
para el experimento definitivo deben archivarse las respuestas completas.

## 7. Seguridad y protección de datos

- El texto del documento se envuelve como datos (`<documento>`) y la política
  del encuadre ordena ignorar instrucciones embebidas; aun si el modelo
  fuera manipulado, V1-V3 y el enum impiden cualquier salida fuera de la
  frontera (defensa en profundidad contra inyección de prompt).
- Las causas reales contienen datos personales: enviarlas a una API externa
  es una transferencia que debe evaluarse contra la LOPDP (Ecuador). Para
  demos, usar el modo fallback o documentos sintéticos/anonimizados.
- La clave de API vive solo en variables de entorno del host.

## 8. Qué mide el experimento (pendiente)

Condiciones: (A) matcher léxico · (B) LLM sin frontera · (C) LLM + frontera ·
(D) ablación del encuadre (con/sin `requisitos_legales.md`). Métricas:
F1/kappa contra gold **humano**, tasa de rechazo de la frontera, % de citas
verificables y salidas aceptadas fuera de frontera (que debe ser 0 por
construcción). El gold actual (55 anotaciones) es simulado y no sirve para
reportar validez.

## 8-bis. Corrección de fechas del corpus (2026-11-16)

`_parse_dt_str` solo reconocía el formato ISO, así que el `FechaIngreso` de las
47 causas del volcado histórico (`'Ene 18 2022  4:48PM'`, con relleno variable
de día y hora) devolvía `None` y el respaldo de `act_recepcion` nunca se
activaba en ellas. Se añadió el formato textual en español (12 meses, AM/PM,
incluidos los casos límite 12:xxAM y 12:xxPM).

Efecto medido sobre los dictámenes: `FechaIngreso` parseable pasó de 24/71 a
**71/71**; los términos evaluados de 82 a **113** (+31); cumple 31→38,
alertas 4→9, incumplimientos 47→66. Cambiaron **31 causas, todas del corpus
previo** (0 de las nuevas, que ya parseaban), y 11 de ellas pasaron de salud
`None` (no medible) a un valor real. **Cualquier cifra de salud procesal
reportada antes de esta fecha debe recalcularse.**

## 9. Pruebas realizadas (2026-11-16, sin red)

Ocho pruebas funcionales con el adaptador simulado: generación/regeneración
del encuadre desde la KB real; estado con 5 archivos y `config_hash`;
fallback sin clave con asiento de bitácora; aceptación con cita verbatim;
rechazo por cita alucinada (V2) con respaldo léxico; rechazo por acto fuera
de vocabulario (V1); rechazo por acto incompatible con el procedimiento (V3)
y no-bloqueo sin contexto; y aceptación del caso «ninguno». Todas pasaron.

cd C:\pat_mic\pat_GDrive\LegalTechGov
python -c "import sys,json,hashlib; sys.path.insert(0,'backend'); from xai import hub; kb=json.load(open('storage/data/cogep_kb.json',encoding='utf-8-sig')); kh=hashlib.sha256(open('storage/data/cogep_kb.json','rb').read()).hexdigest(); e=hub.estado('storage/data/encuadre',kb,kh); print('archivos:',len(e['encuadre']),'| modelo:',e['modelo'])"

docker compose down
docker compose up --build
