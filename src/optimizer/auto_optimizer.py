#!/usr/bin/env python3
"""
OTIMIZADOR AUTOMÁTICO DE ESTRATÉGIAS
Executa milhares de combinações até encontrar configuração lucrativa
"""
import pandas as pd
import numpy as np
from ta.trend import EMAIndicator, MACD, ADXIndicator, SMAIndicator
from ta.momentum import RSIIndicator, StochasticOscillator
from ta.volatility import BollingerBands, AverageTrueRange
from dataclasses import dataclass
from typing import List, Dict, Tuple, Optional
import yfinance as yf
import itertools
import json
import os
from datetime import datetime


@dataclass
class TradeResult:
    entry_price: float
    exit_price: float
    profit_pct: float
    exit_reason: str
    holding_bars: int


@dataclass 
class BacktestResult:
    total_return: float
    total_trades: int
    win_rate: float
    profit_factor: float
    max_drawdown: float
    avg_trade: float
    sharpe: float
    trades: List[TradeResult]


class AdaptiveStrategy:
    """
    Estratégia adaptativa que combina múltiplos sinais
    e se ajusta ao regime de mercado
    """
    
    def __init__(self, params: dict):
        self.params = params
        
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        
        # EMAs múltiplas
        for period in [5, 8, 13, 21, 34, 55, 89]:
            df[f'ema_{period}'] = EMAIndicator(close=df['close'], window=period).ema_indicator()
        
        # RSI
        df['rsi'] = RSIIndicator(close=df['close'], window=14).rsi()
        df['rsi_fast'] = RSIIndicator(close=df['close'], window=7).rsi()
        
        # MACD
        macd = MACD(close=df['close'], window_slow=26, window_fast=12, window_sign=9)
        df['macd'] = macd.macd()
        df['macd_signal'] = macd.macd_signal()
        df['macd_hist'] = macd.macd_diff()
        
        # Bollinger Bands
        bb = BollingerBands(close=df['close'], window=20, window_dev=2)
        df['bb_high'] = bb.bollinger_hband()
        df['bb_low'] = bb.bollinger_lband()
        df['bb_mid'] = bb.bollinger_mavg()
        df['bb_width'] = (df['bb_high'] - df['bb_low']) / df['bb_mid']
        df['bb_pct'] = (df['close'] - df['bb_low']) / (df['bb_high'] - df['bb_low'])
        
        # ATR
        atr = AverageTrueRange(high=df['high'], low=df['low'], close=df['close'], window=14)
        df['atr'] = atr.average_true_range()
        df['atr_pct'] = df['atr'] / df['close']
        df['atr_sma'] = df['atr'].rolling(50).mean()
        df['volatility_regime'] = df['atr'] / df['atr_sma']
        
        # ADX
        adx = ADXIndicator(high=df['high'], low=df['low'], close=df['close'], window=14)
        df['adx'] = adx.adx()
        df['di_plus'] = adx.adx_pos()
        df['di_minus'] = adx.adx_neg()
        
        # Stochastic
        stoch = StochasticOscillator(high=df['high'], low=df['low'], close=df['close'])
        df['stoch_k'] = stoch.stoch()
        df['stoch_d'] = stoch.stoch_signal()
        
        # Volume
        df['vol_sma'] = df['volume'].rolling(20).mean()
        df['vol_ratio'] = df['volume'] / df['vol_sma']
        
        # Momentum
        df['momentum'] = df['close'].pct_change(10) * 100
        df['momentum_fast'] = df['close'].pct_change(5) * 100
        
        # Regime de mercado
        df['trend_up'] = (df['ema_21'] > df['ema_55']) & (df['close'] > df['ema_21'])
        df['trend_down'] = (df['ema_21'] < df['ema_55']) & (df['close'] < df['ema_21'])
        df['ranging'] = ~df['trend_up'] & ~df['trend_down']
        
        # Sinais de cruzamento
        df['ema_cross_up'] = (df['ema_8'] > df['ema_21']) & (df['ema_8'].shift(1) <= df['ema_21'].shift(1))
        df['ema_cross_down'] = (df['ema_8'] < df['ema_21']) & (df['ema_8'].shift(1) >= df['ema_21'].shift(1))
        df['macd_cross_up'] = (df['macd_hist'] > 0) & (df['macd_hist'].shift(1) <= 0)
        df['macd_cross_down'] = (df['macd_hist'] < 0) & (df['macd_hist'].shift(1) >= 0)
        
        # Divergências RSI
        df['price_higher'] = df['close'] > df['close'].shift(5)
        df['rsi_lower'] = df['rsi'] < df['rsi'].shift(5)
        df['bearish_div'] = df['price_higher'] & df['rsi_lower'] & (df['rsi'] > 60)
        
        df['price_lower'] = df['close'] < df['close'].shift(5)
        df['rsi_higher'] = df['rsi'] > df['rsi'].shift(5)
        df['bullish_div'] = df['price_lower'] & df['rsi_higher'] & (df['rsi'] < 40)
        
        return df
    
    def get_signal(self, row: pd.Series, params: dict) -> Tuple[str, float]:
        """Gera sinal baseado nos parâmetros"""
        score = 0
        
        # === FILTROS OBRIGATÓRIOS ===
        
        # Filtro de volatilidade
        vol_regime = row['volatility_regime']
        if pd.isna(vol_regime):
            return 'HOLD', 0
        
        if vol_regime > params.get('max_volatility', 2.5):
            return 'HOLD', 0
        if vol_regime < params.get('min_volatility', 0.3):
            return 'HOLD', 0
        
        # Filtro de volume
        if row['vol_ratio'] < params.get('min_volume', 0.5):
            return 'HOLD', 0
        
        # === ANÁLISE DE TENDÊNCIA ===
        
        trend_weight = params.get('trend_weight', 30)
        
        # EMA alignment
        if row['ema_8'] > row['ema_21'] > row['ema_55']:
            score += trend_weight * 0.5
        elif row['ema_8'] < row['ema_21'] < row['ema_55']:
            score -= trend_weight * 0.5
        
        # EMA cross
        if row['ema_cross_up']:
            score += trend_weight * 0.3
        elif row['ema_cross_down']:
            score -= trend_weight * 0.3
        
        # ADX trend strength
        if row['adx'] > params.get('adx_threshold', 25):
            if row['di_plus'] > row['di_minus']:
                score += trend_weight * 0.2
            else:
                score -= trend_weight * 0.2
        
        # === MOMENTUM ===
        
        momentum_weight = params.get('momentum_weight', 25)
        
        # RSI
        rsi = row['rsi']
        rsi_oversold = params.get('rsi_oversold', 30)
        rsi_overbought = params.get('rsi_overbought', 70)
        
        if rsi < rsi_oversold:
            score += momentum_weight * 0.4
        elif rsi < 40:
            score += momentum_weight * 0.2
        elif rsi > rsi_overbought:
            score -= momentum_weight * 0.4
        elif rsi > 60:
            score -= momentum_weight * 0.2
        
        # MACD
        if row['macd_cross_up']:
            score += momentum_weight * 0.3
        elif row['macd_cross_down']:
            score -= momentum_weight * 0.3
        elif row['macd_hist'] > 0:
            score += momentum_weight * 0.1
        else:
            score -= momentum_weight * 0.1
        
        # Stochastic
        if row['stoch_k'] < 20:
            score += momentum_weight * 0.2
        elif row['stoch_k'] > 80:
            score -= momentum_weight * 0.2
        
        # === VOLATILIDADE / MEAN REVERSION ===
        
        vol_weight = params.get('volatility_weight', 20)
        
        bb_pct = row['bb_pct']
        if bb_pct < 0.1:
            score += vol_weight * 0.5
        elif bb_pct < 0.2:
            score += vol_weight * 0.3
        elif bb_pct > 0.9:
            score -= vol_weight * 0.5
        elif bb_pct > 0.8:
            score -= vol_weight * 0.3
        
        # === VOLUME ===
        
        volume_weight = params.get('volume_weight', 15)
        
        if row['vol_ratio'] > 1.5:
            if score > 0:
                score += volume_weight * 0.5
            elif score < 0:
                score -= volume_weight * 0.5
        
        # === DIVERGÊNCIAS ===
        
        div_weight = params.get('divergence_weight', 10)
        
        if row['bullish_div']:
            score += div_weight
        if row['bearish_div']:
            score -= div_weight
        
        # === REGIME ADAPTATIVO ===
        
        # Em tendência de alta, favorece compras
        if row['trend_up']:
            if score > 0:
                score *= 1.2
            elif score < 0:
                score *= 0.8
        
        # Em tendência de baixa, favorece vendas
        elif row['trend_down']:
            if score < 0:
                score *= 1.2
            elif score > 0:
                score *= 0.8
        
        # Em range, usa mean reversion
        elif row['ranging']:
            if bb_pct < 0.2 and rsi < 40:
                score += 15
            elif bb_pct > 0.8 and rsi > 60:
                score -= 15
        
        # Limita score
        score = max(-100, min(100, score))
        
        # Determina sinal
        buy_threshold = params.get('buy_threshold', 30)
        sell_threshold = params.get('sell_threshold', -30)
        
        if score >= buy_threshold:
            return 'BUY', score
        elif score <= sell_threshold:
            return 'SELL', score
        
        return 'HOLD', score


class AutoOptimizer:
    """Otimizador automático de estratégias"""
    
    def __init__(self, initial_balance: float = 1000.0, fee: float = 0.001):
        self.initial_balance = initial_balance
        self.fee = fee
        self.strategy = AdaptiveStrategy({})
        self.best_params = None
        self.best_result = None
        self.iteration = 0
        
    def run_backtest(self, df: pd.DataFrame, params: dict) -> BacktestResult:
        """Executa backtest com parâmetros específicos"""
        df = self.strategy.calculate_indicators(df)
        df = df.dropna()
        
        if len(df) < 100:
            return BacktestResult(0, 0, 0, 0, 0, 0, 0, [])
        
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
        
        # Parâmetros de risco
        atr_sl_mult = params.get('atr_sl_mult', 1.5)
        atr_tp_mult = params.get('atr_tp_mult', 3.0)
        use_trailing = params.get('use_trailing', True)
        trailing_activation = params.get('trailing_activation', 0.015)
        trailing_distance = params.get('trailing_distance', 0.008)
        max_holding = params.get('max_holding', 50)
        
        for i in range(len(df)):
            row = df.iloc[i]
            price = row['close']
            
            signal, score = self.strategy.get_signal(row, params)
            
            if not in_position:
                if signal == 'BUY':
                    atr_pct = row['atr_pct']
                    sl_pct = max(0.005, min(0.05, atr_pct * atr_sl_mult))
                    tp_pct = max(0.01, min(0.15, atr_pct * atr_tp_mult))
                    
                    entry_price = price
                    entry_idx = i
                    highest_price = price
                    stop_loss = price * (1 - sl_pct)
                    take_profit = price * (1 + tp_pct)
                    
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
                if use_trailing and profit_pct >= trailing_activation:
                    trailing_stop = highest_price * (1 - trailing_distance)
                
                # Verifica saída
                exit_reason = None
                
                if price <= stop_loss:
                    exit_reason = 'SL'
                elif price >= take_profit:
                    exit_reason = 'TP'
                elif trailing_stop > 0 and price <= trailing_stop:
                    exit_reason = 'TRAIL'
                elif signal == 'SELL':
                    exit_reason = 'SIGNAL'
                elif holding >= max_holding:
                    exit_reason = 'TIME'
                
                if exit_reason:
                    balance = position * price * (1 - self.fee)
                    final_profit = ((price / entry_price) - 1 - (self.fee * 2)) * 100
                    
                    trades.append(TradeResult(
                        entry_price=entry_price,
                        exit_price=price,
                        profit_pct=final_profit,
                        exit_reason=exit_reason,
                        holding_bars=holding
                    ))
                    
                    position = 0
                    in_position = False
            
            current_equity = balance if not in_position else position * price
            equity.append(current_equity)
            
            if current_equity > peak:
                peak = current_equity
            dd = (peak - current_equity) / peak
            max_dd = max(max_dd, dd)
        
        # Fecha posição aberta
        if in_position:
            final_price = df['close'].iloc[-1]
            balance = position * final_price * (1 - self.fee)
            final_profit = ((final_price / entry_price) - 1 - (self.fee * 2)) * 100
            trades.append(TradeResult(
                entry_price=entry_price,
                exit_price=final_price,
                profit_pct=final_profit,
                exit_reason='END',
                holding_bars=len(df) - entry_idx
            ))
        
        return self._calc_metrics(trades, equity, max_dd)
    
    def _calc_metrics(self, trades: List[TradeResult], equity: List[float], max_dd: float) -> BacktestResult:
        if not trades:
            return BacktestResult(0, 0, 0, 0, 0, 0, 0, [])
        
        final = equity[-1]
        total_return = ((final / self.initial_balance) - 1) * 100
        
        wins = [t for t in trades if t.profit_pct > 0]
        losses = [t for t in trades if t.profit_pct <= 0]
        
        win_rate = len(wins) / len(trades) * 100
        avg_trade = np.mean([t.profit_pct for t in trades])
        
        gross_profit = sum(t.profit_pct for t in wins) if wins else 0
        gross_loss = abs(sum(t.profit_pct for t in losses)) if losses else 1
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        
        returns = np.diff(equity) / np.array(equity[:-1])
        sharpe = np.mean(returns) / np.std(returns) * np.sqrt(252 * 24 * 4) if np.std(returns) > 0 else 0
        
        return BacktestResult(
            total_return=total_return,
            total_trades=len(trades),
            win_rate=win_rate,
            profit_factor=profit_factor,
            max_drawdown=max_dd * 100,
            avg_trade=avg_trade,
            sharpe=sharpe,
            trades=trades
        )
    
    def optimize(self, df: pd.DataFrame, iterations: int = 1000) -> dict:
        """Otimiza parâmetros usando grid search + random search"""
        
        print("=" * 70)
        print(" 🔄 OTIMIZAÇÃO AUTOMÁTICA INICIADA ".center(70))
        print("=" * 70)
        
        # Parâmetros base para grid search
        param_grid = {
            'buy_threshold': [15, 20, 25, 30, 35, 40],
            'sell_threshold': [-40, -35, -30, -25, -20, -15],
            'rsi_oversold': [25, 30, 35],
            'rsi_overbought': [65, 70, 75],
            'adx_threshold': [15, 20, 25, 30],
            'atr_sl_mult': [1.0, 1.5, 2.0, 2.5],
            'atr_tp_mult': [2.0, 2.5, 3.0, 4.0, 5.0],
            'trailing_activation': [0.008, 0.01, 0.015, 0.02],
            'trailing_distance': [0.004, 0.006, 0.008, 0.01],
            'max_holding': [20, 30, 50, 100],
            'min_volume': [0.3, 0.5, 0.7],
            'max_volatility': [2.0, 2.5, 3.0],
            'trend_weight': [20, 25, 30, 35],
            'momentum_weight': [20, 25, 30],
            'volatility_weight': [15, 20, 25],
            'volume_weight': [10, 15, 20],
            'divergence_weight': [5, 10, 15],
        }
        
        best_score = -float('inf')
        best_params = {}
        results = []
        
        # Gera combinações
        keys = list(param_grid.keys())
        
        # Primeiro: grid search com parâmetros principais
        main_params = ['buy_threshold', 'sell_threshold', 'atr_sl_mult', 'atr_tp_mult']
        main_grid = {k: param_grid[k] for k in main_params}
        
        total_combos = len(list(itertools.product(*main_grid.values())))
        print(f"\n📊 Fase 1: Grid Search ({total_combos} combinações)")
        
        for i, combo in enumerate(itertools.product(*main_grid.values())):
            params = dict(zip(main_params, combo))
            # Adiciona defaults para outros parâmetros
            params.update({
                'rsi_oversold': 30,
                'rsi_overbought': 70,
                'adx_threshold': 25,
                'trailing_activation': 0.015,
                'trailing_distance': 0.008,
                'max_holding': 50,
                'min_volume': 0.5,
                'max_volatility': 2.5,
                'trend_weight': 30,
                'momentum_weight': 25,
                'volatility_weight': 20,
                'volume_weight': 15,
                'divergence_weight': 10,
                'use_trailing': True,
                'min_volatility': 0.3,
            })
            
            result = self.run_backtest(df, params)
            
            # Score: retorno * win_rate / drawdown
            if result.total_trades >= 5:
                score = result.total_return * (result.win_rate / 100) / max(result.max_drawdown, 1)
                score *= result.profit_factor
            else:
                score = -100
            
            results.append({
                'params': params.copy(),
                'result': result,
                'score': score
            })
            
            if score > best_score:
                best_score = score
                best_params = params.copy()
                print(f"  ✨ Nova melhor: Ret={result.total_return:+.2f}% WR={result.win_rate:.0f}% "
                      f"DD={result.max_drawdown:.1f}% PF={result.profit_factor:.2f}")
        
        # Fase 2: Refina os melhores parâmetros
        print(f"\n📊 Fase 2: Refinamento ({iterations} iterações)")
        
        for i in range(iterations):
            # Perturba os melhores parâmetros
            params = best_params.copy()
            
            # Escolhe parâmetros aleatórios para modificar
            for key in np.random.choice(keys, size=4, replace=False):
                if key in param_grid:
                    params[key] = np.random.choice(param_grid[key])
            
            result = self.run_backtest(df, params)
            
            if result.total_trades >= 5:
                score = result.total_return * (result.win_rate / 100) / max(result.max_drawdown, 1)
                score *= result.profit_factor
            else:
                score = -100
            
            if score > best_score:
                best_score = score
                best_params = params.copy()
                print(f"  ✨ [{i+1}] Nova melhor: Ret={result.total_return:+.2f}% WR={result.win_rate:.0f}% "
                      f"DD={result.max_drawdown:.1f}% PF={result.profit_factor:.2f}")
            
            if (i + 1) % 200 == 0:
                print(f"  ... {i+1}/{iterations} iterações")
        
        self.best_params = best_params
        self.best_result = self.run_backtest(df, best_params)
        
        return {
            'best_params': best_params,
            'best_result': self.best_result,
            'best_score': best_score
        }
    
    def save_params(self, filepath: str):
        """Salva parâmetros otimizados"""
        if self.best_params:
            with open(filepath, 'w') as f:
                json.dump(self.best_params, f, indent=2)
            print(f"✅ Parâmetros salvos em {filepath}")


def load_data(symbol: str = "BTC-USD", days: int = 30, interval: str = "15m") -> pd.DataFrame:
    """Carrega dados"""
    df = yf.download(symbol, period=f"{days}d", interval=interval, progress=False)
    df.columns = [col[0].lower() if isinstance(col, tuple) else col.lower() for col in df.columns]
    return df


def run_full_optimization():
    """Executa otimização completa"""
    print("\n" + "=" * 70)
    print(" 🚀 OTIMIZAÇÃO COMPLETA DO BOT V5 ".center(70))
    print("=" * 70)
    print(f" Iniciado em: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    # Carrega dados de múltiplos períodos
    periods = [7, 14, 30]
    all_results = []
    
    for days in periods:
        print(f"\n{'─' * 70}")
        print(f" OTIMIZANDO PARA {days} DIAS ".center(70))
        print(f"{'─' * 70}")
        
        df = load_data("BTC-USD", days=days, interval="15m")
        print(f"Candles carregados: {len(df)}")
        
        optimizer = AutoOptimizer(initial_balance=1000, fee=0.001)
        result = optimizer.optimize(df, iterations=500)
        
        all_results.append({
            'days': days,
            'params': result['best_params'],
            'result': result['best_result'],
            'score': result['best_score']
        })
    
    # Encontra melhor configuração geral
    print("\n" + "=" * 70)
    print(" 📊 RESULTADOS POR PERÍODO ".center(70))
    print("=" * 70)
    
    for r in all_results:
        res = r['result']
        print(f"\n{r['days']} dias:")
        print(f"  Retorno: {res.total_return:+.2f}%")
        print(f"  Trades: {res.total_trades}")
        print(f"  Win Rate: {res.win_rate:.1f}%")
        print(f"  Profit Factor: {res.profit_factor:.2f}")
        print(f"  Max Drawdown: {res.max_drawdown:.2f}%")
        print(f"  Sharpe: {res.sharpe:.2f}")
    
    # Seleciona melhor configuração
    best = max(all_results, key=lambda x: x['score'])
    
    print("\n" + "=" * 70)
    print(" 🏆 MELHOR CONFIGURAÇÃO ENCONTRADA ".center(70))
    print("=" * 70)
    
    print(f"\nPeríodo: {best['days']} dias")
    print(f"\nParâmetros:")
    for k, v in best['params'].items():
        print(f"  {k}: {v}")
    
    res = best['result']
    print(f"\nResultados:")
    print(f"  Retorno: {res.total_return:+.2f}%")
    print(f"  Trades: {res.total_trades}")
    print(f"  Win Rate: {res.win_rate:.1f}%")
    print(f"  Profit Factor: {res.profit_factor:.2f}")
    print(f"  Max Drawdown: {res.max_drawdown:.2f}%")
    print(f"  Média por Trade: {res.avg_trade:+.2f}%")
    
    # Salva parâmetros
    params_file = os.path.join(os.path.dirname(__file__), '..', 'optimized_params.json')
    with open(params_file, 'w') as f:
        json.dump(best['params'], f, indent=2)
    print(f"\n✅ Parâmetros salvos em: {params_file}")
    
    return best


if __name__ == "__main__":
    run_full_optimization()
