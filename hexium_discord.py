"""Avisa num canal do Discord quando autores escolhidos publicam mods no Hexium.

Uso:
  python hexium_discord.py           verifica e posta as novidades
  python hexium_discord.py --teste   posta o mod mais recente dos seus autores
  python hexium_discord.py --todos   posta a versão atual de todos os mods deles

A URL do webhook vem da variável de ambiente DISCORD_WEBHOOK_URL.
Os autores vêm de autores.txt. Não precisa instalar nada além do Python 3.9+.
"""
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = os.environ.get("HEXIUM_API", "https://valheim.hexium.gg/api/v1/package/")
PASTA = Path(__file__).resolve().parent
ARQ_AUTORES = PASTA / "autores.txt"
ARQ_ESTADO = PASTA / "estado.json"
USER_AGENT = "hexium-discord-notifier/1.0"
VERDE, AZUL = 0x57F287, 0x5865F2


def ler_autores():
    linhas = ARQ_AUTORES.read_text(encoding="utf-8-sig").splitlines()
    nomes = [linha.strip() for linha in linhas]
    return {n.lower(): n for n in nomes if n and not n.startswith("#")}


def baixar_mods():
    req = urllib.request.Request(
        API, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"}
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        dados = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            dados = gzip.decompress(dados)
    mods = json.loads(dados)
    if not mods:
        sys.exit("A API do Hexium devolveu uma lista vazia; nada foi alterado.")
    return mods


def ultima_versao(mod):
    return max(mod["versions"], key=lambda v: v["date_created"])


def montar_mensagem(mod, versao, novo, rotulo=None):
    embed = {
        "author": {"name": mod["owner"]},
        "title": f"{mod['name'].replace('_', ' ')} {versao['version_number']}"[:256],
        "url": mod["package_url"],
        "description": (versao.get("description") or "")[:2000],
        "color": VERDE if novo else AZUL,
        "timestamp": versao["date_created"],
        "footer": {"text": "Hexium • " + (rotulo or ("Novo mod" if novo else "Atualização"))},
    }
    if versao.get("icon"):
        embed["thumbnail"] = {"url": versao["icon"]}
    return {"embeds": [embed], "allowed_mentions": {"parse": []}}


def postar(webhook, mensagem):
    corpo = json.dumps(mensagem).encode()
    for _ in range(5):
        req = urllib.request.Request(
            webhook,
            data=corpo,
            headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
        )
        try:
            with urllib.request.urlopen(req, timeout=30):
                time.sleep(0.5)
                return
        except urllib.error.HTTPError as erro:
            if erro.code != 429:  # 429 = Discord pediu para esperar
                detalhe = erro.read().decode(errors="replace")[:300]
                sys.exit(f"O Discord recusou a mensagem (HTTP {erro.code}): {detalhe}")
            time.sleep(float(erro.headers.get("Retry-After") or 5))
    sys.exit("O Discord continua limitando os envios; tento de novo na próxima vez.")


def salvar_estado(estado):
    texto = json.dumps(estado, indent=2, sort_keys=True, ensure_ascii=False)
    ARQ_ESTADO.write_text(texto + "\n", encoding="utf-8")


def main():
    autores = ler_autores()
    if not autores:
        aviso = "Nenhum autor em autores.txt. Escreva um por linha, sem o #."
        if "--teste" in sys.argv:
            sys.exit(aviso)
        print(aviso)  # sem erro, para o agendamento não falhar antes da configuração
        return
    webhook = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook:
        sys.exit("Falta definir DISCORD_WEBHOOK_URL.")

    # Do mais antigo ao mais recente, para o canal ficar em ordem cronológica.
    mods = [
        (mod, ultima_versao(mod))
        for mod in baixar_mods()
        if mod["owner"].lower() in autores and mod["versions"]
    ]
    mods.sort(key=lambda par: par[1]["date_created"])

    encontrados = {mod["owner"].lower() for mod, _ in mods}
    for chave, nome in autores.items():
        if chave not in encontrados:
            print(f"AVISO: autor '{nome}' não encontrado; confira o nome no link do mod.")

    if "--teste" in sys.argv:
        if not mods:
            sys.exit("Nenhum mod dos seus autores para usar no teste.")
        mod, versao = mods[-1]
        postar(webhook, montar_mensagem(mod, versao, novo=False))
        print(f"Teste enviado: {mod['full_name']} {versao['version_number']}")
        return

    # estado: autor -> mod -> data da última versão já vista
    antigo = {}
    if ARQ_ESTADO.exists():
        antigo = json.loads(ARQ_ESTADO.read_text(encoding="utf-8"))
    estado = {chave: antigo[chave] for chave in autores if chave in antigo}

    # Autor recém-adicionado: registra o que já existe sem inundar o canal.
    for chave in autores.keys() - estado.keys():
        estado[chave] = {
            mod["name"]: versao["date_created"]
            for mod, versao in mods
            if mod["owner"].lower() == chave
        }
        print(f"Acompanhando {autores[chave]} ({len(estado[chave])} mods).")
    salvar_estado(estado)

    # Cada item: (mod, versão, é mod novo?, rótulo)
    fila = []
    for mod, ultima in mods:
        if "--todos" in sys.argv:
            fila.append((mod, ultima, False, "Já publicado"))
            continue
        anterior = estado[mod["owner"].lower()].get(mod["name"])
        novas = [v for v in mod["versions"] if anterior is None or v["date_created"] > anterior]
        novas.sort(key=lambda v: v["date_created"])
        for i, versao in enumerate(novas):
            fila.append((mod, versao, anterior is None and i == 0, None))
    fila.sort(key=lambda item: item[1]["date_created"])

    enviados = 0
    for mod, versao, novo, rotulo in fila:
        postar(webhook, montar_mensagem(mod, versao, novo, rotulo))
        estado[mod["owner"].lower()][mod["name"]] = versao["date_created"]
        salvar_estado(estado)  # a cada envio, para não repetir se algo falhar
        enviados += 1
        print(f"Postado: {mod['full_name']} {versao['version_number']}")
    print(f"{enviados} publicação(ões) postada(s).")


if __name__ == "__main__":
    main()
