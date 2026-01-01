# 🚀 Guia de Configuração - BOT V4 Refatorado

Esta versão inclui melhorias críticas de segurança, notificações via Telegram e gestão de risco dinâmica.

## 1. Instalação de Dependências
Além das dependências anteriores, instale a biblioteca para gerenciar o arquivo `.env`:

```bash
pip install python-dotenv requests pandas numpy python-binance ta scipy plotly matplotlib mplfinance yfinance pytrends
```

## 2. Configuração de Segurança (.env)
**NUNCA** coloque suas chaves diretamente no código.
1. Renomeie o arquivo `.env.example` para `.env`.
2. Abra o arquivo `.env` e preencha com suas informações:
   - `BINANCE_API_KEY`: Sua chave da Binance.
   - `BINANCE_API_SECRET`: Seu segredo da Binance.
   - `TELEGRAM_BOT_TOKEN`: O token que você recebe do @BotFather no Telegram.
   - `TELEGRAM_CHAT_ID`: Seu ID de usuário (pode ser obtido via @userinfobot).

## 3. Como configurar o Telegram
1. No Telegram, procure por `@BotFather` e crie um novo bot com `/newbot`.
2. Copie o **API Token** fornecido.
3. Procure por `@userinfobot` e envie qualquer mensagem para obter seu **Id**.
4. Coloque esses dois valores no seu arquivo `.env`.

## 4. Gestão de Risco
O bot agora salva o estado em um arquivo `estado_bot.json`. 
- **Stop Loss:** Configurado como 1% no `config.py`.
- **Take Profit:** Configurado como 3% no `config.py`.
- O bot ajusta esses valores dinamicamente se detectar sinais fortes de reversão.

## 5. Execução
Basta rodar o arquivo `main.py`. O bot enviará uma mensagem de boas-vindas no seu Telegram assim que estiver online.

---
**Aviso:** Comece sempre com `TEST_MODE = True` no `config.py` para validar a estratégia sem risco financeiro.
