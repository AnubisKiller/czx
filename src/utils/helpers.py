"""
Utilitários do Bot de Trading
"""
import json
import os
import requests
import logging
from datetime import datetime

logger = logging.getLogger("TradingBot.Utils")


class StateManager:
    """Gerencia estado persistente do bot"""
    
    def __init__(self, file_path: str = "estado_bot.json"):
        self.file_path = file_path
        self.default_state = {
            "in_position": False,
            "last_buy_price": 0.0,
            "total_profit_pct": 0.0,
            "total_trades": 0,
            "winning_trades": 0,
            "history": [],
            "last_update": None
        }
        self.state = self.load_state()
    
    def load_state(self) -> dict:
        """Carrega estado do arquivo"""
        if os.path.exists(self.file_path):
            try:
                with open(self.file_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Erro ao carregar estado: {e}")
                return self.default_state.copy()
        return self.default_state.copy()
    
    def save_state(self, new_state: dict = None):
        """Salva estado no arquivo"""
        if new_state:
            self.state.update(new_state)
        self.state['last_update'] = datetime.now().isoformat()
        
        try:
            with open(self.file_path, 'w', encoding='utf-8') as f:
                json.dump(self.state, f, indent=4, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Erro ao salvar estado: {e}")
    
    def add_trade(self, trade_data: dict):
        """Adiciona trade ao histórico"""
        self.state['history'].append({
            **trade_data,
            'timestamp': datetime.now().isoformat()
        })
        self.state['total_trades'] += 1
        if trade_data.get('profit', 0) > 0:
            self.state['winning_trades'] += 1
        self.save_state()
    
    def get_stats(self) -> dict:
        """Retorna estatísticas do bot"""
        total = self.state['total_trades']
        wins = self.state['winning_trades']
        
        return {
            'total_trades': total,
            'winning_trades': wins,
            'win_rate': (wins / total * 100) if total > 0 else 0,
            'total_profit': self.state['total_profit_pct'],
            'in_position': self.state['in_position']
        }


class TelegramNotifier:
    """Envia notificações via Telegram"""
    
    def __init__(self, token: str, chat_id: str):
        self.token = token
        self.chat_id = chat_id
        self.base_url = f"https://api.telegram.org/bot{token}/sendMessage"
        self.enabled = bool(token and chat_id)
    
    def send_message(self, text: str, parse_mode: str = "Markdown") -> bool:
        """Envia mensagem para o Telegram"""
        if not self.enabled:
            logger.warning("Telegram não configurado")
            return False
        
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode
        }
        
        try:
            response = requests.post(self.base_url, json=payload, timeout=15)
            if response.status_code == 200:
                return True
            else:
                logger.error(f"Telegram erro: {response.status_code} - {response.text}")
                return False
        except requests.exceptions.SSLError:
            logger.error("Telegram: Erro de SSL")
            return False
        except requests.exceptions.ConnectionError:
            logger.error("Telegram: Erro de conexão")
            return False
        except Exception as e:
            logger.error(f"Telegram: Erro inesperado: {e}")
            return False
    
    def notify_trade(self, side: str, symbol: str, price: float, 
                     qty: float, profit: float = None):
        """Notifica execução de trade"""
        emoji = "🚀 COMPRA" if side == "BUY" else "💰 VENDA"
        
        msg = f"*{emoji} EXECUTADA*\n\n"
        msg += f"*Ativo:* {symbol}\n"
        msg += f"*Preço:* ${price:,.2f}\n"
        msg += f"*Quantidade:* {qty:.6f}\n"
        
        if profit is not None:
            profit_emoji = "📈" if profit >= 0 else "📉"
            msg += f"*Lucro:* {profit_emoji} {profit:+.2f}%"
        
        self.send_message(msg)
    
    def notify_signal(self, signal: str, score: float, price: float, 
                      confidence: float):
        """Notifica sinal detectado"""
        if signal == 'BUY':
            emoji = "🟢"
        elif signal == 'SELL':
            emoji = "🔴"
        else:
            emoji = "⚪"
        
        msg = f"{emoji} *SINAL: {signal}*\n\n"
        msg += f"*Score:* {score:.1f}\n"
        msg += f"*Confiança:* {confidence:.1%}\n"
        msg += f"*Preço:* ${price:,.2f}"
        
        self.send_message(msg)
    
    def notify_error(self, error_msg: str):
        """Notifica erro"""
        self.send_message(f"⚠️ *ERRO:* {error_msg}")
    
    def notify_daily_report(self, stats: dict):
        """Envia relatório diário"""
        msg = "📊 *RELATÓRIO DIÁRIO*\n\n"
        msg += f"*Trades Hoje:* {stats.get('trades_today', 0)}\n"
        msg += f"*Lucro Hoje:* {stats.get('profit_today', 0):+.2f}%\n"
        msg += f"*Win Rate:* {stats.get('win_rate', 0):.1f}%\n"
        msg += f"*Saldo:* ${stats.get('balance', 0):,.2f}"
        
        self.send_message(msg)


class Logger:
    """Configuração de logging"""
    
    @staticmethod
    def setup(name: str = "TradingBot", level: str = "INFO", 
              log_file: str = "trading_bot.log"):
        """Configura logging"""
        import sys
        
        # Configura encoding para Windows
        if sys.platform == "win32":
            sys.stdout.reconfigure(encoding='utf-8', errors='backslashreplace')
        
        # Silencia logs de bibliotecas
        logging.getLogger('binance').setLevel(logging.ERROR)
        logging.getLogger('yfinance').setLevel(logging.ERROR)
        logging.getLogger('httpx').setLevel(logging.WARNING)
        logging.getLogger('urllib3').setLevel(logging.WARNING)
        
        # Configura logger principal
        log_level = getattr(logging, level.upper(), logging.INFO)
        
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler(sys.stdout)
            ]
        )
        
        return logging.getLogger(name)


def format_price(price: float, decimals: int = 2) -> str:
    """Formata preço para exibição"""
    return f"${price:,.{decimals}f}"


def format_percent(value: float, decimals: int = 2) -> str:
    """Formata percentual para exibição"""
    return f"{value:+.{decimals}f}%"


def calculate_lot_precision(client, symbol: str) -> int:
    """Calcula precisão do lote para o símbolo"""
    import numpy as np
    
    try:
        info = client.get_symbol_info(symbol)
        step = next(f['stepSize'] for f in info['filters'] 
                   if f['filterType'] == 'LOT_SIZE')
        return int(round(-np.log10(float(step)), 0))
    except:
        return 6


def validate_trade_value(value: float, min_value: float = 10.0) -> bool:
    """Valida se valor do trade é suficiente"""
    return value >= min_value
