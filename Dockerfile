FROM python:3.13-slim
WORKDIR /srv
COPY requirements-app.txt .
RUN pip install --no-cache-dir -r requirements-app.txt
COPY app app
COPY semantic semantic
COPY docs/data_dictionary.md docs/data_dictionary.md
COPY serving serving
RUN useradd --no-create-home web
USER web
ENV PORT=7860
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port $PORT"]
