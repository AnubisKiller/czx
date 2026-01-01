#!/usr/bin/env python3
"""
ESTRATÉGIA BIDIRECIONAL - LUCRA EM ALTA E BAIXA
Opera LONG em tendência de alta e SHORT em tendência de baixa
"""
import pandas as pd
import numpy as np
from ta.trend import EMAIndicator, MACD, ADXIndicator
from ta.momentum import RSIIndicator, StochasticOscillator
from ta.volatility import BollingerBands, AverageTrueRange
from dataclasses import dataclass
from typing import List, Dict, Tuple
import yfinance as yf
import json
import os
from datetime import datetime


@dataclass
class Trade:
    side: str  # 'LONG' ou 'SHORT'
    entry_price: float
    exit_price: float
    profit_pct: float
    exit_reason: str
    bars_held: int


@dataclass
class Result:
    total_return: float
    total_trades: int
    long_trades: int
    short_trades: int
    win_rate: float
    profit_factor: float
    max_drawdown: float
    avg_trade: float
    trades: List[Trade]


class BidirectionalStrategy:
    """Estratégia que opera em ambas direções"""
    
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        
        # EMAs
        df['ema_8'] = EMAIndicator(close=df['close'], window=8).ema_indicator()
        df['ema_21'] = EMAIndicator(close=df['close'], window=21).ema_indicator()
        df['ema_55'] = EMAIndicator(close=df['close'], window=55).ema_indicator()
        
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
        df['bb_pct'] = (df['close'] - df['bb_low']) / (df['bb_high'] - df['bb_low'])
        
        # ATR
        atr = AverageTrueRange(high=df['high'], low=df['low'], close=df['close'], window=14)
        df['atr'] = atr.average_true_range()
        df['atr_pct'] = df['atr'] / df['close']
        
        # ADX
        adx = ADXIndicator(high=df['high'], low=df['low'], close=df['close'], window=14)
        df['adx'] = adx.adx()
        df['di_plus'] = adx.adx_pos()
        df['di_minus'] = adx.adx_neg()
        
        # Stochastic
        stoch = StochasticOscillator(high=df['high'], low=df['low'], close=df['close'])
        df['stoch_k'] = stoch.stoch()
        
        # Volume
        df['vol_sma'] = df['volume'].rolling(20).mean()
        df['vol_ratio'] = df['volume'] / df['vol_sma']
        
        # Regime de mercado
        df['uptrend'] = (df['ema_8'] > df['ema_21']) & (df['ema_21'] > df['ema_55'])
        df['downtrend'] = (df['ema_8'] < df['ema_21']) & (df['ema_21'] < df['ema_55'])
        
        # Cruzamentos
        df['ema_cross_up'] = (df['ema_8'] > df['ema_21']) & (df['ema_8'].shift(1) <= df['ema_21'].shift(1))
        df['ema_cross_down'] = (df['ema_8'] < df['ema_21']) & (df['ema_8'].shift(1) >= df['ema_21'].shift(1))
        df['macd_cross_up'] = (df['macd_hist'] > 0) & (df['macd_hist'].shift(1) <= 0)
        df['macd_cross_down'] = (df['macd_hist'] < 0) & (df['macd_hist'].shift(1) >= 0)
        
        return df
    
    def get_signal(self, row: pd.Series, params: dict) -> Tuple[str, float]:
        """
        Retorna sinal: 'LONG', 'SHORT', 'CLOSE_LONG', 'CLOSE_SHORT', 'HOLD'
        """
        score = 0
        
        # Filtros
        if row['vol_ratio'] < params.get('min_volume', 0.5):
            return 'HOLD', 0
        
        adx = row['adx']
        min_adx = params.get('min_adx', 20)
        
        # === SINAIS DE TENDÊNCIA ===
        
        # EMA alignment
        if row['uptrend']:
            score += 30
        elif row['downtrend']:
            score -= 30
        
        # EMA cross
        if row['ema_cross_up']:
            score += 25
        elif row['ema_cross_down']:
            score -= 25
        
        # ADX + DI
        if adx > min_adx:
            if row['di_plus'] > row['di_minus']:
                score += 15
            else:
                score -= 15
        
        # === MOMENTUM ===
        
        rsi = row['rsi']
        rsi_low = params.get('rsi_oversold', 30)
        rsi_high = params.get('rsi_overbought', 70)
        
        if rsi < rsi_low:
            score += 20
        elif rsi < 40:
            score += 10
        elif rsi > rsi_high:
            score -= 20
        elif rsi > 60:
            score -= 10
        
        # MACD
        if row['macd_cross_up']:
            score += 20
        elif row['macd_cross_down']:
            score -= 20
        elif row['macd_hist'] > 0:
            score += 5
        else:
            score -= 5
        
        # Stochastic
        if row['stoch_k'] < 20:
            score += 15
        elif row['stoch_k'] > 80:
            score -= 15
        
        # === BOLLINGER ===
        
        bb_pct = row['bb_pct']
        if bb_pct < 0.1:
            score += 15
        elif bb_pct > 0.9:
            score -= 15
        
        # === VOLUME CONFIRMATION ===
        
        if row['vol_ratio'] > 1.5:
            score *= 1.2
        
        # Limita
        score = max(-100, min(100, score))
        
        # Determina sinal
        long_threshold = params.get('long_threshold', 35)
        short_threshold = params.get('short_threshold', -35)
        
        if score >= long_threshold:
            return 'LONG', score
        elif score <= short_threshold:
            return 'SHORT', score
        
        return 'HOLD', score


class BidirectionalBacktester:
    """Backtester para estratégia bidirecional"""
    
    def __init__(self, initial_balance: float = 1000.0, fee: float = 0.001):
        self.initial_balance = initial_balance
        self.fee = fee
        self.strategy = BidirectionalStrategy()
    
    def run(self, df: pd.DataFrame, params: dict) -> Result:
        """Executa backtest com LONG e SHORT"""
        df = self.strategy.calculate_indicators(df)
        df = df.dropna()
        
        if len(df) < 100:
            return Result(0, 0, 0, 0, 0, 0, 0, 0, [])
        
        balance = self.initial_balance
        position = 0.0
        position_side = None  # 'LONG' ou 'SHORT'
        entry_price = 0.0
        entry_idx = 0
        highest_price = 0.0
        lowest_price = float('inf')
        
        trades = []
        equity = [balance]
        peak = balance
        max_dd = 0.0
        
        # Parâmetros
        atr_sl = params.get('atr_sl_mult', 1.5)
        atr_tp = params.get('atr_tp_mult', 3.0)
        use_trailing = params.get('use_trailing', True)
        trail_act = params.get('trailing_activation', 0.015)
        trail_dist = params.get('trailing_distance', 0.008)
        max_hold = params.get('max_holding', 50)
        
        for i in range(len(df)):
            row = df.iloc[i]
            price = row['close']
            atr_pct = row['atr_pct']
            
            signal, score = self.strategy.get_signal(row, params)
            
            if position_side is None:
                # Sem posição - verifica entrada
                if signal == 'LONG':
                    sl_pct = max(0.005, min(0.05, atr_pct * atr_sl))
                    tp_pct = max(0.01, min(0.15, atr_pct * atr_tp))
                    
                    entry_price = price
                    entry_idx = i
                    highest_price = price
                    stop_loss = price * (1 - sl_pct)
                    take_profit = price * (1 + tp_pct)
                    
                    balance *= (1 - self.fee)
                    position = balance / price
                    balance = 0
                    position_side = 'LONG'
                    
                elif signal == 'SHORT':
                    sl_pct = max(0.005, min(0.05, atr_pct * atr_sl))
                    tp_pct = max(0.01, min(0.15, atr_pct * atr_tp))
                    
                    entry_price = price
                    entry_idx = i
                    lowest_price = price
                    stop_loss = price * (1 + sl_pct)  # Stop acima para SHORT
                    take_profit = price * (1 - tp_pct)  # Take abaixo para SHORT
                    
                    balance *= (1 - self.fee)
                    position = balance / price
                    balance = 0
                    position_side = 'SHORT'
            
            elif position_side == 'LONG':
                # Posição LONG
                if price > highest_price:
                    highest_price = price
                
                profit_pct = (price / entry_price) - 1
                holding = i - entry_idx
                
                # Trailing stop
                trailing_stop = 0
                if use_trailing and profit_pct >= trail_act:
                    trailing_stop = highest_price * (1 - trail_dist)
                
                exit_reason = None
                
                if price <= stop_loss:
                    exit_reason = 'SL'
                elif price >= take_profit:
                    exit_reason = 'TP'
                elif trailing_stop > 0 and price <= trailing_stop:
                    exit_reason = 'TRAIL'
                elif signal == 'SHORT':  # Sinal oposto
                    exit_reason = 'REVERSE'
                elif holding >= max_hold:
                    exit_reason = 'TIME'
                
                if exit_reason:
                    balance = position * price * (1 - self.fee)
                    final_profit = ((price / entry_price) - 1 - (self.fee * 2)) * 100
                    
                    trades.append(Trade(
                        side='LONG',
                        entry_price=entry_price,
                        exit_price=price,
                        profit_pct=final_profit,
                        exit_reason=exit_reason,
                        bars_held=holding
                    ))
                    
                    position = 0
                    position_side = None
                    
                    # Se foi REVERSE, abre SHORT
                    if exit_reason == 'REVERSE':
                        sl_pct = max(0.005, min(0.05, atr_pct * atr_sl))
                        tp_pct = max(0.01, min(0.15, atr_pct * atr_tp))
                        
                        entry_price = price
                        entry_idx = i
                        lowest_price = price
                        stop_loss = price * (1 + sl_pct)
                        take_profit = price * (1 - tp_pct)
                        
                        balance *= (1 - self.fee)
                        position = balance / price
                        balance = 0
                        position_side = 'SHORT'
            
            elif position_side == 'SHORT':
                # Posição SHORT
                if price < lowest_price:
                    lowest_price = price
                
                profit_pct = (entry_price / price) - 1  # Invertido para SHORT
                holding = i - entry_idx
                
                # Trailing stop para SHORT
                trailing_stop = 0
                if use_trailing and profit_pct >= trail_act:
                    trailing_stop = lowest_price * (1 + trail_dist)
                
                exit_reason = None
                
                if price >= stop_loss:  # Stop acima
                    exit_reason = 'SL'
                elif price <= take_profit:  # Take abaixo
                    exit_reason = 'TP'
                elif trailing_stop > 0 and price >= trailing_stop:
                    exit_reason = 'TRAIL'
                elif signal == 'LONG':  # Sinal oposto
                    exit_reason = 'REVERSE'
                elif holding >= max_hold:
                    exit_reason = 'TIME'
                
                if exit_reason:
                    # Lucro do SHORT: (entry - exit) / entry
                    balance = position * entry_price * (1 + profit_pct) * (1 - self.fee)
                    final_profit = (profit_pct - (self.fee * 2)) * 100
                    
                    trades.append(Trade(
                        side='SHORT',
                        entry_price=entry_price,
                        exit_price=price,
                        profit_pct=final_profit,
                        exit_reason=exit_reason,
                        bars_held=holding
                    ))
                    
                    position = 0
                    position_side = None
                    
                    # Se foi REVERSE, abre LONG
                    if exit_reason == 'REVERSE':
                        sl_pct = max(0.005, min(0.05, atr_pct * atr_sl))
                        tp_pct = max(0.01, min(0.15, atr_pct * atr_tp))
                        
                        entry_price = price
                        entry_idx = i
                        highest_price = price
                        stop_loss = price * (1 - sl_pct)
                        take_profit = price * (1 + tp_pct)
                        
                        balance *= (1 - self.fee)
                        position = balance / price
                        balance = 0
                        position_side = 'LONG'
            
            # Atualiza equity
            if position_side == 'LONG':
                current_equity = position * price
            elif position_side == 'SHORT':
                profit = (entry_price / price) - 1
                current_equity = position * entry_price * (1 + profit)
            else:
                current_equity = balance
            
            equity.append(current_equity)
            
            if current_equity > peak:
                peak = current_equity
            dd = (peak - current_equity) / peak if peak > 0 else 0
            max_dd = max(max_dd, dd)
        
        # Fecha posição aberta
        if position_side is not None:
            final_price = df['close'].iloc[-1]
            if position_side == 'LONG':
                balance = position * final_price * (1 - self.fee)
                final_profit = ((final_price / entry_price) - 1 - (self.fee * 2)) * 100
            else:  # SHORT
                profit = (entry_price / final_price) - 1
                balance = position * entry_price * (1 + profit) * (1 - self.fee)
                final_profit = (profit - (self.fee * 2)) * 100
            
            trades.append(Trade(
                side=position_side,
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
        
        long_trades = [t for t in trades if t.side == 'LONG']
        short_trades = [t for t in trades if t.side == 'SHORT']
        
        wins = [t for t in trades if t.profit_pct > 0]
        losses = [t for t in trades if t.profit_pct <= 0]
        
        win_rate = len(wins) / len(trades) * 100 if trades else 0
        avg_trade = np.mean([t.profit_pct for t in trades]) if trades else 0
        
        gross_profit = sum(t.profit_pct for t in wins) if wins else 0
        gross_loss = abs(sum(t.profit_pct for t in losses)) if losses else 1
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        
        return Result(
            total_return=total_return,
            total_trades=len(trades),
            long_trades=len(long_trades),
            short_trades=len(short_trades),
            win_rate=win_rate,
            profit_factor=profit_factor,
            max_drawdown=max_dd * 100,
            avg_trade=avg_trade,
            trades=trades
        )
    
    def optimize(self, df: pd.DataFrame, iterations: int = 1000) -> dict:
        """Otimiza parâmetros"""
        print("=" * 70)
        print(" 🔄 OTIMIZAÇÃO BIDIRECIONAL ".center(70))
        print("=" * 70)
        
        param_grid = {
            'long_threshold': [20, 25, 30, 35, 40],
            'short_threshold': [-40, -35, -30, -25, -20],
            'rsi_oversold': [25, 30, 35],
            'rsi_overbought': [65, 70, 75],
            'min_adx': [15, 20, 25],
            'atr_sl_mult': [1.0, 1.5, 2.0],
            'atr_tp_mult': [2.0, 3.0, 4.0],
            'trailing_activation': [0.01, 0.015, 0.02],
            'trailing_distance': [0.005, 0.008, 0.01],
            'max_holding': [30, 50, 100],
            'min_volume': [0.3, 0.5],
        }
        
        best_score = -float('inf')
        best_params = {}
        
        # Grid search principal
        main_params = ['long_threshold', 'short_threshold', 'atr_sl_mult', 'atr_tp_mult']
        
        print(f"\n📊 Fase 1: Grid Search")
        
        for lt in param_grid['long_threshold']:
            for st in param_grid['short_threshold']:
                for sl in param_grid['atr_sl_mult']:
                    for tp in param_grid['atr_tp_mult']:
                        params = {
                            'long_threshold': lt,
                            'short_threshold': st,
                            'atr_sl_mult': sl,
                            'atr_tp_mult': tp,
                            'rsi_oversold': 30,
                            'rsi_overbought': 70,
                            'min_adx': 20,
                            'trailing_activation': 0.015,
                            'trailing_distance': 0.008,
                            'max_holding': 50,
                            'min_volume': 0.5,
                            'use_trailing': True,
                        }
                        
                        result = self.run(df, params)
                        
                        if result.total_trades >= 5:
                            score = result.total_return * (result.win_rate / 100)
                            score /= max(result.max_drawdown, 1)
                            score *= result.profit_factor
                        else:
                            score = -100
                        
                        if score > best_score:
                            best_score = score
                            best_params = params.copy()
                            print(f"  ✨ Ret={result.total_return:+.2f}% WR={result.win_rate:.0f}% "
                                  f"L={result.long_trades} S={result.short_trades} "
                                  f"DD={result.max_drawdown:.1f}%")
        
        # Refinamento
        print(f"\n📊 Fase 2: Refinamento ({iterations} iterações)")
        
        keys = list(param_grid.keys())
        
        for i in range(iterations):
            params = best_params.copy()
            
            for key in np.random.choice(keys, size=3, replace=False):
                params[key] = np.random.choice(param_grid[key])
            
            result = self.run(df, params)
            
            if result.total_trades >= 5:
                score = result.total_return * (result.win_rate / 100)
                score /= max(result.max_drawdown, 1)
                score *= result.profit_factor
            else:
                score = -100
            
            if score > best_score:
                best_score = score
                best_params = params.copy()
                print(f"  ✨ [{i+1}] Ret={result.total_return:+.2f}% WR={result.win_rate:.0f}% "
                      f"L={result.long_trades} S={result.short_trades}")
            
            if (i + 1) % 200 == 0:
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


def run_bidirectional_optimization():
    """Executa otimização bidirecional"""
    print("\n" + "=" * 70)
    print(" 🚀 ESTRATÉGIA BIDIRECIONAL (LONG + SHORT) ".center(70))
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
        
        backtester = BidirectionalBacktester(initial_balance=1000, fee=0.001)
        result = backtester.optimize(df, iterations=500)
        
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
        print(f"  Trades: {res.total_trades} (L:{res.long_trades} S:{res.short_trades})")
        print(f"  Win Rate: {res.win_rate:.1f}%")
        print(f"  Profit Factor: {res.profit_factor:.2f}")
        print(f"  Max DD: {res.max_drawdown:.2f}%")
    
    # Melhor
    best = max(all_results, key=lambda x: x['score'])
    
    print("\n" + "=" * 70)
    print(" 🏆 MELHOR CONFIGURAÇÃO ".center(70))
    print("=" * 70)
    
    res = best['result']
    print(f"\nPeríodo: {best['days']} dias")
    print(f"Retorno: {res.total_return:+.2f}%")
    print(f"Trades: {res.total_trades} (LONG:{res.long_trades} SHORT:{res.short_trades})")
    print(f"Win Rate: {res.win_rate:.1f}%")
    print(f"Profit Factor: {res.profit_factor:.2f}")
    print(f"Max Drawdown: {res.max_drawdown:.2f}%")
    print(f"Média/Trade: {res.avg_trade:+.2f}%")
    
    print(f"\nParâmetros:")
    for k, v in best['params'].items():
        print(f"  {k}: {v}")
    
    # Análise por tipo de trade
    if res.trades:
        print(f"\n📋 Análise de Trades:")
        
        long_wins = [t for t in res.trades if t.side == 'LONG' and t.profit_pct > 0]
        long_losses = [t for t in res.trades if t.side == 'LONG' and t.profit_pct <= 0]
        short_wins = [t for t in res.trades if t.side == 'SHORT' and t.profit_pct > 0]
        short_losses = [t for t in res.trades if t.side == 'SHORT' and t.profit_pct <= 0]
        
        if res.long_trades > 0:
            long_wr = len(long_wins) / res.long_trades * 100
            long_avg = np.mean([t.profit_pct for t in res.trades if t.side == 'LONG'])
            print(f"  LONG: {res.long_trades} trades | WR: {long_wr:.0f}% | Avg: {long_avg:+.2f}%")
        
        if res.short_trades > 0:
            short_wr = len(short_wins) / res.short_trades * 100
            short_avg = np.mean([t.profit_pct for t in res.trades if t.side == 'SHORT'])
            print(f"  SHORT: {res.short_trades} trades | WR: {short_wr:.0f}% | Avg: {short_avg:+.2f}%")
    
    # Salva parâmetros
    params_file = os.path.join(os.path.dirname(__file__), '..', 'optimized_params.json')
    params_to_save = {k: int(v) if isinstance(v, (np.integer, np.int64)) else v 
                      for k, v in best['params'].items()}
    with open(params_file, 'w') as f:
        json.dump(params_to_save, f, indent=2)
    print(f"\n✅ Parâmetros salvos em: {params_file}")
    
    return best


if __name__ == "__main__":
    run_bidirectional_optimization()
