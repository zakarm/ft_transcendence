FROM gcr.io/cadvisor/cadvisor:latest

# The health check of the image looks at port 8080
ENV CADVISOR_HEALTHCHECK_URL=http://localhost:9092/healthz

CMD ["-port=9092"]
