"""
Configuração Central do Bot de Trading V5
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ============================================
# API BINANCE
# ============================================
API_KEY = os.getenv("BINANCE_API_KEY", "")
API_SECRET = os.getenv("BINANCE_API_SECRET", "")
TEST_MODE = True  # True = Testnet

# ============================================
# TELEGRAM
# ============================================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# ============================================
# TRADING
# ============================================
SYMBOL = "BTCUSDT"
INTERVAL = "15m"
BANK_PERCENT = 0.50  # 50% do saldo por trade

# ============================================
# GESTÃO DE RISCO DINÂMICA (ATR-based)
# ============================================
# Stop Loss e Take Profit são calculados dinamicamente baseados no ATR
ATR_STOP_MULTIPLIER = 1.5    # Stop = ATR * 1.5
ATR_PROFIT_MULTIPLIER = 3.0  # Take Profit = ATR * 3.0

# Limites fixos de segurança
MAX_STOP_LOSS = 0.05         # Máximo 5% de stop
MIN_STOP_LOSS = 0.01         # Mínimo 1% de stop
MAX_TAKE_PROFIT = 0.10       # Máximo 10% de take profit
MIN_TAKE_PROFIT = 0.02       # Mínimo 2% de take profit

# Trailing Stop
USE_TRAILING_STOP = True
TRAILING_STOP_ACTIVATION = 0.015  # Ativa após 1.5% de lucro
TRAILING_STOP_DISTANCE = 0.008    # Distância de 0.8%

# ============================================
# THRESHOLDS DE SINAL (Otimizados)
# ============================================
BUY_THRESHOLD = 35   # Score mínimo para compra
SELL_THRESHOLD = -35 # Score máximo para venda

# ============================================
# INDICADORES
# ============================================
RSI_PERIOD = 14
RSI_OVERSOLD = 30
RSI_OVERBOUGHT = 70

MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9

BB_PERIOD = 20
BB_STD_DEV = 2

EMA_FAST = 9
EMA_SLOW = 21

ATR_PERIOD = 14
VOLUME_PERIOD = 20

# ============================================
# PESOS DOS INDICADORES (Otimizados)
# ============================================
WEIGHTS = {
    'trend': 0.30,       # Tendência (EMA cross, direção)
    'momentum': 0.25,    # RSI, MACD
    'volatility': 0.15,  # Bollinger, ATR
    'volume': 0.15,      # Volume relativo
    'patterns': 0.15     # Padrões de candle
}

# ============================================
# FILTROS DE MERCADO
# ============================================
MIN_VOLUME_RATIO = 0.8   # Volume mínimo vs média
MIN_ATR_RATIO = 0.5      # ATR mínimo vs média (evita mercado parado)
MAX_ATR_RATIO = 3.0      # ATR máximo vs média (evita volatilidade extrema)

# ============================================
# OPERACIONAL
# ============================================
CYCLE_INTERVAL = 30      # Segundos entre análises
KLINES_LIMIT = 100       # Candles para análise
TRADING_FEE = 0.001      # 0.1%
MIN_TRADE_VALUE = 10.0   # Mínimo em USDT

# ============================================
# IA (Opcional)
# ============================================
USE_AI_MACRO = False
USE_LOCAL_AI = False
LOCAL_AI_URL = "http://localhost:11434/v1"
LOCAL_AI_MODEL = "tinydolphin"
OPENAI_API_KEY = ""

# ============================================
# LOGGING
# ============================================
LOG_LEVEL = "INFO"
LOG_FILE = "trading_bot.log"
