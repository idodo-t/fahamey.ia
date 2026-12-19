# Image d'exécution recommandée : isole le bac à sable (non-root, sans accès aux secrets).
# Pour couper le réseau : docker run --network none -p 8000:8000 fahameyai (le port reste publié via le proxy du moteur).
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra && rm -rf /var/lib/apt/lists/*
RUN useradd -m app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN chown -R app:app /app
USER app
ENV HOST=0.0.0.0 NO_BROWSER=1
EXPOSE 8000
CMD ["python", "run.py"]
