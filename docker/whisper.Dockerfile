# SPDX-License-Identifier: AGPL-3.0-only
# Servidor do whisper.cpp (/v1/audio/transcriptions) para a transcrição local dos áudios do WhatsApp.
# A imagem oficial (ghcr.io/ggml-org/whisper.cpp) só existe para amd64 e traz o ffmpeg completo do
# Debian, com centenas de bibliotecas e CVEs. Esta compila no próprio servidor (amd64 ou arm64):
# - ffmpeg estático e mínimo, só para converter opus/ogg (WhatsApp), mp3, m4a, wav e flac em WAV 16 kHz;
# - runtime debian:trixie-slim atualizado, sem compiladores, com usuário sem privilégios;
# - não dá para usar distroless: o whisper-server chama o ffmpeg pelo shell (--convert).
# GGML_NATIVE=ON otimiza para a CPU de quem compila: compile no servidor que vai rodar.
# Uso no compose: veja DOCKER.md, seção WhatsApp.

FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0 AS build
ARG WHISPER_VERSION=v1.9.6
ARG FFMPEG_VERSION=n8.1.4
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake git ca-certificates nasm pkg-config \
 && rm -rf /var/lib/apt/lists/*

# ffmpeg mínimo e estático, sem bibliotecas externas
RUN git clone --depth 1 --branch ${FFMPEG_VERSION} https://github.com/FFmpeg/FFmpeg /ffmpeg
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

RUN git clone --depth 1 --branch ${WHISPER_VERSION} https://github.com/ggml-org/whisper.cpp /src
WORKDIR /src
RUN cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DBUILD_SHARED_LIBS=OFF \
      -DWHISPER_BUILD_TESTS=OFF \
 && cmake --build build -j"$(nproc)" --target whisper-server

FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0
RUN apt-get update && apt-get -y upgrade && apt-get install -y --no-install-recommends libgomp1 \
 && rm -rf /var/lib/apt/lists/* /var/cache/apt/* /var/log/*
COPY --from=build /opt/ffmpeg/bin/ffmpeg /usr/local/bin/ffmpeg
COPY --from=build /src/build/bin/whisper-server /usr/local/bin/whisper-server
USER 65534:65534
ENTRYPOINT ["whisper-server"]
