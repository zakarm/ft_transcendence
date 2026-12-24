FROM docker.elastic.co/kibana/kibana:8.12.2

COPY ./config/kibana.yml /usr/share/kibana/config/kibana.yml

# Without its password it ends, and Docker tries again
CMD ["/bin/bash", "-c", "KIBANA_PASSWORD=$(cat /run/secrets/KIBANA_PASSWORD) && export KIBANA_PASSWORD && exec /usr/local/bin/kibana-docker"]
