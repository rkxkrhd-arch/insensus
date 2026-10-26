# 가상 단말 (임시 스텁). 백엔드 mock 이 나오면 이 Dockerfile 을 be/ 기준으로 교체한다.
FROM python:3.13-slim
RUN pip install --no-cache-dir "paho-mqtt>=2.0,<3"
WORKDIR /app
COPY stub_device.py /app/
ENV PYTHONUNBUFFERED=1
CMD ["python", "/app/stub_device.py"]
