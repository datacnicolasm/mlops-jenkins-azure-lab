pipeline {
    agent {
        docker {
            image 'acrnicolasmunoz2026.azurecr.io/jenkins-agente-python-azure:1.0'
            registryUrl 'https://acrnicolasmunoz2026.azurecr.io'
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
