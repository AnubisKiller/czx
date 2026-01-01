"""
Backtester Rápido e Otimizado
Usa vetorização para máxima performance
"""
import pandas as pd
import numpy as np
from ta.trend import EMAIndicator, MACD, ADXIndicator
from ta.momentum import RSIIndicator, StochasticOscillator
from ta.volatility import BollingerBands, AverageTrueRange
from dataclasses import dataclass
from typing import List, Dict
import yfinance as yf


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
    trades: List[Dict] = None


class FastBacktester:
    """Backtester otimizado para velocidade"""
    
    def __init__(self, initial_balance: float = 1000.0, fee: float = 0.001):
        self.initial_balance = initial_balance
        self.fee = fee
    
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Pré-calcula todos os indicadores de uma vez"""
        df = df.copy()
        
        # EMAs
        df['ema_9'] = EMAIndicator(close=df['close'], window=9).ema_indicator()
        df['ema_21'] = EMAIndicator(close=df['close'], window=21).ema_indicator()
        
        # RSI
        df['rsi'] = RSIIndicator(close=df['close'], window=14).rsi()
        
        # MACD
        macd = MACD(close=df['close'])
        df['macd'] = macd.macd()
        df['macd_signal'] = macd.macd_signal()
        df['macd_hist'] = macd.macd_diff()
        
        # Bollinger Bands
        bb = BollingerBands(close=df['close'], window=20, window_dev=2)
        df['bb_high'] = bb.bollinger_hband()
        df['bb_low'] = bb.bollinger_lband()
        df['bb_mid'] = bb.bollinger_mavg()
        
        # ATR
        atr = AverageTrueRange(high=df['high'], low=df['low'], close=df['close'], window=14)
        df['atr'] = atr.average_true_range()
        df['atr_pct'] = df['atr'] / df['close']
        
        # ADX
        adx = ADXIndicator(high=df['high'], low=df['low'], close=df['close'], window=14)
        df['adx'] = adx.adx()
        df['di_plus'] = adx.adx_pos()
        df['di_minus'] = adx.adx_neg()
        
        # Volume
        df['vol_avg'] = df['volume'].rolling(window=20).mean()
        df['vol_ratio'] = df['volume'] / df['vol_avg']
        
        # Sinais
        df['ema_cross_up'] = (df['ema_9'] > df['ema_21']) & (df['ema_9'].shift(1) <= df['ema_21'].shift(1))
        df['ema_cross_down'] = (df['ema_9'] < df['ema_21']) & (df['ema_9'].shift(1) >= df['ema_21'].shift(1))
        df['macd_cross_up'] = (df['macd_hist'] > 0) & (df['macd_hist'].shift(1) <= 0)
        df['macd_cross_down'] = (df['macd_hist'] < 0) & (df['macd_hist'].shift(1) >= 0)
        
        return df
    
    def calculate_score(self, row: pd.Series) -> float:
        """Calcula score para uma linha"""
        score = 0
        
        # Tendência (30%)
        if row['ema_9'] > row['ema_21']:
            score += 20
        else:
            score -= 20
        
        if row['ema_cross_up']:
            score += 30
        elif row['ema_cross_down']:
            score -= 30
        
        # ADX
        if row['adx'] > 25:
            if row['di_plus'] > row['di_minus']:
                score += 15
            else:
                score -= 15
        
        # Momentum (25%)
        rsi = row['rsi']
        if rsi < 30:
            score += 30
        elif rsi < 40:
            score += 15
        elif rsi > 70:
            score -= 30
        elif rsi > 60:
            score -= 15
        
        if row['macd_cross_up']:
            score += 25
        elif row['macd_cross_down']:
            score -= 25
        
        # Volatilidade (15%)
        bb_pos = (row['close'] - row['bb_low']) / (row['bb_high'] - row['bb_low']) if row['bb_high'] != row['bb_low'] else 0.5
        if bb_pos < 0.2:
            score += 20
        elif bb_pos > 0.8:
            score -= 20
        
        # Volume (15%)
        if row['vol_ratio'] > 1.5:
            score += 15
        elif row['vol_ratio'] < 0.5:
            score -= 10
        
        return max(-100, min(100, score))
    
    def run(self, df: pd.DataFrame, 
            buy_threshold: float = 30,
            sell_threshold: float = -30,
            stop_loss_pct: float = 0.02,
            take_profit_pct: float = 0.04,
            use_trailing: bool = True,
            trailing_activation: float = 0.015,
            trailing_distance: float = 0.008) -> BacktestResult:
        """
        Executa backtest
        
        Args:
            df: DataFrame com dados OHLCV
            buy_threshold: Score mínimo para compra
            sell_threshold: Score máximo para venda
            stop_loss_pct: Stop loss percentual
            take_profit_pct: Take profit percentual
            use_trailing: Usar trailing stop
            trailing_activation: Ativação do trailing (% de lucro)
            trailing_distance: Distância do trailing
        """
        # Calcula indicadores
        df = self.calculate_indicators(df)
        
        # Remove NaN
        df = df.dropna()
        
        if len(df) < 50:
            return BacktestResult(
                initial_balance=self.initial_balance,
                final_balance=self.initial_balance,
                total_return=0, total_trades=0, winning_trades=0,
                losing_trades=0, win_rate=0, avg_profit=0, avg_loss=0,
                max_drawdown=0, profit_factor=0, trades=[]
            )
        
        # Estado
        balance = self.initial_balance
        position = 0.0
        in_position = False
        entry_price = 0.0
        highest_price = 0.0
        trailing_stop = 0.0
        
        trades = []
        equity_curve = [balance]
        peak_balance = balance
        max_drawdown = 0.0
        
        # Loop principal
        for i in range(len(df)):
            row = df.iloc[i]
            current_price = row['close']
            
            # Calcula score
            score = self.calculate_score(row)
            
            if not in_position:
                # Verifica entrada
                if score >= buy_threshold:
                    # Calcula stop/take baseado em ATR
                    atr_pct = row['atr_pct']
                    dynamic_stop = max(0.01, min(0.05, atr_pct * 1.5))
                    dynamic_take = max(0.02, min(0.10, atr_pct * 3))
                    
                    entry_price = current_price
                    highest_price = current_price
                    
                    # Aplica taxa
                    balance *= (1 - self.fee)
                    position = balance / entry_price
                    balance = 0
                    in_position = True
                    
                    trades.append({
                        'type': 'BUY',
                        'price': entry_price,
                        'time': df.index[i],
                        'score': score,
                        'stop': entry_price * (1 - dynamic_stop),
                        'take': entry_price * (1 + dynamic_take)
                    })
            else:
                # Atualiza máxima
                if current_price > highest_price:
                    highest_price = current_price
                
                profit_pct = (current_price / entry_price) - 1
                
                # Calcula trailing stop
                if use_trailing and profit_pct >= trailing_activation:
                    trailing_stop = highest_price * (1 - trailing_distance)
                
                # Verifica saída
                last_trade = trades[-1]
                stop_price = last_trade['stop']
                take_price = last_trade['take']
                
                exit_reason = None
                
                if current_price <= stop_price:
                    exit_reason = 'STOP_LOSS'
                elif current_price >= take_price:
                    exit_reason = 'TAKE_PROFIT'
                elif use_trailing and trailing_stop > 0 and current_price <= trailing_stop:
                    exit_reason = 'TRAILING_STOP'
                elif score <= sell_threshold:
                    exit_reason = 'SIGNAL'
                
                if exit_reason:
                    # Executa venda
                    balance = position * current_price
                    balance *= (1 - self.fee)
                    
                    profit = (profit_pct - (self.fee * 2)) * 100
                    
                    trades.append({
                        'type': 'SELL',
                        'price': current_price,
                        'time': df.index[i],
                        'profit': profit,
                        'reason': exit_reason
                    })
                    
                    position = 0
                    in_position = False
                    trailing_stop = 0
            
            # Atualiza equity
            current_equity = balance if not in_position else position * current_price
            equity_curve.append(current_equity)
            
            # Atualiza drawdown
            if current_equity > peak_balance:
                peak_balance = current_equity
            dd = (peak_balance - current_equity) / peak_balance
            max_drawdown = max(max_drawdown, dd)
        
        # Fecha posição aberta
        if in_position:
            final_price = df['close'].iloc[-1]
            balance = position * final_price * (1 - self.fee)
            profit = ((final_price / entry_price) - 1 - (self.fee * 2)) * 100
            trades.append({
                'type': 'SELL',
                'price': final_price,
                'time': df.index[-1],
                'profit': profit,
                'reason': 'END'
            })
        
        # Calcula métricas
        return self._calculate_metrics(trades, equity_curve, max_drawdown)
    
    def _calculate_metrics(self, trades: List[Dict], equity_curve: List[float],
                          max_drawdown: float) -> BacktestResult:
        """Calcula métricas do backtest"""
        sell_trades = [t for t in trades if t['type'] == 'SELL']
        
        if not sell_trades:
            return BacktestResult(
                initial_balance=self.initial_balance,
                final_balance=equity_curve[-1] if equity_curve else self.initial_balance,
                total_return=0, total_trades=0, winning_trades=0,
                losing_trades=0, win_rate=0, avg_profit=0, avg_loss=0,
                max_drawdown=0, profit_factor=0, trades=trades
            )
        
        final_balance = equity_curve[-1]
        total_return = ((final_balance / self.initial_balance) - 1) * 100
        
        winning = [t for t in sell_trades if t['profit'] > 0]
        losing = [t for t in sell_trades if t['profit'] <= 0]
        
        win_rate = len(winning) / len(sell_trades) * 100
        avg_profit = np.mean([t['profit'] for t in winning]) if winning else 0
        avg_loss = np.mean([t['profit'] for t in losing]) if losing else 0
        
        gross_profit = sum(t['profit'] for t in winning) if winning else 0
        gross_loss = abs(sum(t['profit'] for t in losing)) if losing else 1
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        
        return BacktestResult(
            initial_balance=self.initial_balance,
            final_balance=final_balance,
            total_return=total_return,
            total_trades=len(sell_trades),
            winning_trades=len(winning),
            losing_trades=len(losing),
            win_rate=win_rate,
            avg_profit=avg_profit,
            avg_loss=avg_loss,
            max_drawdown=max_drawdown * 100,
            profit_factor=profit_factor,
            trades=trades
        )
    
    def optimize(self, df: pd.DataFrame) -> Dict:
        """Otimiza parâmetros rapidamente"""
        best_score = -float('inf')
        best_params = {}
        results = []
        
        # Pré-calcula indicadores uma vez
        df = self.calculate_indicators(df)
        
        for buy_th in [20, 25, 30, 35, 40]:
            for sell_th in [-40, -35, -30, -25, -20]:
                for sl in [0.015, 0.02, 0.025]:
                    for tp in [0.03, 0.04, 0.05]:
                        result = self.run(
                            df, 
                            buy_threshold=buy_th,
                            sell_threshold=sell_th,
                            stop_loss_pct=sl,
                            take_profit_pct=tp
                        )
                        
                        # Score: retorno ajustado ao risco
                        if result.total_trades > 0:
                            score = result.total_return * (result.win_rate / 100) / max(result.max_drawdown, 1)
                        else:
                            score = -100
                        
                        results.append({
                            'buy': buy_th, 'sell': sell_th,
                            'sl': sl, 'tp': tp,
                            'return': result.total_return,
                            'trades': result.total_trades,
                            'win_rate': result.win_rate,
                            'drawdown': result.max_drawdown,
                            'score': score
                        })
                        
                        if score > best_score:
                            best_score = score
                            best_params = {
                                'buy_threshold': buy_th,
                                'sell_threshold': sell_th,
                                'stop_loss': sl,
                                'take_profit': tp,
                                'result': result
                            }
        
        return {'best': best_params, 'all': results}


def load_data(symbol: str = "BTC-USD", days: int = 7, interval: str = "15m") -> pd.DataFrame:
    """Carrega dados do Yahoo Finance"""
    df = yf.download(symbol, period=f"{days}d", interval=interval, progress=False)
    df.columns = [col[0].lower() if isinstance(col, tuple) else col.lower() for col in df.columns]
    return df


def run_quick_test():
    """Teste rápido do backtester"""
    print("=" * 60)
    print(" 🚀 BACKTEST RÁPIDO V5 ".center(60))
    print("=" * 60)
    
    print("\n⏳ Carregando dados...")
    df = load_data("BTC-USD", days=14, interval="15m")
    print(f"✅ {len(df)} candles carregados")
    
    backtester = FastBacktester(initial_balance=1000, fee=0.001)
    
    # Teste com diferentes configurações
    configs = [
        {'name': 'Conservador', 'buy': 40, 'sell': -40, 'sl': 0.02, 'tp': 0.04},
        {'name': 'Moderado', 'buy': 30, 'sell': -30, 'sl': 0.02, 'tp': 0.04},
        {'name': 'Agressivo', 'buy': 20, 'sell': -20, 'sl': 0.015, 'tp': 0.03},
    ]
    
    print("\n" + "-" * 60)
    print(" COMPARAÇÃO DE ESTRATÉGIAS ".center(60))
    print("-" * 60)
    
    for cfg in configs:
        result = backtester.run(
            df,
            buy_threshold=cfg['buy'],
            sell_threshold=cfg['sell'],
            stop_loss_pct=cfg['sl'],
            take_profit_pct=cfg['tp']
        )
        
        print(f"\n📊 {cfg['name']} (Buy={cfg['buy']}, Sell={cfg['sell']})")
        print(f"   Retorno: {result.total_return:+.2f}%")
        print(f"   Trades: {result.total_trades}")
        print(f"   Win Rate: {result.win_rate:.1f}%")
        print(f"   Max DD: {result.max_drawdown:.2f}%")
        print(f"   Profit Factor: {result.profit_factor:.2f}")
    
    # Otimização
    print("\n" + "-" * 60)
    print(" 🎯 OTIMIZAÇÃO ".center(60))
    print("-" * 60)
    print("\n⏳ Otimizando parâmetros...")
    
    opt_result = backtester.optimize(df)
    best = opt_result['best']
    
    print(f"\n🏆 MELHOR CONFIGURAÇÃO:")
    print(f"   Buy Threshold: {best['buy_threshold']}")
    print(f"   Sell Threshold: {best['sell_threshold']}")
    print(f"   Stop Loss: {best['stop_loss']*100:.1f}%")
    print(f"   Take Profit: {best['take_profit']*100:.1f}%")
    print(f"   Retorno: {best['result'].total_return:+.2f}%")
    print(f"   Trades: {best['result'].total_trades}")
    print(f"   Win Rate: {best['result'].win_rate:.1f}%")
    
    # Top 5
    sorted_results = sorted(opt_result['all'], key=lambda x: x['score'], reverse=True)[:5]
    print("\n📋 TOP 5 CONFIGURAÇÕES:")
    for i, r in enumerate(sorted_results, 1):
        print(f"   {i}. B={r['buy']:+d} S={r['sell']:+d} SL={r['sl']*100:.1f}% TP={r['tp']*100:.1f}% | "
              f"Ret={r['return']:+.2f}% WR={r['win_rate']:.0f}%")
    
    print("\n" + "=" * 60)
    
    return best


if __name__ == "__main__":
    run_quick_test()
