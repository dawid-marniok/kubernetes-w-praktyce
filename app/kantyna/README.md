# Kantyna

> **Na szkoleniu „Kubernetes w praktyce” (dzień 5, observability).** Kopia aplikacji ze szkolenia
> „AIOps w praktyce” z trzema zmianami: trace'y w **każdej** usłudze i w bazie, eksporter metryk
> Postgresa oraz usunięta celowa podatność (SQL injection w `search_menu`) i skrypt-przynęta
> `scripts/backup-db.sh`. Wdrożenie na k8s-sages: sekcja [Na klastrze k8s-sages](#na-klastrze-k8s-sages).

System zamawiania obiadów w firmowej stołówce. Pracownik przegląda menu dnia, składa
zamówienie, płaci kontem pracowniczym i dostaje paragon.

Aplikacja składa się z kilku mikroserwisów, działa na AWS EKS (eu-central-1) i jest w pełni
zinstrumentowana: metryki Prometheus, logi w JSON (Loki) i trace'y OpenTelemetry (Tempo).

## Spis treści

- [Architektura](#architektura)
- [Jak działa zamówienie](#jak-działa-zamówienie)
- [Serwisy](#serwisy)
- [Uruchomienie lokalne](#uruchomienie-lokalne)
- [Testowanie](#testowanie)
- [Konfiguracja](#konfiguracja)
- [Wdrożenie na Kubernetes (Helm)](#wdrożenie-na-kubernetes-helm)
- [Metryki, logi, alerty](#metryki-logi-alerty)
- [Struktura repozytorium](#struktura-repozytorium)
- [Na klastrze k8s-sages](#na-klastrze-k8s-sages)

## Architektura

```
                          +-------------------+
   przeglądarka --------> |  web (nginx, SPA) |
                          |       :8080       |
                          +---------+---------+
                                    | /api/*
                                    v
 +--------------+         +-------------------+          +------------------+
 |   loadgen    | ------> |    orders-api     | -------> |    payments      |
 | ruch syntet. |         |  FastAPI  :8000   |   HTTP   |    Go  :8080     |
 |    :9100     |         +----+---------+----+          +------------------+
 +--------------+              |         |
                               | SQL     | SendMessage
                               v         v
                     +-------------+  +-----------+      +-----------+      +----------+
                     | PostgreSQL  |  |  AWS SQS  | ---> |  worker   | ---> |  AWS S3  |
                     |  17  :5432  |  |  orders   |      |   :9000   |      | paragony |
                     +-------------+  +-----------+      +-----------+      +----------+

 Observability (w klastrze):
   Prometheus + Alertmanager + Grafana  <- /metrics z każdego serwisu
   Loki                                 <- logi JSON ze wszystkich podów
   Tempo                                <- trace'y OTLP
```

## Jak działa zamówienie

1. **web** serwuje stronę (HTML/JS) i przekazuje wszystkie wywołania `/api/*` do `orders-api`.
2. **orders-api** przy starcie tworzy schemat bazy i wypełnia menu (ok. 20 dań), jeśli jest puste.
3. `POST /api/orders` w `orders-api`:
   1. waliduje zamówienie (`employee_id` jako tekst, np. `"e-42"`, oraz lista pozycji `menu_item_id` + `qty`),
   2. liczy kwotę na podstawie cen z bazy,
   3. woła **payments** (`POST /pay`). Odmowa płatności kończy zamówienie błędem i nic nie trafia do bazy,
   4. zapisuje zamówienie i pozycje w **PostgreSQL** w jednej transakcji,
   5. publikuje zdarzenie do kolejki **SQS** (tylko gdy ustawiono `QUEUE_URL`).
4. **worker** odbiera zdarzenia z SQS (long polling), „przygotowuje” zamówienie, zapisuje
   paragon w JSON do **S3** (`receipts/RRRR/MM/DD/<order_id>.json`) i usuwa wiadomość z kolejki.
   Gdy przetwarzanie się nie uda, wiadomość wraca do kolejki, a po 5 próbach trafia do DLQ.
5. **loadgen** generuje ruch o realistycznym profilu dobowym (czas Europe/Warsaw): w nocy ok.
   0,5 req/s, szczyt w porze obiadowej 11:30–13:30, w weekend ok. 30% ruchu. Ruch to w 60%
   przeglądanie menu, 10% wyszukiwanie, 25% zamówienia i 5% sprawdzanie statusu.

Każde żądanie dostaje `trace_id`, który pojawia się w logach i w trace'ach, więc z wpisu w logu
można przejść do całej ścieżki żądania (web → orders-api → payments / Postgres / SQS).

## Serwisy

| Serwis       | Technologia                     | Port              | Rola |
|--------------|---------------------------------|-------------------|------|
| `orders-api` | Python 3.12, FastAPI, psycopg 3 | 8000              | REST API menu i zamówień; Postgres, payments, SQS |
| `payments`   | Go                              | 8080              | Obciążenie konta pracownika (`POST /pay`) |
| `worker`     | Python 3.12, boto3              | 9000 (metryki)    | Konsument SQS, paragony do S3 |
| `web`        | HTML/JS, nginx-unprivileged     | 8080 (lokalnie 8088) | Frontend + proxy `/api/` |
| `loadgen`    | Python asyncio + httpx          | 9100 (metryki)    | Ruch syntetyczny |
| `postgres`   | PostgreSQL 17 (alpine)          | 5432              | Menu i zamówienia |

### Endpointy `orders-api`

| Metoda | Ścieżka                  | Opis |
|--------|--------------------------|------|
| GET    | `/healthz`               | Liveness |
| GET    | `/readyz`                | Readiness (sprawdza połączenie z bazą) |
| GET    | `/version`               | Wersja i wariant builda |
| GET    | `/api/menu`              | Menu dnia (`{"items": [...]}`) |
| GET    | `/api/menu/search?q=`    | Wyszukiwanie w menu po nazwie i kategorii |
| POST   | `/api/orders`            | Złożenie zamówienia |
| GET    | `/api/orders/{id}`       | Status zamówienia |
| GET    | `/metrics`               | Metryki Prometheus |
| GET    | `/docs`                  | Swagger UI (OpenAPI) |

## Uruchomienie lokalne

Wymagania: Docker z Compose v2. Opcjonalnie `jq`, `uv` (testy Pythona) i `make`.

```bash
docker compose up -d --build
docker compose ps
```

| Co | Adres |
|----|-------|
| Aplikacja (UI) | <http://localhost:8088> |
| Swagger orders-api | <http://localhost:8000/docs> |
| Metryki orders-api / payments / worker | `localhost:8000/metrics`, `localhost:8080/metrics`, `localhost:9000/metrics` |

Lokalnie nie ma SQS ani S3, więc worker startuje i czeka (wpisuje to do logów). Zamówienia
i tak przechodzą przez payments i trafiają do bazy.

Zatrzymanie (razem z danymi bazy):

```bash
docker compose down -v
```

## Testowanie

### 1. Ręcznie w przeglądarce

Otwórz <http://localhost:8088>, dodaj kilka dań do koszyka, wpisz numer pracownika i kliknij
**Zamów**. Numer zamówienia trafia do pola statusu, gdzie można śledzić jego stan.

### 2. Smoke test API (curl)

```bash
curl -s localhost:8000/healthz
curl -s localhost:8000/readyz
curl -s localhost:8000/version

curl -s localhost:8000/api/menu | jq '.items[:3]'
curl -s 'localhost:8000/api/menu/search?q=pierog' | jq

ORDER_ID=$(curl -s -X POST localhost:8000/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"employee_id": "e-42", "items": [{"menu_item_id": 1, "qty": 2}]}' | jq -r .id)
curl -s "localhost:8000/api/orders/${ORDER_ID}" | jq
```

Oczekiwany wynik: `POST` zwraca `201` z `id`, `total_pln` i `transaction_id` z payments.
Błędne dane (np. pusta lista `items` albo `qty` > 50) dają `422` z opisem błędu walidacji.

To samo przez frontend (sprawdza proxy nginx):

```bash
curl -s localhost:8088/api/menu | jq '.items | length'
```

### 3. Testy jednostkowe

```bash
make test               # wszystko
make test-orders-api    # pytest (uv) — API, walidacja, flagi
make test-payments      # go test w kontenerze golang:1.23
```

Bez `make`:

```bash
cd orders-api && uv run pytest -q
docker run --rm -v "$PWD/payments:/src" -w /src golang:1.23 go test ./...
```

### 4. Ruch i testy obciążeniowe

Ciągły ruch o profilu dobowym (loadgen):

```bash
docker compose --profile loadgen up -d loadgen
PEAK_RPS=20 docker compose --profile loadgen up -d loadgen   # mocniej
docker compose --profile loadgen stop loadgen
```

Jednorazowe testy k6 (bez instalacji k6, w kontenerze w sieci Compose):

```bash
# stałe obciążenie: RATE req/s przez DURATION
docker run --rm -i --network kantyna_default \
  -e BASE_URL=http://orders-api:8000 -e RATE=20 -e DURATION=2m \
  grafana/k6 run - < load/k6/steady.js

# skok ruchu: 10 → PEAK_RPS req/s, ok. 6 min, próg p95 < 500 ms dla menu
docker run --rm -i --network kantyna_default \
  -e BASE_URL=http://orders-api:8000 -e PEAK_RPS=100 \
  grafana/k6 run - < load/k6/spike.js
```

### 5. Metryki, logi, trace'y

```bash
# ruch i błędy per endpoint
curl -s localhost:8000/metrics | grep -E '^http_requests_total'
# biznes: liczba i wartość zamówień
curl -s localhost:8000/metrics | grep -E '^(orders_created_total|order_value_pln_total)'
# pula połączeń do bazy
curl -s localhost:8000/metrics | grep -E '^db_pool'
# payments
curl -s localhost:8080/metrics | grep -E '^payments_'

# logi JSON (jedna linia = jeden obiekt)
docker compose logs -f orders-api
docker compose logs orders-api --no-log-prefix | grep '^{' | jq -c '{ts, level, msg, route, status, duration_ms, trace_id}'
```

### 6. Testy odporności (flagi runtime)

Każdy serwis co 15 s wczytuje flagi z `deploy/local/flags.json` (lokalnie) albo z ConfigMapy
`kantyna-flags` (Kubernetes). Zmiana działa bez restartu, co pozwala sprawdzić zachowanie
aplikacji, metryk i alertów przy degradacji.

Przykład: opóźnienie płatności.

```bash
# 1. w deploy/local/flags.json ustaw:  "payments": { "latency_ms": 1500, ... }
# 2. po ok. 15 s:
time curl -s -X POST localhost:8000/api/orders -H 'Content-Type: application/json' \
  -d '{"employee_id": "e-1", "items": [{"menu_item_id": 1, "qty": 1}]}' > /dev/null
# 3. przywróć 0
```

Inne przydatne scenariusze:

| Ustawienie | Czego się spodziewać |
|------------|----------------------|
| `orders-api.error_rate: 0.3` | ok. 30% odpowiedzi `/api/*` to `500`, w logach `ERROR` ze stack trace'em |
| `payments.error_rate: 0.5` | połowa zamówień odrzucona (`payments_failed_total` rośnie) |
| `orders-api.slow_menu_query: true` | wyraźnie wolniejsze `GET /api/menu`, więcej zapytań do bazy |
| `worker.fail_rate: 0.5` | wiadomości wracają do kolejki (na AWS: rośnie backlog, potem DLQ) |

Na Kubernetes te same flagi zmienia się w ConfigMapie:

```bash
kubectl -n <namespace> edit configmap kantyna-flags
```

Pełna lista flag jest w sekcji [Flagi runtime](#flagi-runtime).

### 7. Chart Helm

```bash
make helm-lint
make helm-template REGISTRY=<registry> VERSION=1.0.0 | less
helm template kantyna deploy/helm/kantyna | kubectl apply --dry-run=client -f -
```

## Konfiguracja

### Zmienne środowiskowe

| Zmienna           | Serwis             | Opis | Domyślnie lokalnie |
|-------------------|--------------------|------|--------------------|
| `DATABASE_URL`    | orders-api         | Connection string do Postgresa | `postgresql://kantyna:kantyna@postgres:5432/kantyna` |
| `PAYMENTS_URL`    | orders-api         | Adres serwisu payments | `http://payments:8080` |
| `QUEUE_URL`       | orders-api, worker | URL kolejki SQS (pusty = wyłączone) | brak |
| `RECEIPTS_BUCKET` | worker             | Bucket S3 na paragony | brak |
| `AWS_REGION`      | orders-api, worker | Region AWS | `eu-central-1` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | orders-api | Endpoint OTLP dla trace'ów (pusty = bez eksportu) | brak |
| `FLAGS_FILE`      | wszystkie          | Ścieżka do pliku z flagami | `/etc/kantyna/flags/flags.json` |
| `APP_VERSION`     | wszystkie (build)  | Wersja w `/version` i metrykach | `0.0.0-dev` |
| `APP_VARIANT`     | wszystkie (build)  | Wariant builda | `stable` |
| `ORDERS_API_UPSTREAM` | web            | Upstream nginx dla `/api/` | `orders-api:8000` |
| `BASE_URL`        | loadgen            | Adres docelowy ruchu | `http://orders-api:8000` |
| `PEAK_RPS`        | loadgen            | Req/s w szczycie obiadowym | `5` |

### Warianty builda (`APP_VARIANT`)

| Wariant      | Opis |
|--------------|------|
| `stable`     | Domyślny build produkcyjny |
| `receipt-v2` | Nowy format paragonu (dane do faktury) |
| `menu-v2`    | Przebudowane pobieranie menu |

### Flagi runtime

Domyślne (neutralne) wartości są w [`deploy/local/flags.json`](deploy/local/flags.json).
Każdą flagę można też ustawić zmienną środowiskową (nazwa w `UPPER_SNAKE_CASE`).

| Serwis     | Flaga                    | Typ    | Opis |
|------------|--------------------------|--------|------|
| orders-api | `error_rate`             | float  | Odsetek żądań kończonych syntetycznym 5xx |
| orders-api | `memory_leak_mb_per_min` | int    | Przyrost zajętej pamięci (testy limitów pamięci) |
| orders-api | `cpu_burn`               | bool   | Dodatkowe obciążenie CPU na żądanie (throttling, autoskalowanie) |
| orders-api | `db_pool_leak`           | bool   | Część połączeń nie wraca do puli (wyczerpanie puli) |
| orders-api | `slow_menu_query`        | bool   | Niezoptymalizowana ścieżka zapytań menu (latencja, SLO) |
| orders-api | `log_noise`              | bool   | Dodatkowe logi z opiniami klientów (obciążenie pipeline'u logów) |
| orders-api | `feedback_text`          | string | Treść opinii klienta dołączana do tych logów |
| payments   | `latency_ms`             | int    | Dodatkowe opóźnienie płatności |
| payments   | `latency_jitter_ms`      | int    | Losowy jitter dodany do opóźnienia |
| payments   | `error_rate`             | float  | Odsetek odrzuconych płatności (`502`) |
| worker     | `processing_delay_ms`    | int    | Dodatkowy czas przetwarzania wiadomości (backlog) |
| worker     | `fail_rate`              | float  | Odsetek wiadomości, których przetwarzanie się nie udaje |
| loadgen    | `peak_rps`               | float  | Req/s w szczycie obiadowym (nadpisuje `PEAK_RPS`) |
| loadgen    | `multiplier`             | float  | Mnożnik całego ruchu, np. `4` na demo obciążenia |

## Wdrożenie na Kubernetes (Helm)

Chart: [`deploy/helm/kantyna`](deploy/helm/kantyna).

```bash
make ecr-login
make build push VERSION=1.0.0

helm upgrade --install kantyna deploy/helm/kantyna \
  --namespace <namespace> --create-namespace \
  --set global.imageRegistry=<account>.dkr.ecr.eu-central-1.amazonaws.com \
  --set global.imageTag=1.0.0 \
  --set global.queueUrl=<sqs-url> \
  --set global.receiptsBucket=<bucket> \
  --set metrics.serviceMonitor.enabled=true \
  --set prometheusRule.enabled=true
```

- Uprawnienia do SQS i S3 dają role IAM przypięte przez **EKS Pod Identity** do ServiceAccountów
  `kantyna-orders-api` i `kantyna-worker`.
- Wariant builda: `make build push VERSION=1.1.0 VARIANT=receipt-v2` (tagi `:1.1.0` i `:1.1.0-receipt-v2`).
- Wycofanie wydania: `helm rollback kantyna -n <namespace>`.

## Metryki, logi, alerty

- Każdy serwis wystawia `/metrics` (orders-api `:8000`, payments `:8080`, worker `:9000`,
  loadgen `:9100`). Na klastrze Prometheus zbiera je przez `ServiceMonitor`.
- Najważniejsze sygnały: ruch, błędy i latencja per endpoint (`http_requests_total`,
  `http_request_duration_seconds`), płatności (`payments_*`), backlog kolejki
  (`worker_queue_visible_messages`), pula połączeń (`db_pool_*`), wersja (`kantyna_build_info`).
- Logi: JSON na stdout z polami `ts`, `level`, `service`, `version`, `msg`, `route`, `status`,
  `duration_ms`, `trace_id`, `span_id` (zbiera je Loki).
- Trace'y: OTLP gRPC do Tempo z każdej usługi, jeden trace na zamówienie: `loadgen` → `web` (nginx,
  `ngx_otel_module`) → `orders-api` (FastAPI, httpx, zapytania SQL, SQS) → `payments` (Go, `otelhttp`)
  → `worker` (kontekst z atrybutów wiadomości SQS, S3). Szczegóły w [Na klastrze k8s-sages](#na-klastrze-k8s-sages).
- Alerty (`PrometheusRule`): `KantynaHighErrorRate`, `KantynaHighLatencyP95`,
  `KantynaPaymentsFailing`, `KantynaPodCrashLooping`, `KantynaPodOOMKilled`,
  `KantynaQueueBacklog`, `KantynaDBPoolExhausted`. Procedury dla każdego alertu są w
  [`runbooks/`](runbooks/).

## Struktura repozytorium

```
.
├── orders-api/            # FastAPI: menu i zamówienia (+ testy pytest)
├── payments/              # Go: płatności (+ go test)
├── worker/                # konsument SQS, paragony do S3
├── web/                   # frontend + nginx
├── loadgen/               # generator ruchu syntetycznego
├── load/k6/               # scenariusze k6 (steady, spike)
├── deploy/
│   ├── helm/kantyna/      # chart Helm
│   └── local/flags.json   # flagi runtime dla Docker Compose
├── runbooks/              # procedury dla alertów
├── k8s-sages/             # wdrożenie na klaster szkoleniowy: deploy.sh, values, dashboard
├── scenariusz.sh          # awarie na zawołanie (flagi w ConfigMapie kantyna-flags)
├── docker-compose.yml
└── Makefile
```

## Na klastrze k8s-sages

### Co jest w trace'ach

```
loadgen      klient orders_create                       ← każde żądanie generatora to nowy trace
  web          POST /api                                 ← nginx, ngx_otel_module (obraz *-alpine-otel)
    orders-api   POST /api/orders                        ← FastAPI
      orders-api   db pool acquire                       ← czekanie na połączenie z puli (db_pool_leak!)
      orders-api   SELECT menu_items / INSERT orders …   ← każde zapytanie SQL, db.statement w atrybutach
      orders-api   POST → payments POST /pay             ← httpx → Go otelhttp
                     payments bank authorize             ← tu siedzi opóźnienie z flagi latency_ms
      orders-api   SQS.SendMessage                       ← traceparent w atrybutach wiadomości
      worker       orders process                        ← CONSUMER, ten sam trace co żądanie HTTP
        worker       kitchen prepare                     ← processing_delay_ms, fail_rate
        worker       S3.PutObject / SQS.DeleteMessage
```

Logi wszystkich usług to JSON z `trace_id` (nginx też), więc w Grafanie: log → trace (Loki → Tempo)
i span → logi (Tempo → Loki, po etykiecie `app` = `service.name`). Spany SQL to własny kursor
`TracedAsyncCursor` w `orders-api/app/telemetry.py`: `opentelemetry-instrumentation-psycopg` przy
kursorze async zamyka span przed wykonaniem zapytania (czas ok. 30 µs zamiast realnego).

Metryki: ServiceMonitory dla orders-api, payments, worker, loadgen i Postgresa (sidecar
`postgres-exporter` z quay.io). Dashboard: `k8s-sages/dashboard.yaml` (Grafana → Dashboards →
„Kantyna: aplikacja”), alerty z `PrometheusRule` z `for: 1m` na demo.

### Wdrożenie (raz, ok. 10 min)

| Krok | Co | Komenda | Wpływ na klaster |
|------|----|---------|------------------|
| 1 | Obrazy do ECR (`trener/kantyna/*:1.0.1`) | `make ecr-login build push VERSION=1.0.1 REGISTRY=<konto>.dkr.ecr.eu-central-1.amazonaws.com/trener` | brak |
| 2 | SQS + DLQ, S3, role IAM, Pod Identity (namespace `kantyna`) | trener: Terraform w repo trenera (zasoby konta szkoleniowego) | brak (tylko AWS) |
| 3 | Chart + dashboard | `k8s-sages/deploy.sh` | namespace `kantyna`, ok. 0,6 CPU requestów, 1 obraz z Docker Hub (`postgres:17-alpine`) |

Sprzątanie po szkoleniu: `k8s-sages/deploy.sh --usun`, potem `terraform destroy` zasobów AWS (trener).

Lokalnie z trace'ami (Jaeger na :16686, moto zamiast SQS/S3):
`docker compose -f docker-compose.yml -f docker-compose.otel.yml --profile loadgen up -d --build`.

### Scenariusze na demo (flagi w ConfigMapie `kantyna-flags`)

`./scenariusz.sh <nazwa>` (`wolne-platnosci`, `bledy`, `odmowy`, `n-plus-1`, `kolejka`, `ruch`, `reset`, `pokaz`) albo `kubectl -n kantyna edit configmap kantyna-flags`; zmiana działa po 1–3 min (kubelet odświeża zamontowaną ConfigMapę z opóźnieniem), bez restartu. Po demie
przywróć wartości neutralne (`./deploy.sh` nadpisuje ConfigMapę wartościami z chartu).

| Flaga | Metryka / alert | Trace | Log |
|-------|-----------------|-------|-----|
| `loadgen.multiplier: 4` | żądania /s ×4, CPU podów | więcej trace'ów, ta sama struktura | — |
| `payments.latency_ms: 1500` | p95 > 1 s, `KantynaHighLatencyP95` | długi span `bank authorize` w payments | `duration_ms` w logu payments |
| `orders-api.error_rate: 0.3` | 5xx na dashboardzie, `KantynaHighErrorRate` | czerwone spany od loadgena do orders-api, wyjątek w spanie | `ERROR` ze stack trace'em i `trace_id` |
| `payments.error_rate: 0.5` | `payments_failed_total`, `KantynaPaymentsFailing` | `bank authorize` z błędem, 402 w orders-api | `WARN Payment failed` |
| `orders-api.slow_menu_query: true` | p95 `/api/menu` w górę | N+1: ok. 20 spanów `SELECT menu_items` w jednym żądaniu | — |
| `orders-api.db_pool_leak: true` | pula w użyciu → 100%, `KantynaDBPoolExhausted` | rosnący span `db pool acquire` | timeouty puli |
| `orders-api.cpu_burn: true` | CPU i throttling orders-api | dłuższy span `POST /api/orders` bez dzieci | — |
| `worker.processing_delay_ms: 3000` | kolejka rośnie, `KantynaQueueBacklog` | długi `kitchen prepare` w workerze | — |
