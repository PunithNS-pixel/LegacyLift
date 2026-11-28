FROM ubuntu:24.04

RUN apt-get update && \
    apt-get install -y --no-install-recommends gnucobol && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY shared/fixtures/assurance/interest.cob /app/interest.cob

RUN cobc -free -x interest.cob -o interest

RUN useradd -m verifier

USER verifier

ENTRYPOINT ["/app/interest"]
