FROM python:3.14-alpine AS builder

ARG APP_WORKDIR=/mbbm-iptv
ARG NGINX_VER=1.27.4
ARG RTMP_VER=1.2.2
ARG APK_MIRROR=mirrors.tuna.tsinghua.edu.cn
ARG PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple

WORKDIR $APP_WORKDIR

COPY Pipfile* ./

RUN sed -i "s#dl-cdn.alpinelinux.org#${APK_MIRROR}#g" /etc/apk/repositories \
  && apk add --no-cache gcc musl-dev python3-dev libffi-dev zlib-dev jpeg-dev wget make pcre-dev openssl-dev \
  && pip install pipenv -i ${PIP_INDEX_URL} --trusted-host ${APK_MIRROR} \
  && PIPENV_VENV_IN_PROJECT=1 PIP_INDEX_URL=${PIP_INDEX_URL} PIP_TRUSTED_HOST=${APK_MIRROR} pipenv install --deploy

RUN wget https://nginx.org/download/nginx-${NGINX_VER}.tar.gz && \
    tar xzf nginx-${NGINX_VER}.tar.gz

RUN wget https://github.com/arut/nginx-rtmp-module/archive/v${RTMP_VER}.tar.gz && \
    tar xzf v${RTMP_VER}.tar.gz

WORKDIR $APP_WORKDIR/nginx-${NGINX_VER}
RUN ./configure \
    --add-module=$APP_WORKDIR/nginx-rtmp-module-${RTMP_VER} \
    --conf-path=/etc/nginx/nginx.conf \
    --error-log-path=/var/log/nginx/error.log \
    --http-log-path=/var/log/nginx/access.log \
    --with-cc-opt='-DNGX_HAVE_PWRITE=0 -DNGX_HAVE_PWRITEV=0' \
    --with-http_ssl_module && \
    make && \
    make install

FROM python:3.14-alpine

ARG APP_WORKDIR=/mbbm-iptv
ARG APK_MIRROR=mirrors.tuna.tsinghua.edu.cn

ENV APP_WORKDIR=$APP_WORKDIR
ENV APP_PORT=5180
ENV NGINX_HTTP_PORT=8080
ENV NGINX_RTMP_PORT=1935
ENV PUBLIC_PORT=80
ENV PATH="$APP_WORKDIR/.venv/bin:/usr/local/nginx/sbin:$PATH"
ENV PYTHONUNBUFFERED=1
ENV PYTHONIOENCODING=utf-8

WORKDIR $APP_WORKDIR

COPY . $APP_WORKDIR

COPY --from=builder $APP_WORKDIR/.venv $APP_WORKDIR/.venv
COPY --from=builder /usr/local/nginx /usr/local/nginx

RUN mkdir -p /var/log/nginx && \
  ln -sf /dev/stdout /var/log/nginx/access.log && \
  ln -sf /dev/stderr /var/log/nginx/error.log

RUN sed -i "s#dl-cdn.alpinelinux.org#${APK_MIRROR}#g" /etc/apk/repositories \
  && apk add --no-cache ffmpeg pcre

EXPOSE $NGINX_HTTP_PORT

COPY entrypoint.sh /mbbm-iptv-entrypoint.sh

COPY config /mbbm-iptv-config

COPY nginx.conf.template /etc/nginx/nginx.conf.template

RUN mkdir -p /usr/local/nginx/html

COPY stat.xsl /usr/local/nginx/html/stat.xsl

RUN chmod +x /mbbm-iptv-entrypoint.sh

ENTRYPOINT ["python", "-m", "utils.docker_compat", "/mbbm-iptv-entrypoint.sh"]
