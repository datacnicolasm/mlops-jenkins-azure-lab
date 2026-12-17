pipeline {
    agent any

    options {
        timeout(time: 10, unit: 'MINUTES')            // Cancela el build si se cuelga más de 10 min
        disableConcurrentBuilds()                     // Evita que dos pushes simultáneos corran al mismo tiempo
        buildDiscarder(logRotator(numToKeepStr: '5')) // Solo conserva el historial de las últimas 5 ejecuciones
        timestamps()                                  // Agrega la hora exacta a cada línea del log de consola
    }

    stages {
        stage('1. Clonar y validar en Host') {
            steps {
                echo 'Esto corre rápido directo en la VM sin levantar Docker'
                sh 'ls -la'
            }
        }
        stage('2. Ejecutar en contenedor Python/Azure') {
            agent {
                docker {
                    image "${env.AZURE_DOCKER_IMAGE}"
                    registryUrl "${env.AZURE_ACR_URL}"
                    registryCredentialsId 'credenciales-acr-azure'
                    reuseNode true // Sin esto, no vería app.py ni test_app.py
                }
            }
            steps {
                sh 'python3 test_app.py'
            }
        }
    }
}