# SPDX-License-Identifier: AGPL-3.0-only
# Servidor do whisper.cpp (/v1/audio/transcriptions) para a transcrição local dos áudios do WhatsApp.
# Publicado em ghcr.io/danielsdian/mcp-whatsapp/whisper (amd64 e arm64) pelo workflow whisper.yml,
# que acompanha as releases do whisper.cpp e do FFmpeg e recompila a imagem sozinho.
# Por que não a imagem oficial (ghcr.io/ggml-org/whisper.cpp): o arm64 sai numa tag à parte, ela roda
# como root e traz o ffmpeg completo do Ubuntu, com centenas de bibliotecas e CVEs. Esta tem:
# - ffmpeg estático e mínimo, só para converter opus/ogg (WhatsApp), mp3, m4a, wav e flac em WAV 16 kHz;
# - whisper.cpp com todas as variantes de CPU (GGML_CPU_ALL_VARIANTS): ao iniciar, o ggml carrega a
#   mais rápida que a CPU do servidor suporta, então a mesma imagem serve a qualquer VPS;
# - runtime distroless (cc-debian13): sem gerenciador de pacotes, coreutils, util-linux nem perl, com
#   usuário sem privilégios. O whisper-server chama o ffmpeg por system() (--convert), que exige
#   /bin/sh: entra só o dash, com os metadados do dpkg para o Trivy continuar a vê-lo.
# Cada tag é conferida contra o commit esperado (WHISPER_COMMIT, FFMPEG_COMMIT): uma tag movida no
# upstream quebra o build em vez de entrar na imagem.
# Uso no compose: veja DOCKER.md, seção WhatsApp.

FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS build
ARG WHISPER_VERSION=v1.9.6
ARG WHISPER_COMMIT=96ec4d9823e9d0211944172da35f9f29134af990
ARG FFMPEG_VERSION=n8.1.4
ARG FFMPEG_COMMIT=b591b1fc0f69af869a2462963b96ef8aeeb456b6
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake git ca-certificates nasm pkg-config \
 && rm -rf /var/lib/apt/lists/*

# ffmpeg mínimo e estático, sem bibliotecas externas
RUN git clone --depth 1 --branch "${FFMPEG_VERSION}" https://github.com/FFmpeg/FFmpeg /ffmpeg \
 && test "$(git -C /ffmpeg rev-parse HEAD)" = "${FFMPEG_COMMIT}"
WORKDIR /ffmpeg
RUN ./configure --prefix=/opt/ffmpeg --enable-static --disable-shared --disable-autodetect \
      --disable-everything --disable-doc --disable-network --disable-ffplay --disable-ffprobe \
      --disable-avdevice --disable-swscale \
      --enable-protocol=file,pipe \
      --enable-demuxer=ogg,matroska,mov,mp3,wav,flac,aac \
      --enable-decoder=opus,vorbis,mp3,mp3float,aac,aac_latm,flac,pcm_s16le,pcm_f32le,pcm_mulaw,pcm_alaw \
      --enable-parser=opus,vorbis,mpegaudio,aac,flac \
      --enable-encoder=pcm_s16le --enable-muxer=wav \
      --enable-filter=aresample,aformat,anull,abuffer,abuffersink,amix,pan \
      --enable-swresample \
      --extra-ldflags=-static \
 && make -j"$(nproc)" && make install

RUN git clone --depth 1 --branch "${WHISPER_VERSION}" https://github.com/ggml-org/whisper.cpp /src \
 && test "$(git -C /src rev-parse HEAD)" = "${WHISPER_COMMIT}"
WORKDIR /src
# Os backends de CPU do ggml viram bibliotecas carregadas na hora (uma por variante), ao lado do binário.
RUN cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF -DBUILD_SHARED_LIBS=ON \
      -DGGML_BACKEND_DL=ON -DGGML_CPU_ALL_VARIANTS=ON \
      -DWHISPER_BUILD_TESTS=OFF -DWHISPER_SDL2=OFF \
 && cmake --build build -j"$(nproc)" --target whisper-server \
      $(cmake --build build --target help | awk '/ ggml-cpu-/ {print $2}') \
 && mkdir -p /opt/whisper \
 && cp -a build/bin/whisper-server build/bin/*.so* /opt/whisper/ \
 && ls /opt/whisper/libggml-cpu-*.so

# HEALTHCHECK sem bash: GET /health (200 só com o modelo carregado; 503 enquanto carrega).
COPY whisper-saude.c /saude/
RUN gcc -O2 -Wall -Wextra -Werror -D_FORTIFY_SOURCE=2 -fstack-protector-strong -fPIE -pie \
      -Wl,-z,relro,-z,now -o /saude/whisper-saude /saude/whisper-saude.c

# O único pacote Debian que o runtime distroless não traz: o dash, como /bin/sh, na árvore em que vai
# para a imagem final (libgomp1 e libstdc++6 já vêm na cc-debian13).
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS shell
# Muda a cada semana no workflow, para o cache não segurar o apt-get upgrade.
ARG DEBIAN_UPGRADE_REV=2026-W51
RUN echo "debian-upgrade ${DEBIAN_UPGRADE_REV}" && apt-get update && apt-get -y upgrade \
 && mkdir -p /runtime/usr/bin /runtime/var/lib/dpkg/status.d \
 && cp /usr/bin/dash /runtime/usr/bin/sh \
 && dpkg-query --status dash > /runtime/var/lib/dpkg/status.d/dash \
 && cp --parents /usr/share/doc/dash/copyright /runtime

FROM gcr.io/distroless/cc-debian13:nonroot@sha256:147226966a55b5d45e282d5c504872f2b0abcc2ef2a3a7eba44f8e175f872bdd
COPY --from=shell /runtime/ /
COPY --from=build /saude/whisper-saude /usr/local/bin/whisper-saude
COPY --from=build /opt/ffmpeg/bin/ffmpeg /usr/local/bin/ffmpeg
COPY --from=build /opt/whisper/ /opt/whisper/
ENV PATH=/opt/whisper:$PATH \
    LD_LIBRARY_PATH=/opt/whisper
# O --convert grava WAVs temporários no --tmp-dir (padrão: diretório atual); com read_only, monte tmpfs em /tmp.
WORKDIR /tmp
USER 65534:65534
# Porta 8080 (a do compose do DOCKER.md); com outra --port, troque no compose: ["CMD", "whisper-saude", "<porta>"].
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
  CMD ["whisper-saude", "8080"]
ENTRYPOINT ["whisper-server"]
