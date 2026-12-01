pipeline {
    agent any

    environment {
        DOCKER_HOST = 'tcp://docker-ci:2375'
    }

    stages {
        stage('Installation et vérification') {
            steps {
                sh '''
                    set -e
                    python3 -m venv .venv
                    . .venv/bin/activate
                    python -m pip install -r backend/requirements-test.txt
                    python -m compileall -q backend
                '''
            }
        }

        stage('Tests de connexion') {
            steps {
                sh '''
                    set -e
                    . .venv/bin/activate
                    python -m unittest discover -s tests -v
                '''
            }
        }

        stage('Construction Docker') {
            steps {
                sh '''
                    set -e
                    docker version
                    docker build -t smartcampus:jenkins .
                    docker image ls smartcampus
                '''
            }
        }
    }
}