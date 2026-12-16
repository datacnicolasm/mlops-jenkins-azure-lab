pipeline {
    agent {
        docker {
            image 'acrnicolasmunoz2026.azurecr.io/jenkins-agente-python-azure:1.0'
            registryUrl 'https://acrnicolasmunoz2026.azurecr.io'
            registryCredentialsId 'credenciales-acr-azure'
        }
    }

    parameters {
        choice(
            name: 'AMBIENTE', 
            choices: [
                'dev',
                'prod'],
            description: 'Ambiente de despliegue en Azure'
        )
    }

    environment {
        // Evita el error de permisos de escritura en /.azure dentro del contenedor
        AZURE_CONFIG_DIR = "${WORKSPACE}/.azure"
        VERSION_BUILD = "1.0.${env.BUILD_NUMBER}"
    }

    stages {
        stage('1. Validar Entorno Contenedor') {
            steps {
                sh 'python3 --version'
                sh 'az --version | head -n 3'
            }
        }

        stage('2. Pruebas y Calidad en Paralelo') {
            parallel {
                stage('Pruebas Unitarias') {
                    steps {
                        sh 'python3 test_app.py'
                    }
                }
                stage('Auditoría de Sintaxis') {
                    steps {
                        sh 'python3 -m py_compile app.py test_app.py'
                        echo 'Sintaxis de Python verificada sin errores.'
                    }
                }
            }
        }

        stage('3. Aprobación Gobernanza') {
            when {
                expression { params.AMBIENTE == 'prod' }
            }
            steps {
                input message: "¿Autorizas el despliegue de la versión ${env.VERSION_BUILD} a Producción?", ok: 'Aprobar Pase'
            }
        }

        stage('4. Generar Artefacto y Desplegar') {
            steps {
                sh 'python3 app.py'
                echo "Desplegando versión ${env.VERSION_BUILD} hacia ambiente: ${params.AMBIENTE}"
                archiveArtifacts artifacts: 'reportes/metricas_modelo.json', fingerprint: true
            }
        }
    }

    post {
        success {
            echo '¡Pipeline desde GitHub completado exitosamente!'
        }
        failure {
            echo 'ALERTA: El pipeline falló. Revisa los logs en consola.'
        }
        always {
            cleanWs()
        }
    }
}