# Przykłady z zajęć

Gotowe, działające pliki do tematów ze slajdów: pełne wersje YAML-i i Dockerfile, które na slajdzie są skrócone. Każdy katalog ma własny `README.md` według tego samego wzoru: **Cel**, **Gdzie** (klaster szkoleniowy EKS w Twoim namespace albo lokalny kind), tabela plików, **Krok po kroku** (komendy i to, co powinieneś zobaczyć), **Sprzątanie** i **Uwagi**. Przykład przerobisz sam, bez prowadzącego.

Jak z nich korzystać:
- **Na zajęciach:** prowadzący odsyła do pliku, kiedy na slajdzie jest tylko fragment.
- **W labie:** gdy nie wiesz, jak zacząć YAML, otwórz przykład z tego samego tematu, skopiuj i przerób. Lab każe zwykle napisać coś trochę innego niż przykład.
- **Po szkoleniu:** wzorce do własnych projektów.

Manifesty Kubernetesa nie mają `namespace:` (trafiają do Twojego domyślnego) i mają `resources` (w namespace jest quota). Katalogi `k8s/` są ponumerowane w kolejności zajęć (`01-pod` … `30-prometheus`). Komendy z README wydajesz w katalogu przykładu (`cd przyklady/k8s/<katalog>`). Nietrywialne pola w YAML-ach mają krótki komentarz: co robią i jakie wartości przyjmują. Katalogi dochodzą razem z labami danego dnia (`git pull`).

| Katalog | Dzień | Temat | Lab | Co jest w środku |
|---|---|---|---|---|
| [`docker/build/`](docker/build/) | 1 | Obrazy i Dockerfile | lab03 | Dockerfile: nginx, Node z cache zależności, .NET multi-stage |
| [`docker/compose/`](docker/compose/) | 1 | Bezpieczeństwo i Compose | lab04 | Compose: nginx, shoppinglist (Flask + PostgreSQL), skalowanie za nginx |
