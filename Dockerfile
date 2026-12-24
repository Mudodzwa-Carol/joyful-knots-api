# ---- Joyful Knots API image ----
# Start from the official Python image. "slim" leaves out tools we don't need,
# so the image is smaller and has less that could be attacked.
FROM python:3.14-slim

# Don't write .pyc files, and print logs straight away instead of buffering them.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# All the app's files live in /app inside the container.
WORKDIR /app

# Create an ordinary user to run the app, so it never runs as root.
RUN useradd --create-home --uid 1000 appuser

# Install dependencies first, in their own layer. Docker caches each step,
# so when only the code changes, this slow step is skipped on the next build.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Now copy the code, owned by appuser (so pytest can write its cache).
# .dockerignore keeps .env, .venv and other local files out.
COPY --chown=appuser:appuser . .

USER appuser

# The port the API listens on inside the container.
EXPOSE 8000

# Start the API. 0.0.0.0 means "accept connections from outside the container".
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
