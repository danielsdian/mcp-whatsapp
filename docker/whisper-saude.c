/*
 * SPDX-FileCopyrightText: 2026 Daniel Sterzeck Dian
 * SPDX-License-Identifier: AGPL-3.0-only
 *
 * HEALTHCHECK da imagem do whisper, que não tem bash nem curl: GET /health em
 * 127.0.0.1:<porta> (padrão 8080). Sai com 0 só quando a resposta é HTTP 200.
 */
#include <netinet/in.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

enum { PORTA_PADRAO = 8080, PORTA_MAXIMA = 65535, ESPERA_SEGUNDOS = 4, TAMANHO_STATUS = 12 };

static int porta_saudavel(uint16_t porta) {
    static const char pedido[] = "GET /health HTTP/1.0\r\n\r\n";
    const struct timeval limite = {.tv_sec = ESPERA_SEGUNDOS};
    struct sockaddr_in destino = {.sin_family = AF_INET, .sin_port = htons(porta)};
    char status[TAMANHO_STATUS + 1] = {0}; /* "HTTP/1.1 200" */
    size_t lidos = 0;

    destino.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    const int conexao = socket(AF_INET, SOCK_STREAM, 0);
    if (conexao < 0) {
        return 0;
    }
    if (setsockopt(conexao, SOL_SOCKET, SO_RCVTIMEO, &limite, sizeof limite) == 0 &&
        setsockopt(conexao, SOL_SOCKET, SO_SNDTIMEO, &limite, sizeof limite) == 0 &&
        connect(conexao, (const struct sockaddr *)&destino, sizeof destino) == 0 &&
        send(conexao, pedido, sizeof pedido - 1, MSG_NOSIGNAL) == (ssize_t)(sizeof pedido - 1)) {
        while (lidos < TAMANHO_STATUS) {
            const ssize_t n = recv(conexao, status + lidos, TAMANHO_STATUS - lidos, 0);
            if (n <= 0) {
                break;
            }
            lidos += (size_t)n;
        }
    }
    (void)close(conexao);
    return lidos == TAMANHO_STATUS && strncmp(status, "HTTP/1.", 7) == 0 && strcmp(status + 8, " 200") == 0;
}

int main(int argc, char **argv) {
    long porta = PORTA_PADRAO;

    if (argc > 1) {
        char *fim = NULL;
        porta = strtol(argv[1], &fim, 10);
        if (*fim != '\0' || porta < 1 || porta > PORTA_MAXIMA) {
            return 2;
        }
    }
    return porta_saudavel((uint16_t)porta) ? EXIT_SUCCESS : EXIT_FAILURE;
}
