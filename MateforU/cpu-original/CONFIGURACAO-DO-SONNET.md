# O que o Sonnet mudou na configuração (lido do git, 14/12; nada rodado)

Commits do Sonnet = os 95 com a assinatura "Co-Authored-By: ... Sonnet": 17–20/10 e 17–20/11 (o redo-sonnet.py de 20/11 achou os
mesmos pelo mesmo jeito).

## Ferramentas
video_matte.py e video_sprite.py: o Sonnet não mexeu. Só apply_sprite_overrides.py (b235758a, 18/11: "drop" e "reuse", poses).

## Configuração = as fichas (content/sprites/<set>/cut*.json) e o sprite-overrides.json
67 fichas mexidas nos commits de novembro. O que ele pôs:
| opção | onde | o que faz no corte |
|---|---|---|
| edgeKey | no topo de 27 fichas = o set inteiro | troca a separação simples da borda (unmix com o fundo) por um corte de borda próprio |
| light | no topo de 9 fichas | curva de luz no set inteiro (ajuste de cor) |
| colorMatch | 228 clipes | iguala a cor a uma referência (ajuste de cor; o que escureceu a Neera) |
| loopMin / loopMax | 119 / 117 clipes | encurta o laço |
| scaleTo / figurePx | 174 / 183 clipes | tamanho da figura |
| sprite-overrides.json | 16 vezes | qual arte o jogo usa por herói |

## A ficha da Isolde em 25/10 e em 18/11 00:15
Sem light; colorMatch em 1 clipe só (o hit). Matte: o video_matte.py do Ember (BiRefNet general, quadro inteiro), que NÃO é o de antes do Sonnet: nasceu em 17/10, sem esticar o alpha e sem pymatting. O de antes do Sonnet é o Engine2 (rembg + decontaminate.py).
O edgeKey NÃO é do Sonnet: é do usuário (09/11, Kael V3) e mantém os efeitos; nunca tirar.

## Depois (Opus, 20/11, o redo de tudo que o Sonnet fez)
O redo refez os mattes recortando a figura (+60 px) e Voss/Kael/Isolde no BiRefNet HR 2048; as fichas continuaram com as opções acima.
Hoje: de 400 fichas, 250 com colorMatch, 141 com edgeKey, 109 com light.

## No programa (MateforU/fabrica.py, rota cpu/criatura → cpu_receita.py)
A configuração do Engine2, a de antes do Sonnet: o mesmo birefnet-general.onnx pelo rembg com os padrões (LANCZOS, alpha esticado),
depois o decontaminate.py do Engine2 (pymatting) e PNG RGBA com alpha bleeding.
