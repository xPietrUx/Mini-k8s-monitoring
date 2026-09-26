import time
import random
import os
from flask import Flask, jsonify
import threading
import psutil
from prometheus_client import start_http_server, Gauge, Counter

app = Flask(__name__)

# Metryki Prometheus
MEMORY_USAGE = Gauge("app_memory_usage_mb", "Wykorzystanie pamięci w MB")
MEMORY_ALLOCS = Counter("app_memory_allocations_total", "Liczba alokacji pamięci")
API_REQUESTS = Counter("app_requests_total", "Liczba żądań API", ["endpoint", "status"])

# Górny limit łącznie zaalokowanych bloków (limit kontenera to 512Mi,
# zostawiamy zapas na samego Pythona/Flaska)
MAX_TOTAL_MB = 300

# Lista przechowująca alokowane bloki pamięci. Używa jej wątek w tle
# i handlery Flaska, więc każdy dostęp idzie pod blokadą.
memory_blocks = []
blocks_lock = threading.Lock()


def allocated_mb():
    """Suma zaalokowanych bloków w MB (wywoływać pod blokadą)"""
    return sum(len(block) for block in memory_blocks) // (1024 * 1024)

# Start serwera metryk Prometheus na porcie 8000
start_http_server(8000)


def simulate_memory_usage():
    """Symuluje zmienne zużycie pamięci w tle"""
    global memory_blocks

    while True:
        # Nowy blok pamięci (10-50MB)
        size_mb = random.randint(10, 50)

        with blocks_lock:
            # Zdecyduj czy zwiększyć czy zmniejszyć zużycie pamięci
            if (
                random.random() < 0.7  # 70% szans na wzrost
                and len(memory_blocks) < 10
                and allocated_mb() + size_mb <= MAX_TOTAL_MB
            ):
                print(f"Alokuję {size_mb}MB pamięci")
                try:
                    memory_blocks.append(bytearray(size_mb * 1024 * 1024))
                    MEMORY_ALLOCS.inc()
                except MemoryError:
                    print("Nie można zaalokować więcej pamięci!")
            elif len(memory_blocks) > 0:
                # Zwolnij losowy blok pamięci
                idx = random.randint(0, len(memory_blocks) - 1)
                print(f"Zwalniam blok pamięci {idx}")
                memory_blocks.pop(idx)

        # Aktualizuj metrykę zużycia pamięci
        memory_mb = psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
        MEMORY_USAGE.set(memory_mb)

        time.sleep(random.randint(5, 15))


@app.route("/api/allocate", methods=["GET"])
def allocate_memory():
    """Endpoint do ręcznej alokacji pamięci"""
    global memory_blocks

    size_mb = random.randint(10, 100)

    try:
        with blocks_lock:
            limit_reached = allocated_mb() + size_mb > MAX_TOTAL_MB
            if not limit_reached:
                memory_blocks.append(bytearray(size_mb * 1024 * 1024))

        if limit_reached:
            API_REQUESTS.labels(endpoint="/api/allocate", status="rejected").inc()
            return (
                jsonify(
                    {
                        "status": "error",
                        "message": f"Osiągnięto limit {MAX_TOTAL_MB}MB, użyj /api/free",
                    }
                ),
                409,
            )

        MEMORY_ALLOCS.inc()

        memory_mb = psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
        MEMORY_USAGE.set(memory_mb)

        API_REQUESTS.labels(endpoint="/api/allocate", status="success").inc()
        return jsonify(
            {"status": "success", "allocated_mb": size_mb, "total_memory_mb": memory_mb}
        )
    except MemoryError:
        API_REQUESTS.labels(endpoint="/api/allocate", status="error").inc()
        return (
            jsonify(
                {"status": "error", "message": "Nie można zaalokować więcej pamięci"}
            ),
            500,
        )


@app.route("/api/free", methods=["GET"])
def free_memory():
    """Endpoint do zwalniania pamięci"""
    global memory_blocks

    with blocks_lock:
        had_blocks = len(memory_blocks) > 0
        memory_blocks.clear()

    if had_blocks:
        memory_mb = psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
        MEMORY_USAGE.set(memory_mb)

        API_REQUESTS.labels(endpoint="/api/free", status="success").inc()
        return jsonify(
            {
                "status": "success",
                "message": "Cała pamięć zwolniona",
                "total_memory_mb": memory_mb,
            }
        )
    else:
        API_REQUESTS.labels(endpoint="/api/free", status="error").inc()
        return (
            jsonify(
                {"status": "error", "message": "Brak bloków pamięci do zwolnienia"}
            ),
            400,
        )


@app.route("/health", methods=["GET"])
def health_check():
    """Prosty health check"""
    API_REQUESTS.labels(endpoint="/health", status="success").inc()
    return jsonify({"status": "healthy"})


if __name__ == "__main__":
    # Uruchom symulację pamięci w tle
    bg_thread = threading.Thread(target=simulate_memory_usage)
    bg_thread.daemon = True
    bg_thread.start()

    # Uruchom serwer Flask
    app.run(host="0.0.0.0", port=5000)
