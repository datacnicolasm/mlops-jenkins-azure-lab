pipeline {
    agent {
        docker {
            image "${env.AZURE_DOCKER_IMAGE}"
            registryUrl "${env.AZURE_ACR_URL}"
            registryCredentialsId 'credenciales-acr-azure'
            args '-m 1g --cpus="1.0" -v /tmp/pip-cache:/root/.cache/pip'
        }
    }

    stages {
        stage('Verificar Python') {
            steps {
                sh 'python3 --version'
            }
        }

        stage('Verificar Memoria') {
            steps {
                sh 'cat /sys/fs/cgroup/memory.max || cat /sys/fs/cgroup/memory/memory.limit_in_bytes'
                sh 'nproc'
            }
        }

        stage('Ejecutar prueba') {
            steps {
                sh 'python3 test_app.py'
            }
        }
    }
}
