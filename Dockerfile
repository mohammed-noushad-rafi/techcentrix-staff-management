FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN DJANGO_SECRET_KEY=build-only python manage.py collectstatic --noinput

EXPOSE 8000
# One worker process so the in-process APScheduler runs exactly once;
# threads give concurrency for I/O-bound API requests.
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn kanban_backend.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 4"]
