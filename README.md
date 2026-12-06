<div align="center">

# 🛡️ Workspace Admin Toolkit

**Scripts somente-leitura para administração e auditoria do Google Workspace: uso de armazenamento e preparação segura de reativação de contas.**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Workspace](https://img.shields.io/badge/Admin%20SDK-Reports%20API-34A853?logo=googleworkspace&logoColor=white)

</div>

Ferramentas criadas para a administração de um domínio educacional com dezenas de milhares de contas. Seguem o princípio
**leitura primeiro, alteração só com revisão humana**: nenhum script aqui altera contas.

## 📦 Scripts

### `scripts/armazenamento.py`
Coleta o uso de armazenamento por usuário via **Reports API** (escopo `admin.reports.usage.readonly`), com retry para limite de taxa e
para propagação de escopo da delegação de domínio.
- Gera CSV por conta (total, Drive, Gmail, Fotos) e um **resumo em JSON**: contas por faixa de uso, totais em GB e top 20 consumidores.
- Escolhe sozinho a data mais recente com dados (os relatórios têm atraso de dias).
- Arquivos criados com permissão `0600`.

```bash
python3 scripts/armazenamento.py --data 2026-01-15 --limite 5000
```

### `scripts/gerar_csv_reativacao.py`
Prepara os CSVs de atualização em massa do console Admin para **reativar contas suspensas**, sem chamar nenhuma API de alteração.
- Valida o inventário (duplicatas, conta fora do domínio, conta não suspensa, campos ausentes).
- **Separa para revisão** contas administrativas, arquivadas, sem nome ou com unidade inválida.
- Divide em lotes, gera manifesto e resumo por unidade; recusa sobrescrever uma saída existente.

```bash
python3 scripts/gerar_csv_reativacao.py --inventario inventario.csv --saida ./saida_lote --dominio example.edu.br --tamanho-lote 5000
```

## ⚙️ Configuração

```bash
cp config/config.example.json config.json   # domínio, administrador (delegação) e caminho da conta de serviço
export WS_CONFIG=./config.json
```

A conta de serviço precisa de delegação de domínio com apenas os escopos de leitura necessários. **Nunca versione a chave.**

## 🔒 Segurança

- Escopos mínimos e somente leitura; nenhuma senha real é gerada (placeholders nos CSVs).
- Saídas com permissão restrita e sem sobrescrita silenciosa.
- Exclusões e ações destrutivas são deliberadamente deixadas fora das ferramentas.

## 👥 Equipe

**Gerson Santos** — Analista de Infraestrutura e TI, COINF/SEMED São Luís – MA  
[github.com/gersonsn27-prog](https://github.com/gersonsn27-prog)
