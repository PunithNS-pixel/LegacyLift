FROM eclipse-temurin:21-jdk AS java
FROM python:3.12-slim
COPY --from=java /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk
ENV PATH=/opt/java/openjdk/bin:$PATH
RUN apt-get update && apt-get install -y --no-install-recommends gnucobol && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY modernization modernization
COPY assurance assurance
COPY modern_bank modern_bank
COPY legacy legacy
COPY shared shared
COPY evidence/reports evidence/reports
COPY tests tests
COPY benchmarks benchmarks
RUN mkdir -p /app/bin /app/bank-state && cobc -x -free -o /app/bin/bank-core /app/legacy/cobol/bank-core.cbl
RUN cobc -x -free -o /app/bin/assurance-interest /app/shared/fixtures/assurance/interest.cob
RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 8000
CMD ["uvicorn","modernization.api:app","--host","0.0.0.0","--port","8000"]
