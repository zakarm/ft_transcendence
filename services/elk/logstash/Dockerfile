FROM docker.elastic.co/logstash/logstash:8.12.2

USER '0'

COPY ./config/logstash.yml /usr/share/logstash/config/logstash.yml
COPY ./pipeline /usr/share/logstash/pipeline

# Without its password it ends, and Docker tries again
ENTRYPOINT ["/bin/bash", "-c", "ELASTIC_PASSWORD=$(cat /run/secrets/ELASTIC_PASSWORD) && export ELASTIC_PASSWORD && exec /usr/local/bin/docker-entrypoint"]
