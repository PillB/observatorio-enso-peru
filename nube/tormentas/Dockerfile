# El cálculo de tormentas para Google Cloud Run (docs/tormentas.md, «En Google Cloud»). Lo arma `instala.sh`, desde la raíz del repositorio.
# `compose.yml` usa el mismo para el respaldo al lado de n8n, con otro programa y lo guardado en /datos.
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
ENV PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 ENSO_TOPE_MB=250
WORKDIR /programa
COPY python/requirements.txt python/requirements-tablero.txt python/requirements-tormentas.txt python/
RUN pip install --no-cache-dir --disable-pip-version-check --only-binary :all: -r python/requirements-tormentas.txt
COPY python/enso python/enso
COPY python/tools/__init__.py python/tools/equipo.py python/tools/tormentas_equipo.py python/tools/tormentas_nube.py python/tools/tormentas_servidor.py python/tools/
COPY docs/tablero/contrato docs/tablero/contrato
RUN install -d -o nobody /datos
USER nobody
CMD ["python", "python/tools/tormentas_nube.py"]
