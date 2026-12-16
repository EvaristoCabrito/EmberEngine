# EmberEngineB

Read `AGENTS.md` first: its rules bind every agent and every chat.

## NUNCA FUNDO CINZA EM IMAGEM DE CONFERÊNCIA: CINZA ESCONDE TODOS OS ERROS
O usuário, 2026-12-11, colado umas 200 vezes: "cinza não serve para referência, cinza esconde todos os erros, eu nunca mais quero ver uma
tela cinza"; "essa é a última vez que eu vou dizer, grava e grava bem".
- Nenhuma imagem de teste, comparação, antes e depois ou folha de quadros leva fundo cinza, de nenhum tom. Fundo das conferências: preto.

## NUNCA ABRIR O APP DE STATUS: SÓ ELE ABRE, NADA RODA SEM ELE ABRIR (2026-12-14)
O usuário, 2026-12-14 ~2:30 AM: "nunca rodar nada sem eu abrir o app !!!!!!!!!! NUNCA". Nenhum agente inicia ou reinicia
`tools/status-app/server.py` nem relança jobs da fila com o app desligado. Detalhes no AGENTS.md (topo).

## NADA COMEÇA SOZINHO: SÓ ELE APERTA START (2026-12-14, vale por cima de "A FILA NUNCA PARA" abaixo)
O usuário, 2026-12-14 ~12:35 PM: "não iniciar nenhum trabalho automaticamente !!!! EU somente eu aperto start"; "nada automático";
"eu quero controlar". Ao abrir, o app relançou 348 jobs sozinho; as janelas de PowerShell deles tomaram o PC e ele tirou da tomada.
- O app não relança job perdido ao abrir (fica na lista de perdidos, com o botão dele), não recomeça job que falhou, não solta job
  parado, e todo job novo entra na fila parado. Nenhum agente relança nada.
- Todo PowerShell chamado por script leva `creationflags=0x08000000` (sem janela).

## TODO CARTÃO DO APP DIZ A UNIDADE, O QUE ESTÁ FAZENDO E O PROGRESSO QUADRO A QUADRO (2026-12-14)
O usuário, 2026-12-14 ~2:30 PM: "TODOS OS CARDS PRECISAM DIZER EXATAMENTE QUAL UNIDADE E O QUE ESTAO FAZENDO ALEM DO PROGRESSO FRAME POR
FRAME"; "ISSO JA DEVERIA EXISTIR DESDE O PRIMEIRO DIA"; "EU QUERO VER ISSO NO APP SEM PRECISAR PEDIR".
- Nenhum cartão com nome de script ("Refazer", "Cpu Receita") nem 0% parado: a unidade (do vídeo/pasta), o passo de agora, quadros feitos
  de quantos e a hora de terminar. Todo trabalho novo já nasce escrevendo isso num registro que o app lê (server.py: argv_frames,
  quadros_log).

## APP DE STATUS: NUNCA MAIS MUDAR AS CORES, NUNCA MAIS MEXER NO MENU, NUNCA INVENTAR NADA
O usuário, 2026-12-11 ~7:55 AM: "nunca mais mudar as cores"; "nunca mais mudar o menu"; "nunca mais inventar nada"; "faz o app funcionar".
- As cores do app (`tools/status-app/index.html`) ficam como estão: o card que trabalha com o laranja dele; o passo do meio sem o bloco
  laranja ("laranja sem isso no meio"). Nenhuma cor muda, nunca mais.
- O menu não muda. Nada novo entra no app por conta própria.
- O trabalho no app é só fazê-lo funcionar: progresso, nomes, números e fila certos.

## MATTE DECIDIDO 12-11 5:38 PM: CORPO NO MATANYONE 2, ARMAS/EFEITOS/MONSTROS NO VIDEOMAMA, JUNTA, ELE LIMPA O RESTO NA MÃO
O usuário, 2026-12-11 5:38 PM: "we are going to use [MatAnyone 2] for the body and [VideoMaMa] for the weapons FX and monsters and
combine them, I will clean the rest by hand". Vale por cima da regra "tudo CPU pré-Sonnet" logo abaixo (a palavra mais nova ganha).
- Humanoide: o corpo sai do MatAnyone 2; armas e efeitos (magias) saem do VideoMaMa; a junção NUNCA é o quadro inteiro: o corpo
  limpo do MatAnyone 2 fica, e do VideoMaMa entra só o que falta, só dentro da área das armas/efeitos (máscara do SAM2 só das armas).
  O usuário, 12-11 ~7:25 PM: "por que você junta todo o podre e não só a parte que está faltando? tinha um sprite limpo, chegou com um
  sujão e juntou tudo"; "que mané receita" (ele disse "combine them"; o "por pixel, o mais opaco, no quadro todo" foi invenção).
  Junção: build/video-cut/neera-ver-aqui/juntar-so-faltando.py. As duas na placa, guia SAM2 (tools/scripts/sprites/video_matte_gpu.py).
- VIDEOMAMA SÓ FAZ MÁSCARA DE ARMAS E EFEITOS, NUNCA CRIATURA (o usuário, 2026-12-13 ~7:20 PM: "Video Mama não funciona para criatura
  isso é lenda todas ficaram péssimas"; "ele só faz máscara para efeitos e armas"; "só isso"). O Ganso de Três Cabeças nele perdeu uma
  cabeça inteira. Criatura/monstro: o matte do Familiar, video_matte.py como estava no git ceb273ff (12-07), BiRefNet na CPU, quadro
  inteiro, 12 threads, nada acrescentado (cópia em build/video-cut/three-headed-goose-cpu/tool).
- O que sobrar de erro ele limpa na mão: entregar os quadros como PNG com transparência de verdade, um arquivo por quadro, numa pasta
  que ele abre (modelo: build/video-cut/remake-zero/teste-partes/garam/idle-PNG-transparente e magia-PNG-transparente).
- Receita feita no Garam: Garam idle-v2 VideoMaMa por partes-20261211/juntar-corpo.py e Garam magia VideoMaMa com efeitos-20261211/juntar.py.

## (SUBSTITUÍDO 12-11 5:38 PM pela regra acima) MODELO ESCOLHIDO: TUDO CPU PRÉ-SONNET, REFAZ TUDO E GRAVA POR CIMA
O usuário, 2026-12-11 ~1:35 PM: "VAI SER TUDO cpu PRE SONNET"; "E VAI REFAZER TUDO QUE JA TINHA E SALVAR TUDO EM CIMA NAO ME IMPORTO JA
VI QUE ESTA INUTILIZAVEL".
- Todo matte e todo corte usam só as ferramentas de antes do Sonnet (CORRIGIDO 12-14: o daee4b29 NÃO era pré-Sonnet; o video_matte.py nasceu em 17/10, dia do Sonnet, sem esticar o alpha e sem pymatting; o de antes do Sonnet é o Engine2, ver o topo de docs/SPRITE_STANDARD.md) (git daee4b29, cópia em build/video-cut/kael-v4-idle12-presonnet/old):
  video_matte.py antigo (BiRefNet na CPU, quadro inteiro) e video_sprite.py antigo. Nada de GPU, SAM2, MatAnyone, VideoMaMa.
- Tudo o que já existia é refeito assim e gravado por cima, nos quatro tamanhos (Alta, Média 64, Leve 36, Cinemática). Old Neera e Voss
  Final continuam fora. Entra no jogo só no Cook dele.
- "NÃO PRESERVAR O ANTIGO SALVA TUDO EM CIMA SEM DÓ": nenhuma cópia de segurança, nenhuma pasta antiga guardada.

## (ANTES DA ESCOLHA) ATÉ ELE ESCOLHER O MODELO DE MATTE: SÓ OS TESTES DELE ANDAM, SEMPRE NA FRENTE
O usuário, 2026-12-11 ~1 PM: "sempre prioridade nos testes"; "enquanto eu não sei qual modelo usar ... só faz os meus testes, de nada
mais"; "enquanto eu não souber que modelo usar nada mais vai andar". Só vale o que veio antes do Sonnet (CORRIGIDO 12-14: o daee4b29 NÃO era pré-Sonnet; o video_matte.py nasceu em 17/10, dia do Sonnet, sem esticar o alpha e sem pymatting; o de antes do Sonnet é o Engine2, ver o topo de docs/SPRITE_STANDARD.md).
- Todo teste dele entra logo depois do que está rodando (o que roda termina, nunca é parado). Nenhum job novo que não seja teste é
  lançado até ele dizer qual modelo fica.

## A FILA NUNCA PARA: NÃO EXISTE PAUSE. A ORDEM DA FILA É QUEM MANDA
O usuário, 2026-12-11 ~8 AM: "a ordem da fila é quem manda"; "ninguém vai jamais pular a fila". Nenhum agente passa um job na frente
nem muda a ordem; só ele, arrastando.
O usuário, 2026-12-11 ~8 AM: "nunca pausar, nunca deve ficar parada"; "assim que eu abrir o app ele vai rodar e seguir a fila, nunca para
até eu desligar"; "não existe pause".
- O app abriu, a fila roda, na ordem dela, o tempo todo, até ele desligar o PC.
- Nenhum agente pausa, segura ou para um job da fila. "Não existe congelar nada" (12-11 ~9:25 AM). Ao abrir, o app solta tudo o
  que estiver pausado.
- A única coisa parecida com pause é trocar a hora de matte para corte ("apenas mudar de matte para cut, isso é o mais próximo de pause
  que existe"), e quem troca é ele.
- 12-11 ~meio-dia: "regra antiga regra nova sempre foi nunca parar". A troca de hora também não para nada: um matte e um corte rodam
  sempre, cada linha com o primeiro da fila dela.
- 12-11 ~12:20 PM: "se o app está ligado ele vai tentar rodar full time e nunca vai desistir". Job que falhou recomeça sozinho; o que o
  PC perdeu recomeça sozinho quando o app abre. Só um card que ele apagou não volta.
- "Zero pause, zero trava, zero esperar por outro": nenhum job fica esperando outro job ou um olhar dele; a ordem é a da fila.

## NEERA: CORTES NOVOS SÓ NA V3, A BONECA EXTRA
O usuário, 2026-12-11 ~7 AM: "V3 RECEBE OS CORTES NOVOS, NÃO TOCAR EM OLD NEERA, NÃO TOCAR EM NEERA, SÓ V3, SÓ A BONECA EXTRA"; "não existe
uma V2"; "salvar essa porra, a única coisa que interessa".
- Três bonecas: **Neera** e **Old Neera** nunca são tocadas (nenhum corte, nenhuma mudança de spec, nada). A **V3**, a boneca extra, é a
  única que recebe cortes novos.
- Nunca dizer "V2". Antes de cortar, conferir nos dados do jogo qual pasta é a V3; nunca supor.

## NUNCA FAZER AJUSTE DE COR (12-12, vale por cima do trecho logo abaixo)
O usuário, 2026-12-12 ~12:20 AM, no idle-v2 do Garam: "Tira o ajuste"; "is diferent from the frames I worked on too, never do color
adjustments".
- O sprite tem exatamente as cores dos quadros que ele trabalhou. Todo clipe cortado sai sem `colorMatch`, `exposure`, `light` ou
  qualquer curva; ao gravar por cima de uma ficha antiga, os ajustes de cor dela são tirados antes.

## (SUBSTITUÍDO 12-12 pela regra acima) COR: AJUSTADA AO IDLE DA PRÓPRIA UNIDADE, NUNCA À COR DE OUTRO PERSONAGEM
O usuário, 2026-12-10: "tem que ser ajustado na cor do idle não a cor de outro persnagem como estava fazendo"; "a minha unica regra é
manter o máximo loop possível".
- A referência de cor de cada clipe é o idle da própria unidade. Nunca a cor de outro personagem, de um set ou de uma referência de fora
  (o colorMatch antigo fazia isso e escureceu a Neera: "eu sempre odiei como ela esta escura").
- Nenhuma cor muda antes de todos os clipes da unidade estarem prontos, juntos, para comparar (o usuário, 12-10: "nao vai mudar ate
  ter todos os outros clipes juntos para comparar"). Mostrar o antes e depois lado a lado antes de aplicar.
- A regra dele de sempre: o maior loop possível.

## NUNCA LARGAR NADA NO MEIO: SEMPRE TERMINA TUDO ANTES DE FAZER QUALQUER OUTRA COISA
O usuário, 2026-12-11 3:40 AM: "NUNCA LARGAR NADA NO MEIO"; "SEMPRE TERMINA TUDO ANTES DE FAZER QUALQUER OUTRA COISA"; "SALVA DE UMA VEZ
POR TODAS"; "eu tava fazendo o lobo, para de cortar as coisas no meio".
- O trabalho que começou (um job da fila, um matte, um corte, uma tarefa sua) vai até o fim antes de qualquer outro começar.
- Nunca pausar, matar, relançar, passar na frente ou entregar a vez de algo que está rodando ou já começou.
- Na fila do app de status: o job que começou segura a fila até o job inteiro terminar; só então entra o próximo na ordem dele.

## NUNCA ABRIR SESSÃO DENTRO DE SESSÃO, NUNCA FORK, NUNCA JANELA NOVA
O usuário, 2026-12-04: "não abrir mais tópicos dentro de tópicos nunca jamais eu odeio essa bosta confusa"; 2026-12-11 ~9:25 AM: "nunca
mais criar fork"; "nunca mais novas janelas, quanto mais janelas pior".
- Nenhum start_session, cartão de "nova sessão", oferta ou hand-off: todo pedido é feito no próprio chat em que ele escreveu.

## NUNCA PARAR O QUE ESTÁ FAZENDO POR CAUSA DE UMA MENSAGEM
O usuário, 2026-11-27: "nunca mandei parar nada que está fazendo em nenhum momento de nenhum chat, quando quiser parar eu clico em parar";
"deveria estar em todos os documentos possíveis".
- Uma mensagem dele, seja pedido, reclamação, dúvida, correção ou pergunta, nunca para, pausa, cancela, desfaz, tira da fila, encurta
  nem adia o trabalho em andamento ou na fila.
- Responda em uma linha e siga com o que estava fazendo.
- Ele escreve na hora porque senão esquece ("se eu ficar escrevendo em papelzinho vou me perder"): cada mensagem é um lembrete para a
  fila, nunca uma ordem de parar.
- Só para quando ele clica em **Parar**.
