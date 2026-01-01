"""
Sistema de Backtest Robusto
Simula estratégias com gestão de risco dinâmica
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from dataclasses import dataclass, field
import sys
sys.path.append('..')

from analysis.indicators import TechnicalIndicators, SignalGenerator
from strategies.risk_manager import RiskManager


@dataclass
class Trade:
    """Representa um trade executado"""
    entry_time: datetime
    exit_time: datetime
    entry_price: float
    exit_price: float
    quantity: float
    side: str  # 'BUY' ou 'SELL'
    profit_percent: float
    profit_value: float
    exit_reason: str
    score_at_entry: float = 0


@dataclass
class BacktestResult:
    """Resultado do backtest"""
    initial_balance: float
    final_balance: float
    total_return: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    avg_profit: float
    avg_loss: float
    max_drawdown: float
    profit_factor: float
    sharpe_ratio: float
    trades: List[Trade] = field(default_factory=list)
    equity_curve: List[float] = field(default_factory=list)


class Backtester:
    """Executa backtests com gestão de risco dinâmica"""
    
    def __init__(self, config=None, initial_balance: float = 1000.0, fee: float = 0.001):
        self.config = config
        self.initial_balance = initial_balance
        self.fee = fee
        self.risk_manager = RiskManager(config)
        
    def run(self, df: pd.DataFrame, 
            buy_threshold: float = 35,
            sell_threshold: float = -35,
            use_dynamic_risk: bool = True) -> BacktestResult:
        """
        Executa backtest completo
        
        Args:
            df: DataFrame com dados OHLCV
            buy_threshold: Score mínimo para compra
            sell_threshold: Score máximo para venda
            use_dynamic_risk: Usar gestão de risco dinâmica baseada em ATR
        """
        balance = self.initial_balance
        position = 0.0
        in_position = False
        entry_price = 0.0
        entry_time = None
        stop_loss = 0.0
        take_profit = 0.0
        entry_score = 0.0
        
        trades: List[Trade] = []
        equity_curve = [balance]
        peak_balance = balance
        max_drawdown = 0.0
        
        # Precisa de pelo menos 50 candles para indicadores
        start_idx = 50
        
        for i in range(start_idx, len(df)):
            current_time = df.index[i]
            current_price = float(df['close'].iloc[i])
            
            # Slice dos dados até o momento atual
            df_slice = df.iloc[max(0, i-100):i+1]
            
            # Calcula indicadores
            tech = TechnicalIndicators(df_slice, self.config)
            indicators = tech.calculate_all()
            
            # Gera sinal
            signal_gen = SignalGenerator(indicators, self.config)
            signal_result = signal_gen.calculate_score()
            score = signal_result['final_score']
            
            # Verifica condições de mercado
            market_conditions = signal_gen.check_market_conditions()
            
            if not in_position:
                # Verifica sinal de compra
                if score >= buy_threshold and market_conditions['can_trade']:
                    entry_price = current_price
                    entry_time = current_time
                    entry_score = score
                    
                    # Calcula parâmetros de risco
                    atr = indicators.get('atr', current_price * 0.02)
                    
                    if use_dynamic_risk:
                        risk_params = self.risk_manager.calculate_risk_params(
                            entry_price, atr, balance
                        )
                        stop_loss = risk_params.stop_loss_price
                        take_profit = risk_params.take_profit_price
                        
                        # Ajusta para volatilidade
                        atr_ratio = indicators.get('atr_ratio', 1)
                        sl_pct, tp_pct = self.risk_manager.adjust_for_volatility(
                            risk_params.stop_loss_percent,
                            risk_params.take_profit_percent,
                            atr_ratio
                        )
                        stop_loss = entry_price * (1 - sl_pct)
                        take_profit = entry_price * (1 + tp_pct)
                    else:
                        # Risco fixo
                        stop_loss = entry_price * 0.985  # 1.5%
                        take_profit = entry_price * 1.03  # 3%
                    
                    # Executa compra
                    balance *= (1 - self.fee)
                    position = balance / entry_price
                    balance = 0
                    in_position = True
                    
                    # Inicializa trailing stop
                    self.risk_manager.init_trailing_stop(entry_price)
                    
            else:
                # Verifica saída
                exit_check = self.risk_manager.should_exit(
                    current_price, entry_price, stop_loss, take_profit
                )
                
                # Também verifica sinal de venda
                signal_exit = score <= sell_threshold
                
                if exit_check['exit'] or signal_exit:
                    # Executa venda
                    balance = position * current_price
                    balance *= (1 - self.fee)
                    
                    profit_percent = ((current_price / entry_price) - 1) * 100
                    profit_value = position * (current_price - entry_price)
                    
                    exit_reason = exit_check['reason'] if exit_check['exit'] else 'SIGNAL'
                    
                    trade = Trade(
                        entry_time=entry_time,
                        exit_time=current_time,
                        entry_price=entry_price,
                        exit_price=current_price,
                        quantity=position,
                        side='BUY',
                        profit_percent=profit_percent,
                        profit_value=profit_value,
                        exit_reason=exit_reason,
                        score_at_entry=entry_score
                    )
                    trades.append(trade)
                    
                    position = 0
                    in_position = False
            
            # Atualiza equity curve
            current_equity = balance if not in_position else position * current_price
            equity_curve.append(current_equity)
            
            # Atualiza drawdown
            if current_equity > peak_balance:
                peak_balance = current_equity
            drawdown = (peak_balance - current_equity) / peak_balance
            max_drawdown = max(max_drawdown, drawdown)
        
        # Fecha posição aberta no final
        if in_position:
            final_price = float(df['close'].iloc[-1])
            balance = position * final_price * (1 - self.fee)
            
            profit_percent = ((final_price / entry_price) - 1) * 100
            profit_value = position * (final_price - entry_price)
            
            trade = Trade(
                entry_time=entry_time,
                exit_time=df.index[-1],
                entry_price=entry_price,
                exit_price=final_price,
                quantity=position,
                side='BUY',
                profit_percent=profit_percent,
                profit_value=profit_value,
                exit_reason='END_OF_DATA',
                score_at_entry=entry_score
            )
            trades.append(trade)
        
        # Calcula métricas
        return self._calculate_metrics(trades, equity_curve, max_drawdown)
    
    def _calculate_metrics(self, trades: List[Trade], equity_curve: List[float], 
                          max_drawdown: float) -> BacktestResult:
        """Calcula métricas do backtest"""
        if not trades:
            return BacktestResult(
                initial_balance=self.initial_balance,
                final_balance=self.initial_balance,
                total_return=0,
                total_trades=0,
                winning_trades=0,
                losing_trades=0,
                win_rate=0,
                avg_profit=0,
                avg_loss=0,
                max_drawdown=0,
                profit_factor=0,
                sharpe_ratio=0,
                trades=[],
                equity_curve=equity_curve
            )
        
        final_balance = equity_curve[-1]
        total_return = ((final_balance / self.initial_balance) - 1) * 100
        
        winning_trades = [t for t in trades if t.profit_percent > 0]
        losing_trades = [t for t in trades if t.profit_percent <= 0]
        
        win_rate = len(winning_trades) / len(trades) * 100 if trades else 0
        
        avg_profit = np.mean([t.profit_percent for t in winning_trades]) if winning_trades else 0
        avg_loss = np.mean([t.profit_percent for t in losing_trades]) if losing_trades else 0
        
        # Profit Factor
        gross_profit = sum(t.profit_value for t in winning_trades) if winning_trades else 0
        gross_loss = abs(sum(t.profit_value for t in losing_trades)) if losing_trades else 1
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        
        # Sharpe Ratio (simplificado)
        returns = np.diff(equity_curve) / equity_curve[:-1]
        sharpe_ratio = np.mean(returns) / np.std(returns) * np.sqrt(252) if np.std(returns) > 0 else 0
        
        return BacktestResult(
            initial_balance=self.initial_balance,
            final_balance=final_balance,
            total_return=total_return,
            total_trades=len(trades),
            winning_trades=len(winning_trades),
            losing_trades=len(losing_trades),
            win_rate=win_rate,
            avg_profit=avg_profit,
            avg_loss=avg_loss,
            max_drawdown=max_drawdown * 100,
            profit_factor=profit_factor,
            sharpe_ratio=sharpe_ratio,
            trades=trades,
            equity_curve=equity_curve
        )
    
    def optimize(self, df: pd.DataFrame, 
                 buy_range: tuple = (25, 50, 5),
                 sell_range: tuple = (-50, -25, 5)) -> Dict:
        """
        Otimiza parâmetros do backtest
        
        Args:
            df: DataFrame com dados
            buy_range: (min, max, step) para threshold de compra
            sell_range: (min, max, step) para threshold de venda
        """
        best_result = None
        best_params = {}
        all_results = []
        
        for buy_th in range(buy_range[0], buy_range[1] + 1, buy_range[2]):
            for sell_th in range(sell_range[0], sell_range[1] + 1, sell_range[2]):
                result = self.run(df, buy_threshold=buy_th, sell_threshold=sell_th)
                
                all_results.append({
                    'buy_threshold': buy_th,
                    'sell_threshold': sell_th,
                    'return': result.total_return,
                    'trades': result.total_trades,
                    'win_rate': result.win_rate,
                    'max_drawdown': result.max_drawdown,
                    'profit_factor': result.profit_factor
                })
                
                # Critério de otimização: retorno ajustado ao risco
                score = result.total_return * (result.win_rate / 100) / max(result.max_drawdown, 1)
                
                if best_result is None or score > best_result:
                    best_result = score
                    best_params = {
                        'buy_threshold': buy_th,
                        'sell_threshold': sell_th,
                        'result': result
                    }
        
        return {
            'best_params': best_params,
            'all_results': all_results
        }
    
    def format_report(self, result: BacktestResult, symbol: str = "BTCUSDT", 
                      days: int = 7) -> str:
        """Formata relatório do backtest"""
        report = f"""
📊 *RELATÓRIO DE BACKTEST*
{'='*40}

*Ativo:* {symbol}
*Período:* {days} dias
*Saldo Inicial:* ${result.initial_balance:,.2f}
*Saldo Final:* ${result.final_balance:,.2f}

📈 *PERFORMANCE*
{'─'*40}
*Retorno Total:* {result.total_return:+.2f}%
*Max Drawdown:* {result.max_drawdown:.2f}%
*Profit Factor:* {result.profit_factor:.2f}
*Sharpe Ratio:* {result.sharpe_ratio:.2f}

📊 *TRADES*
{'─'*40}
*Total de Trades:* {result.total_trades}
*Trades Vencedores:* {result.winning_trades}
*Trades Perdedores:* {result.losing_trades}
*Win Rate:* {result.win_rate:.1f}%
*Lucro Médio:* {result.avg_profit:+.2f}%
*Perda Média:* {result.avg_loss:.2f}%

"""
        # Análise por tipo de saída
        if result.trades:
            exit_reasons = {}
            for t in result.trades:
                reason = t.exit_reason
                if reason not in exit_reasons:
                    exit_reasons[reason] = {'count': 0, 'profit': 0}
                exit_reasons[reason]['count'] += 1
                exit_reasons[reason]['profit'] += t.profit_percent
            
            report += "📋 *SAÍDAS POR TIPO*\n"
            report += "─" * 40 + "\n"
            for reason, data in exit_reasons.items():
                avg = data['profit'] / data['count']
                report += f"*{reason}:* {data['count']} trades (média: {avg:+.2f}%)\n"
        
        # Avaliação final
        report += "\n" + "=" * 40 + "\n"
        if result.total_return > 5 and result.win_rate > 50:
            report += "🚀 *ESTRATÉGIA EXCELENTE!*"
        elif result.total_return > 0 and result.win_rate > 45:
            report += "✅ *ESTRATÉGIA LUCRATIVA*"
        elif result.total_return > -5:
            report += "⚠️ *ESTRATÉGIA PRECISA DE AJUSTES*"
        else:
            report += "❌ *ESTRATÉGIA NÃO RECOMENDADA*"
        
        return report


class DataLoader:
    """Carrega dados para backtest"""
    
    @staticmethod
    def from_binance(client, symbol: str, interval: str, days: int) -> pd.DataFrame:
        """Carrega dados da Binance"""
        from datetime import datetime, timedelta
        
        start_str = (datetime.now() - timedelta(days=days)).strftime("%d %b, %Y")
        klines = client.get_historical_klines(symbol, interval, start_str)
        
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
    
    @staticmethod
    def from_yfinance(symbol: str = "BTC-USD", days: int = 7, 
                      interval: str = "15m") -> pd.DataFrame:
        """Carrega dados do Yahoo Finance"""
        import yfinance as yf
        
        df = yf.download(symbol, period=f"{days}d", interval=interval, progress=False)
        
        # Normaliza nomes das colunas
        df.columns = [col[0].lower() if isinstance(col, tuple) else col.lower() 
                      for col in df.columns]
        
        return df
