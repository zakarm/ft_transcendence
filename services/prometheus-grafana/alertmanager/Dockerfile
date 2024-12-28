FROM prom/alertmanager:latest

ARG SMTP_TO=${SMTP_TO}
ARG SMTP_FROM=${SMTP_FROM}
ARG SMTP_SMARTHOST=${SMTP_SMARTHOST}
ARG SMTP_AUTH_USERNAME=${SMTP_AUTH_USERNAME}
ARG SMTP_AUTH_IDENTITY=${SMTP_AUTH_IDENTITY}

COPY ./alertmanager.yml /etc/alertmanager/alertmanager.yml

# Alertmanager does not start with empty mail settings. Without them, alerts only show in Prometheus.
RUN [ -n "${SMTP_TO}" ] || sed -i '/email_configs:/,$d' /etc/alertmanager/alertmanager.yml

RUN sed -i "s|SMTP_TO|${SMTP_TO}|g" /etc/alertmanager/alertmanager.yml
RUN sed -i "s|SMTP_FROM|${SMTP_FROM}|g" /etc/alertmanager/alertmanager.yml
RUN sed -i "s|SMTP_SMARTHOST|${SMTP_SMARTHOST}|g" /etc/alertmanager/alertmanager.yml
RUN sed -i "s|SMTP_AUTH_USERNAME|${SMTP_AUTH_USERNAME}|g" /etc/alertmanager/alertmanager.yml
RUN sed -i "s|SMTP_AUTH_IDENTITY|${SMTP_AUTH_IDENTITY}|g" /etc/alertmanager/alertmanager.yml

CMD ["--config.file=/etc/alertmanager/alertmanager.yml"]
