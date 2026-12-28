FROM python:3.13-slim
WORKDIR /app
COPY backend/requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-test.txt playwright==1.55.0 && \
    playwright install --with-deps --only-shell chromium && rm -rf /var/lib/apt/lists/*
COPY backend backend/
