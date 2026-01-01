# 🤖 Bot de Trading V5 - Otimizado

Bot de trading automatizado para criptomoedas com estratégias avançadas, gestão de risco dinâmica e sistema de backtest robusto.

## 📁 Estrutura do Projeto

```
BOT_TRADING-V_5/
├── src/                          # Código fonte principal
│   ├── config.py                 # Configurações centralizadas
│   ├── bot.py                    # Bot principal
│   ├── run_backtest.py           # Script de backtest
│   │
│   ├── analysis/                 # Análise técnica
│   │   └── indicators.py         # Indicadores e geração de sinais
│   │
│   ├── strategies/               # Estratégias de trading
│   │   ├── risk_manager.py       # Gestão de risco dinâmica
│   │   └── mean_reversion.py     # Estratégia de reversão à média
│   │
│   ├── backtest/                 # Sistema de backtest
│   │   ├── backtester.py         # Backtester principal
│   │   ├── fast_backtester.py    # Backtester otimizado
│   │   └── advanced_backtester.py # Backtester avançado
│   │
│   └── utils/                    # Utilitários
│       └── helpers.py            # Funções auxiliares
│
├── BOT_V4/                       # Versão anterior (referência)
├── docs/                         # Documentação
├── archive/                      # Arquivos arquivados
├── requirements.txt              # Dependências
└── .gitignore                    # Arquivos ignorados
```

## 🚀 Instalação

```bash
# Clone o repositório
git clone https://github.com/AnubisKiller/BOT_TRADING-V_5.git
cd BOT_TRADING-V_5

# Instale as dependências
pip install -r requirements.txt

# Configure as variáveis de ambiente
cp .env .env
# Edite o arquivo .env com suas credenciais
```

## ⚙️ Configuração

Edite o arquivo `src/config.py` ou crie um arquivo `.env`:

```env
BINANCE_API_KEY=sua_api_key
BINANCE_API_SECRET=sua_api_secret
TELEGRAM_BOT_TOKEN=seu_token_telegram
TELEGRAM_CHAT_ID=seu_chat_id
```

## 📊 Uso

### Executar o Bot
```bash
cd src
python bot.py
```

### Executar Backtest
```bash
cd src
python run_backtest.py
```

### Backtest Rápido
```bash
cd src
python backtest/fast_backtester.py
```

### Backtest Avançado
```bash
cd src
python backtest/advanced_backtester.py
```

### Estratégia Mean Reversion
```bash
cd src
python strategies/mean_reversion.py
```

## 🎯 Estratégias Disponíveis

### 1. Momentum (Padrão)
- Segue tendências usando EMA, MACD, RSI
- Melhor para mercados em tendência
- Filtros de ADX e volume

### 2. Mean Reversion
- Compra em sobrevenda, vende em sobrecompra
- Usa Bollinger Bands e RSI
- Melhor para mercados laterais

## 💡 Melhorias da V5

### Gestão de Risco Dinâmica
- Stop Loss baseado em ATR (volatilidade)
- Take Profit adaptativo
- Trailing Stop automático
- Limites de segurança configuráveis

### Filtros de Mercado
- Filtro de volume mínimo
- Filtro de volatilidade (ATR)
- Filtro de força de tendência (ADX)

### Sistema de Backtest
- Múltiplas estratégias
- Otimização de parâmetros
- Relatórios detalhados
- Análise por tipo de saída

## 📈 Parâmetros Otimizados

| Parâmetro | Valor | Descrição |
|-----------|-------|-----------|
| BUY_THRESHOLD | 35 | Score mínimo para compra |
| SELL_THRESHOLD | -35 | Score máximo para venda |
| ATR_STOP_MULT | 1.5 | Multiplicador ATR para stop |
| ATR_PROFIT_MULT | 3.0 | Multiplicador ATR para take profit |
| TRAILING_ACTIVATION | 1.5% | Ativação do trailing stop |
| TRAILING_DISTANCE | 0.8% | Distância do trailing |

## ⚠️ Avisos Importantes

1. **Risco**: Trading de criptomoedas envolve alto risco. Nunca invista mais do que pode perder.

2. **Testnet**: Sempre teste primeiro no modo TESTNET antes de usar dinheiro real.

3. **Backtest**: Resultados passados não garantem resultados futuros.

4. **Mercado**: A estratégia pode ter desempenho diferente em diferentes condições de mercado.

## 📝 Licença

Este projeto é para fins educacionais. Use por sua conta e risco.

## 🤝 Contribuições

Contribuições são bem-vindas! Abra uma issue ou pull request.