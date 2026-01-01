"""
Backtester Avançado com Estratégias Melhoradas
Inclui filtros de tendência, confirmação múltipla e gestão de risco adaptativa
"""
import pandas as pd
import numpy as np
from ta.trend import EMAIndicator, MACD, ADXIndicator, SMAIndicator
from ta.momentum import RSIIndicator, StochasticOscillator
from ta.volatility import BollingerBands, AverageTrueRange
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
    holding_time: int


@dataclass
class BacktestMetrics:
    total_return: float
    total_trades: int
    win_rate: float
    avg_profit: float
    avg_loss: float
    max_drawdown: float
    profit_factor: float
    sharpe_ratio: float
    final_balance: float
    trades: List[TradeResult]


class AdvancedStrategy:
    """Estratégia avançada com múltiplos filtros"""
    
    def __init__(self):
        # Parâmetros otimizados
        self.ema_fast = 8
        self.ema_slow = 21
        self.ema_trend = 50  # EMA de tendência
        self.rsi_period = 14
        self.rsi_oversold = 35
        self.rsi_overbought = 65
        self.adx_min = 20  # Força mínima da tendência
        self.atr_period = 14
        
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calcula todos os indicadores"""
        df = df.copy()
        
        # EMAs
        df['ema_fast'] = EMAIndicator(close=df['close'], window=self.ema_fast).ema_indicator()
        df['ema_slow'] = EMAIndicator(close=df['close'], window=self.ema_slow).ema_indicator()
        df['ema_trend'] = EMAIndicator(close=df['close'], window=self.ema_trend).ema_indicator()
        df['sma_200'] = SMAIndicator(close=df['close'], window=200).sma_indicator()
        
        # RSI
        df['rsi'] = RSIIndicator(close=df['close'], window=self.rsi_period).rsi()
        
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
        
        # ATR
        atr = AverageTrueRange(high=df['high'], low=df['low'], close=df['close'], window=self.atr_period)
        df['atr'] = atr.average_true_range()
        df['atr_pct'] = df['atr'] / df['close']
        df['atr_avg'] = df['atr'].rolling(window=50).mean()
        df['atr_ratio'] = df['atr'] / df['atr_avg']
        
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
        df['vol_avg'] = df['volume'].rolling(window=20).mean()
        df['vol_ratio'] = df['volume'] / df['vol_avg']
        
        # Sinais de cruzamento
        df['ema_cross_up'] = (df['ema_fast'] > df['ema_slow']) & (df['ema_fast'].shift(1) <= df['ema_slow'].shift(1))
        df['ema_cross_down'] = (df['ema_fast'] < df['ema_slow']) & (df['ema_fast'].shift(1) >= df['ema_slow'].shift(1))
        df['macd_cross_up'] = (df['macd_hist'] > 0) & (df['macd_hist'].shift(1) <= 0)
        df['macd_cross_down'] = (df['macd_hist'] < 0) & (df['macd_hist'].shift(1) >= 0)
        
        # Tendência geral
        df['uptrend'] = (df['close'] > df['ema_trend']) & (df['ema_fast'] > df['ema_slow'])
        df['downtrend'] = (df['close'] < df['ema_trend']) & (df['ema_fast'] < df['ema_slow'])
        
        # Pullback detection
        df['pullback_buy'] = (df['close'] < df['ema_fast']) & (df['close'] > df['ema_slow']) & df['uptrend'].shift(1)
        df['pullback_sell'] = (df['close'] > df['ema_fast']) & (df['close'] < df['ema_slow']) & df['downtrend'].shift(1)
        
        return df
    
    def get_signal(self, row: pd.Series, prev_row: pd.Series = None) -> Tuple[str, float, dict]:
        """
        Gera sinal de trading com score e razões
        
        Returns:
            (signal, score, reasons)
        """
        score = 0
        reasons = {'bullish': [], 'bearish': [], 'filters': []}
        
        # === FILTROS DE MERCADO ===
        
        # Filtro de tendência forte
        adx = row['adx']
        if adx < self.adx_min:
            reasons['filters'].append(f'ADX baixo ({adx:.1f})')
            return 'HOLD', 0, reasons
        
        # Filtro de volatilidade extrema
        atr_ratio = row['atr_ratio']
        if pd.notna(atr_ratio):
            if atr_ratio > 2.5:
                reasons['filters'].append(f'Volatilidade muito alta ({atr_ratio:.2f}x)')
                return 'HOLD', 0, reasons
            elif atr_ratio < 0.4:
                reasons['filters'].append(f'Volatilidade muito baixa ({atr_ratio:.2f}x)')
                return 'HOLD', 0, reasons
        
        # === ANÁLISE DE TENDÊNCIA (40%) ===
        
        # Tendência de longo prazo
        if row['close'] > row['ema_trend']:
            score += 15
            reasons['bullish'].append('Acima EMA50')
        else:
            score -= 15
            reasons['bearish'].append('Abaixo EMA50')
        
        # Cruzamento de EMAs
        if row['ema_cross_up']:
            score += 25
            reasons['bullish'].append('Golden Cross EMA')
        elif row['ema_cross_down']:
            score -= 25
            reasons['bearish'].append('Death Cross EMA')
        elif row['ema_fast'] > row['ema_slow']:
            score += 10
            reasons['bullish'].append('EMA8 > EMA21')
        else:
            score -= 10
            reasons['bearish'].append('EMA8 < EMA21')
        
        # DI+ vs DI-
        if row['di_plus'] > row['di_minus']:
            score += 10
            reasons['bullish'].append('DI+ > DI-')
        else:
            score -= 10
            reasons['bearish'].append('DI- > DI+')
        
        # === MOMENTUM (30%) ===
        
        # RSI
        rsi = row['rsi']
        if rsi < self.rsi_oversold:
            score += 20
            reasons['bullish'].append(f'RSI sobrevendido ({rsi:.1f})')
        elif rsi < 45:
            score += 10
            reasons['bullish'].append(f'RSI baixo ({rsi:.1f})')
        elif rsi > self.rsi_overbought:
            score -= 20
            reasons['bearish'].append(f'RSI sobrecomprado ({rsi:.1f})')
        elif rsi > 55:
            score -= 10
            reasons['bearish'].append(f'RSI alto ({rsi:.1f})')
        
        # MACD
        if row['macd_cross_up']:
            score += 20
            reasons['bullish'].append('MACD Cross Up')
        elif row['macd_cross_down']:
            score -= 20
            reasons['bearish'].append('MACD Cross Down')
        elif row['macd_hist'] > 0:
            score += 5
        else:
            score -= 5
        
        # Stochastic
        stoch_k = row['stoch_k']
        if stoch_k < 20:
            score += 10
            reasons['bullish'].append(f'Stoch sobrevendido ({stoch_k:.1f})')
        elif stoch_k > 80:
            score -= 10
            reasons['bearish'].append(f'Stoch sobrecomprado ({stoch_k:.1f})')
        
        # === VOLATILIDADE (15%) ===
        
        # Posição nas Bandas de Bollinger
        bb_pos = (row['close'] - row['bb_low']) / (row['bb_high'] - row['bb_low']) if row['bb_high'] != row['bb_low'] else 0.5
        if bb_pos < 0.15:
            score += 15
            reasons['bullish'].append('Perto da BB inferior')
        elif bb_pos > 0.85:
            score -= 15
            reasons['bearish'].append('Perto da BB superior')
        
        # === VOLUME (15%) ===
        
        vol_ratio = row['vol_ratio']
        if vol_ratio > 1.5:
            # Volume alto confirma o movimento
            if score > 0:
                score += 10
                reasons['bullish'].append(f'Volume alto ({vol_ratio:.1f}x)')
            elif score < 0:
                score -= 10
                reasons['bearish'].append(f'Volume alto ({vol_ratio:.1f}x)')
        elif vol_ratio < 0.5:
            # Volume baixo enfraquece o sinal
            score *= 0.7
            reasons['filters'].append(f'Volume baixo ({vol_ratio:.1f}x)')
        
        # === CONFIRMAÇÃO MÚLTIPLA ===
        
        # Bonus para múltiplas confirmações
        bullish_count = len(reasons['bullish'])
        bearish_count = len(reasons['bearish'])
        
        if bullish_count >= 4 and score > 0:
            score *= 1.2
        elif bearish_count >= 4 and score < 0:
            score *= 1.2
        
        # Limita score
        score = max(-100, min(100, score))
        
        # Determina sinal
        if score >= 35:
            signal = 'BUY'
        elif score <= -35:
            signal = 'SELL'
        else:
            signal = 'HOLD'
        
        return signal, score, reasons


class AdvancedBacktester:
    """Backtester com estratégia avançada"""
    
    def __init__(self, initial_balance: float = 1000.0, fee: float = 0.001):
        self.initial_balance = initial_balance
        self.fee = fee
        self.strategy = AdvancedStrategy()
    
    def run(self, df: pd.DataFrame,
            stop_loss_atr_mult: float = 1.5,
            take_profit_atr_mult: float = 3.0,
            use_trailing: bool = True,
            trailing_activation: float = 0.02,
            trailing_distance: float = 0.01,
            only_trend_trades: bool = True) -> BacktestMetrics:
        """
        Executa backtest com estratégia avançada
        
        Args:
            stop_loss_atr_mult: Multiplicador ATR para stop loss
            take_profit_atr_mult: Multiplicador ATR para take profit
            use_trailing: Usar trailing stop
            trailing_activation: % de lucro para ativar trailing
            trailing_distance: Distância do trailing
            only_trend_trades: Só operar a favor da tendência
        """
        # Calcula indicadores
        df = self.strategy.calculate_indicators(df)
        df = df.dropna()
        
        if len(df) < 100:
            return self._empty_result()
        
        # Estado
        balance = self.initial_balance
        position = 0.0
        in_position = False
        entry_price = 0.0
        entry_time = None
        entry_idx = 0
        highest_price = 0.0
        stop_loss = 0.0
        take_profit = 0.0
        
        trades: List[TradeResult] = []
        equity_curve = [balance]
        peak_balance = balance
        max_drawdown = 0.0
        
        for i in range(1, len(df)):
            row = df.iloc[i]
            prev_row = df.iloc[i-1]
            current_price = row['close']
            current_time = df.index[i]
            
            # Obtém sinal
            signal, score, reasons = self.strategy.get_signal(row, prev_row)
            
            if not in_position:
                # Verifica entrada
                can_buy = signal == 'BUY'
                
                # Filtro de tendência
                if only_trend_trades and can_buy:
                    if not row['uptrend']:
                        can_buy = False
                
                if can_buy:
                    # Calcula stops baseados em ATR
                    atr = row['atr']
                    atr_pct = row['atr_pct']
                    
                    sl_pct = max(0.01, min(0.05, atr_pct * stop_loss_atr_mult))
                    tp_pct = max(0.02, min(0.10, atr_pct * take_profit_atr_mult))
                    
                    entry_price = current_price
                    entry_time = current_time
                    entry_idx = i
                    highest_price = current_price
                    stop_loss = entry_price * (1 - sl_pct)
                    take_profit = entry_price * (1 + tp_pct)
                    
                    # Executa compra
                    balance *= (1 - self.fee)
                    position = balance / entry_price
                    balance = 0
                    in_position = True
            
            else:
                # Atualiza máxima
                if current_price > highest_price:
                    highest_price = current_price
                
                profit_pct = (current_price / entry_price) - 1
                
                # Trailing stop
                trailing_stop = 0
                if use_trailing and profit_pct >= trailing_activation:
                    trailing_stop = highest_price * (1 - trailing_distance)
                
                # Verifica saída
                exit_reason = None
                
                if current_price <= stop_loss:
                    exit_reason = 'STOP_LOSS'
                elif current_price >= take_profit:
                    exit_reason = 'TAKE_PROFIT'
                elif trailing_stop > 0 and current_price <= trailing_stop:
                    exit_reason = 'TRAILING'
                elif signal == 'SELL':
                    exit_reason = 'SIGNAL'
                
                if exit_reason:
                    # Executa venda
                    balance = position * current_price
                    balance *= (1 - self.fee)
                    
                    final_profit = ((current_price / entry_price) - 1 - (self.fee * 2)) * 100
                    holding_time = i - entry_idx
                    
                    trades.append(TradeResult(
                        entry_time=str(entry_time),
                        exit_time=str(current_time),
                        entry_price=entry_price,
                        exit_price=current_price,
                        profit_pct=final_profit,
                        exit_reason=exit_reason,
                        holding_time=holding_time
                    ))
                    
                    position = 0
                    in_position = False
            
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
            final_profit = ((final_price / entry_price) - 1 - (self.fee * 2)) * 100
            
            trades.append(TradeResult(
                entry_time=str(entry_time),
                exit_time=str(df.index[-1]),
                entry_price=entry_price,
                exit_price=final_price,
                profit_pct=final_profit,
                exit_reason='END',
                holding_time=len(df) - entry_idx
            ))
        
        return self._calculate_metrics(trades, equity_curve, max_drawdown)
    
    def _empty_result(self) -> BacktestMetrics:
        return BacktestMetrics(
            total_return=0, total_trades=0, win_rate=0,
            avg_profit=0, avg_loss=0, max_drawdown=0,
            profit_factor=0, sharpe_ratio=0,
            final_balance=self.initial_balance, trades=[]
        )
    
    def _calculate_metrics(self, trades: List[TradeResult], 
                          equity_curve: List[float],
                          max_drawdown: float) -> BacktestMetrics:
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
        
        # Sharpe Ratio
        returns = np.diff(equity_curve) / np.array(equity_curve[:-1])
        sharpe = np.mean(returns) / np.std(returns) * np.sqrt(252 * 24 * 4) if np.std(returns) > 0 else 0
        
        return BacktestMetrics(
            total_return=total_return,
            total_trades=len(trades),
            win_rate=win_rate,
            avg_profit=avg_profit,
            avg_loss=avg_loss,
            max_drawdown=max_drawdown * 100,
            profit_factor=profit_factor,
            sharpe_ratio=sharpe,
            final_balance=final_balance,
            trades=trades
        )
    
    def analyze_trades(self, result: BacktestMetrics) -> Dict:
        """Analisa trades por tipo de saída"""
        if not result.trades:
            return {}
        
        by_reason = {}
        for t in result.trades:
            reason = t.exit_reason
            if reason not in by_reason:
                by_reason[reason] = {'count': 0, 'total_profit': 0, 'wins': 0}
            by_reason[reason]['count'] += 1
            by_reason[reason]['total_profit'] += t.profit_pct
            if t.profit_pct > 0:
                by_reason[reason]['wins'] += 1
        
        for reason in by_reason:
            data = by_reason[reason]
            data['avg_profit'] = data['total_profit'] / data['count']
            data['win_rate'] = data['wins'] / data['count'] * 100
        
        return by_reason


def load_data(symbol: str = "BTC-USD", days: int = 30, interval: str = "15m") -> pd.DataFrame:
    """Carrega dados"""
    df = yf.download(symbol, period=f"{days}d", interval=interval, progress=False)
    df.columns = [col[0].lower() if isinstance(col, tuple) else col.lower() for col in df.columns]
    return df


def run_advanced_test():
    """Teste da estratégia avançada"""
    print("=" * 70)
    print(" 🚀 BACKTEST AVANÇADO V5 ".center(70))
    print("=" * 70)
    
    # Testa diferentes períodos
    periods = [7, 14, 30]
    
    for days in periods:
        print(f"\n{'─' * 70}")
        print(f" 📊 PERÍODO: {days} DIAS ".center(70))
        print(f"{'─' * 70}")
        
        df = load_data("BTC-USD", days=days, interval="15m")
        print(f"Candles: {len(df)}")
        
        backtester = AdvancedBacktester(initial_balance=1000, fee=0.001)
        
        # Teste com filtro de tendência
        result_trend = backtester.run(df, only_trend_trades=True)
        
        # Teste sem filtro de tendência
        result_all = backtester.run(df, only_trend_trades=False)
        
        print(f"\n📈 COM FILTRO DE TENDÊNCIA:")
        print(f"   Retorno: {result_trend.total_return:+.2f}%")
        print(f"   Trades: {result_trend.total_trades}")
        print(f"   Win Rate: {result_trend.win_rate:.1f}%")
        print(f"   Max DD: {result_trend.max_drawdown:.2f}%")
        print(f"   Profit Factor: {result_trend.profit_factor:.2f}")
        
        print(f"\n📉 SEM FILTRO DE TENDÊNCIA:")
        print(f"   Retorno: {result_all.total_return:+.2f}%")
        print(f"   Trades: {result_all.total_trades}")
        print(f"   Win Rate: {result_all.win_rate:.1f}%")
        print(f"   Max DD: {result_all.max_drawdown:.2f}%")
        print(f"   Profit Factor: {result_all.profit_factor:.2f}")
        
        # Análise por tipo de saída
        if result_trend.trades:
            analysis = backtester.analyze_trades(result_trend)
            print(f"\n📋 ANÁLISE POR TIPO DE SAÍDA (com filtro):")
            for reason, data in analysis.items():
                print(f"   {reason}: {data['count']} trades | "
                      f"Média: {data['avg_profit']:+.2f}% | "
                      f"WR: {data['win_rate']:.0f}%")
    
    print("\n" + "=" * 70)
    print(" 💡 CONCLUSÕES ".center(70))
    print("=" * 70)
    print("""
    1. O filtro de tendência geralmente melhora o win rate
    2. Menos trades, mas mais qualidade
    3. O mercado atual pode estar em fase de consolidação
    4. Ajuste os parâmetros conforme as condições de mercado
    """)
    
    return result_trend


if __name__ == "__main__":
    run_advanced_test()
