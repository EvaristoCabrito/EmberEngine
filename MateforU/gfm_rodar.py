"""GFM (animais peludos, MIT) quadro a quadro, so na area do bicho e em resolucao cheia.
uso: gfm_rodar.py <quadros> <pha do Matting Anything 2 (so para a caixa)> <saida>"""
import os, sys, types
import numpy as np, torch, torch.nn.functional as Fn
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "terceiros", "GFM", "core"))
import torchvision.models as tvm
_r34 = tvm.resnet34
tvm.resnet34 = lambda pretrained=False, **k: _r34(weights=None)   # os pesos do GFM substituem tudo
from gfm import GFM

quadros, pha, saida = sys.argv[1:4]
os.makedirs(saida, exist_ok=True)
args = types.SimpleNamespace(backbone="r34_2b", rosta="TT")
modelo = GFM(args)
ck = torch.load(os.path.join(AQUI, "terceiros", "pesos", "gfm_r2b_tt.pth"), map_location="cpu", weights_only=True)
modelo.load_state_dict(ck, strict=True)
modelo = modelo.cuda().eval()
torch.backends.cudnn.deterministic = True
torch.backends.cudnn.benchmark = False


def rodar(img, h, w):
    """img: tensor 1x3xHxW 0-255; roda o GFM no tamanho (h, w) multiplo de 32, devolve glance (classes) e focus no tamanho original."""
    H, W = img.shape[-2:]
    x = Fn.interpolate(img, size=(h, w), mode="bilinear", align_corners=False, antialias=True)
    g, f, _ = modelo(x)
    g = Fn.interpolate(g, size=(H, W), mode="bilinear", align_corners=False)
    f = Fn.interpolate(f, size=(H, W), mode="bilinear", align_corners=False)
    return g.argmax(1)[0], f[0, 0]


nomes = sorted(n for n in os.listdir(quadros) if n.endswith(".png"))
with torch.inference_mode():
    for n in nomes:
        I = np.asarray(Image.open(os.path.join(quadros, n)).convert("RGB"))
        a = np.asarray(Image.open(os.path.join(pha, n)))
        ys, xs = np.nonzero(a > 5)
        y0, y1 = max(0, ys.min() - 64), min(I.shape[0], ys.max() + 65)
        x0, x1 = max(0, xs.min() - 64), min(I.shape[1], xs.max() + 65)
        c = torch.tensor(I[y0:y1, x0:x1].astype(np.float32), device="cuda").permute(2, 0, 1)[None]
        H, W = c.shape[-2:]
        m32 = lambda v, lim: max(32, min(lim, v) // 32 * 32)
        # glance (o que e bicho / borda / fundo) numa escala menor; focus (os fios) na resolucao cheia do recorte
        s = 640 / max(H, W)
        g, _ = rodar(c, m32(int(H * s), 1600), m32(int(W * s), 1600))
        _, f = rodar(c, m32(H, 1600), m32(W, 1600))
        alfa = torch.where(g == 2, 1.0, torch.where(g == 0, 0.0, f.clamp(0, 1)))
        out = np.zeros(I.shape[:2], np.uint8)
        out[y0:y1, x0:x1] = (alfa.cpu().numpy() * 255).round().astype(np.uint8)
        Image.fromarray(out).save(os.path.join(saida, n))
print("ok", len(nomes))
