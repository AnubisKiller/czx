"""
Estratégia de Mean Reversion (Reversão à Média)
Otimizada para mercados laterais e de consolidação
"""
import pandas as pd
import numpy as np
from ta.volatility import BollingerBands, AverageTrueRange
from ta.momentum import RSIIndicator
from ta.trend import EMAIndicator
from dataclasses import dataclass
from typing import List, Dict, Tuple
import yfinance as yf


@dataclass
class TradeResult:
    entry_time: str
    exit_time: str
    entry_price: float
    exit_price: float
    profit_pct: float
    exit_reason: str
    side: str  # 'LONG' ou 'SHORT'


class MeanReversionStrategy:
    """
    Estratégia de reversão à média usando Bollinger Bands e RSI
    
    Lógica:
    - Compra quando preço toca banda inferior + RSI sobrevendido
    - Vende quando preço toca banda superior + RSI sobrecomprado
    - Alvo: retorno à média (banda central)
    """
    
    def __init__(self):
        self.bb_period = 20
        self.bb_std = 2.0
        self.rsi_period = 14
        self.rsi_oversold = 30
        self.rsi_overbought = 70
        self.atr_period = 14
        
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calcula indicadores"""
        df = df.copy()
        
        # Bollinger Bands
        bb = BollingerBands(close=df['close'], window=self.bb_period, window_dev=self.bb_std)
        df['bb_high'] = bb.bollinger_hband()
        df['bb_low'] = bb.bollinger_lband()
        df['bb_mid'] = bb.bollinger_mavg()
        df['bb_width'] = (df['bb_high'] - df['bb_low']) / df['bb_mid']
        
        # Posição relativa nas bandas (0 = banda inferior, 1 = banda superior)
        df['bb_position'] = (df['close'] - df['bb_low']) / (df['bb_high'] - df['bb_low'])
        
        # RSI
        df['rsi'] = RSIIndicator(close=df['close'], window=self.rsi_period).rsi()
        
        # ATR
        atr = AverageTrueRange(high=df['high'], low=df['low'], close=df['close'], window=self.atr_period)
        df['atr'] = atr.average_true_range()
        df['atr_pct'] = df['atr'] / df['close']
        
        # EMA para filtro de tendência
        df['ema_50'] = EMAIndicator(close=df['close'], window=50).ema_indicator()
        
        # Detecta squeeze (baixa volatilidade)
        df['bb_width_avg'] = df['bb_width'].rolling(window=50).mean()
        df['squeeze'] = df['bb_width'] < df['bb_width_avg'] * 0.8
        
        # Sinais de reversão
        df['oversold'] = (df['bb_position'] < 0.1) & (df['rsi'] < self.rsi_oversold)
        df['overbought'] = (df['bb_position'] > 0.9) & (df['rsi'] > self.rsi_overbought)
        
        return df
    
    def get_signal(self, row: pd.Series) -> Tuple[str, float]:
        """
        Gera sinal de trading
        
        Returns:
            (signal, confidence)
        """
        bb_pos = row['bb_position']
        rsi = row['rsi']
        squeeze = row['squeeze']
        
        # Não opera durante squeeze (baixa volatilidade)
        if squeeze:
            return 'HOLD', 0
        
        # Sinal de compra: preço na banda inferior + RSI sobrevendido
        if bb_pos < 0.15 and rsi < 35:
            confidence = (35 - rsi) / 35 * (0.15 - bb_pos) / 0.15
            return 'BUY', min(1.0, confidence * 2)
        
        # Sinal de venda: preço na banda superior + RSI sobrecomprado
        if bb_pos > 0.85 and rsi > 65:
            confidence = (rsi - 65) / 35 * (bb_pos - 0.85) / 0.15
            return 'SELL', min(1.0, confidence * 2)
        
        return 'HOLD', 0


class MeanReversionBacktester:
    """Backtester para estratégia de Mean Reversion"""
    
    def __init__(self, initial_balance: float = 1000.0, fee: float = 0.001):
        self.initial_balance = initial_balance
        self.fee = fee
        self.strategy = MeanReversionStrategy()
    
    def run(self, df: pd.DataFrame,
            target_bb_position: float = 0.5,  # Alvo: banda central
            stop_loss_pct: float = 0.02,
            max_holding_periods: int = 20) -> Dict:
        """
        Executa backtest
        
        Args:
            target_bb_position: Posição alvo nas bandas (0.5 = média)
            stop_loss_pct: Stop loss percentual
            max_holding_periods: Máximo de períodos para manter posição
        """
        df = self.strategy.calculate_indicators(df)
        df = df.dropna()
        
        if len(df) < 100:
            return self._empty_result()
        
        balance = self.initial_balance
        position = 0.0
        in_position = False
        entry_price = 0.0
        entry_time = None
        entry_idx = 0
        
        trades: List[TradeResult] = []
        equity_curve = [balance]
        peak_balance = balance
        max_drawdown = 0.0
        
        for i in range(len(df)):
            row = df.iloc[i]
            current_price = row['close']
            current_time = df.index[i]
            
            signal, confidence = self.strategy.get_signal(row)
            
            if not in_position:
                if signal == 'BUY' and confidence > 0.3:
                    entry_price = current_price
                    entry_time = current_time
                    entry_idx = i
                    
                    balance *= (1 - self.fee)
                    position = balance / entry_price
                    balance = 0
                    in_position = True
            else:
                profit_pct = (current_price / entry_price) - 1
                holding_time = i - entry_idx
                
                # Condições de saída
                exit_reason = None
                
                # Stop loss
                if profit_pct <= -stop_loss_pct:
                    exit_reason = 'STOP_LOSS'
                
                # Alvo atingido (preço voltou à média)
                elif row['bb_position'] >= target_bb_position and profit_pct > 0:
                    exit_reason = 'TARGET'
                
                # Tempo máximo
                elif holding_time >= max_holding_periods:
                    exit_reason = 'TIMEOUT'
                
                # RSI sobrecomprado (reversão completa)
                elif row['rsi'] > 65:
                    exit_reason = 'RSI_EXIT'
                
                if exit_reason:
                    balance = position * current_price
                    balance *= (1 - self.fee)
                    
                    final_profit = ((current_price / entry_price) - 1 - (self.fee * 2)) * 100
                    
                    trades.append(TradeResult(
                        entry_time=str(entry_time),
                        exit_time=str(current_time),
                        entry_price=entry_price,
                        exit_price=current_price,
                        profit_pct=final_profit,
                        exit_reason=exit_reason,
                        side='LONG'
                    ))
                    
                    position = 0
                    in_position = False
            
            # Atualiza equity
            current_equity = balance if not in_position else position * current_price
            equity_curve.append(current_equity)
            
            if current_equity > peak_balance:
                peak_balance = current_equity
            dd = (peak_balance - current_equity) / peak_balance
            max_drawdown = max(max_drawdown, dd)
        
        # Fecha posição aberta
        if in_position:
            final_price = df['close'].iloc[-1]
            balance = position * final_price * (1 - self.fee)
            final_profit = ((final_price / entry_price) - 1 - (self.fee * 2)) * 100
            
            trades.append(TradeResult(
                entry_time=str(entry_time),
                exit_time=str(df.index[-1]),
                entry_price=entry_price,
                exit_price=final_price,
                profit_pct=final_profit,
                exit_reason='END',
                side='LONG'
            ))
        
        return self._calculate_metrics(trades, equity_curve, max_drawdown)
    
    def _empty_result(self) -> Dict:
        return {
            'total_return': 0,
            'total_trades': 0,
            'win_rate': 0,
            'avg_profit': 0,
            'avg_loss': 0,
            'max_drawdown': 0,
            'profit_factor': 0,
            'final_balance': self.initial_balance,
            'trades': []
        }
    
    def _calculate_metrics(self, trades: List[TradeResult], 
                          equity_curve: List[float],
                          max_drawdown: float) -> Dict:
        """Calcula métricas"""
        if not trades:
            return self._empty_result()
        
        final_balance = equity_curve[-1]
        total_return = ((final_balance / self.initial_balance) - 1) * 100
        
        winning = [t for t in trades if t.profit_pct > 0]
        losing = [t for t in trades if t.profit_pct <= 0]
        
        win_rate = len(winning) / len(trades) * 100
        avg_profit = np.mean([t.profit_pct for t in winning]) if winning else 0
        avg_loss = np.mean([t.profit_pct for t in losing]) if losing else 0
        
        gross_profit = sum(t.profit_pct for t in winning) if winning else 0
        gross_loss = abs(sum(t.profit_pct for t in losing)) if losing else 1
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        
        return {
            'total_return': total_return,
            'total_trades': len(trades),
            'win_rate': win_rate,
            'avg_profit': avg_profit,
            'avg_loss': avg_loss,
            'max_drawdown': max_drawdown * 100,
            'profit_factor': profit_factor,
            'final_balance': final_balance,
            'trades': trades
        }
    
    def analyze_by_exit(self, result: Dict) -> Dict:
        """Analisa trades por tipo de saída"""
        trades = result.get('trades', [])
        if not trades:
            return {}
        
        by_reason = {}
        for t in trades:
            reason = t.exit_reason
            if reason not in by_reason:
                by_reason[reason] = {'count': 0, 'total': 0, 'wins': 0}
            by_reason[reason]['count'] += 1
            by_reason[reason]['total'] += t.profit_pct
            if t.profit_pct > 0:
                by_reason[reason]['wins'] += 1
        
        for reason in by_reason:
            data = by_reason[reason]
            data['avg'] = data['total'] / data['count']
            data['win_rate'] = data['wins'] / data['count'] * 100
        
        return by_reason


def load_data(symbol: str = "BTC-USD", days: int = 30, interval: str = "15m") -> pd.DataFrame:
    """Carrega dados"""
    df = yf.download(symbol, period=f"{days}d", interval=interval, progress=False)
    df.columns = [col[0].lower() if isinstance(col, tuple) else col.lower() for col in df.columns]
    return df


def run_mean_reversion_test():
    """Teste da estratégia de Mean Reversion"""
    print("=" * 70)
    print(" 📊 ESTRATÉGIA MEAN REVERSION ".center(70))
    print("=" * 70)
    
    periods = [7, 14, 30]
    
    for days in periods:
        print(f"\n{'─' * 70}")
        print(f" PERÍODO: {days} DIAS ".center(70))
        print(f"{'─' * 70}")
        
        df = load_data("BTC-USD", days=days, interval="15m")
        print(f"Candles: {len(df)}")
        
        backtester = MeanReversionBacktester(initial_balance=1000, fee=0.001)
        
        # Teste com diferentes alvos
        targets = [0.4, 0.5, 0.6]
        
        for target in targets:
            result = backtester.run(df, target_bb_position=target)
            
            print(f"\n📈 Alvo BB Position: {target}")
            print(f"   Retorno: {result['total_return']:+.2f}%")
            print(f"   Trades: {result['total_trades']}")
            print(f"   Win Rate: {result['win_rate']:.1f}%")
            print(f"   Max DD: {result['max_drawdown']:.2f}%")
            print(f"   Profit Factor: {result['profit_factor']:.2f}")
            
            # Análise por saída
            analysis = backtester.analyze_by_exit(result)
            if analysis:
                print(f"   Saídas:")
                for reason, data in analysis.items():
                    print(f"      {reason}: {data['count']} ({data['avg']:+.2f}% avg, {data['win_rate']:.0f}% WR)")
    
    print("\n" + "=" * 70)
    print(" 💡 MEAN REVERSION vs MOMENTUM ".center(70))
    print("=" * 70)
    print("""
    MEAN REVERSION funciona melhor quando:
    ✅ Mercado lateral/consolidação
    ✅ Volatilidade moderada
    ✅ Preço oscila entre suporte e resistência
    
    MOMENTUM funciona melhor quando:
    ✅ Mercado em tendência clara
    ✅ Breakouts de consolidação
    ✅ Volume crescente
    
    RECOMENDAÇÃO: Use ambas estratégias e alterne conforme o mercado!
    """)


if __name__ == "__main__":
    run_mean_reversion_test()
