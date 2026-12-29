FROM python:3.12-slim
WORKDIR /gallery
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY reading.py web.py catalog.py gcp.py ./
COPY labels ./labels
COPY static ./static
COPY templates ./templates
COPY sql ./sql
USER 65534:65534
CMD ["gunicorn","--bind","0.0.0.0:8080","--workers","1","--threads","5","--timeout","180","web:create_app()"]
