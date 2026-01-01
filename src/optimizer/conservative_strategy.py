#!/usr/bin/env python3
"""
ESTRATÉGIA ULTRA-CONSERVADORA
Só opera quando há MÚLTIPLAS confirmações fortes
Prioriza preservação de capital
"""
import pandas as pd
import numpy as np
from ta.trend import EMAIndicator, MACD, ADXIndicator, SMAIndicator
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
    confirmations: int


@dataclass
class Result:
    total_return: float
    total_trades: int
    win_rate: float
    profit_factor: float
    max_drawdown: float
    avg_trade: float
    trades: List[Trade]


class ConservativeStrategy:
    """
    Estratégia ultra-conservadora
    Requer múltiplas confirmações antes de entrar
    """
    
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        
        # EMAs de múltiplos timeframes
        df['ema_8'] = EMAIndicator(close=df['close'], window=8).ema_indicator()
        df['ema_21'] = EMAIndicator(close=df['close'], window=21).ema_indicator()
        df['ema_55'] = EMAIndicator(close=df['close'], window=55).ema_indicator()
        df['ema_89'] = EMAIndicator(close=df['close'], window=89).ema_indicator()
        df['sma_200'] = SMAIndicator(close=df['close'], window=200).sma_indicator()
        
        # RSI
        df['rsi'] = RSIIndicator(close=df['close'], window=14).rsi()
        df['rsi_sma'] = df['rsi'].rolling(14).mean()
        
        # MACD
        macd = MACD(close=df['close'])
        df['macd'] = macd.macd()
        df['macd_signal'] = macd.macd_signal()
        df['macd_hist'] = macd.macd_diff()
        df['macd_hist_prev'] = df['macd_hist'].shift(1)
        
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
        df['atr_sma'] = df['atr'].rolling(50).mean()
        df['volatility'] = df['atr'] / df['atr_sma']
        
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
        
        # Tendência de longo prazo
        df['long_trend_up'] = df['close'] > df['sma_200']
        df['long_trend_down'] = df['close'] < df['sma_200']
        
        # Alinhamento de EMAs
        df['ema_aligned_up'] = (df['ema_8'] > df['ema_21']) & (df['ema_21'] > df['ema_55']) & (df['ema_55'] > df['ema_89'])
        df['ema_aligned_down'] = (df['ema_8'] < df['ema_21']) & (df['ema_21'] < df['ema_55']) & (df['ema_55'] < df['ema_89'])
        
        # Cruzamentos
        df['macd_cross_up'] = (df['macd_hist'] > 0) & (df['macd_hist_prev'] <= 0)
        df['macd_cross_down'] = (df['macd_hist'] < 0) & (df['macd_hist_prev'] >= 0)
        
        # Divergências
        df['price_higher_high'] = (df['close'] > df['close'].shift(5)) & (df['close'].shift(5) > df['close'].shift(10))
        df['rsi_lower_high'] = (df['rsi'] < df['rsi'].shift(5)) & (df['rsi'].shift(5) < df['rsi'].shift(10))
        df['bearish_div'] = df['price_higher_high'] & df['rsi_lower_high']
        
        df['price_lower_low'] = (df['close'] < df['close'].shift(5)) & (df['close'].shift(5) < df['close'].shift(10))
        df['rsi_higher_low'] = (df['rsi'] > df['rsi'].shift(5)) & (df['rsi'].shift(5) > df['rsi'].shift(10))
        df['bullish_div'] = df['price_lower_low'] & df['rsi_higher_low']
        
        return df
    
    def count_confirmations(self, row: pd.Series, direction: str) -> int:
        """Conta confirmações para entrada"""
        confirmations = 0
        
        if direction == 'BUY':
            # 1. Tendência de longo prazo
            if row['long_trend_up']:
                confirmations += 1
            
            # 2. EMAs alinhadas
            if row['ema_aligned_up']:
                confirmations += 1
            
            # 3. RSI oversold mas subindo
            if row['rsi'] < 40 and row['rsi'] > row['rsi_sma']:
                confirmations += 1
            
            # 4. MACD cruzando para cima
            if row['macd_cross_up']:
                confirmations += 1
            
            # 5. Stochastic oversold
            if row['stoch_k'] < 30 and row['stoch_k'] > row['stoch_d']:
                confirmations += 1
            
            # 6. Preço perto da banda inferior
            if row['bb_pct'] < 0.3:
                confirmations += 1
            
            # 7. Volume acima da média
            if row['vol_ratio'] > 1.2:
                confirmations += 1
            
            # 8. ADX mostrando tendência
            if row['adx'] > 20 and row['di_plus'] > row['di_minus']:
                confirmations += 1
            
            # 9. Divergência bullish
            if row['bullish_div']:
                confirmations += 2
            
            # 10. Volatilidade normal
            if 0.5 < row['volatility'] < 2.0:
                confirmations += 1
        
        return confirmations
    
    def get_signal(self, row: pd.Series, params: dict) -> Tuple[str, int]:
        """Gera sinal apenas com múltiplas confirmações"""
        
        # Filtros de segurança
        if row['volatility'] > params.get('max_volatility', 2.5):
            return 'HOLD', 0
        
        if row['vol_ratio'] < params.get('min_volume', 0.5):
            return 'HOLD', 0
        
        # Conta confirmações
        buy_confirmations = self.count_confirmations(row, 'BUY')
        
        min_confirmations = params.get('min_confirmations', 5)
        
        if buy_confirmations >= min_confirmations:
            return 'BUY', buy_confirmations
        
        return 'HOLD', 0


class ConservativeBacktester:
    """Backtester conservador"""
    
    def __init__(self, initial_balance: float = 1000.0, fee: float = 0.001):
        self.initial_balance = initial_balance
        self.fee = fee
        self.strategy = ConservativeStrategy()
    
    def run(self, df: pd.DataFrame, params: dict) -> Result:
        """Executa backtest conservador"""
        df = self.strategy.calculate_indicators(df)
        df = df.dropna()
        
        if len(df) < 200:
            return Result(0, 0, 0, 0, 0, 0, [])
        
        balance = self.initial_balance
        position = 0.0
        in_position = False
        entry_price = 0.0
        entry_idx = 0
        entry_confirmations = 0
        highest_price = 0.0
        
        trades = []
        equity = [balance]
        peak = balance
        max_dd = 0.0
        
        # Parâmetros
        take_profit = params.get('take_profit', 0.03)
        stop_loss = params.get('stop_loss', 0.015)
        trail_activation = params.get('trail_activation', 0.02)
        trail_distance = params.get('trail_distance', 0.01)
        max_holding = params.get('max_holding', 100)
        
        for i in range(len(df)):
            row = df.iloc[i]
            price = row['close']
            
            signal, confirmations = self.strategy.get_signal(row, params)
            
            if not in_position:
                if signal == 'BUY':
                    entry_price = price
                    entry_idx = i
                    entry_confirmations = confirmations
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
                if profit_pct >= trail_activation:
                    trailing_stop = highest_price * (1 - trail_distance)
                
                exit_reason = None
                
                if profit_pct <= -stop_loss:
                    exit_reason = 'SL'
                elif profit_pct >= take_profit:
                    exit_reason = 'TP'
                elif trailing_stop > 0 and price <= trailing_stop:
                    exit_reason = 'TRAIL'
                elif holding >= max_holding:
                    exit_reason = 'TIME'
                # Sai se tendência mudar
                elif row['ema_aligned_down'] and profit_pct > 0:
                    exit_reason = 'TREND'
                
                if exit_reason:
                    balance = position * price * (1 - self.fee)
                    final_profit = ((price / entry_price) - 1 - (self.fee * 2)) * 100
                    
                    trades.append(Trade(
                        entry_price=entry_price,
                        exit_price=price,
                        profit_pct=final_profit,
                        exit_reason=exit_reason,
                        bars_held=holding,
                        confirmations=entry_confirmations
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
                bars_held=len(df) - entry_idx,
                confirmations=entry_confirmations
            ))
        
        return self._calc_metrics(trades, equity, max_dd)
    
    def _calc_metrics(self, trades: List[Trade], equity: List[float], max_dd: float) -> Result:
        if not trades:
            return Result(0, 0, 0, 0, max_dd * 100, 0, [])
        
        final = equity[-1]
        total_return = ((final / self.initial_balance) - 1) * 100
        
        wins = [t for t in trades if t.profit_pct > 0]
        losses = [t for t in trades if t.profit_pct <= 0]
        
        win_rate = len(wins) / len(trades) * 100
        avg_trade = np.mean([t.profit_pct for t in trades])
        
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
            trades=trades
        )
    
    def optimize(self, df: pd.DataFrame, iterations: int = 1000) -> dict:
        """Otimiza parâmetros"""
        print("=" * 70)
        print(" 🔄 OTIMIZAÇÃO CONSERVADORA ".center(70))
        print("=" * 70)
        
        param_grid = {
            'min_confirmations': [3, 4, 5, 6, 7],
            'take_profit': [0.02, 0.025, 0.03, 0.04, 0.05],
            'stop_loss': [0.01, 0.015, 0.02, 0.025],
            'trail_activation': [0.015, 0.02, 0.025],
            'trail_distance': [0.008, 0.01, 0.012],
            'max_holding': [50, 75, 100, 150],
            'max_volatility': [2.0, 2.5, 3.0],
            'min_volume': [0.3, 0.5, 0.7],
        }
        
        best_score = -float('inf')
        best_params = {}
        
        print(f"\n📊 Testando {iterations} combinações...")
        
        for i in range(iterations):
            params = {k: np.random.choice(v) for k, v in param_grid.items()}
            
            result = self.run(df, params)
            
            # Score: prioriza win rate e baixo drawdown
            if result.total_trades >= 3:
                score = result.total_return * (result.win_rate / 100) ** 2
                score /= max(result.max_drawdown, 0.1)
                score *= result.profit_factor
            else:
                score = -100
            
            if score > best_score:
                best_score = score
                best_params = params.copy()
                print(f"  ✨ [{i+1}] Ret={result.total_return:+.2f}% WR={result.win_rate:.0f}% "
                      f"Trades={result.total_trades} DD={result.max_drawdown:.1f}%")
            
            if (i + 1) % 250 == 0:
                print(f"  ... {i+1}/{iterations}")
        
        best_result = self.run(df, best_params)
        
        return {
            'params': best_params,
            'result': best_result,
            'score': best_score
        }


def load_data(symbol: str = "BTC-USD", days: int = 60, interval: str = "15m") -> pd.DataFrame:
    df = yf.download(symbol, period=f"{days}d", interval=interval, progress=False)
    df.columns = [col[0].lower() if isinstance(col, tuple) else col.lower() for col in df.columns]
    return df


def run_conservative_optimization():
    """Executa otimização conservadora"""
    print("\n" + "=" * 70)
    print(" 🛡️ ESTRATÉGIA ULTRA-CONSERVADORA ".center(70))
    print("=" * 70)
    print(f" {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    # Usa período mais longo para ter mais dados
    periods = [30, 60]
    all_results = []
    
    for days in periods:
        print(f"\n{'─' * 70}")
        print(f" PERÍODO: {days} DIAS ".center(70))
        print(f"{'─' * 70}")
        
        df = load_data("BTC-USD", days=days, interval="15m")
        print(f"Candles: {len(df)}")
        
        backtester = ConservativeBacktester(initial_balance=1000, fee=0.001)
        result = backtester.optimize(df, iterations=1000)
        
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
    
    print(f"\nParâmetros:")
    for k, v in best['params'].items():
        if isinstance(v, float):
            print(f"  {k}: {v:.4f}")
        else:
            print(f"  {k}: {v}")
    
    # Análise de trades
    if res.trades:
        print(f"\n📋 Trades:")
        for t in res.trades:
            emoji = "✅" if t.profit_pct > 0 else "❌"
            print(f"  {emoji} {t.exit_reason}: {t.profit_pct:+.2f}% ({t.confirmations} conf, {t.bars_held} bars)")
    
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
    run_conservative_optimization()
