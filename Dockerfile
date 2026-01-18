FROM python:3.12-slim-bookworm

LABEL author="wxhou"

WORKDIR /smartform

ENV PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai \
    http_proxy= \
    https_proxy=

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY ./requirements.txt ./requirements.txt

RUN pip install --upgrade pip -i https://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com \
    && pip install --no-cache-dir wheel \
    && pip install --no-cache-dir -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com

COPY . .

RUN sed -i 's/\r$//' ./start.sh && chmod +x ./start.sh

EXPOSE 8299

ENTRYPOINT ["./start.sh"]