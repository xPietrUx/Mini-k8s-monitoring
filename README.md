# 🩺 Mini K8s Monitoring

> A hands-on Kubernetes playground: three artificially-stressed microservices, scraped by Prometheus via auto-discovery, visualized in Grafana, with a security and reliability pass over the manifests.

![Kubernetes](https://img.shields.io/badge/Kubernetes-Minikube-326CE5?logo=kubernetes&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-v2.35.0-E6522C?logo=prometheus&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-8.5.0-F46800?logo=grafana&logoColor=white)
![Python](https://img.shields.io/badge/Python-Flask-3776AB?logo=python&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-Express-339933?logo=node.js&logoColor=white)

---

![Grafana Dashboard](docs/images/grafana.png)
![Prometheus Targets](docs/images/prometheus-data.png)

## 📖 The story

This started as a small demo: a couple of Flask/Express services generating fake CPU, memory, and I/O load, wired up to Prometheus and Grafana just to *see the numbers move*. Nothing fancy — hardcoded passwords, `:latest` tags, root containers, no RBAC, no persistence.

Before publishing it, I went through the setup with security, reliability, and observability in mind, trying to understand why each setting is there instead of copy-pasting YAML. The repo was first published as a single snapshot, so the git history doesn't show that process step by step — the table below describes what's in place now. It's still a learning project, not a production setup.

---

## 🧰 Tech stack

| Layer | Technology |
|---|---|
| 🐍 Apps | Python 3.9 / Flask (`cpu-service`, `memory-service`) |
| 🟢 Apps | Node.js 14 / Express (`io-service`) |
| 📈 App metrics | `prometheus-client` (Python), `prom-client` (Node.js) |
| 🔍 Monitoring | Prometheus v2.35.0 |
| 📊 Visualization | Grafana 8.5.0 |
| ☸️ Orchestration | Kubernetes via Minikube (docker driver) |

## 📁 Project structure

```
├── cpu_service/         # 🔥 Flask app, simulates 20-80% CPU load
├── memory_service/       # 🧠 Flask app, simulates variable RAM usage
├── node_project/          # 💾 Express app, simulates read/write I/O
├── k8s/
│   ├── namespace.yaml
│   ├── prometheus-rbac.yaml   # ServiceAccount + Role + RoleBinding
│   ├── prometheus.yaml        # ConfigMap (auto-discovery) + Deployment + Service
│   ├── grafana-pvc.yaml
│   ├── grafana.yaml
│   ├── cpu-service.yaml
│   ├── memory-service.yaml
│   └── io-service.yaml
├── grafan-temlate.json  # ready-to-import Grafana dashboard
└── docs/images/           # screenshots of the running stack
```

## 🔒 Security & reliability — what's in place, and why

| ✅ | Setting | Why it matters |
|---|---|---|
| 💽 | Grafana runs on a real `PersistentVolumeClaim` | Dashboards and settings used to vanish on every pod restart |
| 🔑 | Admin password lives in a `Secret`, not `value: "admin"` in plain YAML | Secrets shouldn't be readable by anyone who can `git blame` |
| 🏷️ | Explicit image tags (`v1.0.0`) instead of `:latest` + `imagePullPolicy: Never` | `:latest` + `IfNotPresent` silently serves stale code after a rebuild — a classic "why isn't my change showing up" trap |
| 💓 | `livenessProbe` **and** `readinessProbe` on every pod (apps on `/health`, Prometheus on `/-/healthy` + `/-/ready`, Grafana on `/api/health`) | Readiness ≠ liveness: one stops traffic, the other triggers an actual restart of a hung process |
| 🛡️ | `securityContext`: non-root, `capabilities.drop: [ALL]`, no privilege escalation — apps as UID 1000, Prometheus and Grafana as their images' own users (65534 / 472) | None of these containers need root — so none of them get it |
| 📏 | Latency metrics (`app_process_time_seconds`, `app_io_latency_seconds`) are Histograms | A Gauge only keeps the last value; a Histogram keeps the distribution, so the dashboard can show p95 via `histogram_quantile` |
| 🧯 | `memory-service` caps held memory at 300 MB and guards its shared block list with a lock | Repeated `/api/allocate` calls no longer grow memory until the pod is `OOMKilled`, and `/api/free` can't race the background thread |
| 🎯 | Dedicated `ServiceAccount` + least-privilege `Role` for Prometheus | `get/list/watch` on pods, scoped to one namespace — nothing more, verified with `kubectl auth can-i` |
| 🔍 | Kubernetes-native service discovery instead of a static target list | New service, right labels → picked up automatically, no manual Prometheus config edits |

## 🧭 Known limitations / next steps

Not everything is fixed yet — better to list it than pretend it's not there:

- 📉 `app_cpu_load_percent` comes from `psutil.cpu_percent()`, which reads `/proc/stat` — that's the **node's** CPU, not this container's. `container_cpu_usage_seconds_total` (cAdvisor) or `psutil.Process().cpu_percent()` would be the honest per-pod number
- 🧪 Flask runs on its built-in dev server (`app.run`), not gunicorn; no tests, no CI (image build, manifest validation, image scan)
- 📦 `io-service` has no `package-lock.json` (`npm install` with `^` ranges), so builds aren't reproducible
- 🐛 Outdated runtimes: Node 14 and Python 3.9 are EOL, and `flask==2.0.1` / `werkzeug==2.0.1` have documented CVEs — `pip-audit` / version bump planned, not yet done. Prometheus 2.35 and Grafana 8.5 are old too
- 🖱️ Grafana data source and dashboard are set up by hand (see below) — no provisioning yet
- 🔔 No alerting rules / Alertmanager
- 💾 Prometheus has **no** `PersistentVolumeClaim` — a pod restart wipes the entire metrics history (TSDB)
- 📈 No `HorizontalPodAutoscaler` — ironic, given the apps exist purely to generate variable load, yet every `Deployment` is hardcoded to `replicas: 1`
- 🌐 No `Ingress` — every component is exposed individually via `NodePort` / `kubectl port-forward`

## 🚀 Getting started

### Prerequisites

- [Minikube](https://minikube.sigs.k8s.io/) (tested with the `docker` driver)
- `kubectl`
- Docker

### Deploy

**1. Namespace and RBAC:**
```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/prometheus-rbac.yaml
```

**2. Storage and secrets for Grafana:**
```bash
kubectl apply -f k8s/grafana-pvc.yaml
kubectl create secret generic grafana-admin-secret \
  --from-literal=admin-password='<YOUR_PASSWORD>' \
  -n monitoring-demo
```

**3. Build the app images locally, straight into Minikube:**
```bash
minikube image build -t cpu-service:v1.0.0 ./cpu_service
minikube image build -t memory-service:v1.0.0 ./memory_service
minikube image build -t io-service:v1.0.0 ./node_project
```

**4. Deploy everything else:**
```bash
kubectl apply -f k8s/
```

## ✅ Verification

```bash
# All 5 pods should be Running
kubectl get pods -n monitoring-demo

# Prometheus should have discovered all 3 app services
kubectl port-forward -n monitoring-demo svc/prometheus 9090:9090
# → http://localhost:9090/targets → kubernetes-pods (3/3 up)

# Least-privilege RBAC, proven, not assumed
kubectl auth can-i list pods   --as=system:serviceaccount:monitoring-demo:prometheus -n monitoring-demo  # yes
kubectl auth can-i delete pods --as=system:serviceaccount:monitoring-demo:prometheus -n monitoring-demo  # no
```

**Grafana:**
```bash
kubectl port-forward -n monitoring-demo svc/grafana 3000:3000
```

Grafana isn't provisioned automatically, so after logging in (`admin` + the password from the Secret):

1. Add a **Prometheus** data source with URL `http://prometheus:9090` (the in-cluster Service DNS name).
2. Import `grafan-temlate.json` (**+ → Import** in Grafana 8.5) and pick that data source.



## 🎓 What this project is really for

This repo isn't chasing production scale — it's a deliberately small surface area to actually *understand* every layer of Kubernetes: why a `Service` isn't just a load balancer but also the source of truth for DNS, why RBAC verbs matter, why `:latest` is a trap, why stateful apps and `replicas > 1` don't mix without more thought. The goal is to understand the failure mode behind each setting, not just to copy it from a blog post.

