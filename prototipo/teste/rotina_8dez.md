# Rotina do teste de 8 a 11/12/2026

Janela: de 8/12, 7h, a 10/12, 7h (horário de Brasília; estendida em 24 horas a pedido da redação). Pasta do monitor: `monitor8dez`.

Extensão pedida pela redação em 9/12, 22h40:
- Listas (vigia `TODAS`): votações nominais até o fim das sessões de 9/12 da Câmara e do Senado; entram no relatório.
- Mudança de votos nas APIs: monitor conferindo até 10/12, 7h (fim do teste atual).
- PL 2720/2023: monitor e vigia por mais 24 horas, até 11/12, 7h. O prazo do monitor no estado passou a 11/12, 7h (1796983200).
- PEC 32/2015: sem vigia a partir do fim do teste atual (10/12, 7h02), porque não está na pauta de 10/12. O monitor segue
  rodando (padrão) e, enquanto a Câmara estiver em sessão em 10/12, a checagem de hora em hora confere no estado e na
  listagem da Câmara se apareceu votação com id `1228863-`. Se aparecer: avisar no chat e, se for o mérito do segundo turno,
  seguir "Quando o vigia acordar com votação da matéria".
Comandos rodam em `/home/user/Teste-Molina/prototipo`.

## Matérias acompanhadas

| Casa | Matéria | Vigia (2º argumento) | Contexto | Página (file_path) | URL publicada |
| --- | --- | --- | --- | --- | --- |
| Senado | PL 2720/2023 (PEPs), código 158351, pauta de 8/12, sessão das 14h, relator Cid Gomes | `"PL 2720/2023"` | `contexto/pl_peps.json` | `textos_pl2720.html` | https://claude.ai/artifact/NGPHBprWDbhGkUYUegnLdC |
| Câmara | PEC 32/2015 (maioridade penal), id 1228863; comissão especial às 10h, plenário só se a comissão aprovar (sessão das 13h55); textos só do segundo turno | `1228863-` | `contexto/pec_maioridade.json` | `textos_pec32.html` | https://claude.ai/artifact/3LKtmHqoxGbvfAYpSe1QLj |
| Câmara e Senado | Listas sem texto: todas as votações nominais da janela, menos as duas matérias acima (pedido da redação para o ajuste fiscal) | `TODAS` | sem contexto: `python3 teste/listas_gerais.py` | `listas_votacoes.html` | https://claude.ai/artifact/EnUad8DHTrnrUU3xKnNBSn |

## Início (8/12, 7h)

1. Em segundo plano (run_in_background, timeout 7200000):
   `python3 monitor.py --intervalo 30 --recheck 600 --dias 7 --duracao 86400 --pasta monitor8dez >> saida/monitor8dez.log 2>&1`
2. Para cada matéria, um vigia em segundo plano: `sleep 25; bash teste/vigia.sh monitor8dez "<vigia>"`.
3. `bash teste/checar.sh monitor8dez "HH:MM BRT"`.

## Checagem de hora em hora

1. Antes de reiniciar: ver no estado (`saida/monitor8dez/estado.json`, meta `materia`) e na API se surgiu votação nova
   das matérias, para não perdê-la na troca do vigia.
2. `pkill -f "python3 monitor.py"; pkill -f "teste/vigia.sh"` e reiniciar monitor e vigias como no início
   (o prazo fica gravado no estado: não muda ao reiniciar).
3. `bash teste/checar.sh monitor8dez "HH:MM BRT"` e `python3 teste/conferir_api.py monitor8dez <data do dia, AAAA-MM-DD, horário de Brasília>`.
4. Responder em poucas linhas, em português: ciclos, votações novas, mudanças no placar, erros, buracos, sessões.
   Mudança só de presença (NCom, P-NRV, AP) fica registrada, sem alerta.

## Quando o vigia TODAS acordar (listas sem texto)

1. `python3 teste/listas_gerais.py` e publicar `listas_votacoes.html` com Artifact no mesmo file_path (URL da tabela).
2. Commit e push; avisar no chat em uma linha: matéria, o que foi votado, placar e se a lista confere.
3. Religar o vigia TODAS. Na checagem de hora em hora, ele é reiniciado junto com os outros, e a página é gerada de novo
   se o monitor registrou votação nova fora das duas matérias.

## Quando o vigia acordar com votação da matéria

1. Ver se é a votação de mérito (texto-base ou projeto). Requerimento, destaque ou votação sem nomes: só avisar e religar o vigia
   depois que o monitor registrar a votação.
2. Gerar: `python3 pagina_textos.py --contexto <contexto> --data <data da votação> --versoes --titulo "Textos de votação" --saida <página>`.
3. Revisar: conta de 81 senadores (ou 513 deputados) fechando, alertas da página, passo seguinte (no Senado vem do informe
   legislativo: "vai à sanção" ou "vai/retorna à Câmara"), regras editoriais (aspas retas, zero a dez por extenso,
   siglas explicadas na primeira menção, sem adjetivos, destaques fora).
4. Publicar com Artifact no mesmo file_path (URL da tabela), commit e push, avisar no chat com o placar e os alertas.
5. Destaques não entram nos textos e não precisam de vigia.
6. PEC 32/2015: os textos saem só do segundo turno (`so_turno` no contexto); o placar do primeiro turno entra numa frase.
   Requerimento, quebra de interstício, primeiro turno e destaques acordam o vigia: só avisar no chat (primeiro turno com o
   placar) e religar o vigia. A votação da comissão especial (órgão PEC03215) não passa pelo monitor, que só lê o plenário:
   conferir na API (`/proposicoes/1228863/votacoes`) depois das 10h e, se o parecer for aprovado, acrescentar o resultado
   ao contexto e avisar no chat. Antes de publicar, conferir na descrição da votação se o plenário aprovou o substitutivo
   da comissão ou uma emenda aglutinativa e, se o texto mudou, ajustar os parágrafos de contexto sobre o conteúdo.

## Fim parcial (10/12, 7h02)

Desligar os vigias da PEC 32/2015 e TODAS, rodar a checagem final das listas (`python3 teste/listas_gerais.py`, publicar
se mudou), commit e push, e acrescentar a seção do teste ao relatório (veja abaixo), com as votações nominais das sessões
de 9/12 que entraram na página de listas. Monitor e vigia do PL 2720/2023 continuam até 11/12, 7h.

## De 10/12, 8h02, a 11/12, 6h02 (checagem de hora em hora)

Reiniciar o monitor e só o vigia `"PL 2720/2023"`. `checar.sh` e `conferir_api.py` com a data do dia em Brasília.
Enquanto a Câmara estiver em sessão, conferir se surgiu votação da PEC 32/2015 (id `1228863-`), como descrito no alto.

## Fim (11/12, 7h02)

Parar monitor e vigia sem reiniciar, rodar a checagem final, commit e push, apagar as tarefas agendadas do teste,
e completar a seção do teste no relatório https://claude.ai/artifact/1gvaxgBfZvAApb7XdMwQhR (mesmo molde da seção do
PL 4675/2025: resultado e linha do tempo, monitor, falhas e correções, textos) e ajustar o Resumo.

Depois do teste: corrigir a regra do suplente em `listas.py` (quem votou fora da relação de deputados tira da lista um
não votante do mesmo partido e UF). Na PEC 5/2023 (28/5/2026), Murilo Galdino tirou Hugo Motta, que não vota por
presidir a sessão. Excluir o presidente da Câmara da regra (ou exigir que o não votante esteja licenciado) e conferir de
novo PL 4675/2025 e PEC 5/2023. Avisar no chat quando terminar.
