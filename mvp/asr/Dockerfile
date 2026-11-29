FROM public.ecr.aws/docker/library/python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 MODELSCOPE_CACHE=/data/models
RUN pip install --no-cache-dir 'torch==2.8.0' 'torchaudio==2.8.0' 'funasr==1.4.16' 'modelscope==1.31.0' 'fastapi==0.116.1' 'uvicorn==0.35.0' 'python-multipart==0.0.20' 'numpy<2'
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY server.py /app/server.py
EXPOSE 5002
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "5002"]
