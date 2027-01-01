FROM protomaps/go-pmtiles:v1.31.2 AS pmtiles

FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
COPY --from=pmtiles /go-pmtiles /usr/local/bin/pmtiles
WORKDIR /app
COPY app/requirements.txt .
RUN pip install --only-binary=:all: -r requirements.txt
COPY app/ .
# Dateirechte vom Host (etwa Synology-ACLs) nicht übernehmen, der Dienst läuft ohne root.
RUN chmod -R a+rX /app
# Ein neues Docker-Volume übernimmt den Eigentümer dieses Ordners.
RUN mkdir /netz && chown 10001:10001 /netz
EXPOSE 8080
HEALTHCHECK --interval=60s --timeout=5s --start-period=10s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/api/status', timeout=4)"]
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080", "--log-level", "warning"]
