FROM python:3.12-slim-bookworm
WORKDIR /app
COPY index.html style.css data.js app.js server.py eleme.py ./
RUN useradd --create-home dashboard && mkdir /data && chown dashboard /data
USER dashboard
ENV HOST=0.0.0.0 PORT=8080 HEDIAN_DATA=/data
EXPOSE 8080
CMD ["python","server.py"]
