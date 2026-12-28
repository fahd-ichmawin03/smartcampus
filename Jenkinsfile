pipeline {
    agent any
    options {
        timestamps()
        timeout(time: 55, unit: 'MINUTES')
        disableConcurrentBuilds()
        skipDefaultCheckout()
    }
    parameters {
        booleanParam(name: 'PUBLISH', defaultValue: false, description: 'Publier sur le registre privé autorisé')
        booleanParam(name: 'STAGING', defaultValue: false, description: 'Déployer après publication et sauvegarde validée')
    }
    environment { DOCKER_HOST = 'tcp://docker-ci:2375' }
    stages {
        stage('Révision') {
            steps {
                deleteDir()
                script {
                    def scmInfo = checkout scm
                    env.GIT_COMMIT = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                    if (env.GIT_COMMIT != scmInfo.GIT_COMMIT) { error('Checkout inattendu') }
                    env.API_IMAGE = "smartcampus:${env.GIT_COMMIT.take(12)}"
                    env.FRONTEND_IMAGE = "smartcampus-frontend:${env.GIT_COMMIT.take(12)}"
                    echo "Révision ${env.GIT_COMMIT}"
                    if (params.STAGING && !params.PUBLISH) { error('Publication préalable obligatoire') }
                }
            }
        }
        stage('Python et PostgreSQL 17') {
            steps {
                sh '''
                    set -eu
                    python3 -m venv .venv
                    . .venv/bin/activate
                    pip install -r backend/requirements-test.txt
                    python -m compileall -q backend
                    bash infra/test-postgres.sh
                '''
            }
        }
        stage('Node 22, tests et images') { steps { sh 'bash infra/ci/images.sh' } }
        stage('Compose, API et Chromium') { steps { sh 'bash infra/ci/portal.sh' } }
        stage('TP7 Terraform et Ansible') { steps { dir('infra/tp-ansible') { sh 'bash ci.sh' } } }
        stage('Dépendances et images') { steps { sh 'bash infra/ci/security.sh' } }
        stage('Registre privé') {
            when { expression { params.PUBLISH } }
            steps {
                script {
                    if (env.CHANGE_ID || !((env.BRANCH_NAME ?: env.GIT_BRANCH) in ['main','origin/main'])) {
                        error('Réservé à main')
                    }
                }
                sh 'git fetch origin main && test "$(git rev-parse FETCH_HEAD)" = "$GIT_COMMIT"'
                sh 'test -n "$REGISTRY" && echo "Destination : $REGISTRY"'
                input message: 'Confirmer la destination privée approuvée et la sauvegarde staging si nécessaire'
                withCredentials([usernamePassword(credentialsId: 'sc-registry', usernameVariable: 'REG_USER', passwordVariable: 'REG_PASS')]) {
                    sh '''
                        set +x
                        set -eu
                        : "${REGISTRY:?}"
                        export DOCKER_CONFIG=$(mktemp -d)
                        trap 'rm -rf -- "$DOCKER_CONFIG"' EXIT
                        printf '%s' "$REG_PASS" | docker login "${REGISTRY%%/*}" -u "$REG_USER" --password-stdin
                        for img in "$API_IMAGE" "$FRONTEND_IMAGE"; do
                            docker tag "$img" "$REGISTRY/$img"
                            docker push "$REGISTRY/$img"
                            docker inspect -f '{{json .RepoDigests}}' "$REGISTRY/$img" >> evidence/release.txt
                        done
                    '''
                }
            }
        }
        stage('Staging') {
            when { expression { params.STAGING && params.PUBLISH } }
            steps {
                withCredentials([file(credentialsId: 'sc-staging', variable: 'KUBECONFIG')]) {
                    sh 'bash infra/ci/staging.sh'
                }
            }
        }
    }
    post {
        always {
            echo "SHA ${env.GIT_COMMIT} / ${currentBuild.currentResult}"
            archiveArtifacts artifacts: 'evidence/*.json,evidence/*.txt', allowEmptyArchive: true, fingerprint: true
            deleteDir()
        }
    }
}
