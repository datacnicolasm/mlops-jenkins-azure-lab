# Jenkins

Jenkins es un servidor de automatización. Un **job** describe un trabajo; cada vez que se dispara nace un **build**, con número, log y resultado propios. El controller guarda esa definición, forma la cola y reparte el cómputo. El trabajo corre en un **agente**: un proceso en otra máquina, o en la misma, que ofrece uno o más **ejecutores**. Cada ejecutor es un cupo. Mientras está ocupado, ese cupo no admite otro build pesado.

El agente lo elige el pipeline, no la persona que pulsa el botón. La directiva `agent` pide un nodo por etiqueta (`linux`, `docker`), un nodo concreto, o un contenedor Docker que el agente arranca y destruye al cerrar el build. Sin etiqueta, Jenkins usa cualquier agente que pueda cumplir la petición y tenga un ejecutor libre. El controller orquesta: envía los pasos, recoge la salida y conserva credenciales, historial y artefactos. El disco y la CPU del paso viven en el agente.

La lógica de un pipeline moderno suele estar en un `Jenkinsfile` versionado con el código. El estilo **declarativo** es un bloque `pipeline` con secciones fijas. `agent` fija el cómputo de todo el archivo, o de un stage si se declara ahí. `stages` ordena las fases; dentro de cada stage los `steps` (`sh`, `echo`, `checkout`, `archiveArtifacts`) corren en serie, y un exit code distinto de cero corta las fases siguientes. `parallel` parte un stage en ramas concurrentes. `when` salta un stage. `input` pausa el build hasta un clic. `post` corre al cerrar, según el resultado. El estilo **scripted** es Groovy libre dentro de `node`: el mismo modelo de controller, agente y ejecutor, con el orden escrito a mano.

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
10. [Qué se puede volver a añadir](#10-qué-se-puede-volver-a-añadir)
11. [Glosario](#11-glosario)

---

## 1. Qué es Jenkins

Jenkins es un servidor de automatización. En este laboratorio hace de motor de integración continua: cada ejecución (un **build**) sigue el contrato escrito en `Jenkinsfile`.

Tres ideas bastan para leer el resto:

- **El job es la definición.** Un job de tipo Pipeline apunta a este repositorio y usa `Jenkinsfile` como script.
- **El build es una corrida.** Cada vez que pulsas *Construir ahora* nace un build con su propio número (`BUILD_NUMBER`) y su log.
- **El pipeline es código.** La lógica no vive solo en la interfaz de Jenkins. Vive en Git, se revisa y se versiona igual que `app.py`.

Jenkins distingue dos estilos de pipeline. Este repositorio usa el **declarativo**: un bloque `pipeline { ... }` con secciones fijas. Aquí solo hay dos: `agent` y `stages`. El otro estilo, el *scripted*, es Groovy libre dentro de `node { }`. El declarativo es más rígido y, por eso, más fácil de leer como documentación ejecutable.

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
  Container -->|"sh: python3"| Workspace["Workspace del build"]
```

| Pieza | Rol en este laboratorio |
| :--- | :--- |
| **Controller** | Sirve la UI, guarda jobs, credenciales y logs. Lee el `Jenkinsfile` y agenda el trabajo. |
| **Agente (node)** | Proceso conectado al controller con capacidad de ejecutar builds. Aquí hace falta un agente con Docker instalado. |
| **Ejecutor (executor)** | Ranura de concurrencia del agente. Un agente con 2 ejecutores puede tener 2 builds pesados a la vez. Este pipeline ocupa **uno** durante toda la corrida. |
| **Contenedor** | Imagen `jenkins-agente-python-azure:1.0` del Azure Container Registry. Dentro está `python3`. Los `sh` del pipeline corren aquí. |
| **Workspace** | Directorio de trabajo de ese build, montado dentro del contenedor. Ahí aparecen el checkout y, al correr la prueba, `reportes/metricas_modelo.json`. |
| **Credencial** | El id `credenciales-acr-azure` apunta a un usuario/clave guardados en Jenkins. El `Jenkinsfile` solo nombra el id; el secreto no está en Git. |

El controller **orquesta**. El contenedor **ejecuta**. En un laboratorio de un solo nodo, el controller agenda y su propia máquina corre el contenedor. Funciona, y el proceso del build queda aislado dentro de Docker.

---

## 3. Distribución de cómputo

### Controller y agentes

Jenkins reparte el trabajo en dos planos.

1. **Plano de control.** El controller analiza el pipeline, numera el build y guarda el resultado. Ese trabajo es liviano: la CPU del controller es la de la interfaz y la cola, no la de las pruebas.
2. **Plano de datos.** Cada step `sh` corre en un agente. El agente presta CPU, disco y red. El controller le envía el script y recoge el log.

Un agente anuncia **etiquetas** (`linux`, `docker`, `gpu`…). Un `agent { label 'docker' }` elegiría solo nodos con esa etiqueta. Este `Jenkinsfile` **no pone etiqueta**. Pide un contenedor, así que Jenkins elige cualquier agente capaz de ejecutar pipelines Docker. En un laboratorio con un único nodo, ese agente suele ser el nodo integrado del propio controller.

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
4. Los dos stages usan ese mismo contenedor, uno después del otro.
5. Al terminar el build, Jenkins para y elimina el contenedor.

La imagen es el cómputo de este lab: trae Python sin instalar nada en el nodo. El nodo solo necesita Docker y salida de red hacia el registry. La imagen también incluye Azure CLI; este pipeline no la invoca.

### Un contenedor, dos stages en serie

No hay bloque `parallel`. Jenkins reserva un ejecutor, mantiene el contenedor vivo y corre:

1. `python3 --version`
2. `python3 test_app.py`

El segundo step solo empieza si el primero devolvió cero. Los dos ven el mismo workspace. La prueba escribe `reportes/metricas_modelo.json` ahí. Ese archivo vive en el disco del agente mientras el workspace exista. Este `Jenkinsfile` no lo copia al controller: no hay `archiveArtifacts`. El resultado que queda en el historial es el log de consola.

### Qué ocuparía más cómputo

Este archivo no lo hace. Conviene saberlo para leer otros pipelines:

| Mecanismo | Qué reparte | Coste |
| :--- | :--- | :--- |
| `parallel` sin `agent` propio | Varios `sh` a la vez en el **mismo** contenedor y el mismo workspace. Jenkins usa ejecutores livianos (*flyweight*). | No pide otra máquina. Si dos ramas escriben el mismo archivo, una pisa a la otra. |
| `agent` dentro de cada rama | Un contenedor (y a veces un nodo) por rama. | Un ejecutor pesado por rama. |
| `input` con el `agent` en la raíz | Nada: el build espera un clic. | El contenedor sigue reservado durante toda la espera. |
| `agent none` en la raíz y `agent` solo en los stages con `sh` | El contenedor existe únicamente mientras hay comandos. | La espera humana no retiene ejecutor. |

---

## 4. De GitHub al build

```mermaid
sequenceDiagram
  participant U as Quien lanza el build
  participant C as Controller
  participant G as GitHub
  participant A as Agente Docker
  participant K as Contenedor

  U->>C: Construir ahora
  C->>G: Lee el Jenkinsfile
  C->>A: Asigna un ejecutor
  A->>K: pull + run de la imagen del ACR
  K->>K: python3 --version
  K->>K: python3 test_app.py
  K-->>C: Log y exit code
  C->>U: SUCCESS o FAILURE
```

Hay dos maneras de entregar el script al job:

- **Pipeline script from SCM** (la de este laboratorio). Jenkins clona el repo y lee `Jenkinsfile` en la rama elegida. Un push a `main` cambia el próximo build sin tocar la configuración del job.
- **Pipeline script.** El Groovy se pega en el job. El repositorio deja de ser la fuente de la verdad y es fácil que la UI y Git diverjan.

Hay dos lecturas de Git, y no las hace el mismo proceso:

1. El **controller** obtiene el `Jenkinsfile` para poder arrancar el run.
2. El **agente** clona el repositorio en el workspace. Ese paso es Java (`checkout scm`), no un `sh`, así que usa el `git` del agente y no el del contenedor.

`docker run` monta ese workspace dentro del contenedor. Por eso la imagen no necesita `git`: los `sh` ven `app.py` y `test_app.py` porque comparten el directorio.

---

## 5. Anatomía del Jenkinsfile

El archivo es un solo bloque declarativo. Solo tiene `agent` y `stages`.

### `agent`

Define el cómputo de todo el pipeline. Ver [sección 3](#3-distribución-de-cómputo). Sin este bloque, Jenkins no sabría dónde ejecutar los `sh`.

### `stages`

Los stages corren en serie. Dentro de cada uno hay un solo `sh`. Si ese comando devuelve un exit code distinto de cero, el stage falla y el siguiente no corre.

#### Verificar Python

`python3 --version` comprueba que el contenedor pedido de verdad llegó y que el intérprete está en el `PATH`. Si la imagen está mal o el `pull` trajo otro tag, este stage es el primero en romper.

#### Ejecutar prueba

`python3 test_app.py` llama a `ejecutar_validacion()` en `app.py`, escribe `reportes/metricas_modelo.json` y exige que `metrica_accuracy` sea al menos `0.85`. Hoy el valor está fijo en `0.95`, así que la prueba pasa mientras nadie baje la métrica o suba el umbral.

`app.py` lee `AMBIENTE` y `VERSION_BUILD` del entorno. Este pipeline no los define, así que el JSON sale con los defaults del código: ambiente `dev` y versión `1.0.0`.

No hay bloque `post`. Jenkins marca el build en verde o en rojo según el exit code y para el contenedor al terminar. El workspace del agente no se borra con `cleanWs()`; lo reutiliza el próximo build de ese job en el mismo nodo, o lo limpia la política de workspaces del controller si está configurada.

---

## 6. Recorrido de un build

1. Alguien pulsa *Construir ahora*. No hay parámetros.
2. El agente descarga `jenkins-agente-python-azure:1.0` si no la tiene en caché y arranca el contenedor.
3. *Verificar Python* imprime la versión en el log.
4. *Ejecutar prueba* genera el JSON en el workspace y escribe `Prueba unitaria SUPERADA.` si el umbral se cumple.
5. El controller cierra el build como `SUCCESS` o `FAILURE` y elimina el contenedor.

Dónde mirar el resultado: el **log de consola** del build. El JSON no queda como artefacto descargable del controller.

---

## 7. Los archivos de este repo

```text
├── Jenkinsfile     # Agente Docker y dos stages en serie
├── app.py          # Escribe reportes/metricas_modelo.json
├── test_app.py     # Umbral de accuracy sobre ese JSON
└── README.md       # Esta guía
```

`app.py` no entrena un modelo. Arma un diccionario, crea `reportes/` y vuelca el JSON. Los campos `metrica_accuracy` y `estado` están fijos para que el laboratorio sea determinista.

`test_app.py` no usa un framework: al ejecutarse como script llama a `test_metricas_superan_umbral()`. Importa la función de `app.py`, así que la prueba también genera el archivo que luego valida.

---

## 8. Dónde vive cada dato

| Dato | Dónde está | No está |
| :--- | :--- | :--- |
| Lógica del pipeline | `Jenkinsfile` en Git | En clics sueltos del job, si el job usa SCM |
| Código que corre | `app.py`, `test_app.py` en Git | Dentro de la imagen, salvo el intérprete |
| Secreto del registry | Credencial `credenciales-acr-azure` en Jenkins | En el repositorio (solo el id) |
| Runtime Python | Imagen del ACR, tag `1.0` | En el workspace |
| Número del build | Lo asigna el controller (`BUILD_NUMBER`) | En Git y en el JSON (la versión del JSON queda en el default `1.0.0`) |
| JSON de la corrida | Workspace del agente, durante y después del build, hasta que ese workspace se limpie | En los artefactos del controller |

Para que un build arranque hacen falta tres cosas fuera de Git:

1. Un Jenkins con los plugins *Pipeline*, *Docker Pipeline*, *Git* y *Credentials*.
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
3. Guarda y pulsa *Construir ahora*.
4. Crea antes la credencial de usuario/clave con id exacto `credenciales-acr-azure`. Si el id no coincide, el `docker pull` falla antes del primer stage.

Un push a `main` no lanza el build solo. Para eso haría falta un webhook de GitHub o un disparador *Poll SCM* / *GitHub hook trigger* en el job. Hoy el disparo es manual.

---

## 10. Qué se puede volver a añadir

El archivo se dejó en lo mínimo que todavía demuestra el reparto controller → agente → contenedor. Cada bloque de abajo es independiente y se puede reponer sin cambiar la imagen:

| Bloque | Qué recupera |
| :--- | :--- |
| `parameters { choice(name: 'AMBIENTE', ...) }` | Pregunta `dev` o `prod` al lanzar el build. Jenkins lo expone como `params.AMBIENTE` y como variable de entorno, que `app.py` ya sabe leer. |
| `environment { VERSION_BUILD = "1.0.${env.BUILD_NUMBER}" }` | Mete la versión del build en el JSON. |
| `sh 'az --version'` | Comprueba Azure CLI. Conviene definir `AZURE_CONFIG_DIR = "${WORKSPACE}/.azure"` para que `az` no intente escribir en `/.azure`. |
| `parallel { ... }` | Corre la prueba y `python3 -m py_compile app.py test_app.py` a la vez, en el mismo contenedor. |
| `when` + `input` | Pausa el build si el ambiente es `prod` y espera un clic. Con el `agent` en la raíz, el contenedor sigue ocupado durante la espera. |
| `archiveArtifacts` | Copia `reportes/metricas_modelo.json` al historial del build en el controller. |
| `post { always { cleanWs() } }` | Borra el workspace al cerrar. Requiere el plugin *Workspace Cleanup*. |

---

## 11. Glosario

| Término | En este repo |
| :--- | :--- |
| **Controller** | El Jenkins donde entras por el navegador. Agenda y guarda. |
| **Agente / node** | La máquina que tiene Docker y presta un ejecutor. |
| **Ejecutor** | Cupo de un build pesado en un agente. Este pipeline usa uno. |
| **Workspace** | Carpeta del build. Se monta en el contenedor. |
| **Stage** | Fase visible en la UI. Aquí: verificar Python y ejecutar la prueba. |
| **Step** | Una orden dentro del stage. Aquí solo `sh`. |
| **Build** | Una corrida numerada del job. |
| **SCM** | El origen del código. Aquí, GitHub. |
| **parallel** | Steps a la vez. No está en este archivo. |
| **input** | Pausa hasta un clic humano. No está en este archivo. |
| **Artefacto** | Archivo conservado junto al build. Este pipeline no publica ninguno. |
