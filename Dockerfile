FROM python:3.13-slim

# opencv/dlib/face_recognition need these system libs even though we install
# prebuilt wheels for the Python side (dlib-bin has no libGL/libglib deps bundled).
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libzbar0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir --no-deps face_recognition

COPY . .

ENV DJANGO_SETTINGS_MODULE=JELdem.settings
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn JELdem.wsgi:application --bind 0.0.0.0:8000 --workers 3"]
