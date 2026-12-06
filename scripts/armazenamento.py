#!/usr/bin/env python3
"""Coleta somente-leitura do armazenamento por usuario (Reports API usage).
Escopo: admin.reports.usage.readonly. Saida: diretório 'saida' do config.json
Uso: workspace_armazenamento.py [--data YYYY-MM-DD] [--limite N]
"""
import argparse, csv, json, os, sqlite3, sys, time, datetime as dt
from google.oauth2 import service_account
from google.auth.transport.requests import AuthorizedSession

CFG = json.load(open(os.environ.get('WS_CONFIG', 'config.json')))
SCOPE = 'https://www.googleapis.com/auth/admin.reports.usage.readonly'
OUT = CFG.get('saida', './saida')
PARAMS = ('accounts:used_quota_in_mb,accounts:drive_used_quota_in_mb,'
          'accounts:gmail_used_quota_in_mb,accounts:gplus_photos_used_quota_in_mb,'
          'accounts:total_quota_in_mb')
URL = 'https://admin.googleapis.com/admin/reports/v1/usage/users/all/dates/%s'


def sessao():
    for t in range(6):
        try:
            cr = service_account.Credentials.from_service_account_file(
                CFG['credenciais_conta_servico'], scopes=[SCOPE], subject=CFG['administrador'])
            s = AuthorizedSession(cr)
            s.get('https://admin.googleapis.com/admin/reports/v1/usage/users/all/dates/2026-01-01',
                  params={'maxResults': 1})  # forca emissao do token
            return s
        except Exception as e:
            if 'unauthorized_client' not in str(e):
                raise
            print('propagando escopo, aguardando 45s...', file=sys.stderr); time.sleep(45)
    raise SystemExit('unauthorized_client persistente')


def coleta(s, data, limite=None):
    linhas, tok = [], None
    while True:
        p = {'parameters': PARAMS, 'maxResults': 1000}
        if tok: p['pageToken'] = tok
        for t in range(4):
            r = s.get(URL % data, params=p)
            if r.status_code in (429, 500, 503): time.sleep(5 * (t + 1)); continue
            break
        if r.status_code != 200:
            return r.status_code, r.text[:300]
        j = r.json()
        for u in j.get('usageReports', []):
            d = {x['name'].split(':')[1]: int(x.get('intValue', 0)) for x in u.get('parameters', []) if 'intValue' in x}
            linhas.append((u['entity']['userEmail'], d.get('used_quota_in_mb', 0), d.get('drive_used_quota_in_mb', 0),
                           d.get('gmail_used_quota_in_mb', 0), d.get('gplus_photos_used_quota_in_mb', 0),
                           d.get('total_quota_in_mb', 0)))
        warn = j.get('warnings')
        if warn: return 'WARN', json.dumps(warn)[:300]
        tok = j.get('nextPageToken')
        print(len(linhas), file=sys.stderr)
        if not tok or (limite and len(linhas) >= limite): return 200, linhas


FAIXAS = [('0 MB', 0, 0), ('1 MB a 100 MB', 1, 100), ('100 MB a 1 GB', 101, 1024), ('1 GB a 5 GB', 1025, 5120),
          ('5 GB a 15 GB', 5121, 15360), ('acima de 15 GB', 15361, 10**12)]


def resumo(linhas, data):
    tot = len(linhas)
    faixas = {n: sum(1 for l in linhas if a <= l[1] <= b) for n, a, b in FAIXAS}
    soma = sum(l[1] for l in linhas)
    top = sorted(linhas, key=lambda l: -l[1])[:20]
    return {'data_referencia': data, 'gerado_em': dt.datetime.now().isoformat(timespec='seconds'),
            'contas_no_relatorio': tot, 'contas_com_uso_acima_de_0MB': sum(1 for l in linhas if l[1] > 0),
            'contas_com_uso_acima_de_100MB': sum(1 for l in linhas if l[1] > 100),
            'contas_com_uso_acima_de_1GB': sum(1 for l in linhas if l[1] > 1024),
            'uso_total_GB': round(soma / 1024, 1), 'drive_total_GB': round(sum(l[2] for l in linhas) / 1024, 1),
            'gmail_total_GB': round(sum(l[3] for l in linhas) / 1024, 1),
            'fotos_total_GB': round(sum(l[4] for l in linhas) / 1024, 1),
            'faixas': faixas, 'top20_MB': [{'email': l[0], 'usado_MB': l[1]} for l in top]}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data'); ap.add_argument('--limite', type=int)
    a = ap.parse_args()
    os.makedirs(OUT, mode=0o700, exist_ok=True)
    s = sessao()
    hoje = dt.date.today()
    datas = [a.data] if a.data else [(hoje - dt.timedelta(days=n)).isoformat() for n in range(2, 8)]
    for d in datas:
        st, res = coleta(s, d, a.limite)
        if st == 200:
            break
        print('data', d, 'sem dados:', st, str(res)[:150], file=sys.stderr)
    else:
        raise SystemExit('nenhuma data com dados')
    csvp = f'{OUT}/uso_{d}.csv'
    fd = os.open(csvp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['email', 'usado_mb', 'drive_mb', 'gmail_mb', 'fotos_mb', 'cota_total_mb']); w.writerows(res)
    r = resumo(res, d)
    fd = os.open(f'{OUT}/resumo_{d}.json', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f: json.dump(r, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in r.items() if k != 'top20_MB'}, ensure_ascii=False, indent=1))
    print('CSV:', csvp)


if __name__ == '__main__':
    main()
