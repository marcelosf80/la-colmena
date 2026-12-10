# Bitácora — La Colmena

Este documento no reemplaza `docs/arquitectura.md`, `docs/persistencia.md` ni
`docs/heartbeat-y-canal.md` — los complementa. Mientras esos explican *cómo*
funciona cada pieza, esta bitácora registra *en qué estado está el proyecto
hoy*, qué se verificó realmente y qué le falta contar a quien se sume
después. Se actualiza cada vez que el estado general cambia de forma
relevante (no en cada commit).

## 2026-12-10 (2) — Agentes en el front (configuraciones guardadas)

**Qué son.** Un agente es una configuración: nombre, instrucciones (el rol) y
un modelo opcional. Al elegirlo, las instrucciones se anteponen al prompt de
cada consulta (`<instrucciones>\n\nUsuario: …\nAsistente:`) y, si el agente
fija un modelo disponible, se selecciona solo. Vienen tres de ejemplo
(asistente general, traductor, programador) y se pueden crear, editar,
eliminar (con doble confirmación), exportar e importar como JSON.

**Decisión.** Se guardan en el `localStorage` del navegador y no en el
coordinador: no hay autenticación, así que un almacén compartido mezclaría los
agentes de todos. Coste: no viajan entre navegadores solos (para eso están
exportar/importar). El front no usa `crypto.randomUUID` (no existe en
`http://IP-de-la-LAN`) y limita nombres (40), instrucciones (4000) y cantidad
(30); lo importado se sanea y recibe ids propios.

**Qué se verificó.** Mismo montaje que el front (coordinador real, 2 nodos
simulados, jsdom): 22 comprobaciones — agentes iniciales, crear/validar,
prompt con las instrucciones, editar sin reiniciar, cambiar de agente
reinicia la conversación, persistencia, exportar sin ids, importar (agrega,
salta duplicados e inválidos, errores de JSON y de formato), eliminar y no
poder borrar el último — más la regresión del chat. Sigue sin probarse en un
navegador real. No hay cambios de backend: `pytest` sigue en 105 + 10.

**Límite.** Un agente es solo un rol en el prompt: no ejecuta herramientas ni
acciones. Para eso hace falta tool calling real en los nodos (pendiente).

## 2026-12-10 — Front web para usar la red desde el navegador

**Qué cambió.** El coordinador sirve ahora una página de chat en `/` (redirige
a `/app/`): `coordinador/app/estatico/index.html`, JavaScript puro, sin build
ni dependencias, mismo origen que la API (no hace falta CORS). Usa los
endpoints que ya existían (`/metricas`, `/consultas`) y uno nuevo,
`GET /modelos` (`dominio/modelos.py`, `api/rutas_modelos.py`), que resume cada
`modelo_hash`: posiciones, nodos disponibles y si está `listo` (todas las
posiciones cubiertas; si no, una consulta daría 503).

**Detalles de comportamiento.**

- El prompt se arma como transcripción `Usuario:` / `Asistente:` (opción de
  recordar o no la conversación). Un modelo crudo sigue generando turnos
  inventados, así que el front corta la respuesta en el primer `Usuario:`.
- Seguimiento por sondeo cada 1 s de `GET /consultas/{id}`, hasta 5 min; botón
  Detener (la red puede seguir procesando esa consulta).
- Todo el texto se pinta con `textContent`: nada de `innerHTML` con datos del
  usuario ni de los nodos.

**Qué se verificó.** `pytest tests/unitarios` → 105 passed (7 tests nuevos:
resumen de modelos, endpoint, front servido y redirección de `/`). Prueba de
extremo a extremo: coordinador real + 2 nodos simulados por WebSocket + el
front ejecutado en jsdom (no en un navegador real): carga de modelos y estado
de red, envío, respuesta con meta (latencia/tokens/nodos), historial en el
prompt, modo sin historial, recorte de turnos inventados, texto con HTML sin
inyección y "nueva conversación". **No se probó en un navegador real ni en
móvil**: conviene abrirlo una vez y revisar el aspecto.

**Límites conocidos.** Sin autenticación: el identificador de usuario es solo
un texto que escribe quien usa el front (igual que en la API). No hay
streaming token a token (el resultado llega completo). El coste de créditos
sigue siendo fijo por consulta.

## 2026-12-05 — Modo determinista para la verificación por réplicas

**Qué cambió.** Cuando un trabajo tiene verificación activa, el coordinador
agrega `"determinista": true` a las dos asignaciones (primaria y
verificación). El nodo lo lee (`false` por defecto, compatible con
coordinadores viejos) y en `llama-server` manda `temperature` 0, `top_k` 1 y
`seed` fija. Sin verificación nada cambia. Código: `construir_asignacion`
(`dominio/trabajos.py`), `Asignacion.determinista` (`canal_trabajo.rs`),
`procesar_con_opciones` en el trait `MotorInferencia` y `cuerpo_completion` en
`motor_servidor.rs`.

**Qué se verificó.**

- Coordinador: `pytest tests/unitarios` → **98 passed** (2 tests nuevos).
- Nodo: no se pudo correr `cargo test` en el entorno de trabajo (Cargo 1.75,
  las dependencias piden `edition2024`). Lo cubrió el CI de GitHub con Rust
  estable: job `nodo-escritorio` en verde en el commit `1aa9658`
  (`cargo test --locked`). Los contadores de tests del README (98 y 48) suman
  los nuevos a los anteriores; el 48 del nodo no se contó a mano en la salida
  del CI.
- Arreglo de CI del coordinador, que fallaba desde el 2026-11-18 (commit de
  créditos), no por este cambio: el test de integración Postgres esperaba la
  tupla `(exito, texto)` y ahora son tres valores (`tokens`), y un test
  unitario consultaba el pool de Postgres desde otro event loop. Reproducido
  con Postgres local; ahora 98 unitarios + 10 de integración pasan con y sin
  `COMUNIDAD_IA_BD_URL`.

**Límite conocido.** Temperatura 0 no garantiza texto idéntico entre hardware
o builds distintos. La verificación sigue apagada por defecto
(`COMUNIDAD_IA_TASA_VERIFICACION=0.0`) hasta probarlo con 2+ PCs reales.

## 2026-11-18 (2) — Scripts para la prueba real con 2+ PCs

Hasta ahora, "probarlo" significaba conocerse de memoria los comandos de
`cargo build`/`uvicorn`/flags del nodo. Para la prueba real pendiente
(hoja de ruta) eso es fricción de más, sobre todo para alguien corriendo
esto por primera vez en una PC de Windows.

**Qué se agregó**

- `scripts/iniciar-coordinador.{ps1,sh}`: crea el venv si falta, instala
  dependencias, y lo más útil — detecta la IP de red local y la muestra,
  para no tener que buscarla a mano cuando un nodo va a correr en otra PC.
- `scripts/iniciar-nodo.{ps1,sh}`: compila el nodo si hace falta y lo
  corre. Si no se pasan `--llama-server`/`--pesos` (o las variables
  `LLAMA_SERVER`/`PESOS` en bash), avisa explícitamente que va a correr el
  motor simulado — para que no se interprete silenciosamente como que "no
  anduvo" cuando en realidad nunca tuvo un modelo real para ejecutar.
- `docs/prueba-real.md`: guía paso a paso completa — conseguir
  `llama-server` y un modelo `.gguf` chico, Firewall de Windows, correr en
  una sola PC primero como validación antes de usar dos máquinas, probar
  verificación por réplicas entre dos PCs reales, y qué anotar de los
  resultados.

**No verificado en este entorno:** los `.ps1` no se pudieron probar acá
(sandbox Linux, sin PowerShell) — se revisaron a mano contra los flags
reales de `main.rs` (`--ram-max-mb`, `--cpu-max-pct`, `--llama-server`,
`--pesos`, etc.), pero la primera corrida real en Windows es la prueba de
verdad. Los `.sh` sí se validaron con `bash -n` (sintaxis) y permisos de
ejecución, pero tampoco corrieron de punta a punta (acá no hay una
segunda PC ni GPU para levantar `llama-server`).

**Pendiente real, sin cambios:** la prueba con hardware real en sí misma
todavía no se hizo — esto es la herramienta para hacerla, no el resultado
de haberla hecho. Cuando se corra, anotar acá (ver la checklist al final
de `docs/prueba-real.md`).

## 2026-11-18 — Créditos conectados de verdad + reconciliación con trabajo en paralelo

**Hallazgo antes de empezar:** `LibroCreditos`/`RepositorioCreditos` ya
existían e inyectados en `app.state`, pero nada en el flujo real los
llamaba. El sistema de créditos era pura intención. Esto también le
faltaba a la verificación por réplicas para tener consecuencias: sin
esto, una discrepancia no le costaba nada a nadie.

**Nota sobre cómo se hizo este cambio:** se armó en paralelo a las Etapas
1 y 3 de la entrada anterior (toolchain + observabilidad), ambas sobre la
misma base (`bf16c2e`). El push propio llegó primero localmente pero el
remoto ya tenía esas etapas pusheadas — mismo escenario de trabajo en
paralelo que ya pasó antes con este proyecto. Se reconstruyó el cambio de
créditos a mano sobre la versión ya mergeada (con `prompt`, métricas y
dependencias Rust actualizadas) en vez de forzar un push que las hubiera
pisado. Las dos features son independientes y conviven sin pisarse:
métricas mide agregados del trabajo (`tokens_generados`, `latencia_ms`);
créditos necesita el tokens de **cada nodo por separado** cuando hay
verificación, por eso `resultado_primario`/`resultado_secundario` pasaron
de `(exito, texto)` a `(exito, texto, tokens)` — un campo más, no una
estructura paralela.

**Qué cambió**

- **Aporte** (`api/websockets.py::_procesar_resultado`): cuando un trabajo
  llega a `COMPLETADO`, se acredita al nodo (o a los DOS nodos, si hubo
  verificación y coincidieron) los `tokens` que reportó cada uno. Un
  trabajo `FALLIDO` —error, timeout, o discrepancia— no acredita a nadie.
  El campo `tokens` del mensaje `resultado` ya existía (lo agregó la etapa
  de observabilidad) — créditos lo reutiliza, no agrega uno nuevo.
- **Consumo** (`rutas_usuarios.py::enviar_consulta`): cada consulta
  aceptada le cobra al usuario un monto fijo (`COSTO_CONSULTA_UNIDADES =
  1.0`), documentado como simplificación deliberada hasta que tenga
  sentido cobrar por tokens reales de la respuesta.
- Postgres: 2 columnas nuevas (`resultado_primario_tokens`,
  `resultado_secundario_tokens`), sumadas a `_COLUMNAS_TRABAJO` y al
  `guardar()` ya refactorizados por la etapa de observabilidad.

**Verificación**

- **96 tests** unitarios (90 de la base + 6 netos de créditos — algunos
  tests de verificación existentes se extendieron en vez de sumar).
  Incluye un test end-to-end real con `TestClient` confirmando el consumo
  registrado, y los tests de acreditado (nodo único, verificación
  coincide → acredita a los dos, discrepancia → no acredita a ninguno).
- Probado en runtime real con la app completa: arranca, registra nodo,
  acepta consulta, el consumo queda en el libro de créditos.
- No se tocó nada del lado Rust para esto — el campo `tokens` ya viajaba
  en el protocolo desde la etapa de observabilidad.

**Pendiente que queda**

- El `ratio` de créditos (aportes/consumos) sigue sin conectarse al
  planificador — no prioriza cola todavía, que es para lo que se diseñó
  originalmente.
- Una discrepancia no deja rastro de "nodo sospechoso" más allá de no
  acreditarle esa vez — no hay cuenta de discrepancias por nodo.
- El consumo no distingue si la consulta activó verificación (2x cómputo
  real).
- Los de siempre: pipeline multi-nodo real (contradicción de arquitectura
  sin resolver), modo determinista para verificación (ya anotado por la
  otra sesión como pendiente también), Android fuera de alcance.

## 2026-11-15 (2) — Etapas 1 y 3 del informe: toolchain y observabilidad

Se completó el resto de la **Etapa 1** (estabilidad) y se hizo una primera
versión de la **Etapa 3** (observabilidad) sin depender de hardware externo.
La prueba real multi-PC (Etapa 2) sigue bloqueada hasta tener 2–3 equipos.

**Etapa 1 — toolchain y CI**

- `Cargo.toml` ya no fija versiones puntuales de `tokio`, `clap` ni `rayon`;
  se eliminó el pin directo de `rayon-core`. `Cargo.lock` se regeneró
  (`tokio 1.54`, `clap 4.5`, `rayon 1.13`) y `cargo test --locked` pasa en
  CI con Rust estable.
- La nota de dependencias del README del nodo ahora describe el flujo real:
  actualizar con `cargo update`, verificar y commitear el lock.

**Etapa 3 — métricas medibles**

- Coordinador: `Trabajo` guarda `despachado_en_unix`, `latencia_ms` y
  `tokens_generados`; Postgres agrega las tres columnas de forma idempotente.
  La latencia se mide desde el despacho real hasta el resultado terminal y no
  se inventa cuando no hubo despacho.
- `GET /metricas`: trabajos por estado, tasa de error, latencia p50/p95
  (rango más cercano, sin interpolar), tokens generados y tasa agregada,
  más detalle por nodo (estado, GPU, tokens/s, consultas en curso).
  Cálculos puros en `app/dominio/metricas.py`.
- Nodo: `tiene_gpu` se detecta con `nvidia-smi` (override
  `--tiene-gpu true|false`); `tokens_por_segundo` se mide con un benchmark
  corto al arrancar (`--tokens-benchmark`, 16 por defecto) usando
  `procesar_con_limite`, que pasa `n_predict` al servidor real.
- El resultado del nodo incluye `tokens` (opcional) para la métrica agregada.
- **Bug de estabilidad corregido:** la inferencia se hacía con `await` dentro
  del `select!` principal, así que durante un trabajo largo el nodo no latía
  y el coordinador podía marcarlo CAIDO. Ahora corre en `tokio::spawn` y el
  heartbeat informa la cantidad real de trabajos en curso.

**Verificado**

- Coordinador: **90 tests** (`pytest tests/unitarios`), incluidos percentiles,
  anotación de latencia/tokens y `GET /metricas` con WebSocket real.
- Nodo: **45 tests** (`cargo test --locked`), incluidos benchmark, detección
  de GPU (parseo) y contrato del resultado con `tokens`.
- Integración Postgres: round-trip de `prompt`, `despachado_en_unix`,
  `latencia_ms` y `tokens_generados` (se ejecuta en CI; local se salta sin
  `COMUNIDAD_IA_BD_URL`).

**Sigue pendiente**: detección de AMD/Intel y VRAM, modo determinista para
verificación, cancelación local en el nodo, y la prueba real con 2–3 PCs.

## 2026-11-15 — El nodo procesa el prompt real de la consulta

Hasta esta fecha el nodo ejecutaba `--prompt-demo` (un texto fijo) para toda
asignación: la API aceptaba `prompt` en `POST /consultas` pero nunca lo
transportaba, así que la respuesta no tenía relación con lo que pedía el
usuario. Este cambio cierra ese gap sin tocar el alcance del MVP: sigue
siendo una consulta atendida por un nodo con el modelo completo.

**Qué cambió**

- `dominio/trabajos.py`: `Trabajo` suma `prompt: str = ""` y
  `construir_asignacion` lo incluye en el mensaje `asignacion`. El campo
  viaja igual por el despacho inicial, el reintento de cola y la copia de
  verificación, porque todos usan la misma función pura.
- `rutas_usuarios.py`: `enviar_consulta` guarda `payload.prompt` en el
  trabajo y `GET /consultas/{id}` lo devuelve.
- Postgres: columna `prompt TEXT NOT NULL DEFAULT ''` (ALTER idempotente
  para bases existentes) en `guardar`, `obtener` y `listar_por_estado`.
  El repositorio en memoria no necesita cambios: guarda el objeto entero.
- Nodo: `Asignacion` suma `prompt` con `#[serde(default)]`. El loop
  principal ejecuta ese texto; si viene vacío (coordinador viejo) cae a
  `--prompt-demo`.

**Verificado**

- Coordinador: **75 tests** (`pytest tests/unitarios`), incluidos contrato de
  `construir_asignacion`, prompt en el despacho por WS, `GET /consultas/{id}`
  y reintento de cola que conserva el prompt.
- Nodo: **39 tests** (`cargo test --locked`), incluida la deserialización de
  `prompt` y el caso sin prompt.
- Integración Postgres: el test de guardar/recuperar trabajo ahora también
  verifica el round-trip del prompt (se ejecuta en CI con `postgres:17`; en
  local se salta sin `COMUNIDAD_IA_BD_URL`).

**Sigue pendiente**: que el motor real use ese prompt con sampling
determinista para que la verificación por réplicas compare textos
comparables, y la prueba real con 2–3 PCs.

## 2026-11-12 (4) — Verificación por réplicas

Cierra el gap de seguridad más importante que había quedado señalado desde
la auditoría original del proyecto. Se descartó seguir con el pipeline
multi-nodo real por ahora: el motor real usa `llama-server` (un modelo
completo por nodo), no capas — "reenviar activaciones entre nodos" tal
como lo describían los docs originales no tiene sentido con esa
arquitectura. Ese pendiente queda documentado como una contradicción de
diseño a resolver, no como "falta implementar".

**Qué cambió**

- `dominio/trabajos.py`: nuevo estado `VERIFICANDO` (llegó una de las dos
  copias, esperando la otra). Nueva función pura
  `aplicar_resultado_replica`: si el trabajo no tiene verificación activa,
  se comporta exactamente como `aplicar_resultado` de siempre — un solo
  codepath para todos los casos. Si la tiene, guarda el resultado crudo de
  cada copia y, cuando llegan las dos, compara: coinciden → `COMPLETADO`;
  cualquier discrepancia (textos distintos, o una falló y la otra no, o
  las dos fallaron con errores distintos) → `FALLIDO` con un mensaje
  genérico. A propósito no se intenta "elegir la más probable" — ver nota
  de diseño en el docstring.
- `planificador.py::armar_cadena` ahora acepta `excluir_nodo_ids`: la
  segunda cadena de verificación nunca puede compartir nodos con la
  primera (si no, un nodo se estaría verificando a sí mismo).
- `construir_asignacion` ahora lleva `rol` ("primaria"/"verificacion") y
  acepta una cadena explícita (para poder construir el mensaje de la copia
  de verificación, que vive en un campo separado del trabajo).
- `rutas_usuarios.py::enviar_consulta`: con `COMUNIDAD_IA_TASA_VERIFICACION`
  > 0 (0.0 por defecto, o sea desactivada), una fracción de las consultas
  intenta despachar una segunda copia a un nodo independiente. Solo queda
  activa si **las dos** copias se despachan ahora mismo — si falta
  candidato o el nodo de verificación no tiene canal abierto, la consulta
  sigue su camino normal de una sola copia. Nunca queda a mitad de camino.
- **Rust**: `Asignacion` y `MensajeResultado` suman el campo `rol`
  (default `"primaria"` vía `#[serde(default)]`, así un coordinador viejo
  sin este campo no rompe nada). El nodo no decide nada con el rol, solo
  lo repite tal cual del mensaje que recibió al mensaje que manda de
  vuelta.
- Postgres: 5 columnas nuevas (`cadena_verificacion_nodo_ids`,
  `resultado_primario_exito/texto`, `resultado_secundario_exito/texto`).
  Se guardó como columnas simples en vez de JSONB a propósito: no hay
  codec de JSON registrado en el pool todavía, y agregar uno solo para
  esto no valía la pena.
- `docs/heartbeat-y-canal.md` actualizado con el protocolo nuevo — tenía
  el formato de mensajes duplicado de `websockets.py` y había quedado
  desactualizado, así que de paso quedó sincronizado.

**Bug encontrado en el camino:** `tests/integraciones/test_postgres.py`
tenía código de otro test pegado por error al final de
`test_vigilante_de_trabajos_no_toca_en_cola_ni_completados`, referenciando
una variable `vivo` que no existe en ese scope. Como es un test de
integración (se salta sin Postgres real), nunca se había ejecutado y nadie
lo había notado — habría roto el job de Postgres en CI. Corregido.

**Verificación**

- **74 tests** unitarios (57 + 17 nuevos). Incluye dos tests end-to-end
  reales con `TestClient` y dos WebSockets abiertos a la vez, confirmando
  que cada nodo recibe su propia copia con el rol correcto y que ningún
  nodo aparece en la cadena del otro.
- 2 tests de integración Postgres nuevos (no corren acá, los valida CI).
- Lado Rust: **no se pudo compilar en este entorno** (mismo límite de
  siempre — rustc 1.75 vía apt no resuelve el lockfile v4 sin repinear
  media docena de dependencias). Revisado a mano con cuidado: el cambio es
  chico y mecánico (dos campos nuevos con default, tres call sites
  actualizados). Si algo no compila, CI lo va a mostrar.

**Limitación importante, documentada en `heartbeat-y-canal.md`:** la
comparación es de texto exacto. Un LLM con sampling (temperatura > 0)
puede dar respuestas distintas pero igualmente válidas entre dos nodos
honestos — eso haría fallar la verificación por una discrepancia que no es
un ataque. Para que esto sirva en serio hace falta temperatura 0 en los
nodos que participan de verificación (coordinable desde la config del
modelo en `llama-server`), o una comparación más laxa. Ninguna de las dos
cosas está hecha todavía — por eso `tasa_verificacion` queda en 0.0 por
defecto, para que nadie lo prenda sin saber esto.

**Pendiente que queda**

- Las dos cosas de la nota de arriba (temperatura 0 o comparación laxa).
- Sin créditos/reputación conectados a esto todavía: cuando hay
  discrepancia, ningún nodo pierde créditos ni queda marcado como
  sospechoso — el libro de créditos (`dominio/creditos.py`) sigue
  desconectado de este flujo.
- El nodo no sabe que su trabajo venció del lado del coordinador.
- Pipeline multi-nodo real: contradicción de arquitectura sin resolver
  (ver más arriba), no un simple "falta hacer".
- Nodo Android: descartado del alcance.

## 2026-11-12 (3) — Cola con reintento

Cierra el otro pendiente que había quedado anotado: un trabajo que no se
pudo despachar porque el nodo elegido no tenía el canal abierto todavía
quedaba `en_cola` para siempre, sin que nada volviera a intentarlo. (Se
decidió dejar el nodo Android fuera de alcance por ahora y seguir
resolviendo estos pendientes del coordinador en su lugar.)

**Qué cambió**

- `dominio/trabajos.py::construir_asignacion` (pura): extraje el armado
  del mensaje `asignacion` que antes estaba inline en
  `rutas_usuarios.py::enviar_consulta`, para que el despacho inicial y el
  reintento de cola nunca puedan divergir en el formato del mensaje.
- `rutas_usuarios.py::reintentar_cola`: por cada trabajo `EN_COLA`, vuelve
  a correr el planificador (`armar_cadena`) con los candidatos *actuales*
  — no reintenta contra la cadena vieja. Esto importa: si el nodo
  originalmente elegido se cayó pero apareció otro candidato distinto para
  esa posición, el reintento lo encuentra. Hay un test específico para
  este caso (`test_reintentar_cola_usa_un_candidato_nuevo_si_el_original_ya_no_esta`).
- Nuevo vigilante `_vigilar_cola` en `main.py`, mismo patrón que los otros
  dos, cada `reintento_cola_s` (10s por defecto).
- `RepositorioTrabajos.listar_por_estado(estado)` nuevo en el protocolo +
  memoria + Postgres (con un `_fila_a_trabajo` extraído para no duplicar
  el mapeo fila→entidad entre `obtener` y `listar_por_estado`).

**Verificación**

- **57 tests** (50 + 7 nuevos: 2 de `construir_asignacion`, 1 de
  `listar_por_estado` en memoria, 4 de `reintentar_cola`).
- Los tests de `reintentar_cola` están **deliberadamente aislados de
  FastAPI/TestClient** (`tests/unitarios/test_reintento_cola.py`, con un
  `SimpleNamespace` haciendo de `app`). Armar un trabajo en cola y después
  abrir un WebSocket real con `TestClient` para probar el reintento habría
  significado correr `reintentar_cola` desde un loop de `asyncio.run()`
  distinto al loop interno que usa `TestClient` para el WebSocket — frágil
  y candidato a colgarse. Si alguien necesita este patrón de nuevo
  (reintento + conexión real), que use esta forma aislada en vez de mezclar
  `asyncio.run()` con `TestClient.websocket_connect`.
- Probé la app completa con los tres vigilantes (heartbeats, timeout de
  trabajos, reintento de cola) corriendo juntos: arranca y se apaga limpio.

**Pendiente que queda (sin cambios respecto a la entrada anterior)**

- El nodo no sabe que su trabajo venció del lado del coordinador.
- Pipeline multi-nodo real (reenviar la activación entre nodos de la
  cadena) — sigue siendo el pendiente más grande.
- Verificación por réplicas — sigue siendo el gap de seguridad más
  importante de la auditoría original, sin tocar.
- Nodo Android: descartado del alcance por ahora, no es un pendiente
  "para después" sino una decisión consciente de no seguir esa rama.

## 2026-11-12 (2) — Timeout de trabajos colgados

Cerró el pendiente que había quedado anotado al final de la entrada
anterior: si el nodo se cae (o pierde el canal) entre procesar una
asignación y mandar el `resultado`, el trabajo ya no queda `en_curso` para
siempre.

**Qué cambió**

- `dominio/trabajos.py::marcar_vencido` (función pura, mismo estilo que
  `aplicar_resultado`): si el trabajo sigue `EN_CURSO`, lo pasa a `FALLIDO`
  con `error = MENSAJE_TIMEOUT`. No toca `EN_COLA` a propósito — ver el
  docstring sobre por qué ese es un problema de cola/reintento, no de
  timeout.
- Nuevo vigilante `_vigilar_trabajos_vencidos` en `main.py`, corriendo cada
  `trabajo_timeout_s / 3`, exactamente el mismo patrón que el vigilante de
  heartbeats que ya existía (`_vigilar_latidos`).
- `RepositorioTrabajos` suma `marcar_vencidos(ahora_unix, timeout_s)` al
  protocolo, con implementación en memoria y Postgres (columna nueva
  `actualizado_en`, `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`).
- **Unifiqué** `TIMEOUT_TRABAJO_MS` (que ya existía en `rutas_usuarios.py`,
  pero no se usaba para nada más que informarle el valor al nodo) con la
  nueva config `trabajo_timeout_s`: ahora hay una sola fuente de verdad
  para "cuánto tiempo se le da a un trabajo", y el vigilante y el
  `timeout_ms` que ve el nodo nunca pueden desincronizarse.

**Verificación**

- Coordinador: **50 tests** pasan (44 + 6 nuevos: 4 de dominio, 2 de
  repositorios en memoria). Sumé 2 tests de integración Postgres más
  (quedan sin correr acá, los valida CI).
- Probé la app completa levantada con los dos vigilantes corriendo a la
  vez (heartbeats + trabajos vencidos) — arranca y atiende requests sin
  problema.
- **Importante sobre cómo testear esto**: a diferencia de los nodos
  (`actualizar_latido` recibe un `momento_unix` explícito, así que los
  tests pueden usar timestamps sintéticos chicos como `1_100.0`), `Trabajo`
  no tiene un campo de timestamp propio — `guardar()` estampa el reloj real
  internamente. Los tests de este timeout usan `time.time()` + offset, no
  epochs sintéticos. Si alguien agrega más tests de vigilante acá, que siga
  ese patrón o va a fallar de forma confusa (todo "vencido" o nada, según
  si el offset sintético cae antes o después del Unix epoch real).

**Pendiente que queda**

- El nodo no sabe que su trabajo venció del lado del coordinador — si
  vuelve a conectarse y manda el `resultado` tarde, `aplicar_resultado` ya
  lo ignora (está en estado terminal), pero el nodo gastó cómputo real en
  un trabajo que nadie va a leer. No es grave, pero vale la pena que el
  nodo tenga su propio timeout local coherente con `timeout_ms`.
- Sigue sin existir la cola con reintento (ver entrada de 2026-11-11): un
  trabajo que nunca se pudo despachar porque no había nodo conectado queda
  `en_cola` sin que nada vuelva a intentarlo.

## 2026-11-12 — Resultado de vuelta al coordinador

Se cerró el gap que la entrada anterior marcaba como más urgente: ahora la
respuesta generada por el nodo **vuelve al coordinador** por el mismo
WebSocket y el usuario la lee con `GET /consultas/{trabajo_id}`.

**Qué cambió**

- Coordinador: `Trabajo` suma `texto_resultado` y `error`;
  `dominio/trabajos.py::aplicar_resultado` (función pura, idempotente sobre
  estados terminales); `api/websockets.py` despacha el mensaje `resultado`
  a `_procesar_resultado`; Postgres suma las columnas (`ALTER TABLE ... ADD
  COLUMN IF NOT EXISTS`, aplica solo en bases existentes al arrancar).
- Nodo: `canal_trabajo.rs` pasó a ser **bidireccional**. `iniciar` devuelve
  además un `Sender<MensajeResultado>`; el hilo del socket usa timeout de
  lectura de 200 ms para alternar entre vaciar la cola de salida y leer.
  `main.rs` envía `exitoso`/`fallido` tras cada asignación.

**Verificación**

- Coordinador: **44 tests** pasan (35 + 9 nuevos).
- Nodo: **35 tests** pasan (32 + 3 nuevos), compilado en una copia
  descartable con `url`/`idna`/`encoding_rs` fijados (ver deuda técnica #4
  de la entrada anterior; el `Cargo.toml`/`Cargo.lock` del repo no se
  tocaron).
- **Prueba end-to-end real** (coordinador en memoria + binario del nodo con
  motor simulado): consulta → `en_curso` → `completado` con
  `texto_resultado` correcto.
- **No verificado**: el flujo con `llama-server` real (no hay binario ni
  pesos en el entorno de desarrollo) y los tests de integración contra
  Postgres real (los corre CI). Conviene mirar el resultado de CI.

**Deuda / pendiente que queda**

- El resultado hoy es siempre "final": en una cadena de varios nodos cada
  uno procesa el prompt por su cuenta y reporta. Falta el pipeline real
  (reenviar la activación a `siguiente_nodo_id`, solo el último reporta).
- El timeout de lectura de 200 ms solo se aplica en `ws://` (variante
  `Plain`); con `wss://` el hilo volvería a leer bloqueante y los resultados
  esperarían al próximo mensaje entrante. Resolver antes de usar TLS.
- ~~Si el nodo se cae entre procesar y enviar, el resultado se pierde y el
  trabajo queda `en_curso` para siempre~~: **resuelto el 2026-11-12 (2)**,
  ver la entrada de arriba (vigilante de timeout).

## 2026-11-11 — Relevamiento de estado

El proyecto avanzó en paralelo en dos frentes de trabajo (este repo llegó
con bastante más implementado de lo que figuraba en una sesión de diseño
anterior). Esta entrada documenta el estado tal como quedó verificado hoy,
corriendo el código real, no repitiendo lo que dicen otros documentos.

### Qué se verificó hoy

| Componente | Verificación | Resultado |
|---|---|---|
| `coordinador/` | `pytest tests/unitarios -v` | **35 tests, todos pasan** (ver nota de badges abajo) |
| `nodo-escritorio/` | Lectura de código + conteo de `#[test]` | **32 tests** en el código fuente (coincide con lo que dice el README) |
| `nodo-escritorio/` | `cargo test` | **No se pudo correr en este entorno** — ver "Deuda técnica" |

### Mapa de arquitectura (verificado por lectura directa de código)

**Coordinador** (`coordinador/app/`):

```
dominio/          creditos.py, heartbeat.py, nodos.py, planificador.py, trabajos.py
api/              dependencias.py, rutas_nodos.py, rutas_usuarios.py, websockets.py
infraestructura/  repositorios/{base.py, candidatos.py, postgres.py}
```

- `dominio/heartbeat.py` decide el estado del nodo (CONECTADO/OCUPADO/CAIDO)
  a partir de lo que reporta — el nodo no se autodeclara CAIDO, lo decide
  el coordinador. Documentado con más detalle en `heartbeat-y-canal.md`.
- `infraestructura/repositorios/base.py` define los `Protocol` que separan
  dominio de persistencia; hay dos implementaciones intercambiables
  (memoria y Postgres vía `asyncpg`), ambas cumpliendo la misma interfaz.
- `api/websockets.py` + `api/dependencias.py`: el canal de despacho de
  trabajo y la inyección de dependencias de FastAPI.

**Nodo de escritorio** (`nodo-escritorio/src/`):

```
cliente_coordinador.rs   registro + heartbeat HTTP
canal_trabajo.rs         WebSocket: recibe asignaciones del coordinador
motor_servidor.rs        inferencia REAL vía `llama-server` como subprocess
ejecutor_modelo.rs       trait MotorInferencia (contrato compartido)
politicas_recursos.rs    límites de RAM/CPU donados
control_usuario.rs       máquina de estados activo/pausado/deteniendo
recibo_local.rs          registro local append-only de trabajo hecho
```

- **Decisión de diseño relevante que no estaba en la sesión de diseño
  original**: la inferencia real NO usa bindings FFI a `llama.cpp`. Usa el
  binario oficial `llama-server` como proceso hijo, hablándole por HTTP
  local (`/health`, `/completion`). Ventaja documentada en el propio
  archivo: cero toolchain C++ para el usuario final, aislamiento de
  memoria, protocolo estable. Es una elección sólida — evita la fricción
  de compilar `llama.cpp` en la máquina de cada usuario.

### Deuda técnica encontrada (para que no se pierda)

1. **`CONTRIBUTING.md` tiene números de tests desactualizados**: dice "los
   12 tests deben pasar" (coordinador) y "los 21 tests deben pasar" (nodo).
   Los números reales hoy son **35 y 32** respectivamente. Lo corregí en
   este mismo commit.
2. **El badge de tests del README dice "31"**, también desactualizado
   (son 35). Lo corregí también.
3. **Warning de deprecación**: `starlette.testclient` avisa que usar
   `httpx` con él está deprecado y sugiere `httpx2`. No rompe nada hoy,
   pero conviene resolverlo antes de que `httpx` deje de soportarlo.
4. **El `Cargo.lock` del nodo quedó en formato v4**, que requiere Rust
   relativamente reciente (más nuevo que 1.78). Esto es correcto para
   desarrollo normal (`rustup install stable` lo maneja sin problema) y es
   lo que CI usa (`dtolnay/rust-toolchain@stable`). El problema es
   específico de este entorno de verificación, que solo tiene `rustc 1.75`
   vía `apt` de Ubuntu — no pude correr `cargo test` acá sin re-pinear
   dependencias manualmente (ya pasó antes con `tokio`, `rayon`, `clap`;
   ahora se sumarían más por `tungstenite`). **No toqué el `Cargo.lock`
   real** para no romper lo que CI ya valida con Rust moderno. Cualquiera
   que clone el repo con Rust estable actual no debería ver este problema.

### Qué falta (repite la hoja de ruta del README, pero con contexto de por qué importa cada ítem)

- ~~**Resultado de vuelta al coordinador**~~: **resuelto el 2026-11-12**
  (ver entrada de arriba). Queda el pipeline multi-nodo real.
- **Cola con reintento**: si el nodo asignado no tiene canal abierto, el
  trabajo queda `en_cola` sin mecanismo de reintento automático.
- **Verificación por réplicas**: sigue pendiente el gap de seguridad más
  importante señalado en la auditoría original — sin esto, un nodo
  malicioso puede devolver resultados alterados sin que se note.
- **Nodo Android** (Kotlin): no se empezó.
- **Descentralización del coordinador**: discusión abierta, sin resolver.

### Cómo seguir si sos otro desarrollador llegando a este repo

1. Empezá por `README.md` (visión general y cómo levantar todo).
2. `docs/arquitectura.md` para el modelo de dominio del coordinador.
3. `docs/persistencia.md` si vas a tocar algo de base de datos.
4. `docs/heartbeat-y-canal.md` si vas a tocar el protocolo nodo↔coordinador.
5. Esta bitácora, para saber qué está realmente probado y qué deuda hay
   pendiente de limpiar.
6. Si vas a atacar el gap de "resultado de vuelta al coordinador": mirá
   primero `canal_trabajo.rs` (lado nodo) y `api/websockets.py` +
   `dominio/trabajos.py` (lado coordinador) — ahí está el contrato a
   extender.
