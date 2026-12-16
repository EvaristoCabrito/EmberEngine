# MateforU: as duas peças e o formato combinado

Pasta de trabalho dividida entre o GPT e o Claude. Nenhuma das ferramentas grava por cima de um quadro de produção.

| Arquivo | De quem | O que faz |
|---|---|---|
| `ember_matte.py`, `test_smoke.py`, `run_windows.bat`, `README.md`, `requirements.txt` | GPT | recorta pela cor do fundo e conserta o alpha onde os vizinhos e a cor do quadro concordam (`--review-only` só marca) |
| `detector_alpha.py` | Claude | só aponta: quadro, pedaço que SUMIU ou SOBROU, caixa, e se o vídeo original confirma |
| `relatorios/<pasta-mãe>__<pasta>/` | Claude | `erros.txt` (a lista), `relatorio.json` (para ferramenta), `conferencia.mp4` (o clipe tocando no preto, caixa vermelha = sumiu, amarela = sobrou) |

## Rodar o detector

```powershell
C:\EmberEngineB\build\ml\venv\Scripts\python.exe C:\EmberEngineB\MateforU\detector_alpha.py "PASTA-DO-CLIPE" --loop
```

- PASTA = pares `src-NNNN.png` + `alpha-NNNN.png` (saída do matte), ou PNGs com transparência, um por quadro.
- `--loop` só para clipe em loop (idle): o último quadro vira vizinho do primeiro.
- Leve: 2 núcleos, meia resolução para achar, caixas no tamanho cheio. Cerca de 1,5 s por quadro.

## Formato `relatorio.json` (para o GPT ler)

```json
{
 "ferramenta": "MateforU/detector_alpha.py",
 "pasta": "C:\\...\\voss-ex\\cast", "formato": "src+alpha" | "rgba", "loop": false, "fps": 24,
 "quadros": [primeiro, último], "total_quadros": 94, "quadros_com_erro": [54],
 "erros": [{"quadro": 54, "tipo": "SUMIU" | "SOBROU", "px": 1624, "caixa": [x0, y0, x1, y1],
            "confirmado_no_video": true | false | null, "arquivo_alpha": "C:\\...\\alpha-0054.png"}]
}
```

Um conserto que leia este arquivo mexe só dentro de `caixa` e grava numa pasta nova, nunca no `arquivo_alpha`.

## Como o detector decide

Para cada quadro, os quadros a -2, -1, +1 e +2 são alinhados a ele pelo movimento (fluxo óptico, conferido na ida e na volta).
Se os vizinhos concordam entre si e o quadro discorda, e o pedaço tem 160 px ou mais, ele é apontado.
"Confirmado no vídeo" = no original existe mesmo boneco ali (SUMIU) ou é mesmo fundo (SOBROU).

Limite: quando os vizinhos erram iguais, a votação aponta o quadro certo como errado. Aconteceu no cast do Voss ex (quadro 54:
a explosão de luz está certa no 54 e encolhida no 53 e no 55) e saiu como "duvidoso (o vídeo não confirma)". Duvidoso = olhar
os quadros em volta, não só ele.

Provas (12-12): numa cópia de 16 quadros do idle-v2 do Garam, os três estragos postos de propósito foram achados no lugar exato
(pedaço de 40x30 apagado, tira fina de 8x60 apagada, quadrado de fundo acrescentado), e nenhum quadro sem estrago foi apontado.
