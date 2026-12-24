#!/bin/bash
# Set how long logs are kept, then add the Kibana dashboards. It runs at every start, so it also
# applies changes to the files in the logs folder.

elasticsearch=https://elasticsearch:9200
kibana=https://kibana:5601
folder=/usr/share/elasticsearch/logs-setup

request() {
    curl -sS --fail --cacert config/certs/ca/ca.crt -u "elastic:${ELASTIC_PASSWORD}" "$@"
}

put() {
    echo "Setting $1"
    request -X PUT "$elasticsearch/$1" -H "Content-Type: application/json" -d "@$folder/$2" || exit 1
    echo
}

put _snapshot/ft-logs-archive archive-repository.json
put _slm/policy/ft-logs-archive archive.json
put _cluster/settings cluster-settings.json
put _ilm/policy/ft-logs-retention retention.json
put _index_template/ft-logs index-template.json
# Logs that arrived before the template existed
put "ft-logs-*/_settings?allow_no_indices=true" index-settings.json

echo "Waiting for Kibana, then adding the dashboards"
for _ in $(seq 60); do
    if request -X POST "$kibana/api/saved_objects/_import?overwrite=true" -H "kbn-xsrf: true" \
        -F "file=@$folder/dashboards.ndjson" 2>/dev/null | grep -q '"success":true'; then
        echo "All done!"
        exit 0
    fi
    sleep 10
done
echo "The dashboards could not be added to Kibana"
exit 1
