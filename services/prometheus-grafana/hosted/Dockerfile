# Grafana, Prometheus and the exporters in one container, for a small hosting plan.
# The build context is services/prometheus-grafana.
FROM prom/prometheus:v3.17.0 AS prometheus
FROM oliver006/redis_exporter:v1.100.0 AS redis-exporter
FROM prometheuscommunity/postgres-exporter:v0.21.1 AS postgres-exporter

FROM grafana/grafana:13.4.1

ENV GF_ANALYTICS_REPORTING_ENABLED=false \
    GF_ANALYTICS_CHECK_FOR_UPDATES=false \
    GF_ANALYTICS_CHECK_FOR_PLUGIN_UPDATES=false \
    GF_PLUGINS_PREINSTALL_DISABLED=true \
    GF_USERS_ALLOW_SIGN_UP=false \
    GF_LOG_LEVEL=warn

COPY --from=prometheus /bin/prometheus /usr/local/bin/
COPY --from=redis-exporter /redis_exporter /usr/local/bin/
COPY --from=postgres-exporter /bin/postgres_exporter /usr/local/bin/

COPY prometheus/alert_rules.yml hosted/prometheus.yml /etc/prometheus/
COPY hosted/datasource.yml /etc/grafana/provisioning/datasources/
COPY grafana/provisioning/dashboards /etc/grafana/provisioning/dashboards
# No Docker dashboard: its data comes from cAdvisor, which needs access to the Docker host.
COPY grafana/dashboards/Django.json grafana/dashboards/Postgres.json grafana/dashboards/Redis.json /var/lib/grafana/dashboards/
COPY hosted/start.sh /start.sh

# Create Grafana's database now. On a small server this takes minutes, and would happen on every
# wake-up. The admin account is left out, so that it is created with the real password.
RUN GF_SECURITY_DISABLE_INITIAL_ADMIN_CREATION=true sh -c '/run.sh & \
    for i in $(seq 90); do wget -qO- http://localhost:3000/api/health && break; sleep 1; done; \
    wget -qO- http://localhost:3000/api/health >/dev/null && kill $! && wait $! || [ $? = 143 ] || [ $? = 0 ]'

ENTRYPOINT ["/start.sh"]
