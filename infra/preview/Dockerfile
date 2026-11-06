# infra/preview/Dockerfile: 미리보기 가짜 서버 (S15P31E111-181). server.py 와 번들은 compose 가 폴더째 붙인다
# aiohttp 판은 backend/requirements.txt 와 같다
FROM python:3.13.15-slim
RUN pip install --no-cache-dir --disable-pip-version-check aiohttp==3.14.5
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
