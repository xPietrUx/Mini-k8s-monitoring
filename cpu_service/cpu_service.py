import time
import random
import os
from flask import Flask, jsonify
import threading
import psutil
from prometheus_client import start_http_server, Gauge, Counter, Histogram

app = Flask(__name__)

# Metryki Prometheus
CPU_LOAD = Gauge("app_cpu_load_percent", "Aktualny poziom obciążenia CPU")
API_REQUESTS = Counter("app_requests_total", "Liczba żądań API", ["endpoint", "status"])
# Histogram zamiast Gauge: zachowuje rozkład czasów (p50/p95 przez histogram_quantile)
PROCESS_TIME = Histogram(
    "app_process_time_seconds",
    "Czas przetwarzania",
    buckets=(0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0),
)

# Start serwera metryk Prometheus na porcie 8000
start_http_server(8000)


def simulate_cpu_load():
    """Symuluje zmienne obciążenie CPU w tle"""
    while True:
        # Losowy poziom obciążenia (20-80%)
        load_target = random.randint(20, 80)
        duration = random.randint(5, 15)

        print(f"Ustawiam obciążenie CPU na {load_target}% na {duration}s")

        end_time = time.time() + duration
        while time.time() < end_time:
            start_time = time.time()

            # Aktywne obciążenie CPU
            while time.time() - start_time < load_target / 100.0:
                x = 0
                for i in range(1000000):
                    x += i

            # Odpoczynek dla utrzymania docelowego obciążenia
            time.sleep((100 - load_target) / 100.0)

            # Aktualizacja metryki
            CPU_LOAD.set(psutil.cpu_percent())


@app.route("/api/process", methods=["GET"])
def process_data():
    """Endpoint symulujący intensywne przetwarzanie danych"""
    start_time = time.time()

    # Symulacja pracy
    complexity = random.randint(5, 20) / 10.0  # 0.5 - 2.0 sekund
    x = 0
    for i in range(int(10000000 * complexity)):
        x += i

    process_time = time.time() - start_time
    PROCESS_TIME.observe(process_time)

    # Sporadyczne błędy
    if random.random() < 0.05:  # 5% szans na błąd
        API_REQUESTS.labels(endpoint="/api/process", status="error").inc()
        return jsonify({"status": "error", "message": "Processing failed"}), 500

    API_REQUESTS.labels(endpoint="/api/process", status="success").inc()
    return jsonify(
        {
            "status": "success",
            "processing_time": process_time,
            "result": "Data processed successfully",
        }
    )


@app.route("/health", methods=["GET"])
def health_check():
    """Prosty health check"""
    API_REQUESTS.labels(endpoint="/health", status="success").inc()
    return jsonify({"status": "healthy"})


if __name__ == "__main__":
    # Uruchom symulację obciążenia w tle
    bg_thread = threading.Thread(target=simulate_cpu_load)
    bg_thread.daemon = True
    bg_thread.start()

    # Uruchom serwer Flask
    app.run(host="0.0.0.0", port=5000)
