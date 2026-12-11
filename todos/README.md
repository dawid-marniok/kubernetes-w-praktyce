# ToDos — gotowe manifesty (stan po dniu 4)

Wszystkie obiekty ToDos z dni 2–4 w jednym katalogu, razem z zadaniami z gwiazdką. To ten sam zestaw co
[`labs/todos-dzien4/rozwiazanie/`](../labs/todos-dzien4/rozwiazanie/), sprawdzony na klastrze szkoleniowym.
Przydaje się, gdy chcesz wdrożyć ToDos od zera, odtworzyć je po sprzątaniu albo dogonić grupę przed dniem 5
(chart Helm z dnia 5 zakłada ten stan).

```
Traefik (ns traefik) ──:8080──► web ──:3001──► api ──:27017──► mongo-0 ──► PVC data-mongo-0
                                                  Job mongo-backup ──:27017──┘ ──► PVC todos-backup
```

| Plik | Obiekty | Z którego dnia |
|---|---|---|
| `configmap.yaml` | ConfigMap `todos-config` (`API_HOST`, `API_PORT`, `PORT`) | 2 |
| `serviceaccounts.yaml` | ServiceAccounty `api`, `web`, `mongo`, `mongo-backup`, bez tokenu do API | 4 |
| `mongo.yaml` | headless Service i StatefulSet `mongo` z PVC `data-mongo-0`, UID 999 | 3, 4 |
| `api.yaml` | Deployment i Service `api`, UID 1000, nazwa poda i węzła z Downward API | 2, 4 |
| `web.yaml` | Deployment i Service `web` (nginx), UID 101 | 2, 4 |
| `hpa.yaml` | HPA dla api, 2–4 repliki, 60% CPU | 3 |
| `ingress.yaml` | Ingress `todos` z HTTPS (cert-manager, Let's Encrypt) | 2 |
| `backup.yaml` | PVC `todos-backup` i CronJob `mongo-backup` (codziennie 2:00 UTC) | 3, 4 |
| `networkpolicy.yaml` | ruch przychodzący: default-deny dla ToDos, traefik → web → api → mongo (i backup) | 4 |
| `networkpolicy-egress.yaml` | ruch wychodzący: DNS, web → api, api i backup → mongo | 4 |

Secret `todos-mongo` (hasło do bazy) celowo nie jest w plikach: tworzysz go poleceniem niżej.

Te same ToDos jako trzy release'y Helma (własne charty api i web, gotowy chart MongoDB): [`helm/`](helm/).

## Wdrożenie od zera

Wartości od trenera (te same co w dniu 2). Ustaw je raz w terminalu:

```bash
cd todos
R=<REJESTR>          # np. 123456789012.dkr.ecr.eu-central-1.amazonaws.com/anna (obrazy todos-api i todos-web z lab03)
L=<login>            # Twój login z karty = namespace
D=<DOMENA>           # domena szkolenia
podstaw() { sed -e "s#<REJESTR>#$R#g" -e "s#<login>#$L#g" -e "s#<DOMENA>#$D#g" "$@"; }
```

Sekret bazy, losowe hasło:

```bash
HASLO=$(LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 20)
kubectl create secret generic todos-mongo --from-literal=username=root --from-literal=password="$HASLO" \
  --from-literal=uri="mongodb://root:$HASLO@mongo:27017/todos?authSource=admin"
kubectl label secret todos-mongo app.kubernetes.io/part-of=todos
```

Obiekty, w tej kolejności (konta przed podami, baza przed api):

```bash
kubectl label namespace $L pod-security.kubernetes.io/warn=restricted pod-security.kubernetes.io/audit=restricted --overwrite
kubectl apply -f configmap.yaml -f serviceaccounts.yaml
kubectl apply -f mongo.yaml && kubectl rollout status sts/mongo
podstaw api.yaml web.yaml ingress.yaml | kubectl apply -f -
kubectl apply -f hpa.yaml -f backup.yaml
kubectl rollout status deploy/api && kubectl rollout status deploy/web
kubectl apply -f networkpolicy.yaml -f networkpolicy-egress.yaml
```

Żaden `apply` nie powinien pokazać `Warning: would violate PodSecurity`.

**Masz już ToDos z dnia 2** (mongo jako Deployment, bez dysku): najpierw `kubectl delete deploy/mongo svc/mongo`
(Service mongo staje się headless, a `clusterIP` w istniejącym Service nie da się zmienić), potem kroki wyżej bez tworzenia Secretu.
Zadania z bazy dnia 2 przepadną: ta baza i tak nie miała dysku.
**Masz ToDos z dnia 3:** wystarczą kroki wyżej bez Secretu, PVC `data-mongo-0` i zadania zostają.

## Sprawdzenie

```bash
kubectl get sts,deploy,svc,ingress,hpa,cronjob,sa,networkpolicy,pvc -l app.kubernetes.io/part-of=todos
kubectl get pods -l app.kubernetes.io/part-of=todos \
  -o 'custom-columns=POD:.metadata.name,SA:.spec.serviceAccountName,UID:.spec.securityContext.runAsUser'
kubectl exec deploy/api -- ls /var/run/secrets/kubernetes.io/serviceaccount     # No such file or directory
kubectl exec deploy/api -- touch /x                                            # Read-only file system
kubectl exec deploy/api -- printenv POD_NAME NODE_NAME
kubectl label namespace $L pod-security.kubernetes.io/enforce=restricted --dry-run=server   # bez Warning
curl -s https://todos-$L.$D/api/health                                         # {"status":"ok","db":"connected"}
```

Sieć: pod testowy nie jest ani web, ani api, więc nigdzie się nie dobije (ostrzeżenie `warn` przy `kubectl run` jest w porządku):

```bash
kubectl run nptest --rm -i --restart=Never --image=busybox:1.37 -- sh -c '
  for c in mongo:27017 api:3001 web:80; do
    nc -z -w 3 ${c%:*} ${c#*:} && echo "$c OTWARTE" || echo "$c zablokowane"
  done'                                                                        # 3× zablokowane
```

Backup bez czekania do 2:00:

```bash
kubectl create job --from=cronjob/mongo-backup backup-teraz
kubectl logs -f job/backup-teraz                                               # done dumping…
```

Dlaczego tak, a nie inaczej (UID obrazów, `emptyDir`, porty w politykach): [`labs/todos-dzien4/rozwiazanie/README.md`](../labs/todos-dzien4/rozwiazanie/README.md).

## Sprzątanie (dopiero po szkoleniu)

```bash
kubectl delete -f .
kubectl delete job -l app.kubernetes.io/part-of=todos
kubectl delete pvc data-mongo-0 todos-backup
kubectl delete secret todos-mongo todos-tls
kubectl label namespace $L pod-security.kubernetes.io/warn=baseline pod-security.kubernetes.io/audit=baseline --overwrite
```
