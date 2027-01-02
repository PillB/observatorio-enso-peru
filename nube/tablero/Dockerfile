# Las lecturas del Tablero para Google Cloud Run (docs/tablero/nube.md). Lo arma `instala.sh`, desde la raíz del repositorio.
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
ENV PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /programa
# pdftotext: varios boletines vienen en PDF. git: baja el código que se aprobó después de instalar; el que se copia abajo es el de la instalación.
RUN apt-get update && apt-get install -y --no-install-recommends git poppler-utils && rm -rf /var/lib/apt/lists/*
COPY python/requirements.txt python/requirements-tablero.txt python/
RUN pip install --no-cache-dir --disable-pip-version-check --only-binary :all: -r python/requirements.txt jsonschema -c python/requirements-tablero.txt
COPY python/enso python/enso
COPY python/tools/__init__.py python/tools/equipo.py python/tools/tormentas_equipo.py python/tools/tormentas_nube.py python/tools/tablero_nube.py python/tools/alimentos_*.py python/tools/
COPY data/tablero data/tablero
COPY docs/tablero/contrato docs/tablero/contrato
COPY public/assets/tablero/alimentos public/assets/tablero/alimentos
USER nobody
CMD ["python", "python/tools/tablero_nube.py"]
