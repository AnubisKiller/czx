#!/usr/bin/env python3
"""
ESTRATÉGIA DE SCALPING - ALVOS PEQUENOS, ALTA FREQUÊNCIA
Foca em movimentos rápidos com gestão de risco apertada
"""
import pandas as pd
import numpy as np
from ta.trend import EMAIndicator
from ta.momentum import RSIIndicator, StochasticOscillator
from ta.volatility import BollingerBands, AverageTrueRange
from dataclasses import dataclass
from typing import List, Tuple
import yfinance as yf
import json
import os
from datetime import datetime


@dataclass
class Trade:
    entry_price: float
    exit_price: float
    profit_pct: float
    exit_reason: str
    bars_held: int


@dataclass
class Result:
    total_return: float
    total_trades: int
    win_rate: float
    profit_factor: float
    max_drawdown: float
    avg_trade: float
    avg_winner: float
    avg_loser: float
    trades: List[Trade]


class ScalpingStrategy:
    """Estratégia de scalping com alvos pequenos"""
    
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        
        # EMAs rápidas
        df['ema_3'] = EMAIndicator(close=df['close'], window=3).ema_indicator()
        df['ema_8'] = EMAIndicator(close=df['close'], window=8).ema_indicator()
        df['ema_21'] = EMAIndicator(close=df['close'], window=21).ema_indicator()
        
        # RSI rápido
        df['rsi'] = RSIIndicator(close=df['close'], window=7).rsi()
        
        # Stochastic rápido
        stoch = StochasticOscillator(high=df['high'], low=df['low'], close=df['close'], 
                                      window=5, smooth_window=3)
        df['stoch_k'] = stoch.stoch()
        df['stoch_d'] = stoch.stoch_signal()
        
        # Bollinger Bands
        bb = BollingerBands(close=df['close'], window=20, window_dev=2)
        df['bb_high'] = bb.bollinger_hband()
        df['bb_low'] = bb.bollinger_lband()
        df['bb_mid'] = bb.bollinger_mavg()
        df['bb_pct'] = (df['close'] - df['bb_low']) / (df['bb_high'] - df['bb_low'])
        
        # ATR
        atr = AverageTrueRange(high=df['high'], low=df['low'], close=df['close'], window=10)
        df['atr'] = atr.average_true_range()
        df['atr_pct'] = df['atr'] / df['close']
        
        # Momentum curto
        df['momentum'] = df['close'].pct_change(3) * 100
        
        # Candle patterns
        df['body'] = abs(df['close'] - df['open'])
        df['upper_wick'] = df['high'] - df[['close', 'open']].max(axis=1)
        df['lower_wick'] = df[['close', 'open']].min(axis=1) - df['low']
        df['range'] = df['high'] - df['low']
        
        # Bullish/Bearish candle
        df['bullish'] = df['close'] > df['open']
        df['bearish'] = df['close'] < df['open']
        
        # Reversão potencial
        df['hammer'] = (df['lower_wick'] > df['body'] * 2) & (df['upper_wick'] < df['body'] * 0.5)
        df['shooting_star'] = (df['upper_wick'] > df['body'] * 2) & (df['lower_wick'] < df['body'] * 0.5)
        
        # Cruzamentos
        df['ema_cross_up'] = (df['ema_3'] > df['ema_8']) & (df['ema_3'].shift(1) <= df['ema_8'].shift(1))
        df['ema_cross_down'] = (df['ema_3'] < df['ema_8']) & (df['ema_3'].shift(1) >= df['ema_8'].shift(1))
        
        df['stoch_cross_up'] = (df['stoch_k'] > df['stoch_d']) & (df['stoch_k'].shift(1) <= df['stoch_d'].shift(1))
        df['stoch_cross_down'] = (df['stoch_k'] < df['stoch_d']) & (df['stoch_k'].shift(1) >= df['stoch_d'].shift(1))
        
        # Oversold/Overbought extremos
        df['extreme_oversold'] = (df['rsi'] < 20) & (df['stoch_k'] < 20) & (df['bb_pct'] < 0.1)
        df['extreme_overbought'] = (df['rsi'] > 80) & (df['stoch_k'] > 80) & (df['bb_pct'] > 0.9)
        
        return df
    
    def get_signal(self, row: pd.Series, params: dict) -> Tuple[str, float]:
        """Gera sinal de scalping"""
        score = 0
        
        # === CONDIÇÕES DE ENTRADA RÁPIDA ===
        
        # Oversold extremo = compra forte
        if row['extreme_oversold']:
            score += 50
        
        # Overbought extremo = venda forte
        if row['extreme_overbought']:
            score -= 50
        
        # RSI
        rsi = row['rsi']
        if rsi < params.get('rsi_buy', 25):
            score += 30
        elif rsi < 35:
            score += 15
        elif rsi > params.get('rsi_sell', 75):
            score -= 30
        elif rsi > 65:
            score -= 15
        
        # Stochastic
        if row['stoch_k'] < 15:
            score += 25
        elif row['stoch_k'] < 25:
            score += 10
        elif row['stoch_k'] > 85:
            score -= 25
        elif row['stoch_k'] > 75:
            score -= 10
        
        # Cruzamentos
        if row['stoch_cross_up'] and row['stoch_k'] < 30:
            score += 20
        if row['stoch_cross_down'] and row['stoch_k'] > 70:
            score -= 20
        
        if row['ema_cross_up']:
            score += 15
        if row['ema_cross_down']:
            score -= 15
        
        # Bollinger
        bb_pct = row['bb_pct']
        if bb_pct < 0.05:
            score += 25
        elif bb_pct < 0.15:
            score += 10
        elif bb_pct > 0.95:
            score -= 25
        elif bb_pct > 0.85:
            score -= 10
        
        # Candle patterns
        if row['hammer'] and row['bb_pct'] < 0.3:
            score += 20
        if row['shooting_star'] and row['bb_pct'] > 0.7:
            score -= 20
        
        # Momentum reversal
        momentum = row['momentum']
        if momentum < -1 and row['rsi'] < 35:  # Queda forte + oversold
            score += 15
        if momentum > 1 and row['rsi'] > 65:  # Alta forte + overbought
            score -= 15
        
        # Limita
        score = max(-100, min(100, score))
        
        # Thresholds
        buy_th = params.get('buy_threshold', 40)
        sell_th = params.get('sell_threshold', -40)
        
        if score >= buy_th:
            return 'BUY', score
        elif score <= sell_th:
            return 'SELL', score
        
        return 'HOLD', score


class ScalpingBacktester:
    """Backtester para scalping"""
    
    def __init__(self, initial_balance: float = 1000.0, fee: float = 0.001):
        self.initial_balance = initial_balance
        self.fee = fee
        self.strategy = ScalpingStrategy()
    
    def run(self, df: pd.DataFrame, params: dict) -> Result:
        """Executa backtest de scalping"""
        df = self.strategy.calculate_indicators(df)
        df = df.dropna()
        
        if len(df) < 50:
            return Result(0, 0, 0, 0, 0, 0, 0, 0, [])
        
        balance = self.initial_balance
        position = 0.0
        in_position = False
        entry_price = 0.0
        entry_idx = 0
        highest_price = 0.0
        
        trades = []
        equity = [balance]
        peak = balance
        max_dd = 0.0
        
        # Parâmetros de scalping
        take_profit_pct = params.get('take_profit', 0.005)  # 0.5%
        stop_loss_pct = params.get('stop_loss', 0.003)  # 0.3%
        max_holding = params.get('max_holding', 10)  # Máximo 10 candles
        use_trailing = params.get('use_trailing', True)
        trail_activation = params.get('trail_activation', 0.003)  # 0.3%
        trail_distance = params.get('trail_distance', 0.002)  # 0.2%
        
        for i in range(len(df)):
            row = df.iloc[i]
            price = row['close']
            
            signal, score = self.strategy.get_signal(row, params)
            
            if not in_position:
                if signal == 'BUY':
                    entry_price = price
                    entry_idx = i
                    highest_price = price
                    
                    balance *= (1 - self.fee)
                    position = balance / price
                    balance = 0
                    in_position = True
            else:
                if price > highest_price:
                    highest_price = price
                
                profit_pct = (price / entry_price) - 1
                holding = i - entry_idx
                
                # Trailing stop
                trailing_stop = 0
                if use_trailing and profit_pct >= trail_activation:
                    trailing_stop = highest_price * (1 - trail_distance)
                
                exit_reason = None
                
                # Stop loss
                if profit_pct <= -stop_loss_pct:
                    exit_reason = 'SL'
                # Take profit
                elif profit_pct >= take_profit_pct:
                    exit_reason = 'TP'
                # Trailing
                elif trailing_stop > 0 and price <= trailing_stop:
                    exit_reason = 'TRAIL'
                # Tempo máximo
                elif holding >= max_holding:
                    exit_reason = 'TIME'
                # Sinal de venda
                elif signal == 'SELL' and profit_pct > 0:
                    exit_reason = 'SIGNAL'
                
                if exit_reason:
                    balance = position * price * (1 - self.fee)
                    final_profit = ((price / entry_price) - 1 - (self.fee * 2)) * 100
                    
                    trades.append(Trade(
                        entry_price=entry_price,
                        exit_price=price,
                        profit_pct=final_profit,
                        exit_reason=exit_reason,
                        bars_held=holding
                    ))
                    
                    position = 0
                    in_position = False
            
            current_equity = balance if not in_position else position * price
            equity.append(current_equity)
            
            if current_equity > peak:
                peak = current_equity
            dd = (peak - current_equity) / peak if peak > 0 else 0
            max_dd = max(max_dd, dd)
        
        # Fecha posição
        if in_position:
            final_price = df['close'].iloc[-1]
            balance = position * final_price * (1 - self.fee)
            final_profit = ((final_price / entry_price) - 1 - (self.fee * 2)) * 100
            trades.append(Trade(
                entry_price=entry_price,
                exit_price=final_price,
                profit_pct=final_profit,
                exit_reason='END',
                bars_held=len(df) - entry_idx
            ))
        
        return self._calc_metrics(trades, equity, max_dd)
    
    def _calc_metrics(self, trades: List[Trade], equity: List[float], max_dd: float) -> Result:
        if not trades:
            return Result(0, 0, 0, 0, 0, 0, 0, 0, [])
        
        final = equity[-1]
        total_return = ((final / self.initial_balance) - 1) * 100
        
        wins = [t for t in trades if t.profit_pct > 0]
        losses = [t for t in trades if t.profit_pct <= 0]
        
        win_rate = len(wins) / len(trades) * 100
        avg_trade = np.mean([t.profit_pct for t in trades])
        avg_winner = np.mean([t.profit_pct for t in wins]) if wins else 0
        avg_loser = np.mean([t.profit_pct for t in losses]) if losses else 0
        
        gross_profit = sum(t.profit_pct for t in wins) if wins else 0
        gross_loss = abs(sum(t.profit_pct for t in losses)) if losses else 1
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        
        return Result(
            total_return=total_return,
            total_trades=len(trades),
            win_rate=win_rate,
            profit_factor=profit_factor,
            max_drawdown=max_dd * 100,
            avg_trade=avg_trade,
            avg_winner=avg_winner,
            avg_loser=avg_loser,
            trades=trades
        )
    
    def optimize(self, df: pd.DataFrame, iterations: int = 2000) -> dict:
        """Otimiza parâmetros de scalping"""
        print("=" * 70)
        print(" 🔄 OTIMIZAÇÃO SCALPING ".center(70))
        print("=" * 70)
        
        param_grid = {
            'buy_threshold': [30, 35, 40, 45, 50],
            'sell_threshold': [-50, -45, -40, -35, -30],
            'rsi_buy': [20, 25, 30],
            'rsi_sell': [70, 75, 80],
            'take_profit': [0.003, 0.004, 0.005, 0.006, 0.008, 0.01],
            'stop_loss': [0.002, 0.003, 0.004, 0.005],
            'max_holding': [5, 8, 10, 15, 20],
            'trail_activation': [0.002, 0.003, 0.004],
            'trail_distance': [0.001, 0.0015, 0.002],
        }
        
        best_score = -float('inf')
        best_params = {}
        
        print(f"\n📊 Testando {iterations} combinações...")
        
        for i in range(iterations):
            params = {
                'buy_threshold': np.random.choice(param_grid['buy_threshold']),
                'sell_threshold': np.random.choice(param_grid['sell_threshold']),
                'rsi_buy': np.random.choice(param_grid['rsi_buy']),
                'rsi_sell': np.random.choice(param_grid['rsi_sell']),
                'take_profit': np.random.choice(param_grid['take_profit']),
                'stop_loss': np.random.choice(param_grid['stop_loss']),
                'max_holding': np.random.choice(param_grid['max_holding']),
                'trail_activation': np.random.choice(param_grid['trail_activation']),
                'trail_distance': np.random.choice(param_grid['trail_distance']),
                'use_trailing': True,
            }
            
            result = self.run(df, params)
            
            if result.total_trades >= 10:
                # Score: prioriza win rate alto e profit factor
                score = result.total_return * (result.win_rate / 100) ** 2
                score *= result.profit_factor
                score /= max(result.max_drawdown, 1)
            else:
                score = -100
            
            if score > best_score:
                best_score = score
                best_params = params.copy()
                print(f"  ✨ [{i+1}] Ret={result.total_return:+.2f}% WR={result.win_rate:.0f}% "
                      f"Trades={result.total_trades} PF={result.profit_factor:.2f}")
            
            if (i + 1) % 500 == 0:
                print(f"  ... {i+1}/{iterations}")
        
        best_result = self.run(df, best_params)
        
        return {
            'params': best_params,
            'result': best_result,
            'score': best_score
        }


def load_data(symbol: str = "BTC-USD", days: int = 30, interval: str = "15m") -> pd.DataFrame:
    df = yf.download(symbol, period=f"{days}d", interval=interval, progress=False)
    df.columns = [col[0].lower() if isinstance(col, tuple) else col.lower() for col in df.columns]
    return df


def run_scalping_optimization():
    """Executa otimização de scalping"""
    print("\n" + "=" * 70)
    print(" 🚀 ESTRATÉGIA DE SCALPING ".center(70))
    print("=" * 70)
    print(f" {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    periods = [7, 14, 30]
    all_results = []
    
    for days in periods:
        print(f"\n{'─' * 70}")
        print(f" PERÍODO: {days} DIAS ".center(70))
        print(f"{'─' * 70}")
        
        df = load_data("BTC-USD", days=days, interval="15m")
        print(f"Candles: {len(df)}")
        
        backtester = ScalpingBacktester(initial_balance=1000, fee=0.001)
        result = backtester.optimize(df, iterations=2000)
        
        all_results.append({
            'days': days,
            'params': result['params'],
            'result': result['result'],
            'score': result['score']
        })
    
    # Resultados
    print("\n" + "=" * 70)
    print(" 📊 RESULTADOS ".center(70))
    print("=" * 70)
    
    for r in all_results:
        res = r['result']
        print(f"\n{r['days']} dias:")
        print(f"  Retorno: {res.total_return:+.2f}%")
        print(f"  Trades: {res.total_trades}")
        print(f"  Win Rate: {res.win_rate:.1f}%")
        print(f"  Profit Factor: {res.profit_factor:.2f}")
        print(f"  Max DD: {res.max_drawdown:.2f}%")
        print(f"  Avg Winner: {res.avg_winner:+.2f}%")
        print(f"  Avg Loser: {res.avg_loser:+.2f}%")
    
    # Melhor
    best = max(all_results, key=lambda x: x['score'])
    
    print("\n" + "=" * 70)
    print(" 🏆 MELHOR CONFIGURAÇÃO ".center(70))
    print("=" * 70)
    
    res = best['result']
    print(f"\nPeríodo: {best['days']} dias")
    print(f"Retorno: {res.total_return:+.2f}%")
    print(f"Trades: {res.total_trades}")
    print(f"Win Rate: {res.win_rate:.1f}%")
    print(f"Profit Factor: {res.profit_factor:.2f}")
    print(f"Max Drawdown: {res.max_drawdown:.2f}%")
    print(f"Média/Trade: {res.avg_trade:+.2f}%")
    
    print(f"\nParâmetros:")
    for k, v in best['params'].items():
        if isinstance(v, float):
            print(f"  {k}: {v:.4f}")
        else:
            print(f"  {k}: {v}")
    
    # Análise por tipo de saída
    if res.trades:
        print(f"\n📋 Análise por Saída:")
        by_exit = {}
        for t in res.trades:
            if t.exit_reason not in by_exit:
                by_exit[t.exit_reason] = {'count': 0, 'profit': 0, 'wins': 0}
            by_exit[t.exit_reason]['count'] += 1
            by_exit[t.exit_reason]['profit'] += t.profit_pct
            if t.profit_pct > 0:
                by_exit[t.exit_reason]['wins'] += 1
        
        for reason, data in by_exit.items():
            avg = data['profit'] / data['count']
            wr = data['wins'] / data['count'] * 100
            print(f"  {reason}: {data['count']} trades | Avg: {avg:+.2f}% | WR: {wr:.0f}%")
    
    # Salva
    params_file = os.path.join(os.path.dirname(__file__), '..', 'optimized_params.json')
    params_to_save = {k: float(v) if isinstance(v, (np.floating, float)) else 
                      int(v) if isinstance(v, (np.integer, int)) else v 
                      for k, v in best['params'].items()}
    with open(params_file, 'w') as f:
        json.dump(params_to_save, f, indent=2)
    print(f"\n✅ Parâmetros salvos")
    
    return best


if __name__ == "__main__":
    run_scalping_optimization()
