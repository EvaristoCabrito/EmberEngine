# O Crisol Apagado — o que falta pintar, modelar e programar

O mapa está montado com peças 3D que já existiam (2026-12-11): `content/maps/ember/crisol-apagado001.json`. Gerador:
`tools/scripts/maps/make_crisol_apagado.py` (`--dry` mostra a planta em letras; `--picture <prefixo>` desenha a planta sobre preto).
Planta desenhada: `build/crisol-apagado/planta-crisol-apagado.png`.

O pedido do usuário (2026-12-11): forja-catedral subterrânea tomada por cinzas em volta de um fosso de escória; Pátio das Cinzas,
Fosso de Escória com duas bocas de forno, Passarela Oeste (alta, estreita), Passarela Leste (quebrada), Bigorna do Crisol.

## 1. Como as alturas funcionam hoje

O jogo tem uma altura por hexágono e nenhuma regra de penhasco: uma unidade anda entre dois hexágonos vizinhos seja qual for a
diferença de altura. Todo objeto 3D bloqueia o passo; só parede e pilar param tiro; quem está mais alto atira por cima do que
está mais baixo. Por isso:

- Fosso no nível -1, pátio e borda no 0, passarelas e Bigorna no 2.
- Escadas e rampas são fileiras de meio nível (a escada central, as duas escadas das passarelas, a rampa de escombros e os
  degraus de ferro da Passarela Leste, a rampa do pátio para o fosso).
- Em toda outra beirada há uma peça 3D em cima do hexágono alto (grade baixa, corrente, pedra, alvenaria caída). O gerador recusa
  o mapa se sobrar um lugar por onde alguém desceria de uma altura fora das escadas.
- Não existe passar por baixo: as passarelas são paredões altos de dois hexágonos de largura encostados nas paredes laterais do
  salão, com o fosso só do lado de dentro. Por isso as duas bocas de forno ficam no paredão sul do fosso, uma de cada lado da
  rampa de entrada, e não embaixo das passarelas.
- Todo hexágono acima do nível 0 é "terreno alto" pela regra do jogo: custa 2 de movimento, dá defesa e ataque, e o arqueiro
  ganha o bônus contra quem está mais baixo. Vale para as duas passarelas e para a Bigorna.

## 2. Peças 3D que faltam (hoje há um substituto no lugar)

| Falta | Hoje no lugar | Onde |
|---|---|---|
| Tabuleiro de ponte de ferro (chapa e vigas enferrujadas) | chão de laje comum | as duas passarelas |
| Mureta baixa de ferro, quebrada | grade de lareira 3D, com correntes a cada quatro | beirada das passarelas e da escada central |
| Grade baixa da Bigorna | grade de lareira 3D e correntes | em volta da Bigorna |
| Correntes grossas atravessando o vão, do teto à passarela | correntes de ferro 3D em pé na mureta | passarelas |
| Boca de forno com grade | portão de ferro grande 3D (abre para quem chega perto) e a Forja 3D acesa no fundo | paredão sul do fosso, duas |
| Chaminé quadrada subindo ao teto | parede de basalto comum | em volta de cada boca de forno, cantos do salão |
| Cadinho de ferro suspenso por guindaste | Caldeirão 3D no chão, no centro | Bigorna |
| Alavanca do guindaste | correntes de ferro 3D | Bigorna, canto nordeste |
| Escada de ferro | degraus do próprio chão | Passarela Leste, lado norte da queda |
| Carretel de corrente | jaula de ferro 3D | Passarela Leste |
| Molde de fundição rachado / tombado | alvenaria caída 3D | fosso, Passarela Leste, pátio |
| Pilha de carvão, barras de ferro tortas, bigorna quebrada | nada (só a Bigorna no cepo 3D, inteira) | fosso, pátio, Bigorna |
| Duna de cinza, cinza acumulada nos cantos | o chão de cinza do Deep Ashen, plano | pátio |
| Chão de escória negra petrificada; chão de basalto talhado | cinza solta e laje comum | fosso; borda, passarelas, Bigorna |

## 3. Pintura de fundo

O mapa não tem pintura de fundo nem teto próprios ainda.

## 4. Regras que o jogo ainda não tem (código, não arte)

- **Reforços por turno** (as bocas de forno no turno 3–4): não existe. Hoje os seis inimigos dos fornos já estão lá dentro desde o
  começo, dois hexágonos atrás da grade; a grade abre quando qualquer unidade chega a um hexágono dela.
- **Alavanca do guindaste** (derruba o cadinho: cobertura permanente e dano em área): não existe.
- **Correntes das bocas de forno travadas ou arrebentadas por magia de campo**: não existe.
- **Meia cobertura**: não existe como número. A mureta para quem anda e não para tiro; a flecha de quem está embaixo é parada
  pelos hexágonos altos no caminho, a de quem está em cima passa.
- **Empurrão**: não existe.
- **Porta trancada**: a sala de armas abre com Gazua (regra que já existia).

## 5. Luz

- Luz âmbar: só as 15 pedras rachadas com brasa no fundo do fosso e as 2 forjas dentro das bocas de forno. Nenhuma tocha.
- Luz fria dos dutos de fumaça: não está feita. Hoje é só a luz geral fraca do mapa (sol 0,05; preenchimento 0,2). A "Luz da
  cripta" (furos pintados no teto) não foi ligada aqui: só entra em outro mapa com a palavra do usuário e com a pintura pronta.
- Faíscas: as luzinhas do mapa em âmbar, poucas e lentas (0,12 / 0,3). Elas sobem no mapa inteiro, não só do fosso.

## 6. Escolhas feitas na montagem (trocar se o usuário quiser)

- Nível do mapa: 12 (o mesmo da Cripta de Salazar); o Guardião do Crisol é 13.
- Abertura, borda do pátio: 2 Mortos em Brasa (`emberedZombie`), 1 Rastreador de Cinzas (`ashesCrawler`).
- Meio: 2 Cultistas da Forja (`blackCultist`) e 1 Bruxa de Fogo (`witch`) na Passarela Oeste; 2 Vanguardas de Brasa
  (`emberedVanguard`) e 1 Penitente Acorrentado (`chainBoundPenitent`) no fundo do fosso.
- Bigorna: Guardião do Crisol (`emberedVanguard`), 2 Vanguardas de Brasa, 1 Bruxa de Fogo, 1 Penitente Acorrentado.
- Em cada boca de forno: 2 Mortos em Brasa e 1 Penitente Acorrentado.
- Chão: pátio com trilha de laje no centro, cinza solta ao lado e cinza funda nas duas bordas (custa 2 de movimento).
- Vitória: derrotar todos. Névoa de guerra ligada.
- O mapa não está em nenhum lugar do mapa-múndi nem na lista de missões: falta o usuário dizer onde ele entra.
