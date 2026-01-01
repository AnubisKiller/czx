# 🚀 Guia de Configuração Definitivo - Bot de Trading V4 (100% Gratuito)

Este bot foi totalmente refatorado para ser **independente de APIs pagas**. Ele utiliza bibliotecas Python e fontes públicas para realizar uma análise multidimensional completa.

## 1. Instalação de Dependências
Execute o comando abaixo no seu terminal (PyCharm Terminal ou CMD) para instalar todas as ferramentas necessárias:

```bash
pip install pandas numpy python-binance ta scipy plotly matplotlib mplfinance requests yfinance pytrends
```

## 2. Obtendo Chaves de API (Apenas Binance)

### A. Binance (Obrigatório para Operar)
1. Acesse sua conta na [Binance](https://www.binance.com/).
2. Vá em **Gerenciamento de API**.
3. Crie uma nova API Key.
4. **Importante**: Ative apenas "Enable Reading" e "Enable Spot & Margin Trading". **NUNCA** ative "Enable Withdrawals".
5. Copie a `API_KEY` e a `API_SECRET` para o arquivo `config.py`.

## 3. Camadas de Inteligência (Já Ativadas e Gratuitas)

Você **NÃO** precisa de chaves extras para as seguintes funcionalidades:

*   **Análise Macro**: Utiliza a biblioteca `yfinance` para monitorar o Índice do Dólar (DXY) e o S&P 500 em tempo real.
*   **Sentimento Social**: Utiliza o **Fear & Greed Index** e o **Google Trends** (via `pytrends`) para medir o interesse do público.
*   **Dados On-Chain**: Utiliza a API pública da **Blockchain.com** para monitorar a saúde da rede (Hashrate).
*   **Indicadores Técnicos**: Analisa RSI, MACD, Bandas de Bollinger e Médias Móveis usando os dados gratuitos da Binance.

## 4. Como Executar
1. Abra o projeto no PyCharm.
2. Certifique-se de que o `config.py` está com suas chaves da Binance.
3. Execute o arquivo `main.py`.
4. O bot iniciará o loop de análise, somando os pontos de todas as camadas para decidir se deve comprar ou vender.

---
**Dica de Segurança**: Mantenha `TEST_MODE = True` no `config.py` até que você esteja confortável com as decisões do bot. Em modo de teste, ele simula as ordens sem usar seu saldo real.
