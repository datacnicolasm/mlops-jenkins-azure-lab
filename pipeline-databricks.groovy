@Library('jenkins-shared-library@release')_
pipeline{
  agent {
    kubernetes{
      defaultContainer 'jnlp'
      inheritFrom 'jenkins-agent-base'
      yaml '''
      spec:
        tolerations:
         - ky: "app"
           operator: "Equal"
           value: "efimeros"
           effect: "NoSchedule"
        affinity:
          nodeAffinity:
          requiredDuringSchedulingIgnoreDuringExecution:
            nodeSelectorTerms:
              -  matchExpressions:
                - key: "node"
                operator: "In"
    }
  }
  environment{
    pipeType = 'databricks'
  }
  stages {
    stage('CheckOut'){
      steps {
        script {
          validator.validateInputParams()
          git.checkout()

          env.commit = git.imageVersionGit()
          env.IMAGE_VERSION = "${env.nameProject}-${env.commit}-${env.issue}"
        }
      }
    }
  }
}
