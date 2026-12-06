#!/usr/bin/env python3
"""Posta no Instagram (@usexero.se) o que está na grade e já passou da hora. Só biblioteca padrão.

  IG_TOKEN=... python3 agenda/postar.py            (publica o que venceu)
  python3 agenda/postar.py --ensaio                (não chama a Meta: só confere a grade)
  python3 agenda/postar.py --ensaio --grade x.json --agora 2026-12-07T20:00:00-03:00   (para testes)
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

AGENDA = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AGENDA)
GRADE = os.path.join(AGENDA, 'grade.json')
REGISTRO = os.path.join(AGENDA, 'publicados.json')
API = 'https://graph.facebook.com/v27.0'
RAW = 'https://raw.githubusercontent.com/Juscelinoo/use-xero-midia'
CONTA = 'usexero.se'
ATRASO_MAX = datetime.timedelta(hours=6)


class Falha(Exception):
    """Erro de um passo. A mensagem nunca leva token nem URL com token."""


def ler(caminho):
    with open(caminho, encoding='utf-8') as f:
        return json.load(f)


def gravar(caminho, dados):
    with open(caminho, 'w', encoding='utf-8') as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
        f.write('\n')


def hora(texto):
    d = datetime.datetime.fromisoformat(texto)
    if d.tzinfo is None:
        raise ValueError(f'"{texto}" sem fuso (use o formato 2026-12-07T19:00:00-03:00)')
    return d


def devidos(grade, registrados, agora):
    """(a_postar, atrasados): itens com `quando` <= agora e id fora do registro.
    Atrasado = passou mais de 6 horas da hora marcada; esse não é postado."""
    a_postar, atrasados = [], []
    for item in sorted(grade, key=lambda i: hora(i['quando'])):
        if item['id'] in registrados or hora(item['quando']) > agora:
            continue
        (atrasados if agora - hora(item['quando']) > ATRASO_MAX else a_postar).append(item)
    return a_postar, atrasados


def problemas(grade):
    """Lista de erros de formato da grade, conferindo os arquivos no disco."""
    erros, vistos = [], set()
    for i, it in enumerate(grade):
        n = it.get('id') or f'#{i}'
        e = lambda m: erros.append(f'{n}: {m}')
        if not it.get('id'):
            e('sem id')
        elif it['id'] in vistos:
            e('id repetido')
        vistos.add(it.get('id'))
        try:
            hora(it['quando'])
        except (KeyError, ValueError) as x:
            e(f'quando inválido ({x})')
        tipo, imgs, leg = it.get('tipo'), it.get('imagens') or [], it.get('legenda') or ''
        if tipo not in ('carrossel', 'imagem', 'story'):
            e(f'tipo "{tipo}" inválido')
        if tipo == 'carrossel' and not 2 <= len(imgs) <= 10:
            e(f'carrossel precisa de 2 a 10 imagens (tem {len(imgs)})')
        if tipo in ('imagem', 'story') and len(imgs) != 1:
            e(f'{tipo} precisa de exatamente 1 imagem (tem {len(imgs)})')
        for c in imgs:
            if not os.path.isfile(os.path.join(RAIZ, c)):
                e(f'imagem não existe: {c}')
        if tipo in ('carrossel', 'imagem') and not leg.strip():
            e('sem legenda')
        if len(leg) >= 2200:
            e(f'legenda com {len(leg)} caracteres (limite 2200)')
        if len(re.findall(r'#\w+', leg)) >= 30:
            e('30 hashtags ou mais')
    return erros


# ---------- Meta ----------

def api(passo, metodo, caminho, **p):
    p = {k: str(v).lower() if isinstance(v, bool) else v for k, v in p.items() if v is not None}
    p['access_token'] = os.environ['IG_TOKEN']
    q = urllib.parse.urlencode(p)
    req = urllib.request.Request(API + caminho + ('?' + q if metodo == 'GET' else ''),
                                 data=None if metodo == 'GET' else q.encode(), method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            erro = json.load(e)['error']
        except Exception:
            erro = {'message': 'resposta sem detalhe'}
        raise Falha(f'passo "{passo}" (HTTP {e.code}, código {erro.get("code")}): {erro.get("message")}') from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise Falha(f'passo "{passo}": sem resposta da Meta ({type(e).__name__})') from None


def achar_conta():
    contas = api('ver a conta', 'GET', '/me/assigned_instagram_accounts', fields='id,username').get('data', [])
    for c in contas:
        if c.get('username', '').lower() == CONTA:
            return c['id']
    raise Falha(f'o token não alcança @{CONTA} (alcança: ' + (', '.join('@' + c.get('username', '?') for c in contas) or 'nenhuma') + ')')


def esperar(container):
    for _ in range(24):  # 5 s x 24 = 2 min
        st = api('esperar o contêiner', 'GET', f'/{container}', fields='status_code').get('status_code')
        if st == 'FINISHED':
            return
        if st in ('ERROR', 'EXPIRED'):
            raise Falha(f'passo "esperar o contêiner": terminou com status {st}')
        time.sleep(5)
    raise Falha('passo "esperar o contêiner": não ficou pronto em 2 minutos')


def publicar(ig, container):
    # A Meta às vezes responde código 24 a contêiner pronto. Repetir não duplica: o mesmo contêiner nunca sai duas vezes.
    for t in range(3):
        try:
            return api('publicar', 'POST', f'/{ig}/media_publish', creation_id=container)['id']
        except Falha:
            if t == 2:
                raise
            time.sleep(10)


def url_imagem(sha, caminho):
    url = f'{RAW}/{sha}/{urllib.parse.quote(caminho)}'
    for t in range(3):
        try:
            if urllib.request.urlopen(urllib.request.Request(url, method='HEAD'), timeout=15).status == 200:
                return url
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(5)
    raise Falha(f'passo "conferir a imagem": {caminho} não responde 200 no GitHub (commit {sha[:7]}; ela foi enviada ao repositório?)')


def postar_item(ig, item, sha):
    urls = [url_imagem(sha, c) for c in item['imagens']]
    leg, alt = item.get('legenda'), item.get('alt')
    if item['tipo'] == 'carrossel':
        filhos = [api(f'criar a imagem {i + 1}', 'POST', f'/{ig}/media', image_url=u, is_carousel_item=True,
                      alt_text=alt if i == 0 else None)['id'] for i, u in enumerate(urls)]
        for f in filhos:
            esperar(f)
        c = api('criar o carrossel', 'POST', f'/{ig}/media', media_type='CAROUSEL', children=','.join(filhos), caption=leg)['id']
    elif item['tipo'] == 'imagem':
        c = api('criar a imagem', 'POST', f'/{ig}/media', image_url=urls[0], caption=leg, alt_text=alt)['id']
    else:
        c = api('criar o story', 'POST', f'/{ig}/media', image_url=urls[0], media_type='STORIES')['id']
    esperar(c)
    return publicar(ig, c)


def agora_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--ensaio', action='store_true', help='não chama a Meta; lista e confere a grade')
    a.add_argument('--grade', default=GRADE)
    a.add_argument('--agora', help='hora de referência (ISO com fuso), para testes')
    x = a.parse_args()

    agora = hora(x.agora) if x.agora else datetime.datetime.now().astimezone()
    grade = ler(x.grade)
    registro = ler(REGISTRO) if os.path.exists(REGISTRO) else []
    a_postar, atrasados = devidos(grade, {r['id'] for r in registro}, agora)
    erros = problemas(grade)

    if x.ensaio:
        print(f'Ensaio: agora = {agora.isoformat(timespec="seconds")}; {len(grade)} item(ns) na grade.')
        for it in a_postar:
            print(f'  postaria: {it["id"]} ({it["tipo"]}, {len(it.get("imagens", []))} imagem(ns), marcado para {it["quando"]})')
        for it in atrasados:
            print(f'  pularia por atraso (mais de 6 h): {it["id"]} ({it["quando"]})')
        if not a_postar and not atrasados:
            print('  nada na hora.')
        for e in erros:
            print('  ERRO: ' + e)
        print('Grade com problemas.' if erros else 'Grade ok.')
        return 1 if erros else 0

    mudou = False
    for it in atrasados:
        print(f'{it["id"]}: pulado por atraso (marcado para {it["quando"]}).')
        registro.append({'id': it['id'], 'pulado': 'atraso', 'hora': agora_iso()})
        mudou = True
    if mudou:
        gravar(REGISTRO, registro)
    if not a_postar:
        print('Nada na hora.')
        return 0

    ruins = {e.split(':')[0] for e in erros}
    falhas = 0
    try:
        if not os.environ.get('IG_TOKEN'):
            raise Falha('IG_TOKEN não está definido')
        sha = os.environ.get('GITHUB_SHA') or subprocess.run(
            ['git', '-C', RAIZ, 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
        ig = achar_conta()
    except (Falha, subprocess.CalledProcessError) as e:
        print(f'ERRO: {e}. Não postei nada.')
        return 1

    for it in a_postar:
        try:
            if it['id'] in ruins:
                raise Falha('item com problema na grade: ' + '; '.join(e for e in erros if e.startswith(it['id'] + ':')))
            midia = postar_item(ig, it, sha)
            linha = {'id': it['id'], 'media_id': midia, 'permalink': '', 'hora': agora_iso()}
            registro.append(linha)
            gravar(REGISTRO, registro)  # logo depois de publicar: se cair daqui, o item não repete
            try:
                linha['permalink'] = api('pegar o link', 'GET', f'/{midia}', fields='permalink')['permalink']
                gravar(REGISTRO, registro)
            except Falha as e:
                print(f'{it["id"]}: publicado, mas sem o link ({e})')
            print(f'{it["id"]}: publicado {linha["permalink"]}')
        except Falha as e:
            falhas += 1
            print(f'ERRO em {it["id"]}: {e}')
    return 1 if falhas else 0


if __name__ == '__main__':
    sys.exit(main())
