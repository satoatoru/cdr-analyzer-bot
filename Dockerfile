FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY bot.py .
COPY cdr_bot ./cdr_bot

# Mapping table and access list live in /app/data; mount it so they survive restarts:
#   docker run -d --env-file .env -v "$(pwd)/data:/app/data" cdr-bot
CMD ["python", "bot.py"]
