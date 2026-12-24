FROM docker.elastic.co/beats/filebeat:8.12.2

USER '0'

# Filebeat refuses a file that others can write to
COPY --chmod=644 ./filebeat.yml /usr/share/filebeat/filebeat.yml
