"""
BOT DE TRADING V5 - OTIMIZADO
Com gestão de risco dinâmica, trailing stop e filtros de mercado
"""
import time
import threading
import pandas as pd
import numpy as np
from binance.client import Client
import sys
import os

# Adiciona o diretório src ao path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config
from analysis.indicators import TechnicalIndicators, SignalGenerator
from strategies.risk_manager import RiskManager, PositionTracker
from backtest.backtester import Backtester, DataLoader
from utils.helpers import StateManager, TelegramNotifier, Logger, format_price, format_percent

# Configura logging
logger = Logger.setup("BotV5", config.LOG_LEVEL, config.LOG_FILE)


class TradingBotV5:
    """Bot de Trading com estratégia otimizada"""
    
    def __init__(self):
        self.config = config
        self.state_manager = StateManager()
        self.notifier = TelegramNotifier(config.TELEGRAM_BOT_TOKEN, config.TELEGRAM_CHAT_ID)
        self.risk_manager = RiskManager(config)
        self.position_tracker = PositionTracker()
        
        self.symbol = config.SYMBOL
        self.test_mode = config.TEST_MODE
        
        # Inicializa cliente Binance
        try:
            if self.test_mode:
                self.client = Client(config.API_KEY, config.API_SECRET, testnet=True)
                self.client.API_URL = 'https://testnet.binance.vision/api'
            else:
                self.client = Client(config.API_KEY, config.API_SECRET, testnet=False)
            
            mode = 'TESTNET' if self.test_mode else 'PRODUÇÃO'
            logger.info(f"[SISTEMA] Bot V5 Online | Modo: {mode}")
            self.notifier.send_message(f"✅ *Bot V5 Conectado!*\nModo: {mode}")
            
        except Exception as e:
            logger.error(f"[ERRO] Falha na inicialização: {e}")
            sys.exit(1)
        
        # Estado
        self.in_position = self.state_manager.state["in_position"]
        self.last_buy_price = self.state_manager.state["last_buy_price"]
        self.total_profit_pct = self.state_manager.state["total_profit_pct"]
        self.auto_trading = False
        self.attempt_count = 0
        
        # Parâmetros de risco da posição atual
        self.current_stop_loss = 0
        self.current_take_profit = 0
    
    def get_data(self, limit: int = 100) -> pd.DataFrame:
        """Obtém dados de mercado"""
        try:
            klines = self.client.get_klines(
                symbol=self.symbol,
                interval=Client.KLINE_INTERVAL_15MINUTE,
                limit=limit
            )
            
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
            logger.error(f"Erro ao obter dados: {e}")
            return None
    
    def analyze(self, df: pd.DataFrame) -> dict:
        """Analisa mercado e gera sinal"""
        # Calcula indicadores
        tech = TechnicalIndicators(df, self.config)
        indicators = tech.calculate_all()
        
        # Gera sinal
        signal_gen = SignalGenerator(indicators, self.config)
        signal_result = signal_gen.calculate_score()
        
        # Verifica condições de mercado
        market_conditions = signal_gen.check_market_conditions()
        
        return {
            'score': signal_result['final_score'],
            'signal': signal_result['signal'],
            'confidence': signal_result['confidence'],
            'components': signal_result['components'],
            'indicators': indicators,
            'market_conditions': market_conditions
        }
    
    def execute_trade(self, analysis: dict, manual_qty: float = None):
        """Executa trade baseado na análise"""
        self.attempt_count += 1
        
        score = analysis['score']
        signal = analysis['signal']
        indicators = analysis['indicators']
        market_conditions = analysis['market_conditions']
        
        current_price = float(self.client.get_symbol_ticker(symbol=self.symbol)['price'])
        
        # Log da análise
        direction = "ALTA 📈" if score > 10 else "BAIXA 📉" if score < -10 else "NEUTRO ⚖️"
        prob = min(abs(score), 100)
        
        log_msg = f"#{self.attempt_count} | {direction} ({prob:.0f}%) | {format_price(current_price)}"
        
        if self.in_position:
            profit = ((current_price / self.last_buy_price) - 1) * 100
            log_msg += f" | Lucro: {format_percent(profit)}"
            
            # Verifica saída
            exit_check = self.risk_manager.should_exit(
                current_price, self.last_buy_price,
                self.current_stop_loss, self.current_take_profit
            )
            
            if exit_check['exit']:
                log_msg += f" | SAÍDA: {exit_check['reason']}"
                self._sell(current_price, exit_check['reason'])
            elif signal == 'SELL':
                log_msg += " | SINAL DE VENDA"
                self._sell(current_price, 'SIGNAL')
        else:
            # Verifica entrada
            if signal == 'BUY' and market_conditions['can_trade']:
                log_msg += " | SINAL DE COMPRA"
                self._buy(current_price, indicators, manual_qty)
            elif not market_conditions['can_trade']:
                warnings = ', '.join(market_conditions['warnings'][:2])
                log_msg += f" | FILTRADO: {warnings}"
        
        logger.info(log_msg)
    
    def _buy(self, price: float, indicators: dict, manual_qty: float = None):
        """Executa compra"""
        try:
            account = self.client.get_account()
            usdt = next(float(b['free']) for b in account['balances'] if b['asset'] == 'USDT')
            
            precision = self._get_lot_precision()
            
            # Calcula quantidade
            if manual_qty:
                qty = manual_qty
            else:
                qty = (usdt * self.config.BANK_PERCENT) / price
            
            qty = float(f"{qty:.{precision}f}")
            
            if qty * price < self.config.MIN_TRADE_VALUE:
                logger.warning(f"Valor muito baixo: {qty * price:.2f} USDT")
                return
            
            # Calcula parâmetros de risco
            atr = indicators.get('atr', price * 0.02)
            atr_ratio = indicators.get('atr_ratio', 1)
            
            risk_params = self.risk_manager.calculate_risk_params(price, atr, usdt)
            
            # Ajusta para volatilidade
            sl_pct, tp_pct = self.risk_manager.adjust_for_volatility(
                risk_params.stop_loss_percent,
                risk_params.take_profit_percent,
                atr_ratio
            )
            
            self.current_stop_loss = price * (1 - sl_pct)
            self.current_take_profit = price * (1 + tp_pct)
            
            # Executa ordem
            order = self.client.order_market_buy(symbol=self.symbol, quantity=qty)
            
            exec_price = float(order['fills'][0]['price']) if order.get('fills') else price
            
            # Atualiza estado
            self.last_buy_price = exec_price
            self.in_position = True
            self.risk_manager.init_trailing_stop(exec_price)
            
            self.state_manager.save_state({
                "in_position": True,
                "last_buy_price": exec_price
            })
            
            self.notifier.notify_trade("BUY", self.symbol, exec_price, qty)
            
            logger.info(f"✅ COMPRA: {qty} {self.symbol} @ {format_price(exec_price)}")
            logger.info(f"   Stop: {format_price(self.current_stop_loss)} | Take: {format_price(self.current_take_profit)}")
            
        except Exception as e:
            logger.error(f"Erro na compra: {e}")
    
    def _sell(self, price: float, reason: str, manual_qty: float = None):
        """Executa venda"""
        try:
            base_asset = self.symbol.replace('USDT', '')
            account = self.client.get_account()
            crypto_bal = next(float(b['free']) for b in account['balances'] if b['asset'] == base_asset)
            
            precision = self._get_lot_precision()
            qty = manual_qty if manual_qty else crypto_bal
            qty = float(f"{qty:.{precision}f}")
            
            if qty <= 0:
                logger.warning("Quantidade insuficiente para venda")
                return
            
            # Executa ordem
            order = self.client.order_market_sell(symbol=self.symbol, quantity=qty)
            
            exec_price = float(order['fills'][0]['price']) if order.get('fills') else price
            
            # Calcula lucro
            profit = ((exec_price / self.last_buy_price) - 1) * 100 if self.last_buy_price > 0 else 0
            self.total_profit_pct += profit
            
            # Atualiza estado
            self.in_position = False
            
            self.state_manager.save_state({
                "in_position": False,
                "last_buy_price": 0.0,
                "total_profit_pct": self.total_profit_pct
            })
            
            self.state_manager.add_trade({
                'side': 'SELL',
                'price': exec_price,
                'quantity': qty,
                'profit': profit,
                'reason': reason
            })
            
            self.notifier.notify_trade("SELL", self.symbol, exec_price, qty, profit)
            
            emoji = "📈" if profit > 0 else "📉"
            logger.info(f"✅ VENDA: {qty} {self.symbol} @ {format_price(exec_price)} | {emoji} {format_percent(profit)} | {reason}")
            
        except Exception as e:
            logger.error(f"Erro na venda: {e}")
    
    def _get_lot_precision(self) -> int:
        """Obtém precisão do lote"""
        try:
            info = self.client.get_symbol_info(self.symbol)
            step = next(f['stepSize'] for f in info['filters'] if f['filterType'] == 'LOT_SIZE')
            return int(round(-np.log10(float(step)), 0))
        except:
            return 6
    
    def run(self):
        """Loop principal do bot"""
        logger.info("[SISTEMA] Bot V5 Online. Pressione 'z' para o menu.")
        
        # Inicia listener de comandos
        threading.Thread(target=self._command_listener, daemon=True).start()
        
        while True:
            if self.auto_trading:
                df = self.get_data()
                if df is not None:
                    analysis = self.analyze(df)
                    self.execute_trade(analysis)
                time.sleep(self.config.CYCLE_INTERVAL)
            else:
                time.sleep(1)
    
    def _command_listener(self):
        """Escuta comandos do usuário"""
        while True:
            try:
                cmd = input().strip().lower()
                if cmd == 'z':
                    self._show_menu()
            except Exception as e:
                logger.error(f"Erro no listener: {e}")
    
    def _show_menu(self):
        """Mostra menu interativo"""
        print(f"""
╔══════════════════════════════════════╗
║         BOT TRADING V5 MENU          ║
╠══════════════════════════════════════╣
║ [1] Auto-Trading: {'ON 🟢' if self.auto_trading else 'OFF 🔴'}
║ [2] Ver Saldo
║ [3] Compra Manual
║ [4] Venda Manual
║ [5] Análise Atual
║ [6] Backtest (7 dias)
║ [7] Otimizar Parâmetros
║ [8] Estatísticas
║ [0] Sair
╚══════════════════════════════════════╝
""")
        
        try:
            choice = input("Escolha: ").strip()
            
            if choice == '1':
                self.auto_trading = not self.auto_trading
                status = "ATIVADO" if self.auto_trading else "DESATIVADO"
                print(f"\n✅ Auto-Trading {status}\n")
                
            elif choice == '2':
                self._show_balance()
                
            elif choice == '3':
                qty = float(input("Quantidade para COMPRA: "))
                df = self.get_data()
                if df is not None:
                    analysis = self.analyze(df)
                    analysis['score'] = 100  # Força compra
                    self.execute_trade(analysis, manual_qty=qty)
                    
            elif choice == '4':
                qty = float(input("Quantidade para VENDA: "))
                price = float(self.client.get_symbol_ticker(symbol=self.symbol)['price'])
                self._sell(price, 'MANUAL', manual_qty=qty)
                
            elif choice == '5':
                self._show_analysis()
                
            elif choice == '6':
                self._run_backtest()
                
            elif choice == '7':
                self._optimize_params()
                
            elif choice == '8':
                self._show_stats()
                
            elif choice == '0':
                print("\n👋 Encerrando bot...\n")
                sys.exit(0)
                
        except Exception as e:
            print(f"Erro: {e}")
    
    def _show_balance(self):
        """Mostra saldo detalhado"""
        try:
            account = self.client.get_account()
            base = self.symbol.replace('USDT', '')
            price = float(self.client.get_symbol_ticker(symbol=self.symbol)['price'])
            
            print("\n" + "=" * 45)
            print(" 💰 SALDO DETALHADO ".center(45))
            print("=" * 45)
            
            total_usdt = 0
            for b in account['balances']:
                asset, free = b['asset'], float(b['free'])
                if asset == 'USDT' and free > 0:
                    print(f"  USDT: {free:.2f}")
                    total_usdt += free
                elif asset == base and free > 0:
                    val = free * price
                    print(f"  {asset}: {free:.6f} (≈ {val:.2f} USDT)")
                    total_usdt += val
            
            print("-" * 45)
            print(f"  TOTAL: {total_usdt:.2f} USDT")
            print(f"  LUCRO ACUMULADO: {format_percent(self.total_profit_pct)}")
            print("=" * 45 + "\n")
            
        except Exception as e:
            print(f"Erro ao obter saldo: {e}")
    
    def _show_analysis(self):
        """Mostra análise atual"""
        df = self.get_data()
        if df is None:
            print("Erro ao obter dados")
            return
        
        analysis = self.analyze(df)
        price = float(self.client.get_symbol_ticker(symbol=self.symbol)['price'])
        
        print("\n" + "=" * 50)
        print(" 📊 ANÁLISE ATUAL ".center(50))
        print("=" * 50)
        print(f"  Preço: {format_price(price)}")
        print(f"  Score: {analysis['score']:.1f}")
        print(f"  Sinal: {analysis['signal']}")
        print(f"  Confiança: {analysis['confidence']:.1%}")
        print("-" * 50)
        print("  COMPONENTES:")
        for k, v in analysis['components'].items():
            print(f"    {k}: {v:.1f}")
        print("-" * 50)
        print("  INDICADORES:")
        ind = analysis['indicators']
        print(f"    RSI: {ind.get('rsi', 0):.1f}")
        print(f"    MACD: {ind.get('macd_cross', 'NONE')}")
        print(f"    EMA: {ind.get('ema_trend', 'NONE')}")
        print(f"    ADX: {ind.get('adx', 0):.1f} ({ind.get('trend_strength', 'WEAK')})")
        print(f"    ATR Ratio: {ind.get('atr_ratio', 1):.2f}x")
        print(f"    Volume Ratio: {ind.get('volume_ratio', 1):.2f}x")
        print("-" * 50)
        mc = analysis['market_conditions']
        status = "✅ OK" if mc['can_trade'] else "❌ FILTRADO"
        print(f"  MERCADO: {status}")
        if mc['warnings']:
            for w in mc['warnings']:
                print(f"    ⚠️ {w}")
        print("=" * 50 + "\n")
    
    def _run_backtest(self, days: int = 7):
        """Executa backtest"""
        print(f"\n⏳ Executando backtest de {days} dias...")
        
        try:
            df = DataLoader.from_yfinance("BTC-USD", days=days, interval="15m")
            
            backtester = Backtester(self.config)
            result = backtester.run(df)
            
            report = backtester.format_report(result, self.symbol, days)
            print(report)
            
            self.notifier.send_message(report)
            
        except Exception as e:
            print(f"Erro no backtest: {e}")
    
    def _optimize_params(self):
        """Otimiza parâmetros"""
        print("\n⏳ Otimizando parâmetros (pode demorar)...")
        
        try:
            df = DataLoader.from_yfinance("BTC-USD", days=14, interval="15m")
            
            backtester = Backtester(self.config)
            results = backtester.optimize(df)
            
            best = results['best_params']
            print("\n" + "=" * 50)
            print(" 🎯 MELHORES PARÂMETROS ".center(50))
            print("=" * 50)
            print(f"  Buy Threshold: {best['buy_threshold']}")
            print(f"  Sell Threshold: {best['sell_threshold']}")
            print(f"  Retorno: {best['result'].total_return:.2f}%")
            print(f"  Win Rate: {best['result'].win_rate:.1f}%")
            print(f"  Max Drawdown: {best['result'].max_drawdown:.2f}%")
            print("=" * 50 + "\n")
            
        except Exception as e:
            print(f"Erro na otimização: {e}")
    
    def _show_stats(self):
        """Mostra estatísticas"""
        stats = self.state_manager.get_stats()
        
        print("\n" + "=" * 45)
        print(" 📈 ESTATÍSTICAS ".center(45))
        print("=" * 45)
        print(f"  Total de Trades: {stats['total_trades']}")
        print(f"  Trades Vencedores: {stats['winning_trades']}")
        print(f"  Win Rate: {stats['win_rate']:.1f}%")
        print(f"  Lucro Total: {format_percent(stats['total_profit'])}")
        print(f"  Em Posição: {'Sim' if stats['in_position'] else 'Não'}")
        print("=" * 45 + "\n")


if __name__ == "__main__":
    bot = TradingBotV5()
    bot.run()
