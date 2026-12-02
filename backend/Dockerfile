FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements-forecast.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-forecast.txt
COPY . .
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
