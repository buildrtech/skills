FROM python:3.12-slim-bookworm

# Agent-visible environment only. Never copy Task.md, tests/, solution/, or dev/ here.
# LibreOffice Calc is here for the verifier, which recalculates the workbook
# before reading it. The agent may use it too.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl git ca-certificates bash libreoffice-calc-nogui \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY input/ /app/input/
RUN mkdir -p /app/output
