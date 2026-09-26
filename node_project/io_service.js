const express = require('express');
const fs = require('fs').promises;
const promClient = require('prom-client');
const app = express();
const PORT = 5000;

// Konfiguracja Prometheus
const register = new promClient.Registry();
promClient.collectDefaultMetrics({ register });

// Metryki niestandardowe
const ioOperationsCounter = new promClient.Counter({
  name: 'app_io_operations_total',
  help: 'Liczba operacji I/O',
  labelNames: ['operation', 'status'],
  registers: [register],
});

// Histogram zamiast Gauge: zachowuje rozkład czasów (p50/p95 przez histogram_quantile)
const ioLatencyHistogram = new promClient.Histogram({
  name: 'app_io_latency_seconds',
  help: 'Czas wykonania operacji I/O',
  labelNames: ['operation'],
  buckets: [0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5],
  registers: [register],
});

const apiRequestsCounter = new promClient.Counter({
  name: 'app_requests_total',
  help: 'Liczba żądań API',
  labelNames: ['endpoint', 'status'],
  registers: [register],
});

// Endpoint do ekspozycji metryk Prometheus
app.get('/metrics', async (req, res) => {
  try {
    res.set('Content-Type', register.contentType);
    res.end(await register.metrics());
  } catch (ex) {
    res.status(500).end(ex);
  }
});

// Symulacja operacji zapisu
app.get('/api/write', async (req, res) => {
  const startTime = Date.now();
  try {
    // Generuj losowy plik o rozmiarze 1-10MB
    const size = Math.floor(Math.random() * 10) + 1;
    const data = Buffer.alloc(size * 1024 * 1024, 'x');

    // Zapisz dane do pliku
    await fs.writeFile('/tmp/test-file.dat', data);

    // Rejestruj metryki
    const latency = (Date.now() - startTime) / 1000;
    ioLatencyHistogram.observe({ operation: 'write' }, latency);
    ioOperationsCounter.inc({ operation: 'write', status: 'success' });
    apiRequestsCounter.inc({ endpoint: '/api/write', status: 'success' });

    res.json({
      status: 'success',
      message: `Zapisano ${size}MB danych`,
      latency: `${latency}s`,
    });
  } catch (error) {
    console.error('Błąd zapisu:', error);
    ioOperationsCounter.inc({ operation: 'write', status: 'error' });
    apiRequestsCounter.inc({ endpoint: '/api/write', status: 'error' });
    res.status(500).json({ status: 'error', message: error.message });
  }
});

// Symulacja operacji odczytu
app.get('/api/read', async (req, res) => {
  const startTime = Date.now();
  try {
    // Sprawdź czy plik istnieje, jeśli nie - zwróć błąd
    try {
      await fs.access('/tmp/test-file.dat');
    } catch {
      apiRequestsCounter.inc({ endpoint: '/api/read', status: 'error' });
      return res
        .status(404)
        .json({ status: 'error', message: 'Plik nie istnieje' });
    }

    // Odczytaj plik
    const data = await fs.readFile('/tmp/test-file.dat');

    // Rejestruj metryki
    const latency = (Date.now() - startTime) / 1000;
    ioLatencyHistogram.observe({ operation: 'read' }, latency);
    ioOperationsCounter.inc({ operation: 'read', status: 'success' });
    apiRequestsCounter.inc({ endpoint: '/api/read', status: 'success' });

    res.json({
      status: 'success',
      message: `Odczytano ${Math.round(data.length / (1024 * 1024))}MB danych`,
      latency: `${latency}s`,
    });
  } catch (error) {
    console.error('Błąd odczytu:', error);
    ioOperationsCounter.inc({ operation: 'read', status: 'error' });
    apiRequestsCounter.inc({ endpoint: '/api/read', status: 'error' });
    res.status(500).json({ status: 'error', message: error.message });
  }
});

// Health check
app.get('/health', (req, res) => {
  apiRequestsCounter.inc({ endpoint: '/health', status: 'success' });
  res.json({ status: 'healthy' });
});

// Funkcja symulująca operacje I/O w tle
function simulateBackgroundIO() {
  setInterval(async () => {
    try {
      const operation = Math.random() > 0.5 ? 'read' : 'write';
      const startTime = Date.now();

      if (operation === 'write') {
        // Zapisz mały plik
        const data = Buffer.alloc(
          Math.floor(Math.random() * 5) * 1024 * 1024,
          'x'
        );
        await fs.writeFile('/tmp/background-file.dat', data);
      } else {
        // Spróbuj odczytać plik
        try {
          await fs.access('/tmp/background-file.dat');
          await fs.readFile('/tmp/background-file.dat');
        } catch {
          // Ignoruj błąd jeśli plik nie istnieje
        }
      }

      // Rejestruj metryki
      const latency = (Date.now() - startTime) / 1000;
      ioLatencyHistogram.observe({ operation }, latency);
      ioOperationsCounter.inc({ operation, status: 'success' });
      console.log(`Operacja I/O w tle: ${operation}, czas: ${latency}s`);
    } catch (error) {
      console.error(`Błąd operacji I/O w tle: ${error.message}`);
      ioOperationsCounter.inc({ operation: 'background', status: 'error' });
    }
  }, Math.floor(Math.random() * 10000) + 5000); // Co 5-15 sekund
}

// Uruchom serwer
app.listen(PORT, () => {
  console.log(`I/O Service nasłuchuje na porcie ${PORT}`);
  simulateBackgroundIO();
});
