#!/usr/bin/env bash
# Awaria na zawołanie w Kantynie (namespace kantyna): zmienia ConfigMapę kantyna-flags.
# Usługi czytają flagi co 15 s, ale kubelet odświeża zamontowaną ConfigMapę z opóźnieniem: efekt po 1–3 min
# (próba 22.10: ok. 2,5 min). Alert z for: 1m odpala ok. 2 min później.
#
# Użycie: ./scenariusz.sh <scenariusz> [...]     kilka naraz: ./scenariusz.sh ruch wolne-platnosci
#         ./scenariusz.sh reset                  wartości neutralne (ruch ×2)
#         ./scenariusz.sh pokaz                  bieżące flagi
#
#   ruch              loadgen.multiplier 4         więcej żądań, CPU podów w górę
#   wolne-platnosci   payments.latency_ms 1500     p95 > 1 s, KantynaHighLatencyP95, długi span „bank authorize”
#   bledy             orders-api.error_rate 0.3    5xx, KantynaHighErrorRate, ERROR ze stack trace'em, czerwone trace'y
#   odmowy            payments.error_rate 0.5      402 w orders-api, KantynaPaymentsFailing
#   n-plus-1          orders-api.slow_menu_query   ok. 20 spanów SELECT w jednym GET /api/menu
#   kolejka           worker.processing_delay_ms 3000   rośnie kolejka SQS, KantynaQueueBacklog
set -euo pipefail
NS="${NS:-kantyna}"
CM=kantyna-flags

[[ $# -gt 0 ]] || { sed -n '2,17p' "$0"; exit 1; }

obecne=$(kubectl -n "$NS" get configmap "$CM" -o jsonpath='{.data.flags\.json}')
if [[ $1 == pokaz ]]; then echo "$obecne"; exit 0; fi

nowe=$(python3 - "$obecne" "$@" <<'EOF'
import json, sys
f = json.loads(sys.argv[1])
NEUTRALNE = {
    "orders-api": {"error_rate": 0.0, "memory_leak_mb_per_min": 0, "cpu_burn": False, "db_pool_leak": False,
                   "slow_menu_query": False, "log_noise": False, "feedback_text": ""},
    "payments": {"latency_ms": 0, "latency_jitter_ms": 0, "error_rate": 0.0},
    "worker": {"processing_delay_ms": 0, "fail_rate": 0.0},
    "loadgen": {"peak_rps": 12, "multiplier": 2.0},
}
SCENARIUSZE = {
    "ruch": ("loadgen", "multiplier", 4.0),
    "wolne-platnosci": ("payments", "latency_ms", 1500),
    "bledy": ("orders-api", "error_rate", 0.3),
    "odmowy": ("payments", "error_rate", 0.5),
    "n-plus-1": ("orders-api", "slow_menu_query", True),
    "kolejka": ("worker", "processing_delay_ms", 3000),
}
for nazwa in sys.argv[2:]:
    if nazwa == "reset":
        f = json.loads(json.dumps(NEUTRALNE))
    elif nazwa in SCENARIUSZE:
        sekcja, klucz, wartosc = SCENARIUSZE[nazwa]
        f.setdefault(sekcja, {})[klucz] = wartosc
    else:
        sys.exit(f"Nieznany scenariusz: {nazwa} (dostępne: reset, {', '.join(SCENARIUSZE)})")
print(json.dumps(f, indent=2, ensure_ascii=False))
EOF
)

kubectl -n "$NS" patch configmap "$CM" --type merge \
  -p "$(python3 -c 'import json,sys; print(json.dumps({"data": {"flags.json": sys.argv[1]}}))' "$nowe")" >/dev/null
echo "Flagi ustawione ($*). Efekt po 1–3 min. Podgląd: $0 pokaz"
