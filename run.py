#!/usr/bin/env python3
"""
BOT TRADING V5 - SCRIPT DE INICIALIZAÇÃO
Execute: python run.py
"""
import os
import sys

# Adiciona src ao path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

def main():
    print("""
╔══════════════════════════════════════════════════════════════════╗
║                      BOT TRADING V5                              ║
║                   Sistema de Trading Automatizado                ║
╠══════════════════════════════════════════════════════════════════╣
║                                                                  ║
║  [1] 📊 Executar Backtest Rápido                                 ║
║  [2] 🎯 Otimizar Parâmetros                                      ║
║  [3] 📈 Análise de Mercado                                       ║
║  [4] 🤖 Iniciar Bot de Monitoramento                             ║
║  [5] 💹 Iniciar Bot de Trading (requer API keys)                 ║
║  [0] ❌ Sair                                                      ║
║                                                                  ║
╚══════════════════════════════════════════════════════════════════╝
""")
    
    try:
        choice = input("Escolha uma opção: ").strip()
    except:
        choice = "3"
    
    if choice == "1":
        run_backtest()
    elif choice == "2":
        run_optimization()
    elif choice == "3":
        run_analysis()
    elif choice == "4":
        run_monitor()
    elif choice == "5":
        run_trading()
    elif choice == "0":
        print("\n👋 Até logo!\n")
        sys.exit(0)
    else:
        print("\nOpção inválida. Executando análise de mercado...\n")
        run_analysis()


def run_backtest():
    """Executa backtest rápido"""
    print("\n⏳ Executando backtest...\n")
    from optimizer.bidirectional_strategy import run_bidirectional_optimization
    run_bidirectional_optimization()


def run_optimization():
    """Executa otimização de parâmetros"""
    print("\n⏳ Otimizando parâmetros...\n")
    from optimizer.scalping_strategy import run_scalping_optimization
    run_scalping_optimization()


def run_analysis():
    """Executa análise de mercado"""
    import yfinance as yf
    import pandas as pd
    from ta.trend import EMAIndicator, ADXIndicator
    from ta.momentum import RSIIndicator
    from ta.volatility import BollingerBands, AverageTrueRange
    
    print("\n⏳ Analisando mercado...\n")
    
    # Carrega dados
    df = yf.download('BTC-USD', period='30d', interval='15m', progress=False)
    df.columns = [col[0].lower() if isinstance(col, tuple) else col.lower() for col in df.columns]
    
    # Calcula indicadores
    df['ema_21'] = EMAIndicator(close=df['close'], window=21).ema_indicator()
    df['ema_55'] = EMAIndicator(close=df['close'], window=55).ema_indicator()
    df['rsi'] = RSIIndicator(close=df['close'], window=14).rsi()
    
    adx = ADXIndicator(high=df['high'], low=df['low'], close=df['close'], window=14)
    df['adx'] = adx.adx()
    df['di_plus'] = adx.adx_pos()
    df['di_minus'] = adx.adx_neg()
    
    bb = BollingerBands(close=df['close'], window=20, window_dev=2)
    df['bb_pct'] = (df['close'] - bb.bollinger_lband()) / (bb.bollinger_hband() - bb.bollinger_lband())
    
    atr = AverageTrueRange(high=df['high'], low=df['low'], close=df['close'], window=14)
    df['atr'] = atr.average_true_range()
    
    # Últimos valores
    last = df.iloc[-1]
    price = last['close']
    rsi = last['rsi']
    adx_val = last['adx']
    bb_pct = last['bb_pct']
    
    # Variações
    price_1d = (df['close'].iloc[-1] / df['close'].iloc[-96] - 1) * 100 if len(df) > 96 else 0
    price_7d = (df['close'].iloc[-1] / df['close'].iloc[-96*7] - 1) * 100 if len(df) > 96*7 else 0
    
    # Tendência
    ema_up = last['ema_21'] > last['ema_55']
    di_up = last['di_plus'] > last['di_minus']
    
    # Determina regime
    if adx_val > 25:
        if ema_up and di_up:
            regime = "🟢 TENDÊNCIA DE ALTA"
            recommendation = "✅ Condições favoráveis para COMPRA"
        elif not ema_up and not di_up:
            regime = "🔴 TENDÊNCIA DE BAIXA"
            recommendation = "⚠️ Evitar compras, aguardar reversão"
        else:
            regime = "🟡 TRANSIÇÃO"
            recommendation = "⏸️ Aguardar confirmação de tendência"
    else:
        regime = "🟡 MERCADO LATERAL"
        recommendation = "⏸️ Mercado sem tendência definida"
    
    print("=" * 60)
    print(" 📊 ANÁLISE DE MERCADO - BTC/USD ".center(60))
    print("=" * 60)
    print(f"""
💰 Preço Atual: ${price:,.2f}
📈 Variação 24h: {price_1d:+.2f}%
📅 Variação 7d: {price_7d:+.2f}%

📊 INDICADORES:
   RSI (14): {rsi:.1f} {'(Sobrevendido)' if rsi < 30 else '(Sobrecomprado)' if rsi > 70 else ''}
   ADX: {adx_val:.1f} {'(Tendência Forte)' if adx_val > 25 else '(Sem Tendência)'}
   BB%: {bb_pct:.1%}
   EMA 21 > 55: {'Sim ✅' if ema_up else 'Não ❌'}
   DI+ > DI-: {'Sim ✅' if di_up else 'Não ❌'}

🎯 REGIME: {regime}

💡 RECOMENDAÇÃO: {recommendation}
""")
    print("=" * 60)
    
    # Aviso importante
    if price_7d < -5:
        print("""
⚠️  AVISO IMPORTANTE:
    O mercado está em tendência de BAIXA nos últimos 7 dias.
    Estratégias de COMPRA terão dificuldade em lucrar.
    
    OPÇÕES:
    1. Aguardar reversão de tendência
    2. Operar SHORT (venda a descoberto) se disponível
    3. Usar estratégia de scalping com alvos pequenos
""")


def run_monitor():
    """Inicia bot de monitoramento"""
    print("\n🤖 Iniciando bot de monitoramento...\n")
    from smart_bot import main
    main()


def run_trading():
    """Inicia bot de trading"""
    # Verifica se há credenciais
    from dotenv import load_dotenv
    load_dotenv()
    
    api_key = os.getenv('BINANCE_API_KEY')
    api_secret = os.getenv('BINANCE_API_SECRET')
    
    if not api_key or not api_secret:
        print("""
⚠️  CREDENCIAIS NÃO CONFIGURADAS

Para usar o bot de trading, configure suas credenciais:

1. Copie o arquivo .env para .env:
   cp .env .env

2. Edite o arquivo .env com suas chaves da Binance:
   BINANCE_API_KEY=sua_api_key
   BINANCE_API_SECRET=sua_api_secret

3. (Opcional) Configure o Telegram para notificações:
   TELEGRAM_BOT_TOKEN=seu_token
   TELEGRAM_CHAT_ID=seu_chat_id

4. Execute novamente: python run.py
""")
        return
    
    print("\n🤖 Iniciando bot de trading...\n")
    from bot import TradingBotV5
    bot = TradingBotV5()
    bot.run()


if __name__ == "__main__":
    main()
