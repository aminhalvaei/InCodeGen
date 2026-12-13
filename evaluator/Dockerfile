FROM python:3.11.11-slim
RUN python -m pip install --no-cache-dir numpy==1.26.4
COPY worker.py /worker.py
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
USER 65534:65534
ENTRYPOINT ["python", "-I", "-B", "/worker.py"]
