ARG BUILD_FROM
FROM ${BUILD_FROM}
RUN pip install --no-cache-dir "wyoming==1.7.2"
WORKDIR /app
COPY phonon_wyoming.py voices.json run.py /app/
ENV TZ=America/New_York
CMD ["with-contenv", "python3", "-u", "/app/run.py"]
