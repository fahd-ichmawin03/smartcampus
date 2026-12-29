FROM python:3.13-slim
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/

EXPOSE 8080

CMD ["uvicorn", "backend.main:app", "--no-access-log", "--host", "0.0.0.0", "--port", "8080"]
