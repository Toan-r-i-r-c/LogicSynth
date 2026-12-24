FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY logicsynth ./logicsynth
COPY logicsynth_api ./logicsynth_api
COPY web ./web
COPY data ./data
COPY lean ./lean

EXPOSE 8000
CMD ["uvicorn", "logicsynth_api.app:app", "--host", "0.0.0.0", "--port", "8000"]
