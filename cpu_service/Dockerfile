FROM python:3.9-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY cpu_service.py .

EXPOSE 5000
EXPOSE 8000

CMD ["python", "cpu_service.py"]

