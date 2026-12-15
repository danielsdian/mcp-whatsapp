# 0003 - Isolamento da ponte Go e do MCP Python

## Status

Aceita.

## Contexto

O WhatsApp exige uma ponte persistente para a conta vinculada e uma interface MCP que consulte as mensagens sem enviá-las.

## Decisão

A ponte Go grava mensagens em SQLite e não expõe chamadas de envio. O MCP Python abre o banco somente para leitura, mascara respostas e pode preparar links de resposta sem enviar mensagens.

## Consequências

Os processos têm superfícies menores e credenciais separadas. O volume pode ser montado como somente leitura pelo MCP.
