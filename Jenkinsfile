pipeline { agent any; stages {
  stage('Test') { steps { sh 'python3 -m unittest discover -s tests -v' } }
  stage('E2E + Quality Gate') { steps { sh 'python3 run_all.py' } }
} }
