FROM docker.elastic.co/elasticsearch/elasticsearch:8.12.2

# The archive of older logs. A volume mounted here takes over its owner.
RUN mkdir -p /usr/share/elasticsearch/archive

COPY ./config/elasticsearch.yml /usr/share/elasticsearch/config/elasticsearch.yml
