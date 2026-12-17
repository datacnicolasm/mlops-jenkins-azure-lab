pipeline {
    agent {
        docker {
            image "${env.AZURE_DOCKER_IMAGE}"
            registryUrl "${env.AZURE_ACR_URL}"
            registryCredentialsId 'credenciales-acr-azure'
        }
    }

    stages {
        stage('Verificar Python') {
            steps {
                sh 'python3 --version'
            }
        }

        stage('Ejecutar prueba') {
            steps {
                sh 'python3 test_app.py'
            }
        }
    }
}
