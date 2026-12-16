# Laboratorio Jenkins: guía del pipeline

Este repositorio es un laboratorio de CI/CD. El código es pequeño a propósito (`app.py` y `test_app.py`) para que el objeto de estudio sea **Jenkins**: quién decide, quién ejecuta, cómo se reparte el cómputo y en qué orden corre la lógica del `Jenkinsfile`.

El pipeline valida un contenedor con Python y Azure CLI, corre pruebas y una auditoría de sintaxis en paralelo, pide aprobación humana solo si el ambiente es `prod`, genera un JSON de métricas y lo archiva en Jenkins. El “despliegue” deja constancia del ambiente; no publica recursos en Azure.

## Índice

1. [Qué es Jenkins](#1-qué-es-jenkins)
2. [Las piezas y quién hace qué](#2-las-piezas-y-quién-hace-qué)
3. [Distribución de cómputo](#3-distribución-de-cómputo)
4. [De GitHub al build](#4-de-github-al-build)
5. [Anatomía del Jenkinsfile](#5-anatomía-del-jenkinsfile)
6. [Recorrido de un build](#6-recorrido-de-un-build)
7. [Los archivos de este repo](#7-los-archivos-de-este-repo)
8. [Dónde vive cada dato](#8-dónde-vive-cada-dato)
9. [Cómo crear el job](#9-cómo-crear-el-job)
10. [Glosario](#10-glosario)

---

## 1. Qué es Jenkins

Jenkins es un servidor de automatización. En este laboratorio hace de motor de integración continua: cada ejecución (un **build**) sigue el contrato escrito en `Jenkinsfile`.

Tres ideas bastan para leer el resto:

- **El job es la definición.** Un job de tipo Pipeline apunta a este repositorio y usa `Jenkinsfile` como script.
- **El build es una corrida.** Cada vez que pulsas *Build with Parameters* nace un build con su propio número (`BUILD_NUMBER`), su log y sus artefactos.
- **El pipeline es código.** La lógica no vive solo en la interfaz de Jenkins. Vive en Git, se revisa y se versiona igual que `app.py`.

Jenkins distingue dos estilos de pipeline. Este repositorio usa el **declarativo**: un bloque `pipeline { ... }` con secciones fijas (`agent`, `parameters`, `environment`, `stages`, `post`). El otro estilo, el *scripted*, es Groovy libre dentro de `node { }`. El declarativo es más rígido y, por eso, más fácil de leer como documentación ejecutable.

---

## 2. Las piezas y quién hace qué

```mermaid
flowchart LR
  subgraph git [GitHub]
    Repo["mlops-jenkins-azure-lab"]
  end

  subgraph jenkins [Máquina de Jenkins]
    Controller["Controller<br/>UI, agenda, credenciales, historial"]
    Agent["Agente con Docker"]
    Container["Contenedor<br/>jenkins-agente-python-azure:1.0"]
    Controller -->|"reserva un ejecutor y lanza docker run"| Agent
    Agent --> Container
  end

  Repo -->|"Jenkinsfile + app.py + test_app.py"| Controller
  Container -->|"sh: python3, az, py_compile"| Workspace["Workspace del build"]
  Workspace -->|"archiveArtifacts"| Controller
```

| Pieza | Rol en este laboratorio |
| :--- | :--- |
| **Controller** | Sirve la UI, guarda jobs, credenciales, logs y artefactos. Lee el `Jenkinsfile`, decide si un stage corre y agenda el trabajo. |
| **Agente (node)** | Proceso conectado al controller con capacidad de ejecutar builds. Aquí hace falta un agente con Docker instalado. |
| **Ejecutor (executor)** | Ranura de concurrencia del agente. Un agente con 2 ejecutores puede tener 2 builds pesados a la vez. |
| **Contenedor** | Imagen `jenkins-agente-python-azure:1.0` del Azure Container Registry. Dentro están `python3` y `az`. Los `sh` del pipeline corren aquí. |
| **Workspace** | Directorio de trabajo de ese build, montado dentro del contenedor. Ahí aparecen el checkout y `reportes/metricas_modelo.json`. |
| **Credencial** | El id `credenciales-acr-azure` apunta a un usuario/clave guardados en Jenkins. El `Jenkinsfile` solo nombra el id; el secreto no está en Git. |

El controller **orquesta**. El contenedor **ejecuta**. Mezclar los dos es el fallo típico de un laboratorio de un solo nodo: el controller agenda y, además, su propia máquina corre el contenedor. Funciona, y aun así el proceso del build queda aislado dentro de Docker.

---

## 3. Distribución de cómputo

### Controller y agentes

Jenkins reparte el trabajo en dos planos.

1. **Plano de control.** El controller analiza el pipeline, evalúa `when`, pausa en `input`, numera el build y guarda el resultado. Ese trabajo es liviano y debe seguir siendo liviano: la CPU del controller es la de la interfaz y la cola, no la de compilar o entrenar.
2. **Plano de datos.** Cada step `sh` corre en un agente. El agente presta CPU, disco y red. El controller le envía el script y recoge el log y los archivos que pidas archivar.

Un agente anuncia **etiquetas** (`linux`, `docker`, `gpu`…). El `agent { label 'docker' }` del pipeline elige solo nodos con esa etiqueta. Este `Jenkinsfile` **no pone etiqueta**. Pide un contenedor, así que Jenkins elige cualquier agente capaz de ejecutar pipelines Docker. En un laboratorio con un único nodo, ese agente suele ser el nodo integrado del propio controller.

### Qué pide este Jenkinsfile

```groovy
agent {
    docker {
        image 'acrnicolasmunoz2026.azurecr.io/jenkins-agente-python-azure:1.0'
        registryUrl 'https://acrnicolasmunoz2026.azurecr.io'
        registryCredentialsId 'credenciales-acr-azure'
    }
}
```

El bloque está en la raíz del `pipeline`, no dentro de un stage. Consecuencia práctica:

1. Jenkins busca un agente con Docker.
2. Ese agente hace `docker pull` de la imagen. Para el registry privado usa la credencial `credenciales-acr-azure`.
3. Arranca **un** contenedor y monta el workspace.
4. **Todos** los stages usan ese mismo contenedor, de la etapa 1 a la 4, y también el bloque `post`.
5. Al terminar el build, Jenkins para y elimina el contenedor.

La imagen es el “agente de cómputo” de este lab: trae el runtime (Python y Azure CLI) sin instalar nada en el nodo. El nodo solo necesita Docker y acceso de red al registry.

### Ejecutores y el paralelismo de la etapa 2

La etapa `2. Pruebas y Calidad en Paralelo` lanza dos ramas a la vez:

- `Pruebas Unitarias` → `python3 test_app.py`
- `Auditoría de Sintaxis` → `python3 -m py_compile app.py test_app.py`

Esas ramas **no** declaran su propio `agent`. Por tanto:

- No piden otro nodo ni otro contenedor.
- Comparten el workspace del build.
- Corren como procesos concurrentes dentro del mismo contenedor. Jenkins las agenda con ejecutores livianos (*flyweight*), así que no consumen un ejecutor pesado extra cada una.

Eso acelera la etapa, y también acopla las ramas: si las dos escribieran el mismo archivo, una pisaría a la otra. Aquí es seguro porque solo las pruebas escriben `reportes/metricas_modelo.json`; la auditoría solo compila en memoria.

Si cada rama tuviera su propio `agent { docker { ... } }`, Jenkins levantaría **dos** contenedores, en el mismo nodo o en nodos distintos según la cola, cada uno con su copia del workspace. Ese es el patrón cuando el trabajo paralelo de verdad no cabe en una sola máquina (builds grandes, matrices de SO, pruebas que no pueden compartir disco).

### Qué ocupa CPU mientras el pipeline espera

| Momento | ¿Quién trabaja? | ¿El contenedor sigue reservado? |
| :--- | :--- | :--- |
| Cola, antes de asignar agente | Solo el controller | No existe todavía |
| Stages 1, 2 y 4 | Contenedor (`python3`, `az`) | Sí |
| Stage 3, aprobación de `prod` | Nadie. El build está pausado en `input` | **Sí.** El `agent` está en la raíz, así que el contenedor y su ejecutor siguen ocupados hasta que alguien aprueba, aborta o vence el timeout |
| `post { always { cleanWs() } }` | Contenedor, borrando el workspace | Sí, hasta que el post termina |
| Build ya cerrado | Controller guarda el estado y el artefacto | No |

La pausa de producción es el detalle de capacidad más importante de este archivo. Una aprobación que espera horas deja un contenedor encendido horas. La forma de no retener ese cómputo es declarar `agent none` en la raíz y poner `agent { docker { ... } }` solo en los stages que ejecutan `sh`. La etapa de `input` se queda sin agente. Este laboratorio no está escrito así: documenta el comportamiento actual, que es más simple y retiene el ejecutor durante la espera.

### Qué vuelve al controller

`archiveArtifacts` copia `reportes/metricas_modelo.json` desde el workspace del contenedor hacia el almacén de artefactos de **ese** build en el controller. `fingerprint: true` guarda un hash del archivo para poder rastrear en qué builds apareció el mismo contenido.

Después, `cleanWs()` borra el workspace del agente. El JSON archivado permanece: ya vive en el controller, no en el contenedor.

---

## 4. De GitHub al build

```mermaid
sequenceDiagram
  participant U as Quien lanza el build
  participant C as Controller
  participant G as GitHub
  participant A as Agente Docker
  participant K as Contenedor

  U->>C: Build with Parameters (AMBIENTE)
  C->>G: Lee Jenkinsfile y el código
  C->>A: Asigna un ejecutor
  A->>K: pull + run de la imagen del ACR
  K->>K: Stages 1, 2 y, si aplica, 3 y 4
  K-->>C: Log, exit code, artefacto
  C->>K: post / cleanWs
  C->>U: SUCCESS o FAILURE
```

Hay dos maneras de entregar el script al job:

- **Pipeline script from SCM** (la de este laboratorio). Jenkins clona el repo, lee `Jenkinsfile` en la rama elegida y el mismo clone es el workspace. Un push a `main` cambia el próximo build sin tocar la configuración del job.
- **Pipeline script.** El Groovy se pega en el job. El repositorio deja de ser la fuente de la verdad y es fácil que la UI y Git diverjan.

Hay dos lecturas de Git, y no las hace el mismo proceso:

1. El **controller** obtiene el `Jenkinsfile` para poder arrancar el run (un checkout ligero del script).
2. El **agente** clona el repositorio en el workspace. Ese paso es Java (`checkout scm`), no un `sh`, así que usa el `git` del agente y no el del contenedor.

`docker run` monta ese workspace dentro del contenedor. Por eso la imagen de Python no necesita `git`: los `sh` ven `app.py` y `test_app.py` porque comparten el directorio, no porque el contenedor haya clonado nada.

---

## 5. Anatomía del Jenkinsfile

El archivo es un solo bloque declarativo. Las secciones se evalúan en un orden fijo.

### `agent`

Define el cómputo de todo el pipeline. Ver [sección 3](#3-distribución-de-cómputo). Sin este bloque, Jenkins no sabría dónde ejecutar los `sh`.

### `parameters`

```groovy
choice(name: 'AMBIENTE', choices: ['dev', 'prod'], ...)
```

Al lanzar el build, Jenkins pregunta el ambiente. La elección queda en dos sitios a la vez:

- `params.AMBIENTE`, para el Groovy (`when`, el `echo` del stage 4).
- La variable de entorno `AMBIENTE`, que `app.py` lee con `os.getenv("AMBIENTE", "dev")`.

Si alguien ejecuta `python3 app.py` fuera de Jenkins, no existe el parámetro y el JSON sale con `"ambiente": "dev"`.

### `environment`

Valores inyectados en el entorno de cada `sh`:

| Variable | Origen | Para qué está |
| :--- | :--- | :--- |
| `AZURE_CONFIG_DIR` | `${WORKSPACE}/.azure` | Azure CLI escribe su config aquí. Dentro del contenedor el usuario no puede crear `/.azure`, y sin esta ruta `az` falla por permisos. |
| `VERSION_BUILD` | `1.0.${BUILD_NUMBER}` | Versión del build. `BUILD_NUMBER` lo asigna Jenkins (1, 2, 3…). El build 17 publica la versión `1.0.17`. |
| `AMBIENTE` | El parámetro | La elige quien dispara el build. |
| `WORKSPACE`, `BUILD_NUMBER`, `JOB_NAME`, … | Jenkins | Variables reservadas. Existen en todo pipeline; no hace falta declararlas. |

### `stages`

Los stages corren **en serie**, de arriba a abajo. Dentro de un stage, los `steps` también van en serie, salvo un bloque `parallel`.

Si un `sh` devuelve un exit code distinto de cero, el stage falla, los stages siguientes no corren y el build entra al `post` de `failure`. La excepción útil es `when`: un stage omitido no es un fallo, es un salto.

#### Stage 1 — Validar entorno contenedor

Comprueba que el cómputo pedido de verdad llegó:

- `python3 --version` confirma el intérprete de la imagen.
- `az --version | head -n 3` confirma Azure CLI. El `head` solo recorta el log; no despliega nada. El `sh` de Jenkins no activa `pipefail`: si `az` fallara y `head` terminara en cero, el step podría verse verde. Con una imagen sana los dos extremos del pipe van bien y el stage cumple su papel de humo.

Si la imagen está mal construida o el `pull` trajo otro tag, este stage es el primero en romper. Por eso va antes de las pruebas.

#### Stage 2 — Pruebas y calidad en paralelo

Dos ramas, un contenedor, un workspace. Ver [ejecutores](#ejecutores-y-el-paralelismo-de-la-etapa-2).

- **Pruebas unitarias.** `test_app.py` llama a `ejecutar_validacion()`, exige que exista el JSON y que `metrica_accuracy` sea al menos `0.85`. Hoy el valor está fijo en `0.95`, así que la prueba pasa mientras nadie baje la métrica o suba el umbral.
- **Auditoría de sintaxis.** `py_compile` compila `app.py` y `test_app.py`. Atrapa errores de sintaxis; no ejecuta la lógica ni mira el umbral.

El stage padre termina bien solo si **las dos** ramas terminan bien. Una falla y la otra sigue hasta acabar (Jenkins no mata a la hermana a mitad de camino en este archivo), y después el pipeline se marca fallido.

#### Stage 3 — Aprobación de gobernanza

```groovy
when {
    expression { params.AMBIENTE == 'prod' }
}
steps {
    input message: "¿Autorizas el despliegue de la versión ${env.VERSION_BUILD} a Producción?", ok: 'Aprobar Pase'
}
```

- Con `AMBIENTE=dev` el `when` es falso. Jenkins omite el stage y sigue al 4. No hay botón que pulsar.
- Con `AMBIENTE=prod` el build se detiene. Quien tenga permiso de aprobación ve *Aprobar Pase*. *Abort* marca el build como abortado y el stage 4 no corre.

Es una compuerta humana, no un control técnico: no inspecciona el JSON ni llama a Azure. Solo registra que alguien dejó pasar esa versión.

#### Stage 4 — Generar artefacto y desplegar

1. `python3 app.py` reescribe `reportes/metricas_modelo.json` con proyecto, ambiente, versión, fecha UTC, accuracy `0.95` y estado `APROBADO`.
2. Un `echo` deja en el log la versión y el ambiente. Esa línea es toda la “publicación”.
3. `archiveArtifacts` conserva el JSON en el build y le calcula fingerprint.

El stage 2 ya había generado un JSON durante la prueba. El stage 4 lo vuelve a generar a propósito: el artefacto oficial es el de después de la compuerta, con el `AMBIENTE` y el `VERSION_BUILD` de esta corrida.

### `post`

Se evalúa al final, gane o pierda el build, y también si alguien lo aborta (con matices: `success` y `failure` son excluyentes; `always` corre en todos los cierres).

| Bloque | Cuándo | Qué hace aquí |
| :--- | :--- | :--- |
| `success` | Todos los stages que debían correr terminaron en cero | Escribe el mensaje de pipeline completado. |
| `failure` | Algún `sh` falló | Pide revisar el log. No reintenta. |
| `always` | Siempre | `cleanWs()` borra el workspace, incluido `.azure` y `reportes/`. |

`cleanWs()` necesita el plugin *Workspace Cleanup*. Sin él, el `post` falla aunque los stages hayan ido bien.

---

## 6. Recorrido de un build

### Dev

1. Parámetro `AMBIENTE=dev`. Versión, por ejemplo, `1.0.12`.
2. Pull del contenedor y stage 1 (Python + Azure CLI).
3. Stage 2 en paralelo: la prueba escribe el JSON y comprueba `accuracy >= 0.85`; `py_compile` revisa la sintaxis.
4. Stage 3 omitido.
5. Stage 4 regenera el JSON con `"ambiente": "dev"` y lo archiva.
6. `post`: mensaje de éxito y limpieza del workspace.

### Prod

Igual que dev hasta el stage 2. Después el build queda en pausa con el contenedor todavía reservado. Si apruebas, el stage 4 archiva el JSON con `"ambiente": "prod"` y la misma `VERSION_BUILD`. Si abortas, no hay artefacto nuevo y el `post` limpia el workspace igual: `always` no depende del éxito.

### Dónde mirar el resultado

- **Log de consola:** cada `sh`, el `echo` de la versión y los mensajes de `post`.
- **Artefactos del build:** `reportes/metricas_modelo.json`.
- **Parámetros:** el valor de `AMBIENTE` con el que se lanzó esa corrida. El historial conserva la elección; no hace falta deducirla solo del JSON.

---

## 7. Los archivos de este repo

```text
├── Jenkinsfile     # Orquestación: agente, parámetros, stages, post
├── app.py          # Escribe reportes/metricas_modelo.json
├── test_app.py     # Umbral de accuracy sobre ese JSON
└── README.md       # Esta guía
```

`app.py` no entrena un modelo. Arma un diccionario, crea `reportes/` y vuelca el JSON. Los campos `metrica_accuracy` y `estado` están fijos para que el laboratorio sea determinista.

`test_app.py` no usa un framework: al ejecutarse como script llama a `test_metricas_superan_umbral()`. Importa la función de `app.py`, así que la “prueba” también genera el archivo que luego valida. Sirve para ver un stage rojo o verde en Jenkins, no como suite de un proyecto de ML.

---

## 8. Dónde vive cada dato

| Dato | Dónde está | No está |
| :--- | :--- | :--- |
| Lógica del pipeline | `Jenkinsfile` en Git | En clics sueltos del job, si el job usa SCM |
| Código que corre | `app.py`, `test_app.py` en Git | Dentro de la imagen, salvo el intérprete |
| Secreto del registry | Credencial `credenciales-acr-azure` en Jenkins | En el repositorio (solo el id) |
| Runtime Python y `az` | Imagen del ACR, tag `1.0` | En el workspace |
| Número y versión del build | Los asigna el controller (`BUILD_NUMBER`, `VERSION_BUILD`) | En Git |
| JSON de la corrida | Artefacto del build, en el controller | En el agente, después de `cleanWs()` |
| Config de Azure CLI | `${WORKSPACE}/.azure` durante el build | En `/.azure` del contenedor |

Para que un build arranque hacen falta tres cosas fuera de Git:

1. Un Jenkins con los plugins *Pipeline*, *Docker Pipeline*, *Git*, *Credentials* y *Workspace Cleanup*.
2. La credencial `credenciales-acr-azure` (usuario y contraseña o token del ACR), con permiso de lectura sobre `jenkins-agente-python-azure`.
3. Un agente con Docker y salida de red hacia `acrnicolasmunoz2026.azurecr.io`.

---

## 9. Cómo crear el job

1. En Jenkins: *Nueva tarea* → nombre, por ejemplo `mlops-jenkins-azure-lab` → tipo **Pipeline** → OK.
2. En **Pipeline**:
   - Definition: *Pipeline script from SCM*.
   - SCM: *Git*.
   - Repository URL: la de este repositorio.
   - Credenciales de Git, si el remoto es privado.
   - Branch: `*/main`.
   - Script Path: `Jenkinsfile`.
3. Guarda. La primera ejecución usa *Build with Parameters* y pide `AMBIENTE`.
4. Crea antes la credencial de texto usuario/clave con id exacto `credenciales-acr-azure`. Si el id no coincide, el `docker pull` falla antes del stage 1.

Un push a `main` no lanza el build solo. Para eso haría falta un webhook de GitHub o un disparador *Poll SCM* / *GitHub hook trigger* en el job. Hoy el disparo es manual, que es lo adecuado para un laboratorio con compuerta de producción.

---

## 10. Glosario

| Término | En este repo |
| :--- | :--- |
| **Controller** | El Jenkins donde entras por el navegador. Agenda y guarda. |
| **Agente / node** | La máquina que tiene Docker y presta un ejecutor. |
| **Ejecutor** | Cupo de un build pesado en un agente. |
| **Ejecutor flyweight** | Cupo barato para una rama `parallel` que no pide agente propio. |
| **Workspace** | Carpeta del build. Se monta en el contenedor y `cleanWs()` la vacía. |
| **Stage** | Fase visible en la UI (validar, probar, aprobar, archivar). |
| **Step** | Una orden dentro del stage: `sh`, `echo`, `input`, `archiveArtifacts`. |
| **when** | Condición para saltarse un stage. Aquí, “solo si `prod`”. |
| **input** | Pausa hasta un clic humano. |
| **post** | Código de cierre: éxito, fallo y limpieza. |
| **Artefacto** | Archivo conservado junto al build. Aquí, el JSON de métricas. |
| **Fingerprint** | Hash del artefacto para seguir el archivo entre builds. |
| **Build** | Una corrida numerada del job. |
| **SCM** | El origen del código. Aquí, GitHub. |

---

## Límites conscientes del laboratorio

El pipeline demuestra orquestación, aislamiento en contenedor, paralelismo, parámetros, una compuerta humana y archivado. La métrica no sale de un entrenamiento, y el stage 4 no crea ni actualiza recursos en Azure: `az` solo se usa para comprobar que la CLI está en la imagen. El siguiente paso natural, fuera de este README, sería sustituir el `echo` del stage 4 por un despliegue real usando la misma credencial y el mismo `AZURE_CONFIG_DIR`, sin mover la lógica de stages que ya está aquí.
