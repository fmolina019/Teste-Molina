# Vigias da PEC 32/2015 e do PL 2720/2023 (15/12 a 19/12/2026, madrugada)

Pedido da redação em 15/12: vigias específicos (listas e textos) rodando enquanto as Casas estiverem em sessão, até a
madrugada de 19/12 (Brasília). Pasta do monitor: `monitor15dez`, prazo gravado no estado: 19/12, 6h (Brasília).
O monitor roda destacado (setsid nohup) e não para entre rodadas; os vigias são tarefas em segundo plano de até 2 h,
por isso são relançados de hora em hora, nos horários de sessão. Matérias, contextos e páginas: tabela de
`teste/rotina_8dez.md` (PEC 32/2015: textos só do segundo turno; a comissão especial já aprovou o parecer em 8/12).

## Rodada de hora em hora (no máximo três chamadas)

1. `bash teste/ciclo_vigias.sh` (relança o monitor se o contêiner reiniciou, mata os vigias velhos, resume).
   Se imprimir FIM, faça a seção "Fim".
2. Relançar os dois vigias em segundo plano (run_in_background, timeout 7200000), na mesma resposta:
   `cd /home/user/Teste-Molina/prototipo && bash teste/vigia.sh monitor15dez "PL 2720/2023"` e
   `cd /home/user/Teste-Molina/prototipo && bash teste/vigia.sh monitor15dez 1228863-`
3. Responder em uma a três linhas, em português. Se o resumo mostrar votação de uma das matérias ainda não tratada,
   seguir "Quando o vigia acordar com votação da matéria" da rotina de 8/12.

## Quando um vigia acordar

Títulos e endereços (desde 15/12): gerar com `--titulo "Textos PL 2720/2023 (PEPs)"` ou
`--titulo "Textos PEC 32/2015 (maioridade penal)"`, e publicar SEMPRE com o parâmetro `url` da página original
(PL: https://claude.ai/artifact/NGPHBprWDbhGkUYUegnLdC; PEC: https://claude.ai/artifact/3LKtmHqoxGbvfAYpSe1QLj).
Os endereços 4kTznczohghNpCsSrkB7bt e P3352v6anmrxFLbSDZtbnz são cópias criadas por engano em 15/12: não usar.

Seguir "Quando o vigia acordar com votação da matéria" em `teste/rotina_8dez.md`, trocando a pasta por `monitor15dez`.
Depois, relançar só o vigia que acordou.

## Fim (19/12, quando as duas Casas estiverem sem sessão em andamento, ou no máximo às 5h02)

`pkill -f "monitor.py .*--pasta monitor15dez"; pkill -f "teste/vigia.sh monitor15dez"`, commit e push, e avisar no chat
o que foi votado das duas matérias no período.

## Janela extra de 24 h: 21/12, 6h, a 22/12, 6h (Brasília)

Pedido em 21/12: religar os vigias da PEC 32/2015 e do PL 2720/2023 por 24 h a partir das 6h de 21/12.
Mesma pasta (`monitor15dez`, já com o estado de 15 a 19/12) e mesmos comandos; o prazo do `ciclo_vigias.sh` passou
para 22/12, 6h (2026-12-22T09:00Z). Rodadas de hora em hora, inclusive de madrugada, das 6h02 de 21/12 às 5h02 de 22/12,
seguindo a seção "Rodada de hora em hora" acima (e "Quando um vigia acordar", se for o caso).

Fim (22/12, 6h02, ou quando o `ciclo_vigias.sh` imprimir FIM): `pkill -f "monitor.py .*--pasta monitor15dez";
pkill -f "teste/vigia.sh monitor15dez"`, commit e push, avisar no chat o que foi votado das duas matérias na janela e
atualizar o relatório https://claude.ai/artifact/1gvaxgBfZvAApb7XdMwQhR (documento do Claude Docs) com uma seção
sobre os vigias de 15 a 19/12 e de 21 a 22/12: votações das duas matérias, páginas de textos publicadas, reinícios
do contêiner e falhas da API do Senado (erros 503).
