# 🧪 Pruebas de Integración y CI/CD con Jenkins

Ajustes 08/12/2026 ultimo

Este repositorio contiene configuraciones, scripts y pipelines de prueba para validar la integración continua y el despliegue continuo (CI/CD) utilizando **Jenkins**.

## 📋 Requisitos Previos

* **Jenkins:** Versión 2.400 o superior.
* **Plugins necesarios:**
  * Pipeline (`workflow-aggregator`)
  * Git Plugin (`git`)
  * Blue Ocean (opcional, para visualización mejorada)
* **Agentes/Nodos:** Un nodo configurado con etiqueta `linux` o `docker` (ajustar según el `Jenkinsfile`).

## 📂 Estructura del Proyecto

```text
├── Jenkinsfile          # Definición principal del pipeline declarativo
├── scripts/             # Scripts auxiliares ejecutados durante las etapas
│   └── test.sh          # Script de pruebas unitarias/integración simuladas
├── tests/               # Casos de prueba de ejemplo
└── README.md            # Documentación del proyecto
```

## 🚀 Configuración del Pipeline en Jenkins

1. Inicia sesión en tu instancia de Jenkins.
2. Haz clic en **Nueva Tarea** (New Item).
3. Asigna un nombre al proyecto (ej. `test-pipeline-demo`), selecciona **Pipeline** y haz clic en **OK**.
4. En la sección **Pipeline**:
   * **Definition:** Selecciona `Pipeline script from SCM`.
   * **SCM:** Selecciona `Git`.
   * **Repository URL:** Ingresa la URL de este repositorio.
   * **Branch Specifier:** `*/main` (o la rama que desees probar).
   * **Script Path:** `Jenkinsfile`.
5. Guarda los cambios y haz clic en **Construir ahora** (Build Now).

## ⚙️ Etapas del Pipeline (Stages)

El archivo `Jenkinsfile` incluido ejecuta las siguientes fases de prueba:

1. **Checkout:** Descarga el código fuente desde el repositorio.
2. **Build:** Simula la compilación o preparación del entorno.
3. **Test:** Ejecuta las pruebas automatizadas y genera reportes.
4. **Deploy (Staging):** Simula un despliegue en un entorno de pruebas si las etapas anteriores son exitosas.

## 🛠️ Variables de Entorno

Si deseas personalizar la ejecución, puedes configurar las siguientes variables en Jenkins o dentro del bloque `environment` del `Jenkinsfile`:

| Variable | Descripción | Valor por defecto |
| :--- | :--- | :--- |
| `ENV_TARGET` | Entorno objetivo de la prueba | `staging` |
| `RUN_TESTS` | Habilita o deshabilita la ejecución de tests | `true` |

## 🤝 Contribuciones

Este es un entorno de pruebas. Siéntete libre de crear ramas (`feature/*`), modificar el `Jenkinsfile` y lanzar ejecuciones (builds) para validar nuevos plugins, webhooks o sintaxis de pipelines.
