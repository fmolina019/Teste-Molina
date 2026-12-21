# Rotina: página de listas de votação nominal (janela atual: 21/12 6h a 22/12 6h)

## Objetivo

Manter a página https://claude.ai/artifact/EnUad8DHTrnrUU3xKnNBSn com as listas nominais
(geral e por partido) de toda votação nominal aberta do plenário da Câmara e do Senado,
publicada assim que a lista oficial sai na API, até o fim das sessões que avançarem pela madrugada de 19/12/2026
(horário de Brasília). A redação do UOL usa a página para montar matérias. Não há texto:
só listas conferidas com o placar.

Ficam fora só a PEC 32/2015 na Câmara e o PL 2720/2023 no Senado, que têm páginas próprias em outra
sessão. Nas outras Casas elas entram normalmente (o PL 2720/2023 na Câmara e a PEC 32/2015 no Senado):
a exclusão é pelo código da matéria em cada Casa, que é diferente.

## Gasto mínimo (regra principal)

- Cada rodada usa no máximo quatro chamadas:
  1. o ciclo;
  2. a publicação, só se o ciclo disser PUBLICAR;
  3. o vigia;
  4. a resposta.
- Não ler arquivos grandes, não abrir o HTML da página, não usar subagentes, não pesquisar na web.
- Não consultar dados de outros testes (pastas `dados_monitor*` e outras): a fonte desta rotina é só o ciclo.
- Respostas de uma a três linhas, em português: o que mudou na página e qualquer falha.
- Não mexer no código, salvo se uma falha impedir a publicação por mais de uma rodada.
  Nesse caso, a correção deve ser a menor possível, com commit.

## Primeira rodada (só uma vez)

1. Usar o branch próprio: `git checkout -B claude/listas-votacoes-2`
2. Ler a página uma vez: Artifact com `action: "read"` e a URL acima (sem isso a publicação é recusada).
   Neste momento ela é uma versão mínima, com poucas linhas, deixada de propósito para essa leitura ser barata.
   Nunca mais ler a página: as publicações seguintes saem direto do arquivo.
3. Fazer a rodada normal abaixo.

## Rodada normal

Acontece quando a tarefa agendada acorda a sessão, de hora em hora, ou quando o vigia termina
porque saiu votação nova.

1. Rodar o ciclo:
   ```
   bash /home/user/Teste-Molina/prototipo/teste/ciclo_listas.sh
   ```
   (Usar o caminho real do repositório se for outro.) O ciclo faz tudo de uma vez:
   - encerra o vigia antigo;
   - reinicia o monitor se ele não estiver rodando, por exemplo depois de um reinício do contêiner;
   - resume a última hora;
   - regenera `prototipo/listas_votacoes.html`;
   - faz commit e push.
2. Se aparecer `PUBLICAR`: publicar com Artifact, `file_path` igual a `prototipo/listas_votacoes.html`
   (caminho absoluto) e `url` igual à URL acima. Se a primeira tentativa for negada, repetir uma vez com `url`.
3. Se aparecer `FALHOU` (a API não respondeu para algum dia): não publicar, porque a página anterior
   continua valendo. Rodar o ciclo de novo uma vez. Se falhar de novo, fica para a próxima rodada.
4. Relançar o vigia em segundo plano (`run_in_background: true`, `timeout: 7200000`):
   ```
   cd /home/user/Teste-Molina/prototipo && sleep 30; bash teste/vigia.sh monitorlistas TUDO
   ```
   O vigia termina quando o monitor registra votação nominal nova, e isso acorda a sessão.
5. Responder em uma a três linhas.

## Reserva

A sessão "Reserva das listas" (session_01QU99D9s4fKTHsA7VWFFVZX), em outro contêiner, roda monitor e
vigia próprios (`teste/reserva.sh`) e manda mensagem a esta sessão quando surge votação nova ou voto
retificado. Mensagem dela começando com "RESERVA:" é uma rodada normal: rodar o ciclo, publicar se
aparecer PUBLICAR, relançar o vigia. Se a página sair "igual", é porque esta sessão já tinha publicado.
Ela não publica nem faz commit.

## O que é normal

- **Senado:** a votação aparece primeiro na API sem nomes. Nesse intervalo, o monitor e a página usam
  a prévia do "Mapa de Votação Nominal" do Senado (`mapa_senado.py`), que sai antes. Na página, a prévia
  aparece marcada como "PRÉVIA pelo mapa de votação do Senado". Quando os nomes saem na API, de 35 min
  a 1 h depois, o vigia acorda de novo e a página troca a prévia pela lista oficial: é só publicar.
  Na rodada em que a lista oficial de uma votação com prévia entrar, comparar em
  `saida/monitorlistas/aparicoes.csv` o `visto_em_utc` da linha `SenadoMapa` com o da linha `Senado`
  do mesmo id (um `grep` de uma linha, dentro da chamada do ciclo) e dizer na resposta ao usuário
  quantos minutos a prévia saiu antes (ex.: "7130: prévia 42 min antes da API"). Isso é só para o
  usuário: nunca pôr essa comparação na página, que é pública. Se a prévia foi pega só num reinício
  do monitor, avisar que o tempo não vale como medida.
- **Câmara:** a lista sai de 25 s a 7 min depois do registro da votação.
- **Erros de conexão nas APIs** (503, 504, "Connection reset"): o próximo ciclo do monitor recupera.
  Só mencionar se houver mais de 20 erros numa hora.
- **Lista marcada "LISTA NÃO FECHA COM O PLACAR":** publicar assim mesmo, porque a página avisa, e citar na resposta.
- **Voto retificado depois que a lista saiu** (um voto que já constava e mudou, ex.: Sim -> Abstenção):
  o monitor registra em `mudancas.csv`, o vigia acorda a sessão e a página mostra um alerta piscando
  no topo e na votação, com nome, voto antes e depois. É só publicar e citar na resposta.
- **Vigia acordou, mas a página saiu "igual":** a lista que o monitor viu às vezes ainda não chegou à
  consulta que gera a página. Esperar 45 s e rodar o ciclo mais uma vez (`sleep 45;` antes do ciclo),
  e publicar se aparecer PUBLICAR. Se ainda der "igual", é votação fora da página (PEC 32/2015,
  PL 2720/2023 ou secreta) ou retificação nelas.
- **Votação secreta:** não entra na página.
- **Fins de semana:** a tarefa agendada não acorda a sessão. Se houver sessão extraordinária no sábado ou domingo,
  a redação avisa.

## Fim

Janela atual (pedido de 21/12): monitoramento das duas Casas de 21/12, 6h, a 22/12, 6h (horário de Brasília).
Antes das 6h de 21/12 o ciclo imprime `AGUARDANDO` e não faz nada: responda em uma linha.
Às 6h07 de 22/12 (rodada avulsa "Listas 22/12 fim"), ou quando o ciclo imprimir `FIM`:

1. Rodar o ciclo uma última vez e publicar se aparecer PUBLICAR.
2. Encerrar o monitor: `pkill -f "monitor.py .*monitorlistas"`. Não relançar o vigia.
3. Desativar a tarefa "Listas de votação" e a tarefa "Reserva das listas (hora em hora)"
   (update_trigger, enabled=false) e arquivar a sessão "Reserva das listas".
4. Gerar o relatório completo da plataforma de listas (votações captadas na janela, por Casa, horários,
   tempo entre o fim da votação e a publicação, retificações, prévias do Senado, falhas e reinícios),
   como artefato separado e privado, nunca na página pública. Responder com o link do relatório e
   o total de votações da página.

Rodadas que dispararem depois do Fim: não rodar o ciclo; responder em uma linha.
