FROM golang:1.27 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /wa-bridge . \
 && ! grep -nE 'SendMessage|MarkRead|SendPresence' main.go

FROM gcr.io/distroless/static-debian12
COPY --from=build /wa-bridge /wa-bridge
ENTRYPOINT ["/wa-bridge"]
