{{/* Etykiety każdego obiektu. part-of: todos jak w dniach 2–4: na niej opierają się komendy z labów. */}}
{{- define "todos-api.labels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/part-of: todos
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Values.image.tag | default .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version }}
{{- end -}}

{{/* Selektor jak w dniu 4 (app: todos-api): selektor Deploymentu jest niezmienny, a NetworkPolicy web i mongo go używają */}}
{{- define "todos-api.selector" -}}
app: todos-api
{{- end -}}

{{- define "todos-api.image" -}}
{{- $reg := required "Ustaw image.registry: --set image.registry=<REJESTR> (z karty)" .Values.image.registry -}}
{{- printf "%s/%s:%s" $reg .Values.image.repository (.Values.image.tag | default .Chart.AppVersion) -}}
{{- end -}}
