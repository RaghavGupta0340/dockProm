pipeline {
    agent any

    options {
        disableConcurrentBuilds()
    }

    triggers {
        pollSCM('H/2 * * * *')
    }

    parameters {
        booleanParam(name: 'SIMULATE_ANOMALY', defaultValue: false, description: 'Inject HTTP errors after the candidate health check to demonstrate risk scoring and rollback. Run once normally first.')
        booleanParam(name: 'SIMULATE_RESOURCE_ANOMALY', defaultValue: false, description: 'Start a bounded CPU and memory load to demonstrate Prometheus alerts and risk-based rollback. Run once normally first.')
    }

    environment {
        COMPOSE_PROJECT_NAME = 'risk-demo'
        APP_IMAGE = "risk-demo-app:build-${BUILD_NUMBER}"
        APP_VERSION = "build-${BUILD_NUMBER}"
        PROMETHEUS_URL = 'http://prometheus:9090'
        RISK_THRESHOLD = '40'
    }

    stages {
        stage('Build candidate image') {
            steps {
                sh 'docker-compose -f compose.yaml build app'
            }
        }

        stage('Record previous version') {
            steps {
                script {
                    env.PREVIOUS_IMAGE = fileExists('.last-good-image') ? readFile('.last-good-image').trim() : ''
                    echo env.PREVIOUS_IMAGE ? "Previous good image: ${env.PREVIOUS_IMAGE}" : 'No previous good image recorded yet.'
                }
            }
        }

        stage('Deploy candidate') {
            steps {
                sh 'docker-compose -f compose.yaml up -d --no-build app'
                sh 'python3 scripts/wait_for_app.py --url http://app:5000/health --timeout 60 --expected-version "$APP_VERSION"'
            }
        }

        stage('Wait for Prometheus scrape') {
            steps {
                sh 'python3 scripts/wait_for_prometheus.py --prometheus-url "$PROMETHEUS_URL" --expected-version "$APP_VERSION" --timeout 45'
            }
        }

        stage('Optional anomaly injection') {
            when {
                expression { params.SIMULATE_ANOMALY }
            }
            steps {
                sh 'python3 scripts/inject_anomaly.py --url http://app:5000'
            }
        }

        stage('Optional resource anomaly injection') {
            when {
                expression { params.SIMULATE_RESOURCE_ANOMALY }
            }
            steps {
                sh 'python3 scripts/inject_resource_anomaly.py --url http://app:5000'
            }
        }

        stage('Calculate deployment risk') {
            steps {
                sh "python3 scripts/risk_score.py --prometheus-url ${PROMETHEUS_URL} --candidate-version ${APP_VERSION} --pipeline-status success --candidate-health passed --threshold ${RISK_THRESHOLD} --output risk-report.json --fail-on-high"
            }
        }

        stage('Mark version good') {
            steps {
                writeFile file: '.last-good-image', text: "${env.APP_IMAGE}\n"
                echo "Accepted ${env.APP_IMAGE} as the current good version."
            }
        }
    }

    post {
        always {
            archiveArtifacts artifacts: 'risk-report.json', allowEmptyArchive: true
        }
        failure {
            script {
                if (env.PREVIOUS_IMAGE?.trim()) {
                    echo "Risk or deployment check failed. Rolling back to ${env.PREVIOUS_IMAGE}."
                    def previousVersion = env.PREVIOUS_IMAGE.tokenize(':').last()
                    sh "APP_IMAGE='${env.PREVIOUS_IMAGE}' APP_VERSION='${previousVersion}' docker-compose -f compose.yaml up -d --no-build app"
                    sh "python3 scripts/wait_for_app.py --url http://app:5000/health --timeout 60 --expected-version '${previousVersion}'"
                    echo "Rollback verification passed: ${previousVersion} is healthy."
                } else {
                    echo 'No previous good version is recorded; automatic rollback is unavailable on the first deployment.'
                }
            }
        }
    }
}
