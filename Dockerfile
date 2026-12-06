# Image de l'API : torch CPU, index FAISS déjà construit ; modèles montés en volume au lancement.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1

WORKDIR /app

# 1. torch CPU seul (même version que le venv) : évite la version CUDA de plusieurs Go.
RUN python -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu

# 2. Dépendances avant le code : cette couche reste en cache tant que requirements.txt ne change pas.
COPY requirements.txt .
RUN python -m pip install -r requirements.txt

# 3. Utilisateur sans privilèges.
RUN useradd --create-home --uid 1000 app

# 4. Code, rag_store/ et documents/ (empreintes vérifiées à chaque recherche). Voir .dockerignore.
COPY . .
RUN mkdir -p logs .cache && chown app:app logs

USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
