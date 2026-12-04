FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY receiver.py .

EXPOSE 8080
CMD ["python", "receiver.py"]
