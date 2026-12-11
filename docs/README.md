# Ściągi

Teoria do tematów ze slajdów, do czytania w trakcie labów i po szkoleniu. Pliki `.md` czytasz w VS Code (podgląd: Ctrl+Shift+V / Cmd+Shift+V) albo na GitHubie, pliki `.html` otwierasz w przeglądarce (dwuklik w Finderze / Eksploratorze albo `open plik.html`).

Katalogi dochodzą razem z labami danego dnia (`git pull`).

Gdzie śledzić DevOps, AI w DevOps i Kubernetesa po szkoleniu: [zrodla.md](zrodla.md).

| Katalog | Dzień | Co jest w środku |
|---|---|---|
| [`docker/`](docker/) | 1 | [podstawy Dockera i komendy](docker/podstawy.md), [tmpfs](docker/tmpfs.md) |
| [`k8s/01-stack/`](k8s/01-stack/) | 2 | [mapa całego stacku: AWS, klaster i ToDos dzień po dniu](k8s/01-stack/stack.html) (HTML), [opis](k8s/01-stack/README.md) |
| [`k8s/02-podstawy/`](k8s/02-podstawy/) | 2 | [kubectl: podstawowe komendy z opisem](k8s/02-podstawy/README.md), [jak działa Kubernetes](k8s/02-podstawy/jak-dziala-kubernetes.html) (HTML) |
| [`k8s/03-lokalnie/`](k8s/03-lokalnie/) | 2, 5 | [Kubernetes na laptopie: kind, minikube, k3d i inne](k8s/03-lokalnie/README.md) |
| [`k8s/04-deployment/`](k8s/04-deployment/) | 2 | [Deployment od środka: rollout, sondy, strategie](k8s/04-deployment/README.md), [sondy](k8s/04-deployment/sondy.md), [strategie wdrożeń](k8s/04-deployment/strategie-wdrozen.md), [wizualizacja](k8s/04-deployment/deployment.html) (HTML) |
| [`k8s/05-ingress-gateway/`](k8s/05-ingress-gateway/) | 2 | [Service, Ingress, Gateway API](k8s/05-ingress-gateway/README.md) (z tabelą [kiedy Ingress, kiedy Gateway API](k8s/05-ingress-gateway/README.md#kiedy-ingress-kiedy-gateway-api)), [cert-manager i TLS](k8s/05-ingress-gateway/cert-manager.md), [on-prem: co zamiast load balancera chmury](k8s/05-ingress-gateway/on-prem.md), [diagram ruchu](k8s/05-ingress-gateway/diagram.html) (HTML), [canary w Gateway API: jak wagi dzielą ruch](k8s/05-ingress-gateway/canary.html) (HTML) |
| [`k8s/06-rejestr/`](k8s/06-rejestr/) | 2 | [skąd klaster ma dostęp do ECR i kiedy potrzebny jest Secret docker-registry](k8s/06-rejestr/ecr.html) (HTML) |
| [`k8s/07-storage/`](k8s/07-storage/) | 3 | [PVC, PV i StorageClass, rodzaje klas, statyczne PV](k8s/07-storage/README.md), [wizualizacja](k8s/07-storage/storage.html) (HTML) |
| [`k8s/08-autoskalowanie/`](k8s/08-autoskalowanie/) | 3 | [HPA, VPA, KEDA (też po metryce z Prometheusa), in-place resize i skalowanie węzłów](k8s/08-autoskalowanie/README.md), [diagramy i symulator HPA](k8s/08-autoskalowanie/autoskalowanie.html) (HTML) |
| [`k8s/09-planowanie/`](k8s/09-planowanie/) | 3 | [scheduler, affinity, taints, PDB, cordon i drain](k8s/09-planowanie/README.md), [symulacje](k8s/09-planowanie/planowanie.html) (HTML) |
| [`k8s/10-rbac/`](k8s/10-rbac/) | 4 | [RBAC, ServiceAccount, użytkownik z certyfikatem](k8s/10-rbac/README.md), [droga żądania, symulator can-i, ServiceAccount](k8s/10-rbac/rbac.html) (HTML), [jak klaster wie, kim jesteś: zwykły Kubernetes a EKS](k8s/10-rbac/uwierzytelnianie.html) (HTML) |
| [`k8s/11-bezpieczenstwo/`](k8s/11-bezpieczenstwo/) | 4 | [bezpieczeństwo i sieć](k8s/11-bezpieczenstwo/README.md), [diagnostyka sieci: droga pakietu, komunikat → warstwa, symulator NetworkPolicy, logi odrzuceń w CNI](k8s/11-bezpieczenstwo/siec-diagnostyka.html) (HTML) |
| [`k8s/12-crd/`](k8s/12-crd/) | 4 | [CRD: własny typ w API, kontroler i operator](k8s/12-crd/README.md) (z [wersjami API: alpha, beta, v1](k8s/12-crd/README.md#wersje-api-alpha-beta-v1)), [jak działa CRD: diagramy i symulator](k8s/12-crd/crd.html) (HTML) |
| [`k8s/13-helm/`](k8s/13-helm/) | 5 | [składnia szablonów Helm](k8s/13-helm/skladnia.md) |
| [`k8s/14-sekrety/`](k8s/14-sekrety/) | 5 | [sekrety z sejfu: External Secrets, Secrets Store CSI, Sealed Secrets, Key Vault i Secrets Manager](k8s/14-sekrety/README.md), [droga sekretu do kontenera](k8s/14-sekrety/sekrety.html) (HTML), [który sejf: lżejsze alternatywy dla Vaulta, porównanie z filtrami](k8s/14-sekrety/sejfy.html) (HTML) |
| [`k8s/15-observability/`](k8s/15-observability/) | 5 | [metryki, logi, trace'y i instrumentacja OpenTelemetry](k8s/15-observability/README.md), [architektura stosu, droga żądania ToDos, instalacja i ściąga zapytań](k8s/15-observability/observability.html) (HTML), [aplikacja Kantyna](k8s/15-observability/stos-i-kantyna.html) (HTML) |
| [`k8s/16-gitops/`](k8s/16-gitops/) | 5 | [GitOps z Argo CD a zwykły pipeline: push i pull, drift, plusy i minusy](k8s/16-gitops/README.md), [model push i pull krok po kroku, symulator driftu, obiekt Application](k8s/16-gitops/gitops.html) (HTML) |
| [`prezentacja/`](prezentacja/) | 1–5 | slajdy w PDF: [dzień 1](prezentacja/Docker-K8s-D1.pdf), [dzień 2](prezentacja/Docker-K8s-D2.pdf), [dzień 3](prezentacja/Docker-K8s-D3.pdf), [dzień 4](prezentacja/Docker-K8s-D4.pdf), [dzień 5](prezentacja/Docker-K8s-D5.pdf) |
