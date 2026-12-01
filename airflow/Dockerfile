FROM apache/airflow:3.3.0

COPY requirements.txt /tmp/project-requirements.txt

RUN pip install --no-cache-dir "apache-airflow==3.3.0" \
    -r /tmp/project-requirements.txt
