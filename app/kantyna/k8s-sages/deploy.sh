#!/usr/bin/env bash
# Kantyna na k8s-sages: namespace kantyna, chart z ../deploy/helm/kantyna, dashboard Grafany.
# Wymaga: obrazy w ECR (trener/kantyna/*:1.0.1, `make build push` z katalogu wyżej),
#         zasoby AWS z Terraform trenera (setup/kantyna/infra), stos observability w monitoring.
# Użycie: ./deploy.sh            # instalacja / aktualizacja
#         ./deploy.sh --usun     # helm uninstall + namespace (zasoby AWS zostają: terraform destroy)
set -euo pipefail
cd "$(dirname "$0")"
KCTX="${KCTX:-k8s-sages}"
k() { kubectl --context "$KCTX" "$@"; }

if [[ ${1:-} == --usun ]]; then
  helm --kube-context "$KCTX" uninstall kantyna -n kantyna --ignore-not-found
  k delete namespace kantyna --ignore-not-found
  exit 0
fi

KONTO="${KONTO:-$(aws sts get-caller-identity --query Account --output text)}"   # w values.yaml jest <konto>
k create namespace kantyna --dry-run=client -o yaml | k apply -f -
sed "s/<konto>/$KONTO/g" values.yaml | helm --kube-context "$KCTX" upgrade --install kantyna ../deploy/helm/kantyna \
  -n kantyna -f - --wait --timeout 10m
k apply -f dashboard.yaml

k -n kantyna get pods
echo
echo "Aplikacja:  https://kantyna.k8s.marniok.dev  (certyfikat Let's Encrypt po ok. 1 min)"
echo "Grafana:    Dashboards → Kantyna: aplikacja;  Explore → Tempo → {resource.service.name=\"orders-api\"}"
echo "Flagi:      kubectl -n kantyna edit configmap kantyna-flags  (działają po 1–3 min, bez restartu)"
