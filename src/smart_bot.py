#!/usr/bin/env python3
"""
SMART BOT V5 - BOT INTELIGENTE COM DETECÇÃO DE REGIME
Só opera em condições favoráveis, notifica via Telegram
"""
import time
import json
import os
import sys
import pandas as pd
import numpy as np
from datetime import datetime
from binance.client import Client
from ta.trend import EMAIndicator, MACD, ADXIndicator
from ta.momentum import RSIIndicator
from ta.volatility import BollingerBands, AverageTrueRange
import requests

# Configurações
SYMBOL = "BTCUSDT"
INTERVAL = Client.KLINE_INTERVAL_15MINUTE
CHECK_INTERVAL = 60  # segundos entre verificações
STATE_FILE = "bot_state.json"


class MarketRegime:
    """Detecta regime de mercado"""
    
    BULLISH = "BULLISH"
    BEARISH = "BEARISH"
    RANGING = "RANGING"
    VOLATILE = "VOLATILE"
    
    @staticmethod
    def detect(df: pd.DataFrame) -> dict:
        """Detecta regime atual do mercado"""
        # EMAs
        ema_21 = EMAIndicator(close=df['close'], window=21).ema_indicator()
        ema_55 = EMAIndicator(close=df['close'], window=55).ema_indicator()
        ema_89 = EMAIndicator(close=df['close'], window=89).ema_indicator()
        
        # ADX
        adx = ADXIndicator(high=df['high'], low=df['low'], close=df['close'], window=14)
        adx_value = adx.adx().iloc[-1]
        di_plus = adx.adx_pos().iloc[-1]
        di_minus = adx.adx_neg().iloc[-1]
        
        # ATR
        atr = AverageTrueRange(high=df['high'], low=df['low'], close=df['close'], window=14)
        atr_value = atr.average_true_range().iloc[-1]
        atr_avg = atr.average_true_range().rolling(50).mean().iloc[-1]
        volatility = atr_value / atr_avg if atr_avg > 0 else 1
        
        # Tendência de preço
        price_change_7d = (df['close'].iloc[-1] / df['close'].iloc[-96*7] - 1) * 100 if len(df) > 96*7 else 0
        price_change_1d = (df['close'].iloc[-1] / df['close'].iloc[-96] - 1) * 100 if len(df) > 96 else 0
        
        # Alinhamento de EMAs
        current_price = df['close'].iloc[-1]
        ema_21_val = ema_21.iloc[-1]
        ema_55_val = ema_55.iloc[-1]
        ema_89_val = ema_89.iloc[-1]
        
        ema_aligned_up = ema_21_val > ema_55_val > ema_89_val
        ema_aligned_down = ema_21_val < ema_55_val < ema_89_val
        
        # Determina regime
        if volatility > 2.0:
            regime = MarketRegime.VOLATILE
            confidence = min(volatility / 2, 1)
        elif adx_value > 25:
            if di_plus > di_minus and ema_aligned_up:
                regime = MarketRegime.BULLISH
                confidence = min(adx_value / 50, 1)
            elif di_minus > di_plus and ema_aligned_down:
                regime = MarketRegime.BEARISH
                confidence = min(adx_value / 50, 1)
            else:
                regime = MarketRegime.RANGING
                confidence = 0.5
        else:
            regime = MarketRegime.RANGING
            confidence = 1 - (adx_value / 25)
        
        return {
            'regime': regime,
            'confidence': confidence,
            'adx': adx_value,
            'volatility': volatility,
            'price_change_7d': price_change_7d,
            'price_change_1d': price_change_1d,
            'ema_aligned_up': ema_aligned_up,
            'ema_aligned_down': ema_aligned_down,
            'can_trade_long': regime == MarketRegime.BULLISH and confidence > 0.5,
            'can_trade_short': regime == MarketRegime.BEARISH and confidence > 0.5,
        }


class TelegramNotifier:
    """Notificações via Telegram"""
    
    def __init__(self, token: str, chat_id: str):
        self.token = token
        self.chat_id = chat_id
        self.enabled = bool(token and chat_id)
    
    def send(self, message: str):
        if not self.enabled:
            print(f"[TELEGRAM] {message}")
            return
        
        try:
            url = f"https://api.telegram.org/bot{self.token}/sendMessage"
            data = {
                "chat_id": self.chat_id,
                "text": message,
                "parse_mode": "Markdown"
            }
            requests.post(url, data=data, timeout=10)
        except Exception as e:
            print(f"Erro Telegram: {e}")


class SmartBot:
    """Bot inteligente com detecção de regime"""
    
    def __init__(self):
        # Carrega configurações
        self.load_config()
        
        # Inicializa cliente
        self.client = None
        self.init_client()
        
        # Notificador
        self.notifier = TelegramNotifier(
            os.getenv('TELEGRAM_BOT_TOKEN', ''),
            os.getenv('TELEGRAM_CHAT_ID', '')
        )
        
        # Estado
        self.state = self.load_state()
        self.last_regime = None
        self.last_notification = 0
        
        print("=" * 60)
        print(" 🤖 SMART BOT V5 INICIADO ".center(60))
        print("=" * 60)
    
    def load_config(self):
        """Carrega configurações"""
        from dotenv import load_dotenv
        load_dotenv()
        
        self.api_key = os.getenv('BINANCE_API_KEY', '')
        self.api_secret = os.getenv('BINANCE_API_SECRET', '')
        self.test_mode = os.getenv('TEST_MODE', 'true').lower() == 'true'
    
    def init_client(self):
        """Inicializa cliente Binance"""
        try:
            if self.test_mode:
                self.client = Client(self.api_key, self.api_secret, testnet=True)
                self.client.API_URL = 'https://testnet.binance.vision/api'
                print("📡 Conectado à Binance TESTNET")
            else:
                self.client = Client(self.api_key, self.api_secret)
                print("📡 Conectado à Binance PRODUÇÃO")
        except Exception as e:
            print(f"⚠️ Erro ao conectar: {e}")
            print("Continuando em modo de monitoramento...")
    
    def load_state(self) -> dict:
        """Carrega estado do bot"""
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE, 'r') as f:
                return json.load(f)
        return {
            'in_position': False,
            'entry_price': 0,
            'total_profit': 0,
            'trades': 0,
            'last_regime': None
        }
    
    def save_state(self):
        """Salva estado do bot"""
        with open(STATE_FILE, 'w') as f:
            json.dump(self.state, f, indent=2)
    
    def get_data(self, limit: int = 500) -> pd.DataFrame:
        """Obtém dados de mercado"""
        try:
            if self.client:
                klines = self.client.get_klines(
                    symbol=SYMBOL,
                    interval=INTERVAL,
                    limit=limit
                )
            else:
                # Fallback para yfinance
                import yfinance as yf
                df = yf.download('BTC-USD', period='7d', interval='15m', progress=False)
                df.columns = [col[0].lower() if isinstance(col, tuple) else col.lower() for col in df.columns]
                return df
            
            df = pd.DataFrame(klines, columns=[
                'timestamp', 'open', 'high', 'low', 'close', 'volume',
                'close_time', 'quote_volume', 'trades', 'taker_buy_base',
                'taker_buy_quote', 'ignore'
            ])
            
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            for col in ['open', 'high', 'low', 'close', 'volume']:
                df[col] = df[col].astype(float)
            df.set_index('timestamp', inplace=True)
            
            return df
        except Exception as e:
            print(f"Erro ao obter dados: {e}")
            return None
    
    def analyze_market(self) -> dict:
        """Analisa mercado atual"""
        df = self.get_data()
        if df is None or len(df) < 100:
            return None
        
        # Detecta regime
        regime_info = MarketRegime.detect(df)
        
        # Preço atual
        current_price = df['close'].iloc[-1]
        
        # RSI
        rsi = RSIIndicator(close=df['close'], window=14).rsi().iloc[-1]
        
        # Bollinger
        bb = BollingerBands(close=df['close'], window=20, window_dev=2)
        bb_pct = (current_price - bb.bollinger_lband().iloc[-1]) / \
                 (bb.bollinger_hband().iloc[-1] - bb.bollinger_lband().iloc[-1])
        
        return {
            'price': current_price,
            'rsi': rsi,
            'bb_pct': bb_pct,
            **regime_info
        }
    
    def format_status(self, analysis: dict) -> str:
        """Formata status para exibição"""
        regime_emoji = {
            MarketRegime.BULLISH: "🟢 ALTA",
            MarketRegime.BEARISH: "🔴 BAIXA",
            MarketRegime.RANGING: "🟡 LATERAL",
            MarketRegime.VOLATILE: "⚡ VOLÁTIL"
        }
        
        status = f"""
{'=' * 50}
📊 *ANÁLISE DE MERCADO - {SYMBOL}*
{'=' * 50}
💰 Preço: ${analysis['price']:,.2f}
📈 Regime: {regime_emoji.get(analysis['regime'], '❓')}
📊 Confiança: {analysis['confidence']:.0%}
📉 ADX: {analysis['adx']:.1f}
⚡ Volatilidade: {analysis['volatility']:.2f}x
📊 RSI: {analysis['rsi']:.1f}
📊 BB%: {analysis['bb_pct']:.1%}
📅 Var 24h: {analysis['price_change_1d']:+.2f}%
📅 Var 7d: {analysis['price_change_7d']:+.2f}%
{'=' * 50}
"""
        
        if analysis['can_trade_long']:
            status += "\n✅ *CONDIÇÕES FAVORÁVEIS PARA COMPRA*"
        elif analysis['can_trade_short']:
            status += "\n⚠️ *MERCADO EM BAIXA - EVITAR COMPRAS*"
        else:
            status += "\n⏸️ *AGUARDANDO MELHORES CONDIÇÕES*"
        
        return status
    
    def check_regime_change(self, analysis: dict):
        """Verifica mudança de regime e notifica"""
        current_regime = analysis['regime']
        
        if self.last_regime and current_regime != self.last_regime:
            # Regime mudou
            now = time.time()
            if now - self.last_notification > 3600:  # Máximo 1 notificação por hora
                msg = f"""
🔔 *MUDANÇA DE REGIME DETECTADA*

De: {self.last_regime}
Para: {current_regime}

{self.format_status(analysis)}
"""
                self.notifier.send(msg)
                self.last_notification = now
        
        self.last_regime = current_regime
    
    def run(self):
        """Loop principal do bot"""
        print("\n🚀 Bot iniciado. Monitorando mercado...")
        print("Pressione Ctrl+C para parar.\n")
        
        # Envia status inicial
        analysis = self.analyze_market()
        if analysis:
            status = self.format_status(analysis)
            print(status)
            self.notifier.send(f"🤖 *Bot V5 Online*\n{status}")
        
        cycle = 0
        while True:
            try:
                cycle += 1
                
                # Analisa mercado
                analysis = self.analyze_market()
                
                if analysis:
                    # Verifica mudança de regime
                    self.check_regime_change(analysis)
                    
                    # Log a cada 10 ciclos
                    if cycle % 10 == 0:
                        regime_emoji = {
                            MarketRegime.BULLISH: "🟢",
                            MarketRegime.BEARISH: "🔴",
                            MarketRegime.RANGING: "🟡",
                            MarketRegime.VOLATILE: "⚡"
                        }
                        emoji = regime_emoji.get(analysis['regime'], '❓')
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                              f"${analysis['price']:,.0f} | "
                              f"{emoji} {analysis['regime']} | "
                              f"RSI: {analysis['rsi']:.0f} | "
                              f"ADX: {analysis['adx']:.0f}")
                    
                    # Notificação periódica (a cada 4 horas)
                    if cycle % (4 * 60) == 0:
                        self.notifier.send(self.format_status(analysis))
                
                time.sleep(CHECK_INTERVAL)
                
            except KeyboardInterrupt:
                print("\n\n👋 Bot encerrado pelo usuário.")
                self.notifier.send("🛑 *Bot V5 Encerrado*")
                break
            except Exception as e:
                print(f"Erro: {e}")
                time.sleep(60)


def main():
    """Função principal"""
    print("""
╔══════════════════════════════════════════════════════════╗
║                    SMART BOT V5                          ║
║         Bot Inteligente com Detecção de Regime           ║
╠══════════════════════════════════════════════════════════╣
║  Este bot monitora o mercado e notifica quando há        ║
║  condições favoráveis para trading.                      ║
║                                                          ║
║  ⚠️  MERCADO ATUAL EM TENDÊNCIA DE BAIXA                 ║
║  O bot está em modo de MONITORAMENTO                     ║
║  Notificações serão enviadas quando o mercado mudar      ║
╚══════════════════════════════════════════════════════════╝
""")
    
    bot = SmartBot()
    bot.run()


if __name__ == "__main__":
    main()
