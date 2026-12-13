FROM --platform=$BUILDPLATFORM golang:1.27 AS build
ARG TARGETOS TARGETARCH
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
# Garante que a ponte continua somente leitura: o build falha se aparecer código de envio.
RUN ! grep -nE 'SendMessage|MarkRead|SendPresence|SendChatPresence' *.go \
 && CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -trimpath -ldflags="-s -w" -o /wa-bridge .

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /wa-bridge /wa-bridge
ENTRYPOINT ["/wa-bridge"]
