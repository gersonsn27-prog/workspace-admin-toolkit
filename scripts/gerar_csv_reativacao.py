#!/usr/bin/env python3
"""Gera CSVs de atualização Workspace; nunca chama API de alteração nem importa arquivos."""
import argparse,collections,csv,datetime,hashlib,json,os
from pathlib import Path
COLS=['First Name [Required]','Last Name [Required]','Email Address [Required]','Password [Required]','Org Unit Path [Required]','New Status [Upload Only]']

def write_csv(path, cols, rows):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(cols);w.writerows(rows)

def generate(source, output, domain, batch_size):
    if not 1 <= batch_size <= 150000: raise ValueError('Tamanho de lote inválido')
    with open(source,encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        required={'primaryEmail','name.givenName','name.familyName','orgUnitPath','suspended','archived','isAdmin','isDelegatedAdmin'}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):raise ValueError('Campos obrigatórios ausentes')
        data=list(reader)
    chosen=[];pending=[];seen=set();reasons=collections.Counter();orgs=collections.Counter()
    for x in data:
        email=x['primaryEmail'].strip().lower();issues=[]
        if email in seen:raise ValueError('Inventário duplicado; geração cancelada')
        seen.add(email)
        if not email.endswith('@'+domain) or email.count('@')!=1:raise ValueError('Conta fora do domínio; geração cancelada')
        if x['suspended'].lower()!='true':raise ValueError('Conta não suspensa no inventário')
        for key in ('archived','isAdmin','isDelegatedAdmin'):
            if x[key].lower() not in ('true','false'):issues.append(key+' indeterminado')
        if x['archived'].lower()=='true':issues.append('arquivada: Active também pode desarquivar')
        if x['isAdmin'].lower()=='true' or x['isDelegatedAdmin'].lower()=='true':issues.append('conta administrativa: revisão necessária')
        if not x['name.givenName'].strip() or not x['name.familyName'].strip():issues.append('nome incompleto')
        if not x['orgUnitPath'].startswith('/'):issues.append('unidade inválida')
        if issues:pending.append([email,x['orgUnitPath'],'; '.join(issues)]);continue
        chosen.append([x['name.givenName'],x['name.familyName'],x['primaryEmail'],'****',x['orgUnitPath'],'Active'])
        reasons[x.get('suspensionReason') or '(não informado)']+=1;orgs[x['orgUnitPath']]+=1
    if not chosen:raise ValueError('Nenhuma conta elegível')
    output.mkdir(mode=0o700,parents=True,exist_ok=False)
    chosen.sort(key=lambda x:(x[4],x[2].lower()))
    write_csv(output/'REATIVAR_TODOS.csv',COLS,chosen)
    batches=[]
    for start in range(0,len(chosen),batch_size):
        path=output/f'LOTE_{start//batch_size+1:02d}.csv';part=chosen[start:start+batch_size]
        write_csv(path,COLS,part);batches.append({'arquivo':path.name,'contas':len(part)})
    write_csv(output/'RESUMO_POR_UNIDADE_NAO_IMPORTAR.csv',['Unidade organizacional','Contas suspensas'],sorted(orgs.items()))
    write_csv(output/'PENDENCIAS_NAO_IMPORTAR.csv',['Email','Unidade','Motivo'],pending)
    manifest={'gerado_em':datetime.datetime.now().astimezone().isoformat(timespec='seconds'),'dominio':domain,'inventario_contas':len(data),'contas_preparadas':len(chosen),'pendencias':len(pending),'unidades':len(orgs),'motivos_suspensao':dict(reasons),'lotes':batches,'senha':'**** preserva a senha existente','acao_executada':'Somente geração de CSV; nenhuma conta alterada','aviso':'Use o consolidado OU os lotes, nunca ambos. CSV é retrato da coleta; confirmar resultados após importação. Motivo ADMIN pode representar suspensão intencional.','arquivos':{p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in output.glob('*.csv')}}
    fd=os.open(output/'MANIFESTO.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(manifest,f,ensure_ascii=False,indent=2)
    return manifest

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--inventario',required=True);p.add_argument('--saida',required=True);p.add_argument('--dominio',required=True);p.add_argument('--tamanho-lote',type=int,default=5000);a=p.parse_args()
    print(json.dumps(generate(a.inventario,Path(a.saida),a.dominio,a.tamanho_lote),ensure_ascii=False,indent=2))
