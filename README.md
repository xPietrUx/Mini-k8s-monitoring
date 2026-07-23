# 🩺 Mini K8s Monitoring

> A hands-on Kubernetes playground: three artificially-stressed microservices, scraped by Prometheus via auto-discovery, visualized in Grafana — hardened from "it works" to "I'd defend every line in a code review."

![Kubernetes](https://img.shields.io/badge/Kubernetes-Minikube-326CE5?logo=kubernetes&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-v2.35.0-E6522C?logo=prometheus&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-8.5.0-F46800?logo=grafana&logoColor=white)
![Python](https://img.shields.io/badge/Python-Flask-3776AB?logo=python&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-Express-339933?logo=node.js&logoColor=white)
![Status](https://img.shields.io/badge/status-actively%20hardened-brightgreen)

---

![Grafana Dashboard](docs/images/grafana.png)
![Prometheus Targets](docs/images/prometheus-data.png)

## 📖 The story

This started as a small demo: a couple of Flask/Express services generating fake CPU, memory, and I/O load, wired up to Prometheus and Grafana just to *see the numbers move*. Nothing fancy — hardcoded passwords, `:latest` tags, root containers, no RBAC, no persistence.

Then it got the treatment a real project deserves: a full pass through security, reliability, and observability best practices — one deliberate, understood fix at a time, no copy-pasted YAML without knowing why it's there. What's below is the result: still a learning project at heart, but one that now holds up to scrutiny.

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

## 🔒 Security & reliability — what got fixed, and why

Every item below was a real bug or footgun found in the original setup, fixed deliberately rather than cargo-culted:

| ✅ | Fix | Why it matters |
|---|---|---|
| 💽 | Grafana runs on a real `PersistentVolumeClaim` | Dashboards and settings used to vanish on every pod restart |
| 🔑 | Admin password lives in a `Secret`, not `value: "admin"` in plain YAML | Secrets shouldn't be readable by anyone who can `git blame` |
| 🏷️ | Explicit image tags (`v1.0.0`) instead of `:latest` + `imagePullPolicy: Never` | `:latest` + `IfNotPresent` silently serves stale code after a rebuild — a classic "why isn't my change showing up" trap |
| 💓 | `livenessProbe` **and** `readinessProbe` on every app pod | Readiness ≠ liveness: one stops traffic, the other triggers an actual restart of a hung process |
| 🛡️ | `securityContext`: non-root (UID 1000), `capabilities.drop: [ALL]`, no privilege escalation | None of these apps need root — so none of them get it |
| 🎯 | Dedicated `ServiceAccount` + least-privilege `Role` for Prometheus | `get/list/watch` on pods, scoped to one namespace — nothing more, verified with `kubectl auth can-i` |
| 🔍 | Kubernetes-native service discovery instead of a static target list | New service, right labels → picked up automatically, no manual Prometheus config edits |

## 🧭 Known gaps — the honest backlog

Not everything is fixed yet, and that's intentional — better to list it than pretend it's not there:

- 🐛 `flask==2.0.1` / `werkzeug==2.0.1` in `cpu_service` and `memory_service` have documented CVEs — audit (`pip-audit`) planned, not yet run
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



## 🎓 What this project is really for

This repo isn't chasing production scale — it's a deliberately small surface area to actually *understand* every layer of Kubernetes: why a `Service` isn't just a load balancer but also the source of truth for DNS, why RBAC verbs matter, why `:latest` is a trap, why stateful apps and `replicas > 1` don't mix without more thought. Every fix here was made after understanding the failure mode it prevents — not copied from a blog post.

