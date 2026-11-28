FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir -r requirements.txt
COPY backend/app backend/app
ENV PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1
USER 10001
CMD ["python","-m","uvicorn","backend.app.main:app","--host","0.0.0.0","--no-access-log"]
