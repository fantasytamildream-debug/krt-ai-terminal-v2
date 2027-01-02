"""KRT Terminal — local website. KRT.bat double-click செய்தால் இது ஓடும்.
உங்கள் PC-ல் மட்டும் (127.0.0.1) — வெளியே யாருக்கும் தெரியாது."""
import base64, gc, json, os, re, sys, threading, time, traceback, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
try:                                              # v140: glibc gives every thread its own memory arena → RSS creeps to the 512 MB
    import ctypes as _ct                           # limit and the big-player loops pause. 2 arenas = same speed, far less RAM.
    _ct.CDLL("libc.so.6").mallopt(-8, 2)           # M_ARENA_MAX = 2
except Exception:
    pass
import numpy as np
import pandas as pd

from krt.config import ROOT
from krt import strategy_guard as SG259
from krt.runner import run_scan, now_ist, market_open, angel_configured
from krt.chartink import CLAUSE_FILE, saved_clauses
from krt.config import load_settings
from krt.instruments import load as load_inst   # v147: module-level (Trident / alert picks used it unimported → silent failures)

# ───────────── v106 SELF-HEAL: new krt modules missing / uploaded to the wrong place ─────────────
# GitHub does not unzip, Windows renames duplicates to "brain (1).py", files land in the repo root …
# 1) search the whole project for a misplaced copy and load it as krt.<name>; 2) brain.py: fall back to the copy embedded below.
NEW_MODS = ["adaptive", "fastfeed", "paper", "pulse", "learning", "mcxwatch", "brain", "mood", "bestpicks", "fable", "sqs", "crash", "spreads", "combo", "footprint", "methods", "highprofit", "riser", "jarvis", "dhasvanth", "bigplayer", "coach", "bigvol", "jarvis_brain", "advance", "command", "guide", "jsniper", "smc", "bpadvice", "experts", "levelhist"]
_EMBED = {"brain": "eNqVW91y40Z2vtdTtLE1RWBEUZRm5B+u6cp4RrOWRxpNjeS1XVwWCyRBCSsQwACgKJph1VYu8gBJbnK1uUtVXiCV2zyKn2AfId85pxtoQKS1mSpbQKP79Onz/9N0HOdvf/3P/1DvPl6rbz++Onuvfv3Lv6lZFgSqyPxpGN+oV2equPULlS3iXCWxWiWLTCXLWOVBdh9kyo0T9erDWVvh7yTJC6+zt3dWqDDHQKF8dRPEQeZHagIgY4xE4V2g3vrjKOC9Qp7qqzwNJqEfhXnRU8FDGmRFiUG2iIJcLbOwKIJY+Tm2mQZqXzCZJ1P63FIfT1+dqyzIF1GR7+0D4tyf3IZxcBAFfhYTHEwNIoKK0WntKJMoyTE08aMoV+6Cni/fn/+swhnhNw78IgcRAjX28yDCahXGaulHdwezJFv62VQVQV5gCzr72yRTAQizUkkKdAlmT6lbmjWOksldkOXq13/+FxwinoXZ3C/CJJaRfJJkAT9dv3p3qg7Vj6+uX3+Hv1fvzj6oZVjcqjQC8gen8Q0IdYvT+jkWd/aU+laD7qk0C+bhYq78CJ+nK7V/8ky5kV8Envrf/1YxiKGuzunRvwGsvFDvz95e/0xsLNTF6594lhBVEVVyvMTBik4MeJGhsHKPTvaZQ0FOS4BC9Q+ScJ9Ei3lQOyQBnmQ+4e1PgYXZnwibh9MAIF7bNOmRyEAMjk4O5kFxm0yFLICCI96rqb86XAbB3SHwA2Ui0DxS4yy5C3inWZIUaRbGEMEbiHMu65J7fNWnw8BVHELS1IePZ5cfz0CExjn4H+T/3B+Xe+uDfdNXxw98Ij+eRsT9yZ1KfUhoFhOt6FDE+laupmEWTOhEgH3FLO6rl2DKGKsOUlonjN9XLzAqyGEZU3tJZAfvlPtjGIHXYMkSCI+TRTxl9cnn2ETl/jwlHZlgHBoW5ODJvjruPlMX58qFFF++97A7n6FP7NGSSJP2G5K4r9HBCb84Vu7cf1AvoE0gN4vGHy7P3wAGg9pXLx+vrhPZgvblyd53ECVScDIZZ0Q6mj0P84D+zsKio75fTG8CVroV09CIW0EGo7PnOM5eOE8TiAV2vN0zL/Finq7INMTp3t7lh9P3QNF16MFpK+f6SH13ds1Px/zk7b1++wdMWTtEf6eHk+LjTRJN8fzlCZ5x7BGOjNejrnr+XH1OY2E8otNikKaTTo3SSYHXk83e1fWr61MGWYTzAGPvcVbMypJljrfBkACQAdKfNnt7e9NgBg4TX90l7Gdb/dI/6nz1uddjKQTbSCfjXimTWVAsIF7dTpeHUmy3hHmI96yPbgqa/6Ke479D5R7jIfbUAY8QxTr5p6zAnOdQYAynHq23V7ykFbzKo2+YVX2MPY20MHfETHHZamqcr4kCG36EaVQTUgX+Xh0Cx5p0boLCdfJbf5osHU/RTBm6C+MpBvp95Xw4e/3OsT7lhV8scnwESObwlk+07o+XZ2+cXk2PwTRY50VQDs5Jgjt5UOAwPuTLNYDgECbBFoza4GsMznXBxaX+GwfEejCDRGdZPUbyuPHK7YhRsyjxy33SOBpFSSEbdauJ8wF2Gar9vjqyx5YyBmMGzn3TXAA0+HNqjwIhojRPV0EEDSPEeJ4/zt3UK3k0J4Jed+79aBHkrterbRwSOn2Vkb1xNSaHBs3n0I2uR9voAd6HhNuGAWdehyEIGyiP1nftxemsvvamRIBO01bHZjkfjte7X3W6ZnBZAu3UiRaNLbhaBeV4bYNXW72oLRG7xss0urBpRycK9r86JlFbDzDqNKVzYuvntVGhaASIY3fSVhd1hb8goeAHEZa5iAmNuHpoOZOx9caTAYQss0XkeI9sRcmNIltVH2ewuqozze+Utp8zCnGaa0VkLwbAYNiBz52Gk8Id8FR34g29QXcoFAoeJkFaqFP+AzewHQs5NyIjhoNzj9O+GMlP+i/7e/0c+WP9dLNAcKCfYXhy8wi/atZRVKGfL8yY+GV+02QZp9hK78IbaNgCFnwdp0JUTDMPEoLoFywxj7zQvPByfuZ9JuThjUXBNPDqMzJopw5/Xvrw0Xj/4QOrKGaLfr65/PG9zGDv3GbP2lZZCDb12YHIf0JyYFPgPHnUtC1BDFYby9Kuf8OSHV/yqGaM5vfkQDEdyhbATxx5ou2EcMASTt8sfSWFu4f4w68OKs84rCSBz9TxU8TEU3fGUziAaYar6/l9b7/TnW2ewVBB4xSfR7nTJG4VxI488BzP7InjG2TM36/7NLqvXMI7jwjxbuf4ZAcmjtmf8hWKjTkaLZKUgt+82sgQ92Fyq9mJWNkRXYcgVg/4RAzeeXAT9c797C4oquBQuRKHrwnKxhyRHBVJF+/+lJPyLBkkfsi3GHEPrLRlrMxRUvnyteruxLa4DfMd2QAnT/WUYD0ftOLWcKPzAk4y7m/Ur//0P/QFG7aGvfbmkL+aE95nTQFGhD3KKJysSeQsHSWkB6x4Nd3qN5WNDmlNu5OYwXW+/eFnigE/nl29o79X1x/P3p1WLAYmX8NaH/N6sra85U7S7EhyXD24vs96naPZ5sEcdEIHlfynxqZJpnWTEhgdw7w6P/14LdJlPltnaww9JXF2zrXWa1u0tuVtoHaUaVepGNgtYEv0yABqxojp1jhSBmDFWUQEa89tmZu7roC15pwXAIVDCiL0fkiuf2PHV43QjixjqcfNHXN/lStZUcU6YxKEcSrAxxDeu1yEbDDcfpJxSYeGMNiTnDLX7CmHLI8zXqwozUdcOoFq3tTtPEoIUe2r5zVUVoca3i7q1lMsVjtEalC8Z5wwQu0+vFU0ms5IG/He0EzLgn6SLYswyEzgrbPhncxtZs3u+pMWqi0sxRZwm/9PAXJ00g1xLBJYf55qicgOiFQn2SUfDYgsHjzf1n/K6neduqnXllhNppLncMTRFCdi/bRpsOoKu0V/GFYP+ipLW7E/J8o6Xm0Ri7CEDPCLpSE1Es78EAH/9GjkxLj6ZDrKJ+TutfQhNtaGV/v8QzjQk5PtLkUnFycIsEusfqe+QiHDrlTweipsAVyZutYiYB5lNLqdlyfYmA+0j7cX9IbU28XatsbW4y/HXUpj0yoySU3VkYI+QYzA0OwXnP8+uAARBbFL1Ka0+NjamNIrPaXcThIEfD5QXwICLSWp8uifrESAS4cZPLAkPLAgALgJ5t2HDvQ8K3Iq37l1zRUy1ydoKYNNGDIlsSCZSbx+/d3ZlQleCfSfF7p4JtCMGLP1r2RrGtDZRDUsBSppACZyzFYWN4bsY+Rc/DQp53CxZPgINmtnBfvRAoofJS2qbXv0CBDXOw2kPPiNQ1CpBiM8bjB4vMNLO94xRrV5KK76DA31COJnNYhEaqZp+fYbtOGj7rBAXB+3IgVmKtcJ2XWFBRzDTK2QHXs2NltMJYwX6bqzbnE1jsLoFk1nqrDYt1obWgMDUhJk06w4YxV5K+f3yun8OQll2qD3YmgZWoOAcOYxBjzeQxQxR+WfQcZBgGRorRWJSNMyotUi8pT4sPAfbSC9WT2EYhc6c+BWWr9XLUGNlQ5RMZ2SEyJxpaVPsIVFcGNhMf64PCIz0ivVRMDMnCXMqJRTuVi5zifI6naRzi3dp85u105IdcPJgP5SnQ9UC3M6SY8IWFUWx0kSufSM7Eub4h62xIsuK0rG5zBuNF/yQIdOjFf6Qwu5LIn/t2u+wJlT4UkMVmrVZrYYRV2a1FYIQnLX01oC2pAZu5OAmew814DwR9IFqmrQ/7UubaiKefX+1YfRu9Ofr8gMShxGc6QUT09leGQtpXNwGOFwJXVMf8T20ZO4P2glwZaiqi66zQldh0n71sdZqA6nP/mLSVV2Xd4SkUBXxFoTas2ggF34zsaUXfPYT/PbpHDvdZSFyvLbRRQd+LEfrXIKg/UMUPoe/SBS1LdnH6+uFdV31bfURYIlCKh3RRVO7oOh3zTNw5vbwmNvx60mszcTlqDU+1EdKmlzgeaBqwJGUu/FarFg6BDV67BPdRvCZwTJLLF8fJdKuOzInLJ0TVK9DThmfs7zjPRZE2XImvmiIXvxSMuotYhHamtY5EYkUMDWTLN9YVnPojk88vLEHKG24fPn65mDWsBofbcBMAl7WGpBRkuGS9msMX7EjJHCNTv7Udw/hrqUknCe3ITU0gGR0TzKSZepXyiSYASD89taF9CFaqO/ob5A44W3YCmIgyUNvqBBPHAX5RLl6zha6QbjhEQCb9JohAbFk6CUC12hY6lDg2NUGOcwKjo06FIcQ+ccOFRX/Vp91RVnK2NUu9NB2+PqYDlFJAqtCohgju2CqTuYNEr4VhlkTIcbzUw+2qjCk7ExRfpt3z8zVXr7a1USt8zVsP24H6fuglU/8ufjKRSvR15QILSgZJzSmnciThUyxzgZh284ZOlfY5CL2V9RhkjSWaQEzC36JY0hJv0tdifebndQ39JKDmsVbw7XvMmm3mfmhi6qtlTCMjaHBMyxOgdb+QQCEJ+oV87HQR12ULJk2KHPrg5Pf6J2X9qZjAb4PzXf3BhHwbOfZf7KHQwm9kr2ABzalwpEwIaVINB2Q1069ASblWyhAe7ocHBhfDsUKY4sCh2Bx1yv+0KGlwL7lyBLcvenDhpGaTA4GlaZ14jB+fFN4H5ZKjAnGFRtOTINLMCA/3IPfhr0sNNQ/YNaehWRl+qA0g7KM1w9o3ONOS6AHKiVjJAZIiwp8egeUYMs7WSjAUzrcnDUG2qcUsTmq2L71ljd01tjkrzKogRWKA5usCwtBrQc60Gf8qUr8yBoZYoHsPPAj0FwH7QdS0LEJ/BpxVhY6BN5AL4qfmCbocdxASkDPnll2IxPnumWSMuCyqB9nGeA4v43zIlPCySuIZp+dNBu5/MvtBAgVixK3FysE+zINK0K/exZQQnth1nlfpIVJqSkdMpvmB9fCmoEGgOC0tPqyUFWQmLe0FAJjfBMnR2KOgC4HKaXNsrcur+37BQJ6xcNkA5gjP5ss0e1f9oAIH69lLs0yaI4SGYH0qFXr354rdZAodc5niHEpCsAVHSD74DHQ9hMaEj5G9zPOTbmmBeUIUo9tXvZ33Eu3759antELByrE6XZKTGlmyjoSfvwwxzeJ3QvB5knzBinKptaNFIZKsvbcpY/e9znEkuRxL/VtiILcMGNub1HnalHOuYuYQrpysFijqYexG3WMGnLsC1m7ZcwdVlv2wSdGTz0JKsXxP04p1DrE6XaS2nC2K0kihbpkhRVTamdI9Nzyek4NsQNjihE+0JXqHKOD8/PQQPhOsByfTxGLWo1HycR37vhpkDp+j+RNy6ABRlRJDuoFGRAvBEHitfm+wc68KIrBzrw4im3ISlnHDxANzMmRGbMMDdRsIUpKTMqFIKjAmG2obmfoAh8fsNBwHzENUj9GuODloCheqN+B953Aar/N+UI1Z/xnQIkGTFJE426Og+TqVxVHEpVsfOnWI/6K4w5jzSCc8c/xdV9KCuL5IUcy7aGCAz0Meohbi2x3AK4cUWpCV3y3CZwHWg/BfsjpGwLTBK+xzB1eG1gloyBRLlLZpmIvKRyIlnE2CJDNYIeYij6irMtahDQQ9mMAjiLudQop5y7altwTYaGBRWsc7wtwnDBm/b0DbP1lCC0qAxC0VHV+mpxiZpqmVNERCitrHWTYpG22qr161/+FWHcMyj7lO7qmY/T2PrYUVslwbmkIPv1qZRscIsowZ2eDtNxynUN6sEKBXnmh90zuTur5177uMI4C6i+qTtdXAyiq1gYysNfEL1rhhQ0FXnxFrXLBlWhYFiVecpSFC19pGKyNxkPl80IZBEpRe9PXDWBCOnsEYoYYuBo0wG9avqYNbQxs3QR9p3fRbUYYxhMRjrADasgY68LBLhKpEM0v5jc/t0nlDpSzZa7zvsELhD5cJEIuTLKoPmM4nEkv0a2ByySxc1to5DFcbTPQhVLt7ijfvRDTvr5ainzCNCTTl1IjEZzYxNiuuazUDRtE8watOlmDdvks4Y1FUEHoVGlqeJicKHWfaP9SxhTLx+K2XAyGIe/SEdEUUzgiol+4UJLLnew7NsMuVyN0LciyosQsKniZsjiUmjjddQV0o1cenNUvtSk5ExT7v0d0q2/0h1NubBG3gI4dzgE00IgCY1OSdw32ujRYJXXmwtGZdchl9528yLZ33FbRS7yUjLMT+XEC0CUIRvW7tspNL+MNNiBDvQdvSEXnap48oI1/MnrN14ZbO6cSp85BL6wanE74joOYC/K9N1a1S1TzZ0b0Wd7CdWfpQYmx6XDN4shnk0J+iiEQHnwXlLCNh6orHLRCYtgnru8wZ3J+LGpY+Jlb6Pv3BCATEqjCLYrIwHR1p5XxNtELLIu//TkOksb6msnxZNrbeWpL9bhlI6cnr7ESGogNQ1Sjy13Eu1qiPX56buPT9xhpBs6tctUckdETg1BzD81BiZFY8AtyUEF2Jr0bJsk1uXRPB0yYu5WKSZFb1eEn3OsYA1I8IGRC3svbbR2b1aFG/cmHZRvfWtWW4nJ7pc8oTfajGx2v3ZrpM12z4zxHV6ax3dt+rWbNyNQK4hqrDNXcraQgB1Sv343i65t9a2LV9jbz/CWl9vLK33Blaa+fXvLs2WQZKtZkmuIjVXf0Qqvy95bLc7vquo016z51yAUYqCdi+s3VLMswUepsSDSxrV2asNCWBwaSDkMpa2htrhcA+DORNWV0Im46V3Y54zqTQwuC6R0canzUmqd99tjqV7zUOI55qSpFO/98fT6kkov9DuWdJFTGMGtIOnwhXGNlKWgmZ36Opxpc+Otr+uC8Pv9sjHW2JhbTOE8jBD+6kBzyaVl4LJunH9DvxCYcSm/CgJhnEw/8V6Gk2waZOyt9InJNeh2nTpqm0sR6rgybx2q8LpWGTWDG2E4g1rEBjYeYED6CUblvsdeb+yr05rrHECAFGtdEOAAmgxpykaUqKm+L4MAbkwNxHgyvzBZLC6q5XXzW0aUNetbDy0/e9wj3WozZSFZNkanPls+Sju47PV+P9ALdBWdPzd0jMlSzdNSwjJxnS0CEY8RmxcKnGCFZly1cp5913t2Yat0+QOaYGnYXAH2njybVNX4lxplW1//jmH4BGWosvhmoGO2Ybln7Qq77nNmVZ+T2Ncj3lFeKT972HpCq91ZCVTVFy3JXnVCMSS3EQa9z4dl05MW02EadtYYfO7BVsbf2PueemT/xej3VMMFaANdjpf2msx0NZtNdmmky/HKajfQo0J4OYur4gRRfEZP/b3OpUq9K5lQ9rV/yVm13KSVuFjSlFY3Z/FqhdhGRTG3Lim1SLxsscstpXXrb3/9r3/XPxykqwgt0esWcbOlr963+AeGMofiGsn212ktyUob2VVaplVIafd21Di/Xaz4bikmM6P0XTf8uk2P5pEeuj46vD4+vH4hFx5QSdBpMuUyul3IQVraYKRpXu4rShTlx1sMWJekCHb9DkVayS1S5EHv6KQ7bO86AFvOfySAIci14Sch3QaWlGxHXed3ZzKlmvp5XsXwZaF8i+k5g2KqZymJIhnXPjeSei/MlX6dnEMcTLYaUOpFCSvZl14t7XPf1DKPWuJXOo3GJNtr2FMT7gRZ9p/FUvckKwfSttuAyJHd0pu0ybGwMaLwNSPfngdsiIkdx137pifdyCVkGaVUx7yNOhcQMtqzfv48ZbPCoX2vGepTTwEhWqXpRSpG5SG09J/faNi0yHpqa88MM1Drs7bhN5OrCJemFA3VfSzRT5yrRkt8mf1uZSSo08v9KqoCu+ePC/HysydyLOeevgxiWiZUZQdYg/Ww7PExHufUMJN1Vt/nvHYBRX5BtQOaBUmbvhIl7Wp0niq8tn5eV8/k+aaJn5pxkzv6+pcQZceCybQl1S276E9nvNXP/TQK/EYYsGmmnwFu5VQ9DGLG8y1VLMCkxlULYmPOt2AguXQRqKDfRgRe5U4xYu8z1fF2akcwQ8Z2MrvBfAQKm73/A7ZcSZ0="}   # snapshot of krt/brain.py at v106 (real file wins when present)
HEAL = {"moved": {}, "embedded": [], "missing": []}


def _heal_modules():
    import glob, importlib, importlib.util, sys, zlib as _z
    import krt as _pkg
    for m in NEW_MODS:
        try:
            importlib.import_module(f"krt.{m}")
            continue
        except ImportError:
            pass
        cands = [p for p in glob.glob(str(ROOT / "**" / f"{m}*.py"), recursive=True)
                 if "__pycache__" not in p and "/tests/" not in p.replace("\\", "/") and Path(p).stem.split(" ")[0].split("(")[0] == m]
        cands.sort(key=lambda p: (Path(p).name != f"{m}.py", len(p)))
        done = False
        for p in cands:
            try:
                spec = importlib.util.spec_from_file_location(f"krt.{m}", p)
                mod = importlib.util.module_from_spec(spec)
                sys.modules[f"krt.{m}"] = mod
                spec.loader.exec_module(mod)
                setattr(_pkg, m, mod)
                HEAL["moved"][m] = str(Path(p).relative_to(ROOT)) if str(p).startswith(str(ROOT)) else p
                done = True
                break
            except Exception:
                sys.modules.pop(f"krt.{m}", None)
        if not done and m in _EMBED:
            try:
                (ROOT / "krt" / f"{m}.py").write_bytes(_z.decompress(base64.b64decode(_EMBED[m])))
                importlib.invalidate_caches()
                importlib.import_module(f"krt.{m}")
                HEAL["embedded"].append(m)
                done = True
            except Exception:
                pass
        if not done:
            HEAL["missing"].append(m)


try:
    _heal_modules()
except Exception:
    traceback.print_exc()

HOSTED = bool(os.getenv("RENDER") or os.getenv("HOSTED"))
PORT = int(os.getenv("PORT", "8765"))
APP_PASSWORD = os.getenv("APP_PASSWORD", "")
STATE = {"scanning": False, "result": None, "error": None, "last_run": None, "slot": None,
         "full": None, "full_error": None, "full_running": False, "full_last": None, "progress": "", "fslot": None}
ANGEL = None
LOCK = threading.Lock()
# v225: Angel.shared() schedules every SDK attempt. No scan-wide API lock.


def _nan_safe(o):
    if isinstance(o, float) and (o != o or o in (float("inf"), float("-inf"))):
        return None
    if isinstance(o, dict):
        return {k: _nan_safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_nan_safe(v) for v in o]
    return o


def _json(o):
    """NaN / Infinity browser JSON-ஐ உடைக்கும் → None (இதனால் 'Server-ஐ அடைய முடியவில்லை' வந்தது)."""
    try:
        return json.dumps(o, default=str, ensure_ascii=False, allow_nan=False)
    except ValueError:
        return json.dumps(_nan_safe(o), default=str, ensure_ascii=False)


def do_scan(at=None):
    with LOCK:
        if STATE["scanning"]:
            return False
        STATE["scanning"] = True
    try:
        if not angel_configured():
            raise RuntimeError("Angel One connect ஆகவில்லை — demo data காட்டப்படாது")
        if get_angel().paused("candle"):
            raise RuntimeError("Angel candles paused · Chartink deferred")
        res = run_scan("angel", at or None)
        STATE.update(result=res, error=None)
    except Exception as e:
        traceback.print_exc()
        STATE["error"] = str(e)
    finally:
        STATE["last_run"] = str(now_ist())
        STATE["scanning"] = False
    return True


def do_full():
    with LOCK:
        if STATE["full_running"]:
            return False
        STATE.update(full_running=True, progress="Live quotes", full_error=None)
    try:
        if not angel_configured():
            raise RuntimeError("Angel One connect ஆகவில்லை — Render Environment-ல் ANGEL_API_KEY, ANGEL_CLIENT_ID, ANGEL_MPIN, ANGEL_TOTP_SECRET வேண்டும்")
        from krt.fullscan import run_full
        ag = get_angel()
        # Preserve Goki priority without freezing all other scans for 120s.
        with ag.deep_scan():
            sources = tuple(d for d in (HD.get("daily"), PTD.get("d")) if d)
            res = run_full(ag, lambda m: STATE.update(progress=m), daily_sources=sources)
        old = STATE.get("full") or {}
        if old.get("session") != res.get("session"):
            old = {}
        if old.get("goki") and not res.get("goki"):
            res["goki"] = old["goki"]            # 👑 Goki radar — 15-min loop, deep scan அழிக்கக்கூடாது
        if old.get("power") and not res.get("power"):
            res["power"] = old["power"]          # POWER OI தனி loop — deep scan அழிக்கக்கூடாது
            try:
                from krt.fullscan import compute_all_rounder
                compute_all_rounder(res)
            except Exception:
                pass
        STATE.update(full=res, full_error=None, full_last=str(now_ist()))
        mem_guard("deep scan")                                 # v112: return the scan's pandas memory to the OS
        try:
            from krt.store import SNAP
            from krt.fullscan import export_cache
            snap = dict(res)
            snap["tracking"] = {k: v for k, v in (res.get("tracking") or {}).items() if k != "history"}
            SNAP.load()
            SNAP.data = {"result": snap, "cache": export_cache(), "saved": str(now_ist())}
            SNAP.dirty = True
            SNAP.save()
        except Exception:
            traceback.print_exc()
    except Exception as e:
        traceback.print_exc()
        STATE["full_error"] = str(e)
    finally:
        STATE.update(full_running=False, progress="")
    return True


V4E = {"err": None, "t": None}


def _snap_put(c):
    """Call-ஐ STATE['full']['tracking'] snapshot-ல் உடனே சேர்/update (today + history)."""
    if not c:
        return
    tr = (STATE.get("full") or {}).get("tracking")
    if not isinstance(tr, dict):
        return
    for key in ("today", "history"):
        lst = tr.setdefault(key, [])
        for i, x in enumerate(lst):
            if x.get("id") == c["id"]:
                lst[i] = dict(c)
                break
        else:
            lst.insert(0, dict(c))


def v4_loop():
    """🔥 KRT AI V4: market நேரத்தில் ஒவ்வொரு நிமிடமும் (completed 1-min candle) 4 index × 5 strategies. Browser close ஆனாலும் server-ல் ஓடும்."""
    global ANGEL
    done = None
    while True:
        time.sleep(5)
        try:
            # ⚠ now_ist() நிமிடத்துக்கு floor பண்ணும் (seconds = 0) — அதனால் இங்கே real clock
            real = pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None)
            V4E["beat"] = real.strftime("%H:%M:%S")
            t = real.floor("1min")
            slot = t
            if done == slot or real.second < 5 or not angel_configured():
                continue
            if real.minute % 2:            # Angel rate-limit: V4 2 நிமிடத்துக்கு ஒருமுறை
                continue
            mo = market_open(t)
            if not mo and not (V4E["t"] is None or t.minute % 15 == 0):
                continue
            done = slot
            from krt.angel_api import Angel as _A4
            with _A4.shared().priority():          # v260: V4 (Silver Bullet / VWAP MR — profitable) gets a priority turn
                v4_run_once(t, mo)
        except Exception as e:
            V4E["err"] = str(e)
            traceback.print_exc()


V4_LK = threading.Lock()
MCXE = {"err": None, "beat": None}


def chart_once(t):
    global ANGEL
    from krt import chartroom as CR
    from krt.angel_api import Angel
    from krt.instruments import load as load_inst
    from krt.store import STORE as _ST
    ANGEL = ANGEL or Angel.shared()
    full = STATE.get("full") or {}
    extra = []
    for src, rows in (("👑 Money Machine", (full.get("money") or {}).get("picks") or []), ("🟠 Strong Break", [r for r in (full.get("strong") or {}).get("rows") or [] if r.get("strong")]),
                      ("🚀 Top Movers", (full.get("movers") or {}).get("rows") or [])):
        for r in rows:
            o, p = r.get("option") or {}, r.get("rp") or {}
            if o.get("strike") and p.get("entry"):
                extra.append({"id": None, "symbol": r["symbol"], "strike": o["strike"], "side": r["side"], "entry": p["entry"], "sl": p["sl"],
                              "targets": p["targets"], "ltp": o.get("ltp"), "status": "SETUP", "source": src, "time": t.strftime("%H:%M"),
                              "expiry": o.get("expiry"), "lot": o.get("lot"), "token": o.get("token"), "exch": o.get("exch"), "contract": o.get("contract")})
    indices = []
    try:
        from krt.predict import jackpot as _jp
        I_ = {x.get("index"): x for x in full.get("index") or []}
        for idx in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX"):
            opts = {}                                     # v267: index charts ALWAYS (before the first full scan too) — strikes added once the scan has them
            for sd, dn in (("CE", "UP"), ("PE", "DOWN")):
                try:
                    j = (_jp(I_, dn, 0, (idx,)) or [None])[0] if idx in I_ else None
                except Exception:
                    j = None
                if j:
                    opts[sd] = j
            indices.append({"id": None, "symbol": idx, "is_index": True, "status": "SETUP", "source": "📈 Index chart", "time": t.strftime("%H:%M"),
                            "side": "CE", "strike": None, "entry": None, "sl": None, "targets": [], "chain_opts": opts})
    except Exception:
        pass
    CR.run_once(ANGEL, load_inst(ROOT / "data" / "cache"), _ST, t, extra, indices)
    try:
        gold_zone_charts(CR, t)
    except Exception:
        traceback.print_exc()


GZC = {"c": {}, "seen": set(), "day": None}


def gold_zone_df(sym, t):
    """5-min candles for the gold-zone history: indices → the behaviour memory (months of 5-min) · stocks / MCX → the 5-min frame."""
    t0 = t.tz_localize(None) if getattr(t, "tzinfo", None) else t
    if sym in WT_IDX:
        d = _tri_d5(sym, t0)
        if d is not None and len(d) > 200:
            return d
    return _wt_frame(sym, t0, load_inst(ROOT / "data" / "cache"))


def gold_zone_card(sym, t, df=None, opt=True):
    """v197 🟡 gold zone + its history check for one symbol (cached per last candle) · option strike for the recommended side."""
    from krt import goldzone as GZ
    df = df if df is not None else gold_zone_df(sym, t)
    if df is None or len(df) < 100:
        return None
    key = (sym, str(df.index[-1]), len(df))
    hit = GZC["c"].get(sym)
    if hit and hit[0] == key:
        return hit[1]
    g = GZ.analyse(df, sym)
    if g:
        g["ago"] = 0
        try:
            g["ago"] = int(len(df) - 1 - df.index.get_loc(pd.Timestamp(g["at"]))) if g.get("at") else 0
        except Exception:
            pass
        for e in g.get("history") or []:
            e["ago"] = int(len(df) - 1 - e["i"])
        if opt and g["rec"].startswith(("STRONG", "BUY", "SELL")):
            try:
                op = pat_option_plan(sym, g["side"], g["entry"], g["sl"], g["t1"], level=g["entry"], status="BREAKOUT", near=True)
                if op.get("ok") and op.get("sel"):
                    s_ = op["sel"]
                    g["opt"] = {k: s_.get(k) for k in ("strike", "ltp", "lot", "token", "exch", "contract", "sl", "targets", "risk", "zone", "delta", "ok")}
                    g["opt"].update(expiry=op.get("expiry"), decision=op.get("decision"), why=op.get("why"))
            except Exception:
                pass
    GZC["c"][sym] = (key, g)
    if len(GZC["c"]) > 60:
        for k_ in list(GZC["c"])[:len(GZC["c"]) - 60]:
            GZC["c"].pop(k_, None)
    return g


def gold_zone_charts(CR, t):
    """every Chart Room chart gets its gold zone (+ history) · one alert per new STRONG BUY / STRONG SELL / JACKPOT."""
    from krt import spider as SP
    day = str(t.date())
    if GZC["day"] != day:
        GZC.update(day=day, seen=set())
    for ch in CR.STATE.get("charts") or []:
        sym = (ch.get("call") or {}).get("symbol")
        if not sym:
            continue
        try:
            g = gold_zone_card(sym, t)
        except Exception:
            g = None
        ch["gz"] = g
        if not g or not g["rec"].startswith(("STRONG", "BUY", "SELL")):
            continue
        k = f"{sym}|{g['at']}|{g['rec']}"
        if k in GZC["seen"]:
            continue
        GZC["seen"].add(k)
        o = g.get("opt") or {}
        st = g["stats"].get(g["side"]) or {}
        txt = (f"🟡 {'🎰 JACKPOT · ' if g['jackpot'] else ''}{g['rec']} — {sym} gold zone ₹{g['zone'][0]:,.2f}–₹{g['zone'][1]:,.2f} cross ({g['at'][11:16]}) · "
               f"entry ₹{g['entry']:,.2f} · SL ₹{g['sl']:,.2f} · T1 ₹{g['t1']:,.2f} · T2 ₹{g['t2']:,.2f} · T3 ₹{g['t3']:,.2f} · "
               f"history {st.get('n') or 0} signals, T1 {st.get('t1') if st.get('t1') is not None else '–'}%"
               + (f" → BUY {sym} {o['strike']:g} {g['side']} @ ₹{o['ltp']} · SL ₹{o['sl']} · lot {o['lot']}" if o.get("ltp") else f" · {g['side']}"))
        SPD.setdefault("ext", []).append(SP._msg("gz", txt, "critical", f"gz|{day}|{k}"))


STRIP = {"t": 0, "rows": []}


def stock_strip():
    """v197 scrolling strip: every F&O stock — last daily close and % change (full-scan bars), biggest movers first."""
    if time.time() - STRIP["t"] < 60:
        return STRIP["rows"]
    rows = []
    try:
        from krt import fullscan as _FS
        for s_, b in list((_FS.C.get("bars") or {}).items()):
            c = b.get("c") or []
            if len(c) >= 2 and c[-2]:
                rows.append({"s": s_, "px": round(float(c[-1]), 2), "pct": round((float(c[-1]) / float(c[-2]) - 1) * 100, 2)})
    except Exception:
        pass
    rows.sort(key=lambda r: -abs(r["pct"]))
    STRIP.update(t=time.time(), rows=rows[:220])
    return STRIP["rows"]


def chart_loop():
    """📈 Chart Room: 5 நிமிடத்துக்கு ஒருமுறை (completed 5-min candle + 1 min) — NSE நேரம் + MCX நேரம்."""
    done = None
    while True:
        time.sleep(10)
        try:
            from krt import commodity as CM
            real = pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None)
            t = real.floor("1min")
            first = done is None and real.second >= 15          # v267: first chart build right after a restart (no 5-min wait → no empty Chart Room)
            if not angel_configured() or (t.minute % 5 != 1 and not first) or done == t or real.second < 15:
                continue
            nse = t.weekday() < 5 and "09:16" <= t.strftime("%H:%M") <= "15:31"
            if not (nse or CM.mcx_open(t)):
                continue
            done = t
            from krt.angel_api import Angel as _A5
            with _A5.shared().priority():              # v266: Chart Room (Fibonacci / 15 methods) was stuck on "chart queue" behind other scans
                chart_once(t)
            try:                                     # 📈 breakout / invalid → phone push + Telegram (browser மூடியிருந்தாலும்)
                from krt import ailab as AL
                from krt.chartroom import STATE as CRS
                from krt.notify import both
                AL.chart_alerts(CRS, t, both)
            except Exception:
                traceback.print_exc()
            try:                                     # 🔥 Sweep + CHOCH + Volume + Candle + AI
                if market_open(t):
                    from krt import combo as CB
                    from krt.ai import STATE as _AST2
                    from krt.instruments import load as _li
                    CB.run(get_angel(), _li(ROOT / "data" / "cache"), t, (_AST2.get("risk") or {}).get("dir"))
            except Exception:
                traceback.print_exc()
        except Exception as e:
            __import__("krt.chartroom", fromlist=["STATE"]).STATE["err"] = str(e)[:200]
            traceback.print_exc()


def mcx_loop():
    """🛢 Commodity (MCX): 9:00–23:55 (Mon–Fri) 3 நிமிடத்துக்கு ஒருமுறை — NSE close ஆனாலும் ஓடும்."""
    global ANGEL
    done = None
    while True:
        time.sleep(10)
        try:
            from krt import commodity as CM
            real = pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None)
            MCXE["beat"] = real.strftime("%H:%M:%S")
            t = real.floor("1min")
            if not angel_configured() or not CM.mcx_open(t) or done == t.floor("3min") or real.second < 8:
                continue
            done = t.floor("3min")
            from krt.angel_api import Angel
            from krt.instruments import load as load_inst
            ANGEL = ANGEL or Angel.shared()
            with ANGEL.priority():                       # v266: MCX charts showed "NO DATA" — candles starved by other scans
                CM.run_once(ANGEL, load_inst(ROOT / "data" / "cache"), t)
            try:
                from krt import mannan as MN
                MN.run_commodity(ANGEL, load_inst(ROOT / "data" / "cache"), t)     # 👑 Mannan Commodity (அதே frames)
                MN.track_setups(ANGEL, t)
            except Exception as e:
                __import__("krt.mannan", fromlist=["STATE"]).STATE["CMD"]["err"] = str(e)[:200]
                traceback.print_exc()
            try:
                from krt.ai import pink_tick
                pink_tick(t)                     # 🩷 commodity calls-க்கும் pink alert (NSE close ஆன பிறகும்)
            except Exception:
                traceback.print_exc()
            MCXE["err"] = None
        except Exception as e:
            MCXE["err"] = str(e)[:200]
            traceback.print_exc()


def v4_run_once(t=None, mo=None):
    global ANGEL
    if not V4_LK.acquire(blocking=False):
        return False            # முந்தைய scan இன்னும் ஓடுது
    V4E["since"] = pd.Timestamp.now(tz="Asia/Kolkata").strftime("%H:%M:%S")
    try:
        from krt import v4
        t = t or now_ist()
        mo = market_open(t) if mo is None else mo
        v4.STATE["prog"] = "Angel login…"
        from krt.angel_api import Angel
        from krt.instruments import load as load_inst
        ANGEL = ANGEL or Angel.shared()
        v4.STATE["prog"] = "Instrument master…"
        inst = load_inst(ROOT / "data" / "cache")
        sig = v4.scan(ANGEL, inst, STATE.get("full"), t, live=mo)
        if mo and sig:
            v4.to_calls(sig, t)
        V4E.update(err=None, t=str(t))
        return True
    except Exception as e:
        V4E["err"] = str(e)
        from krt import v4
        v4.STATE["prog"] = ""
        traceback.print_exc()
        return False
    finally:
        V4_LK.release()


def v4_backtest(days):
    global ANGEL
    from krt import v4
    try:
        v4.STATE.update(bt_running=True, bt_prog="")
        from krt.angel_api import Angel
        from krt.instruments import load as load_inst
        ANGEL = ANGEL or Angel.shared()
        inst = load_inst(ROOT / "data" / "cache")
        v4.STATE["bt"] = v4.backtest(ANGEL, inst, days=days, progress=lambda m: v4.STATE.update(bt_prog=m))
    except Exception as e:
        traceback.print_exc()
        v4.STATE["bt"] = {"error": str(e)}
    finally:
        v4.STATE["bt_running"] = False


def advance_after_sweep(ag, inst, send):
    """v262: back to v258 behaviour (no skip when quotes / OI are older) — only a note for the Strategy monitor."""
    from krt import advance as ADV, bigvol as BV, ailab as AL, fullscan as FS
    from krt.calls import market_ok
    t = now_ist()
    if not market_open(t) or not "09:20" <= t.strftime("%H:%M") <= "14:30":
        return
    f = STATE.get("full") or {}
    if not FF.recent(FS.C.get("live_q_t"),t,180):
        SG259.note("advance",t,"⚠ stock quotes older than 3 min (call still allowed)")
    quotes = FS.C.get("live_q") or {}
    oi = AL.oi_flow(f.get("oi_buildup"),quotes)
    SG259.scan("advance",t,f"{len(oi)} OI rows · need matching 3× spike")
    ADV.run(ag,inst,t,oi,BV.get,quotes,market_ok,send)


def bigvol_loop():
    """🐋 v115: every minute — whole F&O market 15-min big-player volume sweep (only after a new candle closes) + all MCX commodities."""
    from krt import commodity as CM
    while True:
        n_ = pd.Timestamp.now(tz="Asia/Kolkata")         # v119: wake 15 s after every 5-min candle closes → whole market at once
        nxt = n_.floor("5min") + pd.Timedelta(minutes=5, seconds=15)
        time.sleep(max(5.0, (nxt - n_).total_seconds()))
        try:
            t = now_ist()
            nse, mcx = market_open(t), CM.mcx_open(t)
            if not angel_configured() or not (nse or mcx):
                continue
            if mem_core():
                if nse:
                    SG259.scan("advance",t,"Sweep delayed · server memory")
                loop_mark("bigvol", False, f"memory {MEM.get('rss')} MB")
                continue
            from krt import bigvol as BV, ailab as AL, fullscan as FSm
            from krt.angel_api import Angel
            from krt.instruments import load as load_inst
            from krt.calls import STORE as _S, OPEN as _OP
            from krt.notify import both as _b
            day = str(t.date())
            oi = AL.oi_flow((STATE.get("full") or {}).get("oi_buildup"), FSm.C.get("live_q"))
            names259 = [r["symbol"] for r in oi if r.get("kind") in ("Long Built Up","Short Built Up")]
            # Keep the five strongest. Rotate the remaining five for coverage.
            rest = names259[5:]
            turn = ((t.hour*60+t.minute)//5*5)%max(1,len(rest))
            pri = names259[:5] + (rest[turn:]+rest[:turn])[:5]
            pri += [c["symbol"] for c in (_S.load().get("calls") or {}).values() if c.get("date") == day and c.get("status") in _OP
                    and c.get("exch") != "MCX" and c["symbol"] not in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY")][:8]
            global ANGEL
            ANGEL = ANGEL or Angel.shared()
            inst_ = load_inst(ROOT / "data" / "cache")
            t0 = t.tz_localize(None) if getattr(t, "tzinfo", None) else t
            BV.sweep(ANGEL, inst_, t0, list(dict.fromkeys(pri)), _b, mcx_only=not nse)
            loop_mark("bigvol")
            try:
                jv_combo_push(_b)                         # 🟡 v119: big players + an open call on the same side → yellow BUY alert
            except Exception:
                traceback.print_exc()
            if nse:
                def _adv_pri():
                    with ANGEL.priority():                    # v260: profitable Big Player Advance — priority turn
                        advance_after_sweep(ANGEL,inst_,_b)
                _step("advance",_adv_pri)
        except Exception:
            traceback.print_exc()
            time.sleep(120)


SMCC = {}          # symbol → (ts, frame) on-demand cache


def _smc_frame(ag, inst, sym, t0):
    """5-min candles (5 days) → CLOSED candles only."""
    from krt.instruments import INDEX_SPOT
    if sym in INDEX_SPOT:
        ex, tok = INDEX_SPOT[sym]
    else:
        ex, tok = "NSE", (inst.get("eq") or {}).get(sym)
    if not tok:
        return None
    cached = FF.frame(sym,t0)
    if cached is not None and len(cached)>=250:
        return cached
    df = ag.candles(ex, tok, "FIVE_MINUTE", t0 - pd.Timedelta(days=6), t0)
    if df is None or df.empty:
        return None
    lc = t0.floor("5min") - pd.Timedelta(minutes=5)
    closed = df[df.index <= lc].tail(300)
    FF.remember(sym,closed,t0)
    return closed


def _smc_add_calls(rows_):
    """Fresh TAKE setups on stocks → paper calls (kind SMC) through the normal option picker + quality gate."""
    from krt import smc as SMC, fullscan as FS, calls as CL
    from krt.instruments import load as load_inst
    t = now_ist().tz_localize(None)
    rows = []
    for s_ in rows_:
        rows.append({"symbol": s_["symbol"], "side": s_["side"], "price": s_["entry"], "sl": s_["sl"], "targets": s_.get("targets") or [],
                     "score": s_["score"], "stars": 5 if s_["score"] >= 85 else 4, "vol_ratio": None,
                     "reasons": [f"📐 {s_['kind']}: {s_.get('why') or ''}"[:120], f"score {s_['score']}/100 · R:R {s_.get('rr')}"]})
    inst = load_inst(ROOT / "data" / "cache")
    FS.pick_options(get_angel(), inst, rows)
    good = []
    for r in rows:
        o = r.get("option") or {}
        if "none" in o:
            continue
        FS.attach_plan(r, o, t, SMC.SRC)
        if (o.get("plan") or {}).get("entry"):
            good.append(r)
    return CL.add_simple(SMC.KIND, SMC.SRC, good, t)


def smc_loop():
    """📐 v122: SMC/ICT engine — 20 s after every 5-min candle closes, on indices + the stocks that matter right now."""
    global ANGEL
    while True:
        n_ = pd.Timestamp.now(tz="Asia/Kolkata")
        time.sleep(max(5.0, (n_.floor("5min") + pd.Timedelta(minutes=5, seconds=20) - n_).total_seconds()))
        try:
            t = now_ist()
            if not angel_configured() or not market_open(t) or mem_high():
                continue
            smc_run(t)
        except Exception:
            traceback.print_exc()
            time.sleep(60)


def smc_run(t):
    global ANGEL
    from krt import smc as SMC, fullscan as FSm, bigvol as BV, ailab as AL
    from krt.money import SECTOR
    from krt.angel_api import Angel
    from krt.instruments import load as load_inst
    from krt.calls import STORE as _S, CALLS_LOCK as _CL
    ANGEL = ANGEL or Angel.shared()
    inst = load_inst(ROOT / "data" / "cache")
    t0 = t.tz_localize(None) if getattr(t, "tzinfo", None) else t
    syms = ["NIFTY", "BANKNIFTY"]
    syms += [r["symbol"] for r in (jarvis_state() or {}).get("top") or [] if r.get("exch") != "MCX"]
    M = (cc_state() or {}).get("movers") or {}
    for k in ("breakouts", "breakdowns", "gainers", "losers", "volume"):
        syms += [r["symbol"] for r in (M.get(k) or [])[:4]]
    syms += [r["symbol"] for r in sorted(BV.FEED.values(), key=lambda r: -(r.get("mult") or 0)) if r.get("date") == str(t0.date()) and r.get("exch") != "MCX"][:4]
    syms = [x for x in dict.fromkeys(syms) if x][:SMC_N]
    frames = {}
    for sym in syms:
        try:
            df = _smc_frame(ANGEL, inst, sym, t0)
            if df is not None and len(df) >= 25:
                frames[sym] = df
                SMCC[sym] = (time.time(), df)
        except Exception:
            pass
        time.sleep(0.35)
    full, money, nifty, lq, lv, age, rg, _ = _v3_inputs()
    oi = {r["symbol"]: r.get("kind") for r in AL.oi_flow(full.get("oi_buildup"), lq)}
    ctx = {"levels": lv, "live_q": lq, "oi": oi, "sectors": {x["sector"]: x["pct"] for x in money.get("sectors") or []}, "sector_of": SECTOR,
           "results": (events_state() or {}).get("results") or [], "market_open": market_open(t), "stale": bool(age is not None and age > 300),
           "regime": rg.get("label")}
    SMC.run(frames, t0, ctx, ANGEL, inst, _S, _CL, _smc_add_calls)
    try:
        _S.save()
    except Exception:
        pass


SMC_N = 18


def smc_state():
    try:
        from krt import smc as SMC
        from krt.calls import STORE as _S
        st = {k: SMC.STATE.get(k) for k in ("time", "rows", "setups", "rejected", "overview", "err", "scanned")}
        st["perf"] = SMC.performance(_S)
        st["patterns"], st["not_built"] = SMC.PATTERNS, SMC.NOT_BUILT
        return st
    except Exception as e:
        return {"err": str(e)[:100]}


def smc_chart(sym):
    """Chart payload for one symbol: from the last scan, else computed on demand (60 s cache)."""
    from krt import smc as SMC
    ch = (SMC.STATE.get("charts") or {}).get(sym)
    if ch:
        return {"ok": True, "chart": ch, "setups": [s for s in SMC.STATE.get("setups") or [] if s["symbol"] == sym], "src": "scan " + str(SMC.STATE.get("time"))}
    hit = SMCC.get(sym)
    if not hit or time.time() - hit[0] > 60:
        from krt.instruments import load as load_inst
        t0 = now_ist().tz_localize(None)
        df = _smc_frame(get_angel(), load_inst(ROOT / "data" / "cache"), sym, t0)
        if df is None or len(df) < 25:
            return {"ok": False, "msg": f"No 5-min candles for {sym} from Angel."}
        SMCC[sym] = hit = (time.time(), df)
        if len(SMCC) > 25:
            for k in sorted(SMCC, key=lambda k: SMCC[k][0])[:10]:
                SMCC.pop(k, None)
    from krt import fullscan as FSm
    an = SMC.analyse(hit[1], (FSm.C.get("levels") or {}).get(sym), sym)
    sts = SMC.setups(an, sym)
    slim = [{k: v for k, v in s.items() if k not in ("events", "sweep", "mss", "bos")} for s in sts]
    return {"ok": True, "chart": SMC.chart_payload(an, sts), "setups": slim, "mtf": SMC.mtf(hit[1]), "src": "on demand · closed 5-min candles"}


def early_loop():
    """⚡ v120: every minute (5 s after the minute) — live-quote volume per F&O stock → EARLY big BUY / SELL before the 5-min candle closes."""
    global ANGEL
    while True:
        n_ = pd.Timestamp.now(tz="Asia/Kolkata")
        time.sleep(max(3.0, (n_.floor("1min") + pd.Timedelta(minutes=1, seconds=5) - n_).total_seconds()))
        try:
            t = now_ist()
            hm = t.strftime("%H:%M")
            if not angel_configured() or not market_open(t) or not ("09:17" <= hm <= "15:25"):
                continue
            if mem_core():
                loop_mark("early", False, f"memory {MEM.get('rss')} MB")
                continue
            from krt import bigvol as BV
            from krt.angel_api import Angel
            from krt.instruments import load as load_inst
            from krt.notify import both as _b
            ANGEL = ANGEL or Angel.shared()
            t0 = t.tz_localize(None) if getattr(t, "tzinfo", None) else t
            try:
                from krt import crash as _CRm
                _n10 = _CRm._chg("NIFTY", t, 10)
            except Exception:
                _n10 = None
            hit_ = BV.early(ANGEL, load_inst(ROOT / "data" / "cache"), t0, _b, nifty10=_n10)
            loop_mark("early", BV.ES.get("err") is None, BV.ES.get("err"))
            if hit_:
                jv_combo_push(_b)                         # an early spike on an open call's side → 🟡 yellow BUY at once
        except Exception:
            traceback.print_exc()
            time.sleep(60)


def paper_fast_loop():
    """⚡ v110: every 5 sec — LTP / SL / targets / P&L for OPEN calls + paper trades (one quote call)."""
    global ANGEL
    while True:
        time.sleep(5)
        try:
            t = now_ist()
            from krt import commodity as CM
            if not angel_configured() or not (market_open(t) or CM.mcx_open(t)):
                continue
            from krt.angel_api import Angel
            from krt.calls import fast_track
            ANGEL = ANGEL or Angel.shared()
            if not ANGEL.paused("quote"):
                with ANGEL.priority():
                    fast_track(ANGEL, pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None).floor("s"))
        except Exception:
            traceback.print_exc()
            time.sleep(10)


def ticker():
    """Market நேரத்தில் 30 sec-க்கு ஒருமுறை live price / option LTP / T1-SL update (deep scan நடந்தாலும்)."""
    global ANGEL
    while True:
        time.sleep(30)
        try:
            if not (market_open(now_ist()) and angel_configured()):
                continue
            from krt.angel_api import Angel
            from krt.fullscan import fast_tick
            ANGEL = ANGEL or Angel.shared()
            # fast_tick mutates its argument. Never reassign an old reference
            # over a newer scan that finished while this tick waited on Angel.
            if STATE.get("full"):
                fast_tick(ANGEL, STATE["full"])
            else:
                from krt.fullscan import prime_movers
                prime_movers(ANGEL)
        except Exception:
            traceback.print_exc()


NEWS = {"items": [], "err": None, "t": None}
GU = {"data": None, "err": None}


def gu_log(snap, t):
    """v128: every GU run → a small permanent log (survives restarts): contracts checked, how close the best one came, what failed."""
    try:
        from krt.calls import STORE as _S, CALLS_LOCK as _CL
        cons = snap.get("contracts") or []
        best, bn = None, -1
        for c in cons:
            cl_ = (c.get("eval") or {}).get("classic") or {}
            ck = cl_.get("checks") or {}
            n_ = sum(1 for v in ck.values() if v)
            if ck and n_ > bn:
                best, bn = (c, cl_, ck), n_
        row = {"time": t.strftime("%H:%M"), "contracts": len(cons), "ok": sum(1 for c in cons if ((c.get("eval") or {}).get("classic") or {}).get("ok")),
               "lite": sum(1 for c in cons if ((c.get("eval") or {}).get("classic") or {}).get("lite")),
               "zones": len(snap.get("zones") or []), "dte": sorted({c.get("dte") for c in cons if c.get("dte") is not None})[:3]}
        if best:
            c, cl_, ck = best
            row["best"] = f"{c['symbol']} {c.get('strike'):g} {c.get('side')} (exp {c.get('expiry')}, {c.get('dte')}d) · {bn}/{len(ck)} checks · OI −{cl_.get('drop')}%"
            row["failed"] = [k for k, v in ck.items() if not v][:5]
        with _CL:
            d = _S.load()
            L = d.setdefault("gu_runs", {})
            L.setdefault(str(t.date()), []).append(row)
            del L[str(t.date())][:-80]
            for k in sorted(L)[:-5]:
                L.pop(k, None)
            _S.dirty = True
    except Exception:
        traceback.print_exc()


def gu_runs_state():
    from krt.calls import STORE as _S
    L = _S.load().get("gu_runs") or {}
    day = sorted(L)[-1] if L else None
    return {"day": day, "rows": list(reversed((L.get(day) or [])[-40:])) if day else []}


def gu_loop():
    """GAMMA-UNWIND: market நேரத்தில் 5 நிமிடத்துக்கு ஒருமுறை (candle முடிந்த 2 நிமிடம் கழித்து)."""
    global ANGEL
    done = None
    while True:
        time.sleep(20)
        try:
            t = now_ist()
            slot = t.floor("5min")
            if not (market_open(t) and angel_configured()) or t.minute % 5 < 1 or done == slot:
                continue
            if t.hour * 60 + t.minute < 9 * 60 + 20:
                continue
            from krt.angel_api import Angel
            from krt.fullscan import C
            from krt.instruments import load as load_inst, contracts
            from krt import gamma_unwind as G
            from krt.calls import update_calls
            if not C.get("bars"):
                SG259.scan("gu",t,"Daily bars pending")
                GU["err"] = "Daily data இன்னும் load ஆகவில்லை (deep scan முடிய காத்திருக்கிறது)"
                continue
            ANGEL = ANGEL or Angel.shared()
            if ANGEL.paused("candle") or ANGEL.paused("quote"):
                GU["err"] = "Angel cooldown · waiting to retry"
                SG259.scan("gu",t,GU["err"])
                continue
            inst = load_inst(ROOT / "data" / "cache")
            ltp_of = {}
            need_sel = G.needs_selection(t, len(C["bars"]))
            if need_sel:
                names = [n for n in inst["fno"] if n in inst["eq"] and n in C["bars"]]
                ts, book = C.get("rising_spot") or (C.get("live_q_t"), C.get("live_q"))
                if FF.recent(ts, FF.clock(), 90):
                    ltp_of = {n: FF.price(q.get("ltp")) for n,q in (book or {}).items()}
                missing = [n for n in names if not ltp_of.get(n)]
                if missing:
                    qs = ANGEL.quotes({"NSE": [inst["eq"][n] for n in missing]})
                    ltp_of.update({n: FF.price((qs.get(str(inst["eq"][n])) or {}).get("ltp")) for n in missing})
                if not any(ltp_of.values()):
                    GU["err"] = "Stock quotes pending"
                    SG259.scan("gu",t,GU["err"])
                    continue
            regime = {"trend": (STATE.get("full") or {}).get("trend")}
            from krt.store import STORE
            sl_today = sum(1 for c_ in STORE.load()["calls"].values()
                           if c_["kind"].startswith("GU-") and c_["date"] == str(t.date()) and c_["status"] == "SL HIT")
            # A failed broker call can retry in this candle slot.
            before = {s_["id"] for s_ in G.ST.get("signals", {}).values()} if G.ST["day"] == str(t.date()) else set()
            with ANGEL.priority():                        # v260: profitable GU gets its own turn in the Angel candle queue
                snap = G.run(ANGEL, inst, C, ltp_of, t, regime, sl_today)
            if snap.get("n_contracts") and not (snap.get("health") or {}).get("checked") and (snap.get("health") or {}).get("stale"):
                GU.update(data=snap,err="Gamma · fresh quotes pending")
                if t.minute % 5 <= 2 and GU.get("retry_slot")!=slot:
                    GU["retry_slot"]=slot
                    continue
            done = slot
            entries = [s_ for s_ in snap["signals"] if s_["tier"] == "PRO ENTRY" and s_["id"] not in before]
            update_calls(ANGEL, pd.Timestamp(t.date()), t, True, [], [], [], [], {"10": [], "5": []}, add=False, gu=entries)
            GU.update(data=snap, err=None)
            C["_gu_snap"] = snap
            gu_log(snap, t)
        except Exception as e:
            traceback.print_exc()
            GU["err"] = str(e)


def news_loop():
    """10 நிமிடத்துக்கு ஒருமுறை Google News RSS — market + setup stocks."""
    from krt.news import refresh
    while True:
        try:
            f = STATE.get("full") or {}
            syms = []
            for key in ("best", "patterns", "ce", "pe"):
                for r in f.get(key) or []:
                    if r["symbol"] not in syms:
                        syms.append(r["symbol"])
            try:
                from krt.instruments import _MEM
                fno = (_MEM.get("data") or {}).get("fno") or []
            except Exception:
                fno = []
            c = refresh(syms, fno)
            NEWS.update(items=c["items"], err=c["err"], t=str(now_ist()))
            try:                                     # 📰 News Radar — focus list + alerts + confirmed calls
                global ANGEL
                from krt import newsradar as NR
                from krt.telegram import send as _tg
                ag_ = None
                if angel_configured() and market_open(now_ist()):
                    from krt.angel_api import Angel
                    from krt.instruments import load as load_inst
                    ANGEL = ANGEL or Angel.shared()
                    ag_ = ANGEL
                from krt.notify import both as _both
                tn = now_ist()
                if True:                               # v262: no skip on older quotes (v258 behaviour)
                    NR.run(ag_,load_inst(ROOT / "data" / "cache") if ag_ else {},c["items"],tn,_both,STATE.get("full"))
                    if ag_:
                        focus = NR.STATE.get("focus") or []
                        SG259.scan("news",tn,"News scan error" if NR.STATE.get("err") else
                                   f"{len(focus)} focus · {sum(r.get('status')=='CONFIRMED' for r in focus)} confirmed")
                try:                                 # v180 📰 digest: every headline → stock · sector · plus / minus · commodity
                    from krt.money import SECTOR as _SEC
                    NEWS["digest"] = NR.digest(c["items"], fno, _SEC)
                except Exception:
                    traceback.print_exc()
            except Exception:
                traceback.print_exc()
        except Exception as e:
            NEWS["err"] = str(e)
        time.sleep(60)


def power_loop():
    """🎯 POWER OI: ஒவ்வொரு 5-min candle முடிந்த 3 நிமிடத்தில் (9:33, 9:38…)."""
    global ANGEL
    done = None
    while True:
        time.sleep(15)
        try:
            t = now_ist()
            slot = t.floor("5min")
            if not (market_open(t) and angel_configured() and STATE.get("full")) or t.minute % 5 != 3 or done == slot:
                continue
            if t.hour * 60 + t.minute < 9 * 60 + 33:
                continue
            done = slot
            from krt.angel_api import Angel
            from krt.fullscan import run_power
            ANGEL = ANGEL or Angel.shared()
            STATE["full"] = run_power(ANGEL, STATE["full"])
        except Exception:
            traceback.print_exc()


APP_VERSION = "v273"
from krt import fastfeed as FF
from krt import pulse as PULSE
EVC = {"t": 0, "d": None}


def events_loop():
    """📅 Results diary + 🌅 Pre-open + strike — weekdays 9:05–15:30, 60 sec-க்கு ஒருமுறை."""
    last_cal = 0
    while True:
        time.sleep(60)
        try:
            t = now_ist()
            hm = t.strftime("%H:%M")
            from krt import events as EV
            from krt import fullscan as FS
            from krt import ailab as AL
            from krt.calls import STORE as _S
            from krt.instruments import load as load_inst
            if time.time() - last_cal > 1800:            # v109: every 30 min, every day (weekends too) — upcoming results ready for Monday
                last_cal = time.time()
                try:
                    inst0 = load_inst(ROOT / "data" / "cache")
                except Exception:
                    inst0 = {}
                _step("results_cal", lambda: EV.refresh_calendar(_S, EV.fno_names(FS.C.get("bars"), inst0), NEWS.get("items") or [], t.date()))
                _step("results_diary", lambda: EV.diary(_S, None, {}, t, STATE.get("full") or {}, live=False))
                EVC["t"] = 0
            if t.weekday() >= 5 or not ("09:05" <= hm <= "15:30") or not angel_configured():
                continue
            ag, inst = get_angel(), load_inst(ROOT / "data" / "cache")
            EV.diary(_S, ag, inst, t, STATE.get("full") or {}, live=market_open(t))
            P = EV.preopen(t, STATE.get("full") or {}, NEWS.get("items") or [])
            K = EV.STATE.setdefault("strikes", {})
            want = [(r["symbol"], r["side"], r.get("iep")) for r in (P.get("rows") or [])[:6] if P.get("date") == str(t.date())]
            want += [(r["symbol"], r["setup"]["side"], r.get("spot")) for r in EV.STATE.get("results") or [] if (r.get("setup") or {}).get("side")]
            n = 0
            for sym, side, spot in want:
                k = f"{t.date()}|{sym}|{side}"
                if k in K or not spot or n >= 3 or not market_open(t):
                    continue
                n += 1
                ce = side == "CE"
                try:
                    b = AL.best_strike(ag, inst, sym, side, float(spot), t, spot * (0.99 if ce else 1.01), spot * (1.02 if ce else 0.98), min_days=3)
                    K[k] = {x: (b.get("best") or {}).get(x) for x in ("strike", "expiry", "lot", "token", "exch", "contract", "ltp", "prem_sl", "prem_target", "rr", "delta", "score", "moneyness")}
                    K[k]["explain"] = b.get("explain")
                except Exception:
                    K[k] = None
        except Exception:
            traceback.print_exc()


def events_state():
    if time.time() - EVC["t"] > 30:
        try:
            from krt import events as EV
            from krt import daypicks as DP
            from krt.calls import STORE as _S
            t = now_ist()
            if not EV.STATE.get("results"):
                EV.diary(_S, None, {}, t, STATE.get("full") or {}, live=False)
            EVC.update(t=time.time(), d={"results": EV.STATE.get("results") or [], "preopen": EV.STATE.get("preopen"), "nse_err": EV.STATE.get("nse_err"),
                                          "sources": EV.STATE.get("src") or {},
                                          "strikes": EV.STATE.get("strikes") or {}, "day": DP.report(_S.load(), str(t.date()))})
        except Exception as e:
            EVC.update(t=time.time(), d={"err": str(e)[:200]})
    return EVC["d"]
LAB = {"t": 0, "d": None}


def store_state():
    from krt.calls import STORE as _S
    return {"remote": _S.remote, "error": _S.error, "load_failed": bool(getattr(_S, "load_failed", False)),
            "calls": len((_S.data or {}).get("calls") or {}), "dirty": _S.dirty}


def bp_inputs(D, t):
    from krt import fullscan as FSm, footprint as FPM
    from krt.ailab import STATE as LAB, decide
    from krt.ai import STATE as _AST
    from krt.chartroom import STATE as CRS
    from krt.calls import proven_sources
    mdir = (_AST.get("risk") or {}).get("dir")
    auto = ((LAB.get("auto") or {}).get("rows")) or {}
    lab = {cid: {"verdict": decide(D["calls"].get(cid), v, mdir)} for cid, v in auto.items()}
    guides = {}
    for g in (FPM.report() or {}).get("guide") or []:
        guides.setdefault(g["symbol"], g)
    return (CRS.get("calls_table") or []), lab, (FSm.C.get("levels") or {}), (FSm.C.get("live_q") or {}), guides, proven_sources(D)


def bp_run(t):
    from krt import bestpicks as BP
    from krt.calls import STORE as _S, CALLS_LOCK
    from krt.notify import both as _b
    rows = (sniper_state() or {}).get("rows") or []
    with CALLS_LOCK:
        D = _S.load()
        ct, lab, lv, lq, gd, pv = bp_inputs(D, t)
        new = BP.run(D, t, rows, ct, lab, lv, lq, gd, pv, _b)
        if new:
            _S.dirty = True
    BPC["t"] = 0


def fable_pre():
    """⚠ CALLS_LOCK is NOT reentrant: sniper_state / lab_report / journal may take it — compute them BEFORE locking (deadlock otherwise)."""
    return {"srows": (sniper_state() or {}).get("rows") or [], "brain": (lab_report() or {}).get("brain") or {}, "jr": journal() or {}}


def fable_ctx(D, t, pre):
    """Everything Fable needs: market, real module stats, and per-call analysis (best picks · sniper · chart · footprint · lab · history).
    Called UNDER CALLS_LOCK — must not call anything that takes the lock (use `pre`)."""
    from krt import bestpicks as BP, crash as CRH
    from krt.ai import STATE as _AST
    from krt.chartroom import STATE as CRS
    risk = _AST.get("risk") or {}
    full = STATE.get("full") or {}
    nifty = next((x for x in full.get("index") or [] if x.get("index") == "NIFTY"), {})
    brain = pre["brain"]
    cr = CRH.report()
    jr = pre["jr"]
    mods = {m["module"]: {k: m.get(k) for k in ("n", "win_rate", "exp", "net", "mdd")} for m in (jr.get("mods") or [])}
    ct, lab, lv, lq, gd, pv = bp_inputs(D, t)
    ctm = {r["id"]: r for r in ct}
    live = {r["id"]: r for r in (BP.STATE.get("rows") or [])}
    sq = {r["id"]: r for r in pre["srows"]}
    charts = {(x.get("call") or {}).get("symbol"): x.get("analysis") or {} for x in CRS.get("charts") or []}
    calls = list(D["calls"].values())
    extra = {}
    for c in calls:
        if c.get("date") != str(t.date()) or c.get("status") not in BP.OPEN:
            continue
        a = charts.get(c["symbol"]) or {}
        g = gd.get(c["symbol"]) or {}
        b, q, r = live.get(c["id"]) or {}, sq.get(c["id"]) or {}, ctm.get(c["id"]) or {}
        extra[c["id"]] = {"score": b.get("score"), "best_pick_why": b.get("why"), "entry_state": b.get("state"), "level_breaks": b.get("breaks"),
                          "sniper": {"score": q.get("score"), "tier": q.get("tier"), "parts": q.get("parts"), "mtf_aligned": q.get("aligned")},
                          "chart": {"verdict": r.get("verdict"), "methods_score": r.get("mscore"), "for": r.get("pro"), "against": r.get("con"),
                                    "pattern": a.get("pattern"), "candles": [x.get("name") for x in (a.get("candles") or [])][:3],
                                    "trend": (a.get("structure") or {}).get("trend"), "regime": (a.get("regime") or {}).get("kind")},
                          "footprint": g.get("head") if g.get("side") else None, "ai_lab": (lab.get(c["id"]) or {}).get("verdict"),
                          "history": BP.strike_history(calls, c["symbol"], c.get("side"), c.get("strike")), "sl_widened": c.get("sl_widened")}
    market = {"nifty_pct": nifty.get("pct"), "direction": risk.get("dir"), "breadth_up_pct": risk.get("up"), "breadth_down_pct": risk.get("dn"),
              "regime": brain.get("kind"), "crash_radar": {"level": cr.get("level"), "side": cr.get("side"), "signals": cr.get("signals")}}
    return {"market": market, "module_stats": mods, "extra": extra}


FBC = {"t": 0, "d": None}


def fable_once(t, force=False):
    from krt import fable as FB
    from krt.calls import STORE as _S, CALLS_LOCK, add_pick
    from krt.notify import both as _b
    pre = fable_pre()                                       # outside the lock
    with CALLS_LOCK:
        D = _S.load()
        if D.get("fable_picks"):
            FB.track(D, t)
            _S.dirty = True
        if not FB.cfg()["key"]:
            return []
        ctx = fable_ctx(D, t, pre)
        cands, prompt = FB.prepare(D, t, ctx)
    if not FB.should_run(t, cands, force):
        return []
    try:
        out = FB.ask_model(prompt)                          # slow part — outside the lock
    except Exception as e:
        FB.STATE["err"] = str(e)[:200]
        return []
    with CALLS_LOCK:
        D = _S.load()
        new = FB.apply(D, t, out, cands)
        if new:
            _S.dirty = True
        calls = dict(D["calls"])
    FBC["t"] = 0
    for p in new:
        if (calls.get(p.get("id")) or {}).get("shadow"):
            continue
        try:
            _b(f"{'🪙 FABLE GOLD' if p['grade'] == 'GOLD' else '🧠 FABLE PICK'} · {p['symbol']} {p['strike']:g} {p['side']}\n"
               f"Buy ₹{p['entry_zone'][0]}–{p['entry_zone'][1]} · SL ₹{p['sl']} · T1 ₹{p['t1']} · T2 ₹{p['t2']} · T3 ₹{p['t3']}\n"
               f"Confidence {p['confidence']}/100 · " + " · ".join(p.get("why") or [])[:150], f"fable|{p['id']}", True)
        except Exception:
            pass
        if FB.cfg()["auto_paper"]:                          # Fable trades it itself — on PAPER only
            c = calls.get(p["id"]) or {}
            try:
                add_pick({**{k: c.get(k) for k in ("symbol", "side", "strike", "expiry", "contract", "token", "exch", "lot")}, "sl": p["sl"],
                          "from_src": "🧠 Fable", "src_modules": ["🧠 Fable"]}, c.get("ltp"), t, 1)
            except Exception:
                pass
    return new


def fable_loop():
    while True:
        time.sleep(60)
        try:
            t = now_ist()
            if market_open(t) or str(t.time()) < "23:00":
                fable_once(t)
        except Exception:
            traceback.print_exc()


def fable_state():
    if time.time() - FBC["t"] > 5:
        try:
            from krt import fable as FB
            from krt.calls import STORE as _S
            t = now_ist()
            FBC.update(t=time.time(), d=FB.report(_S.load(), str(t.date())))
        except Exception as e:
            FBC.update(t=time.time(), d={"err": str(e)[:200]})
    return FBC["d"]


def mood_run(t):
    from krt import mood as MD, footprint as FPM, newsradar as NR, brain as BR, bestpicks as BP
    from krt.ai import STATE as _AST
    from krt.calls import STORE as _S, CALLS_LOCK
    full = STATE.get("full") or {}
    with CALLS_LOCK:                                         # nothing inside takes CALLS_LOCK
        D = _S.load()
        MD.update(t, TICK.get("items") or {}, _AST.get("risk") or {}, full.get("index") or [], FPM.STATE.get("bars") or {},
                  NR.STATE.get("focus") or [], full.get("money") or {}, D.setdefault("mood_hist", {}))
        _S.dirty = True
        calls = D["calls"]
        guides = {}
        for g in (FPM.report() or {}).get("guide") or []:
            guides.setdefault(g["symbol"], g)
        allc = list(calls.values())
        MD.best_calls(BR.STATE.get("rows") or [], calls, guides, (full.get("money") or {}).get("rows") or [],
                      lambda s, sd, k: BP.strike_history(allc, s, sd, k))


def jarvis_ctx(D, t, srows, integ):
    """Called UNDER CALLS_LOCK — must not call lock-taking helpers (sniper_state is computed before, passed in)."""
    from krt import crash as CRH, events as EV
    from krt.ai import STATE as _AST
    from krt.ailab import STATE as LAB
    from krt.chartroom import STATE as CRS
    full = STATE.get("full") or {}
    ct, lab, lv, lq, gd, pv = bp_inputs(D, t)
    return {"calls": list(D["calls"].values()), "charts": {(x.get("call") or {}).get("symbol"): x.get("analysis") or {} for x in CRS.get("charts") or []},
            "sniper": {r["id"]: r for r in srows}, "guides": gd, "enter": {e["symbol"]: e for e in (LAB.get("enter") or {}).get("rows") or []},
            "money_oi": {r.get("symbol"): r.get("oi") for r in (full.get("money") or {}).get("rows") or []},
            "idx": {x.get("index"): x for x in full.get("index") or []}, "levels": lv, "live_q": lq, "mdir": (_AST.get("risk") or {}).get("dir"),
            "crash": CRH.report(), "integrity": integ, "results": EV.STATE.get("results") or [], "ticks": TICK.get("items") or {}}


def jbrain_run(t):
    """🧠 v116 JARVIS Brain — regime, strategy×regime learning, lessons, mistake journal, level maps (read-only, no lock)."""
    from krt import jarvis_brain as JB, fullscan as FSm
    from krt.calls import STORE as _S, MARKET, breadth_now, OPEN as _OP
    from krt.crash import STATE as _CRS
    from krt.chartroom import STATE as CRS
    D = _S.load()
    calls = list((D.get("calls") or {}).values())
    day = str(t.date())
    lab = lab_report() or {}
    bv = bigvol_state() or {}
    dh = dhas_state() or {}
    bp = bp_state() or {}
    syms = [c["symbol"] for c in calls if c.get("date") == day and c.get("status") in _OP and c.get("exch") != "MCX"
            and c["symbol"] not in JB.IDX and not c.get("shadow")]
    syms += [r["symbol"] for r in (lab.get("big") or [])[:5] if r.get("symbol")]
    syms += [r["symbol"] for r in (bv.get("rows") or [])[:6] if r.get("exch") != "MCX"]
    full = STATE.get("full") or {}
    JB.run(calls, t.tz_localize(None) if getattr(t, "tzinfo", None) else t, {
        "nifty_pct": MARKET.get("nifty_pct"), "breadth": breadth_now(), "trend": full.get("trend"), "crash": dict(_CRS) if isinstance(_CRS, dict) else {},
        "levels": FSm.C.get("levels") or {}, "live_q": FSm.C.get("live_q") or {}, "orb": FSm.C.get("orb") or {}, "bars": FSm.C.get("bars") or {},
        "charts": {(x.get("call") or {}).get("symbol"): x.get("analysis") or {} for x in CRS.get("charts") or []},
        "level_syms": list(dict.fromkeys(syms))[:10], "bigvol": bv, "radar": lab.get("big") or [], "dhas_top": dh.get("top") or [],
        "best": bp.get("today") or []})


def jarvis_run(t):
    from krt import jarvis as JV
    from krt.calls import STORE as _S, CALLS_LOCK
    from krt.notify import both as _b
    sn = sniper_state() or {}                                # takes CALLS_LOCK — outside
    brain = ((lab_report() or {}).get("brain") or {}).get("kind")
    with CALLS_LOCK:
        D = _S.load()
        JV.scan(jarvis_ctx(D, t, sn.get("rows") or [], sn.get("integrity") or {}), t)
        D["_regime"] = brain or ""
        new = JV.publish(D, t, _b)
        ev = JV.track(D, t, _b)
        if new or ev or (D.get("jarvis") or {}).get("calls"):
            _S.dirty = True
    JVC["t"] = 0


JVC = {"t": 0, "d": None}


V3C = {"cc": (0, None), "guide": (0, None), "sn": (0, None)}


def _v3_inputs():
    from krt import fullscan as FSm, ailab as AL, guide as GD
    from krt.calls import breadth_now
    full = STATE.get("full") or {}
    money = full.get("money") or {}
    nifty = next((x for x in full.get("index") or [] if x.get("index") == "NIFTY"), None) or {}
    ch = money.get("chain") or {}
    nifty = {"pct": nifty.get("pct"), "spot": nifty.get("spot") or ch.get("spot"), "support": nifty.get("support") or ch.get("support"),
             "resistance": nifty.get("resistance") or ch.get("resistance"), "pcr": nifty.get("pcr") or ch.get("pcr")}
    lq = FSm.C.get("live_q") or {}
    lt = FSm.C.get("live_q_t")
    try:
        age = (now_ist().tz_localize(None) - pd.Timestamp(lt)).total_seconds() if lt is not None else None
    except Exception:
        age = None
    b = breadth_now()
    try:
        from krt.crash import report as _cr
        crash = _cr()
    except Exception:
        crash = {}
    mo = market_open(now_ist())
    rg = GD.regime(nifty if nifty.get("pct") is not None else None, {"up": b[0], "down": b[1]} if b else None, money.get("sectors"), money.get("oi"),
                   crash, stale=bool(mo and age is not None and age > 300), now=now_ist().tz_localize(None))
    return full, money, nifty, lq, FSm.C.get("levels") or {}, age, rg, AL


CCST = {}
OQC = {}            # v126 option quote cache: token → (ts, quote)
MOVSEEN = {}        # (day, tab, symbol) → first time it showed in that Top Movers tab


def opt_quotes(items, ttl=20, force=False):
    """items: [(exch, token)] → {token: {"ltp", "bid", "ask", "oi", "vol"}} — one batched Angel quote call, cached 20 s."""
    now_ = time.time()
    need = {}
    for ex, tk in items:
        if not tk:
            continue
        hit = OQC.get(str(tk))
        if hit and hit[1].get("exch")!=(ex or "NFO"):
            hit = None
        if not hit or now_ - hit[0] > ttl:
            need.setdefault(ex or "NFO", []).append(str(tk))
    if need and not force and not market_open(now_ist()):
        from krt import commodity as CM
        need = {"MCX":need["MCX"]} if need.get("MCX") and CM.mcx_open(now_ist()) else {}
    if need and angel_configured():
        try:
            qs = get_angel().quotes({k: v[:50] for k, v in need.items()}) or {}
            for tk, q in qs.items():
                exch = q.get("exchange") or (next(iter(need)) if len(need)==1 else None)
                if not exch or str(tk) not in need.get(exch,[]):
                    continue
                if exch=="MCX" and (PULSE.feed_time(q,FF.clock()) is None or not FF.price(q.get("ltp"))
                                   or str(q.get("symbolToken",tk))!=str(tk)):
                    continue
                dp = q.get("depth") or {}
                bid = next((float(x.get("price") or 0) for x in dp.get("buy") or [] if float(x.get("price") or 0) > 0), None)
                ask = next((float(x.get("price") or 0) for x in dp.get("sell") or [] if float(x.get("price") or 0) > 0), None)
                OQC[str(tk)] = (now_, {"stamp":str(PULSE.feed_time(q,FF.clock(),45) or ""),"exch":exch,"ltp": float(q.get("ltp") or 0) or None, "bid": bid, "ask": ask, "oi": q.get("opnInterest"), "vol": q.get("tradeVolume")})
        except Exception:
            traceback.print_exc()
    if len(OQC) > 2000:
        for k in sorted(OQC, key=lambda k: OQC[k][0])[:800]:
            OQC.pop(k, None)
    out = {}
    for ex,tk in items:
        stamp,q=OQC.get(str(tk)) or (0,{})
        if q.get("exch")==(ex or "NFO") and time.time()-stamp<=ttl:
            out[str(tk)]=q
    return out


MANNAN_SRC = ["Index OI", "5-min ORB", "Gamma Unwind Classic", "🛢 🥈 Order Flow + Profile", "👑 Mannan Commodity",
              "Breakout CE", "V4 ⚡ ICT Silver Bullet", "👑 Money Machine"]
MNC = {"t": 0, "d": None}
# v137: match by NAME only — the medal (🥇🥈🥉) and the "V4"/"🛢" prefix change, so "V4 🥈 Order Flow + Profile" was missed
MANNAN_KEYS = ["index oi", "5-min orb", "gamma unwind classic", "order flow + profile", "mannan commodity", "breakout ce", "ict silver bullet",
               "money machine"]


def _mn_key(src):
    s = re.sub(r"[^a-z0-9+\- ]", " ", str(src or "").lower())
    s = " ".join(w for w in s.split() if w != "v4")
    return "gamma unwind classic" if s in ("gu classic", "gu classic lite", "gu classic quiet base") else s if s in MANNAN_KEYS else None


def mannan_state():
    """👑 v129 your 8 chosen strategies — every call today, the moment it is created, with a TAKE / WAIT / LATE / DON'T TAKE answer and a
    confidence % = the strategy's real win rate (all its closed calls) adjusted for today's conditions. 2 s cache."""
    if time.time() - MNC["t"] < 2 and MNC["d"]:
        return MNC["d"]
    from krt.calls import STORE as _S, PROVEN, OPEN as _OP, MARKET, _is_dup_shadow, proven_sources
    d = _S.load()
    if not PROVEN.get("tiers"):
        try:
            proven_sources(d)
        except Exception:
            pass
    T_ = PROVEN.get("tiers") or {}
    day = str(now_ist().date())
    npct = MARKET.get("nifty_pct")
    rows, CMAP_ = [], {}
    # v171: the box was "late" because the premium came from the call tracker (30–60 s old). Now one batched LIVE quote (≤ 5 s) for
    # every open Mannan call, so TAKE / LATE and the ⚡ live-entry light are judged on the price right now.
    mine = [c for c in (d.get("calls") or {}).values() if c.get("date") == day and c.get("kind") != "PICK" and _mn_key(c.get("source"))
            and not _is_dup_shadow(c)]
    lvq = {}
    try:
        if market_open(now_ist()) or any(c.get("exch") == "MCX" for c in mine):
            lvq = opt_quotes([(c.get("exch"), c.get("token")) for c in mine if c.get("status") in _OP and c.get("token")], ttl=5)
    except Exception:
        lvq = {}
    for c in mine:
        tr = T_.get(c.get("source")) or {}
        base = max(35, min(80, tr.get("win") or 50))
        conf, why = float(base), [f"{c.get('source')}: {tr.get('win', '–')}% win over {tr.get('n', '–')} calls"]
        mcx = c.get("kind") in ("MCX", "MANNAN-CMD") or c.get("exch") == "MCX"
        if not mcx and npct is not None:
            if (c.get("side") == "CE" and npct >= 0.25) or (c.get("side") == "PE" and npct <= -0.25):
                conf += 8
                why.append(f"NIFTY {npct:+.2f}% — with the market")
            elif (c.get("side") == "CE" and npct <= -0.25) or (c.get("side") == "PE" and npct >= 0.25):
                conf -= 15
                why.append(f"NIFTY {npct:+.2f}% — AGAINST the market")
        if (c.get("vol_ratio") or 0) >= 1.5:
            conf += 4
            why.append(f"volume {c.get('vol_ratio')}×")
        if c.get("pink"):
            conf += 5
            why.append("pink module")
        if c.get("grade") == "A":
            conf += 3
        lv_ = (lvq.get(str(c.get("token"))) or {}).get("ltp") if c.get("status") in _OP else None
        e, sl, ltp = float(c.get("entry") or 0), float(c.get("sl") or 0), float(lv_ or c.get("ltp") or c.get("entry") or 0)
        T = c.get("targets") or []
        st = c.get("status")
        if st not in _OP:
            v, t = "DONE", f"Finished — {st} ({'+' if (c.get('pnl_lot') or 0) >= 0 else '−'}₹{abs(round(c.get('pnl_lot') or 0)):,}/lot)"
        elif c.get("hits"):
            v, t = "HOLD", f"T1 hit — hold half, SL at entry ₹{e:g}. New entry now = late."
        elif c.get("shadow"):
            conf -= 20
            v, t = "DON'T TAKE", f"Hidden by the filter — {c.get('shadow_why') or 'filter'}"
        elif e and ltp > e * 1.05:
            conf -= 10
            v, t = "LATE", f"Premium ran {round((ltp / e - 1) * 100)}% above entry — wait for a pullback near ₹{e:g}, don't chase."
        elif e and sl and ltp <= sl + (e - sl) * 0.3:
            v, t = "AVOID", f"Close to SL ₹{sl:g} — skip."
        elif conf >= 60:
            v, t = "TAKE", f"Entry OK near ₹{e:g} (up to ₹{round(e * 1.05, 2):g}) · SL ₹{sl:g}" + (f" · T1 ₹{T[0]:g}" if T else "") + " · 1 lot, risk ≤ ₹2,500."
        else:
            v, t = "WAIT", f"Weaker today ({round(conf)}%) — skip or half size; entry near ₹{e:g}, SL ₹{sl:g}."
        CMAP_[c["id"]] = c
        rows.append({"id": c["id"], "time": str(c.get("time") or "")[:5], "source": c.get("source_label") or c.get("source"), "src": c.get("source"),
                     "symbol": c["symbol"], "strike": c.get("strike"), "side": c.get("side"), "expiry": c.get("expiry"), "entry": e or None, "sl": sl or None,
                     "targets": T[:3], "ltp": ltp or None, "status": st, "pnl_lot": c.get("pnl_lot"), "lot": c.get("lot"), "token": c.get("token"),
                     "exch": c.get("exch"), "contract": c.get("contract"), "hidden": bool(c.get("shadow")), "verdict": v, "txt": t,
                     "conf": int(max(5, min(95, round(conf)))), "why": why, "live_px": bool(lv_),
                     "entry_state": entry_state(e or None, sl or None, ltp or None, T[0] if T else None, st, str(c.get("time") or "")[:5], fresh=30)})
        if v == "TAKE" and rows[-1]["entry_state"]["s"] == "LATE":
            rows[-1]["verdict"], rows[-1]["txt"] = "LATE", rows[-1]["entry_state"]["txt"]
    order = {"TAKE": 0, "WAIT": 1, "HOLD": 2, "LATE": 3, "AVOID": 4, "DON'T TAKE": 5, "DONE": 6}
    rows.sort(key=lambda r: r["time"], reverse=True)              # newest first …
    rows.sort(key=lambda r: order.get(r["verdict"], 9))           # … inside each group (TAKE on top)
    try:
        best = _mn_rank(rows, CMAP_, npct, T_, day)
    except Exception as e:
        traceback.print_exc()
        best = []
    d_ = {"time": now_ist().strftime("%H:%M:%S"), "rows": rows, "sources": MANNAN_SRC, "nifty": npct, "market_open": market_open(now_ist()),
          "best": best}
    MNC.update(t=time.time(), d=d_)
    return d_


MNTOP = {}    # call id → first time it entered the AI top 3 today
MNOI = {}     # option token → first look today {oi, vol, ltp} — how many buyers came into THIS option since the call


def _mn_rank(rows, cmap, npct, tiers, day):
    """🏆 v149 BEST PICK — nothing is stopped; every live call of the 8 strategies gets an A-to-Z score and the box shows the best first.
    Score = strategy win % + stock volume + stock move + sector leadership + futures OI build-up + option buyers (OI/volume/premium since the
    call) + big players on the same side + NIFTY direction + entry still valid − warnings (smart-brake history, late, risk)."""
    from krt import fullscan as FSm, bigvol as BV, ailab as AL
    from krt.money import SECTOR as _SEC
    from krt.calls import OPEN as _OP
    lq = FSm.C.get("live_q") or {}
    full = STATE.get("full") or {}
    secs = sorted((full.get("money") or {}).get("sectors") or [], key=lambda x: -(x.get("pct") or 0))
    srank = {x["sector"]: (i, x.get("pct") or 0) for i, x in enumerate(secs)}
    ns = len(secs)
    try:
        fok = {r["symbol"]: str(r.get("kind") or "") for r in AL.oi_flow(full.get("oi_buildup"), lq)}
    except Exception:
        fok = {}
    t_now = now_ist()
    t60 = (t_now - pd.Timedelta(minutes=60)).strftime("%H:%M")
    big = {}
    for r in list(BV.FEED.values()) + list(BV.EARLY.values()):
        if r.get("date") == day and str(r.get("time") or r.get("end") or "") >= t60:
            k = (r.get("symbol"), r.get("side"))
            big[k] = max(big.get(k, ""), str(r.get("time") or r.get("end") or ""))
    cand = [r for r in rows if r["status"] in _OP and r["verdict"] in ("TAKE", "WAIT", "LATE", "DON'T TAKE")]
    q = opt_quotes([(r.get("exch"), r.get("token")) for r in cand])
    if MNOI.get("_day") != day:
        MNOI.clear()
        MNOI["_day"] = day
    out = []
    for r in cand:
        c = cmap.get(r["id"]) or {}
        sym, side = r["symbol"], r["side"]
        mcx = c.get("exch") == "MCX" or c.get("kind") in ("MCX", "MANNAN-CMD")
        idx = sym in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY")
        sg = 1 if side == "CE" else -1
        sc, good, bad = 50.0, [], []
        w = (tiers.get(c.get("source")) or {}).get("win")
        if w:
            sc += (w - 50) * 0.5
            (good if w >= 55 else bad).append(f"🏅 strategy {w}% win")
        lv = lq.get(sym) or {}
        vr = lv.get("vol_ratio") or c.get("vol_ratio") or 0
        if vr >= 3:
            sc += 10; good.append(f"🔊 volume {vr:.1f}× normal")
        elif vr >= 2:
            sc += 7; good.append(f"🔊 volume {vr:.1f}×")
        elif vr >= 1.5:
            sc += 4; good.append(f"🔊 volume {vr:.1f}×")
        elif vr and vr < 1 and not idx:
            sc -= 5; bad.append(f"🔈 low volume {vr:.1f}×")
        pc = lv.get("pct")
        if pc is not None and not mcx and not idx:
            if pc * sg >= 0.5:
                sc += 4; good.append(f"stock {pc:+.1f}% today")
            elif pc * sg <= -0.5:
                sc -= 6; bad.append(f"stock {pc:+.1f}% — against the call")
        sec = _SEC.get(sym)
        if sec and sec in srank and not mcx and not idx and ns >= 6:
            i, sp = srank[sec]
            if (side == "CE" and i < 3 and sp > 0) or (side == "PE" and i >= ns - 3 and sp < 0):
                sc += 8; good.append(f"🏭 {sec} sector {'leading' if side == 'CE' else 'weakest'} #{i + 1 if side == 'CE' else ns - i} ({sp:+.1f}%)")
            elif (side == "CE" and i >= ns - 3 and sp < 0) or (side == "PE" and i < 3 and sp > 0):
                sc -= 6; bad.append(f"🏭 {sec} sector going the other way ({sp:+.1f}%)")
        k_ = fok.get(sym, "").lower()
        if k_ and not mcx:
            if (side == "CE" and ("long build" in k_ or "short cover" in k_)) or (side == "PE" and ("short build" in k_ or "long unwind" in k_)):
                sc += 6; good.append(f"📊 futures {fok[sym]}")
            elif (side == "CE" and ("short build" in k_ or "long unwind" in k_)) or (side == "PE" and ("long build" in k_ or "short cover" in k_)):
                sc -= 4; bad.append(f"📊 futures {fok[sym]}")
        oq = q.get(str(r.get("token"))) or {}
        try:
            oi, vol, ol = float(oq.get("oi") or 0), float(oq.get("vol") or 0), float(oq.get("ltp") or 0)
        except Exception:
            oi = vol = ol = 0
        if oi and ol:
            f0 = MNOI.setdefault(str(r.get("token")), {"oi": oi, "vol": vol, "ltp": ol, "t": t_now.strftime("%H:%M")})
            och = (oi / f0["oi"] - 1) * 100 if f0["oi"] else 0
            pch = (ol / f0["ltp"] - 1) * 100 if f0["ltp"] else 0
            lots = (vol - f0["vol"]) / max(1, float(c.get("lot") or 1))
            if och >= 3 and pch > 0:
                sc += 8; good.append(f"📈 buyers entering this option — OI {och:+.0f}% & premium {pch:+.0f}% since {f0['t']}")
            elif och <= -3 and pch > 0:
                sc += 4; good.append(f"📈 option sellers exiting (OI {och:+.0f}%, premium up)")
            elif och >= 3 and pch < 0:
                sc -= 6; bad.append(f"✍ writers selling this option (OI {och:+.0f}%, premium {pch:+.0f}%)")
            if lots >= 50:
                good.append(f"🧾 {lots:,.0f} lots traded since {f0['t']}")
        bt = big.get((sym, side))
        if bt:
            sc += 8; good.append(f"🐋 big {'buyers' if side == 'CE' else 'sellers'} on {sym} at {bt}")
        elif big.get((sym, "PE" if side == "CE" else "CE")):
            sc -= 6; bad.append(f"🐋 big players on the OTHER side at {big[(sym, 'PE' if side == 'CE' else 'CE')]}")
        if npct is not None and not mcx:
            if npct * sg >= 0.25:
                sc += 5; good.append(f"🧭 with NIFTY {npct:+.2f}%")
            elif npct * sg <= -0.25:
                sc -= 8; bad.append(f"🧭 against NIFTY {npct:+.2f}%")
        if c.get("brake"):
            sc -= 8; bad.append("🧯 " + str(c["brake"])[:110])
        if r["verdict"] == "LATE":
            sc -= 10; bad.append("⌛ premium already ran — wait for pullback")
        if r["verdict"] == "DON'T TAKE":
            sc -= 10; bad.append("filter: " + str(c.get("shadow_why") or "")[:80])
        if (c.get("risk") or 0) > 2500:
            sc -= 4; bad.append(f"1 lot risk ₹{c['risk']:,.0f} > ₹2,500 — half size")
        sc = int(max(0, min(99, round(sc))))
        r["score"], r["good"], r["bad"] = sc, good[:8], bad[:6]
        out.append({"id": r["id"], "score": sc, "symbol": sym, "side": side, "strike": r.get("strike"), "src": r.get("src"), "entry": r.get("entry"),
                    "sl": r.get("sl"), "targets": r.get("targets"), "ltp": r.get("ltp"), "verdict": r["verdict"], "good": good[:8], "bad": bad[:6],
                    "token": r.get("token"), "exch": r.get("exch"), "contract": r.get("contract"), "lot": r.get("lot"), "expiry": r.get("expiry"),
                    "label": "🏆 BEST" if sc >= 70 else "👍 GOOD" if sc >= 60 else "⚠ WEAK — only if you must"})
    out.sort(key=lambda x: -x["score"])
    top = out[:3]
    if MNOI.get("_top_day") != day:
        MNTOP.clear()
        MNOI["_top_day"] = day
    hm = t_now.strftime("%H:%M")
    for x in top:                       # v150: when did it come + since when is it in the top 3
        MNTOP.setdefault(x["id"], hm)
        x["top_since"] = MNTOP[x["id"]]
        x["came"] = next((r.get("time") for r in rows if r["id"] == x["id"]), None)
    return top


BHC = {"d": {}, "trk": None, "slot": None, "today": {}, "err": None, "time": None}


def behav_loop():
    """🧠 v135 Market Behaviour Brain: 6 months of 5-min memory, live answer after every 5-min candle, re-learns every evening."""
    global ANGEL
    from krt import behaviour as BH
    built_day = None
    while True:
        time.sleep(15)
        try:
            if not angel_configured():
                continue
            t = now_ist()
            from krt.angel_api import Angel
            ANGEL = ANGEL or Angel.shared()
            hm = t.hour * 60 + t.minute
            stale = BH.M["built"] is not None and not BH.M.get("fresh") and time.time() - BHC.get("tried", 0) > 1200
            need = BH.M["built"] is None or stale or (t.weekday() < 5 and hm >= 15 * 60 + 40 and built_day != str(t.date()))
            if need and (stale or not (market_open(t) and BH.M["built"] is not None)):
                BHC["tried"] = time.time()
                ok = BH.build(ROOT / "data" / "cache", ANGEL, t)
                if ok and hm >= 15 * 60 + 40:
                    built_day = str(t.date())
                loop_mark("behaviour", ok, None if ok else BH.M.get("err"))
                if not ok:
                    time.sleep(300)
                continue
            if not (t.weekday() < 5 and 9 * 60 + 20 <= hm <= 15 * 60 + 32):
                continue
            slot = t.floor("5min")
            if BHC["slot"] == slot or t.second < 10 and t.minute % 5 == 0:
                continue
            BHC["slot"] = slot
            today = {}
            for n, (ex_, tok) in BH.TOKS.items():
                df = ANGEL.candles(ex_, tok, "FIVE_MINUTE", t.normalize() + pd.Timedelta(hours=9, minutes=15), t)
                if df is not None and len(df):
                    today[n] = df
            out = {}
            for n in BH.TOKS:
                if n in today:
                    _ti = TICK["items"].get(n) or {}
                    _pc = (float(_ti["ltp"]) / (1 + float(_ti["pct"]) / 100)) if _ti.get("ltp") and _ti.get("pct") is not None else None
                    out[n] = BH.live(n, today[n], today.get(BH.OTHER[n]), t, _pc)
            BHC.update(d=out, today=today, time=real_hms(), err=None)
            try:
                from krt.calls import STORE as _S, CALLS_LOCK as _CL
                BHC["trk"] = BH.track(out.get("NIFTY"), _S, t.tz_localize(None) if t.tzinfo else t, today.get("NIFTY"), _CL)
            except Exception:
                traceback.print_exc()
            loop_mark("behaviour")
        except Exception as e:
            traceback.print_exc()
            BHC["err"] = str(e)[:120]
            loop_mark("behaviour", False, str(e)[:80])


BHSEEN = {}


def behaviour_state():
    from krt import behaviour as BH
    tu = {k: v for k, v in (BH.M.get("tuned") or {}).items() if k != "scores"}
    if tu.get("skill") is not None:
        tu["skill"] = float(tu["skill"])
    days = {n: len(set(h[0]["date"])) for n, h in (BH.M.get("hist") or {}).items()}
    picks = {}
    for n, A in (BHC["d"] or {}).items():                       # v137: the option to look at, for the side the brain favours
        if not A:
            continue
        try:
            spot = float((TICK["items"].get(n) or {}).get("ltp") or A["spot"])
            p = A.get("p") or {}
            sides = [A["side"]] if A.get("side") else ["CE", "PE"]
            L = []
            for sd in sides:
                st = _cc_strike(n, sd, spot)
                if not st:
                    continue
                q = opt_quotes([(st.get("exch"), st.get("token"))]).get(str(st.get("token"))) or {}
                # v143: a full call — trigger level (Level Roadmap range edge), entry / SL / targets for 1 lot
                rv = (((RMC.get("d") or {}).get("maps") or {}).get(n) or {})
                up_l = next((r["level"] for r in rv.get("up") or [] if r["p60"] < 50), None)
                dn_l = next((r["level"] for r in rv.get("down") or [] if r["p60"] < 50), None)
                trig = None if A.get("side") else (up_l if sd == "CE" else dn_l)
                base = trig or spot
                inv = base * (1 - 0.0025) if sd == "CE" else base * (1 + 0.0025)
                plan = None
                if q.get("ltp"):
                    from krt import trident as _TR
                    plan, bad = _TR.plan_option({"ltp": q.get("ltp"), "bid": q.get("bid"), "ask": q.get("ask")}, base, inv, st.get("lot"), 0.5)
                    if plan:
                        plan["ok"], plan["why"] = bad is None, bad
                # v152: when it first came + a plain TAKE / WAIT / LATE / SKIP answer
                day_ = str(now_ist().date())
                if BHSEEN.get("_d") != day_:
                    BHSEEN.clear()
                    BHSEEN["_d"] = day_
                since = BHSEEN.setdefault(f"{n}|{st.get('strike')}|{sd}", now_ist().strftime("%H:%M"))
                ltp_ = q.get("ltp")
                if plan is None:
                    tag, adv = "SKIP", "no live premium for this strike"
                elif not plan.get("ok"):
                    tag, adv = "SKIP", f"{plan.get('why')}"
                elif trig is None:
                    tag, adv = (("TAKE", f"Brain favours {sd} — entry OK up to ₹{round(plan['entry'] * 1.05, 2):g}, SL ₹{plan['sl']:g}")
                                if ltp_ and ltp_ <= plan["entry"] * 1.05 else ("LATE", "premium already ran > 5 % — wait for a dip"))
                else:
                    hit_ = (spot > trig) if sd == "CE" else (spot < trig)
                    if not hit_:
                        tag, adv = "WAIT", f"only after a 5-min close {'above' if sd == 'CE' else 'below'} {trig:,.0f} (now {abs(spot - trig):,.0f} pts away)"
                    elif ltp_ and ltp_ > plan["entry"] * 1.10:
                        tag, adv = "LATE", f"broke {trig:,.0f} but premium ran > 10 % — don't chase"
                    else:
                        tag, adv = "TAKE", f"{'broke above' if sd == 'CE' else 'broke below'} {trig:,.0f} — entry OK up to ₹{round(plan['entry'] * 1.05, 2):g}, SL ₹{plan['sl']:g}"
                L.append({**st, "ltp": q.get("ltp"), "plan": plan, "trigger": trig, "ul_sl": round(inv, 1), "since": since, "tag": tag, "advice": adv,
                          "mode": "BUY" if A.get("side") else ("IF IT BREAKS UP" if sd == "CE" else "IF IT BREAKS DOWN")})
            picks[n] = L
        except Exception:
            traceback.print_exc()
    try:
        from krt.ai import STATE as _AIS
        _rk = _AIS.get("risk") or {}
        breadth = {"up": _rk.get("up"), "dn": _rk.get("dn")}
    except Exception:
        breadth = None
    return {"time": BHC["time"], "answers": BHC["d"], "picks": picks, "breadth": breadth, "track": BHC["trk"], "tuned": tu, "built": BH.M.get("built"), "days": days,
            "err": BHC["err"] or BH.M.get("err"), "market_open": market_open(now_ist())}


# ─────────────── 🔱 KRT TRIDENT AI — Triple Market Alpha (Index · Stock · Commodity) ───────────────
TRC = {"idx_bar": None, "stk_t": 0, "cm_t": 0, "bt_day": None, "bt_running": False}


def _tri_d5(n, now):
    """History (behaviour memory) + today's 5-min candles, CLOSED bars only."""
    from krt import behaviour as BH
    raw = (BH.M.get("raw") or {}).get(n)
    td = (BHC.get("today") or {}).get(n)
    parts = []
    if raw is not None and len(raw):
        parts.append(raw[raw.index.date < now.date()][["open", "high", "low", "close"]])
    if td is not None and len(td):
        parts.append(td[td.index + pd.Timedelta(minutes=5) <= now][["open", "high", "low", "close"]])
    # v145 fallback: Angel returned no candles today (NIFTY showed "last candle 15:25" = yesterday) → build 5-min bars from live ticks
    if td is None or not len(td) or (now - td.index[-1]).total_seconds() > 15 * 60:
        try:
            from krt import roadmap as _RMm
            q = [(a, b) for a, b in list(_RMm.H.get(n) or []) if a.date() == now.date()]
            if len(q) >= 30:
                ser = pd.Series([b for _, b in q], index=[a for a, _ in q])
                ob = ser.resample("5min", origin="start_day", offset="15min").ohlc().dropna()
                ob = ob[ob.index + pd.Timedelta(minutes=5) <= now]
                if len(ob):
                    parts.append(ob[["open", "high", "low", "close"]])
        except Exception:
            pass
    if not parts:
        return None
    d = pd.concat(parts)
    return d[~d.index.duplicated(keep="last")].sort_index()


def _tri_log(store, now):
    d = store.load()
    return d.setdefault("trident", [])


def _tri_index_option(ix, side, spot, inv, now):
    """Smart option selection: ATM or 1 ITM · delta 0.40–0.70 · spread ≤ 2 % · no expiry-day trap after 13:00 · risk ≤ ₹2,500."""
    from krt import trident as TR
    from krt.command import _greeks
    ch = ix.get("chain") or []
    exp = ix.get("expiry")
    if not ch or not exp:
        return None, "no option chain"
    dte = (pd.Timestamp(exp).normalize() - now.normalize()).days
    if dte <= 0 and now.hour >= 13:
        return None, "expiry day after 1 PM — premium decay too fast"
    ks = sorted({r["strike"] for r in ch})
    atm = min(ks, key=lambda k: abs(k - spot))
    i = ks.index(atm)
    cand = [atm] + ([ks[i - 1]] if side == "CE" and i > 0 else []) + ([ks[i + 1]] if side == "PE" and i + 1 < len(ks) else [])
    best, why = None, "no liquid strike"
    for k in cand:
        row = next((r for r in ch if r["strike"] == k), {})
        o = row.get(side) or {}
        if not o.get("ltp"):
            continue
        g = _greeks(o["ltp"], spot, k, exp, side, now)
        dl = abs(g.get("delta") or 0.5)
        if not 0.40 <= dl <= 0.70:
            why = f"delta {dl} outside 0.40–0.70"
            continue
        opt = {"ltp": o["ltp"], "bid": o.get("bid"), "ask": o.get("ask"), "strike": k, "expiry": exp, "token": o.get("token"), "exch": o.get("exch"),
               "contract": o.get("contract"), "lot": o.get("lot"), "iv": g.get("iv"), "delta": g.get("delta"), "oi": o.get("oi"),
               "moneyness": "ATM" if k == atm else "ITM"}
        p, bad = TR.plan_option(opt, spot, inv, o.get("lot"), dl)
        if bad:
            why = bad
            continue
        if best is None or (p["spread_pct"] or 9) < (best[1]["spread_pct"] or 9):
            best = (opt, p)
    return (best, None) if best else (None, why)


# ───────────────────────── 🌍 v150 WORLD TOP STRATEGIES ─────────────────────────
WT = {"frames": {}, "bt_day": None, "busy": False, "oi": {}, "state": {}, "lk": {}}
WT_MCX = ("GOLD", "SILVER", "CRUDEOIL", "NATURALGAS", "COPPER", "ZINC")
WT_IDX = ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX")


def worldtop_bt_run(force=False):
    """Walk-forward backtest of every method (once a day, own thread): intraday methods on ~6 months of index 5-min candles,
    daily methods (VCP · CAN SLIM proxy · Stage Analysis) on ~6 months of F&O daily bars. Saved to disk so a restart keeps it."""
    from krt import worldtop as W, fullscan as FSm
    from krt.ailab import _bars_df
    import pickle
    p = ROOT / "data" / "cache" / "worldtop_bt.json"
    day = str(now_ist().date())
    if not force and W.STATE.get("bt") is None and p.exists():
        try:
            j = json.loads(p.read_text())
            if (pd.Timestamp(day) - pd.Timestamp(j.get("day"))).days <= 3:
                W.STATE.update(bt=j["bt"], enabled=j["enabled"], bt_time=j.get("time"))
                WT["bt_day"] = j.get("day")
                if j.get("day") == day and set(W.FN) <= set((j.get("bt") or {}).get("methods") or {}):
                    _lib_restore()
                    if LIB["bt_day"] != day:           # v169: library re-run on its own (new TRIAL tier) without redoing World Top
                        try:
                            raw = pickle.loads((ROOT / "data" / "cache" / "behav.pkl").read_bytes())
                            lib_bt_run({k: v for k, v in raw.items() if k in WT_IDX})
                        except Exception:
                            traceback.print_exc()
                    return                             # v164: a saved backtest without the new Top-10 rules is re-run today
        except Exception:
            pass
    if WT["busy"] or (WT["bt_day"] == day and not force):
        return
    if W.STATE.get("bt") is not None and threading.current_thread().name != "wt-bt" and not force:
        return
    WT["busy"] = True
    try:
        try:
            raw = pickle.loads((ROOT / "data" / "cache" / "behav.pkl").read_bytes())
        except Exception:
            raw = {}
        intra, comb = W.backtest_intraday({k: v for k, v in raw.items() if k in WT_IDX}, step_min=15, pause=0.003)
        bars = {s: _bars_df(b) for s, b in (FSm.C.get("bars") or {}).items()}
        daily = W.backtest_daily(bars)
        del bars
        trades = {k: (daily.get(k) if k in W.DAILY else intra.get(k)) or [] for k in W.FN}
        res, en = W.walk_forward(trades)
        cres, cen = W.walk_forward({"consensus": comb})
        bt = {"methods": res, "consensus": cres.get("consensus"), "consensus_on": cen.get("consensus"), "note": W.COST_NOTE,
              "data": {"index_days": {k: len(set(v.index.date)) for k, v in raw.items() if k in WT_IDX}, "stocks": len(FSm.C.get("bars") or {})}}
        W.STATE.update(bt=bt, enabled=en, bt_time=real_hms())
        WT["bt_day"] = day
        try:
            lib_bt_run({k: v for k, v in raw.items() if k in WT_IDX})    # 📚 v167 200-strategy library — same data, same costs
        except Exception:
            traceback.print_exc()
        try:
            p.write_text(json.dumps({"day": day, "time": real_hms(), "bt": bt, "enabled": en}, default=str))
        except Exception:
            pass
    except Exception as e:
        traceback.print_exc()
        W.STATE["err"] = f"backtest: {str(e)[:100]}"
    finally:
        WT["busy"] = False


def _wt_frame(sym, t0, inst, ttl=280):
    """5-min frame (≈5 days, closed bars) — index from the behaviour memory, stocks from the SMC cache or Angel, MCX futures."""
    hit = WT["frames"].get(sym)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    df = None
    if sym in WT_IDX:
        df = _tri_d5(sym, t0)
        if df is not None:
            df = df[df.index >= df.index.max().normalize() - pd.Timedelta(days=9)]
    elif sym in WT_MCX:
        f = (inst.get("mcx_fut") or {}).get(sym)
        if f:
            df = get_angel().candles("MCX", f[0], "FIVE_MINUTE", t0 - pd.Timedelta(days=6), t0)
            if df is not None and len(df):
                df = df[df.index <= t0.floor("5min") - pd.Timedelta(minutes=5)].tail(600)
    else:
        c = SMCC.get(sym)
        if c and time.time() - c[0] < ttl:
            df = c[1]
        else:
            df = _smc_frame(get_angel(), inst, sym, t0)
            if df is not None:
                SMCC[sym] = (time.time(), df)
    if df is not None and len(df):
        WT["frames"][sym] = (time.time(), df)
        if len(WT["frames"]) > 60:
            for k in sorted(WT["frames"], key=lambda k: WT["frames"][k][0])[:20]:
                WT["frames"].pop(k, None)
    return df


def _wt_daily(sym):
    from krt import fullscan as FSm
    from krt.ailab import _bars_df
    b = (FSm.C.get("bars") or {}).get(sym)
    return _bars_df(b) if b else None


def _wt_terminal(sym, day, t, ccache):
    """Today's terminal confirmations for a symbol: every strategy call (36 modules) + big moves + big players + futures flow + screens."""
    from krt.calls import STORE as _S
    from krt import bigvol as BV
    if "calls" not in ccache:
        ccache["calls"] = [c for c in (_S.load().get("calls") or {}).values() if c.get("date") == day and c.get("kind") != "PICK"]
        ex = EXC.get("d") or {}
        ccache["screens"] = [(b["title"], p["symbol"], p["side"]) for b in ex.get("boxes") or [] if b.get("key") in ("pa", "qr", "vcp") for p in b.get("picks") or []]
    side_src = {"CE": [], "PE": []}
    t120 = (t - pd.Timedelta(minutes=120)).strftime("%H:%M")
    for c in ccache["calls"]:
        if c.get("symbol") == sym and c.get("side") in side_src and str(c.get("time") or "") >= t120:
            side_src[c["side"]].append(re.sub(r"^[^A-Za-z0-9]+", "", str(c.get("source") or c.get("kind") or "")).strip())
    t30 = (t - pd.Timedelta(minutes=30)).strftime("%H:%M")
    for r in BV.SCR.values():
        if r.get("date") == day and r.get("symbol") == sym and str(r.get("time")) >= t30:
            side_src["PE" if r["side"] == "CRASH" else "CE"].append(f"Big move: {r['side'].lower()}")
    t60 = (t - pd.Timedelta(minutes=60)).strftime("%H:%M")
    for r in list(BV.FEED.values()) + list(BV.EARLY.values()):
        if r.get("date") == day and r.get("symbol") == sym and str(r.get("time") or r.get("end") or "") >= t60 and r.get("side") in side_src:
            side_src[r["side"]].append("Big players")
    if sym in ("NIFTY", "BANKNIFTY", "SENSEX"):
        try:
            from krt import footprint as _FPm
            for x in list(_FPm.STATE.get("signals") or [])[-30:]:
                if x.get("date") == day and x.get("symbol") == sym and abs(x.get("delta_pct") or 0) >= 60 and str(x.get("time")) >= t30:
                    side_src["CE" if (x.get("delta_pct") or 0) > 0 else "PE"].append("Index futures flow")
        except Exception:
            pass
    for title, s_, sd in ccache.get("screens") or []:
        if s_ == sym and sd in side_src:
            side_src[sd].append(re.sub(r"^[^A-Za-z0-9]+", "", title).split(" + ")[0] + " screen")
    return {k: list(dict.fromkeys(v)) for k, v in side_src.items()}


RISK_LOCK = False    # v163 (user): no daily lock — calls keep coming; the loss is shown as a warning only
WT_PRE = 70          # v161: best-case score needed before an option is fitted
WT_FETCH = 8         # v161: max fresh candle fetches per pass (ALL kinds counted — stocks, SMC-cache refresh, MCX)


def _wt_one(sym, d5, t, ctx, ccache, inst):
    """Evaluate one instrument both sides → best scored row (or None)."""
    from krt import worldtop as W
    is_idx, mcx = sym in WT_IDX, sym in WT_MCX
    dd = None if (is_idx or mcx) else _wt_daily(sym)
    ev = W.evaluate(d5, dd, is_index=is_idx or mcx, rs=ctx["rs"].get(sym))
    if not ev or not ev["signals"]:
        return None
    X = ev["X"]
    day = str(t.date())
    term = _wt_terminal(sym, day, t, ccache)
    best = None
    for side in ("CE", "PE"):
        sg_ = [k for k in ev["allowed"] if ev["signals"][k]["side"] == side]
        if not sg_:
            continue
        on = sg_
        # tightest valid invalidation of the agreeing methods → smallest risk
        inv = max(ev["signals"][k]["inv"] for k in on) if side == "CE" else min(ev["signals"][k]["inv"] for k in on)
        spot = X["px"]
        if (side == "CE" and inv >= spot) or (side == "PE" and inv <= spot):
            continue
        fo = None
        lpct0 = (ctx["lq"].get(sym) or {}).get("pct")
        # v161 PRE-SCORE: best case (perfect liquid option + buyers) — if even that can't reach the watch band, don't spend
        # 1–5 Angel quote calls fitting an option (this was most of the ~15-min scan time)
        try:
            pre = W.score(ev, side, {"market": "COMMODITY" if mcx else "INDEX" if is_idx else "STOCK", "nifty_pct": None if mcx else ctx["npct"],
                                     "is_index": is_idx or mcx, "oi_kind": None if mcx else ctx["fok"].get(sym), "opt_flow": "buyers",
                                     "rs_pct": (lpct0 - (ctx["npct"] or 0)) if lpct0 is not None else None, "terminal": term[side],
                                     "terminal_opp": term["PE" if side == "CE" else "CE"], "plan": {"spread_pct": 1.0, "rr_t2": 3, "risk_lot": 0},
                                     "plan_bad": None, "delta": 0.5, "dte": 3, "pcr": ctx["pcr"] if sym == "NIFTY" else None}, W.STATE["enabled"])["total"]
        except Exception:
            pre = 100
        if pre >= WT_PRE or (set(on) & set(W.TOP10) and pre >= T10_CFG["pre"]):     # v164: Top-10 setups get an option checked earlier
            try:
                fo = fit_option(sym, side, spot, inv, mcx=mcx, max_otm=8 if mcx else 4)
            except Exception:
                traceback.print_exc()
        st, q, plan, bad, otm = fo if fo else ({}, {}, None, "no option" if pre >= WT_PRE else f"pre-score {pre} — option not checked", 0)
        flow = None
        if q.get("oi") and q.get("ltp"):
            f0 = WT["oi"].setdefault(str(st.get("token")), {"oi": float(q["oi"]), "ltp": float(q["ltp"]), "t": t.strftime("%H:%M")})
            och = (float(q["oi"]) / f0["oi"] - 1) * 100 if f0["oi"] else 0
            pch = (float(q["ltp"]) / f0["ltp"] - 1) * 100 if f0["ltp"] else 0
            flow = "buyers" if och >= 3 and pch > 0 else "sellers_exit" if och <= -3 and pch > 0 else "writers" if och >= 3 and pch < 0 else None
        dte = None
        try:
            dte = (pd.Timestamp(st.get("expiry")).normalize() - t.normalize()).days if st.get("expiry") else None
        except Exception:
            pass
        lpct = (ctx["lq"].get(sym) or {}).get("pct")
        ext = {"market": "COMMODITY" if mcx else "INDEX" if is_idx else "STOCK", "nifty_pct": None if mcx else ctx["npct"], "is_index": is_idx or mcx, "oi_kind": None if mcx else ctx["fok"].get(sym),
               "opt_flow": flow, "rs_pct": (lpct - (ctx["npct"] or 0)) if lpct is not None else None,
               "terminal": term[side], "terminal_opp": term["PE" if side == "CE" else "CE"], "plan": plan, "plan_bad": bad,
               "delta": max(0.2, 0.5 - 0.08 * otm), "dte": dte, "pcr": ctx["pcr"] if sym == "NIFTY" else None}
        sc = W.score(ev, side, ext, W.STATE["enabled"])
        if pre < WT_PRE and not fo:                    # v162: say the real reason (was the misleading "no live option premium")
            sc["reject"] = f"setup only {pre}/100 even with a perfect option — not strong enough yet"
        lot = (plan or {}).get("lot") or st.get("lot")
        row = {"symbol": sym, "side": side, "market": "INDEX" if is_idx else "COMMODITY" if mcx else "STOCK", "regime": ev["regime"],
               "regime_info": ev["info"], "score": sc["total"], "band": sc["band"], "reject": sc["reject"], "parts": sc["parts"], "possible": sc["possible"], "raw": sc["raw"],
               "why": sc["why"], "warn": sc["warn"], "global_matches": sc["global_matches"], "terminal_matches": sc["terminal_matches"],
               "off": [f"{W.MKEY[k][1]}: {r}" for k, r in ev["off"].items()][:4], "spot": round(spot, 2),
               "ul_trigger": max([ev["signals"][k].get("trigger") or spot for k in on]) if side == "CE" else min([ev["signals"][k].get("trigger") or spot for k in on]),
               "ul_sl": round(inv, 2), "ul_target": round(spot + 2 * (spot - inv), 2), "otm": otm,
               "strike": st.get("strike"), "expiry": st.get("expiry"), "token": st.get("token"), "exch": st.get("exch"), "contract": st.get("contract"),
               "lot": lot, "ltp": q.get("ltp"), "plan": plan, "plan_bad": bad,
               "invest": round((plan or {}).get("entry", 0) * (lot or 0)) if plan else None, "max_risk": (plan or {}).get("risk_lot"),
               "rr": f"1:{(plan or {}).get('rr_t2', 2):g}" if plan else None, "time": t.strftime("%H:%M"),
               "methods": list(on), "msig": {k: ev["signals"][k] for k in on}}
        if best is None or (row["reject"] is None, row["score"]) > (best["reject"] is None, best["score"]):
            best = row
    return best


T10_CFG = {"good": 65, "pre": 55, "risk": 2500}     # v165: 75 gave 0 calls · now 65 + MUST follow today's direction + sane plan
T10 = {"day": None, "live": [], "log": [], "seen": {}}


def _t10_bt(k):
    """honest record of one method from the walk-forward backtest (no invented win %)."""
    from krt import worldtop as W
    lab = (W.STATE.get("enabled") or {}).get(k, "untested")
    b = ((W.STATE.get("bt") or {}).get("methods") or {}).get(k) or {}
    a = b.get("all") or {}
    return {"label": lab, "n": a.get("trades"), "win": a.get("win_pct"), "exp_r": a.get("exp_r"), "pf": a.get("pf")}


def top10_update(rows, t0, lq):
    """🏆 v164 KRT TOP-10: every World-Top row where one of the user's 10 strategies fired. GOOD = no conflict, live option fitted,
    1-lot risk ≤ ₹2,500, score ≥ 75 and the method is not failing its backtest. Logged once with time (+ voice), then tracked on the
    underlying: SL / 2R target / 15:20 (stocks & index) or MCX close."""
    from krt import worldtop as W
    day = str(t0.date())
    if T10["day"] != day:
        T10.update(day=day, live=[], log=[], seen={})
        try:
            from krt.calls import STORE as _S
            T10["log"] = [x for x in (_S.load().get("top10") or []) if x.get("date") == day]
            T10["seen"] = {x["key"]: x["time"] for x in T10["log"]}
        except Exception:
            pass
    live = []
    md = master_dir()
    for r in rows:
        ks = [k for k in (r.get("methods") or []) if k in W.TOP10]
        if not ks:
            continue
        bt = {k: _t10_bt(k) for k in ks}
        bad_bt = [k for k in ks if bt[k]["label"] in ("off", "weak")]
        pl_ = r.get("plan") or {}
        against = r["market"] != "COMMODITY" and md.get("side") and r["side"] != md["side"]
        sane = None
        try:
            e_, sl_, t1_ = float(pl_.get("entry")), float(pl_.get("sl")), float((pl_.get("targets") or [0])[0])
            if (e_ - sl_) / e_ > 0.4 or (t1_ > e_ and (t1_ - e_) < 0.5 * (e_ - sl_)):
                sane = "plan too wide (SL far / T1 small)"
        except Exception:
            pass
        good = (r.get("reject") is None and r.get("plan") and not r.get("plan_bad") and (r.get("max_risk") or 9e9) <= T10_CFG["risk"]
                and r["score"] >= T10_CFG["good"] and len(bad_bt) < len(ks) and not against and not sane)
        key = f"{r['symbol']}|{r['side']}|{ks[0]}"
        first = T10["seen"].get(key) or (t0.strftime("%H:%M") if good else None)
        x = {"key": key, "symbol": r["symbol"], "side": r["side"], "market": r["market"], "methods": ks,
             "names": [W.MKEY[k][1] for k in ks], "why": [r["msig"][k]["why"] for k in ks if k in (r.get("msig") or {})],
             "bt": bt, "score": r["score"], "good": bool(good),
             "reject": r.get("reject") or (r.get("plan_bad") if r.get("plan_bad") else None) or
                       (f"against today's direction ({md.get('why')})" if against else None) or sane or
                       (f"score {r['score']} < {T10_CFG['good']}" if r["score"] < T10_CFG["good"] else None) or
                       (f"1-lot risk ₹{r.get('max_risk')} > ₹2,500" if (r.get("max_risk") or 0) > T10_CFG["risk"] else None),
             "warn": (r.get("warn") or [])[:3], "spot": r["spot"], "ul_sl": r["ul_sl"], "ul_target": r["ul_target"], "strike": r.get("strike"),
             "expiry": r.get("expiry"), "token": r.get("token"), "exch": r.get("exch"), "contract": r.get("contract"), "lot": r.get("lot"),
             "ltp": r.get("ltp"), "plan": r.get("plan"), "max_risk": r.get("max_risk"), "regime": r["regime"], "time": first or r.get("time"),
             "seen_now": t0.strftime("%H:%M")}
        live.append(x)
        if good and key not in T10["seen"]:
            T10["seen"][key] = first
            c = dict(x, date=day, status="OPEN", result=None)
            T10["log"].insert(0, c)
            try:
                from krt.notify import both as _nb
                p = x["plan"] or {}
                _nb(f"🏆 KRT TOP-10 · {' + '.join(x['names'])}\n{x['symbol']} {x['strike']:g} {x['side']} · Entry ₹{p.get('entry')} · SL ₹{p.get('sl')}"
                    f" · T ₹{' / ₹'.join(str(v) for v in (p.get('targets') or [])[:3])}\nScore {x['score']}/100 · {x['time']}", f"t10|{key}|{day}", True)
            except Exception:
                pass
    live.sort(key=lambda x: (not x["good"], -x["score"]))
    T10["live"] = live[:12]
    lk = {x["key"]: x for x in live}
    for x in live + T10["log"]:
        if x.get("status") == "OPEN" and x["key"] in lk and lk[x["key"]].get("ltp"):
            x["ltp"] = lk[x["key"]]["ltp"]
        pl_ = x.get("plan") or {}
        x["entry_state"] = entry_state(pl_.get("entry"), pl_.get("sl"), x.get("ltp"), (pl_.get("targets") or [None])[0],
                                       x.get("status") or "OPEN", x.get("time"), t0)
    for c in [c for c in T10["log"] if c.get("status") == "OPEN"]:
        px = (lq.get(c["symbol"]) or {}).get("ltp") or float((TICK["items"].get(c["symbol"]) or {}).get("ltp") or 0) or None
        if c["symbol"] in WT["frames"] and not px:
            px = float(WT["frames"][c["symbol"]][1]["close"].iloc[-1])
        if not px:
            continue
        up = c["side"] == "CE"
        if (up and px <= c["ul_sl"]) or (not up and px >= c["ul_sl"]):
            c.update(status="SL HIT", result=-1.0, closed_at=t0.strftime("%H:%M"))
        elif (up and px >= c["ul_target"]) or (not up and px <= c["ul_target"]):
            c.update(status="TARGET 2R", result=2.0, closed_at=t0.strftime("%H:%M"))
        elif c["market"] != "COMMODITY" and t0.strftime("%H:%M") >= "15:20":
            R = abs(c["spot"] - c["ul_sl"]) or 1
            c.update(status="CLOSED 15:20", result=round(((px - c["spot"]) if up else (c["spot"] - px)) / R, 2), closed_at="15:20")
        c["last_px"] = px
    try:
        from krt.calls import STORE as _S, CALLS_LOCK as _CL
        with _CL:
            d_ = _S.load()
            d_["top10"] = [x for x in (d_.get("top10") or []) if x.get("date", "") >= str((t0 - pd.Timedelta(days=30)).date()) and x.get("date") != day] + T10["log"]
            _S.dirty = True
    except Exception:
        pass


def top10_state():
    from krt import worldtop as W
    log = T10["log"]
    done = [c for c in log if c.get("result") is not None]
    rec = {"calls": len(log), "closed": len(done), "wins": sum(1 for c in done if c["result"] > 0), "net_r": round(sum(c["result"] for c in done), 2)}
    meth = [{"key": k, "name": W.MKEY[k][1], "who": W.MKEY[k][3], **_t10_bt(k)} for k in W.TOP10]
    return {"live": T10["live"], "log": log[:20], "today": rec, "methods": meth, "time": W.STATE.get("time"), "good_min": T10_CFG["good"]}


# ───────────────────────── 📦 v169 HOLDING ENGINE (1–4 weeks · F&O stock options) ─────────────────────────
HD = {"daily": {}, "nifty": None, "day": None, "fetch_day": None, "busy": False, "bt": {}, "picks": [], "watch": [], "time": None,
      "err": None, "fetched": 0, "calls": [], "loaded": False, "opt": {}}


def _hd_load():
    if HD["loaded"]:
        return
    HD["loaded"] = True
    try:
        import pickle
        j = pickle.loads((ROOT / "data" / "cache" / "holding_daily.pkl").read_bytes())
        HD.update(daily=j.get("daily") or {}, nifty=j.get("nifty"), fetch_day=j.get("day"))
    except Exception:
        pass
    try:
        from krt.calls import STORE as _S
        dd_ = _S.load()
        HD["calls"] = list(dd_.get("holding") or [])
        sn = dd_.get("holding_snap") or {}
        if sn and not HD.get("bt"):             # v185: last scan shows INSTANTLY after a restart (no 20-min empty page)
            HD.update(bt=sn.get("bt") or {}, picks=sn.get("picks") or [], unproven=sn.get("unproven") or [], watch=sn.get("watch") or [],
                      time=(sn.get("time") or "") + " (saved)", day=sn.get("day"))
    except Exception:
        pass


def _hd_session_day(t):
    """the last COMPLETED daily candle: today after 15:35 on a weekday, else the previous weekday."""
    d = t.normalize()
    if t.weekday() < 5 and t.strftime("%H:%M") >= "15:35":
        return str(d.date())
    d -= pd.Timedelta(days=1)
    while d.weekday() >= 5:
        d -= pd.Timedelta(days=1)
    return str(d.date())


def holding_fetch(t):
    """daily candles (~1.5 years) for every F&O stock + NIFTY — once per completed session, cached to disk."""
    import pickle
    from krt.instruments import INDEX_SPOT
    want = _hd_session_day(t)
    if HD["fetch_day"] == want and len(HD["daily"]) > 50:
        return False
    inst = load_inst(ROOT / "data" / "cache")
    names = [n for n in inst["fno"] if n in inst["eq"]]
    HD["total"] = len(names)
    ag = get_angel()
    t0 = t
    if ag.paused("candle"):
        return False
    n_ = ag.candles("NSE", INDEX_SPOT["NIFTY"][1], "ONE_DAY", t0 - pd.Timedelta(days=560), t0)
    if n_ is not None and len(n_):
        n_.index = n_.index.normalize()
        HD["nifty"] = n_
    got = 0
    for i, s_ in enumerate(names):
        if ag.paused("candle"):
            break
        if (s_ in HD["daily"] and HD.get("fetch_part") == want
                and not HD["daily"][s_].empty and str(HD["daily"][s_].index[-1].date()) >= want):
            got += 1
            continue                                   # v177: already fetched this session (resume after a pause)
        if mem_high():                                 # v177: was `break` → only 1 stock fetched, day marked done, holding + patterns empty
            import gc
            gc.collect()
            time.sleep(2)
        try:
            df = ag.candles("NSE", inst["eq"][s_], "ONE_DAY", t0 - pd.Timedelta(days=560), t0)
            if df is not None and len(df) > 60:
                df.index = df.index.normalize()
                HD["daily"][s_] = df[["open", "high", "low", "close", "volume"]].astype("float32")
                got += 1
        except Exception:
            pass
        time.sleep(0.35)
    HD["fetch_part"] = want
    HD.update(fetched=got)
    if got >= 0.6 * max(1, len(names)):
        HD.update(fetch_day=want)
    try:
        (ROOT / "data" / "cache" / "holding_daily.pkl").write_bytes(pickle.dumps({"day": want, "daily": HD["daily"], "nifty": HD["nifty"]}))
    except Exception:
        pass
    return True


def hold_option(sym, side, spot, ul_sl, R):
    """V3 #12: liquid ATM / 1-ITM (1-OTM only to fit risk) · expiry ≥ 20 days · premium SL/targets from the underlying plan × delta."""
    import krt.instruments as INS
    inst = load_inst(ROOT / "data" / "cache")
    exp, rows = INS.contracts(inst, sym, CFG_HD_MIN_DAYS)
    rows = [r for r in rows if r[4] == side]
    if not rows:
        return None, "no option contracts"
    rows.sort(key=lambda r: float(r[3]))
    k0 = min(range(len(rows)), key=lambda i: abs(float(rows[i][3]) - spot))
    order = [(k0 - 1 if side == "CE" else k0 + 1, 0.62, "1 ITM"), (k0, 0.52, "ATM"), (k0 + 1 if side == "CE" else k0 - 1, 0.40, "1 OTM")]
    cand = [(rows[i], dlt, lab) for i, dlt, lab in order if 0 <= i < len(rows)]
    Q = opt_quotes([(r[6] if len(r) > 6 else "NFO", str(r[0])) for r, _, _ in cand], force=True)   # v170: last price even before 9:15
    why, best_over = [], None
    for r, dlt, lab in cand:
        q = Q.get(str(r[0])) or {}
        ltp = q.get("ltp")
        if not ltp:
            why.append(f"{lab}: no quote")
            continue
        lot = int(r[5]) if len(r) > 5 else 0
        sl = round(max(ltp - dlt * abs(spot - ul_sl), ltp * 0.5), 2)
        risk = round((ltp - sl) * lot)
        spr = None
        if q.get("bid") and q.get("ask"):
            spr = round((q["ask"] - q["bid"]) / ((q["ask"] + q["bid"]) / 2) * 100, 2)
        if risk > HDCFG_RISK:
            why.append(f"{lab} {float(r[3]):g}: 1-lot risk ₹{risk:,} > ₹2,500")
            if best_over is None or risk < best_over["risk_lot"]:
                best_over = {"strike": float(r[3]), "expiry": r[2], "token": str(r[0]), "exch": r[6] if len(r) > 6 else "NFO", "contract": r[1],
                             "lot": lot, "pick": lab, "delta": dlt, "entry": round(ltp, 2), "sl": sl, "t1": round(ltp + dlt * R, 2),
                             "t2": round(ltp + 2 * dlt * R, 2), "t3": round(ltp + 3 * dlt * R, 2), "risk_lot": risk, "spread": spr,
                             "oi": q.get("oi"), "risk_ok": False}
            continue
        if spr is not None and spr > 3:
            why.append(f"{lab} {float(r[3]):g}: spread {spr}% too wide")
            continue
        return {"strike": float(r[3]), "expiry": r[2], "token": str(r[0]), "exch": r[6] if len(r) > 6 else "NFO", "contract": r[1], "lot": lot,
                "pick": lab, "delta": dlt, "entry": round(ltp, 2), "sl": sl, "t1": round(ltp + dlt * R, 2), "t2": round(ltp + 2 * dlt * R, 2),
                "t3": round(ltp + 3 * dlt * R, 2), "risk_lot": risk, "spread": spr, "oi": q.get("oi"), "risk_ok": True}, None
    if best_over:
        return best_over, " · ".join(why)              # v170: show the real strike / LTP / SL / targets even when 1 lot is too big
    return None, " · ".join(why) or "no liquid strike"


CFG_HD_MIN_DAYS = 20
HDCFG_RISK = 2500


def holding_run(t):
    from krt import holding as H
    _hd_load()
    if not HD["daily"]:
        return
    sess = _hd_session_day(t)
    allT, picks = {}, []
    for s_, df in list(HD["daily"].items()):
        d_ = df[df.index <= pd.Timestamp(sess)]
        if len(d_) < 230:
            continue
        try:
            F = H.features(d_.astype(float), HD["nifty"])
            sig = H.signals(F)
            for k, v in H.backtest_symbol(F, sig).items():
                allT.setdefault(k, []).extend(v)
            picks += H.scan_today(F, sig, s_)
        except Exception:
            continue
    cl = H.classify(allT)
    HD["bt"] = cl
    for p_ in picks:
        st = cl.get(f"{p_['engine']}|{p_['side']}") or {}
        p_["engine_status"] = st.get("status", "TESTING")
        hs_ = st.get("hi_score") or {}
        if p_["engine_status"] == "TESTING" and (hs_.get("trades") or 0) >= 10 and (hs_.get("exp_r") or 0) > 0:
            p_["engine_status"] = "PAPER"       # v179: whole engine loses, but its score ≥ 85 subset made money (small sample) → paper calls
        p_["bt"] = st.get("all")
        p_["bt_hi"] = st.get("hi_score")
        p_["tier"] = ("ELITE" if p_["score"] >= H.CFG["elite"] else "HIGH" if p_["score"] >= H.CFG["high"] else "WATCH")
    best = {}
    for p_ in sorted(picks, key=lambda x: (-x["fired"], -x["score"])):
        best.setdefault((p_["symbol"], p_["side"]), p_)      # one card per stock+side (strongest engine)
    P = list(best.values())
    syms = {}
    for p_ in P:
        syms.setdefault(p_["symbol"], set()).add(p_["side"])
    P = [p_ for p_ in P if len(syms[p_["symbol"]]) == 1]     # stock with CE AND PE signals = conflicted → dropped
    for p_ in P:
        p_["engine_why"] = (cl.get(f"{p_['engine']}|{p_['side']}") or {}).get("why")
    fired = [p_ for p_ in P if p_["fired"] and (p_["score"] >= H.CFG["high"] or (p_["score"] >= 80 and p_["engine_status"] in ("LIVE", "TRIAL", "PAPER")))]
    # v170: a 100/100 card from an engine that LOSES in its backtest is not a pick (1 Dec: ADANIENT Darvas 100/100 → engine −0.41R/trade)
    top = [p_ for p_ in fired if p_["engine_status"] in ("LIVE", "TRIAL", "PAPER")]
    top.sort(key=lambda x: ({"LIVE": 0, "TRIAL": 1}.get(x["engine_status"], 2), -x["score"]))
    unproven = sorted([p_ for p_ in fired if p_ not in top], key=lambda x: -x["score"])[:20]
    watch = [p_ for p_ in P if not p_["fired"] or p_["score"] < H.CFG["high"]][:30]
    HD.update(picks=top[:12], unproven=unproven, watch=watch, time=real_hms(), day=sess)
    try:
        from krt.calls import STORE as _Sx, CALLS_LOCK as _CLx
        slim = lambda L: [{k: v for k, v in p_.items() if k not in ("F", "feat", "df", "spark")} for p_ in L]
        with _CLx:
            _Sx.load()["holding_snap"] = {"bt": HD["bt"], "picks": slim(top[:12]), "unproven": slim(unproven[:20]), "watch": slim(watch[:30]),
                                          "time": HD["time"], "day": sess}
            _Sx.dirty = True
    except Exception:
        traceback.print_exc()
    holding_fit(sess)
    # daily calls (max 3 per session): fired · score ≥ 85 · engine LIVE / TRIAL · option risk OK
    have = {(c["symbol"], c["date"]) for c in HD["calls"]}
    today_n = sum(1 for c in HD["calls"] if c["date"] == sess)
    for p_ in top[:8]:
        if today_n >= H.CFG["cap"] or (p_["symbol"], sess) in have or p_["engine_status"] not in ("LIVE", "TRIAL", "PAPER") or not p_.get("opt") \
                or not p_["opt"].get("risk_ok", True):
            continue
        c = dict(p_, date=sess, called=t.strftime("%d %b %H:%M"), status="OPEN", result=None, days=0,
                 jackpot=p_["score"] >= H.CFG["elite"] and p_["engine_status"] == "LIVE")
        HD["calls"].insert(0, c)
        today_n += 1
        try:
            from krt.notify import both as _nb
            o_ = c["opt"]
            _nb(f"{'💰 HOLDING JACKPOT' if c['jackpot'] else '📦 HOLDING CALL'} · {c['name']} ({c['engine_status']})\n"
                f"BUY {c['symbol']} {o_['strike']:g} {c['side']} · exp {o_['expiry']} · Entry ₹{o_['entry']} · SL ₹{o_['sl']} · T ₹{o_['t1']} / ₹{o_['t2']} / ₹{o_['t3']}\n"
                f"{c['symbol']} {c['close']} · stop {c['ul_sl']} · hold {c['hold']} · score {c['score']}/100", f"hold|{c['symbol']}|{sess}", True)
        except Exception:
            pass
    holding_track(t)


def holding_fit(sess):
    """option for every top pick — retried every pass until a live quote exists (an 08:55 pre-open scan had 'no quote' all day)."""
    for p_ in (HD.get("picks") or [])[:12]:
        k = (p_["symbol"], p_["side"], sess)
        got = HD["opt"].get(k)
        if not got or not got[0]:
            R = abs(p_["close"] - p_["ul_sl"])
            try:
                got = hold_option(p_["symbol"], p_["side"], p_["close"], p_["ul_sl"], R)
            except Exception as e:
                got = (None, str(e)[:80])
            if got[0]:
                HD["opt"][k] = got
        p_["opt"], p_["opt_why"] = got if got else (None, None)


def holding_track(t):
    """open holding calls: underlying vs SL / T1 (SL → cost) / T2 / T3 / 20 trading days."""
    from krt import fullscan as FSm
    lq = FSm.C.get("live_q") or {}
    for c in [c for c in HD["calls"] if c.get("status") in ("OPEN", "T1 HIT", "T2 HIT")]:
        df = HD["daily"].get(c["symbol"])
        px = (lq.get(c["symbol"]) or {}).get("ltp")
        hi = lo = None
        if df is not None:
            after = df[df.index > pd.Timestamp(c["date"])]
            c["days"] = int(len(after))
            if len(after):
                hi, lo = float(after["high"].max()), float(after["low"].min())
                px = px or float(after["close"].iloc[-1])
        if not px:
            continue
        hi, lo = max(hi or px, px), min(lo or px, px)
        up = c["side"] == "CE"
        sl = c["ul_t1"] if c.get("status") == "T2 HIT" else c["close"] if c.get("status") == "T1 HIT" else c["ul_sl"]   # v272 trail: T1 → cost · T2 → T1
        if (up and lo <= sl) or (not up and hi >= sl):
            c.update(status={"OPEN": "SL HIT", "T1 HIT": "EXIT AT COST", "T2 HIT": "EXIT AT T1 ✓"}[c["status"]],
                     result={"OPEN": -1.0, "T1 HIT": 0.0, "T2 HIT": 1.0}[c["status"]])
        elif (up and hi >= c["ul_t3"]) or (not up and lo <= c["ul_t3"]):
            c.update(status="T3 DONE", result=3.0)
        elif (up and hi >= c["ul_t2"]) or (not up and lo <= c["ul_t2"]):
            c["status"] = "T2 HIT"
        elif (up and hi >= c["ul_t1"]) or (not up and lo <= c["ul_t1"]):
            if c["status"] == "OPEN":
                c["status"] = "T1 HIT"
        if c.get("result") is None and c.get("days", 0) >= 20:
            R = abs(c["close"] - c["ul_sl"]) or 1
            c.update(status="TIME EXIT (20 days)", result=round(((px - c["close"]) if up else (c["close"] - px)) / R, 2))
        c["ul_now"] = round(float(px), 2)
    try:
        from krt.calls import STORE as _S, CALLS_LOCK as _CL
        with _CL:
            _S.load()["holding"] = HD["calls"][:300]
            _S.dirty = True
    except Exception:
        pass


PT = {"day": None, "list": [], "bt": None, "bt_day": None, "time": None, "busy": False}


PTD = {"d": {}, "t": 0, "busy": False, "done": 0, "total": 0}


def pt_daily_loader():
    """v193 📐 daily candles (≈ 300 days) for EVERY F&O stock straight from Angel, saved to disk, so the Pattern Scanner scans all stocks even
    when the holding engine's data or the full-scan bars are not loaded yet (after a deploy only 2 stocks were there)."""
    if PTD["busy"]:
        return
    PTD["busy"] = True
    fp = ROOT / "data" / "cache" / "pt_daily.pkl"
    try:
        if not PTD["d"] and fp.exists() and time.time() - fp.stat().st_mtime < 14 * 3600:
            try:
                PTD["d"] = pd.read_pickle(fp)
                PTD["t"] = time.time()
            except Exception:
                PTD["d"] = {}
        if ANGEL and ANGEL.paused("candle"):
            return
        if len(HD["daily"]) >= 50 or (PTD["d"] and time.time() - PTD["t"] < 14 * 3600 and len(PTD["d"]) >= 100) or not angel_configured():
            return
        inst = load_inst(ROOT / "data" / "cache")
        syms = sorted(s_ for s_ in (inst.get("fno") or []) if s_ in (inst.get("eq") or {}))
        PTD["total"] = len(syms)
        t0 = now_ist().tz_localize(None)
        got = dict(PTD["d"])
        for i, s_ in enumerate(syms):
            if get_angel().paused("candle"):
                break
            if s_ in got and len(got[s_]) >= 120:
                continue
            try:
                df = get_angel().candles("NSE", inst["eq"][s_], "ONE_DAY", t0 - pd.Timedelta(days=430), t0)
                if df is not None and len(df) >= 80:
                    df = df[["open", "high", "low", "close", "volume"]].astype("float64")
                    try:
                        df.index = pd.DatetimeIndex(df.index).tz_localize(None).normalize()
                    except TypeError:
                        df.index = pd.DatetimeIndex(df.index).normalize()
                    got[s_] = df
            except Exception:
                time.sleep(2)
            PTD["done"] = i + 1
            time.sleep(0.4)
            if (i + 1) % 25 == 0:
                PTD["d"] = dict(got)
                try:                                   # v194: save progress → a restart keeps what was already downloaded
                    fp.parent.mkdir(parents=True, exist_ok=True)
                    pd.to_pickle(got, fp)
                except Exception:
                    pass
                try:
                    chartpat_run(now_ist())
                except Exception:
                    traceback.print_exc()
        PTD["d"], PTD["t"] = got, time.time()
        try:
            fp.parent.mkdir(parents=True, exist_ok=True)
            pd.to_pickle(got, fp)
        except Exception:
            pass
        chartpat_run(now_ist())
    except Exception:
        traceback.print_exc()
    finally:
        PTD["busy"] = False


JB = {"list": [], "time": None, "seen": set(), "day": None}
HEAVY = {"t": 0.0, "lock": threading.Lock(), "every": 900, "last_ms": None, "skipped": 0}


def heavy_scans(src, t):
    """v198 stability: JARVIS + Confluence scans of every F&O chart (with option-price lookups) were run by TWO threads at once and
    9+ times during the daily-data load → CPU spikes + Angel rate-limit errors on Render. Now: one at a time, at most every 15 min."""
    if time.time() - HEAVY["t"] < HEAVY["every"] or not HEAVY["lock"].acquire(blocking=False):
        HEAVY["skipped"] += 1
        return
    try:
        t0 = time.time()
        for fn in (jarvis_box_scan, confluence_scan):
            try:
                fn(src, t)
            except Exception:
                traceback.print_exc()
        HEAVY.update(t=time.time(), last_ms=int((time.time() - t0) * 1000))
    finally:
        HEAVY["lock"].release()
        gc.collect()


def jarvis_box_scan(src, t):
    """v194 🟣 JARVIS BOX = tight consolidation (Darvas engine) on the daily chart of every F&O stock (+ indices when cached):
    repeated tests of both edges · volume contraction · volatility compression → status + realistic targets from the next historical zones.
    Alerts when a box is approaching its edge, breaks out / down (close + volume) or fails."""
    from krt import master as _MA, histintel as _HI
    day = str(t.date())
    if JB["day"] != day:
        JB.update(day=day, seen=set())
    srcs = dict(src)
    for ix in INDEX4:
        hit = HIX["d"].get(ix)
        if hit:
            srcs[ix] = hit[1]
    rows = []
    for s_, df in srcs.items():
        try:
            df = (df if "volume" in df.columns else df.assign(volume=0.0)).astype("float64")
            if len(df) < 60:
                continue
            bx = _MA.darvas(df, "1D")
            if not bx or bx["bars"] < 8:
                continue
            cp = _MA.compression(df) or {"n": 0, "text": ""}
            a_ = bx["atr"] or 1
            px = float(df["close"].iloc[-1])
            st = bx["status"]
            up = "BREAKOUT" in st and "FALSE" not in st or st == "BREAKOUT APPROACHING" or "TREND CONTINUATION" in st
            dn = "BREAKDOWN" in st and "FAILED" not in st
            side = "CE" if up else "PE" if dn else None
            Z = _HI.zones(df, a_)
            if side == "CE":
                lv = sorted([z["mid"] for z in Z if z["lo"] > bx["hi"] + 0.3 * a_])[:3]
                rng = bx["hi"] - bx["lo"]
                T = (lv + [bx["hi"] + rng, bx["hi"] + 1.618 * rng])[:3]
                trig, stop = bx["hi"], max(bx["lo"], bx["hi"] - 1.2 * a_)
            elif side == "PE":
                lv = sorted([z["mid"] for z in Z if z["hi"] < bx["lo"] - 0.3 * a_], reverse=True)[:3]
                rng = bx["hi"] - bx["lo"]
                T = (lv + [bx["lo"] - rng, bx["lo"] - 1.618 * rng])[:3]
                trig, stop = bx["lo"], min(bx["hi"], bx["lo"] + 1.2 * a_)
            else:
                T, trig, stop = [], None, None
            if side:                                   # v194: nearest real level first, but a T1 closer than 1.5 R is no target (reject, never inflate)
                rk = abs(trig - stop) or a_
                T = [x for x in T if abs(x - trig) >= 1.5 * rk][:3]
                if not T:
                    side = None
            sc = min(70 if not side else 100, 30 + 4 * min(bx["tests_hi"] + bx["tests_lo"], 8) + (15 if bx["vol_contract"] else 0) + 6 * cp["n"]
                     + (15 if "CONFIRMED" in st else 8 if "APPROACHING" in st else 0) - (25 if "FALSE" in st or "FAILED" in st or "extended" in st else 0))
            rr = round(abs(T[0] - trig) / abs(trig - stop), 2) if T and trig and stop and trig != stop else None
            lab = ("JARVIS BULLISH BREAKOUT" if "CONFIRMED BREAKOUT" in st else "JARVIS BEARISH BREAKDOWN" if "CONFIRMED BREAKDOWN" in st else
                   "JARVIS FAILED BREAKOUT" if "FALSE" in st else "JARVIS FAILED BREAKDOWN" if "FAILED" in st else
                   "JARVIS BREAKOUT APPROACHING" if st == "BREAKOUT APPROACHING" else "JARVIS BREAKDOWN APPROACHING" if st == "BREAKDOWN APPROACHING" else
                   "JARVIS EXTENDED — avoid" if "extended" in st else f"JARVIS BOX {st.lower()}")
            rows.append({"symbol": s_, "px": round(px, 2), "box": bx, "status": st, "label": lab, "side": side, "score": int(sc), "comp": cp.get("text"),
                         "trigger": round(trig, 2) if trig else None, "stop": round(stop, 2) if stop else None, "targets": [round(x, 2) for x in T],
                         "rr": rr, "asof": str(df.index[-1].date())})
        except Exception:
            continue
    rows.sort(key=lambda r: (-r["score"], r["symbol"]))
    nopt = 0
    for r in rows:                                     # v194: option strike for the best directional boxes (same plan engine the paper trades use)
        if nopt >= 14 or not r["side"] or (r["rr"] or 0) < 1.5 or r["symbol"] in ("CRUDEOIL", "NATURALGAS", "GOLD", "SILVER"):
            continue
        nopt += 1
        try:
            st_ = "BREAKOUT" if "CONFIRMED" in r["status"] or "CONTINUATION" in r["status"] or "RETEST" in r["status"] else "FORMING"
            op = pat_option_plan(r["symbol"], r["side"], r["px"], r["stop"], r["targets"][0], level=r["trigger"], status=st_, near=False)
            if op.get("ok") and op.get("sel"):
                s_ = op["sel"]
                r["opt"] = {k: s_.get(k) for k in ("strike", "ltp", "lot", "token", "exch", "contract", "sl", "targets", "risk", "zone", "delta", "ok")}
                r["opt"].update(expiry=op.get("expiry"), decision=op.get("decision"), why=op.get("why"))
        except Exception:
            pass
    JB.update(list=rows[:60], time=t.strftime("%H:%M"), n=len(srcs))
    from krt import spider as SP
    for r in rows[:25]:
        if r["score"] < 60 or (not r["side"] and "FAILED" not in r["label"]) or (r["side"] and (r["rr"] or 0) < 1.5):
            continue
        k = f"{r['symbol']}|{r['label']}"
        if k in JB["seen"]:
            continue
        JB["seen"].add(k)
        b_ = r["box"]
        txt = (f"🟣 {r['label']} — {r['symbol']} box ₹{b_['lo']:,.2f}–{b_['hi']:,.2f} ({b_['bars']} நாள், tests {b_['tests_hi']}/{b_['tests_lo']}"
               + (" · volume contraction" if b_["vol_contract"] else "") + f") · score {r['score']}"
               + (f" · trigger ₹{r['trigger']:,.2f} · SL ₹{r['stop']:,.2f} · T ₹{' / ₹'.join(f'{x:,.2f}' for x in r['targets'])}" if r["trigger"] else "")
               + (f" → BUY {r['symbol']} {r['opt']['strike']:g} {r['side']} @ ₹{r['opt']['ltp']} · SL ₹{r['opt']['sl']} · lot {r['opt']['lot']} · risk ₹{r['opt']['risk']:,}"
                  if r.get("opt") and r["opt"].get("ltp") else f" → {r['side']} side" if r["side"] else "")
               + " · daily close confirm தேவை")
        SPD.setdefault("ext", []).append(SP._msg("jbox", txt, "critical" if "CONFIRMED" in r["status"] else "warn", f"jb|{day}|{k}"))


def chartpat_run(t):
    """📐 v174: daily chart patterns on every F&O stock (Cup & Handle · Range box breakout + retest · trend resistance) from the holding
    engine's daily candles · option (≥ 20-day expiry, ₹2,500 check) for breakouts / near-breakouts · walk-forward base rate once a day."""
    from krt import chartpat as CP
    sess = _hd_session_day(t)
    src = dict(HD["daily"]) if len(HD["daily"]) >= 50 else {}
    if len(src) < 150 and PTD["d"]:                    # v194: merge every daily source (holding · Angel loader · full-scan bars) — widest coverage
        for k_, v_ in PTD["d"].items():
            src.setdefault(k_, v_)
    nfs = 0
    try:                                               # v177/v194: full-scan daily bars (always there after a restart) fill the gaps
        from krt import fullscan as _FS0
        for s_, b in list((_FS0.C.get("bars") or {}).items()):
            if s_ not in src and b and len(b.get("c") or []) >= 80:
                src[s_] = pd.DataFrame({"open": b["o"], "high": b["h"], "low": b["l"], "close": b["c"], "volume": b.get("v") or [0] * len(b["c"])},
                                       index=pd.to_datetime(b["t"]))
                nfs += 1
    except Exception:
        traceback.print_exc()
    if not src:
        return
    heavy_scans(src, t)
    PT["src"] = (f"full-scan bars ({nfs} stocks, daily)" if nfs == len(src) else f"{len(src)} stocks daily (full-scan {nfs} · holding {len(HD['daily'])} · Angel {len(PTD['d'])}/{PTD['total'] or '–'}"
                 + (" — loading…" if PTD["busy"] else "") + ")")
    rows = []
    for s_, df in list(src.items()):
        try:
            a = CP.analyze(df.astype("float64"), s_)
        except Exception:
            a = None
        if not a or not a["best"]:
            continue
        a["all"] = [p for p in a["all"] if p["status"] in ("BREAKOUT", "EXTENDED") or (p["status"] == "FORMING" and p["dist"] >= -6)]
        if not a["all"]:
            continue
        a["best"] = a["all"][0]
        rows.append(a)
    rows.sort(key=lambda a: ({"BREAKOUT": 0, "FORMING": 1, "EXTENDED": 2}.get(a["best"]["status"], 3), -a["best"]["score"]))
    for a in rows[:20]:
        b = a["best"]
        if b["status"] == "BREAKOUT" or (b["status"] == "FORMING" and b["dist"] >= -3):
            try:
                o, why = hold_option(a["sym"], b.get("side") or "CE", a["close"], b["plan"]["stop"], max(0.01, abs(a["close"] - b["plan"]["stop"])))
                a["opt"], a["opt_why"] = o, why
            except Exception as e:
                a["opt"], a["opt_why"] = None, str(e)[:80]
    for a in rows[40:]:
        a.pop("daily", None)                         # keep the payload small: daily candles only for the top 40 cards
    if PT["bt_day"] != sess:
        try:
            PT["bt"] = CP.backtest({k: v.astype("float64") for k, v in src.items()})
            PT["bt_day"] = sess
        except Exception:
            traceback.print_exc()
    PT.update(day=sess, list=rows[:120], time=now_ist().strftime("%Y-%m-%d %H:%M"))
    try:
        pat_holding_calls(rows, sess)
    except Exception:
        traceback.print_exc()


def pat_holding_calls(rows, sess, cap=2):
    """v179 📐 → 📦: a DAILY pattern that has just triggered (daily close beyond the level, ≤ 3 % away, shape ≥ 90, R:R ≥ 2) with a 1-lot
    option inside ₹2,500 becomes a holding call (max 2 a day, PAPER tier — the pattern base rate is shown, it is not proven)."""
    have = {(c["symbol"], c["date"]) for c in HD["calls"]}
    n = sum(1 for c in HD["calls"] if c["date"] == sess and c.get("engine") == "pattern")
    for a in rows[:40]:
        b = a.get("best") or {}
        o = a.get("opt")
        if n >= cap or (a["sym"], sess) in have or b.get("status") != "BREAKOUT" or not (0 <= (b.get("dist") or 99) <= 4):
            continue
        if (b.get("score") or 0) < 85 or ((b.get("plan") or {}).get("rr") or 0) < 1.8 or not o or not o.get("risk_ok", False):
            continue
        side = b.get("side") or "CE"
        c0, st = float(a["close"]), float(b["plan"]["stop"])
        R = abs(c0 - st) or 1
        sg = 1 if side == "CE" else -1
        bt = ((PT.get("bt") or {}).get(b["name"]) or {})
        c = {"symbol": a["sym"], "engine": "pattern", "name": f"📐 {b['name']} (daily)", "side": side, "score": b["score"], "fired": True,
             "engine_status": "PAPER", "engine_why": f"pattern base rate: {bt.get('n', '–')} past triggers · target first {bt.get('win', '–')}% · avg {bt.get('avg_r', '–')}R",
             "close": round(c0, 2), "ul_sl": round(st, 2), "ul_t1": round(c0 + sg * R, 2), "ul_t2": round(c0 + sg * 2 * R, 2),
             "ul_t3": round(float(b["plan"]["target"]), 2), "hold": "1–4 weeks", "opt": o, "date": sess, "called": now_ist().strftime("%d %b %H:%M"),
             "status": "OPEN", "result": None, "days": 0, "jackpot": False}
        HD["calls"].insert(0, c)
        have.add((a["sym"], sess))
        n += 1
        try:
            from krt.notify import both as _nb
            _nb(f"📦 HOLDING CALL (📐 pattern · PAPER) · {b['name']}\nBUY {a['sym']} {o['strike']:g} {side} · exp {o['expiry']} · Entry ₹{o['entry']} · SL ₹{o['sl']} · "
                f"T ₹{o['t1']} / ₹{o['t2']}\n{a['sym']} {c0} · stop {st} · target {b['plan']['target']}", f"hold|{a['sym']}|{sess}", True)
        except Exception:
            pass


PPLAN = {}


NEWSC = {"day": None, "list": []}


def news_calls_update(rows):
    """v267 📰 News Intelligence calls book: every news setup with a live strike becomes a dated paper call (date · time · strike · entry · SL · T ·
    live LTP · P/L). Once a day per symbol+side. Tracks SL / T1 / T2 till 15:20. Information + paper only."""
    t = now_ist()
    day, hm = str(t.date()), t.strftime("%H:%M")
    if NEWSC["day"] != day:
        try:
            from krt.calls import STORE as _S
            NEWSC["list"] = [x for x in (_S.load().get("news_calls") or []) if x.get("date") == day]
        except Exception:
            NEWSC["list"] = []
        NEWSC["day"] = day
    L = NEWSC["list"]
    have = {(x["symbol"], x["side"]) for x in L}
    for r in rows:
        S_ = r.get("setup") or {}
        sel = S_.get("sel") or {}
        if not sel.get("ltp") or not sel.get("token") or (r["symbol"], r["side"]) in have or not ("09:20" <= hm <= "14:45"):
            continue
        L.insert(0, {"date": day, "time": hm, "symbol": r["symbol"], "side": r["side"], "strike": sel.get("strike"), "expiry": S_.get("expiry"),
                     "contract": sel.get("contract"), "token": sel.get("token"), "exch": sel.get("exch") or "NFO", "lot": sel.get("lot"),
                     "entry": sel.get("ltp"), "sl": sel.get("sl"), "targets": (sel.get("targets") or [])[:3], "ltp": sel.get("ltp"), "status": "OPEN",
                     "pnl": 0, "score": r.get("score"), "n": r.get("n"), "tag": r.get("tag"), "head": ((r.get("heads") or [{}])[0] or {}).get("title"),
                     "spot": r.get("ltp"), "best": r.get("n", 0) >= 4 and bool(r.get("high")), "budget_note": sel.get("budget_note")})
        have.add((r["symbol"], r["side"]))
    for x in L:
        if x["status"] not in ("OPEN", "T1 HIT"):
            continue
        p = _observed(x.get("exch"), x.get("token"))
        if not p:
            try:
                p = next(((r.get("setup") or {}).get("sel") or {}).get("ltp") for r in rows
                         if r["symbol"] == x["symbol"] and r["side"] == x["side"] and ((r.get("setup") or {}).get("sel") or {}).get("token") == x["token"])
            except StopIteration:
                p = None
        if p:
            x["ltp"] = p
        T_ = x.get("targets") or []
        if x["ltp"] and x.get("sl") and x["ltp"] <= x["sl"]:
            x["status"] = "SL HIT" if x["status"] == "OPEN" else "T1 → cost"
            x["exit_time"] = hm
        elif len(T_) > 1 and x["ltp"] >= T_[1]:
            x["status"], x["exit_time"] = "T2 HIT ✓", hm
        elif T_ and x["ltp"] >= T_[0] and x["status"] == "OPEN":
            x["status"], x["sl"] = "T1 HIT", x["entry"]
        elif hm >= "15:20":
            x["status"], x["exit_time"] = "TIME EXIT", hm
        x["pnl"] = round(((x["ltp"] or x["entry"]) - x["entry"]) * (x.get("lot") or 1))
    del L[40:]
    try:
        from krt.calls import STORE as _S
        d_ = _S.load()
        d_["news_calls"] = [x for x in (d_.get("news_calls") or []) if x.get("date", "") >= str((t - pd.Timedelta(days=30)).date()) and x.get("date") != day] + L
        _S.dirty = True
    except Exception:
        pass


MODB = {"list": None, "t": 0, "mom_t": 0, "err": None, "time": None}


def _modbook():
    from krt.calls import STORE as _S
    d_ = _S.load()
    if MODB["list"] is None:
        MODB["list"] = list(d_.get("mod_calls") or [])
    return {"list": MODB["list"]}


def _mod_plan(sym, side, spot, stop, target):
    """spot-level setup → live option strike (budget ≤ ₹18–20k first) via the Patterns trade-plan engine."""
    try:
        P = pat_option_plan(sym, side, spot, stop, target)
        sel = (P or {}).get("sel") or {}
        if sel.get("token") and sel.get("ltp") and sel.get("sl"):
            return {"strike": sel.get("strike"), "expiry": P.get("expiry"), "contract": sel.get("contract"), "token": sel.get("token"),
                    "exch": sel.get("exch") or "NFO", "lot": sel.get("lot"), "entry": sel.get("ltp"), "sl": sel.get("sl"),
                    "targets": sel.get("targets") or []}
    except Exception:
        traceback.print_exc()
    return None


def _mg_mannan():
    out = []
    for r in (mannan_state() or {}).get("rows") or []:
        if r.get("verdict") == "TAKE" and r.get("token") and r.get("ltp"):
            out.append({"symbol": r["symbol"], "side": r["side"], "strike": r.get("strike"), "expiry": r.get("expiry"), "contract": r.get("contract"),
                        "token": r["token"], "exch": r.get("exch"), "lot": r.get("lot"), "entry": r["ltp"], "sl": r.get("sl"),
                        "targets": r.get("targets"), "why": f"TAKE · {r.get('source') or r.get('src') or ''}", "tag": ""})
    return out


def _mg_cc():
    """🏛 Command Center: 200-strategy library LIVE-rule calls + KRT Top-10 calls that are still at their entry."""
    out = []
    for x in LIB.get("calls") or []:
        P = x.get("plan") or {}
        if x.get("status") != "OPEN" or not x.get("token") or not P.get("entry") or not P.get("sl"):
            continue
        l_ = float(x.get("ltp") or P["entry"])
        if not (-3 <= (l_ - P["entry"]) / P["entry"] * 100 <= 5):
            continue
        out.append({"symbol": x.get("sym"), "side": x.get("side"), "strike": x.get("strike"), "expiry": x.get("expiry"), "contract": x.get("contract"),
                    "token": x["token"], "exch": x.get("exch"), "lot": x.get("lot"), "entry": l_, "sl": P["sl"], "targets": P.get("targets") or [],
                    "why": f"200-strategy library · {x.get('name') or x.get('rule') or x.get('k') or ''} · LIVE rule", "tag": "🚀 BREAKOUT" if "Breakout" in str(x.get("name")) else ""})
    return out


def _mg_jv():
    """🤖 JARVIS: scored setups with validator APPROVE (or score ≥ 75) still inside the entry zone."""
    out = []
    try:
        from krt import jarvis as JV
        rows = JV.STATE.get("top") or []
    except Exception:
        rows = []
    for r in rows:
        P = r.get("plan") or {}
        ok_ = ((r.get("val") or {}).get("decision") == "APPROVE") or (r.get("score") or 0) >= 75
        if not ok_ or not r.get("token") or not r.get("ltp") or not P.get("entry") or not P.get("sl"):
            continue
        z = P.get("zone") or [P["entry"] * .97, P["entry"] * 1.05]
        if not (z[0] <= float(r["ltp"]) <= z[1]):
            continue
        out.append({"symbol": r["symbol"], "side": r.get("side"), "strike": r.get("strike"), "expiry": r.get("expiry"), "contract": r.get("contract"),
                    "token": r["token"], "exch": r.get("exch"), "lot": r.get("lot"), "entry": r["ltp"], "sl": P["sl"],
                    "targets": [t.get("prem") for t in (P.get("targets") or []) if t.get("prem")][:3], "score": r.get("score"),
                    "why": f"JARVIS {r.get('score')}/100 {r.get('rating') or ''} · {(r.get('val') or {}).get('decision') or ''} · {r.get('module') or ''}",
                    "tag": "🎰 JACKPOT" if (r.get("score") or 0) >= 85 else ""})
    return out


def _mod_hold_extra():
    """📦 Holding keeps its own 1–4-week call book (daily candles) — shown in the same AUTO CALL box, not recorded twice."""
    out = []
    for c in HD.get("calls") or []:
        o = c.get("opt") or {}
        e_, s_ = o.get("entry") or o.get("ltp"), o.get("sl")
        if not e_:
            continue
        T = o.get("targets") or [o.get(k) for k in ("t1", "t2", "t3") if o.get(k)]
        st_ = c.get("status") or "OPEN"
        R_ = (float(e_) - float(s_ or 0)) * float(o.get("lot") or 1) if s_ else 0
        out.append({"mod": "hold", "name": "📦 Holding", "date": c.get("date"), "time": str(c.get("called") or "")[-5:], "symbol": c.get("symbol"),
                    "side": c.get("side"), "strike": o.get("strike"), "expiry": o.get("expiry"), "contract": o.get("contract"), "token": o.get("token"),
                    "exch": o.get("exch") or "NFO", "lot": o.get("lot"), "entry": e_, "sl": s_, "sl0": s_, "targets": T, "ltp": e_,
                    "status": st_ if st_ in ("OPEN", "T1 HIT", "T2 HIT") else st_, "pnl": round((c.get("result") or 0) * R_) if c.get("result") is not None else 0,
                    "why": f"{c.get('name') or ''} · spot now {c.get('ul_now') or '–'} · day {c.get('days') or 0}/20 · P/L in R = {c.get('result') if c.get('result') is not None else 'open'}",
                    "tag": "💰 JACKPOT" if c.get("jackpot") else ""})
    return out


Y27 = {"bars": {}, "stages": {}, "wl": {"day": None, "ok": {}}, "hits": [], "time": None, "err": None, "scanned": 0}


def _daily_cached(sym):
    """daily candles WITHOUT a new Angel fetch (session cache → 5-year pickle). Last row = yesterday during market hours."""
    s_ = str(sym).upper()
    hit = HIX["d"].get(s_)
    if hit:
        return hit[1]
    fp = ROOT / "data" / "cache" / "h5y" / f"{re.sub(r'[^A-Z0-9&-]', '_', s_)}.pkl"
    try:
        if fp.exists():
            df = pd.read_pickle(fp)
            t = now_ist()
            if len(df) and market_open(t) and pd.Timestamp(df.index[-1]).date() >= t.date():
                df = df.iloc[:-1]
            return df
    except Exception:
        pass
    return None


def _mg_y27(budget):
    """🗓 2027 Setups: the 21 research setups (index · stock · MCX) + the Stock CE breakout-retest plan, on closed 5-min bars.
    Candidates: 4 indices · GOLD / CRUDEOIL / NATURALGAS / COPPER · stocks nearest their PDH / PDL (≤ 0.6 %) · Stock-CE WATCHLIST names
    that are READY (≤ 0.5 % under PDH). Max ~12 new candle fetches a pass (cache 4 min)."""
    from krt import y2027 as Y, chartroom as CR
    from krt.instruments import INDEX_SPOT, load as load_inst
    t = now_ist()
    day, hm = str(t.date()), t.strftime("%H:%M")
    inst = load_inst(ROOT / "data" / "cache")
    ag = get_angel()
    spots = mom_spots()
    nse = market_open(t)
    cand = []
    if nse:
        cand += [(s_, INDEX_SPOT[s_]) for s_ in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX")]
    for m_ in ("GOLD", "CRUDEOIL", "NATURALGAS", "COPPER"):
        f_ = (inst.get("mcx_fut") or {}).get(m_)
        if f_:
            cand.append((m_, ("MCX", f_[0])))
    near, ready = [], []
    if nse:
        W = Y27["wl"]
        if W["day"] != day:
            W.update(day=day, ok={})
        eq = inst.get("eq") or {}
        for sy, px in spots.items():
            if sy in Y.INDEX or sy not in eq:
                continue
            D = _daily_cached(sy)
            if D is None or len(D) < 2:
                continue
            ph, pl = float(D["high"].iloc[-1]), float(D["low"].iloc[-1])
            dist = min(abs(px - ph) / ph, abs(px - pl) / pl) * 100
            if dist <= 0.6:
                near.append((dist, sy))
            if sy not in W["ok"]:
                W["ok"][sy] = Y.watchlist_ok(D)[0]
            if W["ok"][sy] and px >= ph * 0.995:
                ready.append(sy)
        near.sort()
        for _, sy in near[:10]:
            cand.append((sy, ("NSE", eq[sy])))
        for sy in ready[:12]:
            if sy not in [c_[0] for c_ in cand]:
                cand.append((sy, ("NSE", eq[sy])))
    Y27["scanned"] = len(cand)
    out, fetches = [], [0]
    n15 = True
    try:
        dn = CR.DFC.get("NIFTY")
        if dn:
            q15 = Y.resample(dn[1], "15min")
            n15 = bool(len(q15) >= 21 and q15["close"].iloc[-1] > Y.ema(q15["close"], 20).iloc[-1])
    except Exception:
        pass
    for sy, u in cand:
        hit = CR.DFC.get(sy)
        fresh = hit and (t - hit[0]).total_seconds() <= 240
        if not fresh and fetches[0] >= 12:
            continue
        if not fresh:
            fetches[0] += 1
        d5 = CR.df_for(ag, u, sy, t)
        if d5 is None or len(d5) < 30:
            continue
        last = str(d5.index[-1])
        if Y27["bars"].get(sy) == last:
            continue                                       # evaluated this bar already
        Y27["bars"][sy] = last
        D = _daily_cached(sy) if sy not in ("GOLD", "CRUDEOIL", "NATURALGAS", "COPPER") else None
        matches = []
        try:
            matches = Y.evaluate(sy, d5, D)
        except Exception as e:
            Y27["err"] = f"{sy}: {e}"[:160]
        if sy in ready or sy in Y27["stages"]:
            try:
                M = Y.stock_ce_stage(sy, D, d5, spots.get(sy), n15, day)
                Y27["stages"][sy] = dict(M, time=hm, spot=spots.get(sy), sym=sy)
                if M.get("stage") == "ENTRY" and not M.get("called"):
                    M["called"] = True
                    a_ = float(Y.atr(d5).iloc[-2])
                    U = float(spots.get(sy) or d5["close"].iloc[-1])
                    st_ = min(float(d5["low"].iloc[-6:].min()), U - 0.8 * a_)
                    matches.append({"side": "CE", "ids": ["STOCK-CE"], "names": ["Stock CE breakout-retest"], "v2": [], "U": U, "stop": st_,
                                    "D": abs(U - st_), "level": M.get("pdh"), "time": hm, "why": M.get("why"), "plan": True})
            except Exception as e:
                Y27["err"] = f"stage {sy}: {e}"[:160]
        for m in matches:
            Y27["hits"].insert(0, dict(m, symbol=sy, at=hm, date=day))
            if budget[0] <= 0:
                continue
            pl = _mod_plan(sy, m["side"], m["U"], m["stop"], m["U"] + (1 if m["side"] == "CE" else -1) * 2 * m["D"])
            budget[0] -= 1
            if not pl:
                continue
            P = Y.premium_plan(pl["entry"], m["D"], pl.get("lot"))
            if P["skip"]:
                Y27["hits"][0]["skip"] = P["skip"]
                continue
            out.append(dict(pl, symbol=sy, side=m["side"], entry=P["entry"], sl=P["sl"], targets=P["targets"],
                            why=f"{' + '.join(m['ids'])} · {', '.join(m['names'])} · {m['why']} · risk ₹{P['risk']:,}"
                                + (f" · V2 ✓ {','.join(m['v2'])}" if m.get("v2") else ""),
                            tag="📈 STOCK CE PLAN" if m.get("plan") else ("🧪 V2 ✓" if m.get("v2") else "🧪 2027")))
    del Y27["hits"][60:]
    Y27["time"] = t.strftime("%H:%M:%S")
    return out


def y27_view():
    from krt import y2027 as Y
    return {"ok": True, "time": Y27["time"], "err": Y27["err"], "scanned": Y27["scanned"],
            "setups": [{"id": k, "side": v[0], "market": v[1], "name": v[2]} for k, v in Y.SETUPS.items()],
            "stages": sorted(Y27["stages"].values(), key=lambda m: ["ENTRY", "RETEST", "CONFIRMED", "READY", "WATCHLIST", "AVOID", "—"].index(m.get("stage", "—")) if m.get("stage", "—") in ["ENTRY", "RETEST", "CONFIRMED", "READY", "WATCHLIST", "AVOID", "—"] else 9),
            "hits": Y27["hits"][:30], "cfg": {k: v for k, v in Y.CFG.items() if k != "mcx_eve"}}


def _mg_k65():
    out = []
    for x in K65.get("list") or []:
        if x.get("take") and x.get("status") == "OPEN" and x.get("token") and x.get("ltp") and x.get("opt_sl"):
            out.append({"symbol": x["symbol"], "side": x["side"], "strike": x.get("strike"), "expiry": x.get("expiry"), "contract": x.get("contract"),
                        "token": x["token"], "exch": x.get("exch"), "lot": x.get("lot"), "entry": x["ltp"], "sl": x["opt_sl"],
                        "targets": [x.get("opt_target")] if x.get("opt_target") else [], "why": f"📘 KRT65 #{x.get('sid')} {x.get('name')} · TAKE",
                        "tag": "🎰 JACKPOT" if "Failed Opening" in str(x.get("name")) else ""})
    return out


def _mg_chart():
    from krt import chartroom as CR
    out = []
    for r in CR.STATE.get("calls_table") or []:
        e_, l_ = float(r.get("entry") or 0), float(r.get("ltp") or 0)
        ok_ = r.get("verdict") == "TAKE" or ((r.get("mscore") or 0) >= 60 and r.get("verdict") != "AVOID")   # v271: 15 methods score 60+ and chart not against
        if ok_ and r.get("token") and l_ and e_ and -3 <= (l_ - e_) / e_ * 100 <= 5 and not r.get("hits") and r.get("status") in ("OPEN", None) \
                and ((r.get("now") or {}).get("k") not in ("LATE", "SKIP", "DONE")):
            out.append({"symbol": r["symbol"], "side": r["side"], "strike": r.get("strike"), "expiry": r.get("expiry"), "contract": r.get("contract"),
                        "token": r["token"], "exch": r.get("exch"), "lot": r.get("lot"), "entry": r["ltp"], "sl": r.get("sl"),
                        "targets": r.get("targets"), "why": f"15 methods {r.get('verdict') or ''} score {r.get('mscore')} · {r.get('source_label') or r.get('source') or ''}",
                        "tag": "🚀 BREAKOUT" if (r.get("mscore") or 0) >= 70 else ""})
    return out


def _mg_radar():
    """v271 Sector Radar AUTO CALL — rebuilt after 01-01 (8 calls 09:20–09:23, all SL, −₹13,036). Every check must pass:
    ① 09:45–14:30 only (no opening-range noise) ② market side: average of all sectors agrees (CE needs ≥ −0.10 %, PE ≤ +0.10 %)
    ③ the stock's OWN sector moves the same way ≥ 0.40 % with ≥ 60 % of its stocks on that side of VWAP
    ④ stock itself ≥ 0.80 % that way, on the right side of VWAP, volume ≥ 1.2× when known ⑤ CE vs PE premium speed WON by the pick's side
    ⑥ setup score ≥ 70 (same score as the 🔥 card) ⑦ 1 lot ≤ ₹20,000 ⑧ premium SL ≥ 12 % (no 2–4 % noise SL). Max 4 a day · 2 open · 2 SL in a row → stop."""
    t = now_ist()
    if not ("09:45" <= t.strftime("%H:%M") <= "14:45"):
        return []
    R = sector_radar_state(wait=0) or {}
    sec = R.get("sectors") or []
    if not sec:
        return []
    mkt = sum(x.get("pct") or 0 for x in sec) / len(sec)
    of = {m["sym"]: S for S in sec for m in (S.get("members") or [])}
    dist = {(x.get("sym"), x.get("side")): x.get("dist") for x in (R.get("distance") or [])}
    out = []
    for c in ((R.get("picks") or {}).get("rows") or []):
        o, B, sd = c.get("opt") or {}, c.get("battle") or {}, c.get("side")
        dn = 1 if sd == "CE" else -1
        S = of.get(c.get("sym")) or {}
        if not (o.get("token") and o.get("premium") and o.get("lot")):
            continue
        if (mkt * dn) < -0.15 or (S.get("pct") or 0) * dn < 0.30:
            continue
        side_n = (S.get("vwap_up") or 0) if sd == "CE" else (S.get("n") or 0) - (S.get("vwap_up") or 0)
        if S.get("n") and side_n / S["n"] < 0.55:
            continue
        if (c.get("pct") or 0) * dn < 0.60 or c.get("above_vwap") != (sd == "CE") or (c.get("vr") and c["vr"] < 1.0):
            continue
        if B.get("win") not in (sd, "EVEN", None):
            continue                                     # opposite side's premium running faster → not this side
        cost = o["premium"] * o["lot"]
        if cost > 20000:
            continue
        sc = 25 * min(1, abs(S.get("pct") or 0) / 1.5) + 15 * min(1, abs(c.get("pct") or 0) / 2) + (15 if c.get("kind") == "RETEST" else 8) \
            + (17 if B.get("win") == sd else 5) + 10
        d_ = dist.get((c.get("sym"), sd))
        sc += 15 if d_ is not None and d_ <= .5 else 8 if d_ is not None and d_ <= 1 else 0
        sc += 5 if (c.get("vr") or 0) >= 1.5 else 0
        if sc < 65:
            continue
        prem = o["premium"]
        out.append({"symbol": c["sym"], "side": sd, "strike": o.get("strike"), "expiry": o.get("expiry"), "contract": o.get("contract"),
                    "token": o["token"], "exch": o.get("exch"), "lot": o.get("lot"), "entry": prem, "sl": min(o.get("p_sl") or prem, prem * 0.88),
                    "targets": [], "score": round(sc),
                    "why": f"score {round(sc)} · market {mkt:+.2f}% · {S.get('sector')} {S.get('pct', 0):+.2f}% ({side_n}/{S.get('n')} VWAP) · "
                           f"{c['sym']} {c.get('pct', 0):+.2f}% · {sd} வேகம் ஜெயிக்குது" + (" · retest hold" if c.get("kind") == "RETEST" else ""),
                    "tag": "🎰 JACKPOT" if sc >= 85 else "🔥 GOOD"})
    out.sort(key=lambda x: -x["score"])
    return out[:3]


def _mg_pat(budget):
    """v271 📐 Patterns AUTO CALL — a daily pattern (or CONFLUENCE BUY CE / PE) whose level the LIVE price crosses today:
    FORMING / BREAKOUT pattern with score ≥ 65 · spot 0–1.2 % beyond the level (fresh, not extended) · 09:45–14:30 ·
    option strike from the pattern stop / target (Patterns trade-plan engine)."""
    t = now_ist()
    if not ("09:45" <= t.strftime("%H:%M") <= "14:30") or budget[0] <= 0:
        return []
    spots = mom_spots()
    cand = []
    for it in PT.get("list") or []:
        sy = it.get("sym")
        px = spots.get(sy)
        if not px:
            continue
        for p in (it.get("all") or [])[:4]:
            if p.get("status") not in ("FORMING", "BREAKOUT") or (p.get("score") or 0) < 65:
                continue
            lv, P = float(p.get("level") or 0), p.get("plan") or {}
            dn = 1 if p.get("side") == "CE" else -1
            mv = (px - lv) / lv * 100 * dn if lv else -1
            if 0 <= mv <= 1.2 and P.get("stop") and P.get("target"):
                cand.append((p.get("score"), sy, p.get("side"), px, P["stop"], P["target"], f"{p.get('name')} level ₹{lv:g} LIVE உடைந்தது ({mv:+.1f}%) · score {p.get('score')}", "🚀 BREAKOUT" if dn > 0 else "🔻 BREAKDOWN"))
    for r in CXS.get("list") or []:
        px = spots.get(r.get("symbol"))
        if not px or not str(r.get("status", "")).startswith("BUY") or (r.get("score") or 0) < 85 or not r.get("targets"):
            continue
        sd = "CE" if r.get("side") in ("CE", "BUY", "BULL") else "PE"
        dn = 1 if sd == "CE" else -1
        mv = (px - float(r["entry"])) / float(r["entry"]) * 100 * dn
        if -0.3 <= mv <= 1.0 and (px - float(r["sl"])) * dn > 0:
            cand.append((r["score"], r["symbol"], sd, px, r["sl"], r["targets"][0], f"CONFLUENCE {' + '.join((r.get('combos') or [])[:2])} · score {r['score']}", "🎰 JACKPOT" if r["score"] >= 95 else "🔥 CONFLUENCE"))
    cand.sort(key=lambda x: -x[0])
    out, seen = [], set()
    for sc, sy, sd, px, st_, tg, why, tag in cand:
        if (sy, sd) in seen or budget[0] <= 0:
            continue
        seen.add((sy, sd))
        pl = _mod_plan(sy, sd, px, st_, tg)
        budget[0] -= 1
        if pl:
            out.append(dict(pl, symbol=sy, side=sd, why=why, tag=tag, score=sc))
    return out


def _mg_mom():
    if time.time() - MODB["mom_t"] < 300:
        return []
    MODB["mom_t"] = time.time()
    M = momentum_state() or {}
    cand = []
    for m in M.get("movers") or []:
        ch = m.get("ch") or {}
        if m.get("tag") or not m.get("token") or not m.get("lot"):
            continue                                         # 2X+ already ran → the table itself says "don't chase"
        if not all((ch.get(k) or -1) > 0 for k in ("1D", "3D")) or (ch.get("1W") is not None and ch["1W"] <= 0):
            continue
        cand.append(m)
    if not cand:
        return []
    Q = opt_quotes([("NFO", m["token"]) for m in cand[:20]])
    out = []
    for m in cand[:20]:
        p = (Q.get(str(m["token"])) or {}).get("ltp")
        if not p or p * m["lot"] > 20000:
            continue
        out.append({"symbol": m["sym"], "side": m["side"], "strike": m.get("strike"), "expiry": m.get("expiry"), "contract": m.get("contract"),
                    "token": m["token"], "exch": "NFO", "lot": m["lot"], "entry": p, "sl": round(p * 0.7, 2),
                    "targets": [round(p * 1.3, 2), round(p * 1.6, 2)], "why": f"premium 1D +{ch.get('1D')}% · 3D +{ch.get('3D')}%"
                    + (f" · 1W +{ch.get('1W')}%" if ch.get("1W") is not None else "") + " · SL premium −30 %", "tag": "🚀 MOMENTUM"})
    return out


def _mg_fnoadv(budget):
    L = FA.get("lists") or {}
    R = FA.get("R") or {}
    keys = ("best", "bigmovers", "confirmed", "ready", "soon", "bear_ready", "bear_conf")
    syms = list(dict.fromkeys(x for k in keys for x in (L.get(k) or [])))[:60]
    if not syms:
        return []
    live = fa_live_all(syms)
    out = []
    for sy in syms:
        lp, st_ = live.get(sy) or {}, (live.get(sy) or {}).get("st") or {}
        s_ = (R.get("stocks") or {}).get(sy) or {}
        P = s_.get("plan") or {}
        if st_.get("state") != "CROSSED" or not P.get("stop") or not P.get("targets") or budget[0] <= 0:
            continue
        side = "PE" if s_.get("side") == "BEAR" else "CE"
        pl = _mod_plan(sy, side, lp["ltp"], P["stop"], P["targets"][0])
        budget[0] -= 1
        if pl:
            out.append(dict(pl, symbol=sy, side=side, why=f"{s_.get('why') or ''} · trigger ₹{P.get('trigger')} LIVE தாண்டியது"[:150],
                            tag="🎰 JACKPOT" if st_.get("jackpot") else "🚀 BREAKOUT"))
    return out


def _mg_intel(budget, day):
    import re as _re
    out = []
    for a in (ict_mem().d.get("alerts") or [])[-200:]:
        if "|ENTRY" not in str(a.get("key")) or not str(a.get("at") or "").startswith(day) or budget[0] <= 0:
            continue
        t_ = str(a.get("text") or "")
        m = _re.search(r"entry ₹([\d,\.]+)–₹([\d,\.]+) · SL ₹([\d,\.]+) · T1 ₹([\d,\.]+)", t_)
        if not m:
            continue
        f_ = [float(v.replace(",", "")) for v in m.groups()]
        side = "CE" if a.get("side") == "BULL" else "PE"
        pl = _mod_plan(a.get("sym"), side, (f_[0] + f_[1]) / 2, f_[2], f_[3])
        budget[0] -= 1
        if pl:
            out.append(dict(pl, symbol=a.get("sym"), side=side, why="ICT ENTRY CONFIRMED · " + t_[:110], tag="🎰 JACKPOT"))
    return out


def _mod_pat_extra():
    """📐 Patterns already keeps its own JACKPOT call book (PJ) — shown in the same table, not recorded twice."""
    from krt.calls import STORE as _S
    day = str(now_ist().date())
    hist = [x for x in (_S.load().get("pat_jackpot") or []) if x.get("date") != day]
    out = []
    for x in hist + list(PJ.get("list") or []):
        if not x.get("entry") or x.get("status") == "NO OPTION":
            continue
        st_ = x.get("status") or "OPEN"
        out.append({"mod": "pat", "name": "📐 Patterns", "date": x.get("date"), "time": x.get("time"), "symbol": x.get("symbol"),
                    "side": x.get("side"), "strike": x.get("strike"), "expiry": x.get("expiry"), "contract": x.get("contract"),
                    "token": x.get("token"), "exch": x.get("exch"), "lot": x.get("lot"), "entry": x.get("entry"), "sl": x.get("sl"),
                    "sl0": x.get("sl0") or x.get("sl"), "targets": x.get("targets") or [], "ltp": x.get("exit") or x.get("ltp") or x.get("entry"),
                    "status": "OPEN" if st_ in ("OPEN", "T1 HIT") else st_, "pnl": x.get("pnl") or 0, "why": x.get("why") or x.get("pattern") or "",
                    "tag": "🎰 JACKPOT", "exit_time": x.get("exit_time")})
    return out


def mod_tick():
    """one pass: gather each module's live setups → record new paper calls → track open ones on live quotes → save."""
    from krt import modcalls as MC
    t = now_ist()
    day, hm = str(t.date()), t.strftime("%H:%M")
    book = _modbook()
    nse = market_open(t)
    try:
        from krt import commodity as CM
        mcx = CM.mcx_open(t)
    except Exception:
        mcx = False
    if not nse and not mcx:
        return
    budget = [6]                                            # max 6 new option-chain plans a pass (quote lane stays free)
    for mod, fn in (("mannan", lambda: _mg_mannan() + _mg_k65()), ("chart", _mg_chart), ("radar", _mg_radar), ("mom", _mg_mom),
                    ("intel", lambda: _mg_intel(budget, day)), ("fnoadv", lambda: _mg_fnoadv(budget)), ("pat", lambda: _mg_pat(budget)),
                    ("cc", _mg_cc), ("jv", _mg_jv), ("y27", lambda: _mg_y27(budget))):
        if not nse and mod not in ("mannan", "chart", "y27"):
            continue
        try:
            MC.record(book, mod, fn(), day, hm)
        except Exception as e:
            MODB["err"] = f"{mod}: {e}"[:160]
            traceback.print_exc()
    op = [x for x in book["list"] if x["status"] in MC.OPEN]
    try:                                                  # v273: keep 5-min candles warm for open calls (timeframe colours) — max 4 fetches a pass
        from krt import chartroom as CR
        from krt.instruments import load as load_inst
        inst_, n_ = load_inst(ROOT / "data" / "cache"), 0
        for x in op:
            h_ = CR.DFC.get(x["symbol"])
            if h_ and (t - h_[0]).total_seconds() <= 300:
                continue
            u_ = CR._underlying(inst_, {"symbol": x["symbol"], "exch": x.get("exch")})
            if u_ and n_ < 4:
                n_ += 1
                CR.df_for(get_angel(), u_, x["symbol"], t)
    except Exception:
        pass
    Q = {}
    for i in range(0, len(op), 50):
        for tk, q in (opt_quotes([(x.get("exch") or "NFO", x["token"]) for x in op[i:i + 50]]) or {}).items():
            if q.get("ltp"):
                Q[str(tk)] = q["ltp"]
    MC.track(book, Q, day, hm)
    MC.prune(book, str((t - pd.Timedelta(days=MC.CFG["keep_days"])).date()))
    MODB["list"] = book["list"]
    MODB["time"] = t.strftime("%H:%M:%S")
    try:
        from krt.calls import STORE as _S
        _S.load()["mod_calls"] = MODB["list"]
        _S.dirty = True
    except Exception:
        pass


def mod_loop():
    time.sleep(120)
    while True:
        try:
            mod_tick()
        except Exception as e:
            MODB["err"] = str(e)[:160]
            traceback.print_exc()
        time.sleep(60)


def _mod_news_extra():
    from krt.calls import STORE as _S
    day = str(now_ist().date())
    L = [x for x in (_S.load().get("news_calls") or []) if x.get("date") != day] + list(NEWSC.get("list") or [] if NEWSC.get("day") == day else [])
    return [{"mod": "news", "name": "📰 News Intelligence", "date": x.get("date"), "time": x.get("time"), "symbol": x.get("symbol"), "side": x.get("side"),
             "strike": x.get("strike"), "expiry": x.get("expiry"), "contract": x.get("contract"), "token": x.get("token"), "exch": x.get("exch"),
             "lot": x.get("lot"), "entry": x.get("entry"), "sl": x.get("sl"), "sl0": x.get("sl"), "targets": x.get("targets") or [],
             "ltp": x.get("ltp"), "status": x.get("status") if x.get("status") in ("OPEN", "T1 HIT") else (x.get("status") or "OPEN"),
             "pnl": x.get("pnl") or 0, "why": f"{x.get('tag') or ''} · {x.get('n')}/5 · {str(x.get('head') or '')[:80]}",
             "tag": "🎰 BEST" if x.get("best") else "", "exit_time": x.get("exit_time")} for x in L if x.get("entry")]


def mod_view():
    from krt import modcalls as MC
    V = MC.view(_modbook(), str(now_ist().date()), _mod_pat_extra() + _mod_news_extra() + _mod_hold_extra())
    try:                                                  # v273: 5m · 15m · 1h · 1D candle colour for every call (cached candles, no new fetch here)
        from krt import chartroom as CR, y2027 as Y
        TF = {}
        for m in V["modules"]:
            for x in m["today"]:
                sy = x.get("symbol")
                if sy not in TF:
                    h_ = CR.DFC.get(sy)
                    TF[sy] = Y.tf_colors(h_[1]) if h_ else {}
                x["tf"] = TF[sy]
        for x in V.get("top") or []:
            x["tf"] = TF.get(x.get("symbol")) or {}
    except Exception:
        traceback.print_exc()
    V.update(time=MODB.get("time"), err=MODB.get("err"))
    return V


def mod_rows():
    from krt import modcalls as MC
    return MC.book_rows(_modbook(), _mod_pat_extra())          # 📰 news calls already have their own History P/L box


def news_calls_rows():
    """call-book shape for History P/L boxes."""
    from krt.calls import STORE as _S
    return [{"source": "📰 News Intelligence", "kind": "NEWSI", "date": x["date"], "time": x["time"], "symbol": x["symbol"], "strike": x.get("strike"),
             "side": x["side"], "entry": x["entry"], "sl": x.get("sl"), "targets": x.get("targets"), "lot": x.get("lot"),
             "status": "OPEN" if x["status"] in ("OPEN", "T1 HIT") else x["status"], "pnl_lot": x.get("pnl") or 0}
            for x in (_S.load().get("news_calls") or []) if x.get("entry")]


def pat_option_plan(sym, side, spot, stop, target, level=None, status=None, expiry=None, strike=None, near=False):
    """📐 v178 trade-plan panel: expiries + strikes around ATM with live premium, delta (model), lot, 1-lot risk; the chosen strike gets
    entry zone · SL · T1–T3 from the underlying plan × delta. Decision = READY TO BUY only when the pattern has TRIGGERED, price is
    near the level and 1-lot risk ≤ ₹2,500."""
    import krt.instruments as INS
    from krt import command as CMD
    inst = load_inst(ROOT / "data" / "cache")
    sym = str(sym).upper()
    side = "PE" if str(side).upper() == "PE" else "CE"
    spot, stop, target = float(spot), float(stop), float(target)
    mrows = (inst.get("mcx_opt") or {}).get(sym)
    if mrows:                                          # v182: MCX options too (intraday commodity patterns)
        exps = sorted({r[2] for r in mrows if str(r[2]) >= str(now_ist().date())})[:4]
    else:
        exps = [e for e in ((CMD.expiries(inst, sym) or [[]])[0] or []) if str(e) >= str(now_ist().date())][:4]
    if not exps:
        return {"ok": False, "msg": "no option contracts for " + sym}
    if expiry not in exps:
        today = now_ist().date()
        expiry = exps[0] if near else next((e for e in exps if (pd.Timestamp(e).date() - today).days >= 20), exps[-1])
    rows = ([r for r in mrows if r[2] == expiry and r[4] == side] if mrows else
            [r for r in (inst.get("opts") or {}).get(sym, []) if r[2] == expiry and r[4] == side and (sym in INS.INDEX_OPT_EXCH or r[6] == "NFO")])
    rows.sort(key=lambda r: float(r[3]))
    if not rows:
        return {"ok": False, "msg": f"no {side} strikes for {expiry}"}
    k0 = min(range(len(rows)), key=lambda i: abs(float(rows[i][3]) - spot))
    pick = rows[max(0, k0 - 4):k0 + 5]
    Q = opt_quotes([(r[6] if len(r) > 6 else "NFO", str(r[0])) for r in pick], force=True)
    R_ul = abs(spot - stop)
    reach = abs(target - spot)
    now = now_ist()
    out = []
    for r in pick:
        q = Q.get(str(r[0])) or {}
        lt = q.get("ltp")
        k = float(r[3])
        row = {"strike": k, "token": str(r[0]), "exch": r[6] if len(r) > 6 else "NFO", "contract": r[1], "lot": int(r[5]), "ltp": lt,
               "atm": r is rows[k0], "itm": (k < spot) if side == "CE" else (k > spot)}
        if lt:
            gk = {}
            try:
                gk = CMD._greeks(lt, spot, k, expiry, side, now) or {}
            except Exception:
                gk = {}
            dl = abs(gk.get("delta") or (0.5 if row["atm"] else 0.62 if row["itm"] else 0.38))
            sl = round(max(lt - dl * R_ul, lt * 0.5), 2)
            T = [round(lt + dl * R_ul, 2), round(lt + 2 * dl * R_ul, 2), round(lt + max(3 * R_ul, reach) * dl, 2)]
            risk = round((lt * 1.02 - sl) * row["lot"])
            spr = round((q["ask"] - q["bid"]) / ((q["ask"] + q["bid"]) / 2) * 100, 2) if q.get("bid") and q.get("ask") else None
            row.update(delta=round(dl, 2), iv=gk.get("iv"), theta=gk.get("theta"), sl=sl, targets=T, risk=risk, spread=spr, oi=q.get("oi"),
                       zone=[round(lt * 0.98, 2), round(lt * 1.02, 2)], rr=round((T[1] - lt * 1.02) / max(0.01, lt * 1.02 - sl), 2),
                       ok=risk <= 2500 and (spr is None or spr <= 3))
        out.append(row)
    sel = None
    if strike is not None:
        sel = next((x for x in out if abs(x["strike"] - float(strike)) < 1e-6), None)
    if sel is None:
        ok = [x for x in out if x.get("ok")]
        from krt.fullscan import BUDGET as _BG                  # v266: 1-lot cost ≤ ₹18k, else ≤ ₹20k (nearest to spot)
        cost = lambda x: (x.get("ltp") or 0) * (x.get("lot") or 0)
        fit = [x for x in ok if 0 < cost(x) <= _BG[0]] or [x for x in ok if 0 < cost(x) <= _BG[1]]
        sel = min(fit or ok, key=lambda x: abs(x["strike"] - spot)) if ok else next((x for x in out if x["atm"]), out[0])
        if sel and cost(sel) > _BG[1]:
            sel = dict(sel, budget_note=f"⚠ 1 lot ₹{cost(sel):,.0f} > ₹{_BG[1]:,}")
    lvl = float(level) if level else None
    if not sel.get("ltp"):
        dec, why = "NO QUOTE", "இந்த strike-க்கு live price இல்லை — வேற strike பாருங்க"
    elif status == "FORMING":
        dec, why = "WAIT", f"pattern இன்னும் trigger ஆகல — daily close {'மேல' if side == 'CE' else 'கீழ'} ₹{lvl:,.2f} வந்த பிறகு தான் entry"
    elif status == "EXTENDED" or (lvl and abs(spot / lvl - 1) > 0.03):
        dec, why = "WAIT FOR PULLBACK", f"price level-லிருந்து தூரமா இருக்கு — ₹{lvl:,.2f} அருகில் retest வந்தா மட்டும்"
    elif not sel.get("ok"):
        dec, why = "RISK TOO BIG", f"1 lot risk ₹{sel.get('risk'):,} > ₹2,500 — தூர OTM strike அல்லது skip"
    else:
        dec, why = "READY TO BUY", f"triggered · entry ₹{sel['zone'][0]}–₹{sel['zone'][1]} · SL ₹{sel['sl']} · 1-lot risk ₹{sel['risk']:,}"
    return {"ok": True, "sym": sym, "side": side, "spot": spot, "expiries": exps, "expiry": expiry, "strikes": out, "sel": sel,
            "decision": dec, "why": why, "rule": "premium SL / targets = underlying stop / measured move × delta (model IV) · worst entry +2 % · "
                                                 "₹2,500 1-lot risk · paper first — not a promise"}


# ═══════════════ v186 🕸 HISTORICAL INTELLIGENCE V3 · 🚀 RISING SETUPS · 📰 NEWS INTELLIGENCE ═══════════════
HIX = {"d": {}, "card": {}, "optc": {}, "rise": {"time": None, "best": [], "watch": [], "checked": 0, "sectors": [], "note": None},
       "busy": False}
INDEX4 = ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX")


FA = {"R": None, "lists": None, "t": 0, "busy": False, "done": 0, "total": 0, "err": None, "built": None, "day": None, "lock": threading.Lock()}


FA_FILE = ROOT / "data" / "cache" / "fa_result.pkl"


def _fa_hist(sym, inst):
    """v210 fast: the 5-year pickle is kept (any age) and only the MISSING days are fetched (1 small Angel call) — a daily rebuild no
    longer re-downloads 5 years × 218 stocks. No pickle yet → the normal 5-year fetch (first time only)."""
    fp = ROOT / "data" / "cache" / "h5y" / f"{re.sub(r'[^A-Z0-9&-]', '_', sym)}.pkl"
    df = None
    try:
        if fp.exists():
            df = pd.read_pickle(fp)
    except Exception:
        df = None
    if df is None or len(df) < 120:
        d_, _ = hist_daily(sym)
        return d_, True
    last = pd.Timestamp(df.index[-1]).normalize()
    sess = pd.Timestamp(_hd_session_day(now_ist())).normalize()
    if last >= sess or not angel_configured():
        return df, False
    tok = (inst.get("eq") or {}).get(sym)
    if sym == "NIFTY":
        from krt.instruments import INDEX_SPOT
        ex, tok = INDEX_SPOT["NIFTY"]
    else:
        ex = "NSE"
    if not tok:
        return df, False
    try:
        t0 = now_ist().tz_localize(None)
        new = get_angel().candles(ex, tok, "ONE_DAY", last - pd.Timedelta(days=7), t0)
        if new is not None and len(new):
            if t0.hour * 60 + t0.minute < 15 * 60 + 35:
                new = new[pd.to_datetime(new.index).normalize() < t0.normalize()]     # only CLOSED days
            df = pd.concat([df, new[df.columns.intersection(new.columns)]])
            df = df[~df.index.duplicated(keep="last")].sort_index()
            df.to_pickle(fp)
    except Exception:
        traceback.print_exc()
    return df, True


def fa_build(force=False):
    """v209 🚀 F&O Advanced Level — every F&O stock's ~5-year daily (hist_daily, cached a session) → krt.fnoadv.analyse.
    Runs once a day after the close (and on start if nothing is built). Angel fetches are throttled (≥ 0.5 s apart) so live scans
    are not starved. Read-only; no calls / orders are created."""
    from krt import fnoadv as FAm
    from krt.money import SECTOR as _SEC
    if FA["busy"] or not FA["lock"].acquire(blocking=False):
        return
    try:
        FA.update(busy=True, err=None, done=0)
        inst = load_inst(ROOT / "data" / "cache")
        syms = sorted(n for n in (inst.get("fno") or []) if n in (inst.get("eq") or {}) and n not in INDEX4 and n not in WT_IDX)
        FA["total"] = len(syms)
        D = {}

        def _fa_wait():
            """v229: never fight the live scans — wait out market hours, the hourly budget and any Angel candle pause."""
            while True:
                ag_ = get_angel()
                if _mkt_hours():
                    FA["stage"] = "⏸ Market நேரம் — 15:45-க்கு அப்புறம் தொடரும்"
                    time.sleep(60)
                elif not _bg_heavy_ok():
                    FA["stage"] = "⏸ Angel மணிநேர limit பக்கம் — காத்திருக்கு"
                    time.sleep(30)
                elif ag_.paused("candle"):
                    FA["stage"] = f"⏸ Angel candle pause {ag_.paused('candle')} s — காத்திருக்கு"
                    time.sleep(min(30, max(2, ag_.paused("candle"))))
                else:
                    FA["stage"] = ""
                    return

        def _fa_one(s_):
            called = False
            _fa_wait()
            try:
                df, called = _fa_hist(s_, inst)
                if df is not None and len(df) >= 260:
                    D[s_] = df
            except Exception:
                pass
            if called:
                time.sleep(0.35)
        for s_ in syms:
            _fa_one(s_)
            FA["done"] += 1
        miss = [s_ for s_ in syms if s_ not in D]
        if miss:                                             # v229: one retry pass for the ones Angel refused / timed out
            FA["stage"] = f"🔁 retry {len(miss)}"
            time.sleep(20)
            for s_ in miss:
                _fa_one(s_)
        FA["stage"] = ""
        FA["missing"] = [s_ for s_ in syms if s_ not in D]
        nif, _ = _fa_hist("NIFTY", inst)
        sec = dict(SEC_EXTRA)
        sec.update(_SEC)
        R = FAm.analyse(D, nif, sec)
        FA.update(R=R, lists=FAm.lists(R), built=now_ist().strftime("%Y-%m-%d %H:%M"), day=str(now_ist().date()), t=time.time())
        try:                                              # v220: + GitHub copy (without the big pattern library)
            from krt.store import Store
            st_ = Store("fnoadv.json", default={}, min_gap=0)
            st_.load()
            st_.data = {"R": _py({k: v for k, v in R.items() if k != "lib"}), "built": FA["built"], "day": FA["day"]}
            st_.dirty = True
            st_.save(force=True)
        except Exception:
            traceback.print_exc()
        try:                                              # v210: saved → after a restart the tab opens instantly
            import pickle
            FA_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(FA_FILE, "wb") as f_:
                pickle.dump({"R": R, "built": FA["built"], "day": FA["day"]}, f_)
        except Exception:
            traceback.print_exc()
    except Exception as e:
        FA["err"] = f"{type(e).__name__}: {str(e)[:120]}"
        traceback.print_exc()
    finally:
        FA["busy"] = False
        FA["lock"].release()


def fa_restore():
    try:
        import pickle
        from krt import fnoadv as FAm
        if FA["R"] is None and FA_FILE.exists():
            with open(FA_FILE, "rb") as f_:
                j = pickle.load(f_)
            FA.update(R=j["R"], lists=FAm.lists(j["R"]), built=j.get("built"), day=j.get("day"))
        if FA["R"] is None:                                # v220: disk wiped by a deploy → GitHub copy
            from krt.store import Store
            st_ = Store("fnoadv.json", default={}, min_gap=0)
            j = st_.load() or {}
            if j.get("R") and (j["R"].get("stocks")):
                R = dict(j["R"], lib=[])
                FA.update(R=R, lists=FAm.lists(R), built=j.get("built"), day=j.get("day"))
    except Exception:
        traceback.print_exc()


def _py(o):
    """numpy / pandas → plain JSON types (for the GitHub copies)."""
    import math as _m
    if isinstance(o, dict):
        return {str(k): _py(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_py(v) for v in o]
    if isinstance(o, np.ndarray):
        return [_py(v) for v in o.tolist()]
    if isinstance(o, np.generic):
        o = o.item()
    if isinstance(o, float) and (_m.isnan(o) or _m.isinf(o)):
        return None
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o


def _mkt_hours(t=None):
    t = t or now_ist()
    hm = t.strftime("%H:%M")
    return t.weekday() < 5 and "09:00" <= hm <= "15:35"


def _angel_hour():
    try:
        return ANGEL.hour_used() if ANGEL is not None and hasattr(ANGEL, "hour_used") else 0
    except Exception:
        return 0


def _bg_heavy_ok(t=None):
    """v219: may a heavy background builder (F&O Advanced / holding fetch) use Angel now? Not when the hour budget is getting used up."""
    return _angel_hour() < 3000


def _core_ready():
    """v215: live essentials done? (deep scan result + market-behaviour memory) — heavy background builders wait for these."""
    try:
        from krt import behaviour as BH
        mem = BH.M.get("built") is not None
    except Exception:
        mem = True
    return bool(STATE.get("full")) and not STATE.get("full_running") and mem


def fa_loop():
    fa_restore()                                       # v210: last build shown at once
    time.sleep(240)                                    # let the morning / start-up scans go first
    while True:
        try:
            t = now_ist()
            hm = t.strftime("%H:%M")
            stale = FA["R"] is None or (FA["day"] != str(t.date()) and (hm >= "15:45" or t.weekday() >= 5 or hm < "09:00"))
            if _mkt_hours(t):
                stale = False                          # v215: market hours = live scans first; build after 15:45 (or 🔄 Rebuild)
            if angel_configured() and stale:
                fa_build()
        except Exception:
            traceback.print_exc()
        time.sleep(600)


def _fa_row(s):
    return {k: v for k, v in s.items() if k not in ("vec", "acc_parts")}


def _fa_live(sym):
    """v230 live price for F&O Advanced (same feeds as Rising / movers — no extra Angel call).
    market hours → the live tick (≤ 35 s) · after the close → today's last quote · nothing today → None (card shows the daily close)."""
    now = FF.clock()
    try:
        from krt.pulse import LIVE
        rows, _ = LIVE.view(now)
        r = rows.get(sym)
        if r and r.get("ltp"):
            return {"ltp": float(r["ltp"]), "pct": r.get("pct"), "high": r.get("high") or None, "low": r.get("low") or None,
                    "t": r.get("stamp"), "live": bool(market_open(now)), "asof": str(now.date())}
    except Exception:
        pass
    try:
        from krt import fullscan as FSm
        ts, book = FSm.C.get("rising_spot") or (FSm.C.get("live_q_t"), FSm.C.get("live_q"))
        v = (book or {}).get(sym)
        if (isinstance(v,dict) and FF.price(v.get("ltp")) and ts and str(ts)[:10]==str(now.date())
                and FF.recent(ts,now,35 if market_open(now) else 900)):
            return {"ltp": float(v["ltp"]), "pct": v.get("pct"), "high": v.get("high"), "low": v.get("low"), "open":v.get("open"),
                    "t": str(ts)[11:19], "live": bool(market_open(now)), "asof":str(now.date())}
    except Exception:
        pass
    return None


def _fa_live_state(s, lp):
    """where the LIVE price sits against the daily plan (the plan itself is from the last closed candle)."""
    if not lp or not lp.get("ltp"):
        return None
    P, px, bear = s.get("plan") or {}, float(lp["ltp"]), s.get("side") == "BEAR"
    trig, stop = P.get("trigger"), P.get("stop")
    out = {"dist": round((trig / px - 1) * 100, 2) if trig else None}
    if trig and stop:
        if not bear and px >= trig:
            out.update(state="CROSSED", text=f"🚀 LIVE — trigger ₹{trig:,.2f} தாண்டிடுச்சு (daily close confirm வேணும்)")
        elif bear and px <= trig:
            out.update(state="CROSSED", text=f"🔻 LIVE — trigger ₹{trig:,.2f}-க்கு கீழ (daily close confirm வேணும்)")
        elif (not bear and px <= stop) or (bear and px >= stop):
            out.update(state="STOP", text=f"🛑 LIVE — stop ₹{stop:,.2f} உடைஞ்சது · setup weak")
        else:
            out.update(state="WAIT", text=f"⏳ trigger-க்கு இன்னும் {abs(out['dist']):.1f}%")
    if s.get("jackpot") and out.get("state") == "CROSSED":
        out["jackpot"] = "🎰 JACKPOT MOVE — LIVE-ஆ trigger தாண்டுது"
    elif s.get("jackpot") and out.get("state") == "WAIT" and abs(out.get("dist") or 99) <= 1.5:
        out["jackpot"] = f"🎰 JACKPOT MOVE POSSIBLE — trigger ₹{trig:,.2f} பக்கம் ({abs(out['dist']):.1f}%)"
    return out


FAQ = {}            # v232: sym → (monotonic, live row) — Angel LTP quotes for F&O Advanced when the live feeds have nothing


def _fa_quote_fill(syms):
    """v232 latest LTP straight from Angel (getMarketData FULL, 50 per call, quote lane — not the candle lane).
    market hours: 20 s cache · after the close: 10 min (the LTP is then today's closing trade). Never raises."""
    out, need, mono = {}, [], time.monotonic()
    current = FF.clock()
    market = market_open(current)
    ttl = 20 if market else 600
    for k in syms:
        h = FAQ.get(k)
        if (h and mono-h[0]<ttl and h[1].get("asof")==str(current.date())
                and h[1].get("live")==market and (not market or FF.recent(h[1].get("stamp"),current,35))):
            out[k] = dict(h[1])
        else:
            need.append(k)
    if not need or not angel_configured():
        return out
    try:
        ag = get_angel()
        if hasattr(ag, "paused") and ag.paused("quote"):
            return out
        from krt.instruments import load as load_inst
        eq = (load_inst(ROOT / "data" / "cache").get("eq") or {})
        tok = {str(eq[k]): k for k in need if eq.get(k)}
        if not tok:
            return out
        qs = ag.quotes({"NSE": list(tok)[:150]}) or {}
        current=FF.clock()
        live=market_open(current)
        for t, k in tok.items():
            q = qs.get(t) or {}
            ts=PULSE.feed_time(q,current,35 if live else 86400)
            if (not FF.price(q.get("ltp")) or ts is None or q.get("exchange") not in (None,"NSE")
                    or str(q.get("symbolToken",t))!=t):
                continue
            row = {"ltp": float(q["ltp"]), "pct": q.get("percentChange"), "high": q.get("high"), "low": q.get("low"), "open": q.get("open"),
                   "t":ts.strftime("%H:%M:%S"), "stamp":str(ts),"asof":str(ts.date()),"live":bool(live),"src":"quote"}
            FAQ[k] = (mono, row)
            out[k] = dict(row)
    except Exception:
        pass
    return out


def fa_live_all(syms):
    out = {}
    syms = list(syms)
    miss = [k for k in syms if not _fa_live(k)]
    qf = _fa_quote_fill(miss) if miss else {}
    for k in syms:
        lp = _fa_live(k) or qf.get(k)
        if lp:
            s_ = (FA.get("R") or {}).get("stocks", {}).get(k)
            if s_:
                lp["st"] = _fa_live_state(s_, lp)
            out[k] = lp
    return out


def fa_view():
    from krt import fnoadv as FAm
    if FA["R"] is None:
        fa_restore()
    R = FA["R"]
    base = {"busy": FA["busy"], "done": FA["done"], "total": FA["total"], "built": FA["built"], "err": FA["err"],
            "stage": FA.get("stage") or "",
            "wait": (None if FA["R"] is not None or FA["busy"] or not _mkt_hours() else
                     "Market நேரம் — live scans வேகமா இருக்க இந்த build 15:45-க்கு அப்புறம் தானா ஓடும் (🔄 Rebuild-ம் market நேரத்துல ஓடாது)"),
            "sections": FAm.SECTIONS, "missing": ["Fundamentals (sales / profit / ROE …)", "Delivery %", "FII / DII / MF / promoter holdings",
                                                   "Bulk / block deals, insider trades", "Futures rollover / basis history", "IV rank history",
                                                   "ML model zoo (XGBoost / LSTM …)", "4h / 1h multi-timeframe (daily-based only here)", "F&O ban list"]}
    if not R:
        return base
    L = FA["lists"] or {}
    used = {x for v in L.values() for x in v}
    bt = sorted(({"name": k, **v} for k, v in R["bt"].items()), key=lambda r: -(r["lift"] or 0))
    return {**base, "lists": L, "stocks": {k: _fa_row(R["stocks"][k]) for k in used if k in R["stocks"]}, "bt": bt, "base_rate": R["base_rate"],
            "live": fa_live_all([k for k in used if k in R["stocks"]]), "market_open": market_open(now_ist()),
            "breadth": R["breadth"], "sectors": R["sectors"], "n": len(R["stocks"]), "errors": R["errors"][:5],
            "all": sorted(R["stocks"])}


def fa_stock(sym, R=None, df=None, option=True):
    from krt import fnoadv as FAm
    R = R if R is not None else FA["R"]
    sym = str(sym or "").upper()
    if not R or sym not in R["stocks"]:
        return {"ok": False, "msg": "இந்த stock இன்னும் build ஆகல (list-ல இருக்கா? build முடிஞ்சதா?)"}
    s = R["stocks"][sym]
    if df is None:
        df, _ = hist_daily(sym)
    if df is None or len(df) < 60:                     # v253: Angel candle lane busy / new listing → clear message, not a TypeError
        return {"ok": False, "msg": f"{sym}: daily candles இப்போ Angel-இலிருந்து கிடைக்கல (market நேரத்தில் candle limit busy / புதிய stock). "
                                    "Card-ல் உள்ள plan சரியானது — விவரம் சில நிமிஷம் கழித்து அல்லது 15:45-க்கு பிறகு திறக்கும்.",
                "stock": _fa_row(s), "live": _fa_live(sym)}
    d = FAm.frame(df)
    tail = d.iloc[-500:]
    bars = [[str(i.date()), round(float(r.open), 2), round(float(r.high), 2), round(float(r.low), 2), round(float(r.close), 2), float(r.volume)]
            for i, r in tail.iterrows()]
    lv = FAm.levels(d)
    strike = None
    try:
        if not option:
            raise StopIteration
        P = s["plan"]
        sd = "PE" if s["side"] == "BEAR" else "CE"
        px_ = float((_fa_live(sym) or _fa_quote_fill([sym]).get(sym) or {}).get("ltp") or s["close"])          # v230: strike from the LIVE price, not yesterday's close
        pl = pat_option_plan(sym, sd, px_, float(P["stop"]), float(P["targets"][0]), near=False)
        o = (pl or {}).get("sel") or {}
        if o.get("strike"):
            strike = {"side": sd, "strike": o.get("strike"), "expiry": pl.get("expiry"), "ltp": o.get("ltp"), "lot": o.get("lot"),
                      "sl": o.get("sl"), "targets": o.get("targets"), "risk": o.get("risk"), "ok": o.get("ok"), "delta": o.get("delta"),
                      "why": "next-month expiry (swing) · ATM / 1-strike ITM · premium SL & targets from the stock plan × delta"}
    except StopIteration:
        strike = None
    except Exception as e:
        strike = {"err": f"{type(e).__name__}: {str(e)[:80]}"}
    st_ = FAm.story(d, s)
    sm_ = FAm.smc(d)
    lp_ = _fa_live(sym) or _fa_quote_fill([sym]).get(sym)
    if lp_:
        lp_["st"] = _fa_live_state(s, lp_)
    return {"ok": True, "live": lp_, "stock": _fa_row(s), "trend": FAm.trendlines(d), "strike": strike, "story": st_, "smc": sm_, "monitor": FAm.monitor(d, st_, sm_), "acc_parts": s.get("acc_parts"), "projection": FAm.projection(d),
            "match": FAm.match(s.get("vec"), [x for x in (R.get("lib") or []) if x[0] != sym]),
            "bt_today": {k: (R.get("bt") or {}).get(k) for k in list(s.get("recent") or {})}, "bars": bars, "res": lv[0], "sup": lv[1],
            "ema": {"ema20": [round(float(x), 2) for x in tail["ema20"]], "ema50": [round(float(x), 2) for x in tail["ema50"]]},
            "marks": [[str(i.date()), k] for k in (s.get("proven_recent") or list(s["recent"]))[:2] for i in [pd.Timestamp(s["recent"].get(k, s["date"]))]]}


STK = {"R": None, "lists": None, "busy": False, "done": 0, "total": 0, "stage": "", "err": None, "built": None, "day": None, "meta": None,
       "lock": threading.Lock()}
STK_DIR = ROOT / "data" / "cache" / "stk"
STK_FILE = ROOT / "data" / "cache" / "stk_result.pkl"
STK_CFG = {"min_price": 50.0, "min_turnover_cr": 3.0, "pre_turnover_cr": 2.0, "years": 2.1, "gap": 0.0, "publish_every": 100,
           "skip": ("BEES", "ETF", "LIQUID", "NIFTY", "SENSEX", "GILT", "-RE", "IETF")}
STK_META_URLS = [("https://www.niftyindices.com/IndexConstituent/ind_niftytotalmarket_list.csv", "NIFTY TOTAL MARKET"),
                 ("https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv", "NIFTY 500"),
                 ("https://www.niftyindices.com/IndexConstituent/ind_niftymicrocap250_list.csv", "NIFTY MICROCAP 250")]


def stk_meta():
    """company name + INDUSTRY + index membership from NSE index constituent lists (cached 7 days). Index membership is the
    "worthy company" proxy (size + liquidity screens of NSE) — the terminal has no fundamentals feed."""
    fp = ROOT / "data" / "cache" / "stk_meta.json"
    try:
        if fp.exists() and time.time() - fp.stat().st_mtime < 7 * 86400:
            return json.loads(fp.read_text())
    except Exception:
        pass
    import csv
    import io
    import requests
    out = {}
    for url, tag in STK_META_URLS:
        try:
            r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.niftyindices.com/"})
            if r.status_code != 200:
                continue
            for row in csv.DictReader(io.StringIO(r.text)):
                sy = (row.get("Symbol") or "").strip().upper()
                if sy:
                    m = out.setdefault(sy, {"name": (row.get("Company Name") or "").strip(), "industry": (row.get("Industry") or "").strip(), "idx": []})
                    if tag not in m["idx"]:
                        m["idx"].append(tag)
        except Exception:
            continue
    if out:
        try:
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(json.dumps(out))
        except Exception:
            pass
    return out


def _stk_hist(sym, tok, q=None):
    """3-year daily per stock, cached as a pickle. Missing days: today's FULL quote after the close → one candle (no extra call);
    a longer gap → one small candle call."""
    fp = STK_DIR / f"{re.sub(r'[^A-Z0-9&-]', '_', sym)}.pkl"
    df = None
    try:
        if fp.exists():
            df = pd.read_pickle(fp)
    except Exception:
        df = None
    t0 = now_ist().tz_localize(None)
    sess = pd.Timestamp(_hd_session_day(now_ist())).normalize()
    called = False
    if df is None or len(df) < 60:
        df = get_angel().candles("NSE", tok, "ONE_DAY", t0 - pd.Timedelta(days=int(365 * STK_CFG["years"]) + 10), t0)
        called = True
    else:
        last = pd.Timestamp(df.index[-1]).normalize()
        if last < sess:
            after_close = t0.hour * 60 + t0.minute >= 15 * 60 + 40 and t0.normalize() == sess
            if q and after_close and (sess - last).days <= 4 and q.get("open") and q.get("ltp"):
                row = pd.DataFrame({"open": [float(q["open"])], "high": [float(q["high"])], "low": [float(q["low"])], "close": [float(q["ltp"])],
                                    "volume": [float(q.get("tradeVolume") or 0)]}, index=[sess])
                df = pd.concat([df, row])
            else:
                new = get_angel().candles("NSE", tok, "ONE_DAY", last - pd.Timedelta(days=5), t0)
                called = True
                if new is not None and len(new):
                    if t0.hour * 60 + t0.minute < 15 * 60 + 35:
                        new = new[pd.to_datetime(new.index).normalize() < t0.normalize()]
                    df = pd.concat([df, new[df.columns.intersection(new.columns)]])
    if df is not None and len(df):
        df = df[~df.index.duplicated(keep="last")].sort_index()
        try:
            STK_DIR.mkdir(parents=True, exist_ok=True)
            df.to_pickle(fp)
        except Exception:
            pass
    return df, called


def stk_build():
    """v211 📈 STOCKS (holding) — every NSE stock Angel lists → no penny (≥ ₹50) → liquid (50-day turnover ≥ ₹3 Cr) → 3-year daily →
    krt.fnoadv in HOLDING mode (60-session backtest, +30 % before −12 %, pre-move study on +50 % moves). No alerts, no notifications."""
    from krt import fnoadv as FAm
    if STK["busy"] or not STK["lock"].acquire(blocking=False):
        return
    try:
        STK.update(busy=True, err=None, done=0, stage="universe")
        inst = load_inst(ROOT / "data" / "cache")
        eq = inst.get("eq") or {}
        meta = stk_meta()
        STK["meta"] = meta
        names = [n for n in eq if not any(x in n for x in STK_CFG["skip"]) and n not in WT_IDX and n.isascii()]
        qs = get_angel().quotes({"NSE": [eq[n] for n in names]})                         # 50 per call
        pre = []
        for n in names:
            q = qs.get(str(eq[n])) or {}
            ltp, vol = float(q.get("ltp") or 0), float(q.get("tradeVolume") or 0)
            if ltp >= STK_CFG["min_price"] and (ltp * vol / 1e7 >= STK_CFG["pre_turnover_cr"] or n in meta):
                pre.append((n, q))
        # index companies first (most useful), then the rest by today's turnover → the useful part of the list appears first
        pre.sort(key=lambda nq: (nq[0] not in meta, -float(nq[1].get("ltp") or 0) * float(nq[1].get("tradeVolume") or 0)))
        STK.update(total=len(pre), stage="history + analyse (list updates live)")
        nif, _ = _fa_hist("NIFTY", inst)
        sec = {k: v.get("industry") for k, v in meta.items() if v.get("industry")}
        from krt.money import SECTOR as _SEC
        for k, v in _SEC.items():
            sec.setdefault(k, v)
        fno_ = set(inst.get("fno") or [])
        HCFG = {"fwd": 60, "up": 30, "dn": 12, "move": 50, "pre": 20, "lib_step": 10, "min_bars": 260}
        parts, errs = [], []

        def publish(final=False):
            R_ = FAm.combine(parts, nif, errs)
            for k, v in R_["stocks"].items():
                m = meta.get(k) or {}
                v.update(company=m.get("name"), index=m.get("idx") or [], fno=k in fno_)
            STK.update(R=R_, lists=FAm.lists_hold(R_), built=now_ist().strftime("%Y-%m-%d %H:%M") + ("" if final else f" (partial {len(parts)})"),
                       day=str(now_ist().date()) if final else STK["day"])
            return R_
        for n, q in pre:
            try:
                df, called = _stk_hist(n, eq[n], q)
                if df is not None and len(df) >= 260:
                    tv = float((df["close"] * df["volume"]).iloc[-50:].mean()) / 1e7
                    if float(df["close"].iloc[-1]) >= STK_CFG["min_price"] and tv >= STK_CFG["min_turnover_cr"]:
                        p_ = FAm.one(n, df, nif, HCFG, sec)            # analysed right away — no big final pass
                        if p_:
                            parts.append(p_)
                if called and STK_CFG["gap"]:
                    time.sleep(STK_CFG["gap"])
            except Exception as e:
                errs.append(f"{n}: {type(e).__name__}")
            STK["done"] += 1
            if parts and STK["done"] % STK_CFG["publish_every"] == 0:
                publish()
        STK["stage"] = "finalise"
        R = publish(final=True)
        import gc
        gc.collect()
        STK["stage"] = "done"
        try:
            import pickle
            with open(STK_FILE, "wb") as f_:
                pickle.dump({"R": R, "built": STK["built"], "day": STK["day"]}, f_)
        except Exception:
            traceback.print_exc()
    except Exception as e:
        STK["err"] = f"{type(e).__name__}: {str(e)[:120]}"
        traceback.print_exc()
    finally:
        STK["busy"] = False
        STK["lock"].release()


def stk_restore():
    try:
        import pickle
        from krt import fnoadv as FAm
        if STK["R"] is None and STK_FILE.exists():
            with open(STK_FILE, "rb") as f_:
                j = pickle.load(f_)
            STK.update(R=j["R"], lists=FAm.lists_hold(j["R"]), built=j.get("built"), day=j.get("day"))
    except Exception:
        traceback.print_exc()


def stk_loop():
    """daily after the close (16:00+) or on holidays / weekends; never during market hours unless you press Build."""
    stk_restore()
    time.sleep(420)
    while True:
        try:
            t = now_ist()
            hm = t.strftime("%H:%M")
            off = t.weekday() >= 5 or hm >= "16:00" or hm < "08:30"
            if angel_configured() and off and STK["day"] != str(t.date()):
                stk_build()
        except Exception:
            traceback.print_exc()
        time.sleep(900)


def stk_view():
    from krt import fnoadv as FAm
    if STK["R"] is None:
        stk_restore()
    R = STK["R"]
    base = {"busy": STK["busy"], "done": STK["done"], "total": STK["total"], "stage": STK["stage"], "built": STK["built"], "err": STK["err"],
            "sections": FAm.SECTIONS_HOLD, "cfg": {k: v for k, v in STK_CFG.items() if k != "skip"},
            "missing": ["Fundamentals (sales / profit / ROE / debt)", "Promoter / FII / DII holdings", "Order book, results calendar",
                        "Delivery %", "Bulk / block deals"]}
    if not R:
        return base
    L = STK["lists"] or {}
    used = {x for v in L.values() for x in v}
    secs = R["sectors"][:40]
    return {**base, "lists": L, "stocks": {k: _fa_row(R["stocks"][k]) for k in used if k in R["stocks"]}, "bt": sorted(({"name": k, **v} for k, v in R["bt"].items()),
            key=lambda r: -(r["lift"] or 0)), "base_rate": R["base_rate"], "breadth": R["breadth"], "sectors": secs, "n": len(R["stocks"]),
            "all": sorted(R["stocks"])}


def stk_news(sym, name=None):
    """last ~30 days of headlines (Google News RSS) — fetched only when you open a stock. Headlines only, not judged as good / bad."""
    try:
        from krt import news as NW
        import urllib.parse
        q = urllib.parse.quote(f"{name or sym} share when:30d")
        items = NW._get(f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en", "Google News")[:8]
        items = sorted(items, key=lambda x: x.get("dt").timestamp() if x.get("dt") else 0, reverse=True)
        return [{"title": x.get("title"), "src": x.get("source"), "time": x["dt"].strftime("%d-%m-%Y") if x.get("dt") else "",
                 "url": x.get("link")} for x in items]
    except Exception as e:
        return [{"title": f"news கிடைக்கல ({type(e).__name__})", "src": "", "time": "", "url": None}]


def stk_stock(sym):
    from krt import fnoadv as FAm
    R = STK["R"]
    sym = str(sym or "").upper()
    if not R or sym not in R["stocks"]:
        return {"ok": False, "msg": "இந்த stock list-ல இல்லை (penny / குறைந்த turnover / build ஆகல)"}
    fp = STK_DIR / f"{re.sub(r'[^A-Z0-9&-]', '_', sym)}.pkl"
    df = pd.read_pickle(fp) if fp.exists() else None
    if df is None:
        return {"ok": False, "msg": "history file இல்லை — Build மறுபடி ஓட்டுங்க"}
    out = fa_stock(sym, R=R, df=df, option=False)
    s = R["stocks"][sym]
    FAm.hold_flags(s)
    out["stock"] = _fa_row(s)
    out["news"] = stk_news(sym, s.get("company"))
    return out


INTEL = {"cache": {}, "shot_day": None, "shot_n": 0, "recent": []}
ICTMEM = None


def ict_mem():
    """v235 🧠 setup memory + timestamped alert history (data/intel_mem.json — runtime file, never shipped in a zip)."""
    global ICTMEM
    if ICTMEM is None:
        from krt import ictsmc as ICT
        ICTMEM = ICT.Memory(str(ROOT / "data" / "intel_mem.json"))
    return ICTMEM


def ict_ingest(R, sym, replay=False):
    """Alerts for this analysis: structural ones carry the confirmed candle time; 'approaching' ones use the live tick.
    Replay (asof) never writes to memory — it only shows what the alerts were at that time."""
    from krt import ictsmc as ICT
    ict = R.get("ict") or {}
    if not ict.get("ok"):
        return
    L = R.get("live") or {}
    live_ok = bool((R.get("header") or {}).get("live")) and not replay and L.get("src") not in (None, "last 5-min close")
    A = ICT.alerts_for(sym, ict, L.get("price"), live_ok, now_ist().strftime("%Y-%m-%d %H:%M:%S"))
    if replay:
        R["alerts_now"] = sorted(A, key=lambda a: str(a.get("t") or ""), reverse=True)
        return
    M = ict_mem()
    M.ingest(sym, ict, A, now_ist().strftime("%Y-%m-%d %H:%M:%S"))
    R["alerts_now"] = M.recent(sym, 25)
    R["mem"] = {"stats": M.stats(sym), "all": M.stats(), "hist": M.history(sym, 25)}


def intel_get(sym, asof=None, side_hint=None):
    """v213 🧠 KRT AI INTELLIGENCE for any NSE stock / index / MCX — all deterministic (krt.intel). Read-only, no orders, no alerts."""
    from krt import intel as IN, fnoadv as FAm
    sym = str(sym or "").upper().strip()
    if not sym:
        return {"ok": False, "msg": "symbol வேணும்"}
    key = (sym, asof or "")
    hit = INTEL["cache"].get(key)
    if hit and time.time() - hit[0] < (600 if asof else 45):
        R = dict(hit[1])
        if R.get("ok") and not asof:
            try:
                intel_live(R, sym, load_inst(ROOT / "data" / "cache"))
            except Exception as e:
                R["live_err"] = f"{type(e).__name__}"
        try:
            ict_ingest(R, sym, replay=bool(asof))
        except Exception:
            traceback.print_exc()
        return R
    inst = load_inst(ROOT / "data" / "cache")
    t0 = now_ist().tz_localize(None)
    kind = "INDEX" if sym in IN.IDX else "MCX" if sym in IN.MCX or sym in WT_MCX else "STOCK"
    if kind == "INDEX" and sym not in WT_IDX:
        return {"ok": False, "msg": f"{sym}: இந்த index-க்கு 5-min data source இல்லை (NIFTY / BANKNIFTY / FINNIFTY / SENSEX மட்டும்)"}
    if kind == "STOCK" and sym not in (inst.get("eq") or {}):
        return {"ok": False, "msg": f"{sym}: NSE equity list-ல இல்லை (spelling?)"}
    d5 = _wt_frame(sym, t0, inst) if kind != "MCX" or sym in WT_MCX else None
    expected=min(t0.floor("5min")-pd.Timedelta(minutes=5), t0.normalize()+pd.Timedelta(hours=15,minutes=25))
    if kind!="MCX" and not asof and t0.weekday()<5 and t0.strftime("%H:%M")>="09:20" and d5 is not None and len(d5)>=200 and d5.index[-1]<expected:
        try:
            from krt.instruments import INDEX_SPOT
            venue,tk=INDEX_SPOT[sym] if kind=="INDEX" else ("NSE",inst["eq"][sym])
            ag=get_angel()
            if not ag.paused("candle"):
                tail=ag.candles(venue,tk,"FIVE_MINUTE",max(t0-pd.Timedelta(days=5),d5.index[-1]),t0)
                if tail is not None and len(tail):
                    d5=pd.concat([d5,tail]).sort_index()
                    d5=d5[~d5.index.duplicated(keep="last")]
        except Exception:
            pass
    if kind == "INDEX" and (d5 is None or len(d5) < 200):    # v215: market memory still loading → 9 days of spot 5-min straight from Angel
        try:
            from krt.instruments import INDEX_SPOT
            ex, tok = INDEX_SPOT[sym]
            x = get_angel().candles(ex, tok, "FIVE_MINUTE", t0 - pd.Timedelta(days=9), t0)
            if x is not None and len(x):
                d5 = x[x.index + pd.Timedelta(minutes=5) <= t0]
        except Exception:
            pass
    if d5 is None and kind == "MCX":
        f = (inst.get("mcx_fut") or {}).get(sym)
        if f:
            d5 = get_angel().candles("MCX", f[0], "FIVE_MINUTE", t0 - pd.Timedelta(days=6), t0)
            if d5 is not None and len(d5):
                d5 = d5[d5.index <= t0.floor("5min") - pd.Timedelta(minutes=5)]
    if d5 is not None and len(d5) and kind!="MCX":
        d5=d5.between_time("09:15","15:25")
        d5=d5[d5.index<=expected]
    if d5 is not None and len(d5) and "volume" not in d5.columns:
        d5 = d5.copy()
        d5["volume"] = 0.0                                   # spot index = no volume (futures give the proxy below)
    dd = None
    try:
        if kind == "MCX":
            f = (inst.get("mcx_fut") or {}).get(sym)
            dd = get_angel().candles("MCX", f[0], "ONE_DAY", t0 - pd.Timedelta(days=400), t0) if f else None
        else:
            hd_ = HD.get("nifty") if sym == "NIFTY" else (HD.get("daily") or {}).get(sym)
            if hd_ is not None and len(hd_) > 200:
                dd = hd_.astype(float)                       # v219: already in memory (1.5 y) → no Angel call
            else:
                dd, _ = hist_daily(sym)
    except Exception:
        dd = None
    vol5, basis = None, 0.0
    if kind == "INDEX":
        fu = (inst.get("fut") or {}).get(sym)
        if fu:
            try:
                vol5 = get_angel().candles(fu[3], fu[0], "FIVE_MINUTE", t0 - pd.Timedelta(days=9), t0)
                if vol5 is not None and len(vol5) and d5 is not None and len(d5) and "volume" in vol5.columns:
                    vol5 = vol5[vol5.index <= d5.index[-1]]
                    common = vol5.index.intersection(d5.index)
                    if len(common):
                        basis = float(vol5.loc[common[-1], "close"] - d5.loc[common[-1], "close"])
            except Exception:
                vol5 = None
    if asof:
        cut = pd.Timestamp(asof)
        d5 = d5[d5.index <= cut] if d5 is not None else None
        vol5 = vol5[vol5.index <= cut] if vol5 is not None else None
        dd = dd[dd.index <= cut.normalize()] if dd is not None else None
        t0 = cut + pd.Timedelta(minutes=5)
    oi = None
    if kind == "INDEX":
        full = STATE.get("full") or {}
        ix = next((x for x in full.get("index") or [] if x.get("index") == sym), None)
        if ix and str(full.get("session") or "")[:10] == str(now_ist().date()):
            oi = {"support": ix.get("support"), "resistance": ix.get("resistance"), "pcr": ix.get("pcr")}
    smc_fn = lambda m15: FAm.smc(FAm.with_rs(FAm.frame(m15), None), look=min(160, len(m15)))
    trend_fn = lambda h1: FAm.trendlines(FAm.frame(h1), look=min(180, len(h1)))
    R = IN.analyse(sym, d5, dd, t0, vol5=vol5, basis=basis, oi=oi, smc_fn=smc_fn, trend_fn=trend_fn, kind=kind)
    R["asof"] = asof
    if not R.get("ok"):
        cd_ = (getattr(ANGEL, "_cool", 0) - time.time()) if ANGEL is not None else 0
        R["msg"] = (f"{sym}: Angel இப்போ candle data தரல (exceeding access rate — {round(cd_)} s block). 1–2 நிமிஷம் கழிச்சு 🔄 Refresh."
                    if cd_ > 0 else f"{sym}: 5-min candles கிடைக்கல ({0 if d5 is None else len(d5)} bars) — Angel பதில் தரல / symbol சரியா? 1 நிமிஷம் கழிச்சு 🔄 Refresh.")
        return R                                        # not cached → the next Refresh tries again
    INTEL["cache"][key] = (time.time(), R)
    if len(INTEL["cache"]) > 40:
        for k in sorted(INTEL["cache"], key=lambda k: INTEL["cache"][k][0])[:15]:
            INTEL["cache"].pop(k, None)
    R = dict(R)
    if R.get("ok") and not asof:
        try:
            intel_live(R, sym, inst)
        except Exception as e:
            traceback.print_exc()
            R["live_err"] = f"{type(e).__name__}: {str(e)[:80]}"
    R["telegram"] = intel_telegram(R)
    try:
        ict_ingest(R, sym, replay=bool(asof))
        if not asof:
            INTEL["recent"] = ([sym] + [x for x in INTEL["recent"] if x != sym])[:3]
    except Exception:
        traceback.print_exc()
    return R


def _intel_ltp(sym, kind, inst):
    """live price: ticker first (indices / MCX, every few seconds), else one quote call."""
    from krt import commodity as CM
    t=FF.clock()
    if not (CM.mcx_open(t) if kind=="MCX" else market_open(t)):
        return None,None
    x = (TICK.get("items") or {}).get(sym)
    if x and x.get("ltp") and FF.recent(x.get("stamp"),t,35):
        return float(x["ltp"]), "live"
    try:
        if kind == "STOCK":
            ex, tok = "NSE", (inst.get("eq") or {}).get(sym)
        elif kind == "MCX":
            f = (inst.get("mcx_fut") or {}).get(sym) or []
            ex, tok = "MCX", (f[0] if f else None)
        else:
            from krt.instruments import INDEX_SPOT
            ex, tok = INDEX_SPOT[sym]
        q = opt_quotes([(ex, str(tok))], ttl=8, force=True).get(str(tok)) or {}
        if q.get("ltp") and FF.recent(q.get("stamp"),FF.clock(),35):
            return float(q["ltp"]), "live quote"
    except Exception:
        pass
    return None, None


def intel_live(R, sym, inst):
    """v219 KRT-format LIVE call cards (CE + PE) on the live price — TAKE only when price is AT the zone and the 5-min confirmation
    came; otherwise WAIT with exactly how far price has to come. Premium entry / SL / targets = live option LTP ± delta × move."""
    h = R["header"]
    kind = h["kind"]
    ltp, src = _intel_ltp(sym, kind, inst)
    h=R["header"]=dict(h)
    h["live"]=bool(ltp and FF.recent(h.get("time"),FF.clock(),650))
    live = ltp or h["price"]
    R["live"] = {"price": round(live, 2), "src": src or "last 5-min close", "t": real_hms() if ltp else h["time"],
                 "chg": round(live - h["price"], 2)}
    a15 = R.get("atr15") or max(live * 0.002, 0.05)
    htf = h["htf"]
    has_opt = kind in ("INDEX", "MCX") or sym in set(inst.get("fno") or [])
    cards = []
    for side, sc in (("BULL", R["bull"]), ("BEAR", R["bear"])):
        up = side == "BULL"
        c = {"side": side, "opt": "CE" if up else "PE"}
        if not sc.get("zone"):
            c.update(verdict="NO SETUP", why="இந்த பக்கம் confluence zone இல்லை")
            cards.append(c)
            continue
        zlo, zhi = sc["entry"]
        sl, T = sc["sl"], sc["targets"]
        edge = zhi if up else zlo
        inside = zlo <= live <= zhi
        near = inside or (0 <= (live - zhi if up else zlo - live) <= 0.35 * a15)
        dist = round((live - zhi) if up else (zlo - live), 2)          # >0 → price still has to come (down for CE, up for PE)
        broken = (live < sl) if up else (live > sl)
        passed = (live >= T[0]) if up else (live <= T[0])
        entry_spot = live if near else round((zlo + zhi) / 2, 2)
        risk_pts = abs(entry_spot - sl)
        rr = round(abs(T[0] - entry_spot) / max(risk_pts, 1e-9), 2)
        rr_d = round(abs(T[-1] - entry_spot) / max(risk_pts, 1e-9), 2)          # v235: R:R to the final draw on liquidity (ICT targets)
        against = (htf == "BEAR" and up) or (htf == "BULL" and not up)
        st_ = sc.get("status")
        if st_ == "TARGET HIT":                         # v235: the ICT setup already played out — never invite a fresh entry
            v, why = "✔ DONE", f"{sc.get('why', '')} · புது entry வேண்டாம், அடுத்த sweep / FVG-க்கு காத்திருங்க"
        elif st_ == "MISSED":
            v, why = "❌ MISSED", sc.get("why") or "T1 retest இல்லாமலே வந்துடுச்சு — துரத்த வேண்டாம்"
        elif st_ == "INVALIDATED":
            v, why = "❌ DON'T TAKE", sc.get("why") or "setup invalid"
        elif broken:
            v, why = "❌ DON'T TAKE", f"price SL ₹{sl:,.2f}-ஐ தாண்டிடுச்சு — setup invalid"
        elif passed:
            v, why = "❌ MISSED", f"price ஏற்கனவே T1 ₹{T[0]:,.2f} தொட்டுடுச்சு — துரத்த வேண்டாம்"
        elif against:
            v, why = "❌ DON'T TAKE", f"HTF {htf.lower()} — இந்த பக்கம் trend-க்கு எதிர்"
        elif sc.get("status") == "CONFIRMED":
            # v235: confirmed ICT entry — take only while price is still near the FVG: within ½ risk of its CE AND where R:R to the
            # final liquidity target is still ≥ 1.5. Past that → wait for a pullback (never chase).
            ce_ = (sc.get("zone") or {}).get("mid", zhi if up else zlo)
            pstar = (T[-1] + 1.5 * sl) / 2.5
            lim_ = min(ce_ + 0.5 * abs(ce_ - sl), pstar) if up else max(ce_ - 0.5 * abs(ce_ - sl), pstar)
            inwin = (live <= lim_) if up else (live >= lim_)
            if inwin and h["live"]:
                v, why = "✅ TAKE NOW", sc["why"] + f" · ₹{lim_:,.2f} வரை மட்டும் entry"
            else:
                v, why = "⏳ WAIT", (f"confirmation ✅ ஆச்சு, ஆனா price ஓடிடுச்சு — ₹{lim_:,.2f}-க்கு {'கீழ' if up else 'மேல'} pullback வந்தா மட்டும் "
                                     f"(chase வேண்டாம்)" if h["live"] else "Fresh quote / completed 5-min candle pending or session closed")
        elif rr_d < 1.5:
            v, why = "❌ DON'T TAKE", f"R:R {rr_d} to the last liquidity target (< 1.5) — reward குறைவு"
        elif near:
            v, why = "🟡 READY — confirmation வேணும்", f"price zone-ல இருக்கு · {sc['confirm']}"
        else:
            pct = abs(dist) / live * 100
            v, why = "⏳ WAIT", (f"spot ₹{edge:,.2f}-க்கு {'இறங்கி' if up else 'ஏறி'} வரணும் — இன்னும் {abs(dist):,.2f} points ({pct:.2f}%) தூரம். "
                                 f"இப்போ entry எடுத்தா late / தப்பான இடம்")
        if htf == "SIDE" and v.startswith("✅"):
            v, why = "🟡 READY — HTF mixed", why + " · Daily/4H/1H ஒத்துப்போகல — கவனம், 1 lot மட்டும்"
        if not h["live"] and v.startswith("✅"):
            v, why = "⏳ WAIT", "Fresh quote / completed 5-min candle pending or session closed"
        c.update(verdict=v, why=why, zone=[zlo, zhi], spot_entry=entry_spot, spot_sl=sl, spot_t=T, rr=rr, dist=dist, near=near,
                 status=sc.get("status"))
        if has_opt:
            try:
                pl = pat_option_plan(sym, c["opt"], live, sl, T[0], near=True)
                # v230: never suggest a contract that expires today after 13:00 / after the close (₹0.05 strikes are useless)
                hm_ = now_ist().strftime("%H:%M")
                if pl and pl.get("expiry") and str(pl["expiry"])[:10] == str(now_ist().date()) and (hm_ >= "13:00" or not h["live"]):
                    nxt = [e for e in (pl.get("expiries") or []) if str(e)[:10] > str(now_ist().date())]
                    if nxt:
                        pl = pat_option_plan(sym, c["opt"], live, sl, T[0], expiry=nxt[0], near=True)
                        c["expiry_note"] = "இன்னைக்கு expiry முடிஞ்சது → அடுத்த expiry"
                o = (pl or {}).get("sel") or {}
                if o.get("ltp"):
                    d = float(o.get("delta") or 0.5)
                    est = max(0.05, float(o["ltp"]) - d * abs(live - entry_spot))
                    psl = round(max(est - d * risk_pts, est * 0.5), 2)
                    pt = [round(est + d * abs(t - entry_spot), 2) for t in T]
                    lot = int(o.get("lot") or 1)
                    band = min(est * 0.01, 0.25 * max(est - psl, 0.05))          # buying range never reaches the stop
                    c["option"] = {"text": f"{sym} {int(o['strike']) if float(o['strike']).is_integer() else o['strike']} {c['opt']}", "expiry": pl.get("expiry"),
                                   "ltp": o["ltp"], "entry": [round(est - band, 2), round(est + band, 2)], "sl": psl, "targets": pt, "lot": lot,
                                   "risk": round((est + band - psl) * lot), "delta": round(d, 2), "spread": o.get("spread"), "contract": o.get("contract"),
                                   "at_zone": not near, "money": "ATM" if o.get("atm") else "ITM" if o.get("itm") else "OTM"}
                else:
                    c["option_err"] = (pl or {}).get("msg") or "option quote இல்லை"
            except Exception as e:
                c["option_err"] = f"{type(e).__name__}"
        cards.append(c)
    order = {"✅": 0, "🟡": 1, "⏳": 2, "✔": 3, "❌": 4, "NO": 5}
    cards.sort(key=lambda c: (order.get(c["verdict"].split()[0], 5), 0 if (c["side"] == htf) else 1))
    R["calls"] = cards
    # v230 🎯 one plain line: WHAT to buy, WHERE, and WHEN (or why nothing)
    g = next((c for c in cards if c.get("zone") and not c["verdict"].startswith(("❌", "✔"))), None)
    if not g:
        # v235: say which ICT step is next on the most advanced live chain (sweep → MSS → FVG → retest → confirmation)
        S_ = ((R.get("ict") or {}).get("setups") or {})
        lv_ = [x for x in S_.values() if x.get("status") not in ("INVALIDATED", "MISSED", "NO TARGET") and not str(x.get("status", "")).startswith("TARGET")]
        b_ = max(lv_, key=lambda x: x.get("stage") or 0, default=None)
        tail = (f" · {'CE' if b_['side'] == 'BULL' else 'PE'} chain: {b_['status']} — அடுத்து: {b_.get('next') or '—'}" if b_ and (b_.get("stage") or 0) >= 4 else "")
        R["guide"] = {"level": "no", "text": f"இப்போ எந்த strike-ம் எடுக்க வேண்டாம் — {R.get('reason') or 'setup இல்லை'}. {R.get('next') or ''}{tail}".strip()}
    else:
        o = g.get("option")
        what = (f"BUY {o['text']} ({o['money']}, {o.get('expiry')}) ₹{o['entry'][0]}–₹{o['entry'][1]} · SL ₹{o['sl']} · T1 ₹{o['targets'][0]}"
                if o else f"{'BUY' if g['side'] == 'BULL' else 'SELL'} {sym} ₹{g['zone'][0]:,.2f}–₹{g['zone'][1]:,.2f} · SL ₹{g['spot_sl']:,.2f}")
        if g["verdict"].startswith("✅"):
            R["guide"] = {"level": "take", "text": f"✅ இப்போ எடுக்கலாம்: {what}. 1 lot மட்டும், SL கட்டாயம்."}
        elif g["verdict"].startswith("🟡"):
            R["guide"] = {"level": "ready", "text": f"🟡 Price zone-ல இருக்கு. 5-min confirmation வந்ததும் மட்டும்: {what}."}
        else:
            R["guide"] = ({"level": "wait", "text": f"⏳ {g['why']} → {what}."} if g.get("status") == "CONFIRMED" else
                          {"level": "wait", "text": f"⏳ இப்போ வேண்டாம். Spot ₹{(g['zone'][1] if g['side'] == 'BULL' else g['zone'][0]):,.2f}-க்கு வந்து confirm ஆனா: {what}."})
        if R.get("final") == "NO TRADE" and R["guide"]["level"] != "no":
            R["guide"]["text"] += f" (மொத்த முடிவு: NO TRADE — {R.get('reason') or ''})"
    R["has_opt"] = has_opt
    return R


def intel_telegram(R):
    if not R.get("ok"):
        return f"{R.get('symbol') or ''}: {R.get('status') or R.get('msg') or ''}"
    h, L = R["header"], R.get("live") or {}
    out = [f"🧠 KRT AI INTELLIGENCE — {h['symbol']}", f"Spot ₹{L.get('price', h['price']):,.2f} · {L.get('t', h['time'])} · HTF {h['htf']} · {R['final']}", ""]
    for c in R.get("calls") or []:
        if not c.get("zone"):
            continue
        o = c.get("option")
        if o:
            out += [f"{c['verdict']}", f"BUY {o['text']} {o.get('expiry') or ''}".strip(),
                    f"Buying Range: ₹{o['entry'][0]} – ₹{o['entry'][1]}" + (" (spot zone-க்கு வந்தா)" if o.get("at_zone") else ""),
                    f"Target: " + " / ".join(f"₹{t}" for t in o["targets"]), f"Stoploss: ₹{o['sl']}"]
        else:
            out += [f"{c['verdict']}", f"{'BUY' if c['side'] == 'BULL' else 'SELL'} {h['symbol']}",
                    f"Entry: ₹{c['zone'][0]:,.2f} – ₹{c['zone'][1]:,.2f}", "Target: " + " / ".join(f"₹{t:,.2f}" for t in c["spot_t"]), f"Stoploss: ₹{c['spot_sl']:,.2f}"]
        out += [f"(spot SL ₹{c['spot_sl']:,.2f} · {c['why'][:90]})", ""]
    out.append("⚠ paper first · not advice")
    return "\n".join(out)


def intel_shot(b64, mime, note=""):
    """manual TradingView screenshot → Claude reads what is visible (levels, structure, timeframe). Labelled as an AI read, not data."""
    import urllib.request
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key:
        return {"ok": False, "msg": "Render → Environment-ல ANTHROPIC_API_KEY வேணும் (screenshot analysis-க்கு மட்டும்)"}
    day = str(now_ist().date())
    if INTEL["shot_day"] != day:
        INTEL.update(shot_day=day, shot_n=0)
    if INTEL["shot_n"] >= 25:
        return {"ok": False, "msg": "இன்னைக்கு 25 screenshot limit முடிஞ்சது"}
    INTEL["shot_n"] += 1
    sysmsg = ("You read a trading chart screenshot for an Indian trader. Report ONLY what is visible: instrument, timeframe, approximate price, "
              "swing highs/lows, market structure (HH/HL/LH/LL, BOS/CHoCH), visible zones/levels with prices, volume profile if drawn, and two conditional "
              "scenarios (bullish and bearish) with activation, invalidation and targets taken from visible levels. Say clearly when something is not visible. "
              "Never promise outcomes. Answer in Tamil (simple) followed by a short English summary.")
    body = {"model": os.environ.get("AGENT_MODEL", "claude-sonnet-5-5"), "max_tokens": 1800, "system": sysmsg,
            "messages": [{"role": "user", "content": [{"type": "image", "source": {"type": "base64", "media_type": mime or "image/png", "data": b64}},
                                                      {"type": "text", "text": "Analyse this chart." + (f" Note: {note[:300]}" if note else "")}]}]}
    req = urllib.request.Request(os.environ.get("FABLE_API_URL", "https://api.anthropic.com/v1/messages"), data=json.dumps(body).encode(), method="POST",
                                 headers={"content-type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            res = json.loads(r.read().decode())
    except Exception as e:
        return {"ok": False, "msg": f"AI call failed: {type(e).__name__}"}
    txt = "".join(b_.get("text", "") for b_ in res.get("content") or [] if b_.get("type") == "text").strip()
    return {"ok": True, "text": txt or "பதில் இல்லை", "label": "🤖 AI read of your screenshot — numbers come from the image, verify on the live chart"}


def hist_daily(sym):
    """daily candles for the historical engine: Angel ~5 years (cached once per session) → holding daily (1.5 y) → full-scan bars.
    Today's still-forming candle is dropped during market hours (only CLOSED candles are history)."""
    from krt.instruments import INDEX_SPOT
    sym = str(sym).upper()
    sess = _hd_session_day(now_ist())
    hit = HIX["d"].get(sym)
    if hit and hit[0] == sess:
        return hit[1], hit[2]
    df, src = None, None
    fp = ROOT / "data" / "cache" / "h5y" / f"{re.sub(r'[^A-Z0-9&-]', '_', sym)}.pkl"
    try:                                               # v193: 5-year daily saved once a session → restarts / repeat opens are instant
        if fp.exists() and (time.time() - fp.stat().st_mtime) < 14 * 3600:
            df = pd.read_pickle(fp)
            src = "Angel daily (~5 y, cached)"
    except Exception:
        df = None
    if (df is None or len(df) < 120) and angel_configured():
        inst = None
        for attempt in range(3):
            if get_angel().paused("candle"):
                break
            try:
                inst = inst or load_inst(ROOT / "data" / "cache")
                ex, tok = INDEX_SPOT[sym] if sym in INDEX_SPOT else ("NSE", (inst.get("eq") or {}).get(sym))
                if not tok:
                    break
                t0 = now_ist().tz_localize(None)
                df = get_angel().candles(ex, tok, "ONE_DAY", t0 - pd.Timedelta(days=1850), t0)
                if df is not None and len(df) >= 120:
                    src = "Angel daily (~5 y)"
                    try:
                        fp.parent.mkdir(parents=True, exist_ok=True)
                        df.to_pickle(fp)
                    except Exception:
                        pass
                    break
            except Exception:
                traceback.print_exc()
            time.sleep(1.5 * (attempt + 1))
    if (df is None or len(df) < 120) and fp.exists():          # v265: Angel busy (market hours) → the saved 5-year file at ANY age (was: < 14 h only)
        try:
            df = pd.read_pickle(fp)
            src = "Angel daily (~5 y, saved " + time.strftime("%d-%m %H:%M", time.localtime(fp.stat().st_mtime + 0)) + ")"
        except Exception:
            df = None
    if df is None or len(df) < 120:
        _hd_load()
        df = HD["daily"].get(sym) if sym != "NIFTY" else HD.get("nifty")
        src = "holding daily (1.5 y)"
    if df is None or len(df) < 120:
        try:
            from krt import fullscan as _FS
            b = (_FS.C.get("bars") or {}).get(sym)
            if b and len(b.get("c") or []) >= 120:
                df = pd.DataFrame({"open": b["o"], "high": b["h"], "low": b["l"], "close": b["c"], "volume": b.get("v") or [0] * len(b["c"])},
                                  index=pd.to_datetime(b["t"]))
                src = "full-scan daily (130 d)"
        except Exception:
            pass
    if df is None or len(df) < 120:
        return None, None
    df = df[["open", "high", "low", "close", "volume"]].astype("float64").copy()
    try:
        df.index = pd.DatetimeIndex(df.index).tz_localize(None).normalize()
    except TypeError:
        df.index = pd.DatetimeIndex(df.index).normalize()
    if market_open(now_ist()):
        df = df[df.index.date < now_ist().date()]
    HIX["d"][sym] = (sess, df, src)
    if len(HIX["d"]) > 90:
        for k in list(HIX["d"])[:20]:
            HIX["d"].pop(k, None)
    return df, src


def _live_px(sym):
    from krt.instruments import INDEX_SPOT
    try:
        if sym in INDEX_SPOT:
            ex, tok = INDEX_SPOT[sym]
            return (opt_quotes([(ex, tok)]).get(tok) or {}).get("ltp"), {}
        from krt import fullscan as _FS
        q = (_FS.C.get("live_q") or {}).get(sym) or {}
        return q.get("ltp"), q
    except Exception:
        return None, {}


HIX_LOCKS, HIX_SEM = {}, threading.BoundedSemaphore(2)


def hist_card(sym, opt=True):
    """v193: one fetch per symbol at a time (other requests wait for it) · max 2 cards building at once → Angel isn't flooded."""
    sym = str(sym).upper()
    c = HIX["card"].get(sym)
    if c and time.time() - c[0] < ((600 if market_open(now_ist()) else 3600) if c[1].get("ok") else 30):
        return c[1]
    lk = HIX_LOCKS.setdefault(sym, threading.Lock())
    with lk:
        c = HIX["card"].get(sym)
        if c and time.time() - c[0] < 30:
            return c[1]
        with HIX_SEM:
            return _hist_card(sym, opt)


def _hist_card(sym, opt=True):
    """🕸 one stock / index → the full historical-intelligence card (+ option strike when the setup is confirmed). Cached 10 min."""
    from krt import histintel as HI_, chartpat as CP
    sym = str(sym).upper()
    df, src = hist_daily(sym)
    if df is None:
        r0 = {"ok": False, "symbol": sym, "msg": f"{sym}: daily history கிடைக்கல (Angel busy / holding data இன்னும் load ஆகல) — 30 s-ல மறுபடி try பண்ணும்"}
        HIX["card"][sym] = (time.time(), r0)
        return r0
    px, q = _live_px(sym)
    pat = None
    try:
        a = CP.analyze(df.iloc[-400:], sym)
        if a and a.get("best"):
            b = a["best"]
            pat = {k: b.get(k) for k in ("name", "status", "side", "score", "level", "dist", "plan", "stage") if k in b}
            pat["all"] = [{k: p.get(k) for k in ("name", "status", "side", "score", "level", "dist") if k in p} for p in a.get("all", [])[:5]]
    except Exception:
        pat = None
    r = HI_.analyse(sym, df, px, pat, q)
    if not r:
        return {"ok": False, "symbol": sym, "msg": "போதுமான history இல்லை"}
    r.update(ok=True, src=src, live=bool(px), updated=now_ist().strftime("%d-%m %H:%M"),
             candles=[[str(i.date()), round(o, 2), round(h, 2), round(l, 2), round(c_, 2), round(v)] for i, o, h, l, c_, v in
                      zip(df.index[-260:], df["open"].iloc[-260:], df["high"].iloc[-260:], df["low"].iloc[-260:], df["close"].iloc[-260:], df["volume"].iloc[-260:])])
    p = r.get("plan") or {}
    r["option"] = None
    live_now = r["decision"] == p.get("side")
    if opt and p:                                      # v187: strike for the historical-lean side always (WAIT = buy only after the trigger)
        try:
            o = pat_option_plan(sym, p["side"], r["px"], p["stop"], p["targets"][1], level=p["entry"], status="BREAKOUT" if live_now else "FORMING",
                                near=False)
            if o.get("ok"):
                sel = o["sel"]
                rr_ = sel.get("rr")
                skip = (not sel.get("ltp")) or (sel.get("risk") or 9e9) > 2500 or (rr_ is not None and rr_ < 2)
                r["option"] = {"expiry": o["expiry"], "sel": sel, "decision": "SKIP TRADE" if skip else o["decision"],
                               "why": ("1 lot risk ₹2,500-க்கு மேல் அல்லது R:R 1:2-க்கு கீழ் — SKIP" if skip else o["why"]),
                               "warn": "Gap / slippage / liquidity-ஆல உண்மையான நஷ்டம் planned risk-ஐ விட அதிகமாகலாம்."}
        except Exception as e:
            r["option"] = {"decision": "NO OPTION", "why": str(e)[:80]}
    df5_ = None
    try:
        df5_ = _hist_df5(sym)
        r["intra"] = hist_intra(sym, df, r["px"], df5_)
    except Exception:
        traceback.print_exc()
        r["intra"] = None
    if r.get("plan"):
        try:                                           # daily plan → T1–T5 as well
            from krt import histintel as _HI
            a_ = float(_HI._atr(df).iloc[-1])
            r["plan"]["t5"] = _t5(r["plan"]["entry"], r["plan"]["stop"], r["plan"]["side"], [z["mid"] for z in _HI.zones(df, a_)])
        except Exception:
            pass
    it = r.get("intra")
    if opt and it:
        try:
            o = pat_option_plan(sym, it["side"], r["px"], it["stop"], it["targets"][1], level=it["entry"], status="BREAKOUT" if it["now"] else "FORMING",
                                near=True)
            if o.get("ok"):
                sel = o["sel"]
                skip = (not sel.get("ltp")) or (sel.get("risk") or 9e9) > 2500
                t1p = round(((sel.get("targets") or [0])[0] - (sel.get("ltp") or 0)) * (sel.get("lot") or 0))
                small = t1p < 1000
                it["option"] = {"expiry": o["expiry"], "sel": sel, "t1p": t1p, "expiries": o.get("expiries"),
                                "strikes": [{k: x.get(k) for k in ("strike", "ltp", "delta", "lot", "token", "exch", "contract", "atm", "itm", "spread", "oi")}
                                            for x in o.get("strikes") or []],
                                "decision": "SKIP TRADE" if skip else ("SMALL" if small else ("BUY NOW" if it["now"] else "READY")),
                                "why": ("1 lot risk ₹2,500-க்கு மேல் — SKIP" if skip else f"T1 லாபம் ₹{t1p:,} < ₹1,000 — worth இல்லை" if small else o.get("why"))}
        except Exception as e:
            it["option"] = {"decision": "NO OPTION", "why": str(e)[:80]}
        it["options"] = {it["side"]: it.get("option")}
        try:                                           # v189: the other side's strikes too — a timeframe can point the other way
            os_ = "PE" if it["side"] == "CE" else "CE"
            sg2 = 1 if os_ == "CE" else -1
            st2 = r["px"] - sg2 * (it.get("atr15") or r["px"] * 0.003)
            o2 = pat_option_plan(sym, os_, r["px"], st2, r["px"] + sg2 * 2 * abs(r["px"] - st2), status="FORMING", near=True)
            if o2.get("ok"):
                it["options"][os_] = {"expiry": o2["expiry"], "sel": o2["sel"], "strikes": [{k: x.get(k) for k in ("strike", "ltp", "delta", "lot", "token", "exch",
                                      "contract", "atm", "itm", "spread", "oi")} for x in o2.get("strikes") or []]}
        except Exception:
            pass
    r["simple"] = hist_simple(r)
    try:                                               # v191 🕸 ONE master decision for every chart / card / alert of this symbol
        from krt import master as _MA
        nd_ = hist_daily("NIFTY")[0] if sym != "NIFTY" else df
        r["_daily"] = df
        now_ = now_ist()
        age = None
        try:                                           # v194 data freshness: age of the last 5-min candle (IST, naive)
            if df5_ is not None and len(df5_):
                lt = pd.Timestamp(df5_.index[-1])
                lt = lt.tz_convert("Asia/Kolkata").tz_localize(None) if lt.tzinfo else lt
                age = max(0.0, (pd.Timestamp(now_.replace(tzinfo=None)) - lt).total_seconds() - 300)
                r["fresh"] = {"last_candle": lt.strftime("%d %b %H:%M"), "age_s": int(age)}
        except Exception:
            age = None
        r.setdefault("fresh", {})
        r["fresh"].update(scan=now_.strftime("%H:%M:%S"), daily=str(df.index[-1].date()), live=bool(market_open(now_)))
        r["master"] = _MA.decide(r, df5_, nd_, live=market_open(now_), data_age_s=age)
        r["fresh"]["state"] = (r["master"] or {}).get("data")
    except Exception as e:
        traceback.print_exc()
        r["master"] = None
        r["msg"] = f"Master compute error ({type(e).__name__}: {str(e)[:80]}) — 20 s-ல மறுபடி try"
    finally:
        r.pop("_daily", None)
    try:                                               # v197 🟡 gold zone (5-min) + history check for the searched chart too
        r["gz"] = gold_zone_card(sym, now_ist(), df5_ if sym not in WT_IDX else None, opt=False) if df5_ is not None else None
    except Exception:
        r["gz"] = None
    try:                                               # v196 🧠 confluence: 60 candlestick patterns + 20 confirmation combos + 50-strategy checklist
        r["cx"] = confluence_card(sym, df, df5_)
    except Exception:
        traceback.print_exc()
        r["cx"] = None
    HIX["card"][sym] = (time.time(), r)
    if len(HIX["card"]) > 40:                          # v198: memory cap — keep the 40 newest chart cards
        for k_ in sorted(HIX["card"], key=lambda k: HIX["card"][k][0])[:len(HIX["card"]) - 40]:
            HIX["card"].pop(k_, None)
    return r


CX_PAIR = {"NIFTY": "BANKNIFTY", "BANKNIFTY": "NIFTY", "FINNIFTY": "BANKNIFTY", "SENSEX": "NIFTY", "MIDCPNIFTY": "NIFTY"}


def confluence_card(sym, df, df5_=None):
    """v196: daily (last 400 candles) → its trend is the higher-TF for 15-min → 15-min trend is the higher-TF for 5-min.
    SMT / relative strength against the pair (indices: NIFTY ↔ BANKNIFTY · stocks: NIFTY) when the pair's candles are cached."""
    from krt import confluence as _CF, chartpat as _CP
    out = {}
    pr = CX_PAIR.get(sym, "NIFTY" if sym not in INDEX4 else None)
    pd_ = None
    try:
        hit = HIX["d"].get(pr) if pr else None
        pd_ = hit[1] if hit else None
    except Exception:
        pd_ = None
    dd = df.tail(400)
    try:
        ch = _CP.analyze(dd, sym)
    except Exception:
        ch = None
    out["1D"] = _CF.analyse(dd, sym, "1D", pair=pd_.tail(400) if pd_ is not None else None, daily=True, chart=ch)
    if df5_ is not None and len(df5_) >= 60:
        p5 = None
        if pr and sym in INDEX4:
            try:
                p5 = _hist_df5(pr)
            except Exception:
                p5 = None
        m15 = _rs(df5_, "15min")
        try:
            ch15 = _CP.analyze(m15, sym, tf="15m") if len(m15) >= 80 else None
        except Exception:
            ch15 = None
        out["15m"] = _CF.analyse(m15, sym, "15m", htf=(out["1D"] or {}).get("trend"), pair=_rs(p5, "15min") if p5 is not None else None, chart=ch15)
        out["5m"] = _CF.analyse(df5_.tail(300), sym, "5m", htf=(out.get("15m") or {}).get("trend"), pair=p5.tail(300) if p5 is not None else None)
    return out


CXS = {"list": [], "time": None, "n": 0, "seen": set(), "day": None}


def confluence_scan(src, t):
    """v196 every F&O daily chart → the 20 confirmation combinations → ranked CONFLUENCE SETUPS + one alert per new BUY CE / BUY PE."""
    from krt import confluence as _CF, chartpat as _CP
    from krt import spider as SP
    day = str(t.date())
    if CXS["day"] != day:
        CXS.update(day=day, seen=set())
    nifty = None
    try:
        hit = HIX["d"].get("NIFTY")
        nifty = hit[1].tail(260) if hit else None
    except Exception:
        nifty = None
    rows = []
    for s_, df in src.items():
        try:
            d = (df if "volume" in df.columns else df.assign(volume=0.0)).astype("float64").tail(260)
            if len(d) < 60:
                continue
            r = _CF.analyse(d, s_, "1D", pair=nifty if s_ not in INDEX4 else None, daily=True, chart=_CP.analyze(d, s_))
            if not r or not r.get("best"):
                continue
            b = r["best"]
            rows.append({"symbol": s_, "decision": r["decision"], "why": r["why"], "side": b["side"], "score": b["score"], "status": b["status"],
                         "entry": b["entry"], "sl": b["sl"], "targets": b["targets"], "tsrc": b["tsrc"], "rr": b["rr"], "stars": b["stars"],
                         "combos": [c["combo"] for c in b["combos"]], "whys": [c["why"] for c in b["combos"]], "tally": r["tally"],
                         "recent": [m["name"] for m in r["recent"]], "asof": r["asof"], "conflict": r["conflict"]})
        except Exception:
            continue
    rows.sort(key=lambda r: (not r["status"].startswith("BUY"), -r["score"]))
    nopt = 0
    for r in rows:
        if nopt >= 10 or not r["status"].startswith("BUY") or r["symbol"] in ("CRUDEOIL", "NATURALGAS", "GOLD", "SILVER"):
            continue
        nopt += 1
        try:
            op = pat_option_plan(r["symbol"], r["side"], r["entry"], r["sl"], r["targets"][0], level=r["entry"], status="BREAKOUT", near=False)
            if op.get("ok") and op.get("sel"):
                s_ = op["sel"]
                r["opt"] = {k: s_.get(k) for k in ("strike", "ltp", "lot", "token", "exch", "contract", "sl", "targets", "risk", "zone", "delta", "ok")}
                r["opt"].update(expiry=op.get("expiry"), decision=op.get("decision"), why=op.get("why"))
        except Exception:
            pass
    CXS.update(list=rows[:80], time=t.strftime("%H:%M"), n=len(src))
    for r in rows[:20]:
        if not r["status"].startswith("BUY"):
            continue
        k = f"{r['symbol']}|{r['side']}|{r['asof']}"
        if k in CXS["seen"]:
            continue
        CXS["seen"].add(k)
        o = r.get("opt") or {}
        txt = (f"🧠 CONFLUENCE {r['status']} — {r['symbol']} (daily) · {' + '.join(r['combos'])} · score {r['score']} · entry ₹{r['entry']:,.2f} · "
               f"SL ₹{r['sl']:,.2f} · T ₹{' / ₹'.join(f'{x:,.2f}' for x in r['targets'])} · R:R {r['rr']}"
               + (f" → BUY {r['symbol']} {o['strike']:g} {r['side']} @ ₹{o['ltp']} · lot {o['lot']}" if o.get("ltp") else f" · {r['side']} side"))
        SPD.setdefault("ext", []).append(SP._msg("cx", txt, "critical", f"cx|{day}|{k}"))


def _t5(entry, stop, side, zones_mid, k=(1.0, 1.6, 2.2, 3.0, 4.0)):
    """T1–T5: nearest historical zones in the trade direction (≥ 0.8 R away), filled with R multiples; always 5, always in order."""
    R = abs(entry - stop)
    sg = 1 if side == "CE" else -1
    T = sorted([z for z in zones_mid if sg * (z - entry) >= 0.8 * R], key=lambda z: sg * z)[:5]
    for m in k:
        if len(T) >= 5:
            break
        c = entry + sg * R * m
        if not T or sg * (c - T[-1]) >= 0.4 * R:
            T.append(c)
    while len(T) < 5:
        T.append(T[-1] + sg * R)
    return [round(t, 2) for t in sorted(T, key=lambda z: sg * z)[:5]]


def _t5r(entry, stop, side, mids, mult=(1.0, 1.5, 2.0, 2.5, 3.0)):
    """v189 intraday T1–T5 = 1R · 1.5R · 2R · 2.5R · 3R; a historical zone within ±0.3 R of a target replaces it (price reacts there).
    Never a daily zone 10 R away (SENSEX T1 ₹76,975 bug)."""
    R = abs(entry - stop)
    sg = 1 if side == "CE" else -1
    out = []
    for m in mult:
        t = entry + sg * R * m
        z = [v for v in mids if abs(v - t) <= 0.3 * R and sg * (v - entry) >= 0.8 * R]
        if z:
            t = min(z, key=lambda v: abs(v - t))
        if out and sg * (t - out[-1]) < 0.3 * R:
            t = out[-1] + sg * 0.5 * R
        out.append(round(t, 2))
    return out


def _hist_df5(sym):
    try:
        return _wt_frame(sym, now_ist().tz_localize(None), load_inst(ROOT / "data" / "cache"))
    except Exception:
        return None


def hist_intra(sym, d, px, df5=None):
    """v188 ⚡ TODAY, in real time: 15-min candles + where price is vs previous-day high / low → the intraday side NOW (or the exact break
    level that makes it), stop at the 15-min swing, T1–T5. A 200-point NIFTY fall shows PE here even if the 5-year daily view leans CE."""
    if df5 is None:
        df5 = _hist_df5(sym)
    if df5 is None or len(df5) < 60:
        return None
    m = _rs(df5, "15min")
    if len(m) < 30:
        return None
    c = m["close"]
    e9, e21 = c.ewm(span=9, adjust=False).mean(), c.ewm(span=21, adjust=False).mean()
    px = float(px or c.iloc[-1])
    tr = pd.concat([m["high"] - m["low"], (m["high"] - c.shift()).abs(), (m["low"] - c.shift()).abs()], axis=1).max(axis=1)
    a15 = float(tr.rolling(14).mean().iloc[-1])
    hh, ll = float(m["high"].iloc[-13:-1].max()), float(m["low"].iloc[-13:-1].min())
    dd = d[d.index.date < now_ist().date()] if d is not None else None
    pdh = float(dd["high"].iloc[-1]) if dd is not None and len(dd) else None
    pdl = float(dd["low"].iloc[-1]) if dd is not None and len(dd) else None
    pc = float(dd["close"].iloc[-1]) if dd is not None and len(dd) else None
    pct = (px / pc - 1) * 100 if pc else 0
    big = 0.5 if sym in INDEX4 else 1.0
    up = px > e21.iloc[-1] and e9.iloc[-1] > e21.iloc[-1]
    dn = px < e21.iloc[-1] and e9.iloc[-1] < e21.iloc[-1]
    why = []
    if dn and ((pdl and px < pdl) or pct <= -big or px < ll):
        side, now = "PE", True
        why.append(f"இன்று {pct:+.2f}%" + (f" · PDL ₹{pdl:,.2f} கீழ" if pdl and px < pdl else "") + " · 15-min EMA 9 < 21, price கீழ")
    elif up and ((pdh and px > pdh) or pct >= big or px > hh):
        side, now = "CE", True
        why.append(f"இன்று {pct:+.2f}%" + (f" · PDH ₹{pdh:,.2f} மேல" if pdh and px > pdh else "") + " · 15-min EMA 9 > 21, price மேல")
    else:
        side = "PE" if dn or (not up and pct < 0) else "CE"
        now = False
        why.append(f"இன்று {pct:+.2f}% · 15-min {'கீழ்' if dn else 'மேல்' if up else 'range'} — break-க்கு காத்திருக்கணும்")
    sg = 1 if side == "CE" else -1
    if now:
        entry = px
        stop = (float(m["low"].iloc[-6:].min()) - 0.2 * a15) if side == "CE" else (float(m["high"].iloc[-6:].max()) + 0.2 * a15)
    else:
        entry = hh if side == "CE" else ll
        stop = (entry - 1.2 * a15) if side == "CE" else (entry + 1.2 * a15)
    if sg * (entry - stop) < 0.6 * a15:
        stop = entry - sg * 0.6 * a15
    if sg * (entry - stop) > 1.5 * a15:                # v189: intraday stop never wider than 1.5 × 15-min ATR (SENSEX had a 0.9 % stop)
        stop = entry - sg * 1.5 * a15
    mids = []
    try:
        from krt import histintel as _HI
        if d is not None and len(d) > 120:
            mids = [z["mid"] for z in _HI.zones(d, float(_HI._atr(d).iloc[-1]))]
    except Exception:
        pass
    mids += [v for v in (pdh, pdl) if v]
    T = _t5r(entry, stop, side, mids)
    return {"side": side, "now": now, "entry": round(entry, 2), "stop": round(stop, 2), "targets": T, "pct": round(pct, 2), "pdh": pdh, "pdl": pdl,
            "hh": round(hh, 2), "ll": round(ll, 2), "atr15": round(a15, 2), "why": why, "trend15": "DOWN" if dn else "UP" if up else "RANGE",
            "trigger": None if now else f"₹{entry:,.2f} {'மேல' if side == 'CE' else 'கீழ'} 15-min close",
            "label": (f"{'🟢 BUY CE' if side == 'CE' else '🔴 BUY PE'} — இப்போ" if now else
                      f"{'🟢 CE READY ↑' if side == 'CE' else '🔴 PE READY ↓'} ₹{entry:,.2f} break ஆனா")}


def hist_simple(r):
    """v187 💬 the one box Mannan reads first: which side history favours, which strike, when to buy, targets, stop, how many days."""
    p, ln, o = r.get("plan") or {}, r.get("lean") or {}, r.get("option") or {}
    sel = o.get("sel") or {}
    side, sym = p.get("side") or ln.get("side"), r["symbol"]
    tp = r.get("tprob") or {}
    rows = tp.get("rows") or []
    now = r.get("decision") == side
    L = []
    it = r.get("intra")
    if it:
        io = it.get("option") or {}
        isel = io.get("sel") or {}
        L.append(f"⚡ இன்று (intraday, real-time): {it['label']} — {' · '.join(it['why'])}.")
        if isel.get("ltp") and io.get("decision") not in ("SKIP TRADE", "SMALL"):
            lot = isel.get("lot") or 0
            pr = [round((t - isel["ltp"]) * lot) for t in (isel.get("targets") or [])[:3]]
            L.append(f"👉 {'இப்போ வாங்கு' if it['now'] else 'break ஆனதும் வாங்கு'}: {sym} {isel['strike']:g} {it['side']} ({io.get('expiry')}) — premium ₹{isel['ltp']:g} · "
                     f"SL ₹{isel.get('sl')} · T ₹{' / ₹'.join(str(v) for v in (isel.get('targets') or [])[:3])} → 1 lot லாபம் ≈ ₹{pr[0]:,}"
                     + (f" / ₹{pr[-1]:,}" if len(pr) > 1 else "") + f" · நஷ்டம் ≈ ₹{isel.get('risk'):,} வரை.")
        elif io:
            L.append(f"⛔ Option: {io.get('why') or io.get('decision')}")
        L.append(f"🎯 Underlying T1–T5: ₹{' · ₹'.join(f'{t:,.2f}' for t in it['targets'])} · 🛑 SL ₹{it['stop']:,.2f} · இன்னைக்கே exit (3:20 PM).")
    L.append(f"{'' if it else f'Manan, {sym} — '}📜 Swing (5 வருட daily history): {side} பக்கம் ({ln.get('why') or '–'}).")
    if it and it["side"] != side:
        L.append(f"⚠ இன்று {it['side']} · swing {side} — எதிர் எதிர். இன்னைக்கு intraday {it['side']} மட்டும்; swing {side} அதோட trigger daily close ஆனா தான். ரெண்டையும் சேர்த்து வாங்காதீங்க.")
    if rows and rows[0].get("n"):
        L.append(f"📜 முன்னாடி இதே மாதிரி {rows[0]['n']} முறை: T1 {rows[0]['hit']} முறை hit ({rows[0]['rate']}%), SL {rows[0]['fail']} முறை"
                 + (" — sample குறைவு, நம்பகத்தன்மை குறைவு" if rows[0].get("low_sample") else "") + ".")
    if sel.get("ltp"):
        lot = sel.get("lot") or 0
        prof = [round((t - sel["ltp"]) * lot) for t in (sel.get("targets") or [])[:2]]
        L.append(f"👉 வாங்க வேண்டியது: {sym} {sel['strike']:g} {side} ({o.get('expiry')}) — இப்போ premium ₹{sel['ltp']:g}, 1 lot = {lot}.")
        L.append(("⏰ இப்பவே entry எடுக்கலாம் (setup confirm)." if now and o.get("decision") not in ("SKIP TRADE", "NO QUOTE") else
                  f"⏰ இப்போ வாங்க வேண்டாம் — {p.get('trigger') or 'confirm'} ஆன பிறகு தான் வாங்கணும்.") if o.get("decision") != "SKIP TRADE" else
                 f"⛔ SKIP TRADE — {o.get('why')}")
        if prof and o.get("decision") != "SKIP TRADE":
            L.append(f"🎯 Target: stock ₹{p['targets'][0]:,.2f} / ₹{p['targets'][1]:,.2f} → premium ₹{sel['targets'][0]:g} / ₹{sel['targets'][1]:g} → 1 lot லாபம் ≈ ₹{prof[0]:,} / ₹{prof[1]:,}.")
            L.append(f"🛑 SL: stock ₹{p['stop']:,.2f} daily close (premium ₹{sel.get('sl')}) → நஷ்டம் சுமார் ₹{sel.get('risk'):,} வரை.")
    else:
        L.append(f"🎯 Stock target ₹{' / ₹'.join(f'{t:,.2f}' for t in (p.get('targets') or [])[:2])} · SL ₹{p.get('stop')} — strike data இப்போ இல்லை (market நேரத்துல வரும்).")
    L.append(f"📅 Hold: {p.get('hold') or '–'}.")
    L.append("⚠ லாபம் guarantee இல்லை — history மட்டும். Paper-ல முதல்ல பாருங்க.")
    return L


def rise_scan(t):
    """🚀 every 5 min (9:30–15:00): which F&O stocks are RISING (or falling) with every box ticked — sector in the top 3, previous-day high
    AND previous-week high broken, volume ≥ 1.5× normal, price above VWAP, buyers in control (closing near the day high) — then the 5-min
    chart must confirm and the historical zones must leave room to the next resistance. Top 3 confirmed get a strike."""
    from krt import fullscan as _FS, histintel as HI_
    try:
        from krt.money import SECTOR as _SEC
    except Exception:
        _SEC = {}
    lq = _FS.C.get("live_q") or {}
    secs = {x["sector"]: x.get("pct") or 0 for x in (((STATE.get("full") or {}).get("money") or {}).get("sectors") or []) if x.get("sector")}
    rk = sorted(secs, key=lambda k: -secs[k])
    top_up, top_dn = set(rk[:3]), set(rk[-3:])
    _hd_load()
    rows = []
    today = t.date()
    for sym, q in lq.items():
        d = HD["daily"].get(sym)
        ltp, hi, lo = q.get("ltp") or 0, q.get("high") or 0, q.get("low") or 0
        if d is None or len(d) < 30 or not ltp or hi <= lo:
            continue
        d = d[d.index.date < today]
        if len(d) < 10:
            continue
        pdh, pdl = float(d["high"].iloc[-1]), float(d["low"].iloc[-1])
        wk = d[d.index >= (pd.Timestamp(today) - pd.Timedelta(days=pd.Timestamp(today).weekday() + 7))]
        wk = wk[wk.index < pd.Timestamp(today) - pd.Timedelta(days=pd.Timestamp(today).weekday())]
        if not len(wk):
            continue
        pwh, pwl = float(wk["high"].max()), float(wk["low"].min())
        sec = _SEC.get(sym)
        vr, vw = q.get("vol_ratio") or 0, q.get("vwap")
        pos = (ltp - lo) / (hi - lo)
        for side in ("CE", "PE"):
            up = side == "CE"
            ch = {"sector top 3": (sec in top_up and secs.get(sec, 0) > 0.2) if up else (sec in top_dn and secs.get(sec, 0) < -0.2),
                  "PDH break" if up else "PDL break": ltp > pdh if up else ltp < pdl,
                  "PWH break" if up else "PWL break": ltp > pwh if up else ltp < pwl,
                  "volume ≥1.5×": vr >= 1.5,
                  "VWAP": (ltp > vw if up else ltp < vw) if vw else False,
                  "buyers (day high அருகில்)" if up else "sellers (day low அருகில்)": pos >= 0.7 if up else pos <= 0.3,
                  "move ≥0.8%": (q.get("pct") or 0) >= 0.8 if up else (q.get("pct") or 0) <= -0.8}
            lvl = pdh if up else pdl
            far = abs(ltp / lvl - 1) * 100
            n = sum(ch.values())
            key2 = list(ch)[1]
            if n >= 5 and ch[key2] and ch["volume ≥1.5×"] and far <= 3:
                rows.append({"symbol": sym, "side": side, "ltp": ltp, "pct": q.get("pct"), "vol_ratio": vr, "sector": sec, "sec_pct": secs.get(sec),
                             "pdh": round(pdh, 2), "pdl": round(pdl, 2), "pwh": round(pwh, 2), "pwl": round(pwl, 2), "checks": ch, "n": n,
                             "far": round(far, 2), "score": n * 12 + min(16, vr * 4) - far * 2})
    rows.sort(key=lambda r: -r["score"])
    best, watch = [], []
    for r in rows[:12]:
        why = []
        try:
            ck = spider_chart(r["symbol"], r["side"])
            r["chart"] = {"verdict": ck.get("verdict"), "ok": ck.get("ok"), "text": ck.get("text")}
        except Exception:
            r["chart"] = {"verdict": "?", "ok": 0}
        if (r["chart"].get("verdict")) != "CONFIRMED":
            why.append(f"5-min chart confirm இல்லை ({r['chart'].get('ok')}/7)")
        df, _ = hist_daily(r["symbol"])
        room = None
        if df is not None:
            try:
                a_ = float(HI_._atr(df).iloc[-1])
                Z = [HI_.zone_stats(df, z, a_, r["ltp"]) for z in HI_.zones(df, a_)]
                nxt = sorted([z for z in Z if (z["lo"] > r["ltp"] if r["side"] == "CE" else z["hi"] < r["ltp"]) and z["touch"] >= 2],
                             key=lambda z: abs(z["mid"] - r["ltp"]))
                if nxt:
                    z = nxt[0]
                    room = round(abs(z["mid"] / r["ltp"] - 1) * 100, 2)
                    r["next_zone"] = {"lo": z["lo"], "hi": z["hi"], "touch": z["touch"], "reject": z["reject"], "bounce": z["bounce"], "room": room}
            except Exception:
                pass
        if room is not None and room < 1.2:
            why.append(f"அடுத்த historical {'resistance' if r['side'] == 'CE' else 'support'} {room}% தூரத்துல தான் — இடம் குறைவு")
        r["why_not"] = why
        (watch if why else best).append(r)
    for r in best[:3]:
        k = (r["symbol"], r["side"])
        c = HIX["optc"].get(k)
        if c and time.time() - c[0] < 600:
            r["opt"] = c[1]
            continue
        try:
            stop = r["pdh"] * 0.995 if r["side"] == "CE" else r["pdl"] * 1.005
            R_ = abs(r["ltp"] - stop)
            o = pat_option_plan(r["symbol"], r["side"], r["ltp"], stop, r["ltp"] + (2 * R_ if r["side"] == "CE" else -2 * R_), level=r["pdh"] if r["side"] == "CE" else r["pdl"],
                                status="BREAKOUT", near=True)
            r["opt"] = {"expiry": o.get("expiry"), "sel": o.get("sel"), "decision": o.get("decision"), "why": o.get("why")} if o.get("ok") else None
        except Exception:
            r["opt"] = None
        HIX["optc"][k] = (time.time(), r.get("opt"))
    HIX["rise"] = {"time": t.strftime("%H:%M"), "best": best[:3], "watch": (best[3:] + watch)[:8], "checked": len(lq), "candidates": len(rows),
                   "sectors": [{"sector": k, "pct": secs[k]} for k in rk[:4]] + [{"sector": k, "pct": secs[k]} for k in rk[-3:]],
                   "note": None if best else "NO TRADE — WAIT FOR BEST SETUP"}


def news_intel(t=None):
    """📰 every digest stock: today's move · what this stock did after past big same-direction days (real daily data) · 5 confirmations →
    option setup only when the PRICE confirms the news (level break + volume). News alone is never a call."""
    from krt import fullscan as _FS
    dg = NEWS.get("digest") or {}
    lq = _FS.C.get("live_q") or {}
    _hd_load()
    out = []
    for x in (dg.get("stocks") or [])[:14]:
        sym, sc = x["symbol"], x.get("score") or 0
        if abs(sc) < 2:
            continue
        side = "CE" if sc > 0 else "PE"
        q = lq.get(sym) or {}
        d = HD["daily"].get(sym)
        hist = None
        if d is not None and len(d) > 60:
            r = d["close"].pct_change() * 100
            idx = [i for i in range(1, len(d) - 3) if (r.iloc[i] >= 2 if sc > 0 else r.iloc[i] <= -2)]
            if idx:
                nx = [(d["close"].iloc[i + 3] / d["close"].iloc[i] - 1) * 100 for i in idx]
                cont = sum(1 for v in nx if (v > 0 if sc > 0 else v < 0))
                hist = {"n": len(idx), "cont": cont, "cont_pct": round(cont / len(idx) * 100), "avg3": round(float(np.mean(nx)), 2),
                        "low_sample": len(idx) < 8}
        dd = d[d.index.date < now_ist().date()] if d is not None else None
        pdh = float(dd["high"].iloc[-1]) if dd is not None and len(dd) else None
        pdl = float(dd["low"].iloc[-1]) if dd is not None and len(dd) else None
        ltp, vr, vw = q.get("ltp"), q.get("vol_ratio") or 0, q.get("vwap")
        ck = {"news பலமா (|score| ≥3)": abs(sc) >= 3,
              "historical reaction ஆதரவு": bool(hist and not hist["low_sample"] and hist["cont_pct"] >= 50),
              ("PDH break (chart)" if sc > 0 else "PDL break (chart)"): bool(ltp and (pdh and ltp > pdh if sc > 0 else pdl and ltp < pdl)),
              "volume ≥1.5×": vr >= 1.5,
              "VWAP பக்கம் சரி": bool(ltp and vw and (ltp > vw if sc > 0 else ltp < vw))}
        n = sum(ck.values())
        ev = " ".join(x.get("events") or []).lower()
        tag = ("RESULTS" if "result" in ev else "ORDER WIN" if "order" in ev else "BROKERAGE" if "broker" in ev or "rating" in ev
               else "DEAL" if "deal" in ev or "stake" in ev else "POSITIVE" if sc > 0 else "NEGATIVE")
        row = {"symbol": sym, "sector": x.get("sector"), "score": sc, "side": side, "tag": tag, "impact": "Bullish" if sc > 0 else "Bearish",
               "high": abs(sc) >= 5, "heads": x.get("heads") or [], "events": x.get("events") or [], "ltp": ltp, "pct": q.get("pct"),
               "vol_ratio": vr, "pdh": pdh, "pdl": pdl, "hist": hist, "checks": ck, "n": n, "setup": None}
        lvl = pdh if sc > 0 else pdl
        if ltp and lvl and ck[list(ck)[2]] and n >= 3:          # v267: 3/5 confirms (with the PDH / PDL break) → setup + call (was 4/5 → almost never)
            k = ("news", sym, side)
            c = HIX["optc"].get(k)
            if c and time.time() - c[0] < 600:
                row["setup"] = c[1]
            else:
                try:
                    stop = lvl * (0.995 if sc > 0 else 1.005)
                    R_ = abs(ltp - stop)
                    o = pat_option_plan(sym, side, ltp, stop, ltp + (2 * R_ if sc > 0 else -2 * R_), level=lvl, status="BREAKOUT", near=True)
                    row["setup"] = {"expiry": o.get("expiry"), "sel": o.get("sel"), "decision": o.get("decision"), "why": o.get("why")} if o.get("ok") else None
                except Exception:
                    row["setup"] = None
                HIX["optc"][k] = (time.time(), row["setup"])
        hs = (f"முன்னாடி இதே மாதிரி {'≥2% ஏற்றம்' if sc > 0 else '≥2% இறக்கம்'} வந்த {hist['n']} நாள்ல {hist['cont']} முறை அடுத்த 3 நாளும் அதே பக்கம் போச்சு "
              f"(சராசரி {hist['avg3']:+.1f}%)" + (" — sample குறைவு" if hist["low_sample"] else "")) if hist else "historical data இல்லை"
        if row["setup"]:
            g = f"Manan, {sym}-ல {'நல்ல' if sc > 0 else 'எதிர்மறை'} news + price-உம் confirm பண்ணுது ({n}/5). {hs}. Risk ₹2,500-க்குள்ள இருந்தா மட்டும் {side}."
        elif ltp and lvl:
            g = (f"Manan, {sym}-ல {'நல்ல' if sc > 0 else 'எதிர்மறை'} news வந்திருக்கு. {hs}. ஆனா ₹{lvl:,.2f} {'மேல' if sc > 0 else 'கீழ'} volume-உடன் போனா தான் {side} — "
                 f"இப்போ {n}/5 confirm. ஏற்கனவே பெரிய move வந்திருந்தா chase பண்ண வேண்டாம்.")
        else:
            g = f"Manan, {sym} news கவனிங்க — live price வந்ததும் confirm பார்க்கலாம். {hs}."
        row["tamil"] = g
        out.append(row)
    out.sort(key=lambda r: (-(r["setup"] is not None), -r["n"], -abs(r["score"])))
    try:
        news_calls_update(out)
    except Exception:
        traceback.print_exc()
    try:
        from krt import events as _EV
        res = [{"symbol": r.get("symbol"), "date": r.get("date"), "days": r.get("days"), "lean": ((r.get("ai") or {}).get("lean") if isinstance(r.get("ai"), dict) else None),
                "move": ((r.get("ai") or {}).get("exp_move") if isinstance(r.get("ai"), dict) else None)} for r in (_EV.STATE.get("results") or []) if (r.get("days") or 0) >= 0][:10]
    except Exception:
        res = []
    secs = {x["sector"]: x.get("pct") for x in (((STATE.get("full") or {}).get("money") or {}).get("sectors") or []) if x.get("sector")}
    sm = [{"sector": s_["sector"], "news": s_["score"], "n": s_["n"], "pct": secs.get(s_["sector"])} for s_ in (dg.get("sectors") or [])[:8]]
    NEWS["intel"] = {"time": now_ist().strftime("%H:%M"), "rows": out, "calls": list(NEWSC.get("list") or [])[:20], "sectors": sm, "market": dg.get("market"), "results": res,
                     "counts": {"all": len(out), "high": sum(1 for r in out if r["high"]), "results": sum(1 for r in out if r["tag"] == "RESULTS"),
                                "setups": sum(1 for r in out if r["setup"])},
                     "rule": "news = keyword score · historical = this stock's own past ≥2% days (next 3 sessions) · setup only when PDH / PDL breaks with "
                             "volume ≥1.5× and ≥4 of 5 checks · option = nearest expiry, 1-lot risk ≤ ₹2,500 · not a recommendation, paper first"}


def hist_loop():
    time.sleep(150)
    while True:
        t = now_ist()
        try:
            if market_open(t) and "09:30" <= t.strftime("%H:%M") <= "15:05" and not HIX["busy"]:
                HIX["busy"] = True
                try:
                    rise_scan(t)
                finally:
                    HIX["busy"] = False
            if NEWS.get("digest"):
                news_intel(t)
        except Exception:
            traceback.print_exc()
        time.sleep(300)


# ───────────── v179 ⏱ INTRADAY PATTERNS (5m · 15m) + 🎰 PATTERN JACKPOT alerts ─────────────
PJ = {"t": 0, "qt": 0, "busy": False, "list": [], "day": None, "scan": [], "time": None, "n": 0}
PJ_CFG = {"score": 85, "rr": 2.0, "dist": 1.5, "since": 2, "vol": 1.5, "day_max": 8, "every": 300,
          # v188 quality gate (from the 10–12-Dec losses: micro patterns, RSI-exhausted chases, ₹2 premiums, same stock twice, against NIFTY)
          "open_after": "09:45", "mv_stk": 0.6, "mv_idx": 0.25, "room_stk": 0.35, "room_idx": 0.15, "stop_stk": 0.3, "stop_idx": 0.12,
          "rsi_ce_max": 72, "rsi_pe_min": 28, "min_prem": 5.0, "min_t1": 1000, "zone_room": 0.4,
          "calls": False, "ready_alerts": False}        # v189: owner — pattern jackpot calls OFF (too many losses); patterns still shown


def pj_gate(r, ck, have_syms):
    """v188 🛡 why this jackpot should NOT be called (empty list = pass)."""
    C = PJ_CFG
    side, px = r["side"], float(r["px"])
    idx = r["sym"] in WT_IDX or r["mcx"]
    sg = 1 if side == "CE" else -1
    why = []
    mv = abs(r["target"] - r["level"]) / px * 100
    room = sg * (r["target"] - px) / px * 100
    stopd = sg * (px - r["stop"]) / px * 100
    if mv < (C["mv_idx"] if idx else C["mv_stk"]):
        why.append(f"pattern move {mv:.2f}% — ரொம்ப சின்னது (noise)")
    if room < (C["room_idx"] if idx else C["room_stk"]):
        why.append(f"target-க்கு {room:.2f}% தான் இடம் / ஏற்கனவே தாண்டிடுச்சு")
    if stopd < (C["stop_idx"] if idx else C["stop_stk"]):
        why.append(f"stop {stopd:.2f}% தூரம் — noise-லயே SL அடிக்கும்")
    rsi = (ck or {}).get("rsi")
    if rsi is not None and ((side == "CE" and rsi > C["rsi_ce_max"]) or (side == "PE" and rsi < C["rsi_pe_min"])):
        why.append(f"RSI {rsi} — move ஏற்கனவே முடிஞ்சது, chase வேண்டாம்")
    if not r["mcx"]:
        md = master_dir()
        if md.get("side") and md["side"] != side:
            why.append(f"market {md['dir']} ({md.get('why')}) — எதிர் பக்கம்")
    if r["sym"] in have_syms:
        why.append("இன்னைக்கு இதே stock-ல ஏற்கனவே call — ஒரு நாள் ஒரு தடவை தான்")
    try:
        d_ = HD["daily"].get(r["sym"]) if not idx else None
        if d_ is not None and len(d_) > 120:
            from krt import histintel as _HI
            d_ = d_[d_.index.date < now_ist().date()]
            a_ = float(_HI._atr(d_).iloc[-1])
            for z in _HI.zones(d_, a_):
                dz = sg * ((z["lo"] if side == "CE" else z["hi"]) - px) / px * 100
                if 0 < dz < C["zone_room"]:
                    why.append(f"historical {'resistance' if side == 'CE' else 'support'} ₹{z['lo']:.2f}–{z['hi']:.2f} {dz:.2f}% கிட்டயே இருக்கு")
                    break
    except Exception:
        pass
    return why
_AGG = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}


def _rs(df, rule):
    d = df.copy()
    if "volume" not in d.columns:
        d["volume"] = 0.0
    return d.resample(rule, origin="start_day", offset="15min").agg(_AGG).dropna()


def pat_intraday_scan():
    """every 5 min: the same pattern detectors on the 5-min and 15-min candles of every symbol the World Top scan already holds
    (F&O stocks · indices · MCX). 🎰 JACKPOT = pattern TRIGGERED in the last 2 candles · ≤ 1.5 % past the level · shape ≥ 85 ·
    R:R ≥ 2 · trigger volume ≥ 1.5× the 20-candle average (when volume exists) · not against the daily EMA-20 side → alert + option."""
    from krt import chartpat as CP, spider as SP
    from krt.calls import STORE as _S, CALLS_LOCK as _CL
    t = now_ist()
    day, hm = str(t.date()), t.strftime("%H:%M")
    d = _S.load()
    if PJ["day"] != day:
        PJ.update(day=day, list=[x for x in (d.get("pat_jackpot") or []) if x.get("date") == day])
    inst = load_inst(ROOT / "data" / "cache")
    mcxs = set((inst.get("mcx_fut") or {}).keys())
    mo = market_open(t)
    rows, new = [], []
    have = {x["id"] for x in PJ["list"]}
    for sym, (ts_, df5) in list(WT["frames"].items()):
        if df5 is None or len(df5) < 100:
            continue
        mcx = sym in mcxs
        if not (mo or (mcx and "09:00" <= hm <= "23:30")):
            continue
        dly = None
        try:
            dd = _wt_daily(sym) if not (mcx or sym in WT_IDX) else None
            if dd is not None and len(dd) > 25:
                dly = float(dd["close"].ewm(span=20).mean().iloc[-1])
        except Exception:
            dly = None
        for tf, rule in (("5m", None), ("15m", "15min")):
            try:
                df = df5.copy() if rule is None else _rs(df5, rule)
                if "volume" not in df.columns:
                    df["volume"] = 0.0
                if len(df) < 80:
                    continue
                a = CP.analyze(df.astype("float64"), sym, tf)
            except Exception:
                continue
            if not a:
                continue
            for p in a["all"]:
                if p["status"] not in ("BREAKOUT", "FORMING") or (p["status"] == "FORMING" and p["dist"] < -1.0):
                    continue
                side = p.get("side") or "CE"
                v = df["volume"].values
                k = int(p.get("since") or 1)
                avg = float(np.mean(v[-21 - k:-k])) if len(v) > 25 else 0
                vr = round(float(np.max(v[-k:])) / avg, 2) if avg > 0 else None
                px = float(df["close"].iloc[-1])
                agree = dly is None or (px >= dly if side == "CE" else px <= dly)
                jack = (PJ_CFG.get("calls", True) and hm >= "09:30" and not _spider_paused("jackpot") and p["status"] == "BREAKOUT" and k <= PJ_CFG["since"] and 0 <= p["dist"] <= PJ_CFG["dist"] and p["score"] >= PJ_CFG["score"]
                        and (p["plan"].get("rr") or 0) >= PJ_CFG["rr"] and (vr is None or vr >= PJ_CFG["vol"]) and agree)
                r = {"sym": sym, "tf": tf, "name": p["name"], "side": side, "status": p["status"], "dist": p["dist"], "score": p["score"],
                     "level": p["level"], "stop": p["plan"]["stop"], "target": p["plan"]["target"], "rr": p["plan"].get("rr"), "since": p.get("since"),
                     "vr": vr, "agree": agree, "jackpot": jack, "bar": str(df.index[-1])[:16], "px": round(px, 2), "mcx": mcx}
                rows.append(r)
                jid = f"{day}|{sym}|{side}|{p['name']}"
                if jack and hm < PJ_CFG["open_after"] and not mcx:
                    r["jackpot"] = jack = False
                    r["why_not"] = f"{PJ_CFG['open_after']}-க்கு முன்னாடி opening noise — skip"
                if jack and jid not in have:
                    ck_ = spider_chart(sym, side)             # v181: the 5-min chart must confirm the pattern's side too
                    r["chart"] = ck_.get("text")
                    if ck_["verdict"] != "CONFIRMED":
                        r["jackpot"] = jack = False
                        r["why_not"] = f"chart {ck_.get('ok')}/7 — not confirmed"
                    else:
                        g_ = pj_gate(r, ck_, {x["symbol"] for x in PJ["list"] if x.get("status") != "NO OPTION"} | {q[1]["sym"] for q in new})
                        if g_:
                            r["jackpot"] = jack = False
                            r["why_not"] = " · ".join(g_)
                if jack and jid not in have and len(PJ["list"]) + len(new) < PJ_CFG["day_max"]:
                    new.append((jid, r))
                    have.add(jid)
    # v185 ⏳ GET READY — tell it BEFORE the break: a pattern within 0.35 % of its level, shape ≥ 85, R:R ≥ 2, daily trend agrees and the
    # 5-min chart already leans that way (≥ 4 of 7) → "if a 5-min candle CLOSES beyond ₹level → buy" with the option, once per pattern a day
    ready = PJ.setdefault("ready", {})
    if PJ.get("ready_day") != day:
        PJ.update(ready_day=day, ready={})
        ready = PJ["ready"]
    for r in rows:
        if r["status"] != "FORMING" or not (-0.35 <= r["dist"] < 0) or r["score"] < 85 or (r.get("rr") or 0) < 2 or not r["agree"] or hm < "09:30":
            continue
        rk = f"{r['sym']}|{r['side']}|{r['name']}|{r['tf']}"
        if rk in ready:
            r["ready"] = True
            continue
        ck_ = spider_chart(r["sym"], r["side"])
        if ck_.get("ok", 0) < 4:
            continue
        r["ready"] = True
        ready[rk] = {"time": hm, "sym": r["sym"], "side": r["side"], "name": r["name"], "tf": r["tf"], "level": r["level"], "stop": r["stop"],
                     "target": r["target"], "chart": ck_.get("text")}
        txt = (f"⏳ GET READY · 🕒 {hm} · {r['sym']} {r['name']} ({r['tf']}) — {abs(r['dist'])}% from {'breakout' if r['side'] == 'CE' else 'breakdown'} ₹{r['level']}. "
               f"5-min candle ₹{r['level']} {'மேல' if r['side'] == 'CE' else 'கீழ'} close ஆனா {r['side']} buy · SL ₹{r['stop']} (underlying) · target ₹{r['target']}. "
               f"Close இல்லாம entry வேண்டாம். 📊 {ck_.get('text')}")
        if not PJ_CFG.get("ready_alerts", True):
            continue
        try:
            from krt.notify import both as _nb
            _nb(txt, f"pjr|{day}|{rk}", False)
        except Exception:
            pass
        SPD.setdefault("ext", []).append(SP._msg("ready", txt, "warn", f"pjr|{day}|{rk}"))
    rows.sort(key=lambda r: (not r["jackpot"], r["status"] != "BREAKOUT", not r.get("ready"), -r["score"]))
    # v183: every TRIGGERED intraday pattern shows its option (strike · premium · SL · targets) right on the card — cached 5 min
    oc = PJ.setdefault("optc", {})
    n_o = 0
    for r in rows:
        if r["status"] != "BREAKOUT" or n_o >= 12:
            continue
        n_o += 1
        ck = f"{r['sym']}|{r['side']}"
        hit = oc.get(ck)
        if not hit or time.time() - hit[0] > 300:
            o_ = None
            try:
                fo = fit_option(r["sym"], r["side"], r["px"], r["stop"], r["mcx"])
                if fo and fo[2]:
                    st_, q_, pl_, bad_, otm_ = fo
                    o_ = {"strike": st_.get("strike"), "expiry": st_.get("expiry"), "ltp": q_.get("ltp"), "entry": pl_["entry"], "sl": pl_["sl"],
                          "targets": pl_["targets"], "lot": st_.get("lot"), "risk": pl_["risk_lot"], "token": str(st_.get("token")), "exch": st_.get("exch"),
                          "contract": st_.get("contract"), "bad": bad_}
            except Exception:
                o_ = None
            hit = (time.time(), o_)
            oc[ck] = hit
        r["opt"] = hit[1]
    PJ.update(scan=rows[:150], time=hm, t=time.time())
    for jid, r in new:
        o = None
        try:
            o = fit_option(r["sym"], r["side"], r["px"], r["stop"], r["mcx"])
        except Exception:
            traceback.print_exc()
        x = {"id": jid, "date": day, "time": hm, "symbol": r["sym"], "tf": r["tf"], "pattern": r["name"], "side": r["side"], "spot": r["px"],
             "level": r["level"], "ul_stop": r["stop"], "ul_target": r["target"], "score": r["score"], "rr": r["rr"], "vr": r["vr"],
             "seg": "MCX" if r["mcx"] else ("INDEX" if r["sym"] in WT_IDX else "STOCK"), "status": "NO OPTION", "chart": r.get("chart")}
        if o and o[2] and not o[3]:
            st, q, plan, bad, otm = o
            t1p = round((plan["targets"][0] - plan["entry"]) * (st.get("lot") or 0))
            if x["seg"] == "STOCK" and plan["entry"] < PJ_CFG["min_prem"]:
                o = (st, q, plan, f"premium ₹{plan['entry']} — ₹{PJ_CFG['min_prem']:g}-க்கு கீழ (spread / noise அதிகம்)", otm)
            elif t1p < PJ_CFG["min_t1"]:
                o = (st, q, plan, f"T1 லாபம் 1 lot ₹{t1p:,} — ₹{PJ_CFG['min_t1']:,}-க்கு கீழ, worth இல்லை", otm)
        if o and o[2] and not o[3]:
            st, q, plan, bad, otm = o
            x.update(strike=st.get("strike"), expiry=st.get("expiry"), contract=st.get("contract"), token=str(st.get("token")), exch=st.get("exch"),
                     lot=st.get("lot"), entry=plan["entry"], sl=plan["sl"], sl0=plan["sl"], targets=plan["targets"], risk=plan["risk_lot"],
                     status="OPEN", ltp=plan["entry"], pnl=0, hi=plan["entry"], otm=otm)
        else:
            x["why"] = (o and o[3]) or "no live option quote"
        PJ["list"].append(x)
        txt = (f"🎰 PATTERN JACKPOT · 🕒 {hm} · {x['symbol']} {x['pattern']} ({x['tf']}) {'BREAKOUT' if x['side'] == 'CE' else 'BREAKDOWN'} at ₹{x['level']}"
               + (f"\nBUY {x['symbol']} {x['strike']:g} {x['side']} ({x['expiry']}) · Entry ₹{x['entry']} · SL ₹{x['sl']} · T ₹{' / ₹'.join(str(v) for v in x['targets'])}"
                  f" · 1-lot risk ₹{x['risk']:,}" if x["status"] == "OPEN" else f"\noption: {x.get('why')}")
               + f"\nshape {x['score']} · R:R {x['rr']} · volume {x['vr'] or '–'}× · paper first — pattern base rates are not a promise")
        try:
            from krt.notify import both as _nb
            _nb(txt, f"pj|{jid}", True)
        except Exception:
            pass
        SPD.setdefault("ext", []).append(SP._msg("jackpot", txt.replace("\n", " · "), "critical", f"pj|{jid}"))
    ch = bool(new)
    ch = _track_prem(PJ["list"], hm) or ch
    if ch:
        try:
            with _CL:
                d["pat_jackpot"] = [x for x in (d.get("pat_jackpot") or []) if x.get("date") != day and x.get("date", "") >= str((t - pd.Timedelta(days=45)).date())] + PJ["list"]
                _S.dirty = True
        except Exception:
            traceback.print_exc()


def pat_intraday_loop():
    time.sleep(120)
    while True:
        try:
            t = now_ist()
            hm = t.strftime("%H:%M")
            if t.weekday() < 5 and "09:15" <= hm <= "23:30":
                if time.time() - PJ["t"] > PJ_CFG["every"] and not PJ["busy"]:
                    PJ["busy"] = True
                    try:
                        pat_intraday_scan()
                    finally:
                        PJ["busy"] = False
                elif time.time() - PJ["qt"] > 30 and any(x.get("status") in ("OPEN", "T1 HIT") for x in PJ["list"]):
                    PJ["qt"] = time.time()
                    if _track_prem(PJ["list"], hm):
                        from krt.calls import STORE as _S, CALLS_LOCK as _CL
                        with _CL:
                            dd = _S.load()
                            dd["pat_jackpot"] = [x for x in (dd.get("pat_jackpot") or []) if x.get("date") != PJ["day"]] + PJ["list"]
                            _S.dirty = True
        except Exception:
            traceback.print_exc()
        time.sleep(30)


PTF = {}


def pat_tf(sym, tf):
    """⏱ one stock / index / MCX on 5m · 15m · 1h · 1D · 1W with the same pattern detectors (threshold scaled for the candle size)."""
    from krt import chartpat as CP, fullscan as _FS
    sym = re.sub(r"[^A-Z0-9&\-]", "", str(sym or "").upper())
    inst = load_inst(ROOT / "data" / "cache")
    t = now_ist()
    t0 = t.tz_localize(None)
    mcx = sym in (inst.get("mcx_fut") or {})
    ex, tok = ("MCX", inst["mcx_fut"][sym][0]) if mcx else (__import__("krt.instruments", fromlist=["INDEX_SPOT"]).INDEX_SPOT.get(sym) or ("NSE", (inst.get("eq") or {}).get(sym)))
    df = None
    if tf in ("5m", "15m"):
        df = WT["frames"].get(sym, (0, None))[1]
        if (df is None or len(df) < 100) and angel_configured() and tok:
            df = get_angel().candles(ex, tok, "FIVE_MINUTE", t0 - pd.Timedelta(days=8 if tf == "5m" else 20), t0)
        if df is not None and tf == "15m":
            df = _rs(df, "15min")
    elif tf == "1m":                                   # v187
        if angel_configured() and tok:
            df = get_angel().candles(ex, tok, "ONE_MINUTE", t0 - pd.Timedelta(days=3), t0)
            if df is not None:
                df = df.tail(400)
    elif tf in ("1h", "4h"):
        if angel_configured() and tok:
            df = get_angel().candles(ex, tok, "ONE_HOUR", t0 - pd.Timedelta(days=60 if tf == "1h" else 200), t0)
            if df is not None and tf == "4h" and len(df):
                d_ = df.copy()
                if "volume" not in d_.columns:
                    d_["volume"] = 0.0
                d_["_s"] = [i.normalize() + (pd.Timedelta(hours=9, minutes=15) if (i.hour * 60 + i.minute) < 13 * 60 + 15 else pd.Timedelta(hours=13, minutes=15))
                            for i in d_.index]                 # 2 bars a day: 9:15–13:15 · 13:15–close (MCX: 4-hour blocks from the session start)
                if mcx:
                    d_["_s"] = [i.normalize() + pd.Timedelta(hours=9) + pd.Timedelta(hours=4 * max(0, (i.hour - 9) // 4)) for i in d_.index]
                df = d_.groupby("_s").agg({k: v for k, v in _AGG.items() if k in d_.columns})
    else:
        df = HD["daily"].get(sym)
        if df is None:
            b = (_FS.C.get("bars") or {}).get(sym)
            if b and len(b.get("c") or []) > 60:
                df = pd.DataFrame({"open": b["o"], "high": b["h"], "low": b["l"], "close": b["c"], "volume": b.get("v") or [0] * len(b["c"])},
                                  index=pd.to_datetime(b["t"]))
        if (df is None or len(df) < 200) and angel_configured() and tok:
            try:
                df = get_angel().candles(ex, tok, "ONE_DAY", t0 - pd.Timedelta(days=520 if tf == "1W" else 400), t0)
            except Exception:
                pass
        if df is not None and tf == "1W":
            df = df.resample("W-FRI").agg({k: v for k, v in _AGG.items() if k in df.columns}).dropna()
    if df is None or not len(df):
        return {"ok": False, "msg": f"no {tf} candles for {sym}"}
    df = df[~df.index.duplicated()].sort_index().astype("float64")
    if "volume" not in df.columns:
        df["volume"] = 0.0
    a = CP.analyze(df, sym, tf) if len(df) >= 80 else None
    if not a:
        K = df.tail(260)
        a = {"sym": sym, "best": None, "all": [], "close": round(float(df["close"].iloc[-1]), 2), "date": str(df.index[-1])[:16],
             "daily": [[(str(i.date()) if (i.hour, i.minute) == (0, 0) else i.strftime("%Y-%m-%d %H:%M")), round(float(r.open), 2), round(float(r.high), 2),
                        round(float(r.low), 2), round(float(r.close), 2), float(r.volume or 0), str(i.date())] for i, r in K.iterrows()]}
    return {"ok": True, "sym": sym, "tf": tf, "a": a, "n": len(df)}


def pat_jackpot_state():
    from krt.calls import STORE as _S
    d = _S.load()
    day = str(now_ist().date())
    hist = [x for x in (d.get("pat_jackpot") or []) if x.get("date") != day][-60:]
    allx = hist + PJ["list"]
    done = [x for x in allx if x.get("status") not in ("OPEN", "T1 HIT", "NO OPTION") and x.get("pnl") is not None]
    w = sum(1 for x in done if (x.get("pnl") or 0) > 0)
    return {"today": list(reversed(PJ["list"])), "history": list(reversed(hist))[:40], "scan": PJ["scan"][:120], "time": PJ["time"], "paused": _spider_paused("jackpot"),
            "ready": sorted((PJ.get("ready") or {}).values(), key=lambda r: r["time"], reverse=True)[:20],
            "record": {"n": len(done), "wins": w, "win": round(w / len(done) * 100) if done else None, "net": round(sum(x.get("pnl") or 0 for x in done))},
            "rule": "every 5 min on 5-min + 15-min candles of every symbol in the World Top scan · from 9:30 (first 15 min skipped) · 5-min chart must CONFIRM (≥ 5 of 7) · stops after 2 SL a day · 🎰 JACKPOT = triggered in the last 2 candles · ≤ 1.5 % past "
                    "the level · shape ≥ 85 · R:R ≥ 2 · trigger volume ≥ 1.5× (if volume exists) · same side as the daily EMA-20 · option on the same "
                    "chart stop (further OTM if 1 lot > ₹2,500) · max 12 a day · paper first"}


def patterns_state():
    return {"day": PT["day"], "time": PT["time"], "list": PT["list"], "bt": PT["bt"], "busy": PT["busy"], "src": PT.get("src"), "jackpot": pat_jackpot_state(),
            "rule": "daily candles · Cup & Handle · Range box · Double bottom / top · Head & Shoulders / inverse · Ascending / Descending / "
                    "Symmetrical triangle · Bull / Bear flag — found from swing points with data up to today only · 🟢 BUY = daily CLOSE above the "
                    "level (CE) · 🔴 SELL = daily CLOSE below the level (PE) · stop / target = measured move · base rate = same rules on past "
                    "triggers (target vs stop within 40 sessions) — not a promise"}


def holding_loop():
    time.sleep(90)
    while True:
        try:
            t = now_ist()
            _hd_load()
            if not PT["list"] and not PT["busy"]:              # v177: patterns first (full-scan bars) — don't wait for the holding fetch
                PT["busy"] = True
                try:
                    chartpat_run(t)
                except Exception:
                    traceback.print_exc()
                finally:
                    PT["busy"] = False
            if _mkt_hours(t) and (not _core_ready() or not _bg_heavy_ok()) and len(HD.get("daily") or {}) < 50:
                time.sleep(60)                         # v215: let the deep scan + market memory finish first after a restart
                continue
            if angel_configured() and not HD["busy"]:      # v177: no longer skipped when RAM is high (it never ran on Render)
                HD["busy"] = True
                try:
                    new = holding_fetch(t)
                    if new or HD["day"] != _hd_session_day(t) or not HD["picks"] and HD["daily"]:
                        holding_run(t)
                    if PT["day"] != _hd_session_day(t) or (market_open(t) and any(a.get("opt") is None and a.get("opt_why") for a in PT["list"][:20])
                                                            and time.time() % 3600 < 600):
                        PT["busy"] = True
                        try:
                            chartpat_run(t)                # v174 📐 daily patterns + options
                        finally:
                            PT["busy"] = False
                    elif market_open(t) and any(not p_.get("opt") for p_ in HD.get("picks") or []):
                        holding_run(t)                 # v170: options had no quote (pre-open) → fit again once the market trades
                    else:
                        holding_track(t)
                finally:
                    HD["busy"] = False
        except Exception as e:
            HD["err"] = str(e)[:120]
            traceback.print_exc()
        time.sleep(600)


def holding_state():
    from krt import holding as H
    _hd_load()
    q = {}
    try:
        toks = [((c.get("opt") or {}).get("exch") or "NFO", (c.get("opt") or {}).get("token")) for c in HD["calls"][:20]
                if c.get("status") in ("OPEN", "T1 HIT", "T2 HIT") and (c.get("opt") or {}).get("token")]
        q = opt_quotes(toks) if toks else {}
    except Exception:
        pass
    calls = []
    for c in HD["calls"][:40]:
        x = dict(c)
        o_ = x.get("opt") or {}
        lt = (q.get(str(o_.get("token"))) or {}).get("ltp")
        if lt:
            x["opt_ltp"] = lt
            x["opt_pnl"] = round((lt - o_["entry"]) * (o_.get("lot") or 0))
        calls.append(x)
    done = [c for c in HD["calls"] if c.get("result") is not None]
    eng = [{"key": k, "name": H.ENGINES[k.split("|")[0]][0], "side": k.split("|")[1], **v} for k, v in (HD["bt"] or {}).items()]
    return {"time": HD["time"], "session": HD["day"], "stocks": len(HD["daily"]), "total": HD.get("total"), "busy": HD["busy"], "err": HD["err"],
            "picks": HD["picks"], "unproven": HD.get("unproven") or [], "watch": HD["watch"], "calls": calls, "engines": eng, "not_possible": H.NOT_POSSIBLE,
            "record": {"closed": len(done), "wins": sum(1 for c in done if c["result"] > 0), "net_r": round(sum(c["result"] for c in done), 1)},
            "cfg": H.CFG}


LIB_CAP = 6
LIB_BT_VER = 169
LIB = {"day": None, "shadow": [], "calls": [], "seen": set(), "fit": {}, "bt_day": None, "loaded": False}


def _lib_restore():
    """bt verdicts + learned mistakes from disk, live forward-test results from the store (survive restarts)."""
    from krt import lib200 as L
    if LIB["loaded"]:
        return
    LIB["loaded"] = True
    try:
        j = json.loads((ROOT / "data" / "cache" / "lib200_bt.json").read_text())
        L.STATE.update(bt=j.get("bt"), bt_time=j.get("time"), learn=j.get("learn") or {})
        LIB["bt_day"] = j.get("day") if j.get("ver") == LIB_BT_VER else None     # v169: re-run once with the TRIAL tier
    except Exception:
        pass
    try:
        from krt.calls import STORE as _S
        L.STATE["live"] = (_S.load().get("lib200_live") or {})
    except Exception:
        pass
    L.STATE["status"] = L.update_status(L.STATE.get("bt"), L.STATE.get("live") or {})


def lib_bt_run(raw):
    from krt import lib200 as L
    day = str(now_ist().date())
    if LIB["bt_day"] == day:
        return
    bt = L.backtest(raw, step_min=15, pause=0.002)
    cl = L.classify(bt)
    learn = L.learn_from(bt)
    L.STATE.update(bt=cl, bt_time=real_hms(), learn=learn)
    L.STATE["status"] = L.update_status(cl, L.STATE.get("live") or {})
    LIB["bt_day"] = day
    try:
        (ROOT / "data" / "cache" / "lib200_bt.json").write_text(json.dumps({"day": day, "ver": LIB_BT_VER, "time": real_hms(), "bt": cl, "learn": learn}, default=str))
    except Exception:
        pass


def lib_scan(t0, lq):
    """📚 every library rule on every cached frame (no extra broker calls).
    • EVERY signal → forward test (tracked on the underlying: SL = rule's invalidation · target 2R · 15:15 close) → self-correction.
    • Only LIVE rules (passed the walk-forward test, not demoted by live losses) whose signal is with today's direction and not in a
      learned-mistake condition become calls — option fitted, logged with time, phone + voice once."""
    from krt import lib200 as L, worldtop as W
    _lib_restore()
    day = str(t0.date())
    if LIB["day"] != day:
        LIB.update(day=day, shadow=[], calls=[], seen=set(), fit={})
        try:
            from krt.calls import STORE as _S
            d_ = _S.load()
            LIB["calls"] = [x for x in (d_.get("lib200_calls") or []) if x.get("date") == day]
            LIB["shadow"] = [x for x in (d_.get("lib200_shadow") or []) if x.get("date") == day]
            LIB["seen"] = {x["key"] for x in LIB["shadow"]}
        except Exception:
            pass
    md = master_dir()
    hm = t0.strftime("%H:%M")
    cands = []
    for sym, (ft, d5) in list(WT["frames"].items()):
        if time.time() - ft > 600 or d5 is None or len(d5) < 60:
            continue
        mcx = sym in WT_MCX
        if not mcx and not ("09:30" <= hm <= "14:45"):
            continue
        try:
            X = W.context(d5)
            sigs = L.evaluate(X)
        except Exception:
            continue
        for k, sg in sigs.items():
            n, name, fam, _ = L.BYKEY[k]
            key = f"{day}|{k}|{sym}|{sg['side']}"
            tags = L._tags(X, sg["side"], fam)
            if key not in LIB["seen"]:
                LIB["seen"].add(key)
                e = X["px"]
                R = abs(e - sg["inv"])
                LIB["shadow"].append({"key": key, "date": day, "k": k, "sym": sym, "side": sg["side"], "entry": e, "inv": sg["inv"],
                                      "tgt": e + 2 * R if sg["side"] == "CE" else e - 2 * R, "time": hm, "tags": tags, "r": None,
                                      "mcx": mcx})
            st = (L.STATE.get("status") or {}).get(k) or {}
            if st.get("status") not in ("LIVE", "TRIAL"):
                continue
            veto = L.vetoed(k, tags)
            against = (not mcx) and md.get("side") and sg["side"] != md["side"]
            cands.append({"key": key, "k": k, "num": n, "name": name, "fam": fam, "sym": sym, "side": sg["side"], "why": sg["why"],
                          "spot": X["px"], "inv": sg["inv"], "tags": tags, "veto": veto, "against": bool(against), "mcx": mcx,
                          "exp": ((st.get("bt") or {}).get("exp_r") or 0) + (1 if st.get("status") == "LIVE" else 0), "bt": st.get("bt"),
                          "live": st.get("live"), "time": hm, "tier": st.get("status")})
    # forward-test bookkeeping (self-correction)
    changed = False
    for x in LIB["shadow"]:
        if x["r"] is not None:
            continue
        fr = WT["frames"].get(x["sym"])
        px = float(fr[1]["close"].iloc[-1]) if fr else None
        if not px:
            continue
        R = abs(x["entry"] - x["inv"]) or 1
        up = x["side"] == "CE"
        if (up and px <= x["inv"]) or (not up and px >= x["inv"]):
            x["r"] = -1.0
        elif (up and px >= x["tgt"]) or (not up and px <= x["tgt"]):
            x["r"] = 2.0
        elif not x.get("mcx") and hm >= "15:15":
            x["r"] = round(((px - x["entry"]) if up else (x["entry"] - px)) / R, 3)
        if x["r"] is not None:
            x["closed"] = hm
            L.STATE.setdefault("live", {}).setdefault(x["k"], []).append({"d": day, "r": x["r"], "sym": x["sym"], "tags": x["tags"]})
            L.STATE["live"][x["k"]] = L.STATE["live"][x["k"]][-80:]
            changed = True
    if changed:
        L.STATE["status"] = L.update_status(L.STATE.get("bt"), L.STATE["live"])
        live_learn = L.learn_from({k: v for k, v in L.STATE["live"].items()})
        for k, v in live_learn.items():                  # live mistakes add to the backtest-learned ones
            L.STATE.setdefault("learn", {}).setdefault(k, {}).update(v)
    # calls: LIVE + with the day + not a learned mistake → best 3 fitted per pass
    good = [c for c in cands if not c["veto"] and not c["against"] and c["key"] not in {x["key"] for x in LIB["calls"]}
            and not any(x["sym"] == c["sym"] for x in LIB["calls"] if x.get("status") == "OPEN")]
    good.sort(key=lambda c: -c["exp"])
    room = max(0, LIB_CAP - len(LIB["calls"]))                 # v169: max 6 library calls a day (quality over quantity)
    for c in good[:min(3, room)]:
        try:
            fo = LIB["fit"].get(c["key"]) or fit_option(c["sym"], c["side"], c["spot"], c["inv"], mcx=c["mcx"], max_otm=8 if c["mcx"] else 4)
            LIB["fit"][c["key"]] = fo
        except Exception:
            fo = None
        if not fo:
            continue
        st_, q_, plan, bad, otm = fo
        if bad or not plan:
            continue
        try:
            from krt.calls import plan_sane as _ps
            if _ps({"entry": plan.get("entry"), "sl": plan.get("sl"), "targets": plan.get("targets")}):
                continue
        except Exception:
            pass
        x = dict(c, date=day, status="OPEN", result=None, strike=st_.get("strike"), expiry=st_.get("expiry"), token=st_.get("token"),
                 exch=st_.get("exch"), contract=st_.get("contract"), lot=st_.get("lot"), plan=plan, ltp=q_.get("ltp"),
                 max_risk=plan.get("risk_lot"), market="COMMODITY" if c["mcx"] else "INDEX" if c["sym"] in WT_IDX else "STOCK")
        LIB["calls"].insert(0, x)
        try:
            from krt.notify import both as _nb
            _nb(f"📚 #{c['num']} {c['name']} · {'LIVE rule' if c.get('tier') == 'LIVE' else '🧪 TRIAL rule (not yet proven)'}\n{c['sym']} {x['strike']:g} {c['side']} · Entry ₹{plan.get('entry')} · SL ₹{plan.get('sl')}"
                f" · T ₹{' / ₹'.join(str(v) for v in (plan.get('targets') or [])[:3])}\n🕒 {hm} · backtest {(c['bt'] or {}).get('trades')} trades "
                f"{(c['bt'] or {}).get('win_pct')}% win", f"lib|{c['key']}", True)
        except Exception:
            pass
    for c in [c for c in LIB["calls"] if c.get("status") == "OPEN"]:
        fr = WT["frames"].get(c["sym"])
        px = float(fr[1]["close"].iloc[-1]) if fr else None
        if not px:
            continue
        up = c["side"] == "CE"
        R = abs(c["spot"] - c["inv"]) or 1
        if (up and px <= c["inv"]) or (not up and px >= c["inv"]):
            c.update(status="SL HIT", result=-1.0)
        elif (up and px >= c["spot"] + 2 * R) or (not up and px <= c["spot"] - 2 * R):
            c.update(status="TARGET 2R", result=2.0)
        elif not c["mcx"] and hm >= "15:15":
            c.update(status="CLOSED 15:15", result=round(((px - c["spot"]) if up else (c["spot"] - px)) / R, 2))
    # v171: option P&L per library call (1 lot) — what the user would really see on the option, not only R on the underlying
    try:
        oc = [c for c in LIB["calls"] if c.get("token") and (c.get("status") == "OPEN" or c.get("opt_ltp") is None)]
        q = opt_quotes([(c.get("exch"), c.get("token")) for c in oc]) if oc else {}
        for c in oc:
            lt = (q.get(c["token"]) or {}).get("ltp")
            if not lt:
                continue
            pl = c.get("plan") or {}
            e_ = float(pl.get("entry") or 0)
            c["opt_ltp"] = round(float(lt), 2)
            c["opt_hi"] = max(float(c.get("opt_hi") or 0), float(lt))
            c["t_hit"] = sum(1 for v in (pl.get("targets") or []) if v and c["opt_hi"] >= float(v))
            if e_:
                c["opt_pnl"] = round((float(lt) - e_) * float(c.get("lot") or 1))
    except Exception:
        traceback.print_exc()
    for c in LIB["calls"]:
        pl = c.get("plan") or {}
        c["entry_state"] = entry_state(pl.get("entry"), pl.get("sl"), c.get("opt_ltp") or c.get("ltp"), (pl.get("targets") or [None])[0],
                                       c.get("status"), c.get("time"), t0)
    LIB["cands"] = cands[:30]
    try:
        from krt.calls import STORE as _S, CALLS_LOCK as _CL
        with _CL:
            d_ = _S.load()
            d_["lib200_live"] = L.STATE.get("live") or {}
            d_["lib200_calls"] = [x for x in (d_.get("lib200_calls") or []) if x.get("date") != day][-200:] + LIB["calls"]
            d_["lib200_shadow"] = LIB["shadow"][-400:]
            _S.dirty = True
    except Exception:
        pass


def entry_state(entry, sl, ltp, t1, status, call_hm, now=None, fresh=15):
    """v171: ONE rule for every box — can this call still be taken right now?
    LIVE  = open · ≤ 15 min old · premium between SL and entry +5 %  (⚡ orange blink)
    WAIT  = open · premium ran > 5 % above entry but still below T1 — wait for a dip to entry
    LATE  = older than 15 min, or premium already near / past T1 — don't chase
    SL / DONE = closed"""
    st = str(status or "OPEN").upper()
    if "SL" in st and "TRAIL" not in st:
        return {"s": "SL", "txt": "❌ SL hit — closed"}
    if st not in ("OPEN", "T1 HIT", "T2 HIT", "TRAIL SL", "RUNNING", "LIVE"):
        return {"s": "DONE", "txt": "✔ closed — " + st.lower()}
    try:
        e, l = float(entry), float(ltp)
    except Exception:
        return {"s": "WAIT", "txt": "⏳ waiting for price"}
    now = now or now_ist()
    try:
        age = (pd.Timestamp(now).tz_localize(None) - pd.Timestamp(f"{pd.Timestamp(now).date()} {str(call_hm)[:5]}")).total_seconds() / 60
    except Exception:
        age = 0
    run = (l / e - 1) * 100 if e else 0
    try:
        t1f = float(t1)
    except Exception:
        t1f = None
    if sl is not None and l <= float(sl):
        return {"s": "SL", "txt": "❌ below SL — skip", "run": round(run, 1)}
    if t1f and l >= e + 0.7 * (t1f - e):
        return {"s": "LATE", "txt": f"⛔ LATE — premium {run:+.0f}% already near T1, don't chase", "run": round(run, 1), "age": round(age)}
    if age > fresh:
        return {"s": "LATE", "txt": f"⛔ LATE — call came {round(age)} min ago", "run": round(run, 1), "age": round(age)}
    if run > 5:
        return {"s": "WAIT", "txt": f"⏳ WAIT — premium {run:+.0f}% over entry, take only near ₹{e:g}", "run": round(run, 1), "age": round(age)}
    return {"s": "LIVE", "txt": f"⚡ LIVE ENTRY — {round(age)} min old · premium {run:+.0f}%", "run": round(run, 1), "age": round(age)}


S4 = {"day": None, "calls": [], "watch": [], "last": {}, "bt": None, "bt_day": None, "bt_busy": False, "time": None, "seen": set()}
S4_CAP = 4


def s4_option(sym, side, spot, ul_sl, ul_t, mcx=False):
    """Strategy 4 option rule: ATM / slightly ITM, |delta| 0.45–0.70, spread checked, then the Risk Guardian (₹2,500 incl. costs, R:R ≥ 1:2).
    Premium plan = LTP ± delta × underlying distance (structure stop, structure targets). Oversized contracts are rejected, never squeezed."""
    from krt import instruments as INS, chief as CH
    from krt.command import _greeks
    inst = load_inst(ROOT / "data" / "cache")
    exp, rows = INS.contracts(inst, sym, 2)
    rows = [r for r in rows if r[4] == side]
    if not rows:
        return None, "no option contract"
    rows.sort(key=lambda r: abs(float(r[3]) - spot))
    near = rows[:7]
    q = opt_quotes([(r[6], r[0]) for r in near])
    best, why = None, "no strike with |delta| 0.45–0.70"
    now = now_ist()
    for r in near:
        tok, ctr, ex_, k, sd, lot, exch = r[:7]
        qq = q.get(str(tok)) or {}
        lt = qq.get("ltp")
        if not lt:
            continue
        g = _greeks(lt, spot, float(k), ex_, side, now) or {}
        dl = abs(g.get("delta") or 0)
        if not (0.45 <= dl <= 0.70):
            continue
        bid, ask = qq.get("bid"), qq.get("ask")
        spr = round((ask - bid) / lt * 100, 2) if bid and ask and lt else None
        sl_p = round(max(0.05, lt - dl * abs(spot - ul_sl)), 2)
        T = [round(lt + dl * abs(t - spot), 2) for t in ul_t]
        c = {"entry": lt, "sl": sl_p, "targets": T, "lot": lot, "exch": exch, "spread_pct": spr, "expiry": ex_}
        gt = CH.risk_gate(c, now)
        rr2 = gt.get("rr2") or 0
        if rr2 < 2:
            gt["ok"] = False
            gt["reasons"] = gt.get("reasons", []) + [f"R:R {rr2} < 1:2 at worst entry"]
        cand = {"strike": float(k), "token": tok, "contract": ctr, "expiry": ex_, "lot": lot, "exch": exch, "ltp": lt, "delta": g.get("delta"),
                "theta": g.get("theta"), "gamma": g.get("gamma"), "iv": g.get("iv"), "spread_pct": spr, "entry": lt, "sl": sl_p, "targets": T, "gate": gt}
        if gt["ok"] and (best is None or abs(dl - 0.55) < abs(abs(best["delta"] or 0) - 0.55)):
            best = cand
        elif not gt["ok"]:
            why = f"{float(k):g} {side} Δ{dl:.2f}: " + "; ".join(gt["reasons"][:2])
    return best, (None if best else why)


def s4_scan(t0):
    """🎯 Strategy 4 V2.0 on every cached 5-min frame (no extra broker calls for candles). Closed bars only."""
    from krt import sniper4 as SN
    from krt.calls import STORE as _S, CALLS_LOCK as _CL
    day = str(t0.date())
    hm = t0.strftime("%H:%M")
    if S4["day"] != day:
        d_ = _S.load()
        S4.update(day=day, calls=[x for x in (d_.get("s4_calls") or []) if x.get("date") == day], watch=[], last={}, seen=set())
        S4["seen"] = {x["key"] for x in S4["calls"]}
    md = master_dir()
    try:
        ev = [e for e in _spider_events(now_ist()) if 0 <= e["hours"] <= 1]
    except Exception:
        ev = []
    nf = WT["frames"].get("NIFTY")
    n_pct = None
    if nf and nf[1] is not None and len(nf[1]):
        nd = nf[1][nf[1].index.normalize() == nf[1].index[-1].normalize()]
        n_pct = (float(nd["close"].iloc[-1]) / float(nd["open"].iloc[0]) - 1) * 100 if len(nd) else None
    watch = []
    for sym, (ft, d5) in list(WT["frames"].items()):
        if time.time() - ft > 600 or d5 is None or len(d5) < 80:
            continue
        mcx = sym in WT_MCX
        if not mcx and not ("09:30" <= hm <= "14:45"):
            continue
        try:
            h1 = d5.resample("60min", origin="start_day", offset="15min").agg({"high": "max", "low": "min", "close": "last"}).dropna()
            hs, ls = SN._swings(h1["high"].values, h1["low"].values, len(h1) - 1, 2, 40)
            htf = "UP" if len(hs) >= 2 and len(ls) >= 2 and hs[-1][1] > hs[-2][1] and ls[-1][1] > ls[-2][1] else \
                  "DOWN" if len(hs) >= 2 and len(ls) >= 2 and hs[-1][1] < hs[-2][1] and ls[-1][1] < ls[-2][1] else "MIXED"
            td = d5[d5.index.normalize() == d5.index[-1].normalize()]
            rs = ((float(td["close"].iloc[-1]) / float(td["open"].iloc[0]) - 1) * 100 - (n_pct or 0)) if len(td) and n_pct is not None and sym not in WT_IDX and not mcx else None
            a = SN.analyze(d5, sym, {"htf": htf, "rs": rs, "event": ev[0]["name"] if ev else None})
        except Exception:
            continue
        if not a:
            continue
        S4["last"][sym] = {k: a[k] for k in ("time", "px", "regime", "status", "candles", "levels")}
        for x in a["setups"]:
            if x["score"] >= 70:
                watch.append(dict(x, sym=sym, time=hm, regime=a["regime"]["txt"],
                                  state="Entry Zone Active" if x["ok"] else ("Entry Missed" if any("chase" in r for r in x["reasons"]) else
                                                                           "Waiting for Confirmation" if x["score"] >= 80 else "Setup Forming")))
        s_ = next((x for x in a["setups"] if x["ok"]), None)
        if not s_:
            continue
        if (not mcx) and md.get("side") and s_["side"] != md["side"] and sym in WT_IDX:
            continue
        key = f"{day}|{sym}|{s_['side']}|{s_['m']}|{a['time'][11:16]}"
        if key in S4["seen"] or any(c["sym"] == sym and c["status"] == "OPEN" for c in S4["calls"]) or len(S4["calls"]) >= S4_CAP:
            continue
        S4["seen"].add(key)
        try:
            op, why = s4_option(sym, s_["side"], a["px"], s_["sl"], s_["targets"], mcx)
        except Exception as e:
            op, why = None, str(e)[:80]
        if not op:
            watch.append(dict(s_, sym=sym, time=hm, regime=a["regime"]["txt"], state=f"No Trade — option: {why}"))
            continue
        c = {"key": key, "date": day, "time": hm, "sym": sym, "side": s_["side"], "m": s_["m"], "model": s_["model"], "why": s_["why"],
             "entry": s_["entry"], "sl": s_["sl"], "targets": s_["targets"], "level": s_["level"], "score": s_["score"], "band": s_["band"],
             "parts": s_["parts"], "candles": s_["candles"], "regime": a["regime"]["txt"], "opt": op, "status": "OPEN", "state": "Entry Zone Active",
             "opt_ltp": op["ltp"], "pnl": 0, "mcx": mcx}
        S4["calls"].insert(0, c)
        try:
            from krt.notify import both as _nb
            _nb(f"🎯 Strategy 4 Sniper · {s_['model']} · score {s_['score']}/100 (quality, not win %)\n{sym} {op['strike']:g} {s_['side']} Δ{op['delta']} · Entry ₹{op['entry']} · "
                f"SL ₹{op['sl']} · T ₹{' / ₹'.join(str(v) for v in op['targets'])}\n🕒 {hm} · 1-lot risk ₹{op['gate']['risk']:,} incl. costs · {s_['why']}", f"s4|{key}", True)
        except Exception:
            pass
    opn = [c for c in S4["calls"] if c["status"] == "OPEN"]
    q = opt_quotes([(c["opt"]["exch"], c["opt"]["token"]) for c in opn]) if opn else {}
    for c in opn:
        fr = WT["frames"].get(c["sym"])
        if fr and fr[1] is not None:
            try:
                c["state"] = SN.monitor(c, fr[1])
            except Exception:
                pass
        lt = (q.get(str(c["opt"]["token"])) or {}).get("ltp")
        if lt:
            c["opt_ltp"] = lt
            c["pnl"] = round((lt - c["opt"]["entry"]) * float(c["opt"]["lot"] or 1))
        if c["state"] in ("Stoploss Triggered", "Target Achieved") or (not c["mcx"] and hm >= "15:15"):
            c["status"] = "SL HIT" if c["state"] == "Stoploss Triggered" else "TARGET" if c["state"] == "Target Achieved" else "EXIT 15:15"
            c["closed"] = hm
    S4["watch"] = sorted(watch, key=lambda x: -x["score"])[:15]
    S4["time"] = hm
    try:
        with _CL:
            d_ = _S.load()
            d_["s4_calls"] = [x for x in (d_.get("s4_calls") or []) if x.get("date") != day and x.get("date", "") >= str((t0 - pd.Timedelta(days=45)).date())] + S4["calls"]
            _S.dirty = True
    except Exception:
        pass
    if hm >= "15:20" and S4["bt_day"] != day and not S4["bt_busy"]:
        threading.Thread(target=s4_bt, daemon=True).start()


def s4_bt():
    from krt import sniper4 as SN
    S4["bt_busy"] = True
    try:
        fr = {k: v[1] for k, v in list(WT["frames"].items()) if v[1] is not None and len(v[1]) >= 120}
        S4["bt"] = SN.backtest(dict(list(fr.items())[:25]))
        S4["bt_day"] = str(now_ist().date())
    except Exception:
        traceback.print_exc()
    finally:
        S4["bt_busy"] = False


def s4_state():
    from krt import sniper4 as SN
    from krt.calls import STORE as _S
    hist = [x for x in (_S.load().get("s4_calls") or []) if x.get("date") != S4["day"]][-60:]
    done = [x for x in hist + S4["calls"] if x.get("status") not in (None, "OPEN")]
    return {"day": S4["day"], "time": S4["time"], "calls": S4["calls"], "watch": S4["watch"], "history": list(reversed(hist))[:40],
            "last": S4["last"], "bt": S4["bt"], "bt_day": S4["bt_day"], "bt_busy": S4["bt_busy"], "models": SN.MODELS, "candle_names": SN.CANDLE_NAMES,
            "record": {"n": len(done), "wins": sum(1 for x in done if (x.get("pnl") or 0) > 0), "net": round(sum(x.get("pnl") or 0 for x in done))},
            "rule": "Strategy 4 V2.0 · regime → entry model A–F · closed candles · ATR entry distance · structural SL + ATR · R:R ≥ 1:2 · "
                    "ATM/slightly ITM |Δ| 0.45–0.70 · ₹2,500 incl. costs · no conflict / event / duplicate · max 4 a day · score = quality, NOT win %"}


def jarvis_kb(q):
    """📖 textbook answers + where the terminal sees it RIGHT NOW (Strategy 4 scan)."""
    from krt import kb as KB, lib200 as L, worldtop as W, holding as H
    ql = " " + str(q).lower() + " "
    if any(w in ql for w in ("all strateg", "எல்லா strateg", "strategies list", "ella strateg", "which strategies", "என்ன strateg")):
        return KB.catalog(CHF["tab"][1] or {}, L.RULES, W.METHODS, H.ENGINES)
    if any(w in ql for w in ("strategy 4", "strategy4", "price action sniper", "ஸ்னைப்பர்")):
        S_ = KB.STRATEGY4
        st = s4_state()
        op = [c for c in st["calls"] if c["status"] == "OPEN"]
        return (f"🎯 {S_['name']}\n{S_['rule']}\nModels: {', '.join(S_['models'])}\nOption: {S_['option']}\nScore: {S_['score']}\n"
                + (("இப்போ open: " + "; ".join(f"{c['sym']} {c['opt']['strike']:g} {c['side']} ({c['model']}, {c['state']})" for c in op)) if op else "இப்போ open Strategy-4 call இல்லை.")
                + (("\nWatch: " + "; ".join(f"{w['sym']} {w['side']} {w['model']} {w['score']} — {w['state']}" for w in st["watch"][:4])) if st["watch"] else ""))
    if any(w in ql for w in ("candlestick", "candle pattern", "கேண்டில்")) and not KB.lookup(q):
        return f"🕯 எனக்கு தெரிஞ்ச candlestick patterns ({len(KB.CANDLES)}): " + ", ".join(KB.CANDLES) + ".\nஏதாவது ஒரு பெயர் கேளுங்க — உதா: 'hammer என்ன?'"
    hits = KB.lookup(q)
    if not hits or not KB.is_question(q):
        return None
    out = [KB.explain(k, n) for k, n in hits[:2]]
    if hits[0][0] == "candle":
        seen = [f"{s} ({v['time'][11:16]})" for s, v in S4["last"].items() if any(c["name"] == hits[0][1] for c in v.get("candles") or [])]
        out.append("📡 இப்போ கடைசி closed 5-min candle-ல இது தெரியுது: " + (", ".join(seen[:8]) if seen else "எந்த scanned symbol-லயும் இல்லை"))
    return "\n\n".join(out)


def lib_state():
    from krt import lib200 as L
    _lib_restore()
    S = L.STATE.get("status") or {}
    rules = [{"num": n, "key": f"s{n}", "name": name, "fam": fam, **(S.get(f"s{n}") or {"status": "TESTING", "why": "not backtested yet"}),
              "learn": (L.STATE.get("learn") or {}).get(f"s{n}")} for n, name, fam, _ in L.RULES]
    closed = [x for x in LIB["shadow"] if x.get("r") is not None]
    cl = LIB["calls"]
    done = [c for c in cl if c.get("status") != "OPEN"]
    summ = {"calls": len(cl), "open": sum(1 for c in cl if c.get("status") == "OPEN"), "tgt": sum(1 for c in cl if c.get("status") == "TARGET 2R"),
            "sl": sum(1 for c in cl if c.get("status") == "SL HIT"), "t_hit": sum(int(c.get("t_hit") or 0) for c in cl),
            "net": round(sum(c.get("opt_pnl") or 0 for c in cl)), "net_closed": round(sum(c.get("opt_pnl") or 0 for c in done)),
            "net_r": round(sum(c.get("result") or 0 for c in done), 2)}
    return {"time": L.STATE.get("bt_time"), "rules": rules, "calls": LIB["calls"][:20], "summary": summ, "cands": LIB.get("cands") or [],
            "n_rules": len(L.RULES), "n_live": sum(1 for r in rules if r["status"] == "LIVE"), "n_trial": sum(1 for r in rules if r["status"] == "TRIAL"), "elsewhere": L.ELSEWHERE,
            "not_possible": L.NOT_POSSIBLE, "forward": {"signals": len(LIB["shadow"]), "closed": len(closed),
                                                         "net_r": round(sum(x["r"] for x in closed), 1)},
            "tag_txt": L.TAG_TXT}


def worldtop_scan(t=None):
    """One live pass over indices + commodities + the stocks that matter now → state (picks / watch)."""
    from krt import worldtop as W, fullscan as FSm, experts as EX, bigvol as BV
    from krt.calls import STORE as _S, CALLS_LOCK as _CL
    t = t or now_ist()
    t0 = t.tz_localize(None) if getattr(t, "tzinfo", None) else t
    inst = load_inst(ROOT / "data" / "cache")
    full, money, nifty, lq, lv, age, rg, AL = _v3_inputs()
    try:
        fok = {r["symbol"]: str(r.get("kind") or "") for r in AL.oi_flow(full.get("oi_buildup"), lq)}
    except Exception:
        fok = {}
    rs, _sma = EX._rs_table(FSm.C.get("bars") or {})
    ctx = {"lq": lq, "npct": nifty.get("pct"), "fok": fok, "rs": rs, "pcr": nifty.get("pcr")}
    day = str(t0.date())
    syms = list(WT_IDX)
    nse_open = market_open(t)
    if t0.strftime("%H:%M") <= "23:50":
        syms += list(WT_MCX)
    if nse_open:
        syms += [s_ for s_ in SMCC if s_ not in WT_IDX]
        syms += [c.get("symbol") for c in (_S.load().get("calls") or {}).values() if c.get("date") == day and c.get("exch") not in ("MCX",)
                 and c.get("kind") not in ("PICK", "MCX", "MANNAN-CMD")][-40:]
        syms += [r.get("symbol") for r in BV.SCR.values() if r.get("date") == day]
        for b in (EXC.get("d") or {}).get("boxes") or []:
            syms += [p["symbol"] for p in b.get("picks") or []]
        try:                                           # v162: today's top movers + rising strikes too (where the action is)
            mv_ = (full or {}).get("movers") or {}
            syms += [r.get("symbol") for r in (mv_.get("gainers") or [])[:10] + (mv_.get("losers") or [])[:10]]
            from krt import riser as _RS
            syms += [r.get("symbol") for r in (_RS.STATE.get("live") or [])[:10]]
        except Exception:
            pass
    syms = [s_ for s_ in dict.fromkeys(syms) if s_][:60]
    WT["checked"] = 0
    rows, ccache, fetched = [], {}, 0
    t_start = time.time()

    def _fresh(s_):
        if s_ in WT["frames"] and time.time() - WT["frames"][s_][0] < 280:
            return True
        c_ = SMCC.get(s_)
        return bool(c_ and time.time() - c_[0] < 280)
    # v161: fresh frames first (no API), then the stalest — so every pass finishes in ~1–2 min and publishes
    syms = sorted(syms, key=lambda s_: (0 if s_ in WT_IDX else 1 if _fresh(s_) else 2))
    for sym in syms:
        if not nse_open and sym not in WT_MCX:
            continue
        try:
            if sym not in WT_IDX and not _fresh(sym):
                if fetched >= WT_FETCH or time.time() - t_start > 75:
                    continue
                fetched += 1
                time.sleep(0.25)
            d5 = _wt_frame(sym, t0, inst)
            if d5 is None or len(d5) < 40:
                continue
            if (t0 - d5.index[-1]).total_seconds() > 20 * 60:
                continue                       # stale candles → never actionable
            WT["checked"] += 1
            r = _wt_one(sym, d5, t0, ctx, ccache, inst)
            if r:
                rows.append(r)
        except Exception:
            traceback.print_exc()
    rows.sort(key=lambda r: (r["reject"] is None, r["score"]), reverse=True)
    if WT.get("seen_day") != day:                     # v152: time = when this setup was FIRST seen today
        WT["seen"], WT["seen_day"] = {}, day
    for r in rows:
        r["time"] = WT["seen"].setdefault(f"{r['symbol']}|{r['side']}", r["time"])
    risk = ((cc_state() or {}).get("strip") or {}).get("risk") or {}
    stale = bool(age is not None and age > 300)
    gate = None if (nse_open or any(r["market"] == "COMMODITY" for r in rows)) else "market closed"
    if stale and nse_open:
        gate = "live data stale"
    if RISK_LOCK and risk.get("status") == "LOCKED":
        gate = "daily risk lock is ON"
    qual = [r for r in rows if r["reject"] is None and r["score"] >= W.CFG["a"]]
    # register (max 3 a day, one per instrument, never forced)
    with _CL:
        d = _S.load()
        L = d.setdefault("worldtop", [])
        today = [c for c in L if c.get("date") == day]
        for r in qual:
            if gate and not (gate == "market closed" and r["market"] == "COMMODITY"):
                continue
            if len(today) >= W.CFG["max_day"] or any(c["symbol"] == r["symbol"] for c in today):
                continue
            c = {**{k: r[k] for k in ("symbol", "side", "market", "regime", "score", "band", "strike", "expiry", "token", "exch", "contract", "lot",
                                         "ul_trigger", "ul_sl", "ul_target", "global_matches", "terminal_matches", "why", "plan", "invest", "max_risk",
                                         "rr", "otm", "spot", "parts", "possible", "raw", "warn")},
                 "id": f"WT|{day}|{r['symbol']}|{t0.strftime('%H%M')}", "date": day, "time": t0.strftime("%H:%M"), "status": "OPEN", "result": None}
            L.append(c)
            today.append(c)
            _S.dirty = True
            try:
                from krt.notify import both as _nb
                p = r["plan"]
                _nb(f"🌍 WORLD TOP {r['band']} · {r['symbol']} {r['strike']:g} {r['side']} {r['expiry']}\nEntry ₹{p['entry_zone'][0]}–₹{p['entry_zone'][1]}"
                    f" · SL ₹{p['sl']} · T ₹{p['targets'][0]} / ₹{p['targets'][1]} / ₹{p['targets'][2]}\nMethods: {', '.join(r['global_matches'])}"
                    f"\nScore {r['score']}/100 — setup quality, not a win probability", c["id"], True)
            except Exception:
                pass
        # track today's picks on the underlying (SL / 2R target / close)
        for c in [c for c in L if c.get("date") == day and c.get("status") == "OPEN"]:
            px = (lq.get(c["symbol"]) or {}).get("ltp") or float((TICK["items"].get(c["symbol"]) or {}).get("ltp") or 0) or None
            if c["symbol"] in WT["frames"] and not px:
                px = float(WT["frames"][c["symbol"]][1]["close"].iloc[-1])
            if not px:
                continue
            up = c["side"] == "CE"
            if (up and px <= c["ul_sl"]) or (not up and px >= c["ul_sl"]):
                c.update(status="SL HIT", result=-1.0, closed_at=t0.strftime("%H:%M"))
            elif (up and px >= c["ul_target"]) or (not up and px <= c["ul_target"]):
                c.update(status="TARGET 2R", result=2.0, closed_at=t0.strftime("%H:%M"))
            elif c["market"] != "COMMODITY" and t0.strftime("%H:%M") >= "15:20":
                R = abs(c["spot"] - c["ul_sl"]) or 1
                c.update(status="CLOSED 15:20", result=round(((px - c["spot"]) if up else (c["spot"] - px)) / R, 2), closed_at="15:20")
            c["last_px"] = px
            _S.dirty = True
        picks = [dict(c) for c in L if c.get("date") == day]
    q = opt_quotes([(c.get("exch"), c.get("token")) for c in picks])
    for c in picks:
        c["opt_ltp"] = (q.get(str(c.get("token"))) or {}).get("ltp")
    reg = {}
    for r in rows:
        reg[r["regime"]] = reg.get(r["regime"], 0) + 1
    W.STATE.update(time=t0.strftime("%d %b %H:%M:%S"), picks=picks, watch=[r for r in rows if r not in qual][:6], qual_now=qual[:3],
                   scanned=len(rows), gate=gate, regimes=reg, err=None, scan_sec=round(time.time() - t_start), fetched=fetched, checked=WT.get("checked"), universe=len(syms))
    # v170: Top-10 + library run AFTER World Top is published (they delayed the World Top box by minutes)
    try:
        top10_update(rows, t0, lq)                     # v164 🏆 KRT Top-10 strategy calls
    except Exception:
        traceback.print_exc()
    try:
        lib_scan(t0, lq)                               # v167 📚 200-strategy library (forward test + LIVE calls)
    except Exception:
        traceback.print_exc()
    try:
        s4_scan(t0)                                    # v176 🎯 Strategy 4 V2.0 Adaptive Price Action Sniper
    except Exception:
        traceback.print_exc()
    return W.STATE


def autopilot_tick():
    """🤖 v152: re-check the module autopilot (every 10 min + at start). Levels are saved with the calls so a restart keeps them."""
    from krt import autopilot as APm
    from krt.calls import STORE as _S, CALLS_LOCK as _CL
    with _CL:
        d = _S.load()
        H = d.setdefault("autopilot", {})
        APm.update(list((d.get("calls") or {}).values()), str(now_ist().date()), H, now_ist().strftime("%H:%M"))
        _S.dirty = True


def worldtop_loop():
    time.sleep(90)
    ap_t = 0
    while True:
        try:
            if time.time() - ap_t > 600:
                ap_t = time.time()
                try:
                    autopilot_tick()
                except Exception:
                    traceback.print_exc()
            from krt import worldtop as _W
            if _W.STATE.get("bt") is None and not WT["busy"]:
                worldtop_bt_run()                          # loads the saved result (≤ 3 days old) instantly, else computes
            hm_ = now_ist().strftime("%H:%M")
            if (not WT["busy"] and WT["bt_day"] != str(now_ist().date()) and not mem_high()
                    and (_W.STATE.get("bt") is None or hm_ >= "15:40" or hm_ < "09:00")):   # heavy re-test only outside market hours
                threading.Thread(target=worldtop_bt_run, daemon=True, name="wt-bt").start()
            t = now_ist()
            if angel_configured() and not mem_high() and (market_open(t) or t.strftime("%H:%M") <= "23:50" and t.strftime("%H:%M") >= "09:00"):
                worldtop_scan(t)
                try:
                    ten_tick()                            # v203 🔱 10 strategies on the frames just fetched
                except Exception:
                    traceback.print_exc()
                try:
                    k65_tick()                            # v263 📘 KRT 65 guide setups (NIFTY + BANKNIFTY)
                except Exception:
                    traceback.print_exc()
        except Exception as e:
            traceback.print_exc()
            from krt import worldtop as W
            W.STATE["err"] = str(e)[:120]
        time.sleep(30)                                     # v161: 60 → 30 s (passes are short now)


def worldtop_state():
    from krt import worldtop as W
    S = W.STATE
    bt = S.get("bt") or {}
    mt = []
    for k, name, fam, who, grp in W.METHODS:
        m = (bt.get("methods") or {}).get(k) or {}
        mt.append({"key": k, "name": name, "style": who, "group": grp, "family": fam, "enabled": (S.get("enabled") or {}).get(k, "untested"), "live": W.CFG.get("mode") == "all" or (S.get("enabled") or {}).get(k) in ("on", "recent"),
                   "all": m.get("all"), "oos": m.get("oos"), "regime": m.get("regime")})
    try:
        from krt.calls import PROVEN
        term = [{"source": k, **{x: v.get(x) for x in ("win", "n", "net", "tier")}} for k, v in (PROVEN.get("tiers") or {}).items()][:40]
    except Exception:
        term = []
    clean = lambda r: {k: v for k, v in r.items() if k != "X"}
    return {"time": S.get("time"), "picks": S.get("picks") or [], "qual_now": [clean(r) for r in S.get("qual_now") or []],
            "watch": [clean(r) for r in S.get("watch") or []], "gate": S.get("gate"), "regimes": S.get("regimes"), "scanned": S.get("scanned"),
            "methods": mt, "consensus": bt.get("consensus"), "consensus_on": bt.get("consensus_on"), "bt_time": S.get("bt_time"),
            "bt_note": bt.get("note"), "bt_data": bt.get("data"), "terminal": term, "err": S.get("err"), "busy": WT["busy"],
            "regime_map": {k: sorted(v) for k, v in W.REGIME_OK.items()}, "mode": W.CFG.get("mode")}


LKC = {}


def lookup_state(sym):
    """🔎 Chart Room search: any F&O stock / index / MCX → 5-min chart + all 12 methods + JACKPOT check + jackpot strike + success ratio."""
    from krt import worldtop as W, fullscan as FSm, experts as EX
    from krt.calls import STORE as _S, PROVEN
    sym = re.sub(r"[^A-Z0-9&\-]", "", str(sym or "").upper())
    alias = {"OIL INDIA": "OIL", "CRUDE": "CRUDEOIL", "NG": "NATURALGAS", "NAT GAS": "NATURALGAS", "BANK NIFTY": "BANKNIFTY", "NIFTYBANK": "BANKNIFTY"}
    sym = alias.get(sym, sym)
    if not sym:
        return {"ok": False, "msg": "type a symbol"}
    hit = LKC.get(sym)
    if hit and time.time() - hit[0] < 30:
        return hit[1]
    inst = load_inst(ROOT / "data" / "cache")
    t = now_ist()
    t0 = t.tz_localize(None)
    mcx = sym in ((inst.get("mcx_fut") or {}))
    known = sym in WT_IDX or mcx or sym in (inst.get("eq") or {})
    if not known:
        names = sorted(set(list((inst.get("eq") or {}).keys()) + list(WT_IDX) + list((inst.get("mcx_fut") or {}).keys())))
        sug = [n for n in names if n.startswith(sym[:3])][:8]
        return {"ok": False, "msg": f"{sym} not found", "suggest": sug}
    d5 = WT["frames"].get(sym, (0, None))[1] if sym in WT["frames"] and time.time() - WT["frames"][sym][0] < 120 else None
    if d5 is None and angel_configured():
        if sym in WT_IDX:
            d5 = _tri_d5(sym, t0)
            d5 = d5[d5.index >= d5.index.max().normalize() - pd.Timedelta(days=9)] if d5 is not None and len(d5) else None
        if d5 is None or not len(d5):
            ex, tok = ("MCX", inst["mcx_fut"][sym][0]) if mcx else (__import__("krt.instruments", fromlist=["INDEX_SPOT"]).INDEX_SPOT.get(sym) or ("NSE", (inst.get("eq") or {}).get(sym)))
            d5 = get_angel().candles(ex, tok, "FIVE_MINUTE", t0 - pd.Timedelta(days=6), t0)
            if d5 is not None and len(d5):
                d5 = d5[d5.index <= t0.floor("5min") - pd.Timedelta(minutes=5)] if market_open(t) or mcx else d5
    if d5 is None or len(d5) < 30:
        return {"ok": False, "msg": f"no candles for {sym} right now"}
    dd = None if (sym in WT_IDX or mcx) else _wt_daily(sym)
    if dd is None and not (sym in WT_IDX or mcx) and angel_configured():
        try:
            dd = get_angel().candles("NSE", (inst.get("eq") or {}).get(sym), "ONE_DAY", t0 - pd.Timedelta(days=260), t0)
        except Exception:
            dd = None
    full, money, nifty, lq, lv, age, rg, AL = _v3_inputs()
    try:
        fok = {r["symbol"]: str(r.get("kind") or "") for r in AL.oi_flow(full.get("oi_buildup"), lq)}
    except Exception:
        fok = {}
    rs, _ = EX._rs_table(FSm.C.get("bars") or {})
    ctx = {"lq": lq, "npct": nifty.get("pct"), "fok": fok, "rs": rs, "pcr": nifty.get("pcr")}
    WT["frames"][sym] = (time.time(), d5)
    row = _wt_one(sym, d5, pd.Timestamp(d5.index[-1]) if not market_open(t) and not mcx else t0, ctx, {}, inst)
    ev = W.evaluate(d5, dd, is_index=sym in WT_IDX or mcx, rs=rs.get(sym))
    en = W.STATE.get("enabled") or {}
    bt = (W.STATE.get("bt") or {}).get("methods") or {}
    meth = []
    for k, name, fam, who, grp in W.METHODS:
        s_ = (ev or {}).get("signals", {}).get(k)
        o = (bt.get(k) or {}).get("oos") or {}
        meth.append({"key": k, "name": name, "style": who, "fired": s_["side"] if s_ else None, "why": s_["why"] if s_ else None,
                     "allowed": bool(ev and k in ev["allowed"]), "enabled": en.get(k, "untested"), "oos_win": o.get("win_pct"), "oos_trades": o.get("trades")})
    # success ratio: out-of-sample win % of the methods that matched + this symbol's own past terminal calls
    m_ok = [m for m in meth if row and m["name"] in (row.get("global_matches") or []) and m["oos_win"] is not None]
    sr_methods = round(sum(m["oos_win"] * m["oos_trades"] for m in m_ok) / max(1, sum(m["oos_trades"] for m in m_ok)), 1) if m_ok else None
    past = [c for c in (_S.load().get("calls") or {}).values() if c.get("symbol") == sym and c.get("pnl_lot") is not None
            and c.get("status") not in ("OPEN", "T1 HIT", "T2 HIT") and c.get("kind") != "PICK"]
    sr_sym = {"n": len(past), "win": round(sum(1 for c in past if c["pnl_lot"] > 0) / len(past) * 100) if past else None,
              "net": round(sum(c["pnl_lot"] for c in past)) if past else None}
    cons = (W.STATE.get("bt") or {}).get("consensus") or {}
    jack = bool(row and row["reject"] is None and row["score"] >= W.CFG["a"])
    jp = [c for c in (_S.load().get("calls") or {}).values() if c.get("symbol") == sym and c.get("date") == str(t0.date())
          and re.search(r"jackpot|gamma unwind|money machine", str(c.get("source") or ""), re.I)]
    K = d5.tail(150)
    out = {"ok": True, "symbol": sym, "time": t0.strftime("%H:%M:%S"), "market_open": market_open(t) or mcx,
           "candles": [[i.strftime("%H:%M"), round(float(r["open"]), 2), round(float(r["high"]), 2), round(float(r["low"]), 2), round(float(r["close"]), 2),
                        int(r["volume"]) if "volume" in K.columns and pd.notna(r.get("volume")) else 0, i.strftime("%Y-%m-%d")] for i, r in K.iterrows()],
           "regime": (ev or {}).get("regime"), "regime_info": (ev or {}).get("info"), "methods": meth, "best": {k: v for k, v in (row or {}).items() if k != "X"} or None,
           "jackpot": jack, "success": {"methods_oos_win": sr_methods, "methods": [m["name"] for m in m_ok], "symbol_calls": sr_sym,
                                        "consensus_oos": (cons.get("oos") or {}) if cons else None},
           "terminal_jackpots": [{"time": c.get("time"), "source": c.get("source"), "side": c.get("side"), "strike": c.get("strike"),
                                  "entry": c.get("entry"), "sl": c.get("sl"), "targets": c.get("targets"), "status": c.get("status")} for c in jp][-3:],
           "pdh": (ev or {}).get("X", {}).get("pdh") if ev else None, "pdl": (ev or {}).get("X", {}).get("pdl") if ev else None,
           "vwap": round((ev or {}).get("X", {}).get("vwap"), 2) if ev else None}
    try:
        from krt import chartpat as _CP                     # v174 📐 daily chart pattern (cup & handle / range box / trend resistance)
        _dd = HD["daily"].get(sym) if HD.get("daily") else None
        _dd = _dd.astype("float64") if _dd is not None else (dd if dd is not None and len(dd) >= 80 else None)
        out["pat"] = _CP.analyze(_dd, sym) if _dd is not None else None
    except Exception:
        out["pat"] = None
    try:
        out["pa"] = pa_for(sym, d5)                         # v172 📏 1st/2nd/3rd Rejection · Trend decide · Support + A/B/C setup
    except Exception:
        out["pa"] = None
    try:
        out["analysis"] = W.analysis(d5, dd)
    except Exception as e:
        traceback.print_exc()
        out["analysis"] = None
    LKC[sym] = (time.time(), out)
    if len(LKC) > 50:
        LKC.clear()
    return out


def symbols_list():
    inst = load_inst(ROOT / "data" / "cache")
    from krt.money import SECTOR
    fo = sorted(set(SECTOR.keys()) | set((inst.get("fo") or {}).keys() if isinstance(inst.get("fo"), dict) else []))
    return {"symbols": list(WT_IDX) + sorted((inst.get("mcx_fut") or {}).keys()) + fo}


def desk_state():
    """🎓 v150 PRO trader's desk — market structure (1h/15m/5m), option-chain read, institutional flow, breadth & rotation,
    volatility (expected range left), regime playbook (which global methods are ON), risk desk, today's scorecard."""
    from krt import worldtop as W, crash as CR, bigvol as BV
    from krt.calls import STORE as _S, OPEN as _OP, PROVEN
    t = now_ist()
    t0 = t.tz_localize(None)
    full, money, nifty, lq, lv, age, rg, AL = _v3_inputs()
    inst = load_inst(ROOT / "data" / "cache")
    idx = []
    for n in ("NIFTY", "BANKNIFTY", "SENSEX"):
        d5 = WT["frames"].get(n, (0, None))[1]
        if d5 is None:
            try:
                d5 = _tri_d5(n, t0)
            except Exception:
                d5 = None
        if d5 is None or len(d5) < 60:
            continue
        ev = W.evaluate(d5.tail(1500), None, is_index=True)
        if not ev:
            continue
        X = ev["X"]
        tf = {}
        for lab, d in (("1h", X["d60"]), ("15m", X["d15"]), ("5m", X["d5"])):
            if d is not None and len(d) > 21:
                e = float(d["close"].ewm(span=20, adjust=False).mean().iloc[-1])
                tf[lab] = "UP" if float(d["close"].iloc[-1]) > e else "DOWN"
        hm = X["hm"]
        mins_left = max(0, (pd.Timestamp(f"{X['day']} 15:30") - pd.Timestamp(f"{X['day']} {hm}")).total_seconds() / 60)
        exp_rng = round(X["atr15"] * (mins_left / 15) ** 0.5, 1) if mins_left else 0
        idx.append({"name": n, "px": X["px"], "regime": ev["regime"], "info": ev["info"], "tf": tf, "vwap": round(X["vwap"], 2),
                    "pdh": X.get("pdh"), "pdl": X.get("pdl"), "expected_range_left": exp_rng,
                    "methods_now": [{"name": W.MKEY[k][1], "side": v["side"]} for k, v in ev["signals"].items() if k in ev["allowed"]]})
    secs = sorted(money.get("sectors") or [], key=lambda x: -(x.get("pct") or 0))
    from krt.calls import breadth_now
    _bn = breadth_now()
    br = {"up": _bn[0], "down": _bn[1]} if isinstance(_bn, (tuple, list)) else (_bn or {})
    big_b = sum(1 for r in BV.FEED.values() if r.get("date") == str(t0.date()) and r.get("side") == "CE")
    big_s = sum(1 for r in BV.FEED.values() if r.get("date") == str(t0.date()) and r.get("side") == "PE")
    day = str(t0.date())
    calls = [c for c in (_S.load().get("calls") or {}).values() if c.get("date") == day and c.get("kind") != "PICK" and not c.get("shadow")]
    closed = [c for c in calls if c.get("status") not in _OP and c.get("pnl_lot") is not None]
    by = {}
    for c in closed:
        a = by.setdefault(re.sub(r"^[^A-Za-z0-9]+", "", str(c.get("source") or "")), [0, 0, 0.0])
        a[0] += 1
        a[1] += c["pnl_lot"] > 0
        a[2] += c["pnl_lot"]
    score = sorted([{"module": k, "n": v[0], "win": round(v[1] / v[0] * 100), "net": round(v[2])} for k, v in by.items()], key=lambda r: -r["net"])
    risk = ((cc_state() or {}).get("strip") or {}).get("risk") or {}
    net = risk.get("net") or 0
    left = max(0, 7500 + net)
    rpt = int(min(2500, max(0, left / 2)))
    lab = (rg or {}).get("label") or ""
    mreg = "TRENDING" if "BULL" in lab or "BEAR" in lab else "SIDEWAYS"
    if idx:
        mreg = idx[0]["regime"]
    en = W.STATE.get("enabled") or {}
    play = [{"name": W.MKEY[k][1], "style": W.MKEY[k][3], "on": en.get(k, "untested")} for k in sorted(W.REGIME_OK.get(mreg, []))]
    stars = [{"source": k, "win": v.get("win")} for k, v in (PROVEN.get("tiers") or {}).items() if v.get("tier") == "STAR"][:6]
    return {"time": t0.strftime("%H:%M:%S"), "index": idx,
            "chain": {"spot": nifty.get("spot"), "pcr": nifty.get("pcr"), "support": nifty.get("support"), "resistance": nifty.get("resistance")},
            "flow": {"big_buy": big_b, "big_sell": big_s, "turn": {k: CR.TURN.get(k) for k in ("side", "text", "since")} if CR.TURN.get("side") else None,
                     "crash": {k: CR.STATE.get(k) for k in ("level", "side")}},
            "breadth": {"up": br.get("up"), "down": br.get("down")}, "lead": secs[:3], "lag": secs[-3:][::-1],
            "regime": mreg, "playbook": play, "stars": stars,
            "risk": {"net": net, "status": risk.get("status"), "left": left, "per_trade": rpt, "streak": risk.get("sl_streak")},
            "scorecard": score[:8], "n_calls": len(calls), "n_closed": len(closed),
            "wins": sum(1 for c in closed if c["pnl_lot"] > 0), "net_calls": round(sum(c["pnl_lot"] for c in closed))}


def trident_loop():
    import numpy as np
    from krt import trident as TR
    from krt import behaviour as BH
    from krt import fullscan as FSm, commodity as CM, mcxwatch as MW
    from krt.calls import STORE as _S, CALLS_LOCK as _CL
    while True:
        time.sleep(20)
        try:
            if not angel_configured():
                continue
            global ANGEL
            if ANGEL is None:
                from krt.angel_api import Angel
                ANGEL = Angel.shared()
            t = now_ist()
            nse = market_open(t)
            full = STATE.get("full") or {}
            I = {x.get("index"): x for x in full.get("index") or []}
            fresh_scan = str(full.get("session") or "")[:10] == str(t.date())
            out = {"time": real_hms(), "regime": {}, "index": [], "stock": [], "comm": [], "watch": [], "err": None}
            # 1) INDEX ENGINE — after every closed 5-min candle
            if nse and 9 * 60 + 25 <= t.hour * 60 + t.minute <= 15 * 60 + 15:
                from krt import behaviour as _BHm
                for n in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX"):
                    d5 = _tri_d5(n, t)
                    age = (t - (d5.index[-1] + pd.Timedelta(minutes=5))).total_seconds() if d5 is not None and len(d5) else 1e9
                    if age > 7 * 60 and time.time() - TRC.get(f"f_{n}", 0) > 60:       # v144: own fetch — don't wait for the brain's 5-min cycle
                        TRC[f"f_{n}"] = time.time()
                        try:
                            ex_, tok_ = _BHm.TOKS[n]
                            with ANGEL.priority():
                                df_ = ANGEL.candles(ex_, tok_, "FIVE_MINUTE", t.normalize() + pd.Timedelta(hours=9, minutes=15), t)
                            if df_ is not None and len(df_):
                                BHC.setdefault("today", {})[n] = df_
                                d5 = _tri_d5(n, t)
                                age = (t - (d5.index[-1] + pd.Timedelta(minutes=5))).total_seconds()
                        except Exception:
                            pass
                    if d5 is None or not len(d5) or age > TR.CFG["stale_min"] * 60:
                        last_ = d5.index[-1].strftime("%H:%M") if d5 is not None and len(d5) else "none"
                        out["index"].append({"market": n, "engine": "INDEX", "status": "NO TRADE", "why": f"candles stale / missing (last {last_})"})
                        out["regime"][n] = {"label": "NO DATA", "why": [f"last candle {last_}"]}
                        continue
                    r = TR.index_eval(n, d5, I.get(n) if fresh_scan else None, t)
                    out["regime"][n] = {"label": r.get("regime"), "why": r.get("regime_why")}
                    if r.get("status") in ("ELITE", "HIGH QUALITY", "ACTIVE"):
                        best, why = _tri_index_option(I.get(n) or {}, r["side"], r["spot"], r["inv"], t)
                        if best:
                            r["opt"], r["plan"] = best
                        else:
                            r["status"], r["why"] = "REJECT (risk / liquidity)", why
                    out["index"].append(r)
            # 2) STOCK ENGINE — every 5 min on the live quotes + daily bars
            lq, lqt = FSm.C.get("live_q") or {}, FSm.C.get("live_q_t")
            if nse and lq and lqt is not None and (t - lqt).total_seconds() <= TR.CFG["stale_min"] * 60 and time.time() - TRC["stk_t"] >= 240:
                TRC["stk_t"] = time.time()
                from krt.ailab import _bars_df, STATE as _AL
                from krt.money import SECTOR
                bars = dict(FSm.C.get("bars") or {})
                nraw = (BH.M.get("raw") or {}).get("NIFTY")
                nd = None
                try:
                    import pickle
                    rr = pickle.loads((ROOT / "data" / "cache" / "behav.pkl").read_bytes()).get("NIFTY")
                    nd = rr["close"].resample("1D").last().dropna() if rr is not None else None
                except Exception:
                    nd = nraw["close"].resample("1D").last().dropna() if nraw is not None else None
                secr = {}
                for sym, b in bars.items():
                    d = _bars_df(b)
                    if d is not None and len(d) > 21:
                        secr.setdefault(SECTOR.get(sym, "Others"), []).append(float(d["close"].iloc[-1] / d["close"].iloc[-21] - 1))
                order = [k for k, _ in sorted(((k, np.mean(v)) for k, v in secr.items()), key=lambda kv: -kv[1])]
                rank = {k: i / max(1, len(order) - 1) for i, k in enumerate(order)}
                oik = {}
                for kind, xs in list((full.get("oi_buildup") or {}).items()):
                    for x in list(xs):
                        oik[x["symbol"]] = kind
                try:
                    evm = {e["symbol"]: e for e in (events_state() or {}).get("results") or [] if e.get("days") is not None and -3 <= e["days"] <= 0}
                except Exception:
                    evm = {}
                pbm = {p["symbol"]: p for p in ((_AL.get("prebreak") or {}).get("rows") or [])}
                res = []
                for sym, q in list(lq.items()):
                    d = _bars_df(bars.get(sym))
                    if d is None:
                        continue
                    d = d[d.index.normalize() < t.normalize()]
                    r = TR.stock_eval(sym, d, q, nd, rank.get(SECTOR.get(sym, "Others")), oik.get(sym), evm.get(sym), pbm.get(sym))
                    if r.get("score"):
                        res.append(r)
                res.sort(key=lambda r: -r["score"])
                calls = []
                for r in res:
                    if len(calls) >= 3 or r["score"] < TR.CFG["active"]:
                        break
                    st = _cc_strike(r["market"], r["side"], r["spot"])
                    if not st:
                        r["status"], r["why"] = "REJECT (risk / liquidity)", "no option contract"
                        continue
                    oq = opt_quotes([(st.get("exch"), st.get("token"))]).get(str(st.get("token"))) or {}
                    opt = {**st, **{k: oq.get(k) for k in ("ltp", "bid", "ask", "oi", "vol")}}
                    p, bad = TR.plan_option(opt, r["spot"], r["inv"], st.get("lot"), 0.5)
                    if bad:
                        r["status"], r["why"] = "REJECT (risk / liquidity)", bad
                        continue
                    r["opt"], r["plan"] = opt, p
                    calls.append(r)
                TRC["stock"] = calls
                TRC["stock_watch"] = [r for r in res if TR.CFG["watch"] <= r["score"] < TR.CFG["active"]][:8]
            out["stock"] = TRC.get("stock") or []
            # 3) COMMODITY ENGINE — on the MCX module's closed candles
            if CM.mcx_open(t):
                for name in CM.CFG["watch"]:
                    f = CM.FR.get(name)
                    fr = f[1] if f else None
                    stale_ = (not fr or not FF.recent(fr.get("data_time"),FF.clock(),480)          # v267: one 5-min bar of Angel lag is OK (was exact → "NO DATA")
                              or fr["5M"].index[-1]+pd.Timedelta(minutes=5) < t.floor("5min")-pd.Timedelta(minutes=5))
                    if stale_ and time.time() - TRC.get(f"fc_{name}", 0) > 120:             # v144: build MCX frames ourselves if missing
                        TRC[f"fc_{name}"] = time.time()
                        try:
                            fut_ = CM._fut(load_inst(ROOT / "data" / "cache"), name)
                            with ANGEL.priority():
                                fr2 = CM.frames(ANGEL, name, fut_, t) if fut_ else None
                            if fr2:
                                CM.FR[name] = (t, fr2)
                                fr, stale_ = fr2, False
                        except Exception:
                            pass
                    if stale_:
                        out["comm"].append({"market": name, "engine": "COMMODITY", "status": "NO TRADE", "why": "MCX candles stale / missing"})
                        out["regime"][name] = {"label": "NO DATA", "why": []}
                        continue
                    r = TR.comm_eval(name, fr)
                    r["frame"] = fr.get("data_time")
                    if r.get("side") in ("CE","PE"):
                        r["trend_test"] = MW.trend_test(fr,r["side"])
                    out["regime"][name] = {"label": r.get("regime"), "why": r.get("regime_why")}
                    if r.get("status") in ("ELITE","HIGH QUALITY","ACTIVE") and time.time()-TRC.get(f"cm_{name}",0)>45 and t.strftime("%H:%M")<=CM.CFG["last_entry"]:
                        TRC[f"cm_{name}"] = time.time()
                        try:
                            o = CM.pick_option(ANGEL, load_inst(ROOT / "data" / "cache"), name, r["side"], r["spot"], t)
                        except Exception:
                            o = None
                        if o:
                            p, bad = TR.plan_option(o, r["spot"], r["inv"], o.get("mult"), 0.5)
                            if not (0 < (o.get("bid") or 0) <= (o.get("ask") or 0)) or not o.get("mult"):
                                bad = "No valid bid/ask or multiplier"
                            if bad:
                                r["status"], r["why"] = "REJECT (risk / liquidity)", bad
                            else:
                                r["opt"], r["plan"] = o, p
                        else:
                            r["status"], r["why"] = "REJECT (risk / liquidity)", "no liquid option (spread / expiry)"
                    if r.get("status") in ("ELITE","HIGH QUALITY","ACTIVE") and not r.get("plan"):
                        r["status"], r["why"] = "WATCHLIST", ("Entry window closed" if t.strftime("%H:%M")>CM.CFG["last_entry"] else "Fresh plan pending")
                    if r.get("lead")=="trend" and not (r.get("trend_test") or {}).get("ok"):
                        if r.get("plan"):
                            r["review_plan"] = r.pop("plan")
                        r["why"] = "Paper review only · " + ", ".join((r.get("trend_test") or {}).get("why") or ["pending"])
                        r["status"] = "WATCHLIST"
                    out["comm"].append(r)
            out["watch"] = [r for r in out["index"] + out["comm"] if TR.CFG["watch"] <= (r.get("score") or 0) < TR.CFG["active"] and r.get("status") != "NO TRADE"] \
                + (TRC.get("stock_watch") or [])
            # 4) calls: register new, track open (no duplicates, no revenge after a stop-out)
            with _CL:
                L = _tri_log(_S, t)
                trial = _S.data.setdefault("mcx_review_v228", [])
                day = str(t.date())
                for r in out["index"] + out["stock"] + out["comm"]:
                    review = r.pop("review_plan",None)
                    if not review and (not r.get("plan") or r.get("status") not in ("ELITE", "HIGH QUALITY", "ACTIVE")):
                        continue
                    if review and any(c["market"]==r["market"] and (c["status"]=="OPEN" or
                            (c["date"]==day and c.get("review_bar")==r.get("bar"))) for c in trial):
                        continue
                    same = [c for c in L if c["date"] == day and c["market"] == r["market"]]
                    if any(c["status"] == "OPEN" for c in same):
                        continue
                    if any(c["status"] == "SL HIT" and (t - pd.Timestamp(c["closed_at"])).total_seconds() < 1800 for c in same if c.get("closed_at")):
                        continue                                    # no revenge trade for 30 min
                    if len(same) >= 2:
                        continue
                    o, p = r["opt"], review or r["plan"]
                    c = {"id": f"TRI|{day}|{r['market']}|{t.strftime('%H%M')}", "date": day, "time": t.strftime("%H:%M"), "engine": r["engine"],
                         "market": r["market"], "side": r["side"], "strike": o.get("strike"), "expiry": o.get("expiry"), "token": str(o.get("token")),
                         "exch": o.get("exch"), "contract": o.get("contract"), "lot": p.get("lot"), "entry": p["entry"], "entry_zone": p["entry_zone"],
                         "sl": p["sl"], "sl0": p["sl"], "targets": p["targets"], "score": r["score"], "band": r["status"], "lead": TR.NAMES.get(r.get("lead"), r.get("lead")),
                         "regime": r.get("regime"), "status": "OPEN", "ltp": p["entry"], "pnl": 0, "hit": []}
                    if c["engine"]=="COMMODITY":
                        test = r.get("trend_test") or {}
                        c["vol_ratio"] = test.get("vol_ratio")
                        c["spread_pct"] = o.get("spread_pct")
                        if r.get("lead")=="trend":
                            c.update(trend_pass=bool(test.get("ok")),trend_why=test.get("why") or [])
                    _S.dirty = True
                    if c.get("trend_pass") is False:
                        c.update(id=c["id"]+"|monitor",observe=True,shadow=True,review_bar=r.get("bar"))
                        trial.append(c)
                        continue
                    L.append(c)
                    try:
                        from krt.notify import both as _nb
                        _nb(f"🔱 TRIDENT {r['engine']} · {c['market']} {c['strike']:g} {c['side']} {c['expiry']}\nEntry zone ₹{p['entry_zone'][0]} – ₹{p['entry_zone'][1]}"
                            f"\nTarget ₹{p['targets'][0]} / ₹{p['targets'][1]} / ₹{p['targets'][2]}\nStoploss ₹{p['sl']}\nStrategy: {c['lead']}"
                            f"\nAI Quality Score: {r['score']}/100 ({r['status']}{' — HALF SIZE' if r['status'] == 'ACTIVE' else ''})", c["id"], True)
                    except Exception:
                        pass
                opn = [c for c in L+trial if c["status"] == "OPEN"]
                if opn:
                    _CL.release()
                    try:
                        qs = opt_quotes([(c["exch"], c["token"]) for c in opn],ttl=10)
                    finally:
                        _CL.acquire()
                    for c in opn:
                        if c.get("status")!="OPEN":
                            continue
                        lp = (qs.get(str(c["token"])) or {}).get("ltp")
                        if not lp:
                            continue
                        c["ltp"] = lp
                        T_ = c["targets"]
                        for k, tg in enumerate(T_):
                            if lp >= tg and f"T{k + 1}" not in c["hit"]:
                                c["hit"].append(f"T{k + 1}")
                                if k == 0:
                                    c["sl"] = c["entry"]             # trail to cost after T1
                                elif k == 1:
                                    c["sl"] = T_[0]
                        mcx = c["exch"] == "MCX"
                        late = t.strftime("%H:%M") >= (CM.CFG["eod"] if mcx else "15:20")
                        if lp <= c["sl"] or "T3" in c["hit"] or late or c["date"] != day:
                            c["status"] = "T3 DONE" if "T3" in c["hit"] else ("SL HIT" if lp <= c["sl"] and not c["hit"] else ("TRAIL EXIT" if lp <= c["sl"] else "TIME EXIT"))
                            c["exit"], c["closed_at"] = lp, str(t)
                        c["pnl"] = round(((c.get("exit") or lp) - c["entry"]) * (c.get("lot") or 1))
                        _S.dirty = True
                del L[:-1500]
                del trial[:-400]
                log = [dict(c) for c in L[-400:]]
                study = [dict(c) for c in L+trial if "trend_pass" in c]
            MW.STUDY = MW.compare(study)
            out["log"] = log
            TR.STATE.update(out)
            loop_mark("trident")
            # 5) BACKTEST — once a day (evening) or at the first start, in this thread
            if TRC["bt_day"] != str(t.date()) and (not nse or TR.STATE.get("bt") is None) and not TRC["bt_running"]:
                TRC["bt_day"] = str(t.date())
                TRC["bt_running"] = True

                def _bt():
                    try:
                        trident_backtest()
                    finally:
                        TRC["bt_running"] = False
                threading.Thread(target=_bt, daemon=True, name="trident-bt").start()     # never blocks the live engine
        except Exception as e:
            traceback.print_exc()
            TR.STATE["err"] = str(e)[:160]
            loop_mark("trident", False, str(e)[:80])


def trident_backtest():
    from krt import trident as TR
    from krt import fullscan as FSm
    import pickle
    try:
        raw = pickle.loads((ROOT / "data" / "cache" / "behav.pkl").read_bytes())
    except Exception:
        raw = {}
    bt = {"time": real_hms(), "index": None, "stock": None, "comm": None}
    try:
        bt["index"] = TR.backtest_index(raw)
        TR.STATE["learned"] = bt["index"].get("learned") or {}
    except Exception as e:
        bt["index"] = {"err": str(e)[:120]}
    try:
        from krt.money import SECTOR
        nd = raw["NIFTY"]["close"].resample("1D").last().dropna() if raw.get("NIFTY") is not None else None
        bt["stock"] = TR.backtest_stocks(dict(FSm.C.get("bars") or {}), nd, SECTOR)
    except Exception as e:
        bt["stock"] = {"err": str(e)[:120]}
    try:
        inst = load_inst(ROOT / "data" / "cache")
        hist = {}
        t = now_ist()
        for name in ("GOLD", "SILVER", "CRUDEOIL", "NATURALGAS"):
            f = (inst.get("mcx_fut") or {}).get(name)
            if f:
                d = ANGEL.candles("MCX", f[0], "FIFTEEN_MINUTE", t - pd.Timedelta(days=60), t)
                if d is not None and len(d):
                    hist[name] = d
                time.sleep(1.5)
        bt["comm"] = TR.backtest_comm(hist)
    except Exception as e:
        bt["comm"] = {"err": str(e)[:120]}
    TR.STATE.update(bt=bt, bt_time=real_hms())


HOT = {"win": 60, "n": 10}       # v253 🟠 HIGH-WIN call: its strategy won ≥ 60 % of ≥ 10 closed live calls AND made money


def edge_of(win, n, pnl):
    n = n or 0
    return {"win": win, "n": n, "pnl": round(pnl or 0), "hot": bool(n >= HOT["n"] and (win or 0) >= HOT["win"] and (pnl or 0) > 0),
            "small": n < HOT["n"]}


def trident_perf():
    from krt import trident as TR
    perf = {}
    for c in (TR.STATE.get("log") or []):
        if c.get("status") != "OPEN":
            perf.setdefault(f"{c['engine']} · {c.get('lead')}", []).append(c)
    out = {}
    for k, v in perf.items():
        w = sum(1 for c in v if c.get("pnl", 0) > 0)
        out[k] = edge_of(round(w / len(v) * 100) if v else None, len(v), sum(c.get("pnl", 0) for c in v))
    return out


def hot_calls():
    """v253 🟠 orange alert list: open, fresh calls whose strategy has a proven live record (≥ 60 % win, ≥ 10 calls, P/L > 0).
    Rising (strategy record of the last 30 calls) + Trident (strategy performance table). Indian market 09:15–15:30, MCX after."""
    out, day = [], str(now_ist().date())
    for r in (_top_safe0().get("rows") or []):
        E = r.get("edge") or {}
        if E.get("hot"):
            out.append({"k": f"RS|{r.get('id')}", "src": "Rising", "symbol": r["symbol"], "strike": r.get("strike"), "side": r.get("side"),
                        "strategy": E.get("name") or r.get("src"), "win": E.get("win"), "n": E.get("n"), "pnl": E.get("net"),
                        "entry": r.get("entry"), "sl": r.get("sl"), "ltp": r.get("ltp"), "time": r.get("time"), "clean": E.get("clean"),
                        "warn": r.get("warn"), "q": r.get("q"), "mcx": r.get("exch") == "MCX", "exch": r.get("exch")})
    try:
        from krt import trident as TR
        perf = trident_perf()
        for c in (TR.STATE.get("log") or []):
            if c.get("date") != day or c.get("status") != "OPEN":
                continue
            E = perf.get(f"{c['engine']} · {c.get('lead')}") or {}
            if E.get("hot"):
                out.append({"k": f"TR|{c.get('id') or c.get('time')}|{c.get('market')}", "src": "Trident", "symbol": c.get("market"),
                            "strike": c.get("strike"), "side": c.get("side"), "strategy": f"{c['engine']} · {c.get('lead')}",
                            "win": E["win"], "n": E["n"], "pnl": E["pnl"], "entry": c.get("entry"), "sl": c.get("sl"),
                            "ltp": c.get("ltp"), "time": c.get("time"), "clean": True, "q": c.get("score"),
                            "mcx": c.get("engine") == "COMMODITY", "exch": "MCX" if c.get("engine") == "COMMODITY" else "NFO"})
    except Exception:
        pass
    out = alert_session_filter(out)
    out.sort(key=lambda x: (not x.get("clean"), -(x.get("win") or 0), -(x.get("n") or 0)))
    return out[:6]


def trident_state():
    from krt import trident as TR
    S_ = dict(TR.STATE)
    L = S_.get("log") or []
    day = str(now_ist().date())
    T = [c for c in L if c["date"] == day]
    done = [c for c in L if c["status"] != "OPEN"]

    def agg(rows):
        w = [c for c in rows if c.get("pnl", 0) > 0]
        return {"n": len(rows), "wins": len(w), "pnl": round(sum(c.get("pnl", 0) for c in rows)),
                "win_pct": round(len(w) / len(rows) * 100) if rows else None}
    perf = {}
    for c in done:
        perf.setdefault(f"{c['engine']} · {c.get('lead')}", []).append(c)
    S_["daily"] = {"today": agg(T), "by_engine": {e: agg([c for c in T if c["engine"] == e]) for e in ("INDEX", "STOCK", "COMMODITY")}}
    S_["perf"] = {k: dict(agg(v), **{"hot": edge_of(agg(v)["win_pct"], len(v), agg(v)["pnl"])["hot"]}) for k, v in sorted(perf.items(), key=lambda kv: -len(kv[1]))}
    for grp, eng in (("index", "INDEX"), ("stock", "STOCK"), ("comm", "COMMODITY")):      # v253: every live setup shows its strategy record
        rows = []
        for r in (S_.get(grp) or []):
            k = f"{eng} · {TR.NAMES.get(r.get('lead'), r.get('lead'))}"
            P_ = S_["perf"].get(k) or S_["perf"].get(f"{eng} · {r.get('lead')}")
            rows.append(dict(r, edge=edge_of(P_["win_pct"], P_["n"], P_["pnl"]) if P_ else edge_of(None, 0, 0), edge_key=k))
        rows.sort(key=lambda r: (not r["edge"]["hot"],))
        S_[grp] = rows
    S_["log"] = [dict(c, edge=(lambda P_: edge_of(P_["win_pct"], P_["n"], P_["pnl"]) if P_ else None)(S_["perf"].get(f"{c['engine']} · {c.get('lead')}")))
                 for c in L]
    S_["cfg"] = TR.CFG
    S_["weights"] = {"INDEX": TR.W_INDEX, "STOCK": TR.W_STOCK, "COMMODITY": TR.W_COMM}
    S_["names"] = TR.NAMES
    S_["market_open"] = market_open(now_ist())
    return S_


APC = {"t": 0, "d": {}}


def fit_option(sym, side, spot, inv, mcx=False, max_otm=4):
    """v150 (shared): ATM option + premium plan; if 1-lot risk > ₹2,500, step 1–4 strikes OTM (cheaper, lower delta) until it fits.
    → (strike dict, quote, plan, bad-reason or None, steps OTM) or None. Works for NSE/BSE stocks + indices and MCX options."""
    from krt import trident as _TR, bigvol as _BV
    st = _BV.strike_for(load_inst(ROOT / "data" / "cache"), sym, side, spot, mcx=mcx) if mcx else _cc_strike(sym, side, spot)
    if not st:
        return None

    def _q(x):
        return opt_quotes([(x.get("exch"), x.get("token"))]).get(str(x.get("token"))) or {}
    q = _q(st)
    if not q.get("ltp"):
        return None
    plan, bad = _TR.plan_option({"ltp": q["ltp"], "bid": q.get("bid"), "ask": q.get("ask")}, spot, inv, st.get("lot"), 0.5)
    otm = 0
    if bad and "risk" in bad:
        try:
            inst = load_inst(ROOT / "data" / "cache")
            if mcx:
                rows = [r for r in (inst.get("mcx_opt") or {}).get(sym) or [] if r[2] == st.get("expiry")]
            else:
                from krt.instruments import contracts as _ct
                _, rows = _ct(inst, sym, 1)
            rows = sorted([r for r in rows if r[4] == side and r[2] == st.get("expiry")], key=lambda r: float(r[3]))
            ks = [float(r[3]) for r in rows]
            k0 = ks.index(float(st["strike"])) if float(st["strike"]) in ks else None
            if k0 is not None:
                cand = []
                for n_ in range(1, max_otm + 1):
                    k2 = k0 + n_ if side == "CE" else k0 - n_
                    if not 0 <= k2 < len(rows):
                        break
                    r = rows[k2]
                    cand.append((n_, {"strike": float(r[3]), "side": side, "expiry": r[2], "contract": r[1], "lot": r[5] if len(r) > 5 else st.get("lot"),
                                      "token": str(r[0]), "exch": "MCX" if mcx else (r[6] if len(r) > 6 else st.get("exch"))}))
                # v161: ONE batched quote call for all OTM steps (was one call per step → World Top scans took ~15 min)
                QB = opt_quotes([(x.get("exch"), x.get("token")) for _, x in cand]) if cand else {}
                for n_, st2 in cand:
                    q2 = QB.get(str(st2.get("token"))) or {}
                    if not q2.get("ltp"):
                        continue
                    p2, b2 = _TR.plan_option({"ltp": q2["ltp"], "bid": q2.get("bid"), "ask": q2.get("ask")}, spot, inv, st2.get("lot"),
                                             max(0.2, 0.5 - 0.08 * n_))
                    if not b2:
                        st, q, plan, bad, otm = st2, q2, p2, None, n_
                        break
        except Exception:
            traceback.print_exc()
    return st, q, plan, bad, otm


MCXBM = {}            # v163 🛢 commodity big moves: key → first-seen row (kept all day)
MCXBM_CFG = {"m10": 0.35, "vol": 1.5}           # v172: 0.45 % / 1.8× gave almost nothing on a +2 % crude day
BM_FILE = ROOT / "data" / "cache" / "bigmoves.json"
BMP = {"loaded": False, "sig": None}


def _bm_persist():
    """v172: stock crash / surge (bigvol.SCR) + MCX moves lived only in memory → a Render restart at ~2:50 PM wiped the whole day's stock and
    commodity big moves (only the index futures footprint survived). Now saved per day and restored on start."""
    from krt import bigvol as _BV
    td = str(now_ist().date())
    try:
        if not BMP["loaded"]:
            BMP["loaded"] = True
            j = json.loads(BM_FILE.read_text()) if BM_FILE.exists() else {}
            if j.get("date") == td:
                for k, r in (j.get("scr") or {}).items():
                    _BV.SCR.setdefault(k, r)
                for k, r in (j.get("mcx") or {}).items():
                    MCXBM.setdefault(k, r)
                for k, r in (j.get("feed") or {}).items():
                    _BV.FEED.setdefault(k, r)
        scr = {k: r for k, r in _BV.SCR.items() if r.get("date") == td}
        feed = {k: r for k, r in _BV.FEED.items() if r.get("date") == td and r.get("side") in ("BUY", "SELL")}
        mcx = {k: r for k, r in MCXBM.items() if r.get("date") == td}
        sig = (len(scr), len(feed), len(mcx), max([r.get("time", "") for r in mcx.values()] + [""]))
        if sig != BMP["sig"]:
            BMP["sig"] = sig
            BM_FILE.parent.mkdir(parents=True, exist_ok=True)
            BM_FILE.write_text(json.dumps({"date": td, "scr": scr, "mcx": mcx, "feed": dict(list(feed.items())[-60:])}, default=str))
    except Exception:
        traceback.print_exc()


def mcx_big_moves():
    """🛢 v163: commodity big move = MCX future moved ≥0.45 % in the last 10 min (two 5-min bars) on ≥1.8× volume. Uses the frames the
    commodity scanner already fetched (no extra broker calls)."""
    from krt import commodity as CM
    t = now_ist()
    td = str(t.date())
    for name, (ft, fr) in list(CM.FR.items()):
        try:
            m5 = fr.get("5M")
            if m5 is None or len(m5) < 25 or str(m5.index[-1].date()) != td:
                continue
            c0, c2 = float(m5["close"].iloc[-1]), float(m5["close"].iloc[-3])
            m10 = (c0 / c2 - 1) * 100
            v = m5["volume"]
            base = float(v.iloc[-22:-2].mean() or 0)
            vx = float(v.iloc[-2:].mean() / base) if base else 0
            if abs(m10) < MCXBM_CFG["m10"] or (fr.get("has_vol") and vx < MCXBM_CFG["vol"]):
                continue
            side = "SURGE" if m10 > 0 else "CRASH"
            # v231: day change vs yesterday's last 5-min close. A 10-min drop on a +2 % day is a DIP (pullback), not a crash;
            # a 10-min jump on a −2 % day is a BOUNCE. Only a move WITH the day (or on a flat day) is a real CRASH / SURGE.
            prev = m5[m5.index.date < m5.index[-1].date()]
            day = round((c0 / float(prev["close"].iloc[-1]) - 1) * 100, 2) if len(prev) else None
            real = day is None or (day <= MCXBM_CFG.get("against", 1.0) if side == "CRASH" else day >= -MCXBM_CFG.get("against", 1.0))
            bar = (m5.index[-1] + pd.Timedelta(minutes=5)).strftime("%H:%M")
            k = f"MCX|{name}|{side}|{td}"
            seg = m5.iloc[-3:]
            inv = float(seg["low"].min()) if side == "SURGE" else float(seg["high"].max())
            old = MCXBM.get(k)
            if old and old.get("bar") != bar and abs(m10) <= abs(old.get("m10", 0)):
                old.update(price=c0, day=day)
                continue
            MCXBM[k] = {"k": f"MCX|{name}|{old['time'] if old else bar}|{side}", "symbol": name, "side": side, "crash": True, "mcx": True,
                        "m10": round(m10, 2), "vol": round(vx, 1), "time": old["time"] if old else bar, "bar": bar, "price": c0, "sl": round(inv, 2),
                        "date": td, "full": f"{td} {old['time'] if old else bar}", "day": day, "real": bool(real),
                        "kind": side if real else ("DIP" if side == "CRASH" else "BOUNCE")}
        except Exception:
            continue
    for k in [k for k, r in MCXBM.items() if r.get("date") != td]:
        MCXBM.pop(k, None)
    return sorted([r for r in MCXBM.values()], key=lambda r: r["full"], reverse=True)[:4]


def big_flows(td=None):
    """v172: today's 🐋 big-player volume flows (15-min candle ≥ N× volume) + ⚡ early flows, stocks AND commodities, newest first."""
    from krt import bigvol as _BV
    td = td or str(now_ist().date())
    out = []
    for r in list(_BV.FEED.values()):
        if r.get("date") != td or r.get("side") not in ("BUY", "SELL") or r.get("backfill"):
            continue
        if r.get("symbol") in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY"):
            continue
        hm = str(r["time"])[-5:]
        out.append({**r, "k": f"FLOW|{r['symbol']}|{hm}|{r['side']}", "full": f"{td} {hm}", "hm": hm})
    for r in list(_BV.EARLY.values()):
        if r.get("date") == td and r.get("side") in ("BUY", "SELL"):
            out.append({**r, "k": f"FLOW|{r['symbol']}|{r['time']}|{r['side']}", "full": r.get("full") or f"{td} {r['time']}", "hm": r["time"]})
    out.sort(key=lambda r: str(r["full"]), reverse=True)
    seen, res = set(), []
    for r in out:
        if (r["symbol"], r["side"]) in seen:
            continue
        seen.add((r["symbol"], r["side"]))
        res.append(r)
    return res[:8]


def _pick_conflicts(out):
    """v181: never TAKE NOW on CE and PE of the same symbol together, and never the same option twice.
    1) same symbol + side + strike → keep only the newest card.  2) CE and PE both live → the 5-min chart decides (CONFIRMED side wins);
    if the chart confirms neither, BOTH become SKIP ("buyers and sellers fighting — no trade"). Losers say why."""
    live = ("TAKE NOW", "WAIT")
    seen = {}
    for k, v in sorted(out.items(), key=lambda kv: str(kv[1].get("ts")), reverse=True):
        if v.get("state") not in live:
            continue
        sig = (v["symbol"], v["side"], v.get("strike"))
        if sig in seen:
            v.update(state="SKIP", take=False, why="same option as the newer card above — not a second trade")
            continue
        seen[sig] = k
    by = {}
    for k, v in out.items():
        if v.get("state") in live:
            by.setdefault(v["symbol"], {}).setdefault(v["side"], []).append(k)
    for sym, sides in by.items():
        if "CE" not in sides or "PE" not in sides:
            continue
        ce, pe = spider_chart(sym, "CE"), spider_chart(sym, "PE")
        win = "CE" if ce["verdict"] == "CONFIRMED" and pe["verdict"] != "CONFIRMED" else "PE" if pe["verdict"] == "CONFIRMED" and ce["verdict"] != "CONFIRMED" else None
        for sd, keys in sides.items():
            if sd == win:
                for k in keys:
                    out[k]["why"] = f"{out[k]['why']} · 📊 chart confirms {sd} ({(ce if sd == 'CE' else pe)['ok']}/7)"
                continue
            for k in keys:
                out[k].update(state="SKIP", take=False,
                              why=(f"⚔ CONFLICT — {sym} CE and PE flows together; chart confirms {win} ({(ce if win == 'CE' else pe)['ok']}/7), not {sd}" if win else
                                   f"⚔ CONFLICT — {sym} buyers and sellers fighting (chart CE {ce['ok']}/7 · PE {pe['ok']}/7) — no trade until one side wins"))


def alert_picks():
    """🎯 v145: every live alert gets an exact option to take — strike, premium, entry / SL / targets, TAKE or SKIP. Cached 10 s."""
    if time.time() - APC["t"] < 10:
        return APC["d"]
    from krt import trident as _TR, crash as _CR, bigvol as _BV
    out = {}
    t = now_ist()
    td = str(t.date())

    def _q(st):
        return opt_quotes([(st.get("exch"), st.get("token"))]).get(str(st.get("token"))) or {}

    def mk(key, sym, side, spot, inv, take, why, wait=False, mcx=False, ts=None):
        """state: TAKE NOW · WAIT · MISSED (old, don't chase) · SKIP (too risky even OTM). v147: if ATM risks > ₹2,500 for 1 lot,
        step 1–4 strikes OTM (cheaper premium, lower delta) until the 1-lot risk fits — instead of just saying SKIP."""
        try:
            fo = fit_option(sym, side, spot, inv, mcx=mcx, max_otm=8 if mcx else 4)
            if not fo:
                return
            st, q, plan, bad, otm = fo
            state = "SKIP" if bad else ("TAKE NOW" if take else ("WAIT" if wait else "MISSED"))
            out[key] = {"symbol": sym, "side": side, "strike": st.get("strike"), "expiry": st.get("expiry"), "token": st.get("token"), "exch": st.get("exch"),
                        "lot": st.get("lot"), "contract": st.get("contract"), "ltp": q["ltp"], "plan": plan, "ul_sl": round(inv, 2), "otm": otm,
                        "take": state == "TAKE NOW", "state": state, "ts": str(ts or t.strftime("%Y-%m-%d %H:%M")),
                        "why": (f"too risky: {bad} even {otm or 4} strikes OTM" if bad else why) + (f" · {otm} strike(s) OTM so 1 lot fits ₹2,500" if otm and not bad else "")}
        except Exception:
            traceback.print_exc()
    try:
        U = _CR.TURN
        if U.get("side") and U.get("date") == td:
            spot = float((TICK["items"].get("NIFTY") or {}).get("ltp") or 0)
            if spot:
                up = U["side"] == "UP"
                lvl = _CR.DAY.get("lo") if up else _CR.DAY.get("hi")
                inv = max(lvl or 0, spot * 0.9975) if up else min(lvl or 1e9, spot * 1.0025)
                mk("turn", "NIFTY", "CE" if up else "PE", spot, inv, True,
                   "short covering — buyers in control" if up else "profit booking — sellers in control")
        for r in sorted(_BV.SCR.values(), key=lambda r: r["full"], reverse=True)[:4]:
            if r["date"] != td:
                continue
            fresh = (t - pd.Timestamp(r["full"])).total_seconds() <= 20 * 60 and r.get("result") is None
            mk(f"SCR|{r['symbol']}|{r['time']}|{r['side']}", r["symbol"], "PE" if r["side"] == "CRASH" else "CE", float(r["price"]),
               float(r["ul_sl"]), fresh, f"fresh {'crash' if r['side'] == 'CRASH' else 'surge'} — small size" if fresh else "older than 20 min — move already happened, don't chase",
               ts=r["full"])
        _bm_persist()
        for r in big_flows(td):                            # v172 🐋 stock + MCX big-player flow → an option too (was index-only on screen)
            try:
                age = (t - pd.Timestamp(r["full"])).total_seconds()
            except Exception:
                age = 9e9
            fresh = age <= 20 * 60
            px_ = float(r.get("now") or r.get("price") or 0)
            if not px_:
                continue
            buy = r["side"] == "BUY"
            inv = float(r.get("low") or px_ * 0.994) if buy else float(r.get("high") or px_ * 1.006)
            if (buy and inv >= px_) or (not buy and inv <= px_):
                inv = px_ * (0.994 if buy else 1.006)
            mk(r["k"], r["symbol"], "CE" if buy else "PE", px_, inv, fresh,
               (f"fresh big {'BUY' if buy else 'SELL'} flow {r.get('mult') or ''}× — small size" if fresh else "older than 20 min — move already happened, don't chase"),
               mcx=r.get("exch") == "MCX", ts=r["full"])
        for r in mcx_big_moves():                          # v163 🛢 commodity big moves
            fresh = (t - pd.Timestamp(r["full"])).total_seconds() <= 20 * 60
            mk(r["k"], r["symbol"], "PE" if r["side"] == "CRASH" else "CE", r["price"], r["sl"], fresh,
               f"fresh commodity {'crash' if r['side'] == 'CRASH' else 'surge'} — small size" if fresh else "older than 20 min — move already happened, don't chase",
               mcx=True, ts=r["full"])
        from krt import footprint as _FPm
        for x in [x for x in list(_FPm.STATE.get("signals") or [])[-30:] if x.get("date") == td and x["symbol"] in ("NIFTY", "BANKNIFTY", "SENSEX")
                  and abs(x.get("delta_pct") or 0) >= 60 and (x.get("stack") or 0) >= 3][-3:]:
            spot = float((TICK["items"].get(x["symbol"]) or {}).get("ltp") or 0)
            if not spot:
                continue
            ce = x["side"] == "CE"
            age = (t - pd.Timestamp(f"{x['date']} {x['time']}")).total_seconds()
            against = _CR.TURN.get("side") == ("DOWN" if ce else "UP")
            mk(f"IDX|{x['key']}", x["symbol"], "CE" if ce else "PE", spot, spot * (0.9975 if ce else 1.0025), age <= 15 * 60 and not against,
               "big futures flow, fresh" if age <= 15 * 60 and not against else ("older than 15 min — don't chase" if age > 15 * 60 else
                                                                                  "market is turning the other way — wait until the turn alert ends"),
               wait=age <= 15 * 60 and against, ts=f"{x['date']} {x['time']}")
    except Exception:
        traceback.print_exc()
    try:
        _pick_conflicts(out)
    except Exception:
        traceback.print_exc()
    APC.update(t=time.time(), d=out)
    return out


RMC = {"t": 0, "d": None, "trk": 0, "cal": None}


def roadmap_state():
    """🗺 v133 Level Roadmap for the 4 indices — live, light (no status bundle), cached 3 s."""
    if time.time() - RMC["t"] < 3 and RMC["d"]:
        return RMC["d"]
    from krt import roadmap as RMP
    t = now_ist()
    full = STATE.get("full") or {}
    I = {x.get("index"): x for x in full.get("index") or []}
    P = full.get("predict") or {}
    acc = (P.get("acc") or {}).get("dir_pct")
    today = str(full.get("session") or "")[:10] == str(t.date())
    out = {}
    for n in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX"):
        ix = I.get(n) or {}
        if today:
            RMP.seed_day(n, t, ix.get("day_high"), ix.get("day_low"))
        spot = (TICK["items"].get(n) or {}).get("ltp") or ix.get("spot")
        try:
            out[n] = RMP.build(n, spot, t, ix if today else {}, P if (n == "NIFTY" and today) else None, acc)
        except Exception as e:
            out[n] = {"err": str(e)[:120]}
    if market_open(t) and time.time() - RMC["trk"] > 60:
        RMC["trk"] = time.time()
        try:
            from krt.calls import STORE as _S, CALLS_LOCK as _CL
            RMC["cal"] = RMP.track(out.get("NIFTY"), _S, t, _CL)
        except Exception:
            traceback.print_exc()
    RMC.update(t=time.time(), d={"time": real_hms(), "market_open": market_open(t), "maps": out, "calibration": RMC["cal"]})
    return RMC["d"]


EXC = {"t": 0, "d": None}
EXFS = {"day": None, "seen": {}}          # v171: box|symbol|side → first time seen + premium then


def _ex_stamp(boxes, now=None):
    """v171: every expert pick shows WHICH setup and WHAT TIME it first came, plus ⚡ LIVE / ⏳ WAIT / ⛔ LATE (same rule everywhere)."""
    now = now or now_ist()
    day = str(now.date())
    if EXFS["day"] != day:
        EXFS.update(day=day, seen={})
    for bk, picks in boxes:
        for p_ in picks or []:
            k = f"{bk}|{p_.get('symbol')}|{p_.get('side')}"
            o = p_.get("strike") or {}
            cl = p_.get("call") or {}
            prem = cl.get("ltp") if cl else o.get("ltp")
            f = EXFS["seen"].get(k)
            if not f:
                f = EXFS["seen"][k] = {"t": now.strftime("%H:%M"), "prem": prem}
            elif f.get("prem") is None and prem:
                f["prem"] = prem
            ref = cl.get("entry") or f.get("prem")
            p_["first_seen"] = f["t"]
            p_["setup"] = p_.get("method") or bk
            p_["entry_ref"] = ref
            p_["entry_state"] = entry_state(ref, cl.get("sl"), prem or ref, (cl.get("targets") or [None])[0], "OPEN", f["t"], now)


def _expert_index_cmd(full):
    """v163: Expert-style 📊 Index and 🛢 Commodity picks from engines that already run (no extra broker calls)."""
    from krt import experts as EX, commodity as CM
    IX, CX = [], []
    P = (full or {}).get("predict") or {}
    nf_ = next((x for x in (full or {}).get("index") or [] if x.get("index") == "NIFTY"), {}) or {}
    npct_ = nf_.get("pct")
    for x in (full or {}).get("index") or []:
        try:
            sd = x.get("suggest")
            if npct_ is not None and abs(float(npct_)) >= 0.5 and sd in ("CE", "PE") and (sd == "CE") != (float(npct_) > 0):
                continue                               # v164: never an index pick against a clear NIFTY day trend (was NIFTY PE + SENSEX CE together)
            why = [f"Index OI bias: {x.get('bias') or '–'} · confidence {x.get('confidence') or '–'}", f"PCR {x.get('pcr')} · support {x.get('support')} · resistance {x.get('resistance')}"]
            sc = int(x.get("confidence") or 0) if isinstance(x.get("confidence"), (int, float)) else 60
            if P.get("dir") in ("UP", "DOWN"):
                pd_ = "CE" if P["dir"] == "UP" else "PE"
                if not sd:
                    sd = pd_ if (P.get("prob") or 0) >= 60 else None
                sc += 10 if sd == pd_ else -15
                why.append(f"market prediction {P['dir']} {P.get('prob')}%" + (" ✓ agrees" if sd == pd_ else " ✗ disagrees"))
            if sd not in ("CE", "PE"):
                continue
            o = ((x.get("plans") or {}).get(sd) or {}).get("option") or {}
            pl = o.get("plan") or {}
            pk = EX._pick(x["index"], sd, sc, why, f"option entry ₹{pl.get('entry')}" if pl.get("entry") else "at market on a 5-min close in direction",
                          (x.get("plans") or {}).get(sd, {}).get("ul_sl"), ((x.get("plans") or {}).get(sd, {}).get("ul_targets") or [None])[0], "📊 Index options")
            pk["ltp"] = x.get("spot")
            if o.get("token"):
                pk["strike"] = {"strike": o.get("strike"), "expiry": o.get("expiry"), "lot": o.get("lot"), "contract": o.get("contract"),
                                "token": o.get("token"), "exch": o.get("exch") or "NFO", "ltp": o.get("ltp") or pl.get("entry")}
            IX.append(pk)
        except Exception:
            continue
    t_ = now_ist()
    mcx_live = t_.weekday() < 5 and "09:00" <= t_.strftime("%H:%M") <= "23:55"
    from krt.calls import STORE as store259
    allowed259 = None                                   # v262: MCX rising cards no longer filtered by v259
    for r in (CM.STATE.get("rows") or []) if mcx_live else []:   # v164: no last-night READY cards before MCX opens
        try:
            b = r.get("best") or {}
            key259 = {"ORDERFLOW":"flow","MCXMOM":"mom"}.get(b.get("strategy"))
            if False and key259:
                continue
            if not b.get("side") or b.get("stage") not in ("CONFIRMED", "READY"):
                continue
            o, pl = b.get("option") or {}, b.get("plan") or {}
            why = [f"{b.get('name')} · {b.get('stage')} · score {b.get('score')}", f"regime {r.get('regime') or '–'}"] + \
                  [f"✓ {k}" for k, v in (b.get("chk") or {}).items() if v][:4]
            ssl = b.get("spot_sl")
            px_ = r.get("px")
            if ssl is not None and px_ and ((b["side"] == "CE" and ssl >= px_) or (b["side"] == "PE" and ssl <= px_)):
                ssl = None                             # v164: an SL on the wrong side of price (GOLD PE SL below price) is not a stop — hide it
            pk = EX._pick(r["name"], b["side"], b.get("score") or 0, why, "now (confirmed)" if b.get("stage") == "CONFIRMED" else "on confirmation (READY)",
                          ssl, None, "🛢 Commodity")
            if pl.get("sl"):
                pk["why"].append(f"option SL ₹{pl.get('sl')} · T ₹{' / ₹'.join(str(v) for v in (pl.get('targets') or [])[:3])}")
            pk["ltp"] = r.get("px")
            if o.get("token"):
                pk["strike"] = {"strike": o.get("strike"), "expiry": o.get("expiry"), "lot": o.get("mult"), "contract": o.get("contract"),
                                "token": o.get("token"), "exch": "MCX", "ltp": pl.get("entry")}
            CX.append(pk)
        except Exception:
            continue
    return sorted(IX, key=lambda p: -p["score"])[:4], sorted(CX, key=lambda p: -p["score"])[:4]


def experts_state():
    """🎓 v127 expert-style picks (4 screens) — 20 s cache. Strikes from the instrument master, premiums live."""
    if time.time() - EXC["t"] < 20 and EXC["d"]:
        return EXC["d"]
    try:
        from krt import experts as EX, smc as SMC
        from krt.money import SECTOR
        from krt.ailab import STATE as LAB
        from krt.calls import STORE as _S, PROVEN, OPEN as _OP
        from krt import fullscan as FSm
        full, money, nifty, lq, lv, age, rg, AL = _v3_inputs()
        oi = {r["symbol"]: r.get("kind") for r in AL.oi_flow(full.get("oi_buildup"), lq)}
        npct = nifty.get("pct")
        rs, sma = EX._rs_table(FSm.C.get("bars") or {})
        secs = {x["sector"]: x["pct"] for x in money.get("sectors") or []}
        pb = (LAB.get("prebreak") or {}).get("rows") or []
        A = EX.price_action_oi(lq, lv, oi, npct)
        B = EX.quality_rank(lq, secs, SECTOR, oi, npct, rs, sma)
        C = EX.vcp_breakout(pb, rs, sma, lq)              # v262: v258 behaviour
        jv = (jarvis_state() or {}).get("top") or []
        lab = [e for e in (LAB.get("enter") or {}).get("rows") or [] if e.get("status") == "OK"]
        sm = SMC.STATE.get("setups") or []
        ccd = cc_state() or {}
        big = ccd.get("big") or []
        mv = [r for t in ("gainers", "losers", "breakouts", "breakdowns") for r in ((ccd.get("movers") or {}).get(t) or [])]
        day = str(now_ist().date())
        T_ = PROVEN.get("tiers") or {}
        calls = [c for c in (_S.load().get("calls") or {}).values() if c.get("date") == day and c.get("status") in _OP and not c.get("shadow")
                 and c.get("kind") != "PICK"]
        star = [c for c in calls if (T_.get(c.get("source") or c.get("kind")) or {}).get("tier") == "STAR"]
        srcs = [("JARVIS TAKE", 2, [(r["symbol"], r["side"]) for r in jv if r.get("verdict") == "TAKE"]),
                ("AI Lab ENTER", 2, [(e["symbol"], e["side"]) for e in lab if (e.get("confidence") or 0) >= 80]),
                ("AI Lab watch", 1, [(e["symbol"], e["side"]) for e in lab if (e.get("confidence") or 0) < 80]),
                ("SMC/ICT", 2, [(x["symbol"], x["side"]) for x in sm if x.get("decision") == "TAKE"]),
                ("SMC forming", 1, [(x["symbol"], x["side"]) for x in sm if x.get("decision") == "WAIT" and x.get("zone")]),
                ("Big players", 2, [(r["symbol"], (r.get("opt") or {}).get("side")) for r in big if (r.get("ai") or {}).get("tag") == "TAKE" and r.get("opt")]),
                ("Top Movers guide", 1, [(r["symbol"], "CE" if r["ai"]["tag"] == "BUY CE" else "PE") for r in mv if (r.get("ai") or {}).get("tag", "").startswith("BUY")]),
                ("⭐ star strategy call", 2, [(c["symbol"], c["side"]) for c in star]),
                ("PA+OI screen", 1, [(p["symbol"], p["side"]) for p in A]), ("Quality screen", 1, [(p["symbol"], p["side"]) for p in B]),
                ("VCP screen", 1, [(p["symbol"], p["side"]) for p in C]),
                ("Pre-breakout", 1, [(p["symbol"], p["side"]) for p in pb if p.get("status") == "BREAKING"])]
        mdir = "CE" if (npct or 0) >= 0.25 else "PE" if (npct or 0) <= -0.25 else None
        D = EX.consensus(srcs, mdir)
        allp = A + B + C + D
        its = []
        for p_ in allp:
            c_ = next((c for c in calls if c["symbol"] == p_["symbol"] and c.get("side") == p_["side"]), None)
            if c_:
                p_["call"] = {"id": c_["id"], "entry": c_.get("entry"), "sl": c_.get("sl"), "targets": (c_.get("targets") or [])[:3], "ltp": c_.get("ltp"),
                              "strike": c_.get("strike"), "src": c_.get("source")}
            px = (lq.get(p_["symbol"]) or {}).get("ltp")
            p_["ltp"] = px
            if px:
                st_ = _cc_strike(p_["symbol"], p_["side"], px)
                if st_:
                    p_["strike"] = dict(st_)
                    its.append((st_.get("exch"), st_.get("token")))
        qq = opt_quotes(its)
        for p_ in allp:
            if p_.get("strike"):
                p_["strike"]["ltp"] = (qq.get(str(p_["strike"].get("token"))) or {}).get("ltp")
        IX, CX = _expert_index_cmd(full)                  # v163: 📊 index + 🛢 commodity boxes (stocks-only before)
        _ex_stamp([("idx", IX), ("cmd", CX), ("pa", A), ("qr", B), ("vcp", C), ("con", D)])
        d = {"time": now_ist().strftime("%d %b %H:%M:%S"), "nifty": npct, "boxes": [
            {"key": "idx", "title": "📊 Index options — NIFTY · BANKNIFTY · FINNIFTY · SENSEX", "style": "OI walls + PCR + market prediction",
             "rule": "Index OI bias with option-chain walls · market prediction agrees · only the side the chain + trend support", "picks": IX},
            {"key": "cmd", "title": "🛢 Commodity options — MCX (till 11:30 PM)", "style": "V4 commodity strategies",
             "rule": "Order Flow · CQSMC · Silver Bullet · VWAP MR · MCX momentum on the future — best READY / CONFIRMED setup per commodity", "picks": CX},
            {"key": "pa", "title": "📈 Price Action + OI + Market Direction", "style": "Gaurav Reddy's approach", "rule": "trade only with NIFTY · price past PDH/PDL and holding VWAP · fresh OI build-up on the same side", "picks": A},
            {"key": "qr", "title": "🏅 Quality stock selection + setup ranking", "style": "Asit Baran Pati's approach", "rule": "strongest / weakest sectors · relative strength vs NIFTY · clean daily trend · liquid · not extended", "picks": B},
            {"key": "vcp", "title": "🌀 VCP + volume breakout + relative strength", "style": "Mark Minervini's method (long-only)", "rule": "tightening ranges + drying volume near the 20-day high · RS rating ≥70 · buy only the breakout with ≥1.5× volume", "picks": C},
            {"key": "con", "title": "🎓 Experienced-trader consensus", "style": "all terminal engines vote", "rule": "JARVIS · AI Lab · SMC · big players · Top Movers · ⭐ star calls · the 3 screens — more independent agreement ranks higher", "picks": D}], "world": worldtop_state(), "top10": top10_state(), "lib": lib_state()}
    except Exception as e:
        traceback.print_exc()
        d = {"err": str(e)[:150]}
    EXC.update(t=time.time(), d=d)
    return d


def bp_rows(n=30, mkt=None):
    """🐋 v126 today's big-player spikes (newest alert first) + strike + live premium + TAKE / WAIT / LATE / AVOID."""
    from krt import bigvol as BV, bpadvice as BA, fullscan as FSm, guide as GD
    day = str(now_ist().date())
    lq = FSm.C.get("live_q") or {}
    rows = [dict(r) for r in BV.FEED.values() if r.get("date") == day]
    # v140: ⚡ live early spikes join the table too — it kept moving even when the 5-min candle sweep was paused (memory) at 13:09
    have = {(r["symbol"], r["side"]) for r in rows if (r.get("seen") or "") >= (now_ist() - pd.Timedelta(minutes=15)).strftime("%H:%M:%S")}
    for e in BV.EARLY.values():
        if e.get("date") == day and (e["symbol"], e["side"]) not in have:
            p_, m_ = float(e.get("price") or 0), float(e.get("move") or 0)
            p0 = p_ / (1 + m_ / 100) if p_ else 0          # price 2 minutes before the spike → the spike's range
            rows.append({**e, "seen": str(e.get("full") or "")[11:19], "end": e["time"], "now": p_, "low": min(p_, p0), "high": max(p_, p0)})
    rows.sort(key=lambda r: (not r.get("backfill"), (r.get("seen") or r.get("end") or "")), reverse=True)
    rows = rows[:n]
    q = opt_quotes([((r.get("opt") or {}).get("exch"), (r.get("opt") or {}).get("token")) for r in rows])
    t0 = now_ist().tz_localize(None)
    for r in rows:
        o = r.get("opt") or {}
        oq = q.get(str(o.get("token"))) or {}
        r["opt_ltp"] = oq.get("ltp")
        npx = (lq.get(r["symbol"]) or {}).get("ltp") or r.get("now") or r.get("price")
        r["now"] = npx
        r["ai"] = BA.advise(r, npx, oq.get("ltp"), mkt, t0)
    return rows


def _cc_strike(sym, side, px):
    """Nearest listed strike (nearest expiry ≥1 day) — cached per day / symbol / side / 1% price bucket."""
    key = (str(now_ist().date()), sym, side, round(px / max(px * 0.01, 0.05)))
    if key not in CCST:
        from krt import bigvol as BV
        from krt.instruments import load as load_inst
        CCST[key] = BV.strike_for(load_inst(ROOT / "data" / "cache"), sym, side, px)
        if len(CCST) > 3000:
            CCST.clear()
    return CCST[key]


def cc_state():
    """🏛 V3.0 Command Center: top strip + top movers (5 s cache)."""
    if time.time() - V3C["cc"][0] < 5 and V3C["cc"][1]:
        return V3C["cc"][1]
    try:
        from krt import command as CMD, guide as GD, bigvol as BV
        from krt.calls import STORE as _S, OPEN as _OP
        full, money, nifty, lq, lv, age, rg, AL = _v3_inputs()
        oi = AL.oi_flow(full.get("oi_buildup"), lq)
        day = str(now_ist().date())
        cl = [c for c in (_S.load().get("calls") or {}).values() if c.get("date") == day and c.get("kind") == "PICK"]     # YOUR paper trades
        closed = [c for c in cl if c.get("status") not in _OP and c.get("pnl_lot") is not None]
        net = round(sum(c["pnl_lot"] for c in closed))
        streak = 0
        for c in sorted(closed, key=lambda c: str(c.get("exit_time") or ""), reverse=True):
            if (c.get("pnl_lot") or 0) < 0:
                streak += 1
            else:
                break
        risk = {"net": net, "open": sum(1 for c in cl if c.get("status") in _OP), "closed": len(closed), "sl_streak": streak, "whose": "your paper trades",
                "status": ("LOCKED" if RISK_LOCK else "OVER LIMIT") if net <= -7500 else "COOLDOWN" if streak >= 2 else "OK"}
        scan = {"last": STATE.get("full_last"), "running": STATE.get("full_running"), "age": None if age is None else int(age),
                "fresh": "LIVE" if age is not None and age <= 180 else "STALE" if age is not None else "NO DATA", "market_open": market_open(now_ist())}
        d = {"strip": GD.strip(rg, BV.feed_report().get("summary"), risk, scan), "regime": rg,
             "movers": CMD.movers(lq, lv, oi, BV.get, mkt=("BEAR" if "BEAR" in str(rg.get("label")) else "BULL" if "BULL" in str(rg.get("label")) else None),
                                  strike_of=_cc_strike), "time": now_ist().strftime("%d %b %H:%M:%S")}
        M_ = d["movers"]
        day_, hm_ = str(now_ist().date()), now_ist().strftime("%H:%M")
        its = []
        for tab in ("gainers", "losers", "volume", "oi", "breakouts", "breakdowns"):
            for i_, r_ in enumerate(M_.get(tab) or []):
                k_ = (day_, tab, r_["symbol"])
                MOVSEEN.setdefault(k_, hm_)
                r_["since"] = MOVSEEN[k_]
                st_ = (r_.get("ai") or {}).get("strike") or {}
                if i_ < 15 and st_.get("token"):
                    its.append((st_.get("exch"), st_.get("token")))
        if len(MOVSEEN) > 5000:
            for k_ in [k_ for k_ in MOVSEEN if k_[0] != day_]:
                MOVSEEN.pop(k_, None)
        qq_ = opt_quotes(its)
        for tab in ("gainers", "losers", "volume", "oi", "breakouts", "breakdowns"):
            for r_ in M_.get(tab) or []:
                st_ = (r_.get("ai") or {}).get("strike") or {}
                if st_.get("token"):
                    r_["opt_ltp"] = (qq_.get(str(st_["token"])) or {}).get("ltp")
        d["big"] = bp_rows(30, "BEAR" if "BEAR" in str(rg.get("label")) else "BULL" if "BULL" in str(rg.get("label")) else None)
    except Exception as e:
        traceback.print_exc()
        d = {"err": str(e)[:120]}
    V3C["cc"] = (time.time(), d)
    return d


def guide_state():
    """🧭 Market Guide box (10 s cache)."""
    if time.time() - V3C["guide"][0] < 10 and V3C["guide"][1]:
        return V3C["guide"][1]
    try:
        from krt import guide as GD, bigvol as BV, coach as CO
        from krt.calls import STORE as _S
        full, money, nifty, lq, lv, age, rg, AL = _v3_inputs()
        jv = jarvis_state() or {}
        calls = list((_S.load().get("calls") or {}).values())
        d = GD.build(rg, jbrain_state(), money, nifty, jv.get("top") or [], list(BV.FEED.values()), list(BV.EARLY.values()), calls,
                     (adv_state() or {}).get("calls") or [], (events_state() or {}).get("results") or [],
                     coach_of=lambda c: CO.advise(c), now=now_ist().tz_localize(None),
                     smc=__import__("krt.smc", fromlist=["STATE"]).STATE.get("setups") or [],
                     breadth=(lambda b: {"up": b[0], "down": b[1]} if b else None)(__import__("krt.calls", fromlist=["breadth_now"]).breadth_now()))
    except Exception as e:
        traceback.print_exc()
        d = {"err": str(e)[:120]}
    V3C["guide"] = (time.time(), d)
    return d


def jsniper_state():
    """🎯 JARVIS Sniper cards (5 s cache)."""
    if time.time() - V3C["sn"][0] < 5 and V3C["sn"][1]:
        return V3C["sn"][1]
    try:
        from krt import jsniper as JS, bigvol as BV, v4 as V4
        full, money, nifty, lq, lv, age, rg, AL = _v3_inputs()
        jv = jarvis_state() or {}
        jb = jbrain_state() or {}
        d = JS.build(jv.get("top") or [], lq, lv, money.get("sectors"), (events_state() or {}).get("results") or [], jb.get("avoid") or [],
                     list(BV.EARLY.values()), V4.STATE.get("setups") or [], rg.get("label"), age if market_open(now_ist()) else None)
    except Exception as e:
        traceback.print_exc()
        d = {"err": str(e)[:120]}
    V3C["sn"] = (time.time(), d)
    return d


def adv_state():
    try:
        from krt import advance as ADV
        from krt.calls import STORE as _S
        return ADV.report(list((_S.load().get("calls") or {}).values()), str(now_ist().date()))
    except Exception as e:
        return {"err": str(e)[:100]}


JVP = {"pushed": set()}           # v123: was JVC — clashed with the JARVIS cache and broke /api/status after a restart


def jv_combos():
    """🟡 Big-player spike TODAY on a stock that has an OPEN call on the same side (BUY→CE, SELL→PE) → strongest alert."""
    from krt import bigvol as BV
    from krt.calls import STORE as _S, OPEN as _OP
    day = str(now_ist().date())
    calls = [c for c in (_S.load().get("calls") or {}).values() if c.get("date") == day and c.get("status") in _OP and not c.get("shadow")
             and c.get("kind") != "PICK"]
    by = {}
    for c in calls:
        by.setdefault((c["symbol"], c["side"]), c)
    out = []
    dlab = pd.Timestamp(day).strftime("%d %b")
    for r in list(BV.FEED.values()) + list(BV.EARLY.values()):
        if r["date"] != day or r["side"] not in ("BUY", "SELL"):
            continue
        c = by.get((r["symbol"], "CE" if r["side"] == "BUY" else "PE"))
        if not c:
            continue
        ear = bool(r.get("early"))
        ct = r["time"] if ear else r["time"][11:16]
        seen = r["time"] if ear else (r.get("seen") or ct)[:5]
        if r.get("backfill"):
            seen = r.get("end") or ct
        ctime = str(c.get("time") or "")[:5]
        # v124: the big-player move must be close to the call (≤45 min before it, or after it) — an old spike is not a reason now
        try:
            gap = (pd.Timestamp(f"{day} {ctime}") - pd.Timestamp(f"{day} {ct}")).total_seconds() / 60
        except Exception:
            gap = 0
        if gap > 45:
            continue
        t_ = max(seen, ctime)                     # the combo exists only once BOTH happened → that is its time
        out.append({"key": f"{c['id']}|{r['time']}", "t": t_, "d": day, "dl": dlab, "k": "combo", "side": c["side"], "id": c["id"],
                    "when": f"{dlab} · JARVIS alert {t_} · call {ctime} · big {r['side']} {'seen ' + seen if ear else 'candle ' + ct}",
                    "txt": f"BUY {c['symbol']} {c.get('strike') or ''} {c['side']} — {c.get('source')} call ({ctime}) + {'⚡ early ' if ear else ''}big {r['side']} {r['mult']}× at {ct} "
                           f"@ ₹{r['price']:g} · entry ₹{c.get('entry')} · SL ₹{c.get('sl')} · T1 ₹{(c.get('targets') or ['–'])[0]} · LTP ₹{c.get('ltp')}"})
    out.sort(key=lambda a: a["t"], reverse=True)
    return out


def jv_combo_push(send):
    for a in jv_combos():
        if a["key"] in JVP["pushed"]:
            continue
        JVP["pushed"].add(a["key"])
        try:
            send("🟡 JARVIS: " + a["txt"], "combo|" + a["key"], True)
        except Exception:
            pass


def jv_alerts():
    """🔔 v118 JARVIS alert feed (like the bell panel): big-player spikes + every new call today, newest first."""
    out = []
    try:
        from krt import bigvol as BV
        from krt.calls import STORE as _S
        day = str(now_ist().date())
        dlab = pd.Timestamp(day).strftime("%d %b")
        for r in BV.EARLY.values():
            if r["date"] == day:
                o = r.get("opt") or {}
                out.append({"t": r["time"], "d": r["date"], "dl": dlab, "k": "early", "side": r["side"], "exch": "NSE", "sym": r["symbol"],
                            "when": f"⚡ {dlab} · seen {r['time']} (live, candle not closed yet)",
                            "txt": f"EARLY big {r['side']} building in {r['symbol']} · last 2 min vol {r['mult']}× normal · {r['move']:+.2f}% @ {r['price']:g}"
                                   + (f" → watch {o['strike']:g} {o['side']}" if o else "")})
        for r in BV.FEED.values():
            if r["date"] == day:
                o = r.get("opt") or {}
                bf = bool(r.get("backfill"))
                out.append({"t": (r.get("end") if bf else (r.get("seen") or r["time"][11:16]))[:5], "d": r["date"], "dl": dlab, "k": "whale", "side": r["side"],
                            "exch": r.get("exch"), "sym": r["symbol"], "old": bf,
                            "when": f"{dlab} · candle {r['time'][11:16]}–{r.get('end') or ''} · "
                                    + ("loaded after a server restart (old candle, not new)" if bf else f"alert {(r.get('seen') or '')[:5]}"),
                            "txt": (f"Big {r['side']} in {r['symbol']} · {r['mult']}× avg vol @ {r['price']:g}" if r["side"] != "ABSORB" else
                                    f"Big volume (absorption) in {r['symbol']} · {r['mult']}× avg vol @ {r['price']:g}")
                                   + (f" → watch {o['strike']:g} {o['side']}" if o else "")})
        for c in (_S.load().get("calls") or {}).values():
            if c.get("date") == day and not c.get("shadow") and c.get("kind") != "PICK":
                out.append({"t": str(c.get("time"))[:5], "d": day, "dl": dlab, "when": f"{dlab} · call {str(c.get('time'))[:5]}",
                            "k": "adv" if c.get("kind") == "ADVANCE" else "call", "side": c.get("side"),
                            "txt": f"{c.get('source')}: {c['symbol']} {c.get('strike') or ''} {c['side']} · entry ₹{c.get('entry')} · SL ₹{c.get('sl')}"})
    except Exception as e:
        out.append({"t": "", "d": "", "k": "err", "txt": str(e)[:80]})
    out.sort(key=lambda a: a["t"], reverse=True)
    try:
        out = jv_combos()[:20] + out                      # 🟡 combos always on top
    except Exception:
        pass
    return out[:100]


def jbrain_state():
    try:
        from krt import jarvis_brain as JB, fullscan as FSm
        rep = JB.report()
        try:                                       # v126: level map → strike to buy + live premium + when to enter
            lq = FSm.C.get("live_q") or {}
            L = [dict(m) for m in (rep.get("levels") or [])]
            its = []
            for m in L:
                px = (lq.get(m["symbol"]) or {}).get("ltp") or m.get("px")
                m["px_live"] = px
                if m.get("bias") in ("CE", "PE") and px:
                    st_ = _cc_strike(m["symbol"], m["bias"], px)
                    m["strike_buy"] = st_
                    if st_ and st_.get("token"):
                        its.append((st_.get("exch"), st_["token"]))
            qq = opt_quotes(its)
            for m in L:
                st_, px = m.get("strike_buy") or {}, m.get("px_live")
                if st_:
                    st_["ltp"] = (qq.get(str(st_.get("token"))) or {}).get("ltp")
                trig = m.get("buy_above") if m.get("bias") == "CE" else m.get("sell_below") if m.get("bias") == "PE" else None
                if not (m.get("bias") and px and trig):
                    m["when"] = "No side yet — wait for price to break a level with a 5-min close."
                elif (m["bias"] == "CE" and px > trig) or (m["bias"] == "PE" and px < trig):
                    far = abs(px - trig) / trig * 100
                    m["when"] = (f"Level already broken ({'above' if m['bias'] == 'CE' else 'below'} {trig:,.1f}) — "
                                 + (f"OK to enter now (only {far:.1f}% past it)" if far <= 0.6 else f"{far:.1f}% past it — wait for a retest of {trig:,.1f}, don't chase"))
                else:
                    m["when"] = f"Wait — enter only on a 5-min close {'above' if m['bias'] == 'CE' else 'below'} {trig:,.1f} ({abs(px - trig) / trig * 100:.1f}% away)."
            rep["levels"] = L
        except Exception:
            traceback.print_exc()
        return rep
    except Exception as e:
        return {"err": str(e)[:100]}


def bigvol_state():
    try:
        from krt import bigvol as BV
        rep = BV.feed_report()
        try:                                       # v126: AI action + live premium for the newest 30 spikes (same as Command Center)
            big = (V3C["cc"][1] or {}).get("big") or []
            rep["ai"] = {f"{r['symbol']}|{r['time']}": {"ai": r.get("ai"), "opt_ltp": r.get("opt_ltp"), "now": r.get("now")} for r in big}
        except Exception:
            pass
        return rep
    except Exception as e:
        return {"err": str(e)[:100]}


def jarvis_state():
    if time.time() - JVC["t"] > 5:
        try:
            from krt import jarvis as JV
            from krt.calls import STORE as _S
            JVC.update(t=time.time(), d=JV.report(_S.load(), now_ist()))
        except Exception as e:
            traceback.print_exc()
            JVC.update(t=time.time(), d={"err": str(e)[:200]})
    return JVC["d"]


def dhas_run(t):
    """🏹 DHASVANTH — grade new calls of the 5 strategies against the 9.5 checklist (frozen at signal time)."""
    from krt import dhasvanth as DH, fullscan as FSm
    from krt.calls import STORE as _S, CALLS_LOCK
    from krt.notify import both as _b
    try:
        from krt.money import SECTOR as _SEC
        from krt.mood import STATE as _MS
        sm = {z.get("sector"): z.get("score") for z in _MS.get("sectors") or []}
        sector_of = {k: {"name": v, "score": sm.get(v)} for k, v in _SEC.items()}
    except Exception:
        sector_of = {}
    D0 = _S.load()
    if market_open(t) and angel_configured():
        try:
            from krt.instruments import load as load_inst
            DH.prefetch(list((D0.get("calls") or {}).values()), D0.get("dhas") or {}, t, get_angel(), load_inst(ROOT / "data" / "cache"))
        except Exception:
            traceback.print_exc()
    with CALLS_LOCK:
        D = _S.load()
        ctx = jarvis_ctx(D, t, [], {})
        full = STATE.get("full") or {}
        ctx.update(bars=FSm.C.get("bars") or {}, trend=full.get("trend"), sector_of=sector_of, full=full)
        if DH.run(D, ctx, t, None, None, _b):
            _S.dirty = True
    DHC["t"] = 0


DHC = {"t": 0, "d": None}
FLC = {"t": 0, "d": None}


def filtered_state():
    """🏆 v110 BEST MODE — today's calls the quality filter hid (still tracked) + proof: filtered vs shown P&L."""
    if time.time() - FLC["t"] < 10:
        return FLC["d"]
    try:
        from krt.calls import STORE as _S, BEST, breadth_now, MARKET, OPEN as _OP
        day = str(now_ist().date())
        cs = [c for c in (_S.load().get("calls") or {}).values() if c.get("date") == day and c.get("kind") != "PICK" and c.get("status") != "VOID"]
        from krt.calls import _is_dup_shadow, PROVEN, proven_sources
        allsh = [c for c in cs if c.get("shadow")]
        dup = [c for c in allsh if _is_dup_shadow(c)]                         # v125: copies of a trade already shown — not separate ideas
        ret = [c for c in allsh if c.get("shadow_code") == "Q_RETIRED"]
        sh = [c for c in allsh if not _is_dup_shadow(c) and c.get("shadow_code") != "Q_RETIRED"]
        ok = [c for c in cs if not c.get("shadow")]
        st = lambda L: {"n": len(L), "closed": sum(1 for c in L if c.get("status") not in _OP), "win": sum(1 for c in L if c.get("status") not in _OP and (c.get("pnl_lot") or 0) > 0),
                        "net": round(sum(c.get("pnl_lot") or 0 for c in L))}
        rows = [{k: c.get(k) for k in ("id", "time", "symbol", "strike", "side", "source", "entry", "sl", "ltp", "status", "pnl_lot", "shadow_why")}
                for c in sorted(sh, key=lambda c: c.get("time") or "", reverse=True)]
        bym = {}
        for c in sh:
            m_ = bym.setdefault(c.get("source"), {"source": c.get("source"), "n": 0, "net": 0, "why": c.get("shadow_why")})
            m_["n"] += 1
            m_["net"] += round(c.get("pnl_lot") or 0)
        try:
            proven_sources(_S.load())
        except Exception:
            pass
        T_ = PROVEN.get("tiers") or {}
        tiers = {"star": sorted([dict(v, source=k) for k, v in T_.items() if v["tier"] == "STAR"], key=lambda v: -v["net"]),
                 "retired": sorted([dict(v, source=k) for k, v in T_.items() if v["tier"] == "RETIRED"], key=lambda v: v["net"])}
        b = breadth_now()
        FLC.update(t=time.time(), d={"on": BEST["on"], "rows": rows[:80], "hidden": st(sh), "shown": st(ok), "breadth": b, "nifty": MARKET.get("nifty_pct"),
                                     "dups": st(dup), "retired_today": st(ret), "by_module": sorted(bym.values(), key=lambda m: -m["n"]), "tiers": tiers,
                                     "live": bool(MARKET.get("nifty_live_t") and time.time() - MARKET["nifty_live_t"] < 30)})
    except Exception as e:
        FLC.update(t=time.time(), d={"err": str(e)[:150]})
    return FLC["d"]


def dhas_state():
    if time.time() - DHC["t"] > 5:
        try:
            from krt import dhasvanth as DH
            from krt.calls import STORE as _S
            DHC.update(t=time.time(), d=DH.report(_S.load(), now_ist()))
        except Exception as e:
            traceback.print_exc()
            DHC.update(t=time.time(), d={"err": str(e)[:200]})
    return DHC["d"]


def mood_state():
    from krt import mood as MD, footprint as FPM
    return {**{k: MD.STATE.get(k) for k in ("time", "idx", "sectors", "calls")}, "flow": FPM.FLOW["alerts"][:20]}


BRC = {"t": 0, "d": None}


def brain_run(t):
    from krt import brain as BR, bestpicks as BP, crash as CRH
    from krt.ai import STATE as _AST
    from krt.chartroom import STATE as CRS
    from krt.calls import STORE as _S, CALLS_LOCK, add_pick
    from krt.notify import both as _b
    srows = (sniper_state() or {}).get("rows") or []              # takes CALLS_LOCK — must be outside
    candles = {(x.get("call") or {}).get("symbol"): (x.get("analysis") or {}).get("candles") or [] for x in CRS.get("charts") or []}
    with CALLS_LOCK:
        D = _S.load()
        ct, lab, lv, lq, gd, pv = bp_inputs(D, t)
        new = BR.run(D, t, {"bp_rows": BP.STATE.get("rows") or [], "sniper_rows": srows, "charts_table": ct, "lab": lab, "guides": gd,
                            "mdir": (_AST.get("risk") or {}).get("dir"), "crash": CRH.report(), "candles": candles}, _b)
        if new:
            _S.dirty = True
        calls = dict(D["calls"])
    BRC["t"] = 0
    if new and os.environ.get("BRAIN_AUTO_PAPER", "1") == "1":         # Brain "takes" its own picks — on PAPER only
        day_ = str(t.date())
        held = {(x.get("symbol"), x.get("side")) for x in calls.values() if x.get("kind") == "PICK" and x.get("date") == day_}
        for p in new:
            c = calls.get(p["id"]) or {}
            from krt.calls import market_ok as _mok
            if (c.get("symbol"), c.get("side")) in held or c.get("shadow") or _mok(c):
                continue                                # v110/v113: one paper trade per stock+side per day · live market must agree
            held.add((c.get("symbol"), c.get("side")))
            try:
                add_pick({**{k: c.get(k) for k in ("symbol", "side", "strike", "expiry", "contract", "token", "exch", "lot")}, "sl": c.get("sl"),
                          "from_src": "🧠 Brain", "src_modules": ["🧠 Brain"]}, c.get("ltp"), t, 1)
            except Exception:
                pass
    return new


def brain_state():
    if time.time() - BRC["t"] > 8:
        try:
            from krt import brain as BR
            from krt.calls import STORE as _S
            BRC.update(t=time.time(), d=BR.report(_S.load(), str(now_ist().date())))
        except Exception as e:
            BRC.update(t=time.time(), d={"err": str(e)[:200]})
    return BRC["d"]


BPC = {"t": 0, "d": None}


def bp_state():
    if time.time() - BPC["t"] > 10:
        try:
            from krt import bestpicks as BP, fullscan as FSm
            from krt.calls import STORE as _S
            from krt.chartroom import STATE as CRS
            t = now_ist()
            D = _S.load()
            R = BP.report(D, str(t.date()))
            calls = list(D["calls"].values())
            panel = {}
            for ch in CRS.get("charts") or []:                  # 📈 chart panel: levels + strike history
                c = ch.get("call") or {}
                if c.get("symbol"):
                    panel[c["symbol"]] = {"levels": (FSm.C.get("levels") or {}).get(c["symbol"]),
                                          "hist": BP.strike_history(calls, c["symbol"], c.get("side") or "CE", c.get("strike"))}
            R["panel"] = panel
            try:                                              # 🧭 v113: AI coach line on every pick
                from krt import coach as CO, riser as RS_
                from krt.calls import market_ok, PROVEN
                from krt.ailab import oi_flow
                byid = {c["id"]: c for c in calls}
                oi_side = {r["symbol"]: r["side"] for r in oi_flow((STATE.get("full") or {}).get("oi_buildup"), FSm.C.get("live_q"))
                           if r.get("kind") in ("Long Built Up", "Short Built Up")}
                rise = {r["id"]: r for r in RS_.STATE.get("live") or []}
                for p_ in R.get("today") or []:
                    c_ = dict(byid.get(p_.get("id")) or p_)
                    p_["coach"] = CO.advise(c_, market_ok(c_), oi_side.get(c_.get("symbol")), rise.get(c_.get("id")), c_.get("source") in PROVEN["set"])
            except Exception:
                traceback.print_exc()
            BPC.update(t=time.time(), d=R)
        except Exception as e:
            traceback.print_exc()
            BPC.update(t=time.time(), d={"err": str(e)[:200]})
    return BPC["d"]


SNC = {"t": 0, "d": None}


def sniper_state():
    if time.time() - SNC["t"] > 12:
        try:
            from krt import sqs as SQ, crash as CRH, footprint as FPM
            from krt.ailab import STATE as LAB
            from krt.ai import STATE as _AST
            from krt.chartroom import STATE as CRS
            from krt.calls import STORE as _S, CALLS_LOCK
            t = now_ist()
            day = str(t.date())
            mdir = (_AST.get("risk") or {}).get("dir")
            brain = (lab_report() or {}).get("brain") or {}
            charts = {(x.get("call") or {}).get("symbol"): x for x in CRS.get("charts") or []}
            guide = {}
            for g in (FPM.report() or {}).get("guide") or []:
                guide.setdefault(g["symbol"], g)
            enter = {e["symbol"]: e for e in (LAB.get("enter") or {}).get("rows") or []}
            rows = []
            with CALLS_LOCK:
                D = _S.load()
                for c in D["calls"].values():
                    if c.get("date") != day or c.get("status") not in SQ.OPEN or c.get("shadow") or c.get("kind") == "PICK":
                        continue
                    q = SQ.score(c, charts.get(c["symbol"]), guide.get(c["symbol"]), enter.get(c["symbol"]), brain, mdir)
                    if not c.get("sqs"):
                        c["sqs"] = {"score": q["score"], "tier": q["tier"], "time": t.strftime("%H:%M")}
                        _S.dirty = True
                    rows.append({**{k: c.get(k) for k in ("id", "symbol", "strike", "side", "entry", "sl", "targets", "ltp", "lot", "time", "source", "source_label", "pnl_lot",
                                                           "status", "token", "exch", "expiry", "contract", "sl_widened", "grade")}, **q})
                cal = SQ.calibrate(list(D["calls"].values()))
            rows.sort(key=lambda r: -r["score"])
            integ = SQ.integrity(t, TICK.get("t"), STATE.get("last_run"), CRS.get("time"), _S, ANGEL, FPM.STATE.get("feed_t"), market_open(t))
            SNC.update(t=time.time(), d={"rows": rows[:30], "top": rows[0] if rows else None, "integrity": integ, "crash": CRH.report(), "calib": cal,
                                          "regime": brain, "mdir": mdir, "journal": (journal() or {}).get("all"), "weights": SQ.W})
        except Exception as e:
            traceback.print_exc()
            SNC.update(t=time.time(), d={"err": str(e)[:200]})
    return SNC["d"]


CANC = {}


OPCC = {}


# ───────────────────────── 🟡 v168 YELLOW = the ONLY "take" light ─────────────────────────
# Evidence (krt-data, 8 Oct – 1 Dec, 1,949 closed module calls): ALL calls −₹1.03 L (49 % win) · stock-option calls −₹3.06 L (41 %)
# · MCX +₹86.7k (59 %) · index +₹18.4k (53 %). User's paper picks (791): Rising −₹17.7k · Mannan box −₹15.5k · Brain −₹15k ·
# Big move −₹10.9k · today 46 trades −₹35k, and the v166 agent "TAKE" was WORSE than SKIP (23 TAKE → 5 wins, −₹23.4k).
# Walk-forward test of this rule on the same data (record known only from earlier days): 29 calls in 28 days · 68 % win ·
# +₹18.1k (first half −₹2.5k, second half +₹20.7k) — about ONE call a day. Small sample: a guide, not a promise.
YL_CFG = {"n": 15, "win": 35, "pf": 1.3, "cost": 60, "cap": 3, "fresh_min": 5, "run_pct": 5, "t0": "09:15", "t1": "14:30", "days": 30,
          "lib_n": 12, "lib_win": 60, "lib_exp": 0.3}
YL = {"day": None, "list": [], "rec": None, "rec_t": 0, "seen": set()}
_YIDX = ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY")


def _yseg(c):
    return "MCX" if c.get("exch") == "MCX" or c.get("kind") in ("MCX", "MANNAN-CMD") else "IDX" if c.get("symbol") in _YIDX else "STK"


def yellow_records(calls):
    """per (strategy, market): closed module calls in the last 30 trading days (shown + hidden — the full record)."""
    if YL["rec"] is not None and time.time() - YL["rec_t"] < 300:
        return YL["rec"]
    rows = [c for c in calls if not str(c.get("source") or "").startswith("My pick") and c.get("pnl_lot") is not None
            and c.get("status") not in ("VOID", "OPEN", "T1 HIT", "T2 HIT", "TRAIL SL") and c.get("date")]
    days = sorted({c["date"] for c in rows})
    lo = days[-YL_CFG["days"]] if len(days) >= YL_CFG["days"] else (days[0] if days else "")
    today = str(now_ist().date())
    R = {}
    for c in sorted(rows, key=lambda c: (c["date"], c.get("time") or "")):
        if lo <= c["date"] < today:
            R.setdefault((c.get("source"), _yseg(c)), []).append(float(c["pnl_lot"]))
    out = {}
    for k, v in R.items():                          # v194: qualify on MONEY (net after costs · PF · EV · last 10), not on win % alone
        w = sum(1 for x in v if x > 0) * 100 / len(v)
        vn = [x - YL_CFG["cost"] for x in v]
        gp, gl = sum(x for x in vn if x > 0), -sum(x for x in vn if x < 0)
        pf = round(gp / gl, 2) if gl else (9.99 if gp else 0)
        ok = (len(v) >= YL_CFG["n"] and w >= YL_CFG["win"] and sum(vn) > 0 and pf >= YL_CFG["pf"] and sum(vn[-10:]) > 0)
        out[k] = {"src": k[0], "seg": k[1], "n": len(v), "win": round(w), "net": round(sum(vn)), "last10": round(sum(vn[-10:])), "pf": pf,
                  "ev": round(sum(vn) / len(vn)), "ok": ok}
    try:                                            # v194: Trident strategies (§3.14 / §3.1 …) were never counted
        dd = __import__("krt.calls", fromlist=["STORE"]).STORE.load()
        TRR = {}
        for x in sorted(dd.get("trident") or [], key=lambda x: (str(x.get("date")), str(x.get("time")))):
            if lo <= str(x.get("date")) < today and x.get("pnl") is not None and x.get("status") not in ("OPEN", "T1 HIT", "RUNNING"):
                TRR.setdefault(f"🔱 Trident {x.get('engine')} · {x.get('lead')}", []).append(float(x["pnl"]))
        for k, v in TRR.items():
            w = sum(1 for x in v if x > 0) * 100 / len(v)
            vn = [x - YL_CFG["cost"] for x in v]
            gp, gl = sum(x for x in vn if x > 0), -sum(x for x in vn if x < 0)
            pf = round(gp / gl, 2) if gl else (9.99 if gp else 0)
            ok = len(v) >= 10 and w >= YL_CFG["win"] and sum(vn) > 0 and pf >= YL_CFG["pf"] and sum(vn[-10:]) > 0
            out[(k, "TRI")] = {"src": k, "seg": "TRI", "n": len(v), "win": round(w), "net": round(sum(vn)), "last10": round(sum(vn[-10:])), "pf": pf,
                               "ev": round(sum(vn) / len(vn)), "ok": ok}
    except Exception:
        traceback.print_exc()
    YL.update(rec=out, rec_t=time.time())
    return out


def yellow_state():
    """🟡 one light for the whole terminal: a module call is YELLOW only if (1) its strategy-in-this-market has a proven record
    (≥ 15 calls · ≥ 55 % win · net > 0 · last 10 net > 0), (2) it is fresh (≤ 5 min, premium ≤ +5 % over entry), (3) it is not against
    today's direction, (4) risk ≤ ₹2,500 and a sane plan, (5) NSE 9:15–2:30 (MCX any time), (6) max 3 a day, one per symbol."""
    try:
        from krt.calls import STORE as _S, plan_sane as _ps
        d = _S.load()
    except Exception:
        return {"list": [], "proven": []}
    t = now_ist()
    day, hm = str(t.date()), t.strftime("%H:%M")
    calls = list((d.get("calls") or {}).values())
    if YL["day"] != day:
        YL.update(day=day, list=[x for x in (d.get("yellow") or []) if x.get("date") == day], seen=set())
    rec = yellow_records(calls)
    md = master_dir()
    have = {x["id"] for x in YL["list"]}
    for c in sorted([c for c in calls if c.get("date") == day and not c.get("shadow") and c.get("status") == "OPEN"
                     and not str(c.get("source") or "").startswith("My pick")], key=lambda c: c.get("time") or ""):
        if len(YL["list"]) >= YL_CFG["cap"] or c["id"] in have or c["id"] in YL["seen"]:
            continue
        seg = _yseg(c)
        r = rec.get((c.get("source"), seg))
        if not r or not r["ok"]:
            continue
        try:
            age = (t - pd.Timestamp(c.get("signal_time") or f"{day} {c.get('time')}")).total_seconds() / 60
        except Exception:
            age = 99
        run = ((float(c.get("ltp") or c["entry"]) / float(c["entry"]) - 1) * 100) if c.get("entry") else 0
        YL["seen"].add(c["id"])                        # judged once, when it first appears
        if age > YL_CFG["fresh_min"] or run > YL_CFG["run_pct"]:
            continue
        if seg != "MCX" and not (YL_CFG["t0"] <= (c.get("time") or "")[:5] <= YL_CFG["t1"]):
            continue
        if seg != "MCX" and md.get("side") and c.get("side") != md["side"]:
            continue
        try:
            from krt import chief as _CHq
            if not _CHq.risk_gate(c, t)["ok"]:                # v173 🛡 V3 Risk Manager veto (worst entry + costs ≤ ₹2,500, R:R ≥ 1.5, MCX too)
                continue
        except Exception:
            continue
        if _ps(c):
            continue
        if any(x["symbol"] == c["symbol"] for x in YL["list"]):
            continue
        YL["list"].append({"id": c["id"], "date": day, "time": hm, "call_time": c.get("time"), "symbol": c["symbol"], "strike": c.get("strike"),
                           "side": c["side"], "entry": c["entry"], "sl": c["sl"], "targets": c.get("targets"), "expiry": c.get("expiry"),
                           "token": c.get("token"), "exch": c.get("exch"), "lot": c.get("lot"), "contract": c.get("contract"),
                           "source": c.get("source"), "seg": seg, "rec": r})
        have.add(c["id"])
        try:
            from krt.notify import both as _nb
            _nb(f"🟡 YELLOW · TAKE · 🕒 {hm}\nBUY {c['symbol']} {c.get('strike')} {c['side']} · Entry ₹{c['entry']} · SL ₹{c['sl']} · T1 ₹{(c.get('targets') or [None])[0]}\n"
                f"{c.get('source')} ({seg}): {r['n']} calls · {r['win']}% win · ₹{r['net']:,} in 30 days", f"yl|{c['id']}", True)
        except Exception:
            pass
        try:
            from krt.calls import CALLS_LOCK as _CL
            with _CL:
                d["yellow"] = [x for x in (d.get("yellow") or []) if x.get("date", "") >= str((t - pd.Timedelta(days=30)).date()) and x.get("date") != day] + YL["list"]
                _S.dirty = True
        except Exception:
            pass
    try:                                            # v194: 🔱 Trident calls whose strategy qualifies → YELLOW
        from krt import trident as _TRm
        for x in _TRm.STATE.get("log") or []:
            if len(YL["list"]) >= YL_CFG["cap"] or str(x.get("date")) != day or x.get("status") not in ("OPEN",) or f"tri|{x.get('id')}" in have:
                continue
            k = f"🔱 Trident {x.get('engine')} · {x.get('lead')}"
            r = rec.get((k, "TRI"))
            if not r or not r["ok"]:
                continue
            try:
                age = (t - pd.Timestamp(f"{day} {x.get('time')}")).total_seconds() / 60
            except Exception:
                age = 99
            run = ((float(x.get("ltp") or x["entry"]) / float(x["entry"]) - 1) * 100) if x.get("entry") else 0
            if age > 15 or run > 10 or any(y["symbol"] == x.get("market") for y in YL["list"]):
                continue
            YL["list"].append({"id": f"tri|{x.get('id')}", "date": day, "time": hm, "call_time": x.get("time"), "symbol": x.get("market"),
                               "strike": x.get("strike"), "side": x.get("side"), "entry": x.get("ltp") or x.get("entry"), "sl": x.get("sl"),
                               "targets": x.get("targets"), "expiry": x.get("expiry"), "token": x.get("token"), "exch": x.get("exch"), "lot": x.get("lot"),
                               "contract": x.get("contract"), "source": k, "seg": {"INDEX": "IDX", "COMMODITY": "MCX"}.get(x.get("engine"), "STK"),
                               "rec": {"n": r["n"], "win": r["win"], "net": r["net"], "pf": r["pf"]}, "kind": "tri"})
            have.add(f"tri|{x.get('id')}")
    except Exception:
        traceback.print_exc()
    # v171: 2 Dec — in the last 30 days NO module has ≥ 55 % wins (best 41 %), so module calls gave 0 yellow for 2 days.
    # Two more sources whose OWN tracked record is shown: 📚 library rules (live forward test) and 🏆 Top-10 (method backtest passed).
    try:
        from krt import lib200 as _L
        for c in LIB.get("calls") or []:
            if len(YL["list"]) >= YL_CFG["cap"] or c.get("status") != "OPEN" or f"lib|{c['key']}" in have:
                continue
            lv = ((_L.STATE.get("status") or {}).get(c["k"]) or {}).get("live") or {}
            if not (lv.get("trades", 0) >= YL_CFG["lib_n"] and (lv.get("win_pct") or 0) >= YL_CFG["lib_win"] and (lv.get("exp_r") or 0) >= YL_CFG["lib_exp"]):
                continue
            try:
                age = (t - pd.Timestamp(f"{day} {c['time']}")).total_seconds() / 60
            except Exception:
                age = 99
            pl = c.get("plan") or {}
            if age > YL_CFG["fresh_min"] or any(x["symbol"] == c["sym"] for x in YL["list"]):
                continue
            if c.get("market") != "COMMODITY" and md.get("side") and c["side"] != md["side"]:
                continue
            YL["list"].append({"id": f"lib|{c['key']}", "date": day, "time": hm, "call_time": c["time"], "symbol": c["sym"], "strike": c.get("strike"),
                               "side": c["side"], "entry": pl.get("entry"), "sl": pl.get("sl"), "targets": pl.get("targets"), "expiry": c.get("expiry"),
                               "token": c.get("token"), "exch": c.get("exch"), "lot": c.get("lot"), "contract": c.get("contract"),
                               "source": f"📚 #{c['num']} {c['name']}", "seg": {"COMMODITY": "MCX", "INDEX": "IDX"}.get(c.get("market"), "STK"),
                               "rec": {"n": lv["trades"], "win": round(lv["win_pct"]), "net": None, "net_r": round(lv["exp_r"] * lv["trades"], 1)}, "kind": "lib"})
            have.add(f"lib|{c['key']}")
    except Exception:
        traceback.print_exc()
    try:
        from krt import worldtop as _W
        for c in T10.get("log") or []:
            if len(YL["list"]) >= YL_CFG["cap"] or c.get("status") != "OPEN" or f"t10|{c['key']}" in have:
                continue
            ok_ = [k for k in c.get("methods") or [] if ((c.get("bt") or {}).get(k) or {}).get("label") in ("on", "recent")
                   and (((c.get("bt") or {}).get(k) or {}).get("n") or 0) >= 20]
            if not ok_ or c.get("time", "00:00") < (t - pd.Timedelta(minutes=YL_CFG["fresh_min"])).strftime("%H:%M"):
                continue
            if any(x["symbol"] == c["symbol"] for x in YL["list"]):
                continue
            b_ = c["bt"][ok_[0]]
            pl = c.get("plan") or {}
            YL["list"].append({"id": f"t10|{c['key']}", "date": day, "time": hm, "call_time": c["time"], "symbol": c["symbol"], "strike": c.get("strike"),
                               "side": c["side"], "entry": pl.get("entry"), "sl": pl.get("sl"), "targets": pl.get("targets"), "expiry": c.get("expiry"),
                               "token": c.get("token"), "exch": c.get("exch"), "lot": c.get("lot"), "contract": c.get("contract"),
                               "source": f"🏆 Top-10 · {c['names'][0]}", "seg": {"COMMODITY": "MCX", "INDEX": "IDX"}.get(c.get("market"), "STK"),
                               "rec": {"n": b_.get("n"), "win": round(b_.get("win") or 0), "net": None}, "kind": "t10"})
            have.add(f"t10|{c['key']}")
    except Exception:
        traceback.print_exc()
    cm = {c["id"]: c for c in calls if c.get("date") == day}
    for c in LIB.get("calls") or []:
        cm[f"lib|{c['key']}"] = {"status": c.get("status"), "ltp": c.get("opt_ltp"), "pnl_lot": c.get("opt_pnl")}
    for c in T10.get("log") or []:
        cm[f"t10|{c['key']}"] = {"status": c.get("status"), "ltp": None, "pnl_lot": None, "result": c.get("result")}
    lst = []
    for x in YL["list"]:
        c = cm.get(x["id"]) or {}
        lst.append(dict(x, status=c.get("status"), ltp=c.get("ltp"), pnl_lot=c.get("pnl_lot")))
    # keep today's results in the store (history below the yellow bar)
    try:
        from krt.calls import CALLS_LOCK as _CL
        if lst:
          with _CL:
            d["yellow"] = [x for x in (d.get("yellow") or []) if x.get("date", "") >= str((t - pd.Timedelta(days=30)).date()) and x.get("date") != day] + \
                          [{k: v for k, v in x.items()} for x in lst]
            _S.dirty = True
    except Exception:
        pass
    hist = [x for x in (d.get("yellow") or []) if x.get("date") != day][-40:]
    proven = sorted([v for v in rec.values() if v["ok"]], key=lambda v: -v["net"])
    done = [x for x in hist + lst if x.get("pnl_lot") is not None and x.get("status") not in ("OPEN", "T1 HIT", "T2 HIT", "TRAIL SL", None)]
    return {"list": lst, "proven": proven[:10], "cap": YL_CFG["cap"], "dir": md, "time": hm, "history": list(reversed(hist))[:30],
            "record": {"n": len(done), "wins": sum(1 for x in done if (x.get("pnl_lot") or 0) > 0), "net": round(sum(x.get("pnl_lot") or 0 for x in done))},
            "best_rec": sorted([v for v in rec.values() if v["n"] >= 10], key=lambda v: -v["net"])[:4],
            "rule": "proven strategy (30 days: ≥ 15 calls · net profit AFTER costs · profit factor ≥ 1.3 · last 10 profitable · win ≥ 40 %; 🔱 Trident strategies included) — OR a 📚 library rule with ≥ 12 live trades · ≥ 60 % win · ≥ +0.3R — OR a 🏆 Top-10 call whose method passed its backtest (≥ 20 trades) · fresh ≤ 5 min · with today's direction · risk ≤ ₹2,500 · max 3 a day"}


_YLC = {"t": 0, "v": None}


def _yl_cached():
    if time.time() - _YLC["t"] > 8:
        try:
            _YLC.update(t=time.time(), v=yellow_state())
        except Exception:
            traceback.print_exc()
    return _YLC["v"]


# ───────────────────── 🧭 V3 CHIEF TRADER (decision layer — no new signals, no orders) ─────────────────────
CHF = {"t": 0, "d": None, "reg": {}, "reg_t": 0, "reg_v": None, "tab": (0, None, None), "aud": (0, None), "alt": {}}


def chief_regime():
    """Market Brain regime (60 s, hysteresis inside krt.chief)."""
    from krt import chief as CH, crash as _CR
    from krt.calls import breadth_now
    if CHF["reg_v"] and time.time() - CHF["reg_t"] < 60:
        return CHF["reg_v"]
    try:
        t0 = now_ist().tz_localize(None)
        d5 = _tri_d5("NIFTY", t0)
        st = _CR.STATE if (_CR.STATE.get("level") or "NONE") != "NONE" else {}
        CHF["reg_v"] = CH.regime(d5, CHF["reg"], breadth_now(), {"level": st.get("level"), "side": st.get("side")})
    except Exception:
        traceback.print_exc()
        CHF["reg_v"] = {"code": "UNKNOWN", "txt": "❔ not enough data", "facts": {}, "play": ""}
    CHF["reg_t"] = time.time()
    return CHF["reg_v"]


def _chief_alt(c):
    """Options Expert: the call's strike breaks the ₹2,500 gate → would a further-OTM strike on the SAME underlying stop fit?
    Shown as a suggestion only (not tracked, not actionable) — the stop is never tightened to make risk fit."""
    k = c["id"]
    hit = CHF["alt"].get(k)
    if hit and time.time() - hit[0] < 300:
        return hit[1]
    if threading.current_thread().name != "chief-alt":   # v177: quotes can wait on the API lock for minutes → do it in the background
        if not CHF.get("alt_busy"):
            CHF["alt_busy"] = True
            CHF["alt"][k] = (time.time() - 240, hit[1] if hit else None)

            def _bg(c_=dict(c)):
                try:
                    _chief_alt(c_)
                finally:
                    CHF["alt_busy"] = False
            threading.Thread(target=_bg, name="chief-alt", daemon=True).start()
        return hit[1] if hit else None
    out = None
    try:
        ul, inv = c.get("ul_price"), c.get("ul_sl")
        if ul and inv and market_open(now_ist()) or (c.get("exch") == "MCX" and ul and inv):
            r = fit_option(c["symbol"], c["side"], float(ul), float(inv), mcx=c.get("exch") == "MCX")
            if r:
                st, q, plan, bad, otm = r
                if not bad and plan:
                    out = {"strike": st.get("strike"), "entry": plan.get("entry"), "sl": plan.get("sl"), "risk": plan.get("risk_lot"), "otm": otm,
                           "targets": plan.get("targets"), "token": st.get("token"), "exch": st.get("exch"), "lot": st.get("lot"),
                           "expiry": st.get("expiry"), "contract": st.get("contract")}
    except Exception:
        out = None
    CHF["alt"][k] = (time.time(), out)
    if len(CHF["alt"]) > 300:
        CHF["alt"].clear()
    return out


def _trident_as_calls(d):
    """Trident log entries in the shape the Chief / audits read (source = '🔱 Trident <engine> · <lead>', pnl_lot = tracked P/L)."""
    out = []
    try:
        from krt import trident as _TRm
        live = {x.get("id"): x for x in (_TRm.STATE.get("log") or [])}
    except Exception:
        live = {}
    for x in d.get("trident") or []:
        x = live.get(x.get("id"), x)
        if x.get("trend_pass") is False:
            continue
        st = x.get("status")
        out.append({"id": x.get("id"), "date": str(x.get("date")), "time": x.get("time"), "symbol": x.get("market"), "side": x.get("side"),
                    "strike": x.get("strike"), "expiry": x.get("expiry"), "token": x.get("token"), "exch": x.get("exch"), "contract": x.get("contract"),
                    "lot": x.get("lot"), "entry": x.get("entry"), "sl": x.get("sl"), "sl0": x.get("sl0"), "targets": x.get("targets"), "ltp": x.get("ltp"),
                    "status": st, "pnl_lot": x.get("pnl") if st not in ("OPEN", "T1 HIT") else None,
                    "source": f"🔱 Trident {x.get('engine')} · {x.get('lead')}", "mcx": x.get("engine") == "COMMODITY", "score": x.get("score")})
    return out


def chief_state(force=False):
    """🧭 Chief Trader: every open call today → Risk Manager gate · 100-pt score · qualified strategy · fresh entry · daily protection
    → at most 3 ACTIONABLE calls a day (1 open at a time). Everything else is shown with the exact reason it is not a trade."""
    from krt import chief as CH
    from krt.calls import STORE as _S, CALLS_LOCK as _CL, MARKET
    if not force and CHF["d"] and time.time() - CHF["t"] < 8:
        return CHF["d"]
    t = now_ist()
    day = str(t.date())
    d = _S.load()
    calls = list((d.get("calls") or {}).values())
    calls = calls + _trident_as_calls(d)               # v194: 🔱 Trident (§3.14 / §3.1 …) calls + their record reach the Chief too
    by_id = {c["id"]: c for c in calls if c.get("id")}
    if not CHF["tab"][1] or time.time() - CHF["tab"][0] > 120 or CHF["tab"][2] != day:
        CHF["tab"] = (time.time(), CH.strategy_table(calls, day), day)
    table = CHF["tab"][1]
    acts = [a for a in (d.get("chief") or []) if a.get("date") == day]
    mo = market_open(t)
    age = (time.time() - MARKET["nifty_live_t"]) if (mo and MARKET.get("nifty_live_t")) else (None if not mo else 999)
    reg = chief_regime()
    md = master_dir()
    ctx = {"md": md, "regime": reg, "table": table, "data_age": age, "fail_closed": not angel_configured()}
    today = [c for c in calls if c.get("date") == day]
    cands, new, prot = CH.decide(today, acts, ctx, t, by_id)
    for x in cands[:8]:
        if not x["ok"] and x["reasons"] and all(r.startswith(("planned risk", "R:R")) for r in x["reasons"]):
            x["alt"] = _chief_alt(by_id.get(x["id"]) or x)
    # v179: everything passed except the 1-lot size / R:R of the ORIGINAL strike → take the further-OTM strike on the same chart stop
    if not new and prot["ok"] and not ctx["fail_closed"]:
        from krt import spider as _SPc
        for x in cands[:8]:
            a_ = x.get("alt")
            if x["taken"] or not a_ or not a_.get("token") or not x["reasons"] or not all(r.startswith(("planned risk", "R:R")) for r in x["reasons"]):
                continue
            if any(a.get("symbol") == x["symbol"] for a in acts):
                continue
            g2, T2, rp2 = _SPc.sug_plan(a_["entry"], a_["sl"], a_["lot"], a_.get("targets"), a_.get("exch"), None, a_.get("expiry"), t)
            if g2 and g2["ok"]:
                new = dict(x, strike=a_["strike"], entry=a_["entry"], sl=a_["sl"], targets=T2, lot=a_["lot"], token=a_["token"], exch=a_["exch"],
                           expiry=a_["expiry"], contract=a_.get("contract"), gate=g2, alt_strike=True)
                break
    if new:
        a = {k: new.get(k) for k in ("id", "symbol", "strike", "side", "seg", "sid", "source", "entry", "sl", "targets", "lot", "token", "exch",
                                      "expiry", "contract", "agree")}
        a.update(date=day, time=t.strftime("%H:%M"), call_time=new.get("time"), risk=new["gate"]["risk"], rr2=new["gate"]["rr2"],
                 score=new["score"]["score"], regime=reg.get("code"))
        if new.get("alt_strike"):
            a.update(alt=True, status="OPEN", ltp=a["entry"], pnl=0, hi=a["entry"], sl0=a["sl"])
        try:
            with _CL:
                d.setdefault("chief", []).append(a)
                d["chief"] = [x for x in d["chief"] if x.get("date", "") >= str((t - pd.Timedelta(days=60)).date())]
                _S.dirty = True
            acts.append(a)
            from krt.notify import both as _nb
            _nb(f"🧭 V3 ACTIONABLE · 🕒 {a['time']}\nBUY {a['symbol']} {a['strike']} {a['side']} · Entry ₹{a['entry']} · SL ₹{a['sl']} · T1 ₹{(a['targets'] or [None])[0]}\n"
                f"score {a['score']}/100 · worst-entry risk ₹{a['risk']:,} incl. costs · R:R T2 1:{a['rr2']} · {a['source']}", f"chief|{a['id']}", True)
        except Exception:
            traceback.print_exc()
        prot = CH.protection(acts, by_id)
    altA = [a for a in acts if a.get("alt")]
    if altA and time.time() - CHF.get("qt", 0) > 25:
        CHF["qt"] = time.time()
        if _track_prem(altA, t.strftime("%H:%M")):
            try:
                with _CL:
                    _S.dirty = True
            except Exception:
                pass
    rows = []
    for a in acts:
        c = by_id.get(a["id"]) or {}
        if a.get("alt"):                                   # own strike → own premium tracking
            c = {"status": a.get("status"), "ltp": a.get("ltp"), "pnl_lot": a.get("pnl")}
        rows.append(dict(a, status=c.get("status") or "OPEN", ltp=c.get("ltp"), pnl_lot=c.get("pnl_lot"),
                         entry_state=entry_state(a.get("entry"), a.get("sl"), c.get("ltp"), (a.get("targets") or [None])[0], c.get("status") or "OPEN",
                                                 a.get("call_time"), t)))
    why = None
    rs = {}
    for x in cands:
        for r in x["reasons"]:
            key = re.sub(r"\s+", " ", re.sub(r"[₹\d,.:+%()×-]+", " ", r)).strip()[:48]
            rs[key] = rs.get(key, 0) + 1
    if not rows or all(r["status"] not in CH.OPEN_ST for r in rows):
        why = ("; ".join(prot["reasons"]) if not prot["ok"] else
               "data / Angel not connected — fail closed" if ctx["fail_closed"] else
               "market closed" if not mo and not any(c.get("exch") == "MCX" for c in today) else
               f"no call passed every check — {len(cands)} looked at" if cands else "no open call from any strategy right now")
    hist = [x for x in (d.get("chief") or []) if x.get("date") != day][-40:]
    for x in hist:
        if x.get("alt"):
            x["pnl_lot"] = x.get("pnl")
            continue
        c = by_id.get(x["id"]) or {}
        x["status"], x["pnl_lot"] = c.get("status"), c.get("pnl_lot")
    out = {"time": t.strftime("%H:%M:%S"), "regime": reg, "md": md, "data_age": None if age is None else round(age), "prot": prot,
           "cfg": {k: CH.CFG[k] for k in ("max_risk", "entry_tol", "min_rr", "day_trades", "open_max", "day_loss", "sl_streak", "score_yellow")},
           "actionable": rows, "cands": cands[:25], "no_trade": why, "reject_top": sorted(rs.items(), key=lambda kv: -kv[1])[:6], "history": list(reversed(hist))[:30],
           "qualified": sorted([k for k, v in table.items() if v["qualified"]]),
           "rule": "Actionable = Risk Manager pass (worst-entry risk incl. costs ≤ ₹2,500 · R:R ≥ 1.5 to T2 · valid plan — a further-OTM strike on the same chart stop when the original lot is too big) · score ≥ 75 (qualified) · strategy "
                   "qualified after costs (30 d: ≥ 15 closed · PF ≥ 1.2 · positive) · fresh ≤ 15 min, premium ≤ +2 % · max 3 a day, 1 open, ₹5,000 day loss, 2 SL stop"}
    CHF.update(t=time.time(), d=out)
    return out


def _chief_tick():
    try:
        c = chief_state()
        best = c["actionable"][-1] if c["actionable"] else None
        top = c["cands"][0] if c["cands"] else None
        return {"regime": {k: c["regime"].get(k) for k in ("code", "txt", "side", "play")}, "prot": c["prot"], "no_trade": c["no_trade"],
                "act": [{k: a.get(k) for k in ("id", "symbol", "strike", "side", "entry", "sl", "targets", "time", "score", "risk", "status")}
                        for a in c["actionable"]], "best": best and best.get("id"), "top": top and {k: top.get(k) for k in ("symbol", "strike", "side", "reasons")},
                "data_age": c["data_age"]}
    except Exception:
        return None


# ───────────────────── 🕸 KRT SPIDER WEB AI (master layer + Tamil assistant for மனன்) ─────────────────────
SPD = {"t": 0, "d": None, "prev": {}, "busy": False}


def _spider_events(t):
    from krt import spider as SP
    out = []
    for ist, name, secs, src in SP.EVENTS:
        try:
            et = pd.Timestamp(ist).tz_localize(t.tz) if t.tzinfo else pd.Timestamp(ist)
        except Exception:
            continue
        h = (et - t).total_seconds() / 3600
        if -3 <= h <= 24 * 21:
            out.append({"ist": ist, "name": name, "sectors": secs, "src": src, "hours": round(h, 1),
                        "in_txt": "இன்னும் 1 மணி நேரத்துல" if 0 <= h <= 1.5 else "இன்னைக்கு" if 0 <= h <= 12 else "நாளைக்கு" if 0 <= h <= 36 else f"{int(h // 24)} நாளில்",
                        "bucket": "1h" if 0 <= h <= 1.5 else "12h" if 0 <= h <= 12 else "36h" if 0 <= h <= 36 else None})
    return out


BS = {"t": 0, "d": None, "prev": {}, "seen": set(), "day": None}
BSA = {"t": 0, "d": None, "prev": {}, "seen": set(), "day": None}   # v201 ⚡ RISING NOW flow — every module + every rising card (v197 behaviour)
BS_CFG = {"risk": 2500, "rr": 1.5, "run": 5.0, "top": 6, "only_wl": True, "rising_jackpot_only": False}
BS_CFG_ALL = {"risk": 2500, "rr": 1.5, "run": 5.0, "top": 60, "only_wl": False, "rising_jackpot_only": False}   # v198: only winning-list calls + 🚀 Rising JACKPOT cards


def best_context(r):
    """v188 🧠 for one Best Setup: sector · market side · history (next historical zone + its record) · crowd mindset (buyers / sellers /
    confused, from price vs VWAP, place in the day range and volume) → 🎰 JACKPOT SETUP when everything points the same way."""
    from krt import fullscan as _FS, histintel as _HI
    try:
        from krt.money import SECTOR as _SEC
    except Exception:
        _SEC = {}
    sym, up = r["symbol"], r["side"] == "CE"
    ctx, good = {}, 0
    md = master_dir()
    ctx["market"] = f"{md['dir']} ({md.get('why')})"
    m_ok = md.get("side") in (None, r["side"]) if md.get("side") else None
    ctx["market_ok"] = m_ok
    good += 1 if m_ok else 0
    secs = {x["sector"]: x.get("pct") or 0 for x in (((STATE.get("full") or {}).get("money") or {}).get("sectors") or []) if x.get("sector")}
    sec, live_sector = _spot_sector(sym)
    if sec and live_sector is not None:
        secs[sec] = live_sector
        rk = sorted(secs, key=lambda k: -secs[k])
        pos = rk.index(sec) + 1
        s_ok = (secs[sec] > 0.2) if up else (secs[sec] < -0.2)
        ctx["sector"] = {"name": sec, "pct": round(secs[sec], 2), "rank": pos, "of": len(rk), "ok": s_ok,
                         "text": f"{sec} {secs[sec]:+.2f}% (#{pos}/{len(rk)}) — {'ஒத்துப்போகுது ✓' if s_ok else 'ஒத்துப்போகல ✗'}"}
        good += 1 if s_ok else 0
    ts, book = _FS.C.get("rising_spot") or (_FS.C.get("live_q_t"), _FS.C.get("live_q"))
    q = ((book or {}).get(sym) or {}) if FF.recent(ts, FF.clock(), 95) else {}
    if q.get("ltp") and q.get("high") and q.get("low") and q["high"] > q["low"]:
        posr = (q["ltp"] - q["low"]) / (q["high"] - q["low"])
        vw, vr = q.get("vwap"), q.get("vol_ratio") or 0
        above = vw and q["ltp"] > vw
        if posr >= 0.7 and above:
            mood, mtxt = "BUY", "🟢 Buyers control — day high அருகில், VWAP மேல (greed)"
        elif posr <= 0.3 and vw and not above:
            mood, mtxt = "SELL", "🔴 Sellers control — day low அருகில், VWAP கீழ (fear)"
        else:
            mood, mtxt = "CONFUSED", "🟡 Confused — நடு range, buyers / sellers சண்டை"
        mtxt += f" · volume {vr:.1f}× · day {q.get('pct') or 0:+.2f}%"
        c_ok = mood == ("BUY" if up else "SELL")
        ctx["crowd"] = {"mood": mood, "text": mtxt, "ok": c_ok}
        good += 1 if c_ok else 0
    d_ = HD["daily"].get(sym)
    if d_ is not None and len(d_) > 120:
        d_ = d_[d_.index.date < now_ist().date()]
        px = q.get("ltp") or float(d_["close"].iloc[-1])
        a_ = float(_HI._atr(d_).iloc[-1])
        Z = [_HI.zone_stats(d_, z, a_, px) for z in _HI.zones(d_, a_)]
        nx = sorted([z for z in Z if z["touch"] >= 2 and ((z["lo"] > px) if up else (z["hi"] < px))], key=lambda z: abs(z["mid"] - px))
        bk = sorted([z for z in Z if z["touch"] >= 2 and ((z["hi"] < px) if up else (z["lo"] > px))], key=lambda z: abs(z["mid"] - px))
        h = {}
        if nx:
            z = nx[0]
            room = round(abs(z["mid"] / px - 1) * 100, 2)
            h["next"] = (f"அடுத்த historical {'resistance' if up else 'support'} ₹{z['lo']:,.2f}–{z['hi']:,.2f} ({room}% தூரம்) — "
                         f"{z['touch']} முறை தொட்டு {z['reject'] if up else z['bounce']} முறை திருப்பி அனுப்பியது")
            h["room"] = room
        if bk:
            z = bk[0]
            h["back"] = (f"பின்னாடி {'support' if up else 'resistance'} ₹{z['lo']:,.2f}–{z['hi']:,.2f}: {z['touch']} முறை தொட்டு "
                         f"{z['bounce'] if up else z['reject']} முறை hold ஆனது")
        e20 = float(d_["close"].ewm(span=20, adjust=False).mean().iloc[-1])
        h["trend"] = ("daily trend மேல் (EMA-20 மேல)" if px > e20 else "daily trend கீழ் (EMA-20 கீழ)")
        h_ok = (h.get("room") is None or h["room"] >= 1.0) and ((px > e20) == up)
        h["ok"] = h_ok
        ctx["history"] = h
        good += 1 if h_ok else 0
    ctx["good"] = good
    ctx["jackpot"] = bool(good >= 4 and r.get("q10", 0) >= 8.0)
    ctx["tag"] = ("🎰 JACKPOT SETUP — market · sector · history · crowd எல்லாம் ஒரே பக்கம்" if ctx["jackpot"] else
                  f"{good}/4 ஒத்துப்போகுது" + (" — கவனமா" if good <= 2 else ""))
    return ctx


def spider_best(d, allc, tri, elite, day, hm, mo, state=None, cfg=None, kind="best"):
    """v184 🕸 SPIDER BEST SETUPS — every live signal in the terminal (store calls from every module · 🚀 Rising / Climbing fast ·
    🚀 Big moves TAKE NOW · 🎰 pattern jackpots & triggered intraday patterns · 🥈 high-win) is RE-CHECKED independently:
    fresh 5-min chart (≥ 5 of 7) · premium not over-extended (≤ +5 % from detection) · plan re-based at the CURRENT premium on the same
    technical stop → 1-lot risk ≤ ₹2,500 · R:R ≥ 1.5 · profit per lot at T1/T2/T3 · capital · duplicates merged → ranked by a confidence
    score (chart 45 · R:R 20 · profit fits ₹2–6k 15 · source record 10 · freshness 10). State vs the last look: NEW · STRENGTHENING ·
    WEAKENING · INVALID. Rules + live data only — a score is quality, not a win %."""
    from krt import spider as SP
    from krt import adaptive as AD
    ST_ = BS if state is None else state             # v201: a second, separate run (⚡ fast flow) keeps its own state
    CF_ = BS_CFG if cfg is None else cfg
    if ST_["day"] != day:
        ST_.update(day=day, prev={}, seen=set())
    C = []

    try:                                              # v193: strategies the decay monitor marks DISABLED don't reach Best Setups
        from krt.ai import STATE as _AIS
        _dis = {r["module"] for r in ((_AIS.get("opt") or {}).get("decay") or []) if r["status"] == "DISABLED"}
    except Exception:
        _dis = set()

    def add(src, sym, side, strike, expiry, token, exch, lot, ltp, entry, sl, T, tm, extra=None, contract=None):
        if not (sym and side in ("CE", "PE") and token and lot):
            return
        if CF_.get("only_wl",True) and any(str(src).endswith(m) or m in str(src) for m in _dis if len(m)>6):
            ST_.setdefault("why_dis", {})[f"{sym} {side}"] = f"{src} — Strategy Health: DISABLED (நஷ்டம் தொடருது)"
            return
        C.append({"src": src, "symbol": sym, "side": side, "strike": strike, "expiry": expiry, "token": str(token), "exch": exch, "lot": lot, "contract": contract,
                  "ltp": ltp, "entry": entry, "sl": sl, "targets": [v for v in (T or []) if v], "time": tm, **(extra or {})})
    for c in allc:
        if c.get("date") == day and c.get("status") == "OPEN" and c.get("kind") != "PICK":
            rule = SP.wl_rule(c)
            if c.get("shadow") or (c.get("desk") or {}).get("verdict") == "SKIP" or (rule and (elite.get(rule["label"]) or {}).get("off")):
                continue
            if CF_.get("only_wl", True):            # v198: only மனன்'s winning-list calls (strategy + its profitable slice), desk SKIP = skip
                r_ = SP.wl_rule(c)
                if not r_ or (c.get("desk") or {}).get("verdict") == "SKIP" or (SP._rec(elite, "rule", r_["label"]) or {}).get("review"):
                    continue
            add(c.get("source_label") or c.get("source") or "call", c.get("symbol"), c.get("side"), c.get("strike"), c.get("expiry"), c.get("token"),
                c.get("exch"), c.get("lot"), c.get("ltp"), c.get("entry"), c.get("sl"), c.get("targets"), c.get("time"), {"rec_key": ("calls", c.get("source_label") or c.get("source")), **AD.tag(c)}, c.get("contract"))
    try:
        from krt import riser as RS_
        for r in RS_.report(day, FF.clock())["live"]:
            if r.get("preview") or (CF_.get("only_wl") and not r.get("jackpot")):
                continue
            if not r.get("watch"):
                original = (d.get("calls") or {}).get(r["id"]) or {}
                rule = SP.wl_rule(original)
                if (rule and (elite.get(rule["label"]) or {}).get("off")) or original.get("status") != "OPEN":
                    continue
            if CF_.get("rising_jackpot_only") and not r.get("jackpot"):     # v200: மனன் — the continuous Rising flow is back (every card, not only jackpot)
                continue
            add(f"🚀 Rising / climbing fast ({r.get('source') or ''})", r.get("symbol"), r.get("side"), r.get("strike"), r.get("expiry"), r.get("token"),
                r.get("exch"), r.get("lot"), r.get("ltp"), r.get("entry"), r.get("sl"), r.get("targets") or [], str(r.get("time") or "")[:5], {"chg3m": r.get("chg3m"), **(AD.tag(original) if not r.get("watch") else {})}, r.get("contract"))
    except Exception:
        pass
    for c in tri or []:                                # v198: Trident winning rules (§3.14 / §3.1 INDEX) feed Best Setups too
        if c.get("date") == day and c.get("status") == "OPEN" and SP.wl_rule(c, "trident"):
            r_ = SP.wl_rule(c, "trident")
            if (elite.get(r_["label"]) or {}).get("off") or (c.get("desk") or {}).get("verdict") == "SKIP":
                continue
            add(r_["label"], c.get("market"), c.get("side"), c.get("strike"), c.get("expiry"), c.get("token"), c.get("exch"), c.get("lot"), c.get("ltp"),
                c.get("entry"), c.get("sl"), c.get("targets"), c.get("time"), {"rec_key": ("rule", r_["label"]), **AD.tag(c)}, c.get("contract"))
    for k, v in ((APC.get("d") or {}).items() if not CF_.get("only_wl", True) else []):
        if v.get("state") == "TAKE NOW" and v.get("plan"):
            pl = v["plan"]
            add("🚀 Big moves", v["symbol"], v["side"], v.get("strike"), v.get("expiry"), v.get("token"), v.get("exch"), v.get("lot"), v.get("ltp"),
                pl.get("entry"), pl.get("sl"), pl.get("targets"), str(v.get("ts") or "")[-5:], None, v.get("contract"))
    for x in (PJ.get("list") or []) if not CF_.get("only_wl", True) else []:
        if x.get("date") == day and x.get("status") in ("OPEN", "T1 HIT"):
            add(f"🎰 Pattern jackpot · {x.get('pattern')} {x.get('tf')}", x["symbol"], x["side"], x.get("strike"), x.get("expiry"), x.get("token"),
                x.get("exch"), x.get("lot"), x.get("ltp"), x.get("entry"), x.get("sl0") or x.get("sl"), x.get("targets"), x.get("time"), None, x.get("contract"))
    for r in (PJ.get("scan") or []) if not CF_.get("only_wl", True) else []:
        o = r.get("opt")
        if r.get("status") == "BREAKOUT" and o and o.get("token"):
            add(f"📐 {r['name']} {r['tf']}", r["sym"], r["side"], o.get("strike"), o.get("expiry"), o.get("token"), o.get("exch"), o.get("lot"),
                o.get("ltp"), o.get("entry"), o.get("sl"), o.get("targets"), str(r.get("bar") or "")[-5:], None, o.get("contract"))
    out, bad = [], []
    for c in C:
        try:
            ltp = FF.price(_observed(c.get("exch"), c.get("token")))
            e0, sl, lot = (FF.price(c.get(k)) for k in ("entry", "sl", "lot"))
        except Exception:
            continue
        if not (ltp and e0 and sl and lot):
            continue
        nse_closed = (c.get("exch") != "MCX") and not mo
        if nse_closed:
            continue
        run = (ltp / e0 - 1) * 100 if e0 else 0
        R = ltp - sl
        T = [FF.price(x) for x in c["targets"][:3]]
        if len(T) < 2 or not all(b > a for a,b in zip([ltp]+T, T)):
            continue
        import math
        risk = math.ceil((ltp * 1.02 - sl) * lot - 1e-8) if R > 0 else None
        rr2 = round((T[1] - ltp * 1.02) / (ltp * 1.02 - sl), 2) if R > 0 and len(T) > 1 and ltp * 1.02 > sl else None
        ck = spider_chart(c["symbol"], c["side"])
        rec = SP._rec(elite, *c["rec_key"]) if c.get("rec_key") else None
        prof = [round((t - ltp) * lot) for t in T[:3]]
        why = []
        if (rec or {}).get("review") or any(m in str(c["src"]) for m in _dis if len(m)>6):
            why.append("Negative record · paper review")
        if R <= 0:
            why.append("premium already below the stop")
        if run > CF_["run"]:
            why.append(f"over-extended +{run:.1f}% from detection")
        if risk is not None and risk > CF_["risk"]:
            why.append(f"1-lot risk ₹{risk:,} > ₹2,500")
        if rr2 is not None and rr2 < CF_["rr"]:
            why.append(f"R:R {rr2} < 1.5")
        if prof and prof[0] < 1000:
            why.append(f"T1 லாபம் ₹{prof[0]:,} < ₹1,000")
        if ck["verdict"] != "CONFIRMED":
            why.append(f"chart {ck.get('ok')}/7 not confirmed")
        sc = (ck.get("ok", 0) / 7) * 45 + min(2.5, rr2 or 0) / 2.5 * 20
        p2 = prof[1] if len(prof) > 1 else 0
        sc += 15 if 2000 <= p2 <= 6000 else 8 if p2 >= 1000 else 0
        sc += (min(100, rec.get("win") or 50) / 100 * 10) if rec and rec.get("n") else 5
        sc += max(0, 10 - max(0, run) * 2)
        sc = round(min(99, sc))
        key = f"{c.get('exch') or 'NFO'}|{c['token']}|{c['side']}"
        row = {"key": key, "src": c["src"], "symbol": c["symbol"], "side": c["side"], "strike": c["strike"], "expiry": str(c.get("expiry") or "")[:10],
               "token": c["token"], "exch": c["exch"], "lot": int(lot), "ltp": round(ltp, 2), "zone": [round(ltp * 0.99, 2), round(ltp * 1.02, 2)],
               "sl": round(sl, 2), "targets": [round(t, 2) for t in T[:3]], "profit": prof, "max_loss": risk, "capital": round(ltp * lot), "rr2": rr2,
               "score": sc, "q10": round(sc / 10, 1), "chart": ck.get("text"), "checks": ck.get("checks") or [], "time": c.get("time"), "run": round(run, 1),
               "hold": "intraday — 11:25 PM-க்குள் exit" if c.get("exch") == "MCX" else "intraday — 3:20 PM-க்குள் exit (30–90 min typical)",
               "rec": (rec or {}).get("why"), "ok": not why, "why": why, "contract": c.get("contract")}
        row.update(pref=c.get("pref",0), adjustment=c.get("adjustment"))
        pv = ST_["prev"].get(key)
        row["state"] = ("INVALID" if why else "NEW" if not pv else "STRENGTHENING" if sc >= pv + 5 else "WEAKENING" if sc <= pv - 5 else "STEADY")
        (out if not why else bad).append(row)
    best = {}
    for r in sorted(out, key=lambda r: -r["score"]):
        best.setdefault(r["key"], r)
    out = sorted(best.values(), key=lambda r: (-r["pref"], -r["score"]))[:CF_["top"]]
    for r in out:
        try:
            r["ctx"] = best_context(r)
        except Exception:
            traceback.print_exc()
    out.sort(key=lambda r: (not (r.get("ctx") or {}).get("jackpot"), -r["pref"], -r["score"]))
    seenb = {r["key"] for r in out}
    wb = {}
    for r in sorted(bad, key=lambda r: -r["score"]):
        if r["key"] not in seenb:
            wb.setdefault(r["key"], r)
    ST_["prev"] = {r["key"]: r["score"] for r in out + list(wb.values())}
    for r in out:
        if kind == "flow":
            continue   # speak after grading so RISKY never gets a BUY bell
        if r["key"] not in ST_["seen"]:
            ST_["seen"].add(r["key"])
            if (r.get("exch") or "") != "MCX" and hm >= GUARD["cutoff"]:
                continue                                  # v194: no new NSE intraday alert after 14:45
            if kind != "best" and r["key"] in BS["seen"]:
                continue                                  # already announced by Best Setups — no double bell
            SPD.setdefault("ext", []).append(SP._msg("best", f"🕸 {SP.OWNER}, {'SPIDER BEST SETUP' if kind == 'best' else '⚡ RISING NOW'}: BUY {r['symbol']} {r['strike']} {r['side']} ({r['expiry']} expiry) @ ₹{r['ltp']} · "
                                                             f"SL ₹{r['sl']} · T1 ₹{r['targets'][0]} · profit 1 lot ₹{r['profit'][0]:,}–₹{r['profit'][-1]:,} · max loss ₹{r['max_loss']:,} · "
                                                             f"quality {r['q10']}/10 · {r['src']}. Paper / 1 lot — முடிவு உங்களுடையது.", "critical", f"{kind}|{day}|{r['key']}"))
    return {"best": out, "watch": list(wb.values())[:CF_["top"]], "n": len(C), "time": hm,
            "rule": "every signal in the terminal re-checked: 5-min chart ≥ 5 of 7 · premium ≤ +5 % from detection · plan at the CURRENT premium on the "
                    "same stop · 1-lot risk ≤ ₹2,500 · R:R ≥ 1.5 · duplicates merged · ranked by confidence (chart · R:R · profit ₹2–6k · record · freshness)"}


TEN = {"day": None, "list": [], "seen": {}, "t": 0, "time": None, "scanned": 0, "regimes": {}, "notes": [], "busy": False,
       "near": {}, "ran": {}, "frames": 0, "err": None, "runs": 0}
TEN_GUARD = {"max_day": 3, "max_open": 1, "day_loss": 5000, "sl_streak": 2, "cool_min": 30, "risk": 2500, "pause_n": 3, "pause_win": 0.35}


def _ten_guard(lst, hm):
    """KRT master risk management (spec) on the TAKE calls only — every setup is still paper-recorded so each strategy gets a record."""
    tk = [x for x in lst if x.get("take")]
    if len(tk) >= TEN_GUARD["max_day"]:
        return f"இன்னைக்கு {TEN_GUARD['max_day']} trades ஆச்சு"
    if sum(1 for x in tk if x.get("status") in ("OPEN", "T1 HIT", "T2 HIT")) >= TEN_GUARD["max_open"]:
        return "ஏற்கனவே 1 trade open"
    net = sum(float(x.get("pnl") or 0) for x in tk if x.get("status") not in ("OPEN", "T1 HIT", "T2 HIT"))
    if net <= -TEN_GUARD["day_loss"]:
        return f"daily loss limit ₹{TEN_GUARD['day_loss']:,} அடிச்சாச்சு"
    cl = [x for x in tk if x.get("status") not in ("OPEN", "T1 HIT", "T2 HIT")]
    if len(cl) >= TEN_GUARD["sl_streak"] and all(str(x.get("status")).startswith("SL") for x in cl[-TEN_GUARD["sl_streak"]:]):
        return "தொடர்ந்து 2 SL — இன்னைக்கு stop"
    sls = [x.get("closed") for x in tk if str(x.get("status")).startswith("SL") and x.get("closed")]
    if sls:
        t0 = pd.Timestamp("2000-01-01 " + max(sls))
        if pd.Timestamp("2000-01-01 " + hm) - t0 < pd.Timedelta(minutes=TEN_GUARD["cool_min"]):
            return f"SL-க்கு அப்புறம் {TEN_GUARD['cool_min']} நிமிஷம் cooldown"
    return None


def ten_tick(force=False):
    """v203 🔱 TRIDENT V2 · 10 strategies — runs on the 5-min frames the World-Top scan already fetched (no extra Angel calls).
    A new closed candle per symbol → regime → active strategies → master score ≥ 85 → option strike (ATM / ITM, 1-lot risk ≤ ₹2,500,
    spread ≤ 3 %, no index expiry-day) → paper call. Tracking: T1 → SL entry · T2 → SL T1 · T3 exit · NSE 15:20 exit."""
    from krt import ten as TN, trident as TR
    from krt.calls import STORE as _S, CALLS_LOCK as _CL
    from krt.money import SECTOR as _SEC
    if TEN["busy"] or (not force and time.time() - TEN["t"] < 50):
        return
    TEN.update(busy=True, t=time.time())
    try:
        t = now_ist()
        day, hm = str(t.date()), t.strftime("%H:%M")
        d = _S.load()
        if TEN["day"] != day:
            TEN.update(day=day, list=[x for x in (d.get("ten") or []) if x.get("date") == day], seen={}, near={}, ran={})
        full = STATE.get("full") or {}
        fresh_scan = str(full.get("session") or "")[:10] == day
        I = {x.get("index"): x for x in full.get("index") or []} if fresh_scan else {}
        secp = {x["sector"]: x.get("pct") for x in ((full.get("money") or {}).get("sectors") or []) if x.get("sector")}
        t0 = pd.Timestamp(t).tz_localize(None) if getattr(t, "tzinfo", None) else pd.Timestamp(t)
        frames = {k: v[1] for k, v in list(WT["frames"].items()) if time.time() - v[0] < 600 and v[1] is not None and len(v[1]) >= 60}
        TEN["frames"] = len(frames)
        nf = frames.get("NIFTY")
        bench = float((nf["close"].iloc[-1] / nf["close"].iloc[-7] - 1) * 100) if nf is not None and len(nf) > 7 else None
        ch, notes, n = False, [], 0
        for sym, df in frames.items():
            mcx = sym in TN.MCX
            if not mcx and not (TN.CFG["nse_from"] <= hm <= TN.CFG["nse_last"]):
                continue
            if mcx and not ("09:15" <= hm <= TN.CFG["mcx_last"]):
                continue
            if (t0 - df.index[-1]).total_seconds() > 15 * 60:
                continue                                   # stale → block
            last = str(df.index[-1])
            if TEN["seen"].get(sym) == last and not force:
                continue
            TEN["seen"][sym] = last
            n += 1
            try:
                reg = TR.regime_of(df)[0]
            except Exception:
                reg = "UNKNOWN"
            TEN["regimes"][sym] = reg
            daily = None
            if sym not in WT_IDX and not mcx:
                try:
                    daily = _wt_daily(sym)
                except Exception:
                    daily = None
            try:
                setups, nt = TN.scan(sym, df, reg, ix=I.get(sym), daily=daily, bench_r30=bench, sector_pct=secp.get(_SEC.get(sym)))
            except Exception as e:                        # one bad frame never stops the other symbols
                notes.append(f"{sym}: {type(e).__name__} {str(e)[:60]}")
                TEN["err"] = f"{hm} {sym}: {type(e).__name__} {str(e)[:80]}"
                continue
            notes += nt
            for sid_ in TN.SCAN_INFO.get("ran") or []:
                TEN["ran"][sid_] = TEN["ran"].get(sid_, 0) + 1
            for nr in TN.SCAN_INFO.get("near") or []:
                TEN["near"][(sym, nr["sid"], nr["side"])] = dict(nr, symbol=sym, time=hm, price=round(float(df["close"].iloc[-1]), 2), regime=reg)
            for p in setups:
                if p["score"] < TN.CFG["min_score"]:
                    continue
                key = (sym, p["sid"], p["side"])
                if any((x["symbol"], x["sid"], x["side"]) == key for x in TEN["list"]):
                    continue
                try:
                    plan = pat_option_plan(sym, p["side"], p["entry"], p["stop"], p["targets"][-1], near=True)
                except Exception as e:
                    notes.append(f"{sym} {p['sid']}: option plan {str(e)[:50]}")
                    continue
                sel = (plan or {}).get("sel") or {}
                if not plan or not plan.get("ok") or not sel.get("ltp"):
                    notes.append(f"{sym} {p['sid']}: option quote இல்லை")
                    continue
                try:
                    exp_d = str(pd.Timestamp(str(plan.get("expiry"))).date())
                except Exception:
                    exp_d = None
                warn_ = []                                   # v262: no skip — risk / spread / expiry become ⚠ warnings (paper call still comes)
                if sym in WT_IDX and exp_d == day:
                    warn_.append("expiry day")
                lt, dl, lot = float(sel["ltp"]), float(sel.get("delta") or 0.5), int(sel.get("lot") or 1)
                psl = round(max(lt - dl * p["R"], lt * 0.5), 2)
                pT = [round(lt + dl * abs(tg - p["entry"]), 2) for tg in p["targets"]]
                risk = round((lt * 1.02 - psl) * lot)
                spr = sel.get("spread")
                if risk > TEN_GUARD["risk"]:
                    warn_.append(f"1-lot risk ₹{risk:,} > ₹2,500")
                if spr is not None and spr > 3:
                    warn_.append(f"spread {spr}%")
                liq = 5 if spr is None or spr <= 1 else 3
                p["score"] += liq
                for r_ in p["score_rows"]:
                    if r_[0] == "Option liquidity":
                        r_[1], r_[3] = liq, f"spread {spr}%" if spr is not None else "spread —"
                gw = _ten_guard(TEN["list"], hm) if p["score"] >= TN.CFG["strong"] else "score < 90 (watchlist)"
                rec_ = [x for x in (d.get("ten") or []) + TEN["list"] if x.get("sid") == p["sid"] and x.get("pnl") is not None
                        and x.get("status") not in ("OPEN", "T1 HIT", "T2 HIT")]
                rec_ = list({x["id"]: x for x in rec_}.values())
                if len(rec_) >= TEN_GUARD["pause_n"] and sum(float(x["pnl"]) for x in rec_) < 0 and \
                        sum(1 for x in rec_ if x["pnl"] > 0) / len(rec_) < TEN_GUARD["pause_win"]:
                    gw = f"📉 {p['sid']} record நஷ்டம் ({len(rec_)} calls) — paper மட்டும்"
                if warn_:
                    gw = "⚠ " + " · ".join(warn_) + " — paper மட்டும்" + (f" · {gw}" if gw else "")
                TEN["list"].append({"id": f"T10|{day}|{sym}|{p['sid']}|{p['side']}", "date": day, "time": hm, "sid": p["sid"], "name": p["name"],
                                    "symbol": sym, "side": p["side"], "strike": sel.get("strike"), "expiry": plan.get("expiry"), "contract": sel.get("contract"),
                                    "token": sel.get("token"), "exch": sel.get("exch") or ("MCX" if mcx else "NFO"), "lot": lot,
                                    "entry": lt, "ltp": lt, "sl": psl, "sl0": psl, "targets": pT, "risk": risk, "spread": spr,
                                    "ul_entry": p["entry"], "ul_stop": p["stop"], "ul_targets": p["targets"], "rr": p["rr"],
                                    "score": p["score"], "band": TN.band(p["score"]), "checks": p["checks"], "score_rows": p["score_rows"],
                                    "why": p["why"], "regime": reg, "market": p["market"], "status": "OPEN", "take": gw is None, "guard": gw,
                                    "seg": "MCX" if mcx else "OPT"})
                ch = True
        try:
            ch = _track_prem(TEN["list"], hm, trail=True) or ch
        except Exception:
            traceback.print_exc()
        if ch:
            with _CL:
                d["ten"] = [x for x in (d.get("ten") or []) if x.get("date") != day and x.get("date", "") >= str((t - pd.Timedelta(days=60)).date())] + TEN["list"]
                _S.dirty = True
        TEN.update(time=real_hms(), scanned=n or TEN["scanned"], notes=(notes or TEN["notes"])[-15:], runs=TEN["runs"] + 1)
        if len(TEN["near"]) > 80:
            for k in sorted(TEN["near"], key=lambda k: TEN["near"][k]["time"])[:30]:
                TEN["near"].pop(k, None)
    except Exception as e:
        TEN["err"] = f"{now_ist().strftime('%H:%M')} {type(e).__name__}: {str(e)[:100]}"
        traceback.print_exc()
    finally:
        TEN["busy"] = False


def ten_view():
    from krt import ten as TN
    from krt.calls import STORE as _S
    t_ = now_ist()
    if time.time() - TEN["t"] > 120 and not TEN["busy"] and t_.weekday() < 5 and "09:30" <= t_.strftime("%H:%M") <= "22:45":
        threading.Thread(target=ten_tick, daemon=True, name="ten").start()     # tab open → engine runs even if the World-Top loop is late
    d = _S.load()
    day = str(now_ist().date())
    hist = [x for x in (d.get("ten") or []) if x.get("date") != day] + (TEN["list"] if TEN["day"] == day else [x for x in (d.get("ten") or []) if x.get("date") == day])
    hist = sorted(hist, key=lambda x: (x.get("date", ""), x.get("time", "")), reverse=True)
    stats = {}
    for sid, nm in TN.NAMES.items():
        cl = [x for x in hist if x.get("sid") == sid and x.get("status") not in ("OPEN", "T1 HIT", "T2 HIT") and x.get("pnl") is not None]
        w = [x for x in cl if (x.get("pnl") or 0) > 0]
        stats[sid] = {"name": nm, "n": len(cl), "wins": len(w), "win": round(100 * len(w) / len(cl)) if cl else None,
                      "net": round(sum(float(x.get("pnl_net", x.get("pnl")) or 0) for x in cl)),
                      "open": sum(1 for x in hist if x.get("sid") == sid and x.get("status") in ("OPEN", "T1 HIT", "T2 HIT"))}
    tk = [x for x in hist if x.get("take") and x.get("status") not in ("OPEN", "T1 HIT", "T2 HIT") and x.get("pnl") is not None]
    return {"time": TEN["time"], "scanned": TEN["scanned"], "regimes": TEN["regimes"], "notes": TEN["notes"], "calls": hist[:200], "stats": stats,
            "take": {"n": len(tk), "wins": sum(1 for x in tk if (x.get("pnl") or 0) > 0), "net": round(sum(float(x.get("pnl_net", x.get("pnl")) or 0) for x in tk))},
            "near": sorted(TEN["near"].values(), key=lambda x: x["time"], reverse=True)[:25], "ran": TEN["ran"], "frames": TEN["frames"],
            "err": TEN["err"], "runs": TEN["runs"],
            "s09": TN.S09_BLOCK, "regime_map": {k: list(v) for k, v in TN.REGIME.items() if v}, "guard": TEN_GUARD, "cfg": TN.CFG}


# ═══════════════ v263 📘 KRT 65 — the user's 65-setup guide, NIFTY + BANKNIFTY (paper only) ═══════════════
K65 = {"day": None, "list": [], "seen": {}, "t": 0, "time": None, "notes": [], "busy": False, "err": None, "runs": 0, "fut": {}, "scanned": {}}


def _k65_frame(sym, t0):
    """spot 5-min CLOSED bars, ~30 sessions (behaviour memory + today) — enough for NR7 / ATR(14) / CPR median."""
    df = _tri_d5(sym, t0)
    if df is None or not len(df):
        return None
    df = df[df.index >= df.index.max().normalize() - pd.Timedelta(days=45)]
    return df[df.index + pd.Timedelta(minutes=5) <= t0]


def _k65_fut(sym, t0):
    """index futures 5-min WITH volume from the FOOTDEX candle cache (Angel getCandleData, saved to disk). None when old / missing."""
    try:
        from krt import footdex_pro as FPm
        rows = FPm._disk_load(sym, "5")
    except Exception:
        rows = []
    if not rows:
        return None
    df = pd.DataFrame(rows, columns=["t", "open", "high", "low", "close", "volume"][:len(rows[0])])
    df.index = pd.to_datetime(df["t"].astype(int), unit="s")            # times are IST-shifted epoch seconds
    df = df.drop(columns=["t"]).astype(float)
    df = df[df.index + pd.Timedelta(minutes=5) <= t0]
    if not len(df) or (t0 - df.index[-1]).total_seconds() > 15 * 60 or "volume" not in df:
        return None
    return df


def k65_tick(force=False):
    """every new closed 5-min bar of NIFTY / BANKNIFTY → all guide setups → ATM option (pat_option_plan near=True) → paper call.
    Premium SL / target from the chart SL / target × delta. Day rules of the guide decide TAKE; every signal is still recorded as paper."""
    from krt import k65 as KS
    from krt.calls import STORE as _S, CALLS_LOCK as _CL
    if K65["busy"] or (not force and time.time() - K65["t"] < 40):
        return
    K65.update(busy=True, t=time.time())
    try:
        t = now_ist()
        day, hm = str(t.date()), t.strftime("%H:%M")
        d = _S.load()
        if K65["day"] != day:
            K65.update(day=day, list=[x for x in (d.get("k65") or []) if x.get("date") == day], seen={}, scanned={})
        t0 = pd.Timestamp(t).tz_localize(None) if getattr(t, "tzinfo", None) else pd.Timestamp(t)
        ch, notes = False, []
        if t.weekday() < 5 and "09:20" <= hm <= "15:15":
            for sym in KS.SYMBOLS:
                df = _k65_frame(sym, t0)
                if df is None or not len(df) or df.index[-1].date() != t0.date():
                    notes.append(f"{sym}: இன்றைய 5-min candles இல்லை")
                    continue
                if (t0 - df.index[-1]).total_seconds() > 12 * 60:
                    notes.append(f"{sym}: கடைசி candle பழசு — data delay")
                    continue
                last = str(df.index[-1])
                if K65["seen"].get(sym) == last and not force:
                    continue
                K65["seen"][sym] = last
                fut = _k65_fut(sym, t0)
                K65["fut"][sym] = bool(fut is not None)
                sigs, nt = KS.scan(df, fut)
                K65["scanned"][sym] = {"bar": df.index[-1].strftime("%H:%M"), "signals": len(sigs), "fut": fut is not None}
                notes += [f"{sym}: {x}" for x in nt]
                for g in sigs:
                    key = (sym, g["sid"], g["side"])
                    if any((x["symbol"], x["sid"], x["side"]) == key for x in K65["list"]):
                        continue                             # one call per setup + side per day
                    try:
                        plan = pat_option_plan(sym, g["side"], g["entry"], g["stop"], g["target"], near=True)
                    except Exception as e:
                        notes.append(f"{sym} #{g['sid']}: option plan {str(e)[:50]}")
                        continue
                    sel = (plan or {}).get("sel") or {}
                    if not plan or not plan.get("ok") or not sel.get("ltp"):
                        notes.append(f"{sym} #{g['sid']}: option quote இல்லை — chart signal மட்டும் பதிவு")
                        K65["list"].append({"id": f"K65|{day}|{sym}|{g['sid']}|{g['side']}", "date": day, "time": hm, "symbol": sym, **g,
                                            "status": "NO QUOTE", "take": False, "guard": "option quote இல்லை (guide: chart signal மட்டும்)"})
                        ch = True
                        continue
                    lt, dl, lot = float(sel["ltp"]), float(sel.get("delta") or 0.5), int(sel.get("lot") or 1)
                    psl = round(max(lt - dl * g["R"], lt * 0.4), 2)
                    ptg = round(lt + dl * abs(g["target"] - g["entry"]), 2)
                    risk = round((lt - psl) * lot + 60)
                    tk, why = KS.take_label(K65["list"], hm)
                    warn = []
                    if risk > TEN_GUARD["risk"]:
                        warn.append(f"1-lot risk ₹{risk:,} > ₹2,500")
                    if sel.get("spread") is not None and sel["spread"] > 3:
                        warn.append(f"spread {sel['spread']}%")
                    from krt.calls import PAPER_BUDGET as _PB
                    if lt * lot > _PB:
                        warn.append(f"1 lot செலவு ₹{lt * lot:,.0f} > ₹{_PB:,}")
                    if warn and tk:
                        tk, why = False, " · ".join(warn)
                    K65["list"].append({"id": f"K65|{day}|{sym}|{g['sid']}|{g['side']}", "date": day, "time": hm, "symbol": sym, **g,
                                        "strike": sel.get("strike"), "expiry": plan.get("expiry"), "contract": sel.get("contract"), "token": sel.get("token"),
                                        "exch": sel.get("exch") or "NFO", "lot": lot, "opt_entry": lt, "ltp": lt, "opt_sl": psl, "opt_target": ptg,
                                        "risk": risk, "spread": sel.get("spread"), "status": "OPEN", "take": tk, "guard": why or (" · ".join(warn) or None)})
                    ch = True
        try:
            ch = k65_track(K65["list"], hm) or ch
        except Exception:
            traceback.print_exc()
        if ch:
            with _CL:
                d["k65"] = [x for x in (d.get("k65") or []) if x.get("date") != day and x.get("date", "") >= str((t - pd.Timedelta(days=90)).date())] + K65["list"]
                _S.dirty = True
        K65.update(time=real_hms(), notes=(notes or K65["notes"])[-12:], runs=K65["runs"] + 1)
    except Exception as e:
        K65["err"] = f"{now_ist().strftime('%H:%M')} {type(e).__name__}: {str(e)[:100]}"
        traceback.print_exc()
    finally:
        K65["busy"] = False


def k65_track(items, hm):
    """guide exits: premium SL · target · 15:15 — whichever first. Stop does not wait for a candle close. No reverse."""
    opn = [x for x in items if x.get("status") == "OPEN" and x.get("token")]
    if not opn:
        return False
    try:
        q = {str(x["token"]): {"ltp": _observed(x.get("exch"), x["token"])} for x in opn}
        miss = [(x.get("exch"), str(x["token"])) for x in opn if not q[str(x["token"])]["ltp"]]
        if miss:
            older = opt_quotes(miss, ttl=8)
            q.update({tk: val for tk, val in older.items() if time.time() - (OQC.get(tk) or (0,))[0] <= 15})
    except Exception:
        q = {}
    ch = False
    for x in opn:
        lt = (q.get(str(x["token"])) or {}).get("ltp")
        if not lt:
            continue
        x["ltp"] = lt
        x["pnl"] = round((lt - float(x["opt_entry"])) * float(x.get("lot") or 1))
        st = None
        if lt <= float(x["opt_sl"]):
            st, ex = "SL HIT", max(lt, round(float(x["opt_sl"]) * 0.98, 2))
        elif lt >= float(x["opt_target"]):
            st, ex = "TARGET ✓", lt
        elif hm >= KS_EXIT():
            st, ex = "EXIT 15:15", lt
        if st:
            x.update(status=st, exit=ex, closed=hm, pnl=round((ex - float(x["opt_entry"])) * float(x.get("lot") or 1)))
            x["pnl_net"] = x["pnl"] - 60
            ch = True
    return ch


def KS_EXIT():
    from krt import k65 as KS
    return KS.RULES["exit"]


def k65_calls(days=None):
    """KRT 65 paper calls in the main call-book shape (for Strategy health / ⭐ box / optimizer)."""
    from krt.calls import STORE as _S
    d = _S.load()
    rows = [x for x in (d.get("k65") or []) if x.get("date") != K65["day"]] + (K65["list"] if K65["day"] else [])
    out = []
    for x in rows:
        if x.get("status") == "NO QUOTE" or not x.get("opt_entry"):
            continue
        st = "OPEN" if x.get("status") == "OPEN" else x.get("status")
        out.append({"id": x["id"], "kind": "K65", "source": f"📘 KRT65 #{x['sid']} {x['name']}", "date": x["date"], "time": x["time"],
                    "symbol": x["symbol"], "strike": x.get("strike"), "side": x["side"], "entry": x["opt_entry"], "sl": x["opt_sl"],
                    "sl0": x["opt_sl"], "targets": [x["opt_target"]], "status": st, "pnl_lot": x.get("pnl") or 0, "lot": x.get("lot"),
                    "exch": x.get("exch"), "ltp": x.get("ltp")})
    return out


def k65_view():
    from krt import k65 as KS
    t_ = now_ist()
    if time.time() - K65["t"] > 90 and not K65["busy"] and t_.weekday() < 5 and "09:20" <= t_.strftime("%H:%M") <= "15:20":
        threading.Thread(target=k65_tick, daemon=True, name="k65").start()
    from krt.calls import STORE as _S
    d = _S.load()
    hist = [x for x in (d.get("k65") or []) if x.get("date") != K65["day"]] + (K65["list"] if K65["day"] else [])
    hist = sorted(hist, key=lambda x: (x.get("date", ""), x.get("time", "")), reverse=True)
    stats = {}
    for x in hist:
        if x.get("status") in ("OPEN", "NO QUOTE") or x.get("pnl") is None:
            continue
        S = stats.setdefault(x["sid"], {"sid": x["sid"], "name": x["name"], "n": 0, "wins": 0, "net": 0})
        S["n"] += 1
        S["wins"] += (x.get("pnl") or 0) > 0
        S["net"] += round(x.get("pnl_net", x.get("pnl")) or 0)
    tk = [x for x in hist if x.get("take") and x.get("pnl") is not None and x.get("status") not in ("OPEN", "NO QUOTE")]
    return {"time": K65["time"], "runs": K65["runs"], "notes": K65["notes"], "err": K65["err"], "scanned": K65["scanned"], "fut": K65["fut"],
            "calls": hist[:120], "stats": sorted(stats.values(), key=lambda s: -s["net"]), "names": KS.NAMES, "rules": KS.RULES,
            "take": {"n": len(tk), "wins": sum(1 for x in tk if x["pnl"] > 0), "net": round(sum(x.get("pnl_net", x["pnl"]) for x in tk))}}


def ten_calls():
    """v265: Trident 10-strategy paper calls in the main call-book shape (History P/L boxes / ⭐ box / Strategy health)."""
    from krt.calls import STORE as _S
    d = _S.load()
    day = str(now_ist().date())
    rows = [x for x in (d.get("ten") or []) if x.get("date") != day] + (TEN["list"] if TEN.get("day") == day else
                                                                        [x for x in (d.get("ten") or []) if x.get("date") == day])
    out = []
    for x in rows:
        if not x.get("entry"):
            continue
        out.append({"id": f"TEN|{x.get('date')}|{x.get('time')}|{x.get('symbol')}|{x.get('sid')}", "kind": "TEN",
                    "source": f"🔱 Trident {x.get('sid')} {x.get('name') or ''}".strip(), "date": x.get("date"), "time": x.get("time"),
                    "symbol": x.get("symbol"), "strike": x.get("strike"), "side": x.get("side"), "entry": x.get("entry"), "sl": x.get("sl"),
                    "sl0": x.get("sl0") or x.get("sl"), "targets": (x.get("targets") or [])[:3], "status": x.get("status") or "OPEN",
                    "pnl_lot": x.get("pnl") or 0, "lot": x.get("lot"), "exch": x.get("exch"), "ltp": x.get("ltp")})
    return out


def triple_calls():
    """v266: 🎯 Triple Alpha / Trident engine calls (Strategy performance table — INDEX Support & resistance §3.14 82 % etc.) in call-book shape."""
    from krt.calls import STORE as _S
    out = []
    for x in (_S.load().get("trident") or []):
        if not x.get("entry") or not x.get("date"):
            continue
        out.append({"id": f"TRI|{x.get('date')}|{x.get('time')}|{x.get('market') or x.get('symbol')}|{x.get('side')}", "kind": "TRIPLE",
                    "source": f"🎯 {x.get('engine') or ''} · {x.get('lead') or '?'}".strip(), "date": x.get("date"), "time": x.get("time"),
                    "symbol": x.get("symbol") or x.get("market"), "strike": x.get("strike"), "side": x.get("side"), "entry": x.get("entry"),
                    "sl": x.get("sl"), "sl0": x.get("sl"), "targets": (x.get("targets") or [])[:3], "status": x.get("status") or "OPEN",
                    "pnl_lot": x.get("pnl") or 0, "lot": x.get("lot"), "exch": x.get("exch"), "ltp": x.get("ltp")})
    return out


try:
    from krt import ai as _AIx
    _AIx.EXTRA.append(k65_calls)
    _AIx.EXTRA.append(ten_calls)
    _AIx.EXTRA.append(triple_calls)
    _AIx.EXTRA.append(news_calls_rows)
    _AIx.EXTRA.append(mod_rows)
except Exception:
    pass


FR = {"day": None, "list": []}
FLOW_CFG = {"best_min": 7, "good_min": 5, "max_day": 20, "nse_last": "14:00"}


def _agent_doc():
    """the agent doctor's strategy verdicts (cached 10 min) — used to flag cards from strategies that are LOSING in the real record."""
    from krt import agent as AG
    from krt.calls import STORE as _S
    if time.time() - AGT["doc_t"] > 600 or AGT["doc"] is None:
        d = _S.load()
        AGT.update(doc=AG.doctor(list((d.get("calls") or {}).values()), d.get("trident") or [], today=now_ist().date()), doc_t=time.time())
    return AGT["doc"] or []


def flow_grade(F, d, day, hm):
    """v202 ⚡ RISING NOW grades — every card gets 8 checks from data the card already has:
    chart ≥ 6/7 · R:R(T2) ≥ 2 · premium ≤ +3 % from detection · not WEAKENING · market side agrees · sector agrees · crowd (buyers/sellers) agrees ·
    NSE before 14:00. Source strategy PAUSE / DECAYING in the real record → never BEST.
    🏆 BEST = ≥ 7/8 (or 🎰 jackpot with ≥ 6/8) · ✅ GOOD = ≥ 5/8 · ⚠ RISKY = the rest. BEST sorted first.
    Every first BEST / GOOD card of a symbol+side is paper-tracked (T1 → SL entry · T2 → SL T1 · T3 exit) so each grade gets its own live record."""
    if not F:
        return F
    rep = []
    try:
        rep = _agent_doc()
    except Exception:
        traceback.print_exc()
    def label(r):
        return str(r.get("name") or "").split(" · ", 1)[-1]
    bad_src = {label(r) for r in rep or [] if isinstance(r, dict) and r.get("decision") in ("PAUSE", "DECAYING") and FF.price(r.get("n")) >= 20}
    good_src = {label(r) for r in rep or [] if isinstance(r, dict) and r.get("decision") in ("PROMOTE", "PAPER")}
    for r in F.get("best") or []:
        ctx = r.get("ctx") or {}
        mcx = (r.get("exch") or "") == "MCX"
        ok_chart = next((c for c in [r.get("chart")] if c), "")
        ck_ok = sum(1 for c in r.get("checks") or [] if c[1])
        sec = ctx.get("sector")
        crowd = ctx.get("crowd")
        tests = [("chart ≥ 6/7", ck_ok >= 6), ("R:R ≥ 2", (r.get("rr2") or 0) >= 2), ("premium ≤ +3 %", (r.get("run") or 0) <= 3),
                 ("not weakening", r.get("state") != "WEAKENING"), ("market அதே பக்கம்", ctx.get("market_ok") is True),
                 ("sector அதே பக்கம்", True if (mcx or sec is None and r["symbol"] in WT_IDX) else bool(sec and sec.get("ok"))),
                 ("buyers/sellers அதே பக்கம்", bool(crowd and crowd.get("ok")) if crowd else (mcx or r["symbol"] in WT_IDX)),
                 ("நேரம் (NSE 14:00 முன்)", mcx or hm < FLOW_CFG["nse_last"])]
        n_ok = sum(1 for _, v in tests if v)
        src = str(r.get("src") or "")
        loser = next((b for b in bad_src if b and b in src), None)
        winner = next((g for g in good_src if g and g in src), None)
        jack = bool(ctx.get("jackpot"))
        if not loser and (n_ok >= FLOW_CFG["best_min"] or (jack and n_ok >= FLOW_CFG["best_min"] - 1)):
            tier = "BEST"
        elif not loser and n_ok >= FLOW_CFG["good_min"]:
            tier = "GOOD"
        else:
            tier = "RISKY"
        r.update(tier=tier, passes=n_ok, tests=[[t, bool(v)] for t, v in tests],
                 src_rec=("⛔ நஷ்ட strategy: " + loser) if loser else ("✅ லாப strategy: " + winner) if winner else None)
    F["best"] = sorted(F.get("best") or [], key=lambda r: ({"BEST": 0, "GOOD": 1}.get(r.get("tier"), 2), -(r.get("pref") or 0), -(r.get("passes") or 0), -(r.get("score") or 0)))
    from krt import spider as SP
    for r in F["best"]:
        if r["tier"] not in ("BEST", "GOOD") or r["key"] in BSA["seen"] or r["key"] in BS["seen"]:
            continue
        if r.get("exch") != "MCX" and hm >= GUARD["cutoff"]:
            continue
        BSA["seen"].add(r["key"])
        txt = f"🚀 RISING NOW · {r['tier']} {r['passes']}/8 · {r['symbol']} {r['strike']} {r['side']} · ₹{r['ltp']} · SL ₹{r['sl']} · paper"
        SPD.setdefault("ext", []).append(SP._msg("best", txt, "critical", f"flow|{day}|{r['key']}"))
    # ---- paper record per grade ----
    if FR["day"] != day:
        FR.update(day=day, list=[x for x in (d.get("spider_flow") or []) if x.get("date") == day])
    have = {(x["symbol"], x["side"]) for x in FR["list"]}
    ch = False
    for r in F["best"]:
        if r.get("tier") not in ("BEST", "GOOD") or (r["symbol"], r["side"]) in have or len(FR["list"]) >= FLOW_CFG["max_day"]:
            continue
        have.add((r["symbol"], r["side"]))
        FR["list"].append({"id": f"fl{day.replace('-', '')}{len(FR['list'])}{r['symbol']}{r['side']}", "date": day, "time": hm, "tier": r["tier"],
                           "symbol": r["symbol"], "strike": r.get("strike"), "side": r["side"], "expiry": r.get("expiry"), "token": r.get("token"),
                           "exch": r.get("exch"), "lot": r.get("lot"), "entry": r.get("ltp"), "ltp": r.get("ltp"), "sl": r.get("sl"), "sl0": r.get("sl"),
                           "targets": r.get("targets"), "status": "OPEN", "src": r.get("src"), "passes": r.get("passes"),
                           "seg": "MCX" if (r.get("exch") or "") == "MCX" else "OPT"})
        ch = True
    try:
        ch = _track_prem(FR["list"], hm, trail=True) or ch
    except Exception:
        traceback.print_exc()
    if ch:
        from krt.calls import STORE as _S, CALLS_LOCK as _CL
        with _CL:
            d["spider_flow"] = [x for x in (d.get("spider_flow") or []) if x.get("date") != day and x.get("date", "") >= str((now_ist() - pd.Timedelta(days=45)).date())] + FR["list"]
            _S.dirty = True
    allr = [x for x in (d.get("spider_flow") or []) if x.get("date") != day] + FR["list"]
    stats = {}
    for t in ("BEST", "GOOD"):
        cl = [x for x in allr if x.get("tier") == t and x.get("status") not in ("OPEN", "T1 HIT", "T2 HIT") and x.get("pnl") is not None]
        op = [x for x in allr if x.get("tier") == t and x.get("status") in ("OPEN", "T1 HIT", "T2 HIT")]
        from krt import adaptive as AD
        outcomes = [AD.net(x)[0] for x in cl if x.get("status") not in AD.INVALID]
        results = [p for p in outcomes if p is not None]
        wins = sum(p > 0 for p in results)
        stats[t] = {"closed": len(results), "wins": wins, "net": round(sum(results)), "open": len(op),
                    "win": round(100 * wins / len(results)) if results else None}
    F["grades"] = stats
    F["today_rec"] = FR["list"][-20:]
    return F


GUARD = {"max_day": 3, "max_open": 1, "sl_streak": 2, "cutoff": "14:45"}


def spider_guard(d, day, hm, mcx=False):
    """v194 🛡 capital rules for every NEW Spider entry call (Rising jackpot · High-win · Suggested): max 3 a day · one active at a time ·
    stop after 2 consecutive stoplosses · no new NSE intraday entry after 14:45. Returns the reason it is blocked, or None."""
    rows = []
    for x in (d.get("spider_rise") or []) + (d.get("spider_sugg") or []):
        if x.get("date") == day:
            rows.append((str(x.get("time")), x.get("status")))
    for r in d.get("spider_silver") or []:
        if r.get("date") == day:
            rows.append((str(r.get("time")), r.get("status") or "OPEN"))
    rows.sort()
    if not mcx and hm >= GUARD["cutoff"]:
        return f"{GUARD['cutoff']}-க்கு அப்புறம் புது intraday entry இல்லை (3:20 exit-க்கு நேரம் இல்லை)"
    if len(rows) >= GUARD["max_day"]:
        return f"இன்னைக்கு {len(rows)} Spider calls ஆச்சு — max {GUARD['max_day']}"
    if sum(1 for _, st in rows if st in ("OPEN", "LIVE", "RUNNING", "T1 HIT", "T2 HIT")) >= GUARD["max_open"]:
        return "ஒரு call ஏற்கனவே active — அது முடியட்டும் (one trade at a time)"
    streak = 0
    for _, st in reversed(rows):
        if st == "SL HIT":
            streak += 1
        elif st and st not in ("OPEN", "T1 HIT", "T2 HIT"):
            break
    if streak >= GUARD["sl_streak"]:
        return f"தொடர்ந்து {streak} SL · entry guard · PAPER signals தொடரும்"
    return None


RJ = {"day": None, "list": [], "seen": {}, "t": 0, "why": {}}
RJ_CFG = {"late": 8.0, "risk": 2500, "min_t1": 2500, "day_max": 3, "chart_min": 5, "sector": 0.3, "vol": 1.5, "lots": 100}
# v198: T1 must pay ≥ ₹2,500 a lot (₹3,000+ preferred) · sector must move WITH the call · real volume (5-min ≥ 1.5× or ≥ 100 option lots in 3 min) ·
#       max 3 a day (rare, strong ones only) · trailing: T1 → SL to entry · T2 → SL to T1 · T3 = exit


def _spot_sector(sym):
    from krt.money import SECTOR
    from krt import fullscan
    ts, book = fullscan.C.get("rising_spot") or (fullscan.C.get("live_q_t"), fullscan.C.get("live_q"))
    if not FF.recent(ts, FF.clock(), 95):
        return None, None
    name = SECTOR.get(sym) or SEC_EXTRA.get(sym)
    moves = [float(row["pct"]) for k,row in (book or {}).items() if name and (SECTOR.get(k) or SEC_EXTRA.get(k)) == name and row.get("pct") is not None]
    return name, sum(moves)/len(moves) if moves else None


def _sector_check(sym, side):
    """(ok, text). Stocks: their sector's % today must agree (CE ≥ +0.3 % · PE ≤ −0.3 %). Indices: the index itself. MCX: not checked."""
    try:
        full = STATE.get("full") or {}
        if sym in WT_IDX:
            it = (TICK.get("items") or {}).get(sym) or {}
            p_ = it.get("pct")
            if p_ is None or not FF.recent(f"{FF.clock().date()} {TICK.get('t')}",FF.clock(),30):
                return False, f"{sym} % இல்லை"
            ok = (p_ >= RJ_CFG["sector"] * 0.5) if side == "CE" else (p_ <= -RJ_CFG["sector"] * 0.5)
            return ok, f"{sym} {p_:+.2f}%"
        sec, p_ = _spot_sector(sym)
        if not sec or p_ is None:
            return False, "sector data இல்லை"
        ok = (p_ >= RJ_CFG["sector"]) if side == "CE" else (p_ <= -RJ_CFG["sector"])
        return ok, f"sector {sec} {p_:+.2f}%"
    except Exception:
        return False, "sector check error"


def rise_jackpot(d, day, hm, mo):
    """v189 🚀🎰 RISING JACKPOT → Spider call. A 'Rising now' card the AI marked JACKPOT CHANCE (strong / burst premium, real lots traded,
    with the market, not late) gets Spider's full 5-min chart analysis (7 checks); ≥ 5/7 + 1-lot risk ≤ ₹2,500 + T1 pays ≥ ₹1,000 →
    a Spider call (top box + alert + record). Tracked on live premium like every Spider call."""
    if RJ["day"] != day:
        RJ.update(day=day, list=[x for x in (d.get("spider_rise") or []) if x.get("date") == day], seen={}, why={})
    try:
        from krt import riser as RS_
        live = RS_.report(day, FF.clock())["live"]
    except Exception:
        live = []
    have = {(x["symbol"], x["side"]) for x in RJ["list"]}
    new = []
    RJ["why"] = {}
    for r in sorted(live, key=lambda x: -x.get("ai", 0)):
        if new:
            break
        if not r.get("jackpot") or r.get("ai_against") or r.get("preview") or not r.get("token"):
            continue
        if not r.get("watch"):
            from krt import spider as _sp
            orig = (d.get("calls") or {}).get(r["id"]) or {}
            rule = _sp.wl_rule(orig)
            if orig.get("status") != "OPEN" or (orig.get("desk") or {}).get("verdict") == "SKIP" or (rule and ((SPD.get("elite") or {}).get(rule["label"]) or {}).get("review")):
                continue
        k = (r.get("symbol"), r.get("side"))
        if k in have or len(RJ["list"]) + len(new) >= RJ_CFG["day_max"]:
            continue
        if (r.get("exch") or "") != "MCX" and not mo:
            continue
        rid = f"{r.get('symbol')}|{r.get('side')}|{r.get('strike')}"
        _px = _observed(r.get("exch"), r.get("token"))
        if not _px:                       # v242: fresh quote needed, exact old price not required
            continue
        r = dict(r, ltp=_px)
        why = []
        fe = r.get("from_entry") or 0
        if fe > RJ_CFG["late"]:
            why.append(f"late +{fe:.0f}%")
        try:
            ltp, lot = float(r.get("ltp") or 0), float(r.get("lot") or 0)
            sl = float(r.get("sl") or 0)
        except Exception:
            continue
        if not ltp or not lot:
            continue
        if not 0 < sl < ltp:
            RJ["why"][rid] = {"time": hm, "why": "SL invalid"}
            continue
        risk = (ltp - sl) * lot
        if risk > RJ_CFG["risk"]:
            import math
            sl2 = math.ceil((ltp - RJ_CFG["risk"] / lot) * 100) / 100                  # tighten to the ₹2,500 cap if that is still ≥ 10 % below
            if sl2 <= ltp * 0.9:
                sl, risk = sl2, RJ_CFG["risk"]
            else:
                why.append(f"1-lot risk ₹{risk:,.0f} > ₹2,500")
        R = ltp - sl
        T = [round(ltp + R * m, 2) for m in (1.5, 2.5, 3.5)]
        if r.get("t1") and ltp + 1.2 * R <= float(r["t1"]) < T[1]:
            T[0] = round(float(r["t1"]), 2)
        t1p = (T[0] - ltp) * lot
        if t1p < RJ_CFG["min_t1"]:
            why.append(f"T1 லாபம் ₹{t1p:,.0f} < ₹{RJ_CFG['min_t1']:,}")
        mcx_ = (r.get("exch") or "") == "MCX"
        if not why and not mcx_:
            sok, stxt = _sector_check(r.get("symbol"), r.get("side"))
            if not sok:
                why.append(f"sector எதிர்: {stxt}")
        ck = {}
        if not why:
            g_ = spider_guard(d, day, hm, (r.get("exch") or "") == "MCX")
            if g_:
                why.append(g_)
        if not why:
            ck = spider_chart(r.get("symbol"), r.get("side"))
            if ck.get("verdict") != "CONFIRMED" or (ck.get("ok") or 0) < RJ_CFG["chart_min"]:
                why.append(f"chart {ck.get('ok')}/7 — full analysis confirm இல்லை")
            rsi_ = ck.get("rsi")
            if rsi_ is not None and ((r.get("side") == "CE" and rsi_ > 75) or (r.get("side") == "PE" and rsi_ < 25)):
                why.append(f"RSI {rsi_} — ஓடி முடிஞ்சது, chase வேண்டாம்")       # v194: AXISBANK RSI 92 / HDFCBANK RSI 85 calls
            if any(c[0] == "15-min trend" and not c[1] for c in (ck.get("checks") or [])):
                why.append("15-min trend எதிர் பக்கம்")
            vtxt = next((c[2] for c in (ck.get("checks") or []) if c[0] == "Volume"), "")      # v198 volume: chart 1.5× or real option lots
            try:
                vx_ = float(vtxt.split("volume ")[1].split("×")[0]) if "×" in vtxt else None
            except Exception:
                vx_ = None
            lots_ = float(r.get("lots3m") or 0)
            if not ((vx_ is not None and vx_ >= RJ_CFG["vol"]) or lots_ >= RJ_CFG["lots"]):
                why.append(f"volume weak ({vtxt or 'volume –'} · lots 3 min {int(lots_)})")
        if why:
            RJ["why"][rid] = {"time": hm, "why": " · ".join(why)}
            continue
        x = {"id": f"{day}|RJ|{rid}", "date": day, "time": hm, "symbol": r.get("symbol"), "side": r.get("side"), "strike": r.get("strike"),
             "expiry": r.get("expiry"), "token": str(r.get("token")), "exch": r.get("exch"), "contract": r.get("contract"), "lot": int(lot),
             "entry": round(ltp, 2), "sl": sl, "sl0": sl, "targets": T, "status": "OPEN", "ltp": ltp, "pnl": 0, "risk": round(risk),
             "lots3m": r.get("lots3m"), "src_rise": r.get("source"), "chart": ck.get("text"), "ai": r.get("ai"), "seg": "MCX" if r.get("exch") == "MCX" else "OPT",
             "sector": (_sector_check(r.get("symbol"), r.get("side"))[1] if (r.get("exch") or "") != "MCX" else None), "t1_profit": round(t1p), "trail": True}
        new.append(x)
    ch = False
    from krt import spider as SP
    if new:
        RJ["list"].extend(new)
        ch = True
        for x in new:
            txt = (f"🚀🎰 மனன், RISING JACKPOT → SPIDER CALL: BUY {x['symbol']} {x['strike']:g} {x['side']} @ ₹{x['entry']} · SL ₹{x['sl']} · "
                   f"T ₹{' / ₹'.join(str(v) for v in x['targets'])} · 1 lot risk ₹{x['risk']:,} · lots 3 min {x.get('lots3m') or '–'} · 📊 {x.get('chart')}. Paper / 1 lot.")
            try:
                from krt.notify import both as _nb
                _nb(txt, f"rj|{x['id']}", True)
            except Exception:
                pass
            SPD.setdefault("ext", []).append(SP._msg("rise_jackpot", txt, "good", f"rj|{x['id']}"))
    if time.time() - RJ["t"] > 5:
        RJ["t"] = time.time()
        before = {x["id"]: x.get("status") for x in RJ["list"]}
        ch = _track_prem(RJ["list"], hm, trail=True) or ch
        for x in RJ["list"]:                           # v194: lifecycle alerts → bell (Target hit · SL moved · Stoploss · Exit)
            b0, b1 = before.get(x["id"]), x.get("status")
            if b0 == b1:
                continue
            nm = f"{x['symbol']} {x['strike']:g} {x['side']}"
            if b1 == "T1 HIT":
                SPD.setdefault("ext", []).append(SP._msg("t1", f"🎯 T1 HIT — {nm} ₹{x.get('ltp')} · SL இப்போ entry ₹{x['entry']}-க்கு மாத்தியாச்சு (cost-ஆல சின்ன நஷ்டம் வரலாம்) · T2 ₹{(x.get('targets') or [0, 0])[1]}", "critical", f"rjt1|{x['id']}"))
            elif b1 == "T2 HIT":
                SPD.setdefault("ext", []).append(SP._msg("t1", f"🎯🎯 T2 HIT — {nm} ₹{x.get('ltp')} · SL இப்போ T1 ₹{x.get('sl')}-க்கு (லாபம் lock) · T3 ₹{(x.get('targets') or [0, 0, 0])[2]}", "critical", f"rjt2|{x['id']}"))
            elif b1 == "T3 DONE":
                SPD.setdefault("ext", []).append(SP._msg("t1", f"🏆 T3 DONE — {nm} exit ₹{x.get('exit')} · லாபம் ₹{x.get('pnl'):,}", "critical", f"rjt3|{x['id']}"))
            elif b1 in ("SL HIT", "T1 then SL→entry", "T2 then SL→T1"):
                SPD.setdefault("ext", []).append(SP._msg("sl", f"🛑 {b1} — {nm} exit ₹{x.get('exit')} ({x.get('fill_note') or ''}) · P/L ₹{x.get('pnl'):,}", "critical", f"rjsl|{x['id']}"))
            elif b1 == "EXIT 15:20":
                SPD.setdefault("ext", []).append(SP._msg("exit", f"🚪 EXIT 15:20 — {nm} ₹{x.get('exit')} · P/L ₹{x.get('pnl'):,}", "info", f"rjex|{x['id']}"))
    if ch:
        from krt.calls import STORE as _S, CALLS_LOCK as _CL
        with _CL:
            d["spider_rise"] = [x for x in (d.get("spider_rise") or []) if x.get("date") != day and x.get("date", "") >= str((now_ist() - pd.Timedelta(days=45)).date())] + RJ["list"]
            _S.dirty = True
    return {"list": RJ["list"], "why": dict(list(RJ["why"].items())[-8:]),
            "rule": "Rising card = AI JACKPOT CHANCE (strong / burst · real lots · with market · ≤ +8 % from entry) → sector WITH the call → volume (5-min ≥ 1.5× or ≥ 100 lots / 3 min) → "
                    "Spider 5-min chart ≥ 5/7 → 1-lot risk ≤ ₹2,500 · T1 ≥ ₹2,500 / lot → call (max 3 a day). SL 1R · T 1.5R / 2.5R / 3.5R · T1 → SL entry · T2 → SL T1 · T3 exit. Paper first."}


def spider_record(d, allc, tri):
    """v179 🕸 one box with EVERY call Spider gave: 🟠 suggestions + 🥈 high-win box calls + 🎰 pattern jackpots — date · time · entry ·
    exit · P/L (1 lot) · result, and the win ratio of each family. Simulated from tracked LTP, not broker fills."""
    by_id = {c.get("id"): c for c in allc}
    tri_by = {c.get("id"): c for c in tri or []}
    from krt import adaptive as AD
    try:
        from krt.ai import charges as _fee
    except ImportError:
        _fee = None
    rows = []
    for x in d.get("spider_sugg") or []:
        rows.append({"kind": "🟠 Suggested", "date": x.get("date"), "time": x.get("time"), "symbol": x.get("symbol"), "strike": x.get("strike"), "side": x.get("side"),
                     "entry": x.get("entry"), "sl": x.get("sl0") or x.get("sl"), "ltp": x.get("ltp"), "exit": x.get("exit"), "status": x.get("status"),
                     "pnl": x.get("pnl"), "source": x.get("source"), "big": x.get("big")})
    for r in d.get("spider_silver") or []:
        c = by_id.get(r.get("id")) if r.get("src") == "calls" else tri_by.get(r.get("id"))
        if not c:
            continue
        rows.append({"kind": "🥈 High-win", "date": r.get("date"), "time": r.get("time"), "symbol": r.get("symbol"), "strike": r.get("strike"), "side": r.get("side"),
                     "entry": r.get("entry"), "sl": r.get("sl0"), "ltp": c.get("ltp"), "exit": c.get("exit"), "status": c.get("status"),
                     "pnl": c.get("pnl_lot") if r.get("src") == "calls" else c.get("pnl"), "source": r.get("source"),
                     "after_cost": AD.net(c, _fee)[0]})
    for x in d.get("pat_jackpot") or []:
        if x.get("status") == "NO OPTION":
            continue
        rows.append({"kind": "🎰 Pattern jackpot", "date": x.get("date"), "time": x.get("time"), "symbol": x.get("symbol"), "strike": x.get("strike"),
                     "side": x.get("side"), "entry": x.get("entry"), "sl": x.get("sl0"), "ltp": x.get("ltp"), "exit": x.get("exit"), "status": x.get("status"),
                     "pnl": x.get("pnl"), "source": f"{x.get('pattern')} · {x.get('tf')}"})
    for x in d.get("spider_rise") or []:
        rows.append({"kind": "🚀 Rising jackpot", "date": x.get("date"), "time": x.get("time"), "symbol": x.get("symbol"), "strike": x.get("strike"),
                     "side": x.get("side"), "entry": x.get("entry"), "sl": x.get("sl0"), "ltp": x.get("ltp"), "exit": x.get("exit"), "status": x.get("status"),
                     "pnl": x.get("pnl"), "source": f"Rising · {x.get('src_rise') or ''}", "after_cost": AD.net(x, _fee)[0]})
    rows.sort(key=lambda r: (str(r.get("date")), str(r.get("time"))), reverse=True)
    openS = ("OPEN", "T1 HIT", "T2 HIT", "RUNNING", "LIVE")
    # v198: a fresh record from the winning-list day — only 🥈 High-win (winning-list rules) + 🚀 Rising jackpot. The old record stays visible as one line.
    old = [r for r in rows if str(r.get("date")) < SPIDER_V198]
    rows = [r for r in rows if str(r.get("date")) >= SPIDER_V198 and r["kind"] in ("🥈 High-win", "🚀 Rising jackpot")]

    def agg(L):
        done = [r for r in L if r.get("status") and r.get("status") not in AD.OPEN | AD.INVALID and r.get("pnl") is not None]
        w = sum(1 for r in done if (r.get("pnl") or 0) > 0)
        net = [r["after_cost"] for r in done if r.get("after_cost") is not None]
        paid = sum(x > 0 for x in net)
        return {"n": len(L), "closed": len(done), "wins": w, "win": round(w / len(done) * 100) if done else None,
                "after_cost": {"n": len(net), "wins": paid, "net": round(sum(net)), "win": round(100*paid/len(net),1) if net else None},
                "net": round(sum(r.get("pnl") or 0 for r in done)), "open_pl": round(sum(r.get("pnl") or 0 for r in L if r.get("status") in openS))}
    day = str(now_ist().date())
    fam = {k: agg([r for r in rows if r["kind"] == k]) for k in ("🚀 Rising jackpot", "🥈 High-win")}
    return {"rows": rows[:80], "all": agg(rows), "today": agg([r for r in rows if r.get("date") == day]), "fam": fam,
            "old": agg(old), "old_rows": old[:40], "since": SPIDER_V198,
            "rule": "v198 முதல்: மனன்'s winning list (16 rules in v226) + 🚀 Rising jackpot மட்டும் · desk SKIP = skip · 1-lot risk ≤ ₹2,500 · T1 → SL entry · T2 → SL T1"}


SPIDER_V198 = "2026-12-16"


# ═══════════════ v199 🤖 MANNAN AI AGENT — separate, read-only research agent (krt/agent.py) ═══════════════
AGT = {"doc": None, "doc_t": 0.0, "snap": {}, "lock": threading.Lock()}


def _agent_rows(df, n=80):
    out = []
    for t_, r in df.tail(n).iterrows():
        ts = pd.Timestamp(t_)
        ts = ts.tz_convert("Asia/Kolkata").tz_localize(None) if ts.tzinfo else ts
        out.append((ts.to_pydatetime(), float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]), float(r.get("volume", 0) or 0)))
    return out


def agent_picks(sec_by=None):
    """v202 🤖 the agent's own call list — ONE place that says what to take now. Ranked: ⚡ Rising-now 🏆 BEST → Spider Best Setups (winning list)
    → 🚀 Rising jackpot (open) → ⚡ ✅ GOOD. Each pick carries its plan, the checks it passed / failed and a verdict.
    Nothing good → the closest one is shown as WAIT (never forced into a TAKE)."""
    S_ = SPD.get("d") or {}
    if S_ and time.time() - SPD.get("t", 0) > 30:     # agent tab alone open → refresh Spider (10 s cached), so picks are never stale
        try:
            S_ = spider_state() or S_
        except Exception:
            traceback.print_exc()
    out = []

    def card(r, why_src, tier):
        tests = r.get("tests") or [[c[0], bool(c[1])] for c in (r.get("checks") or [])]
        return {"symbol": r.get("symbol"), "strike": r.get("strike"), "side": r.get("side"), "expiry": r.get("expiry"), "ltp": r.get("ltp"),
                "sl": r.get("sl"), "targets": r.get("targets"), "profit": r.get("profit"), "max_loss": r.get("max_loss"), "rr": r.get("rr2"),
                "lot": r.get("lot"), "token": r.get("token"), "exch": r.get("exch"), "contract": r.get("contract"), "time": r.get("time"),
                "src": r.get("src"), "from": why_src, "tier": tier, "tests": tests, "q10": r.get("q10"), "jackpot": bool((r.get("ctx") or {}).get("jackpot")),
                "src_rec": r.get("src_rec")}
    fl = (S_.get("flowset") or {}).get("best") or []
    out += [card(r, "⚡ Rising now", "BEST") for r in fl if r.get("tier") == "BEST"]
    out += [card(r, "🕸 Spider best (winning list)", "BEST") for r in ((S_.get("bestset") or {}).get("best") or [])]
    for x in ((S_.get("rjack") or {}).get("list") or []):
        if x.get("status") == "OPEN":
            out.append({"symbol": x.get("symbol"), "strike": x.get("strike"), "side": x.get("side"), "expiry": x.get("expiry"), "ltp": x.get("ltp"),
                        "sl": x.get("sl"), "targets": x.get("targets"), "lot": x.get("lot"), "token": x.get("token"), "exch": x.get("exch"),
                        "contract": x.get("contract"), "time": x.get("time"), "src": x.get("src_rise"), "from": "🚀 Rising jackpot", "tier": "BEST",
                        "tests": [["entry", True]], "entry": x.get("entry"), "q10": None, "jackpot": True})
    out += [card(r, "⚡ Rising now", "GOOD") for r in fl if r.get("tier") == "GOOD"]
    try:                                                 # v210: a strategy that LOSES in the real record never reaches "AI-ன் CALL"
        bad_ = {str(r.get("name") or "").split(" · ", 1)[-1] for r in _agent_doc() if r.get("decision") in ("PAUSE", "DECAYING") and FF.price(r.get("n")) >= 10}
    except Exception:
        bad_ = set()
    if bad_:
        dropped = [p_ for p_ in out if any(b and b in str(p_.get("src") or "") for b in bad_)]
        out = [p_ for p_ in out if p_ not in dropped]
        AGT["dropped"] = [f"{p_.get('symbol')} {p_.get('side')} · {p_.get('src')}" for p_ in dropped][:8]
    seen, uniq = set(), []
    for p_ in out:
        k = (p_["symbol"], p_["side"])
        if k not in seen:
            seen.add(k)
            uniq.append(p_)
    for p_ in uniq:
        p_["verdict"] = "TAKE (paper / 1 lot)" if p_["tier"] == "BEST" else "SMALL / PAPER — confidence குறைவு"
    if not uniq and fl:
        r = fl[0]
        c_ = card(r, "⚡ Rising now", "RISKY")
        c_["verdict"] = "WAIT — நல்ல setup இல்லை. கட்டாயம் பார்க்கணும்னா இது தான் closest, ஆனா எடுக்க வேண்டாம்"
        uniq.append(c_)
    return uniq[:5]


FRONT = {"t": 0, "v": None}


def front_calls():
    """v265 front page: today's calls from ACTIVE / IMPROVING / STABLE strategies (+ Trident TAKE) and 📘 KRT 65 — open first. Cached 10 s."""
    if FRONT["v"] is not None and time.time() - FRONT["t"] < 10:
        return FRONT["v"]
    t = now_ist()
    day = str(t.date())
    B = agent_best_calls(t)
    K = [x for x in (K65["list"] if K65.get("day") == day else []) if x.get("status") != "NO QUOTE"]
    k = [{"from": f"📘 KRT65 #{x['sid']} {x['name']}", "time": x["time"], "call": f"{x['symbol']} {x.get('strike') or ''} {x['side']}", "side": x["side"],
          "entry": x.get("opt_entry"), "sl": x.get("opt_sl"), "targets": [x.get("opt_target")], "status": x["status"], "ltp": x.get("ltp"),
          "pl": x.get("pnl") or 0, "open": x["status"] == "OPEN", "take": x.get("take")} for x in K]
    rows = [r for r in (B.get("rows") or []) if not str(r.get("from", "")).startswith("📘 KRT65")] + k
    try:                                                  # v266: 🦶 FOOTDEX auto calls (JACKPOT when BEST)
        from krt import footdex_picks as _FXa
        for x in (_FXa.AUTO.get("list") or []) if _FXa.AUTO.get("day") == day else []:
            rows.append({"from": ("🎰 FOOTDEX JACKPOT" if x.get("tier") == "BEST" else "🦶 FOOTDEX") + f" · {x.get('lit')} lights", "time": x.get("time"),
                         "call": f"{x.get('contract')}", "side": x.get("side"), "entry": x.get("entry"), "sl": x.get("sl"), "targets": [x.get("t1"), x.get("t2")],
                         "status": x.get("status"), "ltp": x.get("ltp"), "pl": x.get("pnl") or 0, "open": x.get("status") in ("OPEN", "T1 HIT"),
                         "jackpot": x.get("tier") == "BEST"})
    except Exception:
        pass
    try:                                                  # v266: 📰 News Radar calls (every one, with strike + LTP)
        from krt.calls import STORE as _S2, OPEN as _OP2
        seen_ = {(r.get("time"), r.get("call")) for r in rows}
        for c in (_S2.load().get("calls") or {}).values():
            if c.get("date") != day or "News" not in str(c.get("source") or ""):
                continue
            cl = f"{c.get('symbol')} {c.get('strike') or ''} {c.get('side') or ''}".strip()
            if (c.get("time"), cl) in seen_:
                continue
            rows.append({"from": "📰 " + str(c.get("source")), "time": c.get("time"), "call": cl, "side": c.get("side"), "entry": c.get("entry"),
                         "sl": c.get("sl"), "targets": (c.get("targets") or [])[:3], "status": c.get("status"), "ltp": c.get("ltp"),
                         "pl": round(c.get("pnl_lot") or 0), "open": c.get("status") in _OP2})
    except Exception:
        pass
    rows.sort(key=lambda r: (not r.get("open"), not r.get("jackpot"), str(r.get("time") or "")), reverse=False)
    out = {"rows": rows[:24], "pl": sum(r.get("pl") or 0 for r in rows), "open": sum(1 for r in rows if r.get("open")), "n": len(rows), "day": day}
    FRONT.update(t=time.time(), v=out)
    return out


def agent_best_calls(t=None):
    """v262 ⭐ Mannan AI: today's calls ONLY from strategies whose real record is ACTIVE / IMPROVING / STABLE (decay table, charges included)
    + Trident TAKE calls. Open calls first. Information only — nothing blocked."""
    from krt.ai import STATE as _AIS, BOX_SKIP
    from krt.calls import STORE as _S
    t = t or now_ist()
    day = str(t.date())
    dec = {r["module"]: r for r in ((_AIS.get("opt") or {}).get("decay") or [])}
    good = {m: r for m, r in dec.items() if r["status"] in ("ACTIVE", "IMPROVING", "STABLE") and m not in BOX_SKIP}
    d = _S.load()
    OP = ("OPEN", "T1 HIT", "T2 HIT", "T3 HIT", "T4 HIT")
    rows = []
    try:
        extra = k65_calls()
    except Exception:
        extra = []
    for c in list((d.get("calls") or {}).values()) + extra:
        m = c.get("source") or c.get("kind")
        if c.get("date") != day or m not in good or c.get("status") in ("VOID", "CANCELLED") or c.get("kind") in ("PICK", "AIPICK"):
            continue
        r = good[m]
        rows.append({"from": m, "status_rec": r["status"], "win": r["rwin"], "n": r["n"], "pf": r["pf"], "time": c.get("time"),
                     "call": f"{c.get('symbol')} {c.get('strike') or ''} {c.get('side') or ''}".strip(), "side": c.get("side"),
                     "entry": c.get("entry"), "sl": c.get("sl"), "targets": (c.get("targets") or [])[:3], "status": c.get("status"),
                     "ltp": c.get("ltp"), "pl": round(c.get("pnl_lot") or 0), "open": c.get("status") in OP, "warn": c.get("risk_warn")})
    for x in (TEN.get("list") or []) if TEN.get("day") == day else []:
        if x.get("take"):
            rows.append({"from": f"🔱 Trident {x.get('sid')} {x.get('name')}", "status_rec": "TAKE", "win": None, "n": None, "pf": None, "time": x.get("time"),
                         "call": f"{x.get('symbol')} {x.get('strike') or ''} {x.get('side')}", "side": x.get("side"), "entry": x.get("entry"),
                         "sl": x.get("sl"), "targets": (x.get("targets") or [])[:3], "status": x.get("status"), "ltp": x.get("ltp"),
                         "pl": round(x.get("pnl") or 0), "open": x.get("status") in OP, "warn": None})
    rows.sort(key=lambda r: (not r["open"], {"ACTIVE": 0, "IMPROVING": 1, "TAKE": 1, "STABLE": 2}.get(r["status_rec"], 3), str(r["time"])), reverse=False)
    return {"rows": rows[:30], "good": sorted(good), "day": day, "pl": sum(r["pl"] for r in rows)}


def agent_snapshot(sym=None, side=None):
    """every agent section from data already in the terminal. Doctor cached 10 min; the rest is cheap. Strike AI only for a chosen symbol."""
    from krt import agent as AG
    from krt.calls import STORE as _S
    from krt.money import SECTOR as _SEC
    t = now_ist()
    now = pd.Timestamp(t).tz_localize(None).to_pydatetime() if getattr(t, "tzinfo", None) else t
    hm = t.strftime("%H:%M")
    warn = []
    if time.time() - AGT["doc_t"] > 600 or AGT["doc"] is None:
        d = _S.load()
        calls = list((d.get("calls") or {}).values())
        rep = AG.doctor(calls, d.get("trident") or [], today=t.date())
        AGT.update(doc=rep, doc_t=time.time())
    rep = AGT["doc"] or []
    comp = AG.competition(rep)
    full = STATE.get("full") or {}
    sec = AG.sectors(((full.get("money") or {}).get("sectors") or []), stock_strip(), _SEC)
    sec_by = {x["sector"]: x for x in sec}
    if not sec:
        warn.append("sector data இல்லை (full scan இன்னும் ஓடல)")
    radar = []
    for s_, (_, df) in list(WT["frames"].items()):
        try:
            a = AG.stage(_agent_rows(df), now, index=s_ in WT_IDX)
        except Exception:
            a = None
        if a and a["stage"] >= 1:
            radar.append({"symbol": s_, "sector": _SEC.get(s_), **a})
    for x in RJ.get("list") or []:                     # stage 4 — open Spider calls being monitored
        if x.get("date") == str(t.date()) and x.get("status") in ("OPEN", "T1 HIT", "T2 HIT"):
            radar.append({"symbol": x.get("symbol"), "side": x.get("side"), "stage": 4, "price": x.get("ltp"), "why": [
                f"{x.get('status')} · SL ₹{x.get('sl')} · T ₹{' / ₹'.join(str(v) for v in (x.get('targets') or []))}"], "fresh": True, "strike": x.get("strike")})
    radar.sort(key=lambda r: (-r["stage"], not r.get("fresh"), -(r.get("rv") or 0)))
    news_rows = [{"symbol": x.get("symbol"), "side": x.get("side"), "score": x.get("score"), "sector": x.get("sector"),
                  "headlines": [str(h.get("title") or "")[:160] for h in (x.get("heads") or [])[:2] if isinstance(h, dict)]}
                 for x in ((NEWS.get("intel") or {}).get("rows") or [])[:12]]
    dmap = {}
    for r in rep:                                      # strategy record per segment, for the challenge
        seg = r["name"].split(" · ")[0]
        if r["decision"] in ("PROMOTE", "PAPER") and (seg not in dmap or r["net"] > dmap[seg]["net"]):
            dmap[seg] = r
    cands = [r for r in radar if r["stage"] in (2, 3) and r.get("side")]
    chal = []
    for i, cnd in enumerate(cands[:4]):
        better = next((f"{o['symbol']} ({AG.STAGE_TXT[o['stage']]})" for o in cands[:i] if o["stage"] > cnd["stage"]), None)
        seg = "MCX" if cnd["symbol"] in WT_MCX else "INDEX" if cnd["symbol"] in WT_IDX else "STOCK"
        chal.append(AG.challenge({**cnd, "mcx": seg == "MCX"}, sec_by.get(cnd.get("sector")), news_rows, dmap.get(seg), better))
    daily = {"jarvis": [{"symbol": r["symbol"], "label": r["label"], "score": r["score"], "side": r["side"]} for r in (JB.get("list") or [])[:8]
                        if "APPROACHING" in r["label"]],
             "confluence": [{"symbol": r["symbol"], "status": r["status"], "score": r["score"], "side": r["side"]} for r in (CXS.get("list") or [])[:8]
                            if str(r.get("status", "")).startswith("BUY")]}
    try:
        from krt import riser as RS_
        rise = [{"symbol": r.get("symbol"), "side": r.get("side"), "strike": r.get("strike"), "from_entry": r.get("from_entry"),
                 "lots3m": r.get("lots3m"), "jackpot": r.get("jackpot")} for r in (RS_.STATE.get("live") or [])[:8]]
    except Exception:
        rise = []
    strikes, sel = [], None
    if sym:
        sym = sym.upper()
        sel = next((r for r in radar if r["symbol"] == sym and r["stage"] < 4), None)
        if sel is None and sym in WT["frames"]:
            try:
                sel = AG.stage(_agent_rows(WT["frames"][sym][1]), now, index=sym in WT_IDX)
                if sel:
                    sel["symbol"] = sym
            except Exception:
                sel = None
        if sel is None:                                # v202: any F&O symbol — fetch its own 5-min chart (was: only the watch-list frames)
            df_ = None
            for fn in (lambda: _wt_frame(sym, now, load_inst(ROOT / "data" / "cache")), lambda: _hist_df5(sym)):
                try:
                    df_ = fn()
                except Exception:
                    df_ = None
                if df_ is not None and len(df_) >= 40:
                    break
            if df_ is not None and len(df_) >= 40:
                try:
                    rows_ = _agent_rows(df_)
                    sel = AG.stage(rows_, now, index=sym in WT_IDX) or {}
                    if not sel.get("price"):              # market closed / few closed candles today: plan from the last close
                        c_ = rows_[-1][4]
                        tr_ = [r[2] - r[3] for r in rows_[-20:]]
                        a_ = sum(tr_) / len(tr_)
                        sel = {"price": round(c_, 2), "atr": round(a_, 2), "lo20": round(min(r[3] for r in rows_[-20:]), 2),
                               "hi20": round(max(r[2] for r in rows_[-20:]), 2), "stage": 0, "side": None, "why": ["கடைசி close-லிருந்து plan (live breakout இல்லை)"]}
                    sel["symbol"] = sym
                except Exception:
                    sel = None
        sd = (side or (sel or {}).get("side") or "").upper()
        if not sd and sel and sel.get("price"):          # v202: no signal side → decide from the chart, never a blind CE
            ref = sel.get("vwap") or ((sel.get("hi20") or 0) + (sel.get("lo20") or 0)) / 2
            sd = "CE" if sel["price"] >= ref else "PE"
            sel["why"] = list(sel.get("why") or []) + [f"side {sd}: price ₹{sel['price']:,.2f} {'மேல' if sd == 'CE' else 'கீழ'} {'VWAP' if sel.get('vwap') else '20-candle நடு'} ₹{ref:,.2f}"]
        sd = sd or "CE"
        if sel and sel.get("price"):
            px = sel["price"]
            stop = sel["lo20"] if sd == "CE" else sel["hi20"]
            if abs(px - stop) < 0.5 * sel["atr"]:          # stop too close → 1 ATR
                stop = px - sel["atr"] if sd == "CE" else px + sel["atr"]
            tgt = px + 2 * sel["atr"] if sd == "CE" else px - 2 * sel["atr"]
            try:
                plan = pat_option_plan(sym, sd, px, stop, tgt, near=True)
                strikes = AG.strike_ai(plan, momentum=sel.get("stage") == 3)
                if not strikes:
                    warn.append(f"{sym} {sd}: option chain கிடைக்கல — {str((plan or {}).get('why') or (plan or {}).get('msg') or 'F&O symbol தானா? market நேரமா?')[:90]}")
            except Exception as e:
                warn.append(f"strike data: {str(e)[:60]}")
            sel = {**sel, "side": sd}
        else:
            warn.append(f"{sym}: 5-min chart கிடைக்கல (spelling சரியா? F&O symbol மட்டும் — NIFTY, TCS, GOLD…)")
    picks = agent_picks(sec_by)
    try:
        best_calls = agent_best_calls(t)
    except Exception as e:
        best_calls = {"err": str(e)[:120], "rows": []}
    stale = [r["symbol"] for r in radar if r["stage"] < 4 and not r.get("fresh")]
    if stale and market_open(t):
        warn.append(f"{len(stale)} charts-ல கடைசி candle 10 நிமிஷத்துக்கு மேல பழசு — அவற்றை நம்பாதீங்க")
    snap = {"asof": t.strftime("%Y-%m-%d %H:%M"), "market_open": bool(market_open(t)), "doctor": rep, "competition": comp, "radar": radar[:30],
            "challenge": chal, "sectors": sec, "news": news_rows, "daily": daily, "rise": rise, "routine": AG.routine(hm),
            "selected": sym, "sel": sel, "strikes": strikes, "warnings": warn, "picks": picks, "best_calls": best_calls, "ten": ten_view(), "k65": k65_view(), "dropped": AGT.get("dropped") or [], "chat": AG.CHAT["log"][-6:],
            "limits": ["tick / footprint / market depth history இல்லை", "Moneycontrol · Reuters · Trendlyne paid feeds இல்லை",
                       "delivery % data இல்லை", "orders இல்லை — research + paper மட்டும்"]}
    AGT["snap"] = snap
    return snap                            # the day the Spider switched to the winning list


SP_BUILD = threading.Lock()


def spider_state(force=False):
    if not SP_BUILD.acquire(False):
        return SPD.get("d") or {}
    try:
        return _spider_build(force)
    finally:
        SP_BUILD.release()


def _spider_build(force=False):
    """one pass over EVERY module → consensus → lists → proactive Tamil messages on state changes (10 s cache)."""
    from krt import spider as SP, chief as CH, crash as _CR
    from krt.calls import STORE as _S, CALLS_LOCK as _CL, MARKET
    if not force and SPD["d"] and time.time() - SPD["t"] < 10:
        return SPD["d"]
    t0 = time.time()
    t = FF.clock()
    day = str(t.date())
    C = chief_state()
    d = _S.load()
    calls = [c for c in (d.get("calls") or {}).copy().values() if c.get("date") == day and c.get("kind") != "PICK"]
    sig, lat = [], []
    for c in calls:
        if c.get("status") not in CH.OPEN_ST:
            continue
        sig.append({"symbol": c.get("symbol"), "side": c.get("side"), "seg": CH.seg(c), "src": c.get("source_label") or c.get("source"),
                    "time": c.get("time"), "kind": "call", "trend": (c.get("feat") or {}).get("trend"), "grade": c.get("grade"), "vol_ratio": c.get("vol_ratio"),
                    "spread_pct": c.get("spread_pct"), "exch": c.get("exch"), "status": c.get("status")})
        try:
            lat.append((pd.Timestamp(f"{day} {str(c['time'])[:5]}") - pd.Timestamp(str(c.get("signal_time"))[:16])).total_seconds())
        except Exception:
            pass
    inst = []
    try:
        for r in big_flows(day):
            side = "CE" if r["side"] == "BUY" else "PE"
            sig.append({"symbol": r["symbol"], "side": side, "src": "big player flow", "time": r["hm"], "kind": "alert", "exch": r.get("exch"),
                        "seg": "MCX" if r.get("exch") == "MCX" else "STOCK"})
            inst.append({"symbol": r["symbol"], "side": side, "time": r["hm"], "why": f"🐋 {r.get('mult') or ''}× volume candle (proxy)"})
    except Exception:
        pass
    for c in S4.get("calls") or []:                    # v176 🎯 Strategy 4 sniper calls join the web
        if c.get("status") == "OPEN":
            sig.append({"symbol": c["sym"], "side": c["side"], "src": f"Strategy 4 Sniper · {c['model']}", "time": c["time"], "kind": "call",
                        "grade": "A" if c["score"] >= 90 else "B", "spread_pct": (c.get("opt") or {}).get("spread_pct"), "seg": "MCX" if c.get("mcx") else "STOCK"})
    for c in calls:
        if c.get("status") in CH.OPEN_ST and SP.evid_family(c.get("source_label") or c.get("source")) == "flow":
            inst.append({"symbol": c["symbol"], "side": c["side"], "time": c.get("time"), "why": f"{c.get('source_label') or c.get('source')} (OI / flow proxy)"})
    early, rev = [], []
    for a in PT.get("list") or []:
        b = a.get("best") or {}
        sd = b.get("side") or "CE"
        if b.get("status") == "FORMING" and b.get("dist", -99) >= -3:
            early.append({"symbol": a["sym"], "side": sd, "why": f"📐 {b['name']} forming · {b['dist']}% from {'breakout' if sd == 'CE' else 'breakdown'} ₹{b['level']} · shape {b['score']}", "level": b["level"]})
        elif b.get("status") == "BREAKOUT":
            sig.append({"symbol": a["sym"], "side": sd, "src": f"{b['name']} daily {'breakout' if sd == 'CE' else 'breakdown'}", "time": None, "kind": "watch", "seg": "STOCK"})
            if b.get("reversal"):
                rev.append({"symbol": a["sym"], "side": sd, "why": f"📐 {b['name']} triggered (daily close)"})
        elif b.get("status") == "FAILED":
            rev.append({"symbol": a["sym"], "side": "PE" if sd == "CE" else "CE", "why": f"📐 {b['name']} failed"})
    cr = {k: _CR.STATE.get(k) for k in ("level", "side", "signals")}
    if cr.get("level") == "REVERSAL":
        rev.insert(0, {"symbol": "NIFTY", "side": "CE" if cr.get("side") == "UP" else "PE", "why": (cr.get("signals") or [""])[0]})
    for c in calls:
        if c.get("status") in CH.OPEN_ST and CH.family(c.get("source_label") or c.get("source") or "") == "REV":
            rev.append({"symbol": c["symbol"], "side": c["side"], "why": f"{c.get('source_label') or c.get('source')} at {c.get('time')}"})
    full = STATE.get("full") or {}
    secs = {x["sector"]: x.get("pct") or 0 for x in ((full.get("money") or {}).get("sectors") or []) if x.get("sector")}
    try:
        from krt.money import SECTOR as _SEC
    except Exception:
        _SEC = {}
    cands = SP.consensus(sig, C.get("cands"), C.get("regime"), C.get("md"), secs, _SEC, CHF["tab"][1] or {})
    ce = [x for x in cands if x["side"] == "CE" and x["score"] >= 70][:10]
    pe = [x for x in cands if x["side"] == "PE" and x["score"] >= 70][:10]
    hold = []
    for p_ in (HD.get("picks") or [])[:10]:
        hold.append({"symbol": p_.get("symbol"), "side": p_.get("side"), "why": f"{p_.get('name')} · score {p_.get('score')} · {p_.get('hold')}",
                     "stop": p_.get("ul_sl"), "rec": ((HD.get("bt") or {}).get(f"{p_.get('engine')}|{p_.get('side')}") or {}).get("status")})
    jack = [{"symbol": c["symbol"], "side": c["side"], "why": f"{c.get('source_label') or c.get('source')} · {c.get('time')}"} for c in calls
            if "jackpot" in str(c.get("source_label") or c.get("source")).lower() and c.get("status") in CH.OPEN_ST][:8]
    for x in (T10.get("live") or [])[:6]:
        if x.get("good"):
            jack.append({"symbol": x.get("symbol"), "side": x.get("side"), "why": f"🏆 Top-10 GOOD · {', '.join(x.get('names') or [])[:60]}"})
    events = _spider_events(t)
    srt = sorted(secs.items(), key=lambda kv: -kv[1])
    mo = market_open(t)
    acts = C.get("actionable") or []
    cur = {"session": "open" if mo else "closed", "regime": (C.get("regime") or {}).get("code"), "regime_txt": (C.get("regime") or {}).get("txt"),
           "crash": f"{cr.get('level')}|{cr.get('side')}" if cr.get("level") not in (None, "NONE") else None, "nifty_pct": MARKET.get("nifty_pct") or 0,
           "sec_lead": list(srt[0]) if srt else None, "sec_lag": list(srt[-1]) if srt else None, "acts": acts,
           "acts_st": {a["id"]: a.get("status") or "OPEN" for a in acts}, "acts_es": {a["id"]: (a.get("entry_state") or {}).get("s") for a in acts},
           "notrade": C.get("no_trade"), "realised": (C.get("prot") or {}).get("realised", 0),
           "events_soon": [e for e in events if e["bucket"] in ("1h", "12h")]}
    # v178 🥈 high-win box + coaching pulse
    try:
        from krt import trident as _TR
        tri = list(_TR.STATE.get("log") or d.get("trident") or [])
    except Exception:
        tri = list(d.get("trident") or [])
    with _CL:
        allc = list((d.get("calls") or {}).values())
        if FF.sync_silver(d, allc, tri, day):
            _S.dirty = True
    if not SPD.get("elite") or time.time() - SPD.get("elite_t", 0) > 120 or SPD.get("elite_day") != day:
        try:
            SPD.update(elite=SP.elite_sources(allc, tri, day), elite_t=time.time(), elite_day=day)
        except Exception:
            traceback.print_exc()
    elite = SPD.get("elite") or {}
    hm_ = t.strftime("%H:%M")
    def live_rows(seq):
        return [dict(c, ltp=_observed(c.get("exch"), c.get("token"))) for c in seq
                if c.get("date") == day and (c.get("exch") == "MCX" or mo)]
    silver = SP.silver_calls(live_rows(calls), live_rows(tri), elite, day, hm_)
    for x in silver:                                  # v193: a §3.14 / §3.1 index call that already ran ≤ 15 % → called at the CURRENT premium, same SL
        if (x.get("src") == "trident" and x["state"] == "LATE" and ("§3.14" in str(x.get("source")) or "§3.1" in str(x.get("source")))
                and x.get("ltp") and x.get("entry") and float(x["ltp"]) <= float(x["entry"]) * 1.15 and x.get("age", 99) <= 30):
            ltp_, sl_ = float(x["ltp"]), float(x.get("sl") or 0)
            risk_ = (ltp_ - sl_) * float(x.get("lot") or 1)
            if sl_ and x.get("lot") and 0 < risk_ <= 2500 and ((x.get("targets") or [0])[0] - ltp_) * float(x.get("lot") or 1) >= 1000:
                run_ = (ltp_ / float(x["entry"]) - 1) * 100
                x.update(state="OK", entry=round(ltp_, 2), risk=round(risk_),
                         advice=f"⚡ strategy entry ₹{x['entry']}-ல இருந்து +{run_:.1f}% ஓடிடுச்சு — இப்போ ₹{ltp_:g}-ல entry · SL ₹{sl_:g} (risk ₹{risk_:,.0f}) · T1 ₹{x['targets'][0]}")
    for x in silver:                                  # v194: capital guard for NEW high-win entries
        if x["state"] in ("ENTRY", "OK") and x["id"] not in {r.get("id") for r in (d.get("spider_silver") or [])}:
            g_ = spider_guard(d, day, hm_, x.get("exch") == "MCX" or "🛢" in str(x.get("source")))
            if g_:
                x["state"], x["advice"] = "GUARD", f"🛡 {g_} · " + x["advice"]
    for x in silver:                                  # v180: the 5-min chart must agree before a high-win call says ENTRY
        if x["state"] in ("ENTRY", "OK"):
            ck = spider_chart(x["symbol"], x["side"])
            x["chart"] = ck.get("text")
            if ck["verdict"] != "CONFIRMED":
                x["state"] = "CHART_WAIT"
                x["advice"] = f"⏳ chart இன்னும் confirm இல்லை ({ck.get('ok')}/7) — {x['advice']}"
    seen_silver = {(r.get("src"), r.get("id")) for r in d.get("spider_silver") or []}
    reserved = False
    for x in silver:
        if x["state"] in ("ENTRY", "OK") and (x["src"], x["id"]) not in seen_silver:
            if reserved:
                x.update(state="GUARD", advice="WATCH · One active Spider call at a time")
            reserved = True
    rows = []
    for c in calls:
        if c.get("status") in ("OPEN", "T1 HIT") and (c.get("exch") == "MCX" or mo):
            st_ = (CHF["tab"][1] or {}).get(CH.sid(c)) or {}
            a_ = st_.get("all") or {}
            rows.append(dict(c, source=c.get("source_label") or c.get("source"),
                             rec=SP._rec(elite, "calls", c.get("source_label") or c.get("source")) or ({"n": a_.get("n"), "win": a_.get("win")} if a_.get("n") else None)))
    for c in tri:
        if c.get("date") == day and c.get("status") == "OPEN" and mo:
            rows.append(dict(c, symbol=c.get("market"), rec=SP._rec(elite, "trident", f"{c.get('engine')} · {c.get('lead')}")))
    good, avoid = SP.coach_lines(rows)
    # v180 🛢 commodity guidance — every MCX future the scan holds: trend · today range · VWAP · what to do
    com = []
    try:
        inst_ = load_inst(ROOT / "data" / "cache")
        mx = set((inst_.get("mcx_fut") or {}).keys())
        evs = [e for e in (events or []) if any(k in str(e) for k in ("Gold", "Metals", "Crude", "Commod"))][:1]
        ev_txt = f"⚠ {evs[0]['name']} {evs[0]['in_txt']} ({evs[0]['ist']} IST) — அந்த நேரத்துல gold / metals வேகமா ஆடும், fresh entry தவிர்க்கவும்" if evs else None
        for sym_ in ("GOLD", "SILVER", "CRUDEOIL", "NATURALGAS", "COPPER", "ZINC", "GOLDM", "SILVERM"):
            if sym_ in mx and sym_ in WT["frames"]:
                v = SP.commodity_view(sym_, WT["frames"][sym_][1], ev_txt)
                if v:
                    com.append(v)
    except Exception:
        traceback.print_exc()
    try:                                              # 📰 commodity headlines join the guidance
        nd = {c["sym"]: c for c in ((NEWS.get("digest") or {}).get("commodities") or [])}
        for c in com:
            n_ = nd.get(c["sym"]) or nd.get(c["sym"].rstrip("M"))
            if n_:
                c["news"] = {"bias": n_["bias"], "head": n_["heads"][0]["title"] if n_["heads"] else None}
                c["line"] += f" · 📰 news: {n_['bias']}" + (f" ('{n_['heads'][0]['title'][:70]}')" if n_["heads"] else "")
    except Exception:
        pass
    cur["commodity_lines"] = []                      # v181: owner asked — no commodity guidance in the messages / box (still answered if asked)
    cur.update(coach_good=good, coach_avoid=avoid, silver_n=sum(1 for x in silver if x["state"] in ("ENTRY", "OK")))
    try:
        near = sorted({str(c.get("expiry"))[:10] for c in rows if c.get("expiry") and 0 <= (pd.Timestamp(str(c["expiry"])[:10]) - pd.Timestamp(day)).days <= 2})
        if near:
            cur["expiry_warn"] = f"⚠ expiry {', '.join(near)} — 2 நாளுக்குள்ள; theta வேகமா குறையும். Hold பண்றதுன்னா next expiry strike பாருங்க."
    except Exception:
        pass
    # v179: remember every high-win call the box showed → Spider calls record (date · time · result · win %)
    try:
        seen = {(r.get("src"), r.get("id")) for r in (d.get("spider_silver") or [])}
        add = [{"src": x["src"], "id": x["id"], "date": day, "time": x.get("time"), "shown": hm_, "symbol": x["symbol"], "strike": x.get("strike"),
                "side": x["side"], "entry": x.get("entry"), "sl": x.get("sl"), "sl0": x.get("sl"), "lot": x.get("lot"), "source": x.get("source"),
                "exch": x.get("exch"), "status": x.get("status") or "OPEN"}
               for x in silver if x["state"] in ("ENTRY", "OK") and (x["src"], x["id"]) not in seen]
        if add:
            with _CL:
                d["spider_silver"] = [r for r in (d.get("spider_silver") or []) if r.get("date", "") >= str((t - pd.Timedelta(days=45)).date())] + add
                _S.dirty = True
    except Exception:
        traceback.print_exc()
    try:
        cur["rjack"] = rise_jackpot(d, day, hm_, mo)
    except Exception:
        traceback.print_exc()
    try:
        _best = spider_best(d, allc, tri, elite, day, hm_, mo)
    except Exception:
        traceback.print_exc()
        _best = None
    try:                                              # v201 ⚡ the old v197 flow, in its own bar (Spider record unchanged)
        _flow = spider_best(d, allc, tri, elite, day, hm_, mo, state=BSA, cfg=BS_CFG_ALL, kind="flow")
        _flow = flow_grade(_flow, d, day, hm_)
    except Exception:
        traceback.print_exc()
        _flow = None
    prev = SPD["prev"]
    msgs = SP.proactive(prev, cur, t) if prev else []
    msgs += SPD.pop("ext", []) or []
    if prev:
        msgs += SP.pulse(cur, t)
        for x in silver:
            if x["state"] in ("ENTRY", "OK") and x["age"] <= 30:
                msgs.append(SP._msg("silver", f"🥈 {SP.OWNER}, HIGH-WIN call: {x['symbol']} {x.get('strike')} {x['side']} ({str(x.get('expiry') or '')[:10]} expiry) · "
                                              f"{x['source']} · {x['advice']} · record: {x['rec'].get('why')}. Paper / 1 lot — முடிவு உங்களுடையது.",
                                    "critical", f"silver|{x['id']}"))
    cur["notrade_said"] = prev.get("notrade_said") or any(m["kind"] == "notrade" for m in msgs)
    if prev.get("day") == day:
        pass
    else:
        cur["notrade_said"] = any(m["kind"] == "notrade" for m in msgs)
    cur["day"] = day
    SPD["prev"] = cur
    if msgs:
        try:
            with _CL:
                keys = set(d.get("spider_keys") or [])
                feed = d.setdefault("spider_feed", [])
                for m in msgs:
                    if m["key"] in keys:
                        continue
                    keys.add(m["key"])
                    m.update(id=f"{int(time.time() * 1000)}{len(feed)}", time=t.strftime("%H:%M"), date=day)
                    feed.append(m)
                    if m["level"] == "critical":
                        try:
                            from krt.notify import both as _nb
                            _nb("🕸 " + m["text"], "spider|" + m["key"], True)
                        except Exception:
                            pass
                d["spider_feed"] = feed[-200:]
                d["spider_keys"] = list(keys)[-600:]
                _S.dirty = True
        except Exception:
            traceback.print_exc()
    feed = [m for m in (d.get("spider_feed") or []) if m.get("date", "") >= str((t - pd.Timedelta(days=2)).date())][-40:]
    lat = sorted(x for x in lat if x >= 0)
    out = {"time": t.strftime("%H:%M:%S"), "owner": SP.OWNER, "regime": C.get("regime"), "md": C.get("md"), "prot": C.get("prot"), "acts": acts,
           "no_trade": C.get("no_trade"), "nifty_pct": MARKET.get("nifty_pct") or 0, "crash": cr, "sectors_top": srt,
           "bestset": _best, "flowset": _flow, "rjack": cur.get("rjack"), "silver": silver, "coach": {"good": good, "avoid": avoid}, "commodity": com, "record": spider_record(d, allc, tri), "elite": sorted(elite.values(), key=lambda v: (not v["pinned"], -(v["win"] or 0))),
           "cands": cands[:30], "lists": {"top_ce": ce, "top_pe": pe, "early": early[:12], "reversal": rev[:10], "inst": inst[:10], "holding": hold,
                                          "jackpot": jack[:10]},
           "events": events, "event_note": SP.EVENT_NOTE, "feed": list(reversed(feed)),
           "engines": [{"name": a, "src": b, "status": c} for a, b, c in SP.ENGINES],
           "registry": {"modules": sorted({CH.sid(c) for c in (d.get("calls") or {}).values() if c.get("date", "") >= str((t - pd.Timedelta(days=30)).date())}),
                        "signals_now": len(sig), "kinds": {k: sum(1 for x in sig if x["kind"] == k) for k in ("call", "alert", "watch")}},
           "latency": {"data_age_s": C.get("data_age"), "cycle_ms": round((time.time() - t0) * 1000), "signal_to_call_s": lat[len(lat) // 2] if lat else None,
                       "note": "data age = seconds since the last NIFTY tick · signal→call = median delay from the candle signal to the call today · Angel / Render limits apply"},
           "rule": "Score = setup quality (NOT a win %) · Risk Guardian decides · auto-execution OFF · மனன் makes the final call"}
    try:
        out["sugg"] = spider_suggest(t, C, d)
    except Exception:
        traceback.print_exc()
        out["sugg"] = None
    SPD.update(t=time.time(), d=out, day=day, started=t0)
    return out


def _track_prem(items, hm, trail=False):
    """v179 shared option-premium tracker (Spider suggestions · Chief alt-strike calls · pattern jackpots): SL · T1 (SL → entry) · T2 · 15:20 NSE exit.
    v198 trail=True (Spider calls): T1 → SL to entry · T2 → SL to T1 and keep running · T3 → exit."""
    opn = [x for x in items if x.get("status") in (("OPEN", "T1 HIT", "T2 HIT") if trail else ("OPEN", "T1 HIT")) and x.get("token")]
    if not opn:
        return False
    try:
        q = {str(x["token"]): {"ltp": _observed(x.get("exch"), x["token"])} for x in opn}
        missing = [(x.get("exch"), str(x["token"])) for x in opn if not q[str(x["token"])]["ltp"]]
        if missing:
            older = opt_quotes(missing, ttl=8, force=any(ex == "MCX" for ex, _ in missing))
            q.update({tk: val for tk, val in older.items() if time.time() - (OQC.get(tk) or (0,))[0] <= 15})
    except Exception:
        q = {}
    ch = False
    for x in opn:
        lt = (q.get(str(x["token"])) or {}).get("ltp")
        if not lt:
            continue
        x["ltp"] = lt
        x["hi"] = max(x.get("hi") or lt, lt)
        T = x.get("targets") or []
        x["pnl"] = round((lt - float(x["entry"])) * float(x.get("lot") or 1))
        st0 = x["status"]
        if lt <= float(x["sl"]):                       # v194: simulated stop-order fill = stop − 2 % slippage (a slower poll ≠ a worse fill);
            fill = max(lt, round(float(x["sl"]) * 0.98, 2))      # a real gap beyond that is kept as the gap price
            x["status"], x["exit"] = ({"T1 HIT": "T1 then SL→entry", "T2 HIT": "T2 then SL→T1"}.get(st0, "SL HIT")), fill   # v205: unknown → plain SL
            x["fill_note"] = "stop order fill (sim, 2 % slippage)" if fill > lt else "gap beyond stop"
        elif trail and len(T) > 2 and lt >= T[2]:
            x["status"], x["exit"] = "T3 DONE", lt
        elif trail and len(T) > 1 and lt >= T[1] and st0 in ("OPEN", "T1 HIT"):
            x["status"], x["sl"] = "T2 HIT", T[0]                  # v198: T2 → SL to T1 (profit locked), keep running for T3
            x["t2_time"] = hm
        elif trail and st0 == "T2 HIT" and (x.get("exch") or "") != "MCX" and x.get("seg") != "MCX" and hm >= "15:20":
            x["status"], x["exit"] = "EXIT 15:20", lt
        elif not trail and len(T) > 1 and lt >= T[1]:
            x["status"], x["exit"] = "T2 HIT", lt
        elif T and lt >= T[0] and st0 == "OPEN":
            x["status"] = "T1 HIT"
            x["sl"] = x["entry"]
            if trail and len(T) > 1 and lt >= T[1]:
                x["status"], x["sl"] = "T2 HIT", T[0]
        elif (x.get("exch") or "") != "MCX" and x.get("seg") != "MCX" and hm >= "15:20":
            x["status"], x["exit"] = "EXIT 15:20", lt
        if x["status"] != st0:
            x["closed"] = hm
            if x.get("exit") is not None:
                x["pnl"] = round((float(x["exit"]) - float(x["entry"])) * float(x.get("lot") or 1))
                x["cost"] = 60                             # ≈ brokerage + taxes, 1 lot round trip
                x["pnl_net"] = x["pnl"] - 60
            if x["status"] == "T1 HIT":
                x["t1_time"] = hm
            if x["status"] in ("T1 HIT", "T2 HIT"):           # still running — no exit / closed time yet
                x.pop("closed", None)
            ch = True
    return ch


SUG = {"day": None, "list": [], "slot": None, "qt": 0}
SUG_CFG = {"per_slot": 1, "day_max": 3, "min_score": 65, "min_score_elite": 55, "max_age": 45, "max_run": 3.0, "big_risk": 0, "confirm_s": 300, "min_t1": 1000}
# v180: big-lot fallback OFF (both BIG-LOT calls on 08-Dec lost) · premium must not have run > 3 % · 2-step confirmation + chart check


SPIDER_STOP = False                                   # v189: owner — Spider keeps calling after SLs (warning only)


def _spider_paused(fam):
    return _spider_pause_note(fam) if SPIDER_STOP else None


def _spider_pause_note(fam):
    """v181 loss guard: a Spider call family stops for the day after 2 stop-losses today, and ALL new Spider calls stop once today's
    closed Spider P/L is ≤ −₹3,000 (1 lot each). Protects the account on a bad day; it starts fresh tomorrow."""
    day = str(now_ist().date())
    L = {"jackpot": [x for x in PJ.get("list") or [] if x.get("date") == day],
         "suggest": [x for x in SUG.get("list") or [] if x.get("date") == day]}
    sl = lambda xs: sum(1 for x in xs if str(x.get("status", "")).startswith("SL") or "then SL" in str(x.get("status", "")))
    if sl(L.get(fam, [])) >= 2:
        return f"{fam}: 2 stop-losses today — paused till tomorrow"
    tot = sum((x.get("pnl") or 0) for xs in L.values() for x in xs if x.get("status") not in ("OPEN", "T1 HIT", "NO OPTION"))
    if tot <= -3000:
        return f"today's Spider P/L ₹{tot:,} ≤ −₹3,000 — no new Spider calls today"
    return None


SCK = {}


import queue as _queue
CHART_QUEUE = _queue.Queue(maxsize=48)
CHART_PENDING = set()
CHART_RETRY = {}


def chart_worker():
    while True:
        sym, slot = CHART_QUEUE.get()
        try:
            now = FF.clock()
            if slot != now.floor("5min") or get_angel().paused("candle"):
                continue
            inst = load_inst(ROOT / "data" / "cache")
            with get_angel().priority():
                if sym in WT_IDX:
                    df = _smc_frame(get_angel(), inst, sym, now)
                else:
                    df = _wt_frame(sym, now, inst, ttl=0)
            if FF.closed(df, FF.clock()) is not None:
                WT["frames"][sym] = time.time(), df
                for side in ("CE", "PE"):
                    SCK.pop((sym, side), None)
        except Exception:
            traceback.print_exc()
        finally:
            CHART_RETRY[sym, slot] = time.time()
            for k in list(CHART_RETRY):
                if k[1] != slot:
                    CHART_RETRY.pop(k,None)
            CHART_PENDING.discard(sym)
            CHART_QUEUE.task_done()


def spider_chart(sym, side, ttl=60):
    from krt import spider as SP
    now = FF.clock()
    slot = now.floor("5min")
    k = (sym, side)
    hit = SCK.get(k)
    if hit and len(hit) > 2 and hit[2] == slot and time.time() - hit[0] < (ttl if hit[1].get("n") else 4):
        return hit[1]
    df = FF.closed((WT["frames"].get(sym) or (0, None))[1], now)
    if df is None:
        df = FF.closed((SMCC.get(sym) or (0, None))[1], now)
    try:
        if df is None and sym in WT_MCX:
            from krt import commodity as CM
            df = FF.closed((CM.FR.get(sym) or (0,{}))[1].get("5M"), now)
        if df is None and sym in WT_IDX:
            df = FF.closed(_tri_d5(sym, now), now)
        if df is None and angel_configured():
            from krt.fastfeed import frame
            df = FF.closed(frame(sym, now), now)
        if (df is None and sym and sym not in CHART_PENDING and time.time() - CHART_RETRY.get((sym, slot), 0) > 15
                and angel_configured() and not get_angel().paused("candle")):
            CHART_PENDING.add(sym)
            try:
                CHART_QUEUE.put_nowait((sym, slot))
            except _queue.Full:
                CHART_PENDING.discard(sym)
        r = SP.chart_check(df, side)
    except Exception as e:
        r = {"verdict": "NO DATA", "ok": 0, "n": 0, "checks": [], "text": f"chart error {str(e)[:60]}"}
    SCK[k] = (time.time(), r, slot)
    return r


def spider_suggest(t, C, d):
    """🕸 v177 SUGGESTED CALLS — every 5 minutes the best open setup(s) that still pass the Risk Guardian (₹2,500 incl. costs, R:R),
    using a further-OTM strike on the SAME chart stop when the original strike is too big. Looser than V3 ACTIONABLE (strategy
    qualification / 15-min freshness not required) → labelled 🟠 SUGGESTED (paper / small). Every suggestion is logged with date + time
    and tracked on the live option price (T1 / T2 / SL / 3:20 PM exit)."""
    from krt.calls import STORE as _S, CALLS_LOCK as _CL
    day = str(t.date())
    if SUG["day"] != day:
        SUG.update(day=day, list=[x for x in (d.get("spider_sugg") or []) if x.get("date") == day], slot=None)
    hm = t.strftime("%H:%M")
    slot = f"{hm[:3]}{int(hm[3:]) // 5 * 5:02d}"
    mo = market_open(t)
    changed = False
    if slot != SUG["slot"]:
        SUG.update(slot=slot, n_slot=0)
    SUG["paused"] = _spider_paused("suggest")
    if (mo and hm >= "09:30" or "09:30" <= hm <= "23:25") and not SUG["paused"]:
        from krt import spider as SP
        have = {(x["symbol"], x["side"]) for x in SUG["list"]}
        calls_by = d.get("calls") or {}
        elite = SPD.get("elite") or {}
        soft = ("late", "not qualified", "score", "hidden", "premium already", "strategy has no record", "planned risk", "R:R")
        SUG["why_none"] = {}
        for x in C.get("cands") or []:
            if SUG.get("n_slot", 0) >= SUG_CFG["per_slot"] or len(SUG["list"]) >= SUG_CFG["day_max"]:
                break
            if x.get("taken") or (x["symbol"], x["side"]) in have:
                continue
            source_call = calls_by.get(x["id"]) or {}
            if (source_call.get("desk") or {}).get("verdict") == "SKIP" or source_call.get("shadow") or source_call.get("status") != "OPEN":
                continue
            if spider_guard(d, day, hm, x.get("seg") == "MCX"):
                SUG["why_none"]["capital guard"] = SUG["why_none"].get("capital guard",0) + 1
                continue
            rule = SP.wl_rule(source_call)
            is_el = bool(rule and not (elite.get(rule["label"]) or {}).get("review"))
            current = _observed(x.get("exch"), x.get("token"))
            if not current:
                SUG["why_none"]["quote wait"] = SUG["why_none"].get("quote wait",0) + 1
                continue
            x = dict(x, ltp=current)
            if not is_el:                              # v182: Spider suggests ONLY from மனன்'s 7 strategies
                SUG["why_none"]["not eligible"] = SUG["why_none"].get("not eligible", 0) + 1
                continue
            if x["score"]["score"] < (SUG_CFG["min_score_elite"] if is_el else SUG_CFG["min_score"]):
                SUG["why_none"]["score"] = SUG["why_none"].get("score", 0) + 1
                continue
            if x["seg"] != "MCX" and not mo:
                continue
            hard = [r for r in x.get("reasons") or [] if not r.startswith(soft)]
            if hard:
                SUG["why_none"]["blocked"] = SUG["why_none"].get("blocked", 0) + 1
                continue
            try:
                age = (pd.Timestamp(t).tz_localize(None) - pd.Timestamp(f"{day} {str(x.get('time'))[:5]}")).total_seconds() / 60
                run = (float(x.get("ltp") or x["entry"]) / float(x["entry"]) - 1) * 100
            except Exception:
                continue
            if age > SUG_CFG["max_age"] or run > SUG_CFG["max_run"] or run < -3:
                SUG["why_none"]["late"] = SUG["why_none"].get("late", 0) + 1
                continue
            # v180: analyse TWICE before calling — seen once, re-checked ≥ 5 min later: premium held (≥ 98 % of the first look) and the
            # 5-min chart CONFIRMS the side (VWAP · EMA-21 · EMA 9/21 · RSI · breakout · volume · 15-min trend, ≥ 5 of 7)
            ck = spider_chart(x["symbol"], x["side"])
            pend = SUG.setdefault("pend", {})
            p0 = pend.get(x["id"])
            ltp_now = float(x.get("ltp") or x["entry"])
            if not p0:
                pend[x["id"]] = {"t": time.time(), "ltp": ltp_now, "ck": ck["verdict"]}
                SUG["why_none"]["1st look"] = SUG["why_none"].get("1st look", 0) + 1
                continue
            if time.time() - p0["t"] < SUG_CFG["confirm_s"]:
                SUG["why_none"]["1st look"] = SUG["why_none"].get("1st look", 0) + 1
                continue
            if ltp_now < p0["ltp"] * 0.98:
                SUG["why_none"]["premium fell"] = SUG["why_none"].get("premium fell", 0) + 1
                continue
            if ck["verdict"] != "CONFIRMED":
                SUG["why_none"]["chart not confirmed"] = SUG["why_none"].get("chart not confirmed", 0) + 1
                continue
            plan = None
            g, T, rp = SP.sug_plan(x["entry"], x["sl"], x["lot"], x["targets"], x.get("exch"), (calls_by.get(x["id"]) or {}).get("spread_pct"), x.get("expiry"), t)
            if g and g["ok"]:
                plan = {"strike": x["strike"], "entry": x["entry"], "sl": x["sl"], "targets": T, "lot": x["lot"], "token": x["token"], "exch": x["exch"],
                        "expiry": x["expiry"], "contract": x.get("contract"), "risk": g["risk"], "rr2": g["rr2"], "replanned": rp, "how": "original strike"}
            elif g and all(r.startswith("planned risk") for r in g["reasons"]):
                SUG["why_none"]["risk"] = SUG["why_none"].get("risk", 0) + 1
            else:
                SUG["why_none"]["plan"] = SUG["why_none"].get("plan", 0) + 1
            if plan and plan.get("targets") and (plan["targets"][0] - plan["entry"]) * (plan.get("lot") or 0) < SUG_CFG.get("min_t1", 1000):
                SUG["why_none"]["T1 < ₹1,000"] = SUG["why_none"].get("T1 < ₹1,000", 0) + 1     # v188: worth taking only if T1 pays ≥ ₹1,000 / lot
                plan = None
            if not plan:
                continue
            if plan.get("big") or not plan.get("lot") or plan.get("risk", 9999) > 2500:
                continue
            if str(plan["token"]) != str(x.get("token")):
                # An unobserved alternative must never pass on another strike's confirmation.
                continue
            if not (0 < plan["sl"] < current < plan["targets"][0]):
                continue
            gate, targets, revised = SP.sug_plan(current, plan["sl"], plan["lot"], plan["targets"], plan["exch"],
                                                   source_call.get("spread_pct"), plan.get("expiry"), t)
            if not gate or not gate["ok"] or gate["risk"] > 2500 or (targets[0]-current)*plan["lot"] < SUG_CFG["min_t1"]:
                continue
            plan.update(entry=current, targets=targets, risk=gate["risk"], rr2=gate["rr2"])
            sg = {"id": f"{day}|{x['symbol']}|{x['side']}|{slot}", "date": day, "time": hm, "symbol": x["symbol"], "side": x["side"], "seg": x["seg"],
                  "source": x["source"], "score": x["score"]["score"], "agree": x.get("agree") or [], "call_time": x.get("time"), "elite": is_el,
                  "why": [r for r in x["reasons"]][:3], "chart": ck.get("text"), "chart_ok": ck.get("ok"), **plan, "sl0": plan["sl"], "status": "OPEN", "ltp": plan["entry"], "pnl": 0, "hi": plan["entry"]}
            SUG["list"].append(sg)
            have.add((x["symbol"], x["side"]))
            SUG["n_slot"] = SUG.get("n_slot", 0) + 1
            changed = True
            try:
                from krt.notify import both as _nb
                _nb(f"🕸 SUGGESTED (paper / small) · 🕒 {hm}\nBUY {sg['symbol']} {sg['strike']:g} {sg['side']} · Entry ₹{sg['entry']} · SL ₹{sg['sl']} · "
                    f"T ₹{' / ₹'.join(str(v) for v in (sg['targets'] or [])[:3])}\n1-lot risk ₹{sg['risk']:,} · score {sg['score']} (quality, not win %) · {sg['source']}\n📊 {sg.get('chart') or ''}",
                    f"sug|{sg['id']}", False)
            except Exception:
                pass
            break
    # live tracking on the option premium
    if time.time() - SUG["qt"] > 8:
        SUG["qt"] = time.time()
        changed = _track_prem(SUG["list"], hm) or changed
    if changed:
        try:
            with _CL:
                dd = _S.load()
                dd["spider_sugg"] = [x for x in (dd.get("spider_sugg") or []) if x.get("date") != day and x.get("date", "") >= str((t - pd.Timedelta(days=45)).date())] + SUG["list"]
                _S.dirty = True
        except Exception:
            traceback.print_exc()
    hist = [x for x in (d.get("spider_sugg") or []) if x.get("date") != day][-80:]
    done = [x for x in hist + SUG["list"] if x["status"] not in ("OPEN", "T1 HIT")]
    return {"today": list(reversed(SUG["list"])), "history": list(reversed(hist))[:60], "slot": SUG["slot"],
            "record": {"n": len(done), "wins": sum(1 for x in done if (x.get("pnl") or 0) > 0), "net": round(sum(x.get("pnl") or 0 for x in done))},
            "why_none": SUG.get("why_none") or {}, "paused": SUG.get("paused"),
            "rule": "every 5 min · 2-step: seen once, re-checked ≥ 5 min later (premium held ≥ 98 % + 5-min chart CONFIRMED ≥ 5 of 7: VWAP · EMA-21 · "
                    "EMA 9/21 · RSI · breakout · volume · 15-min trend) · eligible High-win source calls only · score ≥ 55 · ≤ 45 min old · premium ≤ +3 % over entry · "
                    "Risk Guardian ₹2,500 incl. costs · R:R ≥ 1.5 · confirmed strike only · one active · max 3 per day across Spider · "
                    "🟠 SUGGESTED = paper / small — ✅ ACTIONABLE (Chief) is the stricter one"}


def spider_tick():
    try:
        s = SPD.get("d") or {}
        return {"bestset": s.get("bestset"), "flowset": s.get("flowset"), "silver": [{k: x.get(k) for k in ("id", "symbol", "strike", "side", "entry", "sl", "ltp", "time", "state", "advice", "source")}
                           for x in (s.get("silver") or [])[:6]],
                "feed": s["feed"][:3], "regime": (s.get("regime") or {}).get("txt"), "n_ce": len(s["lists"]["top_ce"]), "n_pe": len(s["lists"]["top_pe"]),
                "sugg": [{k: x.get(k) for k in ("id", "symbol", "strike", "side", "entry", "sl", "time", "status")} for x in ((s.get("sugg") or {}).get("today") or [])[:4]]}
    except Exception:
        return None


def v3_audit():
    """realistic audit (10-min cache): scanner vs shown vs hidden vs yellow vs V3 · after costs · gaps · duplicates · strategy table · challengers."""
    from krt import chief as CH
    from krt.calls import STORE as _S
    if CHF["aud"][1] and time.time() - CHF["aud"][0] < 600:
        return CHF["aud"][1]
    d = _S.load()
    calls = list((d.get("calls") or {}).values())
    day = str(now_ist().date())
    A = CH.audit(calls, [y.get("id") for y in (d.get("yellow") or [])], [x.get("id") for x in (d.get("chief") or [])],
                 d0=str((now_ist() - pd.Timedelta(days=30)).date()))
    tab = CH.strategy_table(calls, day)
    A["table"] = sorted(tab.values(), key=lambda r: -r["all"]["net"])
    A["challengers"] = CH.challenger_report(calls, d.get("chief_approved") or {})
    A["sugg"] = list(reversed(d.get("spider_sugg") or []))[:80]            # v177 🕸 suggested calls with date + time + result
    A["chief_calls"] = list(reversed(d.get("chief") or []))[:40]
    # v179: every call family that Spider / Chief / Patterns GAVE you, scored the same way (1 lot, after costs)
    d0 = str((now_ist() - pd.Timedelta(days=30)).date())

    def _ps(rows):
        out = []
        for x in rows:
            if x.get("date", "") < d0 or x.get("status") in ("OPEN", "T1 HIT", None, "NO OPTION") or x.get("pnl") is None and x.get("pnl_lot") is None:
                continue
            out.append({"entry": x.get("entry"), "sl": x.get("sl0") or x.get("sl"), "lot": x.get("lot"), "exch": x.get("exch"), "exit": x.get("exit") or x.get("ltp"),
                        "pnl_lot": x.get("pnl") if x.get("pnl") is not None else x.get("pnl_lot")})
        return CH.stats(out)
    by_id = {c.get("id"): c for c in calls}
    chief_rows = [dict(x, pnl_lot=(x.get("pnl") if x.get("alt") else (by_id.get(x.get("id")) or {}).get("pnl_lot")),
                       status=(x.get("status") if x.get("alt") else (by_id.get(x.get("id")) or {}).get("status"))) for x in (d.get("chief") or [])]
    sil = []
    for r in d.get("spider_silver") or []:
        c = by_id.get(r.get("id")) if r.get("src") == "calls" else next((y for y in (d.get("trident") or []) if y.get("id") == r.get("id")), None)
        if c:
            sil.append(dict(r, status=c.get("status"), pnl=c.get("pnl_lot") if r.get("src") == "calls" else c.get("pnl"), exit=c.get("exit"), lot=c.get("lot")))
    A["groups"]["🧭 V3 Chief actionable"] = _ps(chief_rows)
    A["groups"]["🕸 Spider suggested"] = _ps(d.get("spider_sugg") or [])
    A["groups"]["🥈 High-win (silver) calls"] = _ps(sil)
    A["groups"]["🎰 Pattern jackpots"] = _ps(d.get("pat_jackpot") or [])
    A["jackpots"] = list(reversed(d.get("pat_jackpot") or []))[:40]
    A["time"] = now_ist().strftime("%Y-%m-%d %H:%M")
    CHF["aud"] = (time.time(), A)
    return A


def master_dir():
    """🧭 v165 ONE market direction for every box (was: prediction DOWN · Market Brain 'UP more likely' · Combined MIXED · AI pick …).
    NIFTY day % ≥ 0.4 → that side; the crash-radar TURN (profit booking / short covering) overrides; otherwise MIXED = no index trade."""
    try:
        from krt import crash as _C
        p_ = (TICK["items"].get("NIFTY") or {}).get("pct")
        tu = _C.TURN if (_C.TURN or {}).get("date") == str(now_ist().date()) else {}
        if tu.get("side"):
            d_ = tu["side"]
            why = f"day turned {'down (profit booking)' if d_ == 'DOWN' else 'up (short covering)'}"
        elif p_ is not None and abs(float(p_)) >= 0.4:
            d_ = "UP" if float(p_) > 0 else "DOWN"
            why = f"NIFTY {float(p_):+.2f}% today"
        else:
            d_, why = "MIXED", f"NIFTY {float(p_ or 0):+.2f}% — no clear side"
        return {"dir": d_, "why": why, "side": {"UP": "CE", "DOWN": "PE"}.get(d_)}
    except Exception:
        return {"dir": "MIXED", "why": "no data", "side": None}


def _interactive():
    """v162: Angel calls in this block skip background priority / queue waits (chart clicks, search)."""
    import contextlib
    try:
        ag = get_angel()
        return ag.interactive() if hasattr(ag, "interactive") else contextlib.nullcontext()
    except Exception:
        return contextlib.nullcontext()


def optchart_api(token, exch, tf):
    tf = "5" if tf == "60" else tf
    """📈 v156 strike chart: the OPTION's own premium candles (1 / 5 / 15 min) + live quote — for the pro position chart."""
    token, exch = str(token or "").strip(), str(exch or "NFO").upper().strip()
    tf = tf if tf in ("1", "5", "15") else "5"
    if not token.isdigit():
        return {"ok": False, "msg": "no option token"}
    k = f"{exch}|{token}|{tf}"
    if k in OPCC and time.time() - OPCC[k][0] < 15:
        return OPCC[k][1]
    if not angel_configured():
        return {"ok": False, "msg": "broker data not configured"}
    iv = {"1": "ONE_MINUTE", "5": "FIVE_MINUTE", "15": "FIFTEEN_MINUTE"}[tf]
    t0 = now_ist().tz_localize(None)
    df = _opt_p5(exch, token, t0) if tf == "5" else get_angel().candles(exch, token, iv, t0 - pd.Timedelta(days=5 if tf != "1" else 3), t0)
    if df is None or not len(df):
        out = {"ok": False, "msg": "no candles for this strike yet (illiquid or not traded today)"}
        OPCC[k] = (time.time(), out)
        return out
    days = sorted(set(df.index.date))
    df = df[df.index.date >= days[-1 if tf == "1" else max(0, len(days) - 2)]]
    q = opt_quotes([(exch, token)]).get(token) or {}
    from krt import commodity as CM
    opened = CM.mcx_open(t0) if exch=="MCX" else market_open(t0)
    out = {"ok": True, "market_open":opened, "tf": tf, "exch": exch, "token": token, "time": now_ist().strftime("%H:%M:%S"), "source": "Angel One",
           "candles": [[i.strftime("%Y-%m-%d %H:%M"), round(float(r["open"]), 2), round(float(r["high"]), 2), round(float(r["low"]), 2),
                        round(float(r["close"]), 2), int(r["volume"]) if "volume" in df.columns and pd.notna(r["volume"]) else 0] for i, r in df.iterrows()],
           "ltp": q.get("ltp"), "bid": q.get("bid"), "ask": q.get("ask"), "oi": q.get("oi"), "vol": q.get("vol")}
    OPCC[k] = (time.time(), out)
    if len(OPCC) > 200:
        OPCC.clear()
    return out


SCX = {"ul": {}, "oi": {}, "oi_day": None, "watch": {}, "alerts": [], "an": {}, "p5": {}}
SC_DAYS = 8          # v161: 12 → 8 calendar days of 5-min history (≈5–6 sessions) — enough for levels, much faster to fetch


def _opt_p5(exch, token, t0):
    """v161: the strike's 5-min candles, cached 20 s — the quick chart and the analysis share ONE broker fetch."""
    k = f"{exch}|{token}"
    hit = SCX["p5"].get(k)
    if hit and time.time() - hit[0] < 20:
        return hit[1]
    df = get_angel().candles(exch, token, "FIVE_MINUTE", t0 - pd.Timedelta(days=SC_DAYS), t0)
    if df is not None and len(df):
        SCX["p5"][k] = (time.time(), df)
        if len(SCX["p5"]) > 60:
            SCX["p5"].clear()
    return df


def _ul_frame(sym, t0):
    """underlying 5-min (≈12 days) for the strike engine — index / MCX future / NSE stock (60 s cache)."""
    from krt.instruments import INDEX_SPOT
    sym = str(sym or "").upper()
    hit = SCX["ul"].get(sym)
    if hit and time.time() - hit[0] < 60:
        return hit[1]
    inst = load_inst(ROOT / "data" / "cache")
    if sym in INDEX_SPOT:
        ex, tok = INDEX_SPOT[sym]
    elif (inst.get("mcx_fut") or {}).get(sym):
        ex, tok = "MCX", inst["mcx_fut"][sym][0]
    else:
        ex, tok = "NSE", (inst.get("eq") or {}).get(sym)
    if not tok:
        return None
    df = get_angel().candles(ex, tok, "FIVE_MINUTE", t0 - pd.Timedelta(days=SC_DAYS), t0)
    if df is not None and len(df):
        SCX["ul"][sym] = (time.time(), df)
        if len(SCX["ul"]) > 40:
            SCX["ul"].clear()
    return df


PAC = {"bt": {}, "store": None}
PA_FILE = ROOT / "data" / "cache" / "pa_stats.json"


def _pa_store():
    if PAC["store"] is None:
        try:
            PAC["store"] = json.loads(PA_FILE.read_text())
        except Exception:
            PAC["store"] = {}
    return PAC["store"]


def pa_summary():
    """every A / B setup ever replayed on any symbol the user opened (unique by symbol + time) → honest T1-before-SL rate + avg R."""
    st = _pa_store()
    out = {}
    for g in ("A", "B"):
        r = [v for v in st.values() if v.get("grade") == g]
        done = [v for v in r if v.get("out") in ("T1", "SL")]
        out[g] = {"n": len(r), "t1": sum(1 for v in done if v["out"] == "T1"), "sl": sum(1 for v in done if v["out"] == "SL"),
                  "win": round(sum(1 for v in done if v["out"] == "T1") / len(done) * 100) if done else None,
                  "exp_r": round(sum(v.get("r") or 0 for v in r) / len(r), 2) if r else None,
                  "syms": len({k.split("|")[0] for k, v in st.items() if v.get("grade") == g})}
    return out


def pa_for(sym, d5):
    """📏 v172: price-action levels + setup grade for any chart, plus the walk-forward record (this symbol + all symbols so far)."""
    from krt import pa_levels as PA
    if d5 is None or len(d5) < 60:
        return None
    try:
        a = PA.analyze(d5)
        if not a:
            return None
        k = str(sym or "?").upper()
        hit = PAC["bt"].get(k)
        if not hit or time.time() - hit[0] > 900:
            bt = PA.backtest(d5)
            st = _pa_store()
            for x in bt.pop("rows_all", []):
                if x["out"] != "OPEN" or x["t"][:10] < str(now_ist().date()):
                    st[f"{k}|{x['t']}|{x['side']}"] = {kk: x[kk] for kk in ("grade", "out", "r", "side", "name")}
            if len(st) > 6000:
                for kk in sorted(st, key=lambda z: z.split("|")[1])[:len(st) - 6000]:
                    st.pop(kk, None)
            try:
                PA_FILE.parent.mkdir(parents=True, exist_ok=True)
                PA_FILE.write_text(json.dumps(st))
            except Exception:
                pass
            hit = PAC["bt"][k] = (time.time(), bt)
            if len(PAC["bt"]) > 200:
                PAC["bt"].clear()
        a["bt"] = hit[1]
        a["bt_all"] = pa_summary()
        return a
    except Exception:
        traceback.print_exc()
        return None


def strike_analysis(token, exch, tf, sym=None, side="CE", lot=None, strike=None, expiry=None, call=None):
    """📈 v157 Smart Strike Chart Intelligence (V3.0): display candles + quote + the full evidence-based analysis."""
    from krt import strikechart as SC
    from krt.calls import STORE as _S
    token, exch = str(token or "").strip(), str(exch or "NFO").upper()
    if not token.isdigit():
        return {"ok": False, "msg": "no option token"}
    key = f"{exch}|{token}|{tf}|{json.dumps(call, sort_keys=True, default=str)[:200]}"
    hit = SCX["an"].get(key)
    if hit and time.time() - hit[0] < 15:
        return hit[1]
    if not angel_configured():
        return {"ok": False, "msg": "broker data not configured"}
    t = now_ist()
    t0 = t.tz_localize(None)
    mcx = exch == "MCX"
    mo = (t.weekday() < 5 and "09:00" <= t.strftime("%H:%M") <= "23:55") if mcx else market_open(t)
    p5 = _opt_p5(exch, token, t0)
    if p5 is None or not len(p5):
        out = {"ok": False, "msg": "no candles for this strike yet (illiquid or not traded)"}
        SCX["an"][key] = (time.time(), out)
        return out
    p1 = None
    if tf == "1":
        try:
            p1 = get_angel().candles(exch, token, "ONE_MINUTE", t0 - pd.Timedelta(days=3), t0)
        except Exception:
            p1 = None
    q = opt_quotes([(exch, token)]).get(token) or {}
    day = str(t0.date())
    if SCX["oi_day"] != day:
        SCX["oi"], SCX["oi_day"] = {}, day
    if q.get("oi") and q.get("ltp") and mo:
        SCX["oi"].setdefault(token, {"oi": float(q["oi"]), "ltp": float(q["ltp"]), "t": t0.strftime("%H:%M")})
    u5 = None
    if sym:
        try:
            u5 = _ul_frame(sym, t0)
        except Exception:
            u5 = None
    log = (_S.load().get("strike_log") or [])
    cal = SC.calib_table(log)
    A = SC.analyze(p5, p1, u5, side or "CE", tf if tf in ("1", "5", "15") else "5", lot=lot, call=call, quote=q, now=t0, market_open=mo,
                   close_hm="23:50" if mcx else "15:25", strike=strike, expiry=expiry, oi_first=SCX["oi"].get(token), calib=cal)
    if tf == "1" and p1 is not None and len(p1):
        disp = p1[p1.index.date >= p1.index[-1].date()]
    elif tf == "60":
        from krt.trident import resample as _rs
        disp = _rs(p5, "60min").tail(70)
    elif tf == "15":
        from krt.trident import resample as _rs
        r15 = _rs(p5, "15min")
        disp = r15[r15.index.date >= sorted(set(r15.index.date))[max(0, len(set(r15.index.date)) - 3)]]
    else:
        ds = sorted(set(p5.index.date))
        disp = p5[p5.index.date >= ds[max(0, len(ds) - 2)]]
    from krt import commodity as CM
    opened = CM.mcx_open(t0) if exch=="MCX" else market_open(t0)
    out = {"ok": True, "market_open":opened, "tf": tf, "exch": exch, "token": token, "time": t.strftime("%H:%M:%S"), "source": "Angel One", "market_open": mo,
           "candles": [[i.strftime("%Y-%m-%d %H:%M"), round(float(r["open"]), 2), round(float(r["high"]), 2), round(float(r["low"]), 2),
                        round(float(r["close"]), 2), int(r["volume"]) if "volume" in disp.columns and pd.notna(r["volume"]) else 0] for i, r in disp.iterrows()],
           "ltp": q.get("ltp"), "bid": q.get("bid"), "ask": q.get("ask"), "oi": q.get("oi"), "vol": q.get("vol"), "an": A, "calib": cal,
           "alerts": [a for a in SCX["alerts"] if a.get("token") == token][:8]}
    try:
        out["pa"] = pa_for(sym, u5) if u5 is not None else None      # v172 📏 underlying levels → drawn on the premium chart via delta
        if out["pa"]:
            out["pa"]["ul_px"] = float(u5["close"].iloc[-1])
            out["pa"]["delta"] = (A.get("greeks") or {}).get("delta") if isinstance(A, dict) else None
    except Exception:
        out["pa"] = None
    SCX["an"][key] = (time.time(), out)
    if len(SCX["an"]) > 120:
        SCX["an"].clear()
    return out


def strike_watch_tick():
    """🔔 every 5 min in market hours: run the engine on up to 6 open calls' strikes → alert only on a MEANINGFUL status change;
    log breakout predictions and later score them (calibration). Paper / alerts only — never places an order."""
    from krt.calls import STORE as _S, CALLS_LOCK as _CL, OPEN as _OP, PROVEN
    from krt import strikechart as SC
    from krt.notify import both as _b
    t = now_ist()
    day = str(t.date())
    with _CL:
        calls = [dict(c) for c in (_S.load().get("calls") or {}).values() if c.get("date") == day and c.get("status") in _OP
                 and c.get("token") and c.get("kind") != "PICK" and not c.get("hits") and not c.get("shadow")]
    star = {k for k, v in (PROVEN.get("tiers") or {}).items() if v.get("tier") == "STAR"}
    calls.sort(key=lambda c: (bool(c.get("shadow")), c.get("source") not in star, str(c.get("time") or "")), reverse=False)
    calls = calls[:6]
    for c in calls:
        try:
            r = strike_analysis(c["token"], c.get("exch") or "NFO", "5", c.get("symbol"), c.get("side"), c.get("lot"), c.get("strike"), c.get("expiry"),
                                {"entry": c.get("entry"), "sl": c.get("sl"), "targets": c.get("targets"), "time": f"{c['date']} {str(c.get('time'))[:5]}"})
        except Exception:
            traceback.print_exc()
            continue
        A = (r or {}).get("an") or {}
        if not A.get("ok") or not A.get("signals_on"):
            continue
        prev = SCX["watch"].get(c["id"]) or {}
        cur = {"status": A["status"], "ladder": (A.get("jackpot") or {}).get("ladder"), "traps": tuple(A.get("traps") or []),
               "call": ((A.get("call") or {}).get("status"))}
        msgs = []
        if cur["status"] != prev.get("status") and cur["status"] in ("BREAKOUT CONFIRMED", "BREAKDOWN CONFIRMED", "JACKPOT DETECTED",
                                                                     "SUPPORT REVERSAL CONFIRMED", "RESISTANCE TESTING", "SKIP"):
            why = "; ".join((A.get("reasons") or []) + (A.get("warn") or [])[:1]) or cur["status"].lower()
            msgs.append((cur["status"], why))
        for tr in cur["traps"]:
            if tr not in (prev.get("traps") or ()):
                msgs.append((tr, "trap / rejection check on the strike chart"))
        if cur["ladder"] in ("WATCH", "TARGET HIT", "INVALIDATED") and cur["ladder"] != prev.get("ladder"):
            msgs.append(({"WATCH": "EARLY JACKPOT WATCH"}.get(cur["ladder"], cur["ladder"]), "jackpot ladder changed"))
        if cur["call"] and cur["call"] != prev.get("call") and prev:
            msgs.append((f"CALL {cur['call']}", "original call plan status"))
        SCX["watch"][c["id"]] = cur
        if not prev:
            continue                                           # first look only sets the baseline (no duplicate burst)
        for st, why in msgs[:3]:
            txt = (f"📈 {st} · {c['symbol']} {c.get('strike')} {c.get('side')} · exp {c.get('expiry')}\nPremium ₹{A.get('px')} · 5m · {t.strftime('%H:%M')}\n"
                   f"Why: {why}\nQuality {A['quality']['score']}/100 ({A['quality']['class']}) — a score, not a win probability")
            SCX["alerts"].insert(0, {"t": t.strftime("%H:%M"), "token": str(c["token"]), "symbol": c["symbol"], "strike": c.get("strike"), "side": c.get("side"),
                                     "status": st, "why": why, "px": A.get("px")})
            try:
                _b(txt, f"sc|{c['id']}|{st}", st in ("JACKPOT DETECTED", "BREAKOUT CONFIRMED", "BULL TRAP DETECTED", "BREAKDOWN CONFIRMED"))
            except Exception:
                pass
        del SCX["alerts"][60:]
        # log a breakout prediction once (calibration) — never edited afterwards except the outcome fields
        pl = A.get("plan") or {}
        if A["state"] == "BREAKOUT CONFIRMED" and any(x.get("p") is not None for x in pl.get("targets") or []):
            lid = f"{c['token']}|{(A.get('breakout') or {}).get('t')}"
            with _CL:
                d = _S.load()
                L_ = d.setdefault("strike_log", [])
                if not any(x.get("id") == lid for x in L_):
                    L_.append({"id": lid, "token": str(c["token"]), "exch": c.get("exch") or "NFO", "day": day, "t": (A.get("breakout") or {}).get("t"),
                               "ref": A.get("px"), "sl": pl.get("sl"), "end": (t + pd.Timedelta(minutes=A.get("horizon_min") or 60)).strftime("%Y-%m-%d %H:%M"),
                               "targets": [{"v": x["v"], "p": x.get("p")} for x in pl["targets"]], "version": SC.VERSION, "done": False})
                    del L_[:-500]
                    _S.dirty = True
    # score finished predictions (first passage target before SL by the horizon end)
    with _CL:
        d = _S.load()
        todo = [x for x in d.get("strike_log") or [] if not x.get("done") and x.get("end") and x["end"] <= t.strftime("%Y-%m-%d %H:%M")]
    for x in todo[:6]:
        try:
            f = get_angel().candles(x.get("exch") or "NFO", x["token"], "FIVE_MINUTE", pd.Timestamp(x["t"]) - pd.Timedelta(minutes=5), pd.Timestamp(x["end"]) + pd.Timedelta(minutes=5))
            if f is None or not len(f):
                continue
            f = f[(f.index > pd.Timestamp(x["t"])) & (f.index <= pd.Timestamp(x["end"]))]
            slt = next((ts for ts, r in f.iterrows() if r["low"] <= (x.get("sl") or -1)), None)
            for tg in x["targets"]:
                ht = next((ts for ts, r in f.iterrows() if r["high"] >= tg["v"]), None)
                tg["hit"] = bool(ht is not None and (slt is None or ht < slt))
            with _CL:
                x["done"] = True
                _S.dirty = True
        except Exception:
            traceback.print_exc()


def strike_watch_loop():
    time.sleep(120)
    while True:
        try:
            t = now_ist()
            if angel_configured() and not mem_high() and market_open(t):
                strike_watch_tick()
        except Exception:
            traceback.print_exc()
        time.sleep(300)


MCX_NAMES = {"GOLD", "GOLDM", "GOLDPETAL", "SILVER", "SILVERM", "SILVERMIC", "CRUDEOIL", "CRUDEOILM", "NATURALGAS", "NATGASMINI",
             "COPPER", "ZINC", "ALUMINIUM", "LEAD", "NICKEL", "MENTHAOIL", "COTTON"}


def is_mcx_alert(r):
    return bool(r.get("mcx")) or str(r.get("exch") or "").upper() == "MCX" or str(r.get("symbol") or "").upper() in MCX_NAMES


def alert_session_filter(rows, now=None):
    """v253 user rule: 09:15–15:30 → only Indian market (NSE/BSE indices, stocks, stock options) alerts;
    after 15:30 → only commodity (MCX) alerts. Weekends / before 09:15 → MCX only."""
    t = now or now_ist()
    hm = t.hour * 60 + t.minute
    nse = t.weekday() < 5 and 9 * 60 + 15 <= hm < 15 * 60 + 30
    return [r for r in rows if (not is_mcx_alert(r)) == nse]


MOMU = {"day": None, "d": {}}


def mom_under(syms):
    """Closed daily candles [[date,o,h,l,c,v]] per symbol from the cached ~5-year history (no Angel call). Cached per day."""
    day = str(now_ist().date())
    if MOMU["day"] != day:
        MOMU.update(day=day, d={})
    out = {}
    for s_ in syms:
        if s_ in MOMU["d"]:
            out[s_] = MOMU["d"][s_]
            continue
        fp = ROOT / "data" / "cache" / "h5y" / f"{re.sub(r'[^A-Z0-9&-]', '_', str(s_).upper())}.pkl"
        rows = []
        try:
            df = pd.read_pickle(fp) if fp.exists() else (HIX["d"].get(str(s_).upper()) or (None, None))[1]
            if df is not None and len(df):
                td = pd.Timestamp(day)
                for ix, r in df.tail(130).iterrows():
                    ts = pd.Timestamp(ix)
                    if ts.tz is not None:
                        ts = ts.tz_localize(None)
                    if ts.normalize() < td:
                        rows.append([str(ts.date()), float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]), float(r.get("volume") or 0)])
        except Exception:
            rows = []
        MOMU["d"][s_] = rows
        out[s_] = rows
    return out


def mom_items():
    from krt import momentum as MO
    from krt.instruments import contracts
    inst = load_inst(ROOT / "data" / "cache")
    names = sorted((inst.get("opts") or {}).keys())
    names = [n_ for n_ in names if n_ not in ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "SENSEX", "BANKEX")]
    U = mom_under(names)
    spots = mom_spots()                                   # v262: live / saved F&O quotes for EVERY stock (h5y cache had only opened stocks → only DMART)
    for k, v in U.items():
        if v and k not in spots:
            spots[k] = v[-1][4]
    spots = {k: v for k, v in spots.items() if k in set(names)}
    return MO.universe(inst, spots, lambda i, s_, d: contracts(i, s_, 3), str(now_ist().date()))


def mom_spots(save=False):
    """v262: last price of every F&O stock — Pulse live view, else the Rising spot book, else the copy saved during market hours."""
    from krt import fullscan as FSm, momentum as MO
    out = {}
    try:
        for k, v in (PULSE.LIVE.view(FF.clock())[0] or {}).items():
            if isinstance(v, dict) and v.get("ltp"):
                out[k] = float(v["ltp"])
    except Exception:
        pass
    try:
        _, book = FSm.C.get("rising_spot") or (None, None)
        for k, v in (book or {}).items():
            if k not in out and isinstance(v, dict) and v.get("ltp"):
                out[k] = float(v["ltp"])
    except Exception:
        pass
    fp = MO.DIR / "spots.json"
    if out and save:
        try:
            MO.DIR.mkdir(parents=True, exist_ok=True)
            fp.write_text(json.dumps({"t": str(now_ist()), "spots": out}))
        except Exception:
            pass
    if len(out) < 50:
        try:
            old = json.loads(fp.read_text()).get("spots") or {}
            for k, v in old.items():
                out.setdefault(k, v)
        except Exception:
            pass
    return out


def mom_loop():
    from krt import momentum as MO
    while True:
        try:
            if market_open(now_ist()):
                mom_spots(save=True)                  # v262: keep today's prices for the evening backfill
            if angel_configured():
                MO.run_evening(mom_items, lambda ex, tk, iv, a, b: get_angel().candles(ex, tk, iv, a, b), lambda: get_angel().paused("candle"),
                               mom_under, _radar_sec())
        except Exception:
            traceback.print_exc()
        time.sleep(120)


def momentum_state(side="ALL"):
    from krt import momentum as MO
    R = None
    try:
        R = sector_radar_state()
    except Exception:
        R = None
    syms = [x["sym"] for x in ((R or {}).get("setups") or [])]
    return MO.build(R, mom_under(syms), side)


RADAR_T = [0.0]


def _radar_sec():
    from krt.money import SECTOR as _SEC
    so = dict(SEC_EXTRA)
    so.update(_SEC)
    return so


def _radar_lv(sym):
    """Daily levels from the cached ~5-year daily history (no Angel call; file up to 5 days old is fine for PW/PM/52W)."""
    from krt import radar as RD
    fp = ROOT / "data" / "cache" / "h5y" / f"{re.sub(r'[^A-Z0-9&-]', '_', str(sym).upper())}.pkl"
    if not fp.exists() or time.time() - fp.stat().st_mtime > 5 * 86400:
        hit = HIX["d"].get(str(sym).upper())
        return RD.daily_levels(hit[1]) if hit and hit[1] is not None else None
    return RD.daily_levels(pd.read_pickle(fp))


def radar_rows(update=False):
    from krt import radar as RD, fullscan as FSm
    now = FF.clock()
    rows = {}
    if market_open(now):
        stamp, book = FSm.C.get("rising_spot") or (None, None)
        lq = (book or {}) if FF.recent(stamp, now, 95) else {}
        for k, v in PULSE.LIVE.view(now)[0].items():
            rows[k] = dict(v, vr=(lq.get(k) or {}).get("vol_ratio"))
        for k, v in lq.items():
            if k not in rows and isinstance(v, dict) and v.get("ltp") and v.get("pct") is not None:
                rows[k] = dict(v, vr=v.get("vol_ratio"))
    so = _radar_sec()
    RD.RADAR.load_levels(_radar_lv, sorted(set(so) | set(rows)), str(now.date()))
    if update:
        RD.RADAR.update(rows, time.time(), so)
    return rows, so


RADC = {}          # v266: excl → {"t", "v", "busy"} — last radar result, refreshed in the background (page never waits / never blank)


def sector_radar_state(excl=False, max_age=6, wait=20):
    k = bool(excl)
    C_ = RADC.setdefault(k, {"t": 0, "v": None, "busy": False, "err": None})
    if C_["v"] is not None and time.time() - C_["t"] < max_age:
        return C_["v"]

    def work():
        try:
            C_["v"], C_["t"], C_["err"] = _sector_radar_build(excl), time.time(), None
        except Exception as e:
            C_["err"] = f"{type(e).__name__}: {str(e)[:100]}"
            traceback.print_exc()
        finally:
            C_["busy"] = False
    if not C_["busy"]:
        C_["busy"] = True
        th = threading.Thread(target=work, daemon=True, name="radar-build")
        th.start()
        if C_["v"] is None:
            th.join(wait)
    if C_["v"] is not None:
        return dict(C_["v"], age=round(time.time() - C_["t"], 1)) if isinstance(C_["v"], dict) else C_["v"]
    return {"ok": False, "msg": "Sector Radar தயாராகுது — " + (C_["err"] or "quotes வருகிறது, சில நொடி")}


def _sector_radar_build(excl=False):
    from krt import radar as RD
    rows, so = radar_rows(update=True)
    it = TICK.get("items") or {}
    nifty = (it.get("NIFTY") or {}).get("pct")
    return RD.RADAR.build(rows, time.time(), so, nifty=float(nifty) if nifty is not None else None,
                          strike_fn=lambda sym, side, px: _cc_strike(sym, side, px), quotes_fn=lambda items: opt_quotes(items, ttl=20),
                          exclude_top=excl)


def candles_api(sym, tf):
    """📈 Chart Room multi-timeframe: 1 / 5 / 15 min candles (30 sec cache)."""
    from krt.instruments import INDEX_SPOT, load as load_inst
    k = f"{sym}|{tf}"
    if k in CANC and time.time() - CANC[k][0] < 30:
        return CANC[k][1]
    inst = load_inst(ROOT / "data" / "cache")
    if sym in INDEX_SPOT:
        ex, tok = INDEX_SPOT[sym]
    elif (inst.get("mcx_fut") or {}).get(sym):
        ex, tok = "MCX", inst["mcx_fut"][sym][0]
    else:
        ex, tok = "NSE", (inst.get("eq") or {}).get(sym)
    if not tok:
        return None
    tf = str(tf).upper()
    iv = {"1": "ONE_MINUTE", "3": "THREE_MINUTE", "5": "FIVE_MINUTE", "15": "FIFTEEN_MINUTE", "30": "THIRTY_MINUTE", "60": "ONE_HOUR",
          "D": "ONE_DAY", "W": "ONE_DAY"}.get(tf, "FIVE_MINUTE")
    t = now_ist()
    days = {"ONE_MINUTE": 2, "THREE_MINUTE": 3, "FIVE_MINUTE": 4, "FIFTEEN_MINUTE": 10, "THIRTY_MINUTE": 15, "ONE_HOUR": 30, "ONE_DAY": 900 if tf == "W" else 250}[iv]
    ag_ = get_angel()
    df = None if getattr(ag_, "paused", lambda *_: False)("candle") else ag_.candles(ex, tok, iv, t - pd.Timedelta(days=days), t)
    if (df is None or df.empty) and tf in ("1", "3", "5", "15", "30", "60"):      # v253: Angel candle limit busy → FOOTDEX live ticks
        from krt.chartroom import fdx_df
        df = fdx_df(sym, None, int(tf))
    if df is None or df.empty:
        return None
    if tf == "W":                                            # weekly = real daily bars resampled (Mon–Fri)
        df = df.resample("W-FRI").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    df = df.tail(120)
    fmt = "%d-%b" if tf in ("D", "W") else "%H:%M"
    out = [[i.strftime(fmt), round(float(r["open"]), 2), round(float(r["high"]), 2), round(float(r["low"]), 2), round(float(r["close"]), 2), int(r["volume"]),
            i.strftime("%Y-%m-%d")] for i, r in df.iterrows()]
    CANC[k] = (time.time(), out)
    return out


STRC = {"t": 0, "d": None}          # v132: was also named STC — clashed with the status cache below


def strat_state():
    if time.time() - STRC["t"] > 10:
        try:
            from krt import combo as CB, spreads as SPR
            from krt.calls import STORE as _S, module_health, proven_sources
            D = _S.load()
            t = now_ist()
            guard259 = SG259.panel(list(D["calls"].values()),t)
            try:                                              # v260 🩺 Strategy Doctor (real call book, out-of-sample checked)
                from krt import doctor as DOC
                DOC.persist_reasons()
                guard259 = dict(guard259, doctor=DOC.cached(list(D["calls"].values()), t), nocall=DOC.why_no_calls(list(D["calls"].values())))
            except Exception as e_:
                guard259 = dict(guard259, doctor_err=f"{type(e_).__name__}: {e_}"[:160])
            STRC.update(t=time.time(), d={"guard259":guard259,"combo": CB.STATE, "spreads": SPR.report(D), "health": module_health(D, t, scanner_runs(t)), "proven": sorted(proven_sources(D)), "autopilot": __import__("krt.autopilot", fromlist=["state"]).state(),
                                          "mgu": [{"index": x.get("index"), **(x.get("mgu") or {})} for x in ((STATE.get("full") or {}).get("index") or []) if x.get("mgu")],
                                          "mgu_calls": sorted([c for c in D["calls"].values() if c.get("kind") == "MANNAN-GU"], key=lambda c: (c["date"], c.get("time") or ""), reverse=True)[:40],
                                          "combo_calls": sorted([c for c in D["calls"].values() if c.get("kind") == "COMBO"], key=lambda c: (c["date"], c.get("time") or ""), reverse=True)[:40]})
        except Exception as e:
            traceback.print_exc()
            STRC.update(t=time.time(), d={"err": str(e)[:200],"guard259":locals().get("guard259")})
    return STRC["d"]


FPC = {"t": 0, "d": None}


def fp_state():
    if time.time() - FPC["t"] > 8:
        try:
            from krt import footprint as FPM
            FPC.update(t=time.time(), d=FPM.report())
        except Exception as e:
            FPC.update(t=time.time(), d={"err": str(e)[:200]})
    return FPC["d"]


DSKC = {"t": 0, "d": None}


def dsk_state():
    if time.time() - DSKC["t"] > 10:
        try:
            from krt import dsk as DS
            from krt.calls import STORE as _S
            calls = list((_S.load().get("calls") or {}).values())
            if DS.STATE.get("time") is None:          # market மூடியிருந்தாலும் model / walk-forward காட்ட
                DS.model(calls)
                DS.STATE["model"] = {"wf": DS.MODEL["wf"], "n": DS.MODEL.get("n"), "imp": DS.MODEL.get("imp")}
            DSKC.update(t=time.time(), d={**DS.STATE, "journal": DS.journal(calls), "cfg": DS.CFG})
        except Exception as e:
            DSKC.update(t=time.time(), d={"err": str(e)[:200]})
    return DSKC["d"]


def get_angel():
    global ANGEL
    from krt.angel_api import Angel
    ANGEL = ANGEL or Angel.shared()
    return ANGEL


def lab_report():
    if time.time() - LAB["t"] > 60:
        try:
            from krt import ailab as AL
            from krt.ai import STATE as AST
            from krt.calls import STORE as _S
            LAB.update(t=time.time(), d=AL.report(list((_S.load().get("calls") or {}).values()), STATE.get("full") or {}, AST.get("risk") or {}))
        except Exception as e:
            LAB.update(t=time.time(), d={"err": str(e)[:200]})
    return LAB["d"]


BOOT_T = time.time()
LOOP_ERR = {}


def _step(name, fn):
    """Run one loop step; never let it kill the steps after it. Last error is shown in the UI (status.sys.loop_err)."""
    try:
        fn()
        LOOP_ERR.pop(name, None)
    except Exception as e:
        LOOP_ERR[name] = {"time": now_ist().strftime("%H:%M:%S"), "err": f"{type(e).__name__}: {str(e)[:160]}"}
        traceback.print_exc()


STATUS_LOCK = threading.Lock()
SWR = {}


def _swr(fn, every=2):
    """v133 stale-while-revalidate: heavy sections (Angel quotes, option chains) refresh in a BACKGROUND thread;
    the status build takes the last finished copy instantly (page data was taking 21 s: cc 11 s + sniper 6 s + guide 4 s)."""
    k = fn.__name__

    def run():
        e = SWR.get(k)
        if e is None:
            v = fn()
            SWR[k] = {"v": v, "t": time.time(), "busy": False}
            return v
        if not e["busy"] and time.time() - e["t"] > every:
            e["busy"] = True

            def bg():
                try:
                    e.update(v=fn(), t=time.time())
                except Exception:
                    traceback.print_exc()
                finally:
                    e["busy"] = False
            threading.Thread(target=bg, daemon=True, name="swr-" + k).start()
        return e["v"]
    run.__name__ = k
    return run
STB = {"start": None, "tid": None, "where": None, "last_ms": None, "slow": [], "built": None}   # v132 status-build watchdog


def _status_watch():
    """A status build has run > 45 s → log WHERE it is stuck (Render logs) once, and expose it in /api/ticks."""
    st = STB.get("start")
    if not st or time.time() - st < 45 or STB.get("where"):
        return
    try:
        fr = sys._current_frames().get(STB.get("tid"))
        if fr is not None:
            stk = traceback.format_stack(fr)[-6:]
            STB["where"] = " ← ".join(x.strip().splitlines()[0].replace('File "', "").split(", in ")[-1] + "@" + x.strip().split(", line ")[1].split(",")[0]
                                      for x in reversed(stk) if ", line " in x)[:300]
            print("⚠ STATUS BUILD STUCK", int(time.time() - st), "s:\n" + "".join(stk), flush=True)
    except Exception:
        STB["where"] = "unknown"
STC = {"t": 0, "b": None, "gz": None}


def mem_guard(tag=""):
    """v112: free RAM back to the OS (glibc keeps freed pandas memory otherwise). → current RSS MB."""
    import gc
    gc.collect()
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass
    r = rss_mb() or 0
    MEM.update(rss=r, t=time.strftime("%H:%M:%S"), tag=tag, peak=max(MEM.get("peak") or 0, r))
    return r


MEM = {"rss": 0, "peak": 0, "t": None, "tag": "", "skipped": 0}
def _mem_limit_mb():
    """v218: the machine's real RAM limit (cgroup) — 512 MB plan → 512, 2 GB plan → 2048."""
    for f in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            v = open(f).read().strip()
            if v and v != "max" and int(v) < (1 << 50):
                return int(v) // (1024 * 1024)
        except Exception:
            continue
    return None


MEM_LIMIT = _mem_limit_mb()
# MB: above this, optional loops pause for one cycle — 78 % of the real limit (was a fixed 400 → a 2 GB plan would still pause at 400)
MEM_HIGH = int(os.environ.get("KRT_MEM_HIGH") or (int(MEM_LIMIT * 0.78) if MEM_LIMIT and MEM_LIMIT >= 600 else 400))


LOOPS = {}          # v125: loop name → {"ok": last good run, "skip": skips, "why": last skip reason}


def loop_mark(name, ok=True, why=None):
    L = LOOPS.setdefault(name, {"ok": None, "skip": 0, "why": None})
    if ok:
        L.update(ok=now_ist().strftime("%H:%M:%S"), why=None)
    else:
        L["skip"] += 1
        L["why"] = why


def free_optional():
    """Drop rebuildable caches (SMC frames, strike cache, Command Center cache) before giving up on a core loop."""
    try:
        SMCC.clear()
        CCST.clear()
        from krt import command as _CMD, smc as _SM
        _CMD.CACHE.clear()
        _SM.STATE["charts"] = {}
    except Exception:
        pass


def mem_core():
    """v125: core loops (big players ⚡ early + 5-min sweep) only pause near the real 512 MB limit, after freeing optional caches."""
    r = rss_mb() or 0
    if r >= MEM_HIGH:
        free_optional()
        r = mem_guard("core")
    return r >= MEM_HIGH + 70


def mem_high():
    r = rss_mb() or 0
    if r >= MEM_HIGH:
        r = mem_guard("high")
    if r >= MEM_HIGH:
        MEM["skipped"] += 1
        return True
    return False


def rss_mb():
    try:
        for ln in open("/proc/self/status"):
            if ln.startswith("VmRSS:"):
                return round(int(ln.split()[1]) / 1024)
    except Exception:
        pass
    try:
        import resource
        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    except Exception:
        return None


IDC = {"t": 0, "d": None}


def idx_diag_state():
    if time.time() - IDC["t"] > 10:
        try:
            from krt.calls import STORE as _S, index_diag
            IDC.update(t=time.time(), d=index_diag(_S.load(), now_ist()))
        except Exception as e:
            IDC.update(t=time.time(), d={"err": str(e)[:160]})
    return IDC["d"]


SPEED = {"cpu_t": None, "cpu_w": None, "cpu_pct": None, "thr_t": None, "thr_n": None, "throttled_pct": None, "status_ms": None, "status_kb": None}


def _cg_read(name):
    for base in ("/sys/fs/cgroup/", "/sys/fs/cgroup/cpu/", "/sys/fs/cgroup/cpu,cpuacct/"):
        try:
            return open(base + name).read()
        except Exception:
            continue
    return None


def speed_state():
    """⚡ v217 speed doctor — real numbers: CPU limit of this machine, how busy / throttled it is, Angel candle queue, status build time."""
    out = {"threads": threading.active_count()}
    lim = None
    cm = _cg_read("cpu.max")                                   # cgroup v2: "10000 100000" = 0.1 core
    if cm and cm.split()[0] != "max":
        q, per = cm.split()[:2]
        lim = float(q) / float(per)
    else:
        q, per = _cg_read("cpu.cfs_quota_us"), _cg_read("cpu.cfs_period_us")
        try:
            if q and per and int(q) > 0:
                lim = int(q) / int(per)
        except Exception:
            pass
    out["cpu_limit"] = round(lim, 2) if lim else (os.cpu_count() or None)
    try:
        st = open("/proc/self/stat").read().split()
        cpu = (int(st[13]) + int(st[14])) / os.sysconf("SC_CLK_TCK")
        w = time.time()
        if SPEED["cpu_t"] is not None and w - SPEED["cpu_w"] >= 5:
            SPEED["cpu_pct"] = round((cpu - SPEED["cpu_t"]) / (w - SPEED["cpu_w"]) / (lim or out["cpu_limit"] or 1) * 100)
            SPEED.update(cpu_t=cpu, cpu_w=w)
        elif SPEED["cpu_t"] is None:
            SPEED.update(cpu_t=cpu, cpu_w=w)
    except Exception:
        pass
    cs = _cg_read("cpu.stat")
    if cs:
        d = dict(ln.split()[:2] for ln in cs.splitlines() if len(ln.split()) >= 2)
        thr = float(d.get("throttled_usec", 0)) / 1e6 if "throttled_usec" in d else float(d.get("throttled_time", 0)) / 1e9
        w = time.time()
        if SPEED["thr_t"] is not None and w - SPEED["thr_n"] >= 5:
            SPEED["throttled_pct"] = round(min(100.0, (thr - SPEED["thr_t"]) / (w - SPEED["thr_n"]) * 100))
            SPEED.update(thr_t=thr, thr_n=w)
        elif SPEED["thr_t"] is None:
            SPEED.update(thr_t=thr, thr_n=w)
    try:
        ag = ANGEL
        if ag is not None:
            diag = ag.diagnostics()
            c, q = diag["candle"], diag["quote"]
            out.update(angel_min=c["minute"], angel_hour=c["hour"], angel_cap=ag.CANDLE_PER_MIN,
                       angel_hour_cap=ag.CANDLE_PER_HOUR, angel_reserve=ag.HOUR_RESERVE,
                       angel_waits=c["deferred"], angel_cooling=c["pause"],
                       quote_min=q["minute"], quote_hour=q["hour"],
                       quote_cap=ag.QUOTE_PER_MIN, quote_hour_cap=ag.QUOTE_PER_HOUR,
                       quote_cooling=q["pause"], endpoints=diag,
                       angel_blocks=getattr(ag, "rate_hits", 0),
                       blocks_by=dict(getattr(ag, "blocks_by", {})),
                       last_block_kind=getattr(ag, "last_block_kind", None),
                       angel_last_block=getattr(ag, "last_block", None))
    except Exception:
        pass
    out.update({k: SPEED[k] for k in ("cpu_pct", "throttled_pct")})
    out["status_ms"] = STB.get("last_ms")
    out["slow"] = STB.get("slow")
    busy = [n for n, f in (("deep scan", STATE.get("full_running")), ("F&O Advanced build", FA.get("busy")), ("holding fetch", HD.get("busy")))
            if f]
    out["busy"] = busy
    tips = []
    if out.get("cpu_pct") is not None and out["cpu_pct"] >= 85:
        tips.append(f"CPU {out['cpu_pct']}% — server-ஓட CPU ({out['cpu_limit']} core) முழுசா busy")
    if (out.get("throttled_pct") or 0) >= 30:
        tips.append(f"CPU throttled {out['throttled_pct']}% நேரம் — Render plan-ஓட CPU limit தான் தடை")
    for kind, label in (("candle", "Candles"), ("quote", "Quotes"), ("other", "OI")):
        ep = (out.get("endpoints") or {}).get(kind) or {}
        if ep.get("pause"):
            why = {"budget": "local limit", "rate": "Angel rate limit", "403": "Angel HTTP 403"}.get(ep["reason"], "wait")
            tips.append(f"{label} · {why} · {ep['pause']} s pause")
    if (out.get("status_ms") or 0) > 2500:
        tips.append(f"page data build {out['status_ms']} ms — slow sections: {', '.join(out.get('slow') or [])[:160]}")
    out["tips"] = tips
    return out


def sys_state():
    return {"up_min": round((time.time() - BOOT_T) / 60, 1), "rss_mb": rss_mb(), "loop_err": LOOP_ERR, "heal": HEAL, "mem": MEM, "speed": _speed_safe(), "mem_limit": MEM_LIMIT, "mem_high": MEM_HIGH}


def _speed_safe():
    try:
        return speed_state()
    except Exception as e:
        return {"err": f"{type(e).__name__}"}


RISEP = {"t": 0}
RW0 = {"day": None, "first": {}, "vol": {}}


FAST_Q = {}
FAST_INFO = {}
FAST_TURN = 0
FAST_PEAK = {}
SP_WAKE = threading.Event()


def _observed(ex, tk):
    ts, p = FAST_Q.get((ex or "NFO", str(tk)), (0, None))
    return p if time.time() - ts <= 22 else None


def _watch_prices(items, t):
    from krt import pulse as PULSE
    global FAST_TURN
    batch = FF.batch(items, FAST_TURN)
    # The provider returns a dict keyed by bare token. Poll aliases in separate
    # turns instead of attributing one exchange's LTP to a different contract.
    grouped = {}
    for key in batch:
        grouped.setdefault(str(items[key]["token"]),[]).append(key)
    batch = [aliases[FAST_TURN % len(aliases)] for aliases in grouped.values()]
    FAST_TURN += 1
    tokens = {}
    for key in batch:
        v = items[key]
        tokens.setdefault(v.get("exch") or "NFO", []).append(str(v["token"]))
    ag = get_angel()
    out = {}
    if tokens and angel_configured() and not ag.paused("quote"):
        with ag.priority():
            quotes = ag.quotes(tokens)
        now = FF.clock()
        for key in batch:
            v = items[key]
            ex, tk = v.get("exch") or "NFO", str(v["token"])
            q = quotes.get(tk) or {}
            if q.get("exchange") and q["exchange"] != ex:
                continue
            stamp=PULSE.feed_time(q,now,40)
            if stamp is None or str(q.get("symbolToken",tk))!=tk or (not q.get("exchange") and sum(tk in ts for ts in tokens.values())!=1):
                continue
            ltp = FF.price(q.get("ltp"))
            if ltp:
                out[key] = dict(ltp=ltp, vol=FF.price(q.get("tradeVolume")))
                FAST_Q[ex, tk] = time.time()-max(0., (now-stamp).total_seconds()-18), ltp
    # Preserve recent observations across rotation without recording a fictitious tick.
    if out:
        deferred = {k: row for k, row in RW0.get("watch_rows", {}).items()
                    if k in items and k not in batch and _observed(row.get("exch"), row.get("token"))}
        RW0["watch_rows"] = deferred
    else:
        RW0["watch_rows"] = {}
    FAST_INFO.update(at=time.time(), stamp=FF.clock().strftime("%H:%M:%S"), requested=len(batch),
                     received=len(out), pool=len(items), candle=ag.paused("candle"), quote=ag.paused("quote"))
    return out


GOKI_GOOD = {"score": 55}


def goki_alerts(t=None):
    """v235 👑 today's GOOD Goki Mannan setups for Rising NOW — every scanner (FINAL SCANER MASTER, MASTER BLASTER, GROK BEST ONE
    HOLDING, INTRA ELEPHANT, MON, CHAT HPY, PPPP, DOW EARANGUM, MONSTER HOLDING). GOOD = all checks pass (ENTRY), or the scanner is
    full / one rule short with score ≥ 55 and an option plan. level: ENTRY (take, 1 lot) · WATCH (wait — why_not says what is missing)."""
    t = t or now_ist()
    g = (STATE.get("full") or {}).get("goki") or {}
    if g.get("date") != str(t.date()):
        return []
    out, seen = [], set()
    for r in (g.get("top") or []) + (g.get("rows") or []):
        k = (r.get("symbol"), r.get("side"), r.get("scanner"))
        if k in seen:
            continue
        seen.add(k)
        nr = len(r.get("rules") or {}) or 9
        nok = sum(1 for v in (r.get("rules") or {}).values() if v)
        good = r.get("action") == "ENTRY" or ((r.get("full") or nok >= nr - 1) and (r.get("score") or 0) >= GOKI_GOOD["score"] and r.get("rp"))
        if not good:
            continue
        o = r.get("option") or {}
        out.append({"symbol": r["symbol"], "side": r["side"], "scanner": r.get("scanner"), "score": r.get("score"), "found": r.get("found"),
                    "rules": f"{nok}/{nr}", "level": "ENTRY" if r.get("action") == "ENTRY" else "WATCH", "why_not": (r.get("why_not") or [])[:3],
                    "price": r.get("price"), "pct": r.get("pct"), "rp": r.get("rp"), "hold": r.get("hold"),
                    "opt": {k_: o.get(k_) for k_ in ("token", "strike", "expiry", "lot", "contract", "exch", "ltp")}})
    out.sort(key=lambda x: (x["level"] != "ENTRY", -(x["score"] or 0)))
    return out[:8]


def _riser_watch(t, calls=()):
    """🚀 v155: extra strikes to watch for a fast premium rise — 🌍 World Top setups + 🐋 big-player strikes (last 60 min)."""
    from krt import worldtop as W, bigvol as BV
    day = str(t.date())
    if RW0["day"] != day:
        RW0.update(day=day, first={}, vol={}, lh={}, px={}, early={}, watch_rows={})
        FAST_Q.clear()
    items = {}
    for r in list(W.STATE.get("qual_now") or []) + list(W.STATE.get("watch") or [])[:6] + [c for c in W.STATE.get("picks") or [] if c.get("status") == "OPEN"]:
        if r.get("token") and r.get("plan"):
            items[str(r["token"])] = {"symbol": r["symbol"], "strike": r.get("strike"), "side": r["side"], "token": r["token"], "exch": r.get("exch"),
                                      "expiry": r.get("expiry"), "lot": r.get("lot"), "contract": r.get("contract"), "sl": r["plan"].get("sl"),
                                      "targets": r["plan"].get("targets") or [], "source": f"🌍 World Top {r.get('score')}/100"}
    # v163: Rising also watches 📊 index ATM strikes (CE + PE) and every 🚀 Big-move pick (stocks · index · 🛢 commodity)
    try:
        for x in (STATE.get("full") or {}).get("index") or []:
            for sd_, pl_ in (x.get("plans") or {}).items():
                o_ = (pl_ or {}).get("option") or {}
                if o_.get("token"):
                    items.setdefault(str(o_["token"]), {"symbol": x["index"], "strike": o_.get("strike"), "side": sd_, "token": o_["token"],
                                                        "exch": o_.get("exch") or "NFO", "expiry": o_.get("expiry"), "lot": o_.get("lot"),
                                                        "contract": o_.get("contract"), "sl": ((o_.get("plan") or {}).get("sl")),
                                                        "targets": ((o_.get("plan") or {}).get("targets") or []), "source": "📊 Index ATM"})
        for k_, v_ in (APC.get("d") or {}).items():
            if v_.get("token") and v_.get("state") in ("TAKE NOW", "WAIT"):
                items.setdefault(str(v_["token"]), {"symbol": v_["symbol"], "strike": v_.get("strike"), "side": v_["side"], "token": v_["token"],
                                                    "exch": v_.get("exch") or "NFO", "expiry": v_.get("expiry"), "lot": v_.get("lot"),
                                                    "contract": v_.get("contract"), "sl": (v_.get("plan") or {}).get("sl"),
                                                    "targets": (v_.get("plan") or {}).get("targets") or [],
                                                    "source": "🛢 Commodity big move" if k_.startswith("MCX") else "🚀 Big move"})
    except Exception:
        traceback.print_exc()
    # v235 👑 Goki Mannan: today's good radar setups → Rising watches their strike (green move light + card says "👑 Goki Mannan · scanner")
    try:
        for g_ in goki_alerts(t):
            o_ = g_.get("opt") or {}
            if o_.get("token"):
                items.setdefault(str(o_["token"]), {"symbol": g_["symbol"], "strike": o_.get("strike"), "side": g_["side"], "token": o_["token"],
                                                    "exch": o_.get("exch") or "NFO", "expiry": o_.get("expiry"), "lot": o_.get("lot"),
                                                    "contract": o_.get("contract"), "sl": (g_.get("rp") or {}).get("sl"),
                                                    "targets": (g_.get("rp") or {}).get("targets") or [], "source": f"👑 Goki Mannan · {g_['scanner']}"})
    except Exception:
        traceback.print_exc()
    t60 = (t - pd.Timedelta(minutes=60)).strftime("%H:%M")
    for r in list(BV.FEED.values()) + list(BV.EARLY.values()):
        o = r.get("opt") or {}
        if r.get("date") == day and o.get("token") and str(r.get("time") or "")[-5:] >= t60:
            items.setdefault(str(o["token"]), {"symbol": r["symbol"], "strike": o.get("strike"), "side": o.get("side"), "token": o["token"],
                                               "exch": o.get("exch") or "NFO", "expiry": o.get("expiry"), "lot": o.get("lot"), "contract": o.get("contract"),
                                               "sl": None, "targets": [], "source": f"🐋 Big {'buyer' if r.get('side') == 'BUY' else 'seller'} strike"})
    # v222: Moneycontrol-style movers (top gainers / losers / vol shockers / 52-wk) → Rising watches their ATM strike.
    # (v206 put this in _wt_terminal by mistake — `items` did not exist there, so it failed silently and movers never reached Rising.)
    if "09:15" <= t.strftime("%H:%M") < "15:30":
        try:
            for tk_, v_ in _mover_strikes(t).items():
                items.setdefault(tk_, v_)["mover"] = True
        except Exception:
            traceback.print_exc()
    try:
        from krt import trident as _tr
        tri_rows = list(_tr.STATE.get("log") or [])
    except Exception:
        tri_rows = []
    # Overlapping option token numbers are valid on different exchanges.
    def add_watch(row, priority=False):
        ex, tk = row.get("exch") or "NFO", str(row["token"])
        key = tk if tk not in items or (items[tk].get("exch") or "NFO")==ex else ex+"|"+tk
        if key not in items or (row.get("mcx_watch") and items[key].get("quote_only")):
            items[key] = row
        if priority:
            items[key]["priority"] = True
    for c in list(calls) + tri_rows + list(PJ.get("list") or []):
        if c.get("date")==day and c.get("status") in ("OPEN","LIVE","RUNNING","T1 HIT","T2 HIT") and c.get("token") and c.get("kind")!="PICK":
            add_watch(dict(c,quote_only=True),True)
    if not market_open(t):
        items = {k: v for k, v in items.items() if v.get("exch") == "MCX"}
    from krt import commodity as _cm
    if not _cm.mcx_open(t):
        items = {k: v for k,v in items.items() if v.get("exch") != "MCX"}
    elif hasattr(_cm, "CFG"):
        from krt import mcxwatch as MW
        try:
            LOOP_ERR.pop("mcx_watch",None)
            if MW.FUTURES:
                for tk, row in MW.contracts(load_inst(ROOT/"data"/"cache"),_cm,t).items():
                    add_watch(row)
        except Exception as exc:
            LOOP_ERR["mcx_watch"]={"err":type(exc).__name__,"time":t.strftime("%H:%M:%S")}
    if not _cm.mcx_open(t):
        LOOP_ERR.pop("mcx_watch",None)
    q = _watch_prices(items, t)
    out = list(RW0["watch_rows"].values())
    for tk, v in items.items():
        x = q.get(tk) or {}
        if v.get("quote_only"):
            continue
        ltp = float(x.get("ltp") or 0)
        if not ltp:
            continue
        prev = RW0["px"].get(tk)
        if not prev or (t - prev[-1][0]).total_seconds() > 60:
            RW0["px"][tk], RW0["vol"][tk] = [], []
            RW0["first"][tk] = ltp
        e0 = RW0["first"][tk]
        vol = float(x.get("vol") or 0)
        hist = RW0["vol"].setdefault(tk, [])
        if not vol or (hist and vol < hist[-1][1]):
            hist.clear()
        if vol:
            hist.append((t, vol))
        while hist and (t - hist[0][0]).total_seconds() > 180:
            hist.pop(0)
        lots = int((vol - hist[0][1]) / FF.price(v.get("lot"))) if len(hist) > 1 and FF.price(v.get("lot")) else None
        # 🐋 v206 LOTS SURGE: lots in the last 3 min vs this strike's OWN normal (median of the earlier 3-min windows, last 40 min)
        lh = RW0.setdefault("lh", {}).setdefault(tk, [])
        px = RW0.setdefault("px", {}).setdefault(tk, [])
        px.append((t, ltp))
        while px and (t - px[0][0]).total_seconds() > 180:
            px.pop(0)
        lx, base = None, None
        if lots is not None:
            if not lh or (t - lh[-1][0]).total_seconds() >= 60:
                lh.append((t, lots))
            while lh and (t - lh[0][0]).total_seconds() > 40 * 60:
                lh.pop(0)
            old = sorted(x for tt, x in lh if (t - tt).total_seconds() >= 4 * 60)
            if len(old) >= 5:
                base = old[len(old) // 2]
                lx = round(lots / max(base, 2), 1)
        p3 = round((ltp / px[0][1] - 1) * 100, 1) if px and px[0][1] else 0.0
        if (v.get("mover") or v.get("mcx_watch")) and not v.get("sl"):
            e0 = px[0][1]
        row_ = {**v, "id": f"W|{tk}", "date": day, "status": "OPEN", "kind": "WATCH", "ltp": ltp, "entry": e0,
                "premium_move": p3 if len(px)>1 else None, "seen_at": t.strftime("%H:%M:%S"),
                "sl": v.get("sl") or round(e0 * 0.85, 2), "lots3m": lots, "lots_x": lx, "lots_base": base}
        RW0["watch_rows"][tk] = row_
        out.append(row_)
        if not v.get("observe") and lx is not None and lx >= LSURGE["x"] and (lots or 0) >= LSURGE["min_lots"] and p3 >= LSURGE["min_prem"] and (ltp / e0 - 1) * 100 <= LSURGE["max_run"]:
            E = RW0.setdefault("early", {})
            first = tk not in E
            E[tk] = dict(E.get(tk) or {}, **{k_: row_.get(k_) for k_ in ("symbol", "strike", "side", "token", "exch", "expiry", "lot", "contract", "source")},
                         ltp=ltp, lots3m=lots, lots_x=lx, lots_base=base, p3=p3, time=E.get(tk, {}).get("time") or t.strftime("%H:%M"),
                         last=t.strftime("%H:%M:%S"), entry=(E.get(tk) or {}).get("entry") or ltp)
            if first:
                try:
                    from krt.notify import both as _b
                    _b(f"🐋 பெரிய LOTS வருது · {row_['symbol']} {row_.get('strike') or ''} {row_['side']}\n3 நிமிஷத்துல {lots} lots = வழக்கத்தை விட {lx}× · premium ₹{ltp:g} ({p3:+}% / 3 min)\n"
                       f"👉 ஏறப்போகலாம் — Rising card-ல ✅ / ⏳ / ❌ பார்த்து, 1 lot, SL கட்டாயம்.", f"lsurge|{tk}", True)
                except Exception:
                    pass
    return out


LSURGE = {"x": 3.0, "min_lots": 50, "min_prem": 1.0, "max_run": 6.0}   # 🐋 lots ≥ 3× normal · ≥ 20 lots · premium already +1 % (buyers, not sellers) · not run > 6 %


def _riser_ctx():
    """🩷 v161: market + stock direction for the Rising AI pick."""
    from krt import crash as _C, fullscan as FSm
    mkt = None
    now = FF.clock()
    if not market_open(now) or not FF.recent(f"{now.date()} {TICK.get('t')}", now, 30):
        return {"mkt": None, "pct": {}}
    st = _C.STATE or {}
    if st.get("level") in ("WATCH", "ALERT") and st.get("side"):
        mkt = st["side"]
    elif (_C.TURN or {}).get("side") and (_C.TURN or {}).get("date") == str(now_ist().date()):
        mkt = _C.TURN["side"]
    else:
        p_ = (TICK["items"].get("NIFTY") or {}).get("pct")
        if p_ is not None and abs(float(p_)) >= 0.4:
            mkt = "UP" if float(p_) > 0 else "DOWN"
    ts, book = FSm.C.get("rising_spot") or (FSm.C.get("live_q_t"), FSm.C.get("live_q"))
    lq = (book or {}) if FF.recent(ts, now, 95) else {}
    pct = {k: float(v.get("pct")) for k, v in lq.items() if isinstance(v, dict) and v.get("pct") is not None}
    for k, v in (TICK.get("items") or {}).items():
        if isinstance(v, dict) and v.get("pct") is not None:
            pct.setdefault(k, float(v["pct"]))
    return {"mkt": mkt, "pct": pct}


def _strategy_health(day):
    from krt import v4, spider as SP
    cfg = v4.settings()
    gu = GU.get("data") or {}
    gu = gu if gu.get("day") == day else {}
    gs = gu.get("health") or {}
    rules = SPD.get("elite") or {}
    names = [worker.name for worker in threading.enumerate() if worker.is_alive()]
    loops = {"Gamma Unwind":"gu_loop", "V4":"v4_loop", "MCX":"mcx_loop", "Trident":"trident",
             "World Top":"worldtop", "Rising":"riser_loop", "Spider":"spider_loop", "Charts":"chart_worker",
             "News":"news_loop", "Big volume":"bigvol_loop", "Mannan":"mannan_loop", "Stock quotes":"ticker",
             "Index quotes":"tick_loop", "Elite":"elite_loop", "Order blocks":"smc_loop", "Power":"power_loop",
             "Strategy review":"adaptive_loop"}
    workers = {label:any(n == fn or "("+fn+")" in n for n in names) for label,fn in loops.items()}
    return dict(workers=workers, v4={v4.SNAME[k]: bool(cfg["strategies"].get(k)) for k in v4.STRATS},
                indices=cfg["indices"], beat=V4E.get("beat"), error=bool(V4E.get("err")),
                gamma=dict(last=gu.get("last_run"), contracts=gu.get("n_contracts", 0),
                           checked=gs.get("checked", 0), stale=gs.get("stale", 0),
                           error=bool(GU.get("err") or gs.get("classic_err") or gs.get("sel_err") or gs.get("api_fail"))),
                rules=len(SP.WL_RULES), paused=[v["key"] for v in rules.values() if v.get("off") or v.get("review")])


TCC = {"t":0., "d":None}
TC_CFG = {"min_q":5., "keep":48, "early_min":25}


def scanner_runs(t):
    from krt.rising241 import GAMMA
    f = STATE.get("full") or {}
    gu = GU.get("data") or {}
    info = {}
    if not angel_configured():
        return {s:"Angel configuration pending" for s in GAMMA}
    stamp = str(f.get("time") or "")
    today = str(t.date())
    if stamp[:10]==today and f.get("live"):
        err = [str(e) for e in f.get("errors") or []]
        gamma = f.get("gamma") or {}
        at = stamp[11:16]+" scan"
        n = len(gamma.get("index") or [])+len(gamma.get("stocks") or [])
        info["Gamma blast"]=f"{at} · expiry rules · {n} candidates"
        info["Gamma V3 (GEX)"]=f"{at} · {len(f.get('gex') or [])} index results"
        info["👑 Mannan Gamma Unwind"]=f"{at} · {sum(bool(x.get('mgu')) for x in f.get('index') or [])} matches"
        for row,key in (("Gamma blast","Gamma index"),("Gamma blast","Gamma stocks"),("Gamma V3 (GEX)","Gamma V3"),("Swing","Swing")):
            if any(e.startswith(key) for e in err):
                info[row]=info.get(row,at)+" · "+key+" error"
        info.setdefault("Swing","14:30–15:25 scan window")
    else:
        for key in ("Gamma blast","Gamma V3 (GEX)","👑 Mannan Gamma Unwind"):
            info[key]="today’s deep scan pending"
    health = gu.get("health") or {}
    note = ("Gamma data pending" if gu.get("day")!=today else
            f"{gu.get('last_run')} · checked {health.get('checked',0)}/{gu.get('n_contracts',0)} · stale {health.get('stale',0)}")
    if GU.get("err") or any(health.get(k) for k in ("classic_err","sel_err","api_fail")):
        note+=" · feed / scan error"
    info["Gamma Unwind Classic"]=info["Gamma unwind V3"]=note
    info["V4 🥉 Gamma Squeeze"]="V4 error" if V4E.get("err") else "last scan "+str(V4E.get("t") or "pending")
    return info


def _tc_dir(X):
    """Same NIFTY direction rule as the page light (day + 15 + 30 min + distance from today's high / low)."""
    nf, n, n30, fx = X.get("nifty"), X.get("n15"), X.get("n30"), X.get("nfx") or {}
    if nf is None or n is None:
        return None
    if (n <= -0.15 and (nf <= -0.2 or (n30 is not None and n30 <= -0.25))) or n <= -0.30 or \
            (fx.get("off_hi") is not None and fx["off_hi"] <= -0.40 and n <= -0.05 and (n30 is None or n30 <= -0.10)):
        return "DOWN"
    if (n >= 0.15 and (nf >= 0.2 or (n30 is not None and n30 >= 0.25))) or n >= 0.30 or \
            (fx.get("off_lo") is not None and fx["off_lo"] >= 0.40 and n >= 0.05 and (n30 is None or n30 >= 0.10)):
        return "UP"
    return "down" if nf <= -0.1 and n <= 0 else "up" if nf >= 0.1 and n >= 0 else "flat"


def _tc_rate(sym, up, mcx, X, D, tr, fe, age, mom, early=None):
    """0–10 rating + the parts that made it (shown on the card). Setup quality from live facts — NOT a win %."""
    P = []
    if early:
        e = 2.5 if early["mult"] >= 5 else 2.0 if early["mult"] >= 3 else 1.0
        P.append(["Institution entry", e, f"stock volume {early['mult']}× in 2 min · price {early['move']:+.2f}% — big player early", True])
    else:
        w, n, net = tr.get("win"), tr.get("n") or 0, tr.get("net") or 0
        e = (1.3 if tr.get("hw") else 0.8) if (w is None or n<10) else max(0.,min(3.,(w-40)/10))
        if tr.get("tier") == "STAR":
            e += 0.5
        if n >= 10 and net < 0:
            e -= 0.5
        P.append(["Strategy record", round(e, 2), f"{w if w is not None else '–'}% win · last {n} calls · ₹{round(net):,}" + (" · 🏅 high-win" if tr.get("hw") else " · ⭐ star" if tr.get("tier") == "STAR" else ""),
                  e >= 1.5])
    v = 1.5 if -3 <= fe <= 5 else 0.5 if 5 < fe <= 10 else -1 if 10 < fe <= 20 else -2 if fe > 20 else -0.5
    P.append(["Entry still valid", v, f"{fe:+.1f}% from entry", -3 <= fe <= 8])
    v = 1.0 if age <= 15 else 0.5 if age <= 45 else 0 if age <= 120 else -0.5
    P.append(["Fresh", v, f"{age} min old", age <= 45])
    v = 1.5 if (mom or 0) >= 4 else 0.8 if (mom or 0) >= 2.5 else 0
    P.append(["Momentum now", v, f"premium +{mom}% / 3 min" if mom else "not moving yet", (mom or 0) >= 2.5])
    if mcx:
        move=(X.get("mcx") or {}).get(sym) or {}
        drift=move.get("drift") if move.get("n",0)>1 else None
        day=move.get("pct")
        signal=drift if drift is not None and abs(drift)>=.1 else day
        delta=(signal or 0)*(1 if up else -1)
        mk=1.5 if delta>=.3 else 1.0 if delta>=.1 else -1.5 if delta<=-.1 else 0
        P.append(["Market",mk,f"MCX FUT · day {day if day is not None else '–'}% · ≤3m {drift if drift is not None else '–'}%",mk>0 if mk else None])
    else:
        mk = 0 if D is None else (1.5 if D == ("UP" if up else "DOWN") else 0.8 if D == ("up" if up else "down") else -2 if D == ("DOWN" if up else "UP")
                                  else -1 if D == ("down" if up else "up") else 0)
        P.append(["Market", mk, f"NIFTY {X.get('nifty')}% · 15m {X.get('n15')}% · 30m {X.get('n30')}%", mk > 0 if mk else None])
    idx = sym in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY") or mcx
    sg = 1 if up else -1
    sn = (X.get("symsec") or {}).get(sym)
    S = (X.get("sec") or {}).get(sn) if sn else None
    if idx:
        P.append(["Sector", 0.5, "index / MCX", True])
    elif S and S.get("pct") is not None:
        sp = float(S["pct"]) * sg
        v = 1.0 if sp >= 0.3 else 0.5 if sp >= 0.1 else -1.0 if sp <= -0.2 else 0
        P.append(["Sector", v, f"{sn} {S['pct']:+.2f}% ({S.get('up', '–')}/{S.get('n', '–')} up)", sp >= 0.1])
    else:
        P.append(["Sector", 0, "sector data இல்லை", None])
    stp = (X.get("pct") or {}).get(sym)
    if stp is not None and not idx:
        sp = float(stp) * sg
        P.append(["Stock", 1.0 if sp >= 0.3 else -1.0 if sp <= -0.3 else 0, f"{sym} {stp:+.2f}%", sp >= 0.3])
    hm = now_ist().strftime("%H:%M")
    P.append(["Time", -0.5 if hm < "09:30" else -1 if (hm > "14:45" and not mcx) else 0, hm, not (hm > "14:45" and not mcx)])
    q = max(0.0, min(10.0, round(sum(p[1] for p in P), 1)))
    tier = "FIRE" if q >= 8 else "STRONG" if q >= 6.5 else "WEAK" if q >= 5 else "SKIP"
    conf = {"FIRE": "HIGH", "STRONG": "MEDIUM", "WEAK": "LOW", "SKIP": "VERY LOW"}[tier]
    return q, tier, conf, P


def top_calls(calls=None, t=None):
    """Build from the same verified quotes as Rising, outside the HTTP request."""
    from krt import bigvol as BV, commodity as CM, mcxwatch as MW, riser as RS, calls as CL, rising241 as R
    t = t if t is not None else FF.clock()
    nse, mcx=market_open(t) and t.strftime("%H:%M")<"15:30",CM.mcx_open(t)
    if calls is None:
        with CL.CALLS_LOCK:
            calls=[dict(c) for c in (CL.STORE.load().get("calls") or {}).values() if c.get("date")==str(t.date())]
    # No .load(), candle or separate option query from browser polls.
    early=list((getattr(BV,"EARLY",{}) or {}).copy().values()) if nse else []
    syms={c.get("symbol") or c.get("market") for c in calls+early}
    syms.update(c.get("symbol") for c in (RS.STATE.get("live") or []))
    try:
        X=rise_ctx(list(syms-{None})) if nse else {}
    except Exception:
        X={}
    X["mcx"]=MW.tape(t)[0] if mcx else {}
    cap = (load_settings().get("risk") or {}).get("max_risk_per_trade",2500)
    qualified=[]
    from krt import spider as _sp
    try:                                                  # v267: ⭐ good-strategy calls (ACTIVE / IMPROVING / STABLE since 29-12) + 📰 News calls → Rising cards
        from krt.ai import STATE as _AIS, BOX_SKIP as _BSK
        _good = {r["module"] for r in ((_AIS.get("opt") or {}).get("decay") or []) if r["status"] in ("ACTIVE", "IMPROVING", "STABLE") and r["module"] not in _BSK}
    except Exception:
        _good = set()
    calls = [dict(c, good_src=True) if (c.get("source") or c.get("kind")) in _good or "News" in str(c.get("source") or "") else c for c in calls]
    try:
        if NEWSC.get("day") == str(t.date()):
            calls += [dict(x, id=f"NWI|{x['symbol']}|{x['side']}|{x['time']}", source="📰 News Intelligence", kind="NEWSI", good_src=True)
                      for x in NEWSC["list"] if x.get("status") == "OPEN"]
    except Exception:
        pass
    for row in calls:
        try:
            rule=_sp.wl_rule(row, "trident") if row.get("market") and not row.get("symbol") else _sp.wl_rule(row)
            if rule and ((SPD.get("elite") or {}).get(rule["label"]) or {}).get("review"):
                row=dict(row,review_negative=True)
        except (TypeError,KeyError,AttributeError,ValueError):
            pass
        qualified.append(row)
    res=R.board(qualified,early,t,nse=nse,mcx=mcx,duplicate=CL._is_dup_shadow,observed=_observed,
                proven=CL.PROVEN.copy(),live=RS.STATE.get("live") or [],ctx=X,direction=_tc_dir(X),
                rate=_tc_rate,cfg=TC_CFG,risk_cap=cap,last_mcx=CM.CFG["last_entry"],eod=CM.CFG["eod"])
    res["ctx"]={k:X.get(k) for k in ("nifty","n15","n30","nfx","symsec","pct","sec","nsec","mcx")}
    TCC.update(t=time.time(),d=res,day=str(t.date()))
    return res


def _fdx_price(ex, tk, ltp):
    """v242: FOOTDEX websocket ticks keep KRT prices fresh for the same contracts."""
    if ex in ("NFO", "BFO", "MCX") and ltp and ltp > 0:
        FAST_Q[(ex, str(tk))] = (time.time(), FF.price(ltp))


def fdx_start():
    try:
        from krt import footdex as FDX
        def _vix():
            x = (TICK.get("items") or {}).get("INDIA VIX") or {}
            return dict(ltp=x.get("ltp"), pct=x.get("pct"), stamp=x.get("stamp")) if x.get("ltp") else None
        FDX.start(ROOT, get_angel, angel_configured, load_inst, hook=_fdx_price,
                  extra=dict(candles=lambda ex, tk, iv, a, b: get_angel().candles(ex, tk, iv, a, b),
                             quotes_fn=lambda d: get_angel().quotes(d),
                             inst_fn=lambda: load_inst(ROOT / "data" / "cache"), vix_fn=_vix))
    except Exception:
        traceback.print_exc()


def fdx_flow(sym):
    """v255: FOOTDEX order flow of the underlying futures (last 5 completed minutes): buyers / sellers share, delta,
    institution marks (30 min), history odds of T1 (1R). None when FOOTDEX does not watch that symbol."""
    try:
        from krt import footdex as F, footdex_reach as FR
        eng = F._ENGINE
        tape = eng.tapes.get(str(sym).upper()) if eng else None
        if tape is None:
            return None
        m = [a for a in list(tape.minutes)[-5:] if a.c is not None and a.total]
        tot = sum(a.total for a in m)
        if not tot:
            return None
        d = sum(a.delta for a in m)
        buy = (tot + d) / 2
        now = time.time()
        inst = [i for i in tape.__dict__.get("_inst", []) if now - i["t"] <= 1800]
        od = FR._C.get(tape.contract.symbol)
        od = od[1] if od else None
        return {"buy_pct": round(100 * buy / tot), "sell_pct": round(100 - 100 * buy / tot), "delta": round(d), "vol5": round(tot),
                "inst_buy": sum(1 for i in inst if i["side"] == "CE"), "inst_sell": sum(1 for i in inst if i["side"] == "PE"),
                "odds_up": (od or {}).get("UP"), "odds_dn": (od or {}).get("DN")}
    except Exception:
        return None


def rise_enrich(rows, ctx):
    """v255 Rising cards: sector status, buyers/sellers (FOOTDEX), institution share, profit chance, priority
    (MUST WATCH / IMPORTANT / WATCHABLE). A surging sector on the call's side lifts its calls to the top."""
    import re as _re
    sec, symsec = (ctx or {}).get("sec") or {}, (ctx or {}).get("symsec") or {}
    out = []
    for r in rows:
        r = dict(r)
        up = r.get("side") != "PE"
        sn = symsec.get(r.get("symbol"))
        S = sec.get(sn) if sn else None
        if S:
            surge = S.get("surge")
            r["sector"] = {"name": sn, "pct": S.get("pct"), "up": S.get("up"), "n": S.get("n"), "move10": S.get("move10"), "surge": surge,
                           "with": (S.get("pct") or 0) * (1 if up else -1) > 0, "surge_with": bool(surge) and (surge == "UP") == up}
        fl = fdx_flow(r.get("symbol"))
        if fl:
            r["flow"] = dict(fl, agree=(fl["buy_pct"] >= 55) if up else (fl["sell_pct"] >= 55))
        mm = _re.search(r"vol(?:ume)?\s*([0-9.]+)\s*×", str(r.get("src") or "") + " " + " ".join(str(p[2]) for p in (r.get("parts") or [])))
        if mm:
            mult = float(mm.group(1))
            r["inst_share"] = max(0, min(99, round(100 * (1 - 1 / mult)))) if mult > 1 else 0      # share of volume above normal
            r["vol_mult"] = mult
        E = r.get("edge") or {}
        if (E.get("n") or 0) >= 10 and E.get("win") is not None:
            r["chance"] = {"p": E["win"], "n": E["n"], "src": "strategy live record"}
        elif fl and (fl.get("odds_up" if up else "odds_dn") or {}).get("enough"):
            o = fl["odds_up" if up else "odds_dn"]
            r["chance"] = {"p": o["p"][0], "n": o["n"], "src": "same-type breaks, ~20 days (T1 = 1R)"}
        pr = (r.get("q") or 0) + (0.8 if (r.get("sector") or {}).get("surge_with") else 0.3 if (r.get("sector") or {}).get("with") else -0.5 if r.get("sector") else 0) \
            + (0.6 if (r.get("flow") or {}).get("agree") else -0.6 if r.get("flow") else 0) + (1.0 if E.get("hot") else 0) - (0.8 if r.get("warn") else 0)
        r["prio"] = round(pr, 2)
        r["level"] = "MUST WATCH" if pr >= 8.6 and not r.get("warn") else "IMPORTANT" if pr >= 7.6 else "WATCHABLE" if pr >= 6.5 else None
        out.append(r)
    out.sort(key=lambda r: -r["prio"])
    return out


def _top_safe():
    """v242: + the live FOOTDEX paper setup (its own fresh websocket quote) on top of the strategy rows."""
    X = _top_safe0()
    _re_ = globals().get("rise_enrich")                     # v255 (tests run this function standalone)
    if _re_:
        try:
            X = dict(X, rows=_re_(X.get("rows") or [], X.get("ctx") or {}))
        except Exception:
            pass
    try:
        from krt import footdex as FDX
        rows = FDX.krt_rows()
    except Exception:
        rows = []
    if rows:
        X = dict(X, rows=sorted(list(X.get("rows") or []) + rows, key=lambda r: -(r.get("q") or 0)))
        X.pop("pending", None)
    return X


def _top_safe0():
    from krt import commodity as CM
    t=FF.clock()
    snap=TCC.get("d")
    if not snap or TCC.get("day")!=str(t.date()) or time.time()-TCC["t"]>15:
        return {"rows":[],"checked":0,"pending":True}
    nse,mcx=market_open(t) and t.strftime("%H:%M")<"15:30",CM.mcx_open(t)
    # v242: a moving premium must stay on screen — use the latest fresh quote, do not demand
    # the exact price seen when the snapshot was built (that dropped every fast mover).
    rows=[]
    for r in snap["rows"]:
        if not (mcx if r["exch"]=="MCX" else nse):
            continue
        p=_observed(r["exch"],r["token"])
        if not p or not (p>(r.get("sl") or 0)) or (r.get("targets") and p>=r["targets"][0]):
            continue
        e=r.get("entry") or p
        rows.append(dict(r,ltp=p,fe=round((p/e-1)*100,1)))
    return dict(snap,rows=rows)


def _goki_safe(now):
    try:
        return goki_alerts(now)
    except Exception:
        traceback.print_exc()
        return []


def rising_live():
    from krt import riser as RS, crash, adaptive as AD
    now = FF.clock()
    day = str(now.date())
    from krt import pulse, mcxwatch as MW, commodity as CM, trident as TR
    mv = movers_now()
    from krt.fullscan import WARM
    info = dict(FAST_INFO)
    info.update(warm=WARM.state(),charts=globals().get("CHART_QUEUE").qsize() if "CHART_QUEUE" in globals() else 0)
    watch = pulse.options((RW0.get("watch_rows") or {}).copy(), _observed, mv, now) if market_open(now) else []
    age = max(0, int(time.time() - info.pop("at"))) if info.get("at") else None
    st = SPD.get("d") or {}
    checked = SPD.get("day") == day and time.time() - SPD.get("started", 0) < 35
    fresh = age is not None and age <= 22 and info.get("received")
    R = RS.report(day, now)
    commodity = MW.panel(CM,TR.STATE,now,(RW0.get("watch_rows") or {}).copy() if fresh else {},_observed)
    radar = crash.STATE or {}
    alert = None
    if (market_open(now) and FF.recent(f"{day} {TICK.get('t')}", now, 30)
            and radar.get("level") in ("ALERT","WATCH")):
        alert = {"side": radar.get("side"), "level": radar["level"]}
    flow = dict(st.get("flowset") or {}) if checked else {}
    flow.pop("today_rec", None)
    for name in ("best","watch"):
        flow[name] = [r for r in flow.get(name) or [] if fresh and _observed(r.get("exch"), r.get("token"))]
    nse=market_open(now) and now.strftime("%H:%M")<"15:30"
    mcx=bool(commodity["open"])
    moves,events=MW.tape(now) if mcx else ({},[])
    def current(r):
        return bool((mcx if r.get("exch")=="MCX" else nse) and _observed(r.get("exch"),r.get("token")))
    def now_px(rows):
        # v242: keep moving rows, show the latest fresh premium (was: exact-equal price → fast movers vanished)
        out=[]
        for r in rows:
            if current(r):
                out.append(dict(r,ltp=_observed(r.get("exch"),r.get("token"))))
        return out
    for name in ("best","watch"):
        flow[name]=now_px(flow[name])
    return dict(version=APP_VERSION,configured=bool(angel_configured()),time=now.strftime("%H:%M:%S"),age=age,info=info,active=nse,
                live=now_px(R["live"]) if fresh else [],alerts=len(R["alerts"]),radar=alert,
                atm=watch if fresh else [],events=events+list(mv.get("events") or []),mcx=dict(commodity,moves=moves,eod=CM.CFG["eod"],last_entry=CM.CFG["last_entry"]),
                movers={k:mv.get(k) for k in ("up", "dn", "crash", "surge", "n", "asof")},
                flow=flow, checked=checked and st.get("flowset") is not None, health=FAST_HEALTH,
                rjack=st.get("rjack") if checked else None, goki=_goki_safe(now), top=_top_safe(),
                adapt=AD.panel(day, fresh and "rising_quotes" not in LOOP_ERR, _observed),
                errors=[k for k in ("spider","riser","rising_quotes","rising_top","rising_history","mcx_watch","strategy_health","paper_stream","adaptive") if k in LOOP_ERR])


FAST_HEALTH = {}


def adaptive_review():
    from krt import adaptive as AD
    from krt.calls import STORE, CALLS_LOCK
    from krt.ai import charges
    data = STORE.load()
    if STORE.load_failed:
        raise RuntimeError("Waiting for saved history")
    with CALLS_LOCK:
        raw = list((data.get("calls") or {}).values()) + list(data.get("trident") or []) + list(data.get("spider_rise") or [])
        closed = [dict(c) for c in raw if isinstance(c, dict) and c.get("status") not in AD.OPEN]
        previous = dict(data.get("adaptive_v227") or {})
    from krt import learning
    now = FF.clock()
    report = AD.review(closed, previous, now, charges)
    if AD.SNAPSHOT.get("trained")==str(now.date()):
        report["models"] = AD.SNAPSHOT.get("models",{})
    else:
        report["models"] = learning.build(closed,now,charges)
    report["trained"] = str(now.date())
    if report["plans"] != previous:
        with CALLS_LOCK:
            if STORE.data is not data or STORE.load_failed:
                return
            data["adaptive_v227"] = report["plans"]
            STORE.dirty = True
    AD.publish(report)


def adaptive_loop():
    # The quote and candle lanes never run the history evaluation.
    time.sleep(6)
    while True:
        _step("adaptive", adaptive_review)
        time.sleep(60)


def _paper_stream(rows, t, guard):
    from krt import adaptive as AD
    day = str(t.date())
    obs = AD.paper_rows(rows,day,_observed,AD.current(),market_open(t))
    AD.FEED = dict(day=day, rows=obs, guard=guard, clock=t.strftime("%H:%M:%S"), published=time.monotonic())


def _gu_paper(t):
    day = str(t.date())
    snap = GU.get("data") or {}
    if snap.get("day") != day:
        return []
    return [dict(c, status="OPEN", source="Gamma Unwind · " + str(c.get("tier")), date=day, observe=True)
            for c in snap.get("signals") or [] if c.get("tier") in ("WATCHLIST", "STRONG WATCHLIST")
            and FF.recent(f"{day} {c.get('time')}", t, 900)]


def riser_loop():
    """Sample only on the server. A browser refresh never triggers market data."""
    time.sleep(2)
    while True:
        started = time.monotonic()
        try:
            t = FF.clock()
            if t.weekday() < 5 and "09:00" <= t.strftime("%H:%M") <= "23:55":
                from krt import riser as RS
                from krt.calls import STORE as _S, CALLS_LOCK
                from krt.notify import both as _b
                day = str(t.date())
                calls, other, guard = [], [], "Account sync pending"
                if _S.data is not None:
                    RS.restore(_S.data.get("riser"),day)
                if CALLS_LOCK.acquire(timeout=0.12):
                    try:
                        d_ = _S.data
                        if d_ is not None:
                            RS.restore(d_.get("riser"),day)
                            calls = [dict(c) for c in (d_.get("calls") or {}).values() if c.get("date")==day]
                            other = [dict(c) for k in ("trident","spider_rise","mcx_review_v228") for c in (d_.get(k) or []) if isinstance(c,dict) and c.get("date")==day]
                            guard = spider_guard(d_,day,t.strftime("%H:%M"),not market_open(t))
                            LOOP_ERR.pop("rising_history",None)
                    except Exception as exc:
                        LOOP_ERR["rising_history"] = {"time":t.strftime("%H:%M:%S"),"err":type(exc).__name__}
                    finally:
                        CALLS_LOCK.release()
                try:
                    other.extend(_gu_paper(t))
                    extra = _riser_watch(t, calls + other)
                    LOOP_ERR.pop("rising_quotes", None)
                except Exception as exc:
                    LOOP_ERR["rising_quotes"] = {"time": t.strftime("%H:%M:%S"), "err": type(exc).__name__}
                    traceback.print_exc()
                    extra = []
                hold_ = []
                try:
                    ctx_ = _riser_ctx()
                except Exception:
                    ctx_ = None
                # Do not sample a frozen store price as if it were a new observation.
                fresh = []
                for c in (calls+other) if FAST_INFO.get("received") and "rising_quotes" not in LOOP_ERR else ():
                    px = _observed(c.get("exch"), c.get("token"))
                    if px:
                        fresh.append(dict(c, ltp=px,symbol=c.get("symbol") or c.get("market"),
                                          hits=c.get("hits") or c.get("hit") or [],source=c.get("source") or c.get("lead")))
                if _S.data is not None:
                    _step("riser", lambda: hold_.extend(RS.scan(fresh, FF.clock(), _b, extra, ctx_) or []))
                if "rising_quotes" not in LOOP_ERR:
                    _step("rising_top",lambda:top_calls(calls+other,FF.clock()))
                    if "rising_top" in LOOP_ERR:
                        TCC.update(t=0,d=None)
                    _step("paper_stream", lambda: _paper_stream(calls + other, FF.clock(), guard))
                SP_WAKE.set()
                new_ = hold_
                if new_ or time.time() - RISEP["t"] > 300:      # v155: save today's alerts → a restart keeps them
                    if _S.data is not None and CALLS_LOCK.acquire(timeout=0.12):
                        try:
                            _S.data["riser"] = RS.snapshot()
                            _S.dirty = True
                            RISEP["t"] = time.time()
                        finally:
                            CALLS_LOCK.release()
                    else:
                        RISEP["t"] = 0
        except Exception:
            traceback.print_exc()
        time.sleep(max(0.5, 5 - (time.monotonic() - started)))


def spider_loop():
    while True:
        SP_WAKE.wait(8)
        SP_WAKE.clear()
        t = FF.clock()
        if t.weekday() < 5 and "09:15" <= t.strftime("%H:%M") <= "23:55":
            _step("spider", lambda: spider_state(force=True))
            _step("strategy_health", lambda: FAST_HEALTH.update(_strategy_health(str(t.date()))))
            _step("yellow", _yl_cached)
            _step("rise_sector", lambda: rise_ctx([]))
        time.sleep(2)


def riser_state():
    """🚀 rising list + 🧭 coach line + stock volume / OI flow (v113)."""
    from krt import riser as RS_, coach as CO, fullscan as FSm
    R = RS_.report(str(now_ist().date()), FF.clock())
    try:
        from krt.calls import STORE as _S, market_ok, PROVEN
        from krt.ailab import oi_flow
        calls = (_S.load().get("calls") or {})
        fl = {r["symbol"]: r for r in oi_flow((STATE.get("full") or {}).get("oi_buildup"), FSm.C.get("live_q"))}
        live = []
        for r in R.get("live") or []:
            c = dict(calls.get(r["id"]) or {})
            f = fl.get(r["symbol"]) or {}
            q = ((FSm.C.get("live_q") or {}).get(r["symbol"]) or {})
            live.append(dict(r, vr=q.get("vol_ratio"), oi=(f.get("kind") or "") + (f" · {f['flow']}" if f.get("flow") else ""),
                             coach=CO.advise(c, market_ok(c), f.get("side") if f.get("kind") in ("Long Built Up", "Short Built Up") else None, r,
                                             c.get("source") in PROVEN["set"]) if c else None))
        R = dict(R, live=live)
    except Exception:
        traceback.print_exc()
    try:
        day_ = str(now_ist().date())
        if RW0.get("day") == day_:
            R = dict(R, early=sorted((RW0.get("early") or {}).values(), key=lambda x: x.get("last") or "", reverse=True)[:12], lsurge=LSURGE)
    except Exception:
        traceback.print_exc()
    try:
        R = dict(R, ctx=rise_ctx([r.get("symbol") for r in (R.get("live") or []) + (R.get("alerts") or []) + (R.get("early") or []) + (R.get("ai") or [])]))
    except Exception:
        traceback.print_exc()
    try:                                                     # v255: FOOTDEX buyers / sellers for every symbol on the Rising page
        syms = {r.get("symbol") for r in (R.get("live") or []) + (R.get("alerts") or []) + (R.get("early") or []) + (R.get("ai") or []) if r.get("symbol")}
        R = dict(R, oflow={x: f for x in syms for f in [fdx_flow(x)] if f})
    except Exception:
        traceback.print_exc()
    return R


MOVC = {"t": 0, "d": None}


def movers_now():
    """v206 📊 Moneycontrol-style F&O movers from OUR live quotes (no scraping): top gainers / losers · 🔥 Vol Shocker (volume ≥ 2.5× normal
    for this time of day + moving ≥ 1 %) · 🏔 52-week high / 🕳 low (within 0.5 %). tags[symbol] = list of badges used by the Rising cards."""
    now = FF.clock()
    if MOVC["d"] and time.time() - MOVC["t"] < 1 and MOVC.get("day") == str(now.date()):
        return MOVC["d"]
    from krt import fullscan as FSm
    stamp, book = FSm.C.get("rising_spot") or (None, None)
    lq = (book or {}) if market_open(now) and FF.recent(stamp, now, 95) else {}
    from krt.pulse import LIVE
    stream, events = LIVE.view(now) if market_open(now) else ({},[])
    if stream:
        # Never re-stamp old rows just because another stock got a newer quote.
        lq = {k:dict(v,vol_ratio=(lq.get(k) or {}).get("vol_ratio")) for k,v in stream.items()}
        stamp = max(v["stamp"] for v in stream.values())
        stamp = f"{now.date()} {stamp}"
    hl = FSm.C.get("hl52") or {}
    rows = []
    for k, v in lq.items():
        if not isinstance(v, dict) or v.get("pct") is None or not v.get("ltp") or k in WT_IDX:
            continue
        h_ = hl.get(k) or (None, None)
        rows.append({"symbol": k, "ltp": v["ltp"], "pct": round(float(v["pct"]), 2), "vr": v.get("vol_ratio"),
                     "hi52": h_[0], "lo52": h_[1]})
    up = sorted([r for r in rows if r["pct"] > 0], key=lambda r: -r["pct"])[:10]
    dn = sorted([r for r in rows if r["pct"] < 0], key=lambda r: r["pct"])[:10]
    vs = sorted([r for r in rows if (r["vr"] or 0) >= 2.5 and abs(r["pct"]) >= 1], key=lambda r: -(r["vr"] or 0))[:10]
    h52 = [r for r in rows if r["hi52"] and r["ltp"] >= r["hi52"] * 0.995 and r["pct"] > 0]
    l52 = [r for r in rows if r["lo52"] and r["ltp"] <= r["lo52"] * 1.005 and r["pct"] < 0]
    tags = {}
    for i, r in enumerate(up):
        tags.setdefault(r["symbol"], []).append(f"G{i + 1}")
    for i, r in enumerate(dn):
        tags.setdefault(r["symbol"], []).append(f"L{i + 1}")
    for r in vs:
        tags.setdefault(r["symbol"], []).append(f"VS{r['vr']}")
    for r in h52:
        tags.setdefault(r["symbol"], []).append("H52")
    for r in l52:
        tags.setdefault(r["symbol"], []).append("L52")
    if stream:
        crash = [dict(r,drop=stream[r["symbol"]]["drop"]) for r in rows if stream[r["symbol"]]["trend"]=="CRASH"]
        crash.sort(key=lambda r:(r["drop"],r["pct"]))
    else:
        crash = FF.crashes(FAST_PEAK, rows, pd.Timestamp(stamp)) if lq else []
    surge = [dict(r,jump=stream[r["symbol"]]["jump"]) for r in rows if (stream.get(r["symbol"]) or {}).get("trend")=="SURGE"]
    surge.sort(key=lambda r:(-r["jump"],-r["pct"]))
    for r in surge:
        tags.setdefault(r["symbol"], []).insert(0, "SURGE")
    for r in crash:
        tags.setdefault(r["symbol"], []).insert(0, "CRASH")
    MOVC.update(t=time.time(), day=str(now.date()), d={"crash": crash, "surge":surge, "events":events, "asof": str(stamp)[11:19] if lq else None, "up": up, "dn": dn, "vs": vs, "h52": h52[:10], "l52": l52[:10], "tags": tags, "n": len(rows)})
    return MOVC["d"]


MOVW = {"t": 0, "items": {}}


def _mover_strikes(t):
    mv = movers_now()
    if not mv.get("n"):
        return {}
    key = (str(t.date()), tuple((r["symbol"], r["ltp"]) for k in ("up", "dn", "crash", "surge", "vs", "l52", "h52") for r in mv.get(k, [])))
    if MOVW.get("key") != key or not MOVW["items"] or time.time() - MOVW["t"] > 45:
        inst = load_inst(ROOT / "data" / "cache")
        MOVW.update(key=key, t=time.time(), items=FF.atm(mv, inst["opts"], str(t.date())))
    return MOVW["items"]


SECH = {"day": None, "h": {}, "seen": {}}
SURGE = {"min": 0.4, "strong": 0.8}                  # sector average move in ~10 min (percentage points)
SEC_EXTRA = {s_: "Consumption" for s_ in ("PGEL", "DIXON", "AMBER", "KAYNES", "BLUESTARCO", "VOLTAS", "HAVELLS", "CROMPTON", "WHIRLPOOL",
                                                "KEI", "POLYCAB", "SYRMA", "VGUARD", "TITAGARH", "CGPOWER")}


def rise_ctx(syms):
    """v204 🚀 Rising-now confidence context: every symbol's sector LIVE (average % of the sector's F&O stocks from live quotes, how many up),
    sector rank, NIFTY % + its last 15 min (5-min candles) so a reversal shows before you buy, and the stock's own % now."""
    from krt import fullscan as FSm
    from krt.money import SECTOR as _SEC
    sec_of = dict(SEC_EXTRA)
    sec_of.update({k: v for k, v in _SEC.items()})
    now=FF.clock()
    stamp,book=FSm.C.get("rising_spot") or (FSm.C.get("live_q_t"),FSm.C.get("live_q"))
    lq=dict(book or {}) if market_open(now) and FF.recent(stamp,now,95) else {}
    if market_open(now):
        lq.update(PULSE.LIVE.view(now)[0])
    pct={k:float(v["pct"]) for k,v in lq.items() if isinstance(v,dict) and v.get("pct") is not None}
    for k,v in (TICK.get("items") or {}).copy().items():
        if isinstance(v,dict) and v.get("pct") is not None and FF.recent(v.get("stamp"),now,35):
            pct[k]=float(v["pct"])
    agg = {}
    for sym_, sc_ in sec_of.items():
        if sym_ in pct:
            a_ = agg.setdefault(sc_, [])
            a_.append(pct[sym_])
    sec = {k: {"pct": round(sum(v) / len(v), 2), "up": sum(1 for x in v if x > 0), "n": len(v)} for k, v in agg.items() if len(v) >= 2}
    for i, k in enumerate(sorted(sec, key=lambda k: -sec[k]["pct"])):
        sec[k]["rank"] = i + 1
    n15 = n30 = nfx = None
    try:
        nf = (WT["frames"].get("NIFTY") or (0, None))[1]
        if nf is None or not len(nf):
            nf = _tri_d5("NIFTY", now_ist())
        if nf is not None and len(nf) >= 4:
            n15 = round(float((nf["close"].iloc[-1] / nf["close"].iloc[-4] - 1) * 100), 2)
        # v239: 30-min change, today's high / low and the live price → the page light catches a slow grind (−140 pts, then back to 0)
        if nf is not None and len(nf) >= 7:
            n30 = round(float((nf["close"].iloc[-1] / nf["close"].iloc[-7] - 1) * 100), 2)
        if nf is not None and len(nf):
            td_ = nf[nf.index.normalize() == nf.index[-1].normalize()]
            lt_ = (TICK.get("items") or {}).get("NIFTY") or {}
            px_ = float(lt_.get("ltp") or nf["close"].iloc[-1])
            ck_ = FF.clock()
            if len(td_) and FF.recent(f"{ck_.date()} {TICK.get('t')}", ck_, 60):
                nhi, nlo = max(float(td_["high"].max()), px_), min(float(td_["low"].min()), px_)
                nfx = {"ltp": round(px_, 2), "hi": round(nhi, 2), "lo": round(nlo, 2),
                       "off_hi": round((px_ / nhi - 1) * 100, 2), "off_lo": round((px_ / nlo - 1) * 100, 2)}
    except Exception:
        pass
    # v204 💡 sector SURGE — sector average jumped ≥ 0.4 pp in ~10 min (history kept in memory, updated every Rising pass)
    now_ = time.time()
    day_ = str(now_ist().date())
    if SECH["day"] != day_:
        SECH.update(day=day_, h={})
    for k, v in sec.items():
        h_ = SECH["h"].setdefault(k, [])
        if not h_ or now_ - h_[-1][0] >= 20:
            h_.append((now_, v["pct"]))
        while h_ and now_ - h_[0][0] > 20 * 60:
            h_.pop(0)
        past = [p_ for t_, p_ in h_ if 6 * 60 <= now_ - t_ <= 14 * 60]
        if past:
            mv = round(v["pct"] - past[0], 2)
            v["move10"] = mv
            if abs(mv) >= SURGE["min"]:
                v["surge"] = "UP" if mv > 0 else "DOWN"
                v["surge_strong"] = abs(mv) >= SURGE["strong"]
                SECH.setdefault("seen", {})[k] = (now_, v["surge"], mv)
        seen_ = (SECH.get("seen") or {}).get(k)
        if "surge" not in v and seen_ and now_ - seen_[0] < 15 * 60 and seen_[2] * (v["pct"] - (past[0] if past else v["pct"])) >= 0:
            v["surge"], v["surge_strong"], v["move10"] = seen_[1], abs(seen_[2]) >= SURGE["strong"], v.get("move10", seen_[2])   # light stays 15 min
    want = {x for x in syms if x}
    mv = movers_now()
    return {"nifty": pct.get("NIFTY"), "n15": n15, "n30": n30, "nfx": nfx, "nsec": len(sec), "sec": sec, "surge_cfg": SURGE, "movers": mv,
            "tags": {x: mv["tags"].get(x) for x in want if mv["tags"].get(x)},
            "symsec": {x: sec_of.get(x) for x in want}, "pct": {x: pct.get(x) for x in want}}


HPC = {"t": 0, "d": None}


def hp_state():
    if time.time() - HPC["t"] > 10:
        try:
            from krt import highprofit as HP, riser as RS
            from krt.calls import STORE as _S
            HPC.update(t=time.time(), d=HP.report(_S.load(), str(now_ist().date()), RS.STATE.get("live")))
        except Exception as e:
            HPC.update(t=time.time(), d={"err": str(e)[:200]})
    return HPC["d"]


def light_loop():
    """v105: 🤖 Best Picks · 🌡 Mood · 🧠 Brain every 60 s on their OWN thread — they used to wait behind the heavy API chain
    (autolab / enter scan / chains …) and were skipped whenever anything before them failed."""
    time.sleep(20)
    while True:
        try:
            t = now_ist()
            hm = t.strftime("%H:%M")
            if t.weekday() < 5 and "09:15" <= hm <= "23:55":
                _step("bestpicks", lambda: bp_run(t))
                _step("mood", lambda: mood_run(t))
                _step("brain", lambda: brain_run(t))
                if not mem_high():                             # v112: under memory pressure skip the optional AI layers this minute
                    _step("jarvis_brain", lambda: jbrain_run(t))   # 🧠 regime + learning + mistakes + level maps
                    _step("jarvis", lambda: jarvis_run(t))     # 🤖 JARVIS — Boss of the Boss calls
                    _step("dhasvanth", lambda: dhas_run(t))    # 🏹 DHASVANTH — 9.5 checklist for the 5 best strategies
                mem_guard("light")
        except Exception:
            traceback.print_exc()
        time.sleep(60)


def prebreak_loop():
    """🔭 Pre-Breakout Radar — market நேரத்தில் 60 sec-க்கு ஒருமுறை (daily bars + live quotes; candle API call இல்லை)."""
    global ANGEL
    while True:
        time.sleep(60)
        try:
            t = now_ist()
            if not (angel_configured() and market_open(t)) or GOKI_RUN.get("running"):
                continue
            from krt import ailab as AL
            from krt.angel_api import Angel
            from krt.instruments import load as load_inst
            ANGEL = ANGEL or Angel.shared()
            def prebreak_checked():
                from krt import fullscan as FS
                if not FF.recent(FS.C.get("live_q_t"),t,180):
                    SG259.note("pre",t,"⚠ stock batch older than 3 min (scan still runs)")
                radar = AL.prebreak_run(ANGEL,load_inst(ROOT / "data" / "cache"),t,STATE.get("full") or {}) or {}
                picks = radar.get("rows") or []
                SG259.scan("pre",t,f"{len(picks)} watched · {sum(r.get('status')=='BREAKING' for r in picks)} breaking")
            _step("prebreak",prebreak_checked)
            if LOOP_ERR.get("prebreak"):
                SG259.scan("pre",t,"Radar scan error")
            from krt.calls import STORE as _S0                # v105: every step isolated — one failure no longer skips the rest
            inst_ = load_inst(ROOT / "data" / "cache")
            _calls = lambda: list((_S0.load().get("calls") or {}).values())
            _step("autolab", lambda: AL.autolab_run(ANGEL, inst_, t, _calls(), STATE.get("full") or {}))
            _step("enter_scan", lambda: AL.enter_scan(ANGEL, inst_, t, STATE.get("full") or {}, _calls()))
            _step("enter_chains", lambda: AL.enter_chains(ANGEL, inst_, t))
            def _dp():
                from krt import daypicks as DP
                from krt.notify import both as _both
                DP.run(ANGEL, t, _calls(), _both)
            _step("daypicks", _dp)
            def _fp():
                from krt import footprint as FPM, bestpicks as _BPm
                from krt.ai import STATE as _AST
                from krt.notify import both as _bothf
                FPM.scan(ANGEL, inst_, t, _calls(), (_AST.get("risk") or {}).get("dir"),
                         extra=[r["symbol"] for r in (_BPm.STATE.get("rows") or [])[:6]], send=_bothf)
            _step("footprint", _fp)
            def _spr():
                from krt import spreads as SPR
                _ix = (STATE.get("full") or {}).get("index") or []
                SPR.run(ANGEL, t, _ix, next((x.get("pct") for x in _ix if x.get("index") == "NIFTY"), 0))
            _step("spreads", _spr)
            EVC["t"] = 0
            LAB["t"] = 0
            try:                                     # 🎯 DSK — 1–3 high-quality picks
                from krt import dsk as DS
                from krt.ai import STATE as AST
                from krt.calls import STORE as _S
                lr = lab_report() or {}
                DS.run(list((_S.load().get("calls") or {}).values()), STATE.get("full") or {}, t, AST.get("risk") or {}, lr.get("brain") or {})
            except Exception:
                traceback.print_exc()
        except Exception:
            traceback.print_exc()


def keepalive_loop():
    """😴 Render free plan: 15 நிமிடம் யாரும் site திறக்கலைன்னா server தூங்கிடும் → scan / calls / notifications நின்னுடும்
    (மாலை 6 மணிக்கு மேல் commodity calls வராதது இதனால் தான் இருக்கலாம்). Market நேரத்தில் 10 நிமிடத்துக்கு ஒருமுறை தன்னையே ping."""
    import urllib.request
    url = (os.getenv("RENDER_EXTERNAL_URL") or os.getenv("KEEPALIVE_URL") or "").rstrip("/")
    if not url:
        return
    while True:
        time.sleep(600)
        try:
            from krt import commodity as CM
            t = now_ist()
            if market_open(t) or CM.mcx_open(t) or ("08:45" <= t.strftime("%H:%M") <= "09:15" and t.weekday() < 5):
                urllib.request.urlopen(url + "/health", timeout=20).read()
                KEEP["t"] = real_hms()
        except Exception as e:
            KEEP["err"] = str(e)[:120]


KEEP = {"t": None, "err": None}
GOKI_RUN = {"running": False, "start": None, "done": None, "secs": None}
TICK = {"t": None, "items": {}, "err": None}


def tick_loop():
    """⚡ Live ticker: NIFTY / BANKNIFTY / FINNIFTY / SENSEX + MCX futures — 2 sec-க்கு ஒரு Angel quote (ஒரே call)."""
    global ANGEL
    while True:
        time.sleep(2)
        try:
            t = now_ist()
            from krt import commodity as CM
            nse, mcx = market_open(t), CM.mcx_open(t)
            if not angel_configured() or not (nse or mcx):
                continue
            from krt.angel_api import Angel
            from krt.instruments import INDEX_SPOT, load as load_inst
            ANGEL = ANGEL or Angel.shared()
            req, names = {}, {}
            if nse:
                for n, (ex, tok) in INDEX_SPOT.items():
                    req.setdefault(ex, []).append(tok)
                    names[tok] = n
                req.setdefault("NSE", []).append("99926017")          # India VIX (crash radar) — data வரலைன்னா skip
                names["99926017"] = "INDIA VIX"
            if mcx:
                inst = load_inst(ROOT / "data" / "cache")
                for n in CM.CFG["watch"]:
                    f = CM._fut(inst, n)
                    if f:
                        req.setdefault("MCX", []).append(f[0])
                        names[f[0]] = n
            if nse:                                  # 👣 footprint universe tokens — அதே request-ல் (extra API call இல்லை)
                try:
                    from krt import footprint as FPM
                    for ex, tks in FPM.tokens().items():
                        req.setdefault(ex, []).extend(tks)
                except Exception:
                    pass
            stamp = FF.clock()
            extra_spots = PULSE.LIVE.fill(req,stamp) if nse else {}
            with ANGEL.priority():
                qs = ANGEL.quotes(req) if req else {}
            stamp = FF.clock()
            if mcx and qs:
                from krt import mcxwatch as MW
                MW.update(names,qs,stamp,CM.CFG["watch"])
            if extra_spots and qs:
                PULSE.LIVE.ingest(qs,stamp,extra_spots)
                if time.time() - RADAR_T[0] >= 5:            # v256 📡 radar: opening ranges, level breaks, retests, sector history
                    RADAR_T[0] = time.time()
                    try:
                        radar_rows(update=True)
                    except Exception:
                        pass
            if nse and qs:
                valid = {tk for tk in names if PULSE.feed_time(qs.get(tk) or {},stamp,30) is not None}
                qs = {tk:q for tk,q in qs.items() if tk not in names or tk in valid}
            if not qs or (nse and not (qs.get(INDEX_SPOT["NIFTY"][1]) or {}).get("ltp")):
                TICK["err"] = "Quote pending · last tick retained"
                continue
            for tok, q in qs.items():
                n = names.get(tok)
                if n and q.get("ltp"):
                    TICK["items"][n] = {"ltp": float(q["ltp"]), "pct": round(float(q.get("percentChange") or 0), 2),
                                        "stamp":str(PULSE.feed_time(q,stamp,30) or ""),"chg":round(float(q.get("netChange") or 0),2),"mcx":n not in INDEX_SPOT and n!="INDIA VIX"}
            TICK.update(t=real_hms(), err=None)
            if nse:
                try:
                    FPM.feed(qs, t)
                    FPM.STATE["feed_t"] = str(t)[:19]
                except Exception:
                    pass
                try:                                 # ⚠ crash / surge radar (API call இல்லை)
                    from krt import crash as CRH
                    from krt.ai import STATE as _AST3
                    from krt.notify import both as _both3
                    _nf = next((x for x in (STATE.get("full") or {}).get("index") or [] if x.get("index") == "NIFTY"), {})
                    if str((STATE.get("full") or {}).get("session") or "")[:10] == str(t.date()):
                        CRH.seed_day(t, _nf.get("day_high"), _nf.get("day_low"))     # v131: day high survives a restart (slow-bleed signal)
                    CRH.tick({names[k]:TICK["items"][names[k]] for k in valid if names[k] in TICK["items"]}, t, _AST3.get("risk") or {}, ((FPM.STATE.get("bars") or {}).get("NIFTY") or {}).get(1), _both3,
                             ((FPM.STATE.get("bars") or {}).get("BANKNIFTY") or {}).get(1))
                except Exception:
                    pass
            if nse:
                try:                                 # 🗺 v133 level roadmap — keep live index ticks (no API call)
                    from krt import roadmap as RMP
                    for n_ in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX"):
                        RMP.push(n_, t, (TICK["items"].get(n_) or {}).get("ltp"))
                except Exception:
                    pass
            try:                                     # v110: market filters use LIVE NIFTY % (was Friday's % until the deep scan finished)
                from krt.calls import MARKET as _MKT
                if (TICK["items"].get("NIFTY") or {}).get("ltp") and nse:
                    _MKT.update(nifty_pct=TICK["items"]["NIFTY"]["pct"], nifty_live_t=time.time(),
                                idx_pct={k_: float(v_["pct"]) for k_, v_ in TICK["items"].items()
                                         if k_ in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX") and isinstance(v_, dict) and v_.get("pct") is not None})
            except Exception:
                pass
        except Exception as e:
            TICK["err"] = str(e)[:120]
            time.sleep(5)


def mannan_loop():
    """👑 Jackpot Mannan — Index + Stock Options: 5-min candle முடிஞ்சு 1 நிமிடம் 25 sec-ல் (9:21–15:26). Commodity → mcx_loop-ல்."""
    global ANGEL
    done, trk = None, 0
    while True:
        time.sleep(5)
        try:
            real = pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None)
            t = real.floor("1min")
            if angel_configured() and market_open(t) and time.time() - trk >= 30:     # 📋 setups LTP / result — 30 sec
                trk = time.time()
                try:
                    from krt import mannan as MN
                    from krt.angel_api import Angel
                    ANGEL = ANGEL or Angel.shared()
                    MN.track_setups(ANGEL, t)
                except Exception:
                    traceback.print_exc()
            # V11: candle முடிஞ்சு ~20 sec-ல் முதல் scan (:00:20) + late data-க்கு 2-வது pass (:01:25)
            slot_a = t.minute % 5 == 0 and real.second >= 20
            slot_b = t.minute % 5 == 1 and real.second >= 25
            if not angel_configured() or not (slot_a or slot_b) or done == t or not market_open(t):
                continue
            if not ("09:20" <= t.strftime("%H:%M") <= "15:26") or GOKI_RUN.get("running"):
                continue
            done = t
            from krt import mannan as MN
            from krt.angel_api import Angel
            from krt.instruments import load as load_inst
            from krt import fullscan as FS
            ANGEL = ANGEL or Angel.shared()
            inst = load_inst(ROOT / "data" / "cache")
            full = STATE.get("full") or {}
            for seg, fn in (("IDX", lambda: MN.run_index(ANGEL, inst, full, t)),
                            ("STK", lambda: MN.run_stocks(ANGEL, inst, full, FS.C.get("live_q") or {}, t))):
                try:
                    fn()
                except Exception as e:
                    MN.STATE[seg]["err"] = str(e)[:200]
                    traceback.print_exc()
            try:
                from krt.notify import notify_tick
                notify_tick(t)                          # 📲 Mannan calls / setups உடனே phone-க்கு
            except Exception:
                traceback.print_exc()
        except Exception:
            traceback.print_exc()


JRN = {"t": 0, "d": None}


def journal():
    if time.time() - JRN["t"] > 30:
        try:
            from krt.ai import trade_journal
            from krt.calls import STORE as _S
            JRN.update(t=time.time(), d=trade_journal(list((_S.load().get("calls") or {}).values())))
        except Exception as e:
            JRN.update(t=time.time(), d={"err": str(e)[:200]})
    return JRN["d"]


PHIST = {"t": 0, "d": None}


def pink_hist():
    if time.time() - PHIST["t"] > 15:
        try:
            from krt.ai import pink_history
            from krt.calls import STORE as _S
            PHIST.update(t=time.time(), d=pink_history(list((_S.load().get("calls") or {}).values())))
        except Exception as e:
            PHIST.update(t=time.time(), d={"err": str(e)[:200]})
    return PHIST["d"]


def radar_state():
    try:
        from krt.newsradar import STATE as RS
        return RS
    except Exception as e:
        return {"err": str(e)[:200]}


MREP = {"t": 0, "d": None}


def mannan_report():
    if time.time() - MREP["t"] > 5:
        try:
            from krt import mannan as MN
            from krt import fullscan as FS
            lp = {k: q.get("ltp") for k, q in (FS.C.get("live_q") or {}).items() if q.get("ltp")}
            for x in (STATE.get("full") or {}).get("index") or []:
                if x.get("spot"):
                    lp[x["index"]] = x["spot"]
            MREP.update(t=time.time(), d=MN.report(lp))
        except Exception as e:
            MREP.update(t=time.time(), d={"err": str(e)[:200]})
    return MREP["d"]


def real_hms():
    return pd.Timestamp.now(tz="Asia/Kolkata").strftime("%H:%M:%S")


ICT_WATCH = ["NIFTY", "BANKNIFTY", "SENSEX"]


def intel_loop():
    """v235 🧠 ADVANCE ALERT ENGINE — keeps the ICT setup memory running without the page open: NIFTY · BANKNIFTY · SENSEX
    + the last 2 symbols you opened (MCX ones in MCX hours). Every 30 s it re-uses the 90-s analysis cache (≈1 candle call per
    symbol per 90 s) and checks the live price for the two 'approaching' alerts. Market hours only; never places an order."""
    from krt import intel as IN
    while True:
        time.sleep(45)
        try:
            t = now_ist()
            if t.weekday() >= 5 or not angel_configured():
                continue
            hm = t.strftime("%H:%M")
            # v237: background = indexes (+ an MCX symbol you opened, after 15:30) only, and only when the Angel budget is free —
            # stock symbols are analysed when you open them, never in the background (saves candle calls for the live scans)
            syms = list(dict.fromkeys(ICT_WATCH + [x for x in INTEL["recent"][:2] if x in IN.IDX or x in IN.MCX or x in WT_MCX]))
            if not _bg_heavy_ok():
                continue
            for sym in syms:
                mcx = sym in IN.MCX or sym in WT_MCX
                if (mcx and not ("15:30" <= hm <= "23:30")) or (not mcx and not ("09:15" <= hm <= "15:32")):
                    continue
                try:
                    an = get_angel()
                    if hasattr(an, "paused") and an.paused("candle"):
                        break
                    intel_get(sym)
                except Exception:
                    traceback.print_exc()
                time.sleep(2)
        except Exception:
            traceback.print_exc()


def elite_loop():
    """👑 Elite: ஒவ்வொரு 15-min candle முடிந்த 1 நிமிடத்தில் (9:31, 9:46, 10:01…) — deep scan-க்கு காத்திருக்காது."""
    global ANGEL
    done = None
    while True:
        time.sleep(5)             # 15→5 sec: candle முடிஞ்சதும் சீக்கிரம் start
        try:
            t = now_ist()
            slot = t.floor("15min")
            if not (market_open(t) and angel_configured() and STATE.get("full")) or t.minute % 15 != 1 or done == slot:
                continue
            done = slot
            from krt.angel_api import Angel
            from krt.fullscan import run_elite_fast
            ANGEL = ANGEL or Angel.shared()
            t0_ = time.time()
            GOKI_RUN.update(running=True, start=real_hms())
            try:
                with ANGEL.priority():          # Goki gets a priority turn, other queues keep moving
                    new_ = run_elite_fast(ANGEL, STATE["full"])
            finally:
                GOKI_RUN.update(running=False, done=real_hms(), secs=round(time.time() - t0_))
            g_ = (new_ or {}).get("goki")
            if isinstance(g_, dict):
                g_.update(done=GOKI_RUN["done"], secs=GOKI_RUN["secs"])
            cur_ = STATE.get("full")
            if cur_ is not new_ and isinstance(cur_, dict) and isinstance(new_, dict):
                cur_.update(goki=new_.get("goki"), elite=new_.get("elite"))   # deep scan நடுவில் STATE['full']-ஐ மாத்தியிருந்தா அதை அழிக்காம merge
            else:
                STATE["full"] = new_
        except Exception:
            traceback.print_exc()


def prepare_history():
    from krt.fullscan import WARM
    while True:
        WARM.wake.wait(5)
        WARM.wake.clear()
        try:
            t=FF.clock()
            if not market_open(t) or not angel_configured() or WARM.day!=t.normalize():
                continue
            ag=get_angel()
            while not ag.paused("candle") and market_open(FF.clock()) and WARM.day==FF.clock().normalize():
                if not WARM.one(ag):
                    break
                time.sleep(.05)
            LOOP_ERR.pop("daily_warm",None)
        except Exception as exc:
            LOOP_ERR["daily_warm"]={"err":type(exc).__name__,"time":real_hms()}
            time.sleep(5)


def scheduler():
    """Market நேரத்தில் ஒவ்வொரு 15-min candle முடிந்த 1 நிமிடம் கழித்து auto scan."""
    while True:
        t = now_ist()
        slot = t.floor("15min")
        if market_open(t) and t.minute % 15 == 1 and STATE["slot"] != slot and angel_configured():
            STATE["slot"] = slot
            threading.Thread(target=do_scan, daemon=True).start()
        fslot = t.floor("5min")
        from krt.fullscan import WARM
        if market_open(t) and t.minute % 5 == 1 and STATE["fslot"] != fslot and angel_configured():
            STATE["fslot"] = fslot
            threading.Thread(target=do_full, daemon=True).start()
        elif (market_open(t) and angel_configured() and not STATE["full_running"] and t.minute % 5 != 0 and STATE.get("full_last")
              and (t - pd.Timestamp(STATE["full_last"])).total_seconds() > 330):
            STATE["fslot"] = fslot                           # v272: a scan that ran past its 5-min slot → next one starts at once (no 5-min wait)
            threading.Thread(target=do_full, daemon=True).start()
        elif (market_open(t) and angel_configured() and not STATE["full_running"] and t.minute%5 != 0
              and WARM.due(FF.clock().normalize()) and not get_angel().paused("quote")):
            WARM.last=time.monotonic()
            threading.Thread(target=do_full,daemon=True).start()
        time.sleep(15)


def next_auto():
    """Full scan: market நேரத்தில் 5 நிமிடத்துக்கு ஒருமுறை (முந்தைய scan முடிந்திருந்தால்)."""
    t = now_ist()
    for i in range(1, 60 * 24 * 4):
        c = t + pd.Timedelta(minutes=i)
        if c.minute % 5 == 1 and market_open(c):
            return str(c)
    return None


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _send_status(self):
        b = STC["b"]
        if "gzip" in (self.headers.get("Accept-Encoding") or ""):
            if STC["gz"] is None:
                import gzip
                STC["gz"] = gzip.compress(b, 5)
            g = STC["gz"]
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(g)))
            self.end_headers()
            self.wfile.write(g)
            return
        return self._send(200, b)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def _auth_ok(self):
        if not APP_PASSWORD:
            return True  # password set பண்ணலைன்னா login இல்லாமல் திறக்கும்
        h = self.headers.get("Authorization", "")
        if h.startswith("Basic "):
            try:
                _, pw = base64.b64decode(h[6:]).decode("utf-8").split(":", 1)
                return pw == APP_PASSWORD
            except Exception:
                return False
        return False

    def _deny(self):
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="KRT Terminal"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):                                   # v105: a crash returns a JSON error (Render showed a dropped connection as 502)
        try:
            return self._do_GET()
        except Exception as e:
            traceback.print_exc()
            try:
                return self._send(500, _json({"ok": False, "msg": f"Server error: {type(e).__name__}: {str(e)[:200]}", "answer": f"Server error: {type(e).__name__}: {str(e)[:200]}"}))
            except Exception:
                pass

    def do_POST(self):
        STC["t"] = 0                                     # v112: next status shows the change at once
        try:
            return self._do_POST()
        except Exception as e:
            traceback.print_exc()
            try:
                return self._send(500, _json({"ok": False, "msg": f"Server error: {type(e).__name__}: {str(e)[:200]}", "answer": f"Server error: {type(e).__name__}: {str(e)[:200]}"}))
            except Exception:
                pass

    def _do_GET(self):
        if self.path == "/health":
            return self._send(200, "ok", "text/plain")
        # 📲 service worker / manifest / icon — secret இல்லை, login இல்லாம (phone push register-க்கு)
        if self.path.startswith("/lwc.js"):              # v210 TradingView Lightweight Charts (Apache-2.0), served locally
            return self._send(200, (ROOT / "web" / "lwc.js").read_bytes(), "application/javascript; charset=utf-8")
        if self.path in ("/sw.js", "/manifest.json", "/icon.svg"):
            ct = {"/sw.js": "application/javascript; charset=utf-8", "/manifest.json": "application/manifest+json", "/icon.svg": "image/svg+xml"}[self.path]
            return self._send(200, (ROOT / "web" / self.path.lstrip("/")).read_bytes(), ct)
        if not self._auth_ok():
            return self._deny()
        if self.path.startswith("/api/footdex") or self.path.startswith("/footdex.js"):   # v242 FOOTDEX volume profile (paper)
            from krt import footdex as FDX
            return FDX.route(self)
        if self.path in ("/", "/index.html"):
            return self._send(200, (ROOT / "web" / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/api/push/key":
            try:
                from krt import notify as NT
                _, pub = NT.vapid()
                return self._send(200, _json({"ok": True, "key": pub, "subs": len(NT.subs()), "state": NT.STATE}))
            except Exception as e:
                return self._send(200, _json({"ok": False, "msg": f"Push setup பிழை: {e} (requirements.txt-ல் pywebpush இருக்கா?)"}))
        if self.path.startswith("/api/cc/"):            # 🏛 v121 Command Center: real option chain + strike premium chart
            from urllib.parse import urlparse, parse_qs
            qq = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            if not angel_configured():
                return self._send(200, _json({"ok": False, "msg": "Angel One not configured — no live data (nothing is made up)."}))
            try:
                from krt import command as CMD
                from krt.instruments import load as load_inst
                if self.path.startswith("/api/cc/chain"):
                    sym = str(qq.get("symbol") or "").upper()
                    r_ = CMD._c(f"ch|{sym}|{qq.get('expiry')}", 15, lambda: CMD.chain(get_angel(), load_inst(ROOT / "data" / "cache"), sym, qq.get("expiry")))
                    return self._send(200, _json(r_))
                if self.path.startswith("/api/cc/levels"):
                    sym = str(qq.get("symbol") or "").upper()

                    def _lh():
                        from krt import levelhist as LH
                        from krt.instruments import INDEX_SPOT
                        inst_ = load_inst(ROOT / "data" / "cache")
                        ex, tok = INDEX_SPOT[sym] if sym in INDEX_SPOT else ("NSE", (inst_.get("eq") or {}).get(sym))
                        if not tok:
                            return {"ok": False, "msg": f"{sym}: no token"}
                        t0 = now_ist().tz_localize(None)
                        df = get_angel().candles(ex, tok, "ONE_DAY", t0 - pd.Timedelta(days=740), t0)
                        if df is None or len(df) < 120:
                            return {"ok": False, "msg": f"{sym}: not enough daily history from Angel"}
                        if market_open(now_ist()):
                            df = df[df.index.date < t0.date()]          # today's daily candle is not closed yet
                        from krt import fullscan as FSm
                        px = (FSm.C.get("live_q") or {}).get(sym, {}).get("ltp")
                        r_ = LH.analyse(df, px)
                        return dict(r_ or {}, ok=bool(r_), symbol=sym, msg=None if r_ else "not enough history")
                    return self._send(200, _json(CMD._c(f"lh|{sym}", 6 * 3600 if not market_open(now_ist()) else 1800, _lh)))
                if self.path.startswith("/api/cc/opt"):
                    lot = float(qq["lot"]) if qq.get("lot") else None
                    return self._send(200, _json(CMD.opt_candles(get_angel(), qq.get("exch") or "NFO", str(qq.get("token") or ""), qq.get("tf") or "5", lot)))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"ok": False, "msg": str(e)[:150]}))
            return self._send(404, _json({"ok": False}))
        if self.path.startswith("/api/intel"):            # 🧠 v229: back — read-only, user-priority Angel lane
            from urllib.parse import urlparse, parse_qs
            qq = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            if qq.get("list"):
                try:
                    inst_ = load_inst(ROOT / "data" / "cache")
                    return self._send(200, _json({"idx": list(WT_IDX), "mcx": list(WT_MCX), "fno": sorted(n for n in (inst_.get("fno") or []) if n in (inst_.get("eq") or {}))}))
                except Exception:
                    return self._send(200, _json({"idx": list(WT_IDX), "mcx": list(WT_MCX), "fno": []}))
            if qq.get("alerts"):                             # v235: alert feed for the browser (new since …)
                M = ict_mem()
                A = [a for a in M.d["alerts"] if not qq.get("sym") or a.get("sym") == qq["sym"].upper()]
                if qq.get("since"):
                    A = [a for a in A if str(a.get("at") or "") > qq["since"]]
                return self._send(200, _json({"ok": True, "alerts": A[-40:][::-1], "stats": M.stats(qq.get("sym", "").upper() or None),
                                              "now": now_ist().strftime("%Y-%m-%d %H:%M:%S"), "watch": list(dict.fromkeys(ICT_WATCH + INTEL["recent"][:2]))}))
            if qq.get("ask"):                                # v235: conversational assistant — answers only from the computed analysis
                try:
                    from krt import ictsmc as ICT
                    with _interactive():
                        R_ = intel_get(qq.get("sym"), qq.get("asof") or None)
                    if not R_.get("ok"):
                        return self._send(200, _json({"ok": False, "msg": R_.get("msg") or "analysis இல்லை"}))
                    return self._send(200, _json({"ok": True, "text": ICT.answer(qq["ask"], R_)}))
                except Exception as e:
                    traceback.print_exc()
                    return self._send(200, _json({"ok": False, "msg": f"ask: {type(e).__name__}"}))
            try:
                with _interactive():                       # v215: the user is waiting — never queue behind background scans
                    return self._send(200, _json(intel_get(qq.get("sym"), qq.get("asof") or None, qq.get("side"))))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"ok": False, "msg": f"intel: {type(e).__name__} {str(e)[:140]}"}))
        if self.path.startswith("/api/stocks"):          # v214: removed (heavy) — nothing is built
            return self._send(200, _json({"ok": False, "msg": "📈 Stocks tab நீக்கப்பட்டது (v214)"}))
        if self.path.startswith("/api/stocks_old"):
            from urllib.parse import urlparse, parse_qs
            qq = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            try:
                if qq.get("build") and not STK["busy"]:
                    threading.Thread(target=stk_build, daemon=True, name="stk").start()
                if qq.get("sym"):
                    return self._send(200, _json(stk_stock(qq["sym"])))
                return self._send(200, _json({"ok": True, **stk_view()}))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"ok": False, "msg": f"stocks: {type(e).__name__} {str(e)[:120]}"}))
        if self.path.startswith("/radar.js"):
            return self._send(200, (ROOT / "web" / "radar.js").read_bytes(), "application/javascript; charset=utf-8")
        if self.path.startswith("/momentum.js"):
            return self._send(200, (ROOT / "web" / "momentum.js").read_bytes(), "application/javascript; charset=utf-8")
        if self.path.startswith("/api/momentum"):        # v257 🚀 KRT Momentum — Before the Move
            try:
                from urllib.parse import urlparse, parse_qs
                qq_ = parse_qs(urlparse(self.path).query)
                if urlparse(self.path).path == "/api/momentum/replay":
                    from krt import momentum as MO
                    tk_ = (qq_.get("token") or [""])[0]
                    st_ = MO._load("opt_daily.json", {}).get(tk_) or {}
                    return self._send(200, _json(MO.replay(tk_, mom_under([st_.get("sym")] if st_ else []))))
                sd = ((qq_.get("side") or ["ALL"])[0]).upper()
                return self._send(200, _json(momentum_state(sd if sd in ("ALL", "CE", "PE") else "ALL")))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"ok": False, "msg": f"momentum: {type(e).__name__} {e}"}))
        if self.path.startswith("/api/y2027"):           # v273 🗓 2027 Setups board
            try:
                return self._send(200, _json(y27_view()))
            except Exception as e:
                return self._send(200, _json({"ok": False, "msg": str(e)[:160]}))
        if self.path.startswith("/api/modcalls"):        # v269 📋 Today Setups (7 modules)
            try:
                return self._send(200, _json({"ok": True, **mod_view()}))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"ok": False, "msg": str(e)[:160]}))
        if self.path.startswith("/api/radar"):           # v256 📡 Sector Radar
            try:
                from urllib.parse import urlparse, parse_qs
                q_ = parse_qs(urlparse(self.path).query)
                return self._send(200, _json(sector_radar_state(excl=(q_.get("ex") or ["0"])[0] == "1")))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"ok": False, "msg": f"radar: {type(e).__name__} {e}"}))
        if self.path.startswith("/api/fnoadv"):          # 🚀 v229: back — builds only outside market hours
            from urllib.parse import urlparse, parse_qs
            qq = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            try:
                if qq.get("build") and not FA["busy"] and not _mkt_hours():
                    threading.Thread(target=fa_build, daemon=True, name="fa").start()
                if qq.get("live"):                         # v230: light — live prices only (no Angel call)
                    syms = [x for x in str(qq.get("syms") or "").upper().split(",") if x][:80]
                    if not syms:
                        L_ = FA.get("lists") or {}
                        syms = sorted({x for v in L_.values() for x in v})
                    return self._send(200, _json({"ok": True, "live": fa_live_all(syms), "market_open": market_open(now_ist()),
                                                  "t": now_ist().strftime("%H:%M:%S")}))
                if qq.get("sym"):
                    return self._send(200, _json(fa_stock(qq["sym"])))
                return self._send(200, _json({"ok": True, **fa_view()}))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"ok": False, "msg": f"fnoadv: {type(e).__name__} {str(e)[:120]}"}))
        if self.path.startswith("/api/agent"):          # 🤖 v199 Mannan AI agent (read-only)
            from urllib.parse import urlparse, parse_qs
            qq = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            try:
                with AGT["lock"]:
                    return self._send(200, _json({"ok": True, **agent_snapshot(qq.get("sym") or None, qq.get("side") or None)}))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"ok": False, "msg": f"agent: {type(e).__name__} {str(e)[:120]}"}))
        if self.path.startswith("/api/smc/chart"):      # 📐 v122 SMC chart with boxes
            from urllib.parse import urlparse, parse_qs
            sym = str((parse_qs(urlparse(self.path).query).get("symbol") or [""])[0]).upper()
            if not angel_configured():
                return self._send(200, _json({"ok": False, "msg": "Angel One not configured."}))
            try:
                return self._send(200, _json(smc_chart(sym)))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"ok": False, "msg": str(e)[:150]}))
        if self.path.startswith("/api/candles"):
            from urllib.parse import urlparse, parse_qs
            qq = parse_qs(urlparse(self.path).query)
            try:
                c_ = candles_api(str((qq.get("symbol") or [""])[0]).upper(), (qq.get("tf") or ["5"])[0]) if angel_configured() else None
            except Exception as e:
                return self._send(200, _json({"ok": False, "msg": str(e)[:120]}))
            return self._send(200, _json({"ok": bool(c_), "candles": c_ or []}))
        if self.path == "/api/mannan":                  # 👑 v129 Mannan Strategy Box — fast (polled every 3 s)
            try:
                M_ = mannan_state()
                try:
                    M_ = dict(M_, front=front_calls())          # v265 ⭐ strongest strategies + 📘 KRT 65 calls on the front page
                except Exception as e:
                    M_ = dict(M_, front={"err": str(e)[:100]})
                return self._send(200, _json(M_))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"err": str(e)[:120], "rows": []}))
        if self.path == "/api/s4":
            try:
                return self._send(200, _json(s4_state()))
            except Exception as e:
                traceback.print_exc()
                return self._send(500, _json({"ok": False, "msg": str(e)[:200]}))
        if self.path == "/api/paper-book":
            from krt import calls as C, paper
            result = paper.book(C)
            return self._send(200 if result.get("ok") else 503, _json(result))
        if self.path == "/api/strategy-review":
            from krt import adaptive as AD
            state = AD.current()
            return self._send(200, _json({"summary":state.get("header"),"rows":state.get("rows",[])}))
        if self.path == "/api/terminal-info":
            return self._send(200,_json({"version":APP_VERSION,"configured":bool(angel_configured()),
                "time":str(FF.clock()),"built":bool(STC["b"]),"ticks":TICK.get("t")}))
        if self.path == "/api/rising-live":
            try:
                return self._send(200, _json(rising_live()))
            except Exception:
                traceback.print_exc()
                return self._send(503, _json({"ok": False}))
        if self.path == "/api/spider":
            try:
                st = SPD.get("d") if SPD.get("day") == str(FF.clock().date()) else None
                if not st:
                    SP_WAKE.set()
                    if not ("09:15" <= FF.clock().strftime("%H:%M") <= "23:55") or FF.clock().weekday() > 4:
                        st = spider_state()
                if st and time.time() - SPD.get("started", 0) > 35:
                    st = dict(st, bestset=None, flowset=None, silver=[], rjack=None, stale=True)
                return self._send(200, _json(st or {"warming": True}))
            except Exception as e:
                traceback.print_exc()
                return self._send(500, _json({"ok": False, "msg": str(e)[:200]}))
        if self.path == "/api/spider/skills":
            try:
                from krt import spider as _SP
                return self._send(200, _json(_SP.skills(CHF["tab"][1] or {})))
            except Exception as e:
                traceback.print_exc()
                return self._send(500, _json({"ok": False, "msg": str(e)[:200]}))
        if self.path == "/api/chief":
            try:
                return self._send(200, _json(chief_state()))
            except Exception as e:
                traceback.print_exc()
                return self._send(500, _json({"ok": False, "msg": str(e)[:200]}))
        if self.path == "/api/v3audit":
            try:
                return self._send(200, _json(v3_audit()))
            except Exception as e:
                traceback.print_exc()
                return self._send(500, _json({"ok": False, "msg": str(e)[:200]}))
        if self.path.startswith("/api/patterns/tf"):
            from urllib.parse import urlparse, parse_qs
            qs = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            key = f"{qs.get('sym')}|{qs.get('tf')}"
            hit = PTF.get(key)
            if hit and hit.get("res") is not None and time.time() - hit["t"] < 90:
                return self._send(200, _json(hit["res"]))
            if not hit or hit.get("res") is not None or time.time() - hit["t"] > 60:
                PTF[key] = {"t": time.time(), "res": None}

                def _bgt(k_=key, q_=dict(qs)):
                    try:
                        r_ = pat_tf(q_.get("sym"), q_.get("tf") or "1D")
                    except Exception as e:
                        r_ = {"ok": False, "msg": str(e)[:160]}
                    PTF[k_] = {"t": time.time(), "res": r_}
                    if len(PTF) > 120:
                        for kk in list(PTF)[:60]:
                            PTF.pop(kk, None)
                threading.Thread(target=_bgt, name="pat-tf", daemon=True).start()
            return self._send(200, _json({"ok": True, "pending": True}))
        if self.path.startswith("/api/patterns/plan"):
            from urllib.parse import urlparse, parse_qs
            qs = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            key = "|".join(str(qs.get(k, "")) for k in ("sym", "side", "expiry", "strike", "status", "near"))
            hit = PPLAN.get(key)
            if hit and hit.get("res") is not None and time.time() - hit["t"] < 45:
                return self._send(200, _json(hit["res"]))
            if not hit or (hit.get("res") is None and time.time() - hit["t"] > 60) or hit.get("res") is not None:
                PPLAN[key] = {"t": time.time(), "res": None}

                def _bg(k_=key, q_=dict(qs)):
                    try:
                        r_ = pat_option_plan(q_.get("sym"), q_.get("side"), q_.get("spot"), q_.get("stop"), q_.get("target"), q_.get("level"),
                                             q_.get("status"), q_.get("expiry") or None, q_.get("strike") or None, q_.get("near") == "1")
                    except Exception as e:
                        r_ = {"ok": False, "msg": str(e)[:160]}
                    PPLAN[k_] = {"t": time.time(), "res": r_}
                    if len(PPLAN) > 200:
                        for kk in list(PPLAN)[:100]:
                            PPLAN.pop(kk, None)
                threading.Thread(target=_bg, name="pat-plan", daemon=True).start()
            return self._send(200, _json({"ok": True, "pending": True}))
        if self.path.startswith("/api/hist"):         # v186 🕸 historical intelligence card (stock or index)
            from urllib.parse import urlparse, parse_qs
            qh = parse_qs(urlparse(self.path).query)
            sym = str((qh.get("symbol") or [""])[0]).upper().strip()
            if self.path.startswith("/api/hist/list"):
                try:
                    inst_ = load_inst(ROOT / "data" / "cache")
                    L_ = sorted(n for n in (inst_.get("fno") or []) if n in (inst_.get("eq") or {}))
                except Exception:
                    L_ = []
                return self._send(200, _json({"ok": True, "list": list(INDEX4) + L_}))
            if self.path.startswith("/api/hist/rise"):
                return self._send(200, _json(HIX["rise"]))
            if not sym:
                return self._send(200, _json({"ok": False, "msg": "symbol வேணும்"}))
            try:
                return self._send(200, _json(hist_card(sym)))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"ok": False, "symbol": sym, "msg": str(e)[:150]}))
        if self.path == "/api/patterns":
            try:
                ps_ = dict(patterns_state() or {})
                try:                                          # v266: current LTP of every stock card
                    ps_["spots"] = {k: round(v, 2) for k, v in mom_spots().items()}
                    ps_["spots_t"] = real_hms()
                except Exception:
                    pass
                return self._send(200, _json(ps_))
            except Exception as e:
                return self._send(500, _json({"ok": False, "msg": str(e)[:200]}))
        if self.path == "/api/holding":
            try:
                return self._send(200, _json(holding_state()))
            except Exception as e:
                return self._send(500, _json({"err": str(e)}))
        if self.path == "/api/worldtop":
            try:
                return self._send(200, _json(worldtop_state()))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"err": str(e)[:120]}))
        if self.path == "/api/desk":
            try:
                return self._send(200, _json(desk_state()))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"err": str(e)[:120]}))
        if self.path == "/api/symbols":
            try:
                return self._send(200, _json(symbols_list()))
            except Exception as e:
                return self._send(200, _json({"symbols": [], "err": str(e)[:80]}))
        if self.path.startswith("/api/optq"):
            from urllib.parse import urlparse, parse_qs
            qq = parse_qs(urlparse(self.path).query)
            tk_ = (qq.get("token") or [""])[0]
            try:
                q_ = opt_quotes([((qq.get("exch") or ["NFO"])[0], tk_)], ttl=3).get(str(tk_)) or {}
                if not FF.recent(q_.get("stamp"),FF.clock(),35):
                    return self._send(200,_json({"pending":True}))
                return self._send(200, _json({k: q_.get(k) for k in ("ltp", "bid", "ask", "oi", "vol","stamp")}))
            except Exception as e:
                return self._send(200, _json({"err": str(e)[:80]}))
        if self.path.startswith("/api/optchart"):
            from urllib.parse import urlparse, parse_qs
            qq = parse_qs(urlparse(self.path).query)
            try:
                g_ = lambda k, dv="": (qq.get(k) or [dv])[0]
                if g_("an") == "1":
                    call_ = None
                    if g_("entry"):
                        try:
                            call_ = {"entry": float(g_("entry")), "sl": float(g_("sl")) if g_("sl") else None,
                                     "targets": [float(x) for x in g_("tg").split(",") if x.strip()], "time": g_("t0")}
                        except Exception:
                            call_ = None
                    lot_ = float(g_("lot")) if g_("lot") else None
                    with _interactive():                 # v162: the user is waiting — never queue behind background scans
                        out_ = strike_analysis(g_("token"), g_("exch", "NFO"), g_("tf", "5"), g_("sym"), g_("side", "CE"), lot_,
                                               g_("strike") or None, g_("expiry") or None, call_)
                    return self._send(200, _json(out_))
                with _interactive():
                    out_ = optchart_api((qq.get("token") or [""])[0], (qq.get("exch") or ["NFO"])[0], (qq.get("tf") or ["5"])[0])
                return self._send(200, _json(out_))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"ok": False, "msg": str(e)[:120]}))
        if self.path.startswith("/api/lookup"):
            from urllib.parse import urlparse, parse_qs
            qq = parse_qs(urlparse(self.path).query)
            try:
                with _interactive():
                    out_ = lookup_state((qq.get("symbol") or [""])[0])
                return self._send(200, _json(out_))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"ok": False, "msg": str(e)[:120]}))
        if self.path == "/api/brake":
            try:
                from krt.calls import brake_state, STORE as _ST
                return self._send(200, _json(brake_state(_ST.load()["calls"], str(now_ist().date()))))
            except Exception as e:
                return self._send(200, _json({"err": str(e)[:120]}))
        if self.path == "/api/trident":
            try:
                return self._send(200, _json(trident_state()))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"err": str(e)[:120]}))
        if self.path == "/api/behaviour":
            try:
                return self._send(200, _json(behaviour_state()))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"err": str(e)[:120], "answers": {}}))
        if self.path == "/api/roadmap":
            try:
                return self._send(200, _json(roadmap_state()))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"err": str(e)[:120], "maps": {}}))
        if self.path == "/api/ticks":
            _status_watch()
            sb = STB.get("start")
            try:
                from krt import crash as _CR, bigvol as _BV
                _cr = {k: _CR.STATE.get(k) for k in ("level", "side", "signals", "time")}
                _cr["turn"] = {k: _CR.TURN.get(k) for k in ("side", "since", "off", "day", "text", "strong")} if _CR.TURN.get("side") else None
                _td = now_ist().strftime("%Y-%m-%d")
                _bg = sorted([r for r in list(_BV.FEED.values()) if r.get("date") == _td and r.get("side") in ("BUY", "SELL") and not r.get("backfill")]
                             + [r for r in list(_BV.EARLY.values()) if r.get("date") == _td], key=lambda r: r.get("seen") or str(r.get("full") or "")[11:19], reverse=True)[:8]
                _big = [{"k": f"{r['symbol']}|{r['time']}|{'E' if r.get('early') else 'C'}", "symbol": r["symbol"], "side": r["side"], "mult": r.get("mult"),
                         "early": bool(r.get("early")), "time": str(r["time"])[-5:], "strike": (r.get("opt") or {}).get("strike"),
                         "opt": (r.get("opt") or {}).get("side")} for r in _bg]
                _big = [b for b in _big] + [{"k": f"SCR|{r['symbol']}|{r['time']}|{r['side']}", "symbol": r["symbol"], "side": r["side"], "crash": True,
                         "m10": r["m10"], "vol": r["vol"], "time": r["time"], "strike": (r.get("opt") or {}).get("strike"), "opt": (r.get("opt") or {}).get("side"),
                         "sl": r.get("ul_sl"), "price": r.get("price")} for r in sorted(_BV.SCR.values(), key=lambda r: r["full"], reverse=True)[:6] if r["date"] == _td]
                try:
                    from krt import footprint as _FPm
                    _big += [{"k": f"IDX|{x['key']}", "symbol": x["symbol"], "side": "BUY" if x["side"] == "CE" else "SELL", "index": True,
                              "mult": None, "delta": x.get("delta_pct"), "stack": x.get("stack"), "time": x["time"], "px": x.get("px")}
                             for x in list(_FPm.STATE.get("signals") or [])[-30:]
                             if x.get("date") == _td and x["symbol"] in ("NIFTY", "BANKNIFTY", "SENSEX") and abs(x.get("delta_pct") or 0) >= 60 and (x.get("stack") or 0) >= 3][-4:]
                except Exception:
                    pass
                try:
                    _big += [dict(r) for r in mcx_big_moves()]      # v163 🛢 commodity big moves
                except Exception:
                    pass
                try:                                                 # v172 🐋 stock + MCX big-player flows as cards (with option)
                    _big += [{"k": r["k"], "symbol": r["symbol"], "side": "SURGE" if r["side"] == "BUY" else "CRASH", "flow": True,
                              "mcx": r.get("exch") == "MCX", "mult": r.get("mult"), "early": bool(r.get("early")), "time": r["hm"],
                              "price": r.get("now") or r.get("price")} for r in big_flows(_td)]
                except Exception:
                    pass
                _big = alert_session_filter(_big)                    # v253: 09:15–15:30 Indian market only · after 15:30 MCX only
                from krt import riser as _RS
                _rise = [{"k": f"{a['id']}|{a['ltp']}", "symbol": a["symbol"], "strike": a.get("strike"), "side": a.get("side"), "chg3m": a.get("chg3m"),
                          "state": a.get("state"), "hidden": a.get("hidden"), "ltp": a.get("ltp"), "time": a.get("time"), "act": a.get("act")}
                         for a in list(_RS.STATE.get("alerts") or [])[:6]]
                _aip = [{"k": f"AIP|{a['id']}", "id": a["id"], "symbol": a["symbol"], "strike": a.get("strike"), "side": a.get("side"), "ai": a.get("ai"),
                         "ltp": a.get("ltp"), "chg3m": a.get("chg3m"), "time": a.get("time"), "act": a.get("act"), "why": (a.get("ai_why") or [])[:4]}
                        for a in list(_RS.STATE.get("ai_alerts") or [])[:4]]
            except Exception:
                _cr, _big, _rise, _aip = None, [], [], []
            try:
                from krt.calls import CALLS_LOCK as _CLk
                _lk = _CLk.held()
            except Exception:
                _lk = None
            try:
                _ap = alert_picks()
            except Exception:
                _ap = {}
            try:
                _hot = hot_calls()
            except Exception:
                _hot = []
            return self._send(200, _json({**TICK, "v": APP_VERSION, "crash": _cr, "big": _big, "rise": _rise, "aip": _aip, "picks": _ap, "hot": _hot, "md": master_dir(), "yl": _yl_cached(), "chief": _chief_tick(), "spider": spider_tick(),
                                          "sbusy": ({"s": int(time.time() - sb), "where": STB.get("where"), "lock": _lk} if sb and time.time() - sb > 20 else None),
                                          "lock": (_lk if _lk and _lk["s"] >= 15 else None)}))
        if self.path == "/api/status":
            # v112: build the big status JSON at most once per 3 s and share it across clients (lower peak RAM), gzip once.
            # v132: if another request is already building, serve the LAST status at once (was: wait in a queue → page stuck on "Loading…")
            got = STATUS_LOCK.acquire(timeout=0.15 if not STC["b"] else 0)
            if not got:
                _status_watch()
                if STC["b"]:
                    return self._send_status()
                return self._send(503, _json({"err": "status is being built — retrying"}))
            try:
              STB.update(start=time.time(), tid=threading.get_ident(), where=None)
              _iag = ANGEL if (ANGEL is not None and hasattr(ANGEL, "_TL")) else None
              if _iag is not None:
                  _iag._TL.fast = True                  # status polling must not consume the interactive chart reserve
              if time.time() - STC["t"] >= 3 or not STC["b"]:
                cfg = load_settings().get("chartink", {})
                full_ = STATE.get("full")
                try:
                    # ⚡ instant: STORE-ல் உள்ள இன்றைய calls (புது paper / exit / LTP) snapshot-ஐ விட fresh — நேரடியா merge
                    from krt.calls import STORE as _CS, CALLS_LOCK as _CL
                    if isinstance(full_, dict) and isinstance(full_.get("tracking"), dict):
                        day_ = str(now_ist().date())
                        if not _CL.acquire(timeout=3):          # v136: a slow loop holding the lock must not freeze the page
                            raise TimeoutError("calls lock busy")
                        try:
                            fresh = {c["id"]: dict(c) for c in (_CS.load().get("calls") or {}).values() if c.get("date") == day_ and not c.get("shadow")}
                        finally:
                            _CL.release()
                        tr_ = dict(full_["tracking"])
                        for key_ in ("today", "history"):
                            m_ = {c.get("id"): c for c in tr_.get(key_) or []}
                            m_.update(fresh)
                            tr_[key_] = sorted(m_.values(), key=lambda c: (c.get("date") or "", c.get("time") or ""), reverse=True)
                        full_ = dict(full_, tracking=tr_)
                except Exception:
                    pass
                cl = saved_clauses()

                _slow = []

                def _safe(fn):
                    t_ = time.time()
                    try:
                        return fn()
                    except Exception as e_:             # one broken section must never take the whole page down (HTTP 500)
                        traceback.print_exc()
                        return {"err": f"{getattr(fn, '__name__', 'section')}: {type(e_).__name__}: {str(e_)[:120]}"}
                    finally:
                        if time.time() - t_ > 1.5:
                            _slow.append(f"{getattr(fn, '__name__', '?')} {time.time() - t_:.1f}s")
                STC.update(t=time.time(), gz=None, b=_json({
                    **{k: STATE[k] for k in ("scanning", "result", "error", "last_run", "full_error",
                                             "full_running", "full_last", "progress")}, "full": full_,
                    "news": NEWS, "rise": HIX["rise"], "jbox": {"list": JB["list"][:30], "time": JB["time"], "n": JB.get("n")}, "strip": stock_strip(), "cxs": {"list": CXS["list"][:40], "time": CXS["time"], "n": CXS.get("n")}, "gu": GU, "goki_run": GOKI_RUN, "mannan": _safe(mannan_report), "version": APP_VERSION, "keepalive": KEEP,
                    "journal": _safe(journal), "lab": _safe(lab_report), "dsk": _safe(dsk_state), "store": _safe(store_state), "events": _safe(events_state), "footprint": _safe(fp_state), "strategies": _safe(strat_state), "sniper": _safe(sniper_state), "bestpicks": _safe(bp_state), "fable": _safe(fable_state), "brain": _safe(brain_state), "mood": _safe(mood_state), "sys": _safe(sys_state), "index_diag": _safe(idx_diag_state), "highprofit": _safe(hp_state), "jarvis": _safe(jarvis_state), "dhasvanth": _safe(dhas_state), "bigvol": _safe(_swr(bigvol_state)), "jbrain": _safe(_swr(jbrain_state)), "advance": _safe(adv_state), "jv_alerts": _safe(jv_alerts), "filtered": _safe(filtered_state), "green_lane": _safe(lambda: __import__("krt.calls", fromlist=["green_list"]).green_list()),
                    "cc": _safe(_swr(cc_state)), "experts": _safe(_swr(experts_state)), "gu_runs": _safe(gu_runs_state), "loops": dict(LOOPS, mem=MEM.get("rss")), "guide": _safe(_swr(guide_state)), "jsniper": _safe(_swr(jsniper_state)), "smc": _safe(_swr(smc_state)),
                    "riser": _safe(_swr(riser_state)),
                    "pink_hist": _safe(pink_hist), "radar": _safe(radar_state), "mcx": dict(__import__("krt.commodity", fromlist=["STATE"]).STATE, err=MCXE["err"] or __import__("krt.commodity", fromlist=["STATE"]).STATE.get("err"), loop_beat=MCXE["beat"]), "telegram": __import__("krt.telegram", fromlist=["enabled"]).enabled(), "alerts": __import__("krt.telegram", fromlist=["status"]).status(), "chart": __import__("krt.chartroom", fromlist=["STATE"]).STATE,
                    "configured": angel_configured(), "hosted": HOSTED, "now": str(now_ist()),
                    "status_build": {"last_ms": STB.get("last_ms"), "slow": STB.get("slow"), "built": real_hms()},
                    "market_open": market_open(now_ist()), "next_auto": next_auto(),
                    "chartink": {"ce_url": cfg.get("ce_url"), "pe_url": cfg.get("pe_url"),
                                 "ce_saved": bool(cl.get("ce")), "pe_saved": bool(cl.get("pe"))},
                }).encode("utf-8"))
                STB.update(last_ms=round((time.time() - STB["start"]) * 1000), slow=_slow[:8])
                if STB["last_ms"] > 8000:
                    print("⚠ slow status build", STB["last_ms"], "ms:", _slow, flush=True)
            finally:
                try:
                    if _iag is not None:
                        _iag._TL.fast = False
                except Exception:
                    pass
                STB.update(start=None, where=None)
                STATUS_LOCK.release()
            return self._send_status()                  # socket write outside the lock (slow phone never blocks others)
        if self.path == "/api/v4":
            from krt import v4
            with v4.LOCK:
                st = {k: v4.STATE.get(k) for k in ("t", "indices", "setups", "errors", "market_open", "bt", "bt_running", "bt_prog", "prog", "tried", "journal")}
            st["running"] = V4_LK.locked()
            st["beat"], st["since"] = V4E.get("beat"), V4E.get("since")
            st["live_market"] = market_open(now_ist())
            st["settings"] = v4.settings()
            st["err"] = V4E["err"]
            return self._send(200, _json(st))
        self._send(404, _json({"error": "not found"}))

    def _do_POST(self):
        if not self._auth_ok():
            return self._deny()
        try:
            d = self._body()
        except Exception:
            return self._send(400, _json({"ok": False, "msg": "தவறான request"}))

        if self.path.startswith("/api/footdex/"):        # v246 FOOTDEX paper buttons / backtest (paper only, never a broker order)
            from krt import footdex as FDX
            return FDX.route_post(self, d)
        if self.path == "/api/intel/shot":              # v221: removed with KRT AI Intelligence
            return self._send(200, _json({"ok": False, "msg": "removed (v221)"}))
        if self.path == "/api/intel/shot_old":
            try:
                return self._send(200, _json(intel_shot(str(d.get("b64") or ""), str(d.get("mime") or "image/png"), str(d.get("note") or ""))))
            except Exception as e:
                return self._send(200, _json({"ok": False, "msg": f"shot: {type(e).__name__}"}))
        if self.path == "/api/spider/ask":              # 🕸 "ஸ்பைடர், …" — deterministic Tamil answer from the live state
            try:
                from krt import spider as _SP
                q = str(d.get("q") or "")[:300]
                st_ = SPD["d"] or spider_state()
                return self._send(200, _json({"ok": True, "q": q, "answer": _SP.answer(q, st_)}))
            except Exception as e:
                traceback.print_exc()
                return self._send(500, _json({"ok": False, "answer": f"பிழை: {str(e)[:120]}"}))
        if self.path == "/api/chief/approve":           # 🧭 V3: human approval of a challenger (recorded; never automatic)
            try:
                from krt.calls import STORE as _S, CALLS_LOCK as _CL
                cid = str(d.get("id") or "")[:120]
                with _CL:
                    dd = _S.load()
                    ap = dd.setdefault("chief_approved", {})
                    if d.get("on"):
                        ap[cid] = now_ist().strftime("%Y-%m-%d %H:%M")
                    else:
                        ap.pop(cid, None)
                    _S.dirty = True
                CHF["aud"] = (0, None)
                return self._send(200, _json({"ok": True, "approved": ap}))
            except Exception as e:
                return self._send(500, _json({"ok": False, "msg": str(e)[:200]}))
        if self.path == "/api/level":
            try:
                from krt import ailab as AL
                from krt import fullscan as FS
                from krt.angel_api import Angel
                from krt.instruments import load as load_inst
                if not angel_configured():
                    return self._send(200, _json({"ok": False, "msg": "Angel One connect ஆகல"}))
                ag_ = get_angel()
                sym, lvl = str(d.get("symbol") or "").upper().strip(), float(d.get("level") or 0)
                if not sym or lvl <= 0:
                    return self._send(200, _json({"ok": False, "msg": "Symbol + level கொடுங்க (eg: VBL 430)"}))
                q = (FS.C.get("live_q") or {}).get(sym) or {}
                r = AL.level_lab(ag_, load_inst(ROOT / "data" / "cache"), sym, lvl, now_ist(), q.get("ltp"), q.get("vol_ratio"))
                try:
                    if not r.get("err"):
                        r["chain"] = AL.chain_flow(ag_, load_inst(ROOT / "data" / "cache"), sym, r.get("ltp") or lvl, now_ist(), r.get("lean"))
                except Exception:
                    pass
                return self._send(200, _json({"ok": not r.get("err"), "msg": r.get("err"), "lab": r}))
            except Exception as e:
                traceback.print_exc()
                return self._send(200, _json({"ok": False, "msg": f"Level Lab பிழை: {e}"}))
        if self.path == "/api/results/add":
            try:
                from krt import events as EV
                from krt.calls import STORE as _S
                sym = str(d.get("symbol") or "").upper().strip()
                if not sym or not d.get("date"):
                    return self._send(200, _json({"ok": False, "msg": "Symbol + date கொடுங்க (eg: HAL · 2026-11-12)"}))
                dd = EV.add_manual(_S, sym, d["date"])
                EV.STATE["results"] = []
                EVC["t"] = 0
                return self._send(200, _json({"ok": True, "msg": f"✅ {sym} results {dd} diary-ல் சேர்த்தாச்சு"}))
            except Exception as e:
                return self._send(200, _json({"ok": False, "msg": f"பிழை: {e}"}))
        if self.path == "/api/push/subscribe":
            try:
                from krt import notify as NT
                n = NT.subscribe(d.get("sub"), self.headers.get("User-Agent", ""))
                NT.push("✅ KRT notifications ON", "இனி ஒவ்வொரு call / pink / setup / exit-உம் இந்த phone-க்கு வரும்.", tag="welcome")
                return self._send(200, _json({"ok": True, "msg": f"📲 Notifications ON ({n} device)"}))
            except Exception as e:
                return self._send(200, _json({"ok": False, "msg": f"Subscribe பிழை: {e}"}))
        if self.path == "/api/push/test":
            from krt import notify as NT
            n = NT.push("🔔 Test — KRT Terminal", "Notification சரியா வருது ✅ (BUY NIFTY 24000 CE · Entry ₹120 · SL ₹96 — test மட்டும்)", tag="test", urgent=True)
            return self._send(200, _json({"ok": bool(n), "msg": f"Test push {n} device-க்கு அனுப்பியாச்சு" if n else "Subscribe ஆன phone இல்லை — முதல்ல 📲 ON அழுத்துங்க"}))
        if self.path == "/api/v4/settings":
            from krt import v4
            return self._send(200, _json({"ok": True, "settings": v4.save_settings(d)}))
        if self.path == "/api/jarvis/ask":                  # 🤖 answers from JARVIS's current scan (no lock, no API)
            from krt import jarvis as JV, jarvis_brain as JB
            q_ = d.get("q") or ""
            try:
                kb_ = jarvis_kb(q_)                        # v176 📖 knowledge: candlesticks · concepts · Strategy 4 · every strategy
            except Exception:
                traceback.print_exc()
                kb_ = None
            if kb_:
                return self._send(200, _json({"ok": True, "answer": kb_}))
            return self._send(200, _json({"ok": True, "answer": JB.answer(q_, lambda x: JV.answer(x, now_ist()))}))
        if self.path == "/api/brain/ask":                   # 🧠 free, instant — reads Brain's live verdicts (no lock, no API)
            from krt import brain as BR
            from krt.ai import STATE as _AST
            return self._send(200, _json({"ok": True, "answer": BR.answer(d.get("q") or "", now_ist(), _AST.get("risk") or {})}))
        if self.path == "/api/fable/run":
            new = fable_once(now_ist(), force=True)
            from krt import fable as FB
            return self._send(200, _json({"ok": not FB.STATE.get("err"), "new": len(new), "msg": FB.STATE.get("err") or f"Fable checked — {len(new)} new pick(s)"}))
        if self.path == "/api/agent/ask":                   # 🤖 v199 Tamil chat over the agent snapshot (Claude · read-only)
            from krt import agent as AG
            snap = AGT.get("snap") or {}
            if not snap:
                with AGT["lock"]:
                    snap = agent_snapshot()
            slim = {k: snap.get(k) for k in ("asof", "market_open", "competition", "radar", "challenge", "sectors", "news", "daily", "rise", "sel",
                                               "strikes", "warnings", "limits")}
            slim["doctor"] = [{k: r.get(k) for k in ("name", "n", "net", "win", "pf", "dd", "decision", "why", "causes", "repair")} for r in (snap.get("doctor") or [])[:40]]
            try:
                ans = AG.chat(d.get("q") or "", slim)
            except Exception as e:
                ans = f"AI தொடர்பு கிடைக்கல ({type(e).__name__})"
            return self._send(200, _json({"ok": True, "answer": ans}))
        if self.path == "/api/fable/ask":
            from krt import fable as FB
            from krt.calls import STORE as _S, CALLS_LOCK
            t = now_ist()
            pre = fable_pre()
            with CALLS_LOCK:
                D = _S.load()
                ctx = fable_ctx(D, t, pre)
                Dsnap = json.loads(json.dumps({"calls": D["calls"], "fable_picks": D.get("fable_picks") or {}}, default=str))
            ans = FB.ask(Dsnap, t, d.get("q") or "", ctx)
            FBC["t"] = 0
            return self._send(200, _json({"ok": True, "answer": ans}))
        if self.path in ("/api/pick","/api/pick/exit","/api/pick/cancel"):
            from krt import calls as C, paper
            from krt.instruments import load as paper_instruments
            reply = paper.submit(C, self.path.split("/")[-1], d, get_angel,
                                 lambda: paper_instruments(ROOT / "data" / "cache"))
            if reply.get("call"):
                try:
                    _snap_put(reply["call"])
                except Exception:
                    traceback.print_exc()
            return self._send(200, _json(reply))
        if self.path == "/api/chart/scan":
            def _go():
                try:
                    chart_once(pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None).floor("1min"))
                except Exception as e:
                    __import__("krt.chartroom", fromlist=["STATE"]).STATE["err"] = str(e)[:200]
            threading.Thread(target=_go, daemon=True).start()
            return self._send(200, _json({"ok": True, "msg": "Chart analysis ஓடுது — 20–40 sec"}))
        if self.path == "/api/whatsapp":
            from krt import telegram as TG
            if d.get("phone") and d.get("apikey"):
                TG.wa_save(d["phone"], d["apikey"])
            ok = TG.wa_send("✅ KRT Terminal WhatsApp alerts ON — இனி எல்லா calls-ம் இங்கே வரும்.") if d.get("test", True) else TG.wa_enabled()
            return self._send(200, _json({"ok": bool(ok), "msg": "✅ Saved — test message அனுப்பியாச்சு (10–30 sec-ல் WhatsApp-ல் வரும்)" if ok
                                          else "⚠ Phone + API key வேணும்", "status": TG.status()}))
        if self.path == "/api/mcx/scan":
            def _go():
                global ANGEL
                try:
                    from krt import commodity as CM
                    from krt.angel_api import Angel
                    from krt.instruments import load as load_inst
                    ANGEL = ANGEL or Angel.shared()
                    CM.run_once(ANGEL, load_inst(ROOT / "data" / "cache"), pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None).floor("1min"))
                except Exception as e:
                    MCXE["err"] = str(e)[:200]
            threading.Thread(target=_go, daemon=True).start()
            return self._send(200, _json({"ok": True, "msg": "Commodity scan ஆரம்பிச்சாச்சு — 30–60 sec"}))
        if self.path == "/api/v4/scan":
            if V4_LK.locked():
                return self._send(200, _json({"ok": False, "msg": "V4 scan ஏற்கனவே ஓடுது"}))
            threading.Thread(target=v4_run_once, daemon=True).start()
            return self._send(200, _json({"ok": True, "msg": "V4 scan ஆரம்பம்"}))
        if self.path == "/api/v4/backtest":
            from krt import v4
            if v4.STATE.get("bt_running"):
                return self._send(200, _json({"ok": False, "msg": "Backtest ஏற்கனவே ஓடுகிறது"}))
            threading.Thread(target=v4_backtest, args=(int(d.get("days") or 20),), daemon=True).start()
            return self._send(200, _json({"ok": True, "msg": "Backtest ஆரம்பம் (2-5 நிமிடம்)"}))
        if self.path == "/api/full":
            if STATE["full_running"]:
                return self._send(200, _json({"ok": False, "msg": "Full scan ஏற்கனவே ஓடுகிறது"}))
            threading.Thread(target=do_full, daemon=True).start()
            return self._send(200, _json({"ok": True, "msg": ""}))

        if self.path == "/api/scan":
            started = do_scan_async(d.get("at"))
            return self._send(200, _json({"ok": started, "msg": "" if started else "1 நிமிடம் கழித்து மறுபடி try பண்ணுங்க"}))

        if self.path == "/api/setup":
            if HOSTED:
                return self._send(200, _json({"ok": False, "msg": "Website-ல் Angel One details Render → Environment-ல் மட்டும் வைக்கவும்"}))
            import pyotp
            api, client = d.get("api_key", "").strip(), d.get("client_id", "").strip().upper()
            mpin, totp = d.get("mpin", "").strip(), d.get("totp", "").strip().replace(" ", "").upper()
            if not api or not client:
                return self._send(200, _json({"ok": False, "msg": "API key, Client ID இரண்டும் வேண்டும்"}))
            if not re.fullmatch(r"\d{4}", mpin):
                return self._send(200, _json({"ok": False, "msg": "MPIN 4 எண்கள் மட்டும்"}))
            try:
                pyotp.TOTP(totp).now()
                assert len(totp) >= 16
            except Exception:
                return self._send(200, _json({"ok": False, "msg": "TOTP secret தவறு — QR கீழே உள்ள text code-ஐ copy பண்ணுங்க"}))
            (ROOT / ".env").write_text(
                f"BROKER=angel\nANGEL_API_KEY={api}\nANGEL_CLIENT_ID={client}\nANGEL_MPIN={mpin}\nANGEL_TOTP_SECRET={totp}\n",
                encoding="utf-8")
            try:
                from dotenv import load_dotenv
                load_dotenv(ROOT / ".env", override=True)
                from krt.data.angel_provider import angel_login
                _, s = angel_login()
                name = (s.get("data") or {}).get("name", "")
                return self._send(200, _json({"ok": True, "msg": f"Angel One login OK — {name}"}))
            except Exception as e:
                return self._send(200, _json({"ok": False, "msg": f"Save ஆனது, ஆனால் login fail: {e}"}))

        if self.path == "/api/clause":
            side, clause = d.get("side"), (d.get("clause") or "").strip()
            if side not in ("ce", "pe"):
                return self._send(200, _json({"ok": False, "msg": "side தவறு"}))
            data = saved_clauses()
            if not clause:
                data.pop(side, None)
                msg = f"{side.upper()} clause நீக்கப்பட்டது — auto mode"
            elif clause.startswith("(") and "{" in clause:
                data[side] = clause
                msg = f"{side.upper()} clause saved ({len(clause)} characters)"
            else:
                return self._send(200, _json({"ok": False, "msg": "இது scan clause இல்லை — '( {' என்று தொடங்க வேண்டும்"}))
            CLAUSE_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            return self._send(200, _json({"ok": True, "msg": msg}))

        self._send(404, _json({"error": "not found"}))


LAST_START = [0.0]


def do_scan_async(at=None):
    # 60 second-க்குள் மறுபடி scan வேண்டாம் (Angel One rate limit பாதுகாப்பு)
    if STATE["scanning"] or time.time() - LAST_START[0] < 60:
        return False
    LAST_START[0] = time.time()
    threading.Thread(target=do_scan, args=(at,), daemon=True).start()
    return True


def restore():
    """Restart ஆனதும் கடைசி scan result-ஐ உடனே காட்டு + daily cache load."""
    try:
        from krt.store import SNAP
        from krt.fullscan import import_cache
        d = SNAP.load()
        if d.get("result"):
            r = d["result"]
            r["restored"] = d.get("saved")
            STATE.update(full=r, full_last=d.get("saved"))
        import_cache(d.get("cache"))
        from krt.store import BARS
        from krt.fullscan import import_bars
        ok = import_bars(BARS.load())
        print(" Snapshot restored:", d.get("saved"), "· bars:", ok, flush=True)
    except Exception:
        traceback.print_exc()


if __name__ == "__main__":
    restore()
    threading.Thread(target=scheduler, daemon=True).start()
    threading.Thread(target=ticker, daemon=True).start()
    threading.Thread(target=news_loop, daemon=True).start()
    threading.Thread(target=gu_loop, daemon=True).start()
    threading.Thread(target=fa_loop, daemon=True, name="fa").start()
    threading.Thread(target=intel_loop, daemon=True, name="intel").start()
    threading.Thread(target=mom_loop, name="momentum", daemon=True).start()   # v257 🚀 option daily candles + learning, after hours only
    fdx_start()                                                  # v242: 🦶 FOOTDEX volume profile (one Angel SmartStream, paper only)     # v235: ICT advance alert engine     # v229: back · builds after 15:45 / before 09:00 only
    # v214: 📈 Stocks tab removed on request (heavy load) — stk_loop no longer started
    threading.Thread(target=elite_loop, daemon=True).start()
    threading.Thread(target=power_loop, daemon=True).start()
    threading.Thread(target=v4_loop, daemon=True).start()
    threading.Thread(target=mcx_loop, daemon=True).start()
    threading.Thread(target=chart_loop, daemon=True).start()
    threading.Thread(target=mod_loop, daemon=True, name="modcalls").start()     # v269 📋 Today Setups — 7 modules call book
    threading.Thread(target=mannan_loop, daemon=True).start()
    threading.Thread(target=tick_loop, daemon=True).start()
    threading.Thread(target=behav_loop, daemon=True).start()
    threading.Thread(target=trident_loop, daemon=True, name="trident").start()
    threading.Thread(target=worldtop_loop, daemon=True, name="worldtop").start()
    threading.Thread(target=holding_loop, daemon=True, name="holding").start()
    threading.Thread(target=pat_intraday_loop, daemon=True, name="pat-intraday").start()
    threading.Thread(target=hist_loop, daemon=True, name="hist-intel").start()

    def _ptd_loop():
        time.sleep(60)
        while True:
            if STATE.get("full_running") or (ANGEL and ANGEL.paused("candle")):
                time.sleep(30)
                continue
            pt_daily_loader()
            time.sleep(1800)
    threading.Thread(target=_ptd_loop, daemon=True, name="pt-daily").start()
    threading.Thread(target=strike_watch_loop, daemon=True, name="strikewatch").start()
    try:
        from krt import predict as _PRD
        _PRD.LIVE["fn"] = lambda: (TICK["items"].get("NIFTY") or {}).get("ltp") if market_open(now_ist()) else None
    except Exception:
        traceback.print_exc()
    from krt.fullscan import WARM
    WARM.enabled=True
    threading.Thread(target=prepare_history, daemon=True, name="daily-warm").start()
    threading.Thread(target=paper_fast_loop, daemon=True).start()
    threading.Thread(target=bigvol_loop, daemon=True).start()
    threading.Thread(target=early_loop, daemon=True).start()
    threading.Thread(target=smc_loop, daemon=True).start()
    threading.Thread(target=keepalive_loop, daemon=True).start()
    threading.Thread(target=fable_loop, daemon=True).start()
    threading.Thread(target=light_loop, daemon=True).start()
    threading.Thread(target=riser_loop, daemon=True).start()
    threading.Thread(target=adaptive_loop, daemon=True, name="adaptive_loop").start()
    threading.Thread(target=chart_worker, daemon=True).start()
    threading.Thread(target=spider_loop, daemon=True).start()
    threading.Thread(target=prebreak_loop, daemon=True).start()
    threading.Thread(target=events_loop, daemon=True).start()
    if angel_configured():  # start ஆனதும் ஒரு full scan
        threading.Thread(target=do_full, daemon=True).start()
    host = "0.0.0.0" if HOSTED else "127.0.0.1"
    url = f"http://127.0.0.1:{PORT}"
    srv = ThreadingHTTPServer((host, PORT), H)
    print(f"\n KRT Terminal ஓடுகிறது → {url if not HOSTED else 'hosted, port ' + str(PORT)}", flush=True)
    if not HOSTED:
        print(" இந்த window-ஐ close பண்ணா website நின்றுவிடும். Minimize பண்ணி வைங்க.\n")
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    srv.serve_forever()
