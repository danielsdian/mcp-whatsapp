FROM --platform=$BUILDPLATFORM golang:1.27@sha256:3e9fdd830830e9c6005d172aefd8a14aa1fd193c9975c6cb244b7810173f6d1a AS build
ARG TARGETOS TARGETARCH
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
# Garante que a ponte continua somente leitura: o build falha se aparecer código de envio.
RUN ! grep -nE 'SendMessage|MarkRead|SendPresence|SendChatPresence' ./*.go \
 && CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -trimpath -ldflags="-s -w" -o /wa-bridge .

FROM gcr.io/distroless/static-debian13:nonroot@sha256:8ce6dd87e9823c5b48dcfb2c8604714ccb351ce59607327bcc4957448da279b5
COPY --from=build /wa-bridge /wa-bridge
# Sem shell nem porta: a ponte marca <data>/saude enquanto está conectada e vinculada, e o modo -saude
# confere a marca (unhealthy sem conexão há 3 min, ou antes do primeiro vínculo). Veja saude.go.
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD ["/wa-bridge", "-saude"]
ENTRYPOINT ["/wa-bridge"]
