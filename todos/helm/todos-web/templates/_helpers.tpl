{{- define "todos-web.labels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/part-of: todos
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Values.image.tag | default .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version }}
{{- end -}}

{{/* Selektor jak w dniu 4 (app: todos-web): niezmienny w Deploymencie, NetworkPolicy api go używa */}}
{{- define "todos-web.selector" -}}
app: todos-web
{{- end -}}

{{- define "todos-web.image" -}}
{{- $reg := required "Ustaw image.registry: --set image.registry=<REJESTR> (z karty)" .Values.image.registry -}}
{{- printf "%s/%s:%s" $reg .Values.image.repository (.Values.image.tag | default .Chart.AppVersion) -}}
{{- end -}}
