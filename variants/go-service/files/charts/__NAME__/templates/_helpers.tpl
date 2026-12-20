{{/* SPDX-License-Identifier: Apache-2.0 */}}

{{- define "scaffold.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "scaffold.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{- define "scaffold.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/* Selector labels. Argument: dict "root" . "component" "api" */}}
{{- define "scaffold.selectorLabels" -}}
app.kubernetes.io/name: {{ include "scaffold.name" .root }}
app.kubernetes.io/instance: {{ .root.Release.Name }}
app.kubernetes.io/component: {{ .component }}
{{- end }}

{{/* All labels. Argument: dict "root" . "component" "api" */}}
{{- define "scaffold.labels" -}}
helm.sh/chart: {{ include "scaffold.chart" .root }}
{{ include "scaffold.selectorLabels" . }}
app.kubernetes.io/version: {{ .root.Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .root.Release.Service }}
{{- end }}

{{/* The image reference: the digest when set, else the tag, which defaults to the appVersion. */}}
{{- define "scaffold.image" -}}
{{- if .Values.imageDigest -}}
{{ .Values.imageRepository }}@{{ .Values.imageDigest }}
{{- else -}}
{{ .Values.imageRepository }}:{{ default .Chart.AppVersion .Values.imageTag }}
{{- end -}}
{{- end }}

{{/* The name of the ServiceAccount. */}}
{{- define "scaffold.serviceAccountName" -}}
{{- if .Values.serviceAccountCreate -}}
{{- default (include "scaffold.fullname" .) .Values.serviceAccountName }}
{{- else -}}
{{- default "default" .Values.serviceAccountName }}
{{- end -}}
{{- end }}

{{/* Seconds a pod gets to stop: the drain delay, the 25 seconds of the server and a margin. */}}
{{- define "scaffold.terminationGracePeriod" -}}
{{- add (int .Values.shutdownDrainSeconds) 30 -}}
{{- end }}

{{/*
The security context of the pod. With `hardeningEnabled` the fixed hardened context, else the value `podSecurityContext`.
The result is empty when that value is empty.
*/}}
{{- define "scaffold.podSecurityContext" -}}
{{- if .Values.hardeningEnabled -}}
fsGroup: 65532
runAsGroup: 65532
runAsNonRoot: true
runAsUser: 65532
seccompProfile:
  type: RuntimeDefault
{{- else if .Values.podSecurityContext -}}
{{ toYaml .Values.podSecurityContext }}
{{- end -}}
{{- end }}

{{/*
The security context of the container. With `hardeningEnabled` the fixed hardened context, else the value `securityContext`.
The result is empty when that value is empty.
*/}}
{{- define "scaffold.securityContext" -}}
{{- if .Values.hardeningEnabled -}}
allowPrivilegeEscalation: false
capabilities:
  drop:
  - ALL
readOnlyRootFilesystem: true
{{- else if .Values.securityContext -}}
{{ toYaml .Values.securityContext }}
{{- end -}}
{{- end }}
