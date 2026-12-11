# ToDos z Helma: trzy release'y (mongo, api, web)

Te same ToDos co manifesty w [`../`](../), ale wdrażane Helmem, każdy składnik jako osobny release:

| Release | Chart | Obiekty |
|---|---|---|
| `mongo` | gotowy [`groundhog2k/mongodb`](https://github.com/groundhog2k/helm-charts/tree/master/charts/mongodb) 0.8.6 + [`mongo-values.yaml`](mongo-values.yaml) | StatefulSet `mongo`, Service `mongo` i `mongo-internal` (headless), SA `mongo`, NetworkPolicy `mongo` |
| `api` | [`todos-api/`](todos-api/) | Deployment, Service, HPA (2–4) i SA `api`, NetworkPolicy `api-from-web` |
| `web` | [`todos-web/`](todos-web/) | Deployment, Service i SA `web`, Ingress `todos`, NetworkPolicy `web-from-traefik` |

```
Traefik (ns traefik) ──:8080──► web ──:3001──► api ──:27017──► mongo-0 ──► PVC
   release web                     release api        release mongo
```

Nazwy i selektory są jak w dniu 4 (`api`, `web`, `mongo`, `app: todos-api|todos-web|todos-mongo`, `app.kubernetes.io/part-of: todos`):
adres w Secrecie, polityki sieciowe i komendy z labów działają bez zmian. Skutek: jedne ToDos na namespace.

Secret `todos-mongo` nie jest w żadnym chartcie. Wszystkie trzy release'y tylko go czytają, więc hasło nie trafia
do values ani do historii release'u (`helm get values` pokazałby je każdemu z dostępem do namespace'u).

## Dlaczego taki chart dla MongoDB

Własnej bazy nie musisz pisać od zera: do typowych usług są gotowe charty. Wybierając, sprawdź, czyj obraz
uruchamia, czy działa bez roota i czy da się podać hasło z istniejącego Secretu.

- **groundhog2k/mongodb** (wybrany): oficjalny obraz `mongo` (ten sam co w dniach 2–4), zwykły StatefulSet z dyskiem,
  domyślnie bez roota i z systemem plików tylko do odczytu. Do Pod Security `restricted` brakuje tylko `seccompProfile`
  (jest w `mongo-values.yaml`),
- **Bitnami `mongodb`**: najpopularniejszy, ale od 2025 darmowe obrazy są tylko w `bitnamilegacy`, bez aktualizacji,
- **operator MongoDB** (MongoDB Controllers for Kubernetes): CRD-y i operator na cały klaster. Ma sens przy replica
  secie i wielu bazach. Jak działa operator bazy, widzisz w lab18 (CloudNativePG).

Chart domyślnie uruchamia `mongo:8.3`, w `mongo-values.yaml` jest przypięte `7.0` jak w kursie. Etykieta
`app.kubernetes.io/version` na StatefulSecie i tak pokazuje `8.3.18`: Helm bierze ją z `appVersion` chartu, nie z tagu.

## Wdrożenie od zera

```bash
cd todos/helm
R=<REJESTR>          # np. 123456789012.dkr.ecr.eu-central-1.amazonaws.com/anna
L=<login>
D=<DOMENA>

HASLO=$(LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 20)
kubectl create secret generic todos-mongo --from-literal=username=root --from-literal=password="$HASLO" \
  --from-literal=uri="mongodb://root:$HASLO@mongo:27017/todos?authSource=admin"
kubectl label secret todos-mongo app.kubernetes.io/part-of=todos

helm repo add groundhog2k https://groundhog2k.github.io/helm-charts/ && helm repo update groundhog2k
helm upgrade --install mongo groundhog2k/mongodb --version 0.8.6 -f mongo-values.yaml
kubectl rollout status sts/mongo

helm upgrade --install api ./todos-api --set image.registry=$R
helm upgrade --install web ./todos-web --set image.registry=$R --set ingress.host=todos-$L.$D
kubectl rollout status deploy/api && kubectl rollout status deploy/web
```

Bez `image.registry` albo `ingress.host` `helm` kończy się komunikatem `Ustaw …`, a nie podem z obrazem `/todos-api:1.0.0`.

## Przejście z manifestów (dzień 4), z zachowaniem zadań

StatefulSetu `mongo` z dnia 4 Helm nie przejmie: chart ma inny selektor i inny `serviceName`, a tych pól
w StatefulSecie nie da się zmienić. Usuwasz więc obiekty z dnia 4, a zostawiasz Secret, certyfikat, backup i dysk:

```bash
cd todos
kubectl delete -f api.yaml -f web.yaml -f hpa.yaml -f ingress.yaml -f mongo.yaml -f configmap.yaml \
  -f networkpolicy.yaml -f networkpolicy-egress.yaml
kubectl delete sa api web mongo
kubectl wait --for=delete pod/mongo-0 --timeout=90s
# zostają: Secret todos-mongo i todos-tls, PVC data-mongo-0, CronJob mongo-backup z PVC todos-backup i SA mongo-backup
```

Potem kroki z „Wdrożenie od zera” **bez tworzenia Secretu**, a mongo z flagą, która podpina stary dysk zamiast nowego PVC:

```bash
cd helm
helm upgrade --install mongo groundhog2k/mongodb --version 0.8.6 -f mongo-values.yaml \
  --set storage.persistentVolumeClaimName=data-mongo-0
```

Ta flaga musi być przy każdym kolejnym `helm upgrade` mongo (albo wpisz ją do `mongo-values.yaml`). Bez niej chart
dokłada do StatefulSetu `volumeClaimTemplates`, a tego pola nie da się zmienić: upgrade kończy się błędem `Forbidden`.

Backup z dnia 3 działa dalej z manifestu [`../backup.yaml`](../backup.yaml): łączy się z `mongo:27017`, a polityka
mongo wpuszcza pody `app: todos-backup`. Polityk egress z dnia 4 w chartach nie ma.

## Sprawdzenie

```bash
helm list                                                             # mongo, api, web: deployed
kubectl get sts,deploy,svc,ingress,hpa,sa,networkpolicy,pvc -l app.kubernetes.io/part-of=todos
curl -s https://todos-$L.$D/api/health                                # {"status":"ok","db":"connected"}
curl -s https://todos-$L.$D/api/todos                                 # przy przejściu: zadania z dnia 4

kubectl run nptest --rm -i --restart=Never --image=busybox:1.37 -- sh -c '
  for c in mongo:27017 api:3001 web:80; do
    nc -z -w 3 ${c%:*} ${c#*:} && echo "$c OTWARTE" || echo "$c zablokowane"
  done'                                                               # 3× zablokowane
```

Zmiana wartości to nowa rewizja jednego release'u, reszta nie drgnie:

```bash
helm upgrade web ./todos-web --reuse-values --set replicas=3
helm history web
helm rollback web 1
```

## Sprzątanie (dopiero po szkoleniu)

```bash
helm uninstall web api mongo
kubectl delete pvc data-mongo-0 mongodb-volume-mongo-0 --ignore-not-found   # PVC ze StatefulSetu zostaje po uninstall
kubectl delete secret todos-mongo todos-tls
```
