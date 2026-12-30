{{/* No root, no new rights, and nothing on the disk can be changed except /tmp. */}}
{{- define "container-rights" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities: { drop: [ALL] }
{{- end }}
