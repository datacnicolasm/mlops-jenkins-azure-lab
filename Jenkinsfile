pipeline {
    agent any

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