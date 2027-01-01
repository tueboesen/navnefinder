FROM python:3.15.3-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
WORKDIR /app
RUN mkdir /state && chown 1000:1000 /state
COPY data ./data
COPY server.py LICENSE ./
COPY web ./web
USER 1000:1000
ENV HOST=0.0.0.0 PORT=8080 DB_PATH=/state/faellesnavn.db PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
VOLUME /state
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --start-interval=1s \
  CMD ["python3", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=4)"]
CMD ["python3", "server.py"]
