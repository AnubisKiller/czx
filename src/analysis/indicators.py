"""
Módulo de Indicadores Técnicos Otimizado
Calcula indicadores e gera scores com pesos configuráveis
"""
import pandas as pd
import numpy as np
from ta.trend import EMAIndicator, MACD, ADXIndicator
from ta.momentum import RSIIndicator, StochasticOscillator
from ta.volatility import BollingerBands, AverageTrueRange


class TechnicalIndicators:
    """Calcula todos os indicadores técnicos necessários"""
    
    def __init__(self, df: pd.DataFrame, config=None):
        self.df = df.copy()
        self.config = config
        self.indicators = {}
        
    def calculate_all(self) -> dict:
        """Calcula todos os indicadores e retorna dicionário"""
        self._calculate_ema()
        self._calculate_rsi()
        self._calculate_macd()
        self._calculate_bollinger()
        self._calculate_atr()
        self._calculate_volume()
        self._calculate_adx()
        self._calculate_stochastic()
        return self.indicators
    
    def _calculate_ema(self):
        """EMAs para tendência"""
        fast = self.config.EMA_FAST if self.config else 9
        slow = self.config.EMA_SLOW if self.config else 21
        
        self.df['ema_fast'] = EMAIndicator(close=self.df['close'], window=fast).ema_indicator()
        self.df['ema_slow'] = EMAIndicator(close=self.df['close'], window=slow).ema_indicator()
        
        self.indicators['ema_fast'] = self.df['ema_fast'].iloc[-1]
        self.indicators['ema_slow'] = self.df['ema_slow'].iloc[-1]
        self.indicators['ema_cross'] = self._detect_ema_cross()
        self.indicators['ema_trend'] = 'BULLISH' if self.indicators['ema_fast'] > self.indicators['ema_slow'] else 'BEARISH'
        
    def _detect_ema_cross(self) -> str:
        """Detecta cruzamento de EMAs"""
        if len(self.df) < 2:
            return 'NONE'
        
        curr_fast = self.df['ema_fast'].iloc[-1]
        curr_slow = self.df['ema_slow'].iloc[-1]
        prev_fast = self.df['ema_fast'].iloc[-2]
        prev_slow = self.df['ema_slow'].iloc[-2]
        
        if curr_fast > curr_slow and prev_fast <= prev_slow:
            return 'GOLDEN_CROSS'  # Cruzamento de alta
        elif curr_fast < curr_slow and prev_fast >= prev_slow:
            return 'DEATH_CROSS'   # Cruzamento de baixa
        return 'NONE'
    
    def _calculate_rsi(self):
        """RSI para momentum"""
        period = self.config.RSI_PERIOD if self.config else 14
        rsi = RSIIndicator(close=self.df['close'], window=period).rsi()
        
        self.indicators['rsi'] = rsi.iloc[-1]
        self.indicators['rsi_prev'] = rsi.iloc[-2] if len(rsi) > 1 else rsi.iloc[-1]
        
        # Detecta divergências
        self.indicators['rsi_divergence'] = self._detect_rsi_divergence(rsi)
        
    def _detect_rsi_divergence(self, rsi: pd.Series) -> str:
        """Detecta divergências de RSI"""
        if len(self.df) < 10:
            return 'NONE'
        
        # Últimos 10 candles
        prices = self.df['close'].iloc[-10:]
        rsi_vals = rsi.iloc[-10:]
        
        # Divergência de alta: preço faz mínima mais baixa, RSI faz mínima mais alta
        if prices.iloc[-1] < prices.iloc[0] and rsi_vals.iloc[-1] > rsi_vals.iloc[0]:
            return 'BULLISH'
        # Divergência de baixa: preço faz máxima mais alta, RSI faz máxima mais baixa
        elif prices.iloc[-1] > prices.iloc[0] and rsi_vals.iloc[-1] < rsi_vals.iloc[0]:
            return 'BEARISH'
        return 'NONE'
    
    def _calculate_macd(self):
        """MACD para momentum"""
        macd = MACD(close=self.df['close'])
        
        self.indicators['macd_line'] = macd.macd().iloc[-1]
        self.indicators['macd_signal'] = macd.macd_signal().iloc[-1]
        self.indicators['macd_hist'] = macd.macd_diff().iloc[-1]
        self.indicators['macd_hist_prev'] = macd.macd_diff().iloc[-2] if len(macd.macd_diff()) > 1 else 0
        
        # Detecta cruzamento MACD
        if self.indicators['macd_hist'] > 0 and self.indicators['macd_hist_prev'] <= 0:
            self.indicators['macd_cross'] = 'BULLISH'
        elif self.indicators['macd_hist'] < 0 and self.indicators['macd_hist_prev'] >= 0:
            self.indicators['macd_cross'] = 'BEARISH'
        else:
            self.indicators['macd_cross'] = 'NONE'
    
    def _calculate_bollinger(self):
        """Bandas de Bollinger para volatilidade"""
        period = self.config.BB_PERIOD if self.config else 20
        std = self.config.BB_STD_DEV if self.config else 2
        
        bb = BollingerBands(close=self.df['close'], window=period, window_dev=std)
        
        self.indicators['bb_high'] = bb.bollinger_hband().iloc[-1]
        self.indicators['bb_low'] = bb.bollinger_lband().iloc[-1]
        self.indicators['bb_mid'] = bb.bollinger_mavg().iloc[-1]
        self.indicators['bb_width'] = (self.indicators['bb_high'] - self.indicators['bb_low']) / self.indicators['bb_mid']
        
        current_price = self.df['close'].iloc[-1]
        self.indicators['bb_position'] = (current_price - self.indicators['bb_low']) / (self.indicators['bb_high'] - self.indicators['bb_low'])
    
    def _calculate_atr(self):
        """ATR para volatilidade e gestão de risco"""
        period = self.config.ATR_PERIOD if self.config else 14
        
        atr = AverageTrueRange(high=self.df['high'], low=self.df['low'], close=self.df['close'], window=period)
        
        self.indicators['atr'] = atr.average_true_range().iloc[-1]
        self.indicators['atr_percent'] = self.indicators['atr'] / self.df['close'].iloc[-1]
        
        # ATR médio para comparação
        atr_series = atr.average_true_range()
        self.indicators['atr_avg'] = atr_series.mean()
        self.indicators['atr_ratio'] = self.indicators['atr'] / self.indicators['atr_avg'] if self.indicators['atr_avg'] > 0 else 1
    
    def _calculate_volume(self):
        """Análise de volume"""
        period = self.config.VOLUME_PERIOD if self.config else 20
        
        vol_avg = self.df['volume'].rolling(window=period).mean().iloc[-1]
        current_vol = self.df['volume'].iloc[-1]
        
        self.indicators['volume'] = current_vol
        self.indicators['volume_avg'] = vol_avg
        self.indicators['volume_ratio'] = current_vol / vol_avg if vol_avg > 0 else 1
        
        # Volume trend (últimos 5 candles)
        recent_vol = self.df['volume'].iloc[-5:]
        self.indicators['volume_trend'] = 'INCREASING' if recent_vol.iloc[-1] > recent_vol.iloc[0] else 'DECREASING'
    
    def _calculate_adx(self):
        """ADX para força da tendência"""
        adx = ADXIndicator(high=self.df['high'], low=self.df['low'], close=self.df['close'], window=14)
        
        self.indicators['adx'] = adx.adx().iloc[-1]
        self.indicators['di_plus'] = adx.adx_pos().iloc[-1]
        self.indicators['di_minus'] = adx.adx_neg().iloc[-1]
        
        # Força da tendência
        if self.indicators['adx'] > 25:
            self.indicators['trend_strength'] = 'STRONG'
        elif self.indicators['adx'] > 20:
            self.indicators['trend_strength'] = 'MODERATE'
        else:
            self.indicators['trend_strength'] = 'WEAK'
    
    def _calculate_stochastic(self):
        """Stochastic para momentum"""
        stoch = StochasticOscillator(high=self.df['high'], low=self.df['low'], close=self.df['close'])
        
        self.indicators['stoch_k'] = stoch.stoch().iloc[-1]
        self.indicators['stoch_d'] = stoch.stoch_signal().iloc[-1]


class SignalGenerator:
    """Gera sinais de trading baseados nos indicadores"""
    
    def __init__(self, indicators: dict, config=None):
        self.ind = indicators
        self.config = config
        self.weights = config.WEIGHTS if config else {
            'trend': 0.30,
            'momentum': 0.25,
            'volatility': 0.15,
            'volume': 0.15,
            'patterns': 0.15
        }
    
    def calculate_score(self) -> dict:
        """Calcula score final de -100 a +100"""
        scores = {
            'trend': self._score_trend(),
            'momentum': self._score_momentum(),
            'volatility': self._score_volatility(),
            'volume': self._score_volume()
        }
        
        # Score ponderado
        final_score = sum(scores[k] * self.weights[k] for k in scores)
        
        # Ajusta para padrões (se disponível)
        pattern_score = scores.get('patterns', 0)
        final_score += pattern_score * self.weights.get('patterns', 0.15)
        
        return {
            'final_score': max(-100, min(100, final_score)),
            'components': scores,
            'signal': self._get_signal(final_score),
            'confidence': abs(final_score) / 100
        }
    
    def _score_trend(self) -> float:
        """Score de tendência (-100 a +100)"""
        score = 0
        
        # EMA trend
        if self.ind.get('ema_trend') == 'BULLISH':
            score += 30
        else:
            score -= 30
        
        # EMA cross
        cross = self.ind.get('ema_cross', 'NONE')
        if cross == 'GOLDEN_CROSS':
            score += 40
        elif cross == 'DEATH_CROSS':
            score -= 40
        
        # ADX (força da tendência)
        adx = self.ind.get('adx', 20)
        if adx > 25:
            # Tendência forte - amplifica o sinal
            score *= 1.3
        elif adx < 20:
            # Tendência fraca - reduz o sinal
            score *= 0.7
        
        # DI+ vs DI-
        di_plus = self.ind.get('di_plus', 0)
        di_minus = self.ind.get('di_minus', 0)
        if di_plus > di_minus:
            score += 10
        else:
            score -= 10
        
        return max(-100, min(100, score))
    
    def _score_momentum(self) -> float:
        """Score de momentum (-100 a +100)"""
        score = 0
        
        # RSI
        rsi = self.ind.get('rsi', 50)
        if rsi < 30:
            score += 40  # Sobrevendido - sinal de compra
        elif rsi < 40:
            score += 20
        elif rsi > 70:
            score -= 40  # Sobrecomprado - sinal de venda
        elif rsi > 60:
            score -= 20
        
        # Divergência RSI
        div = self.ind.get('rsi_divergence', 'NONE')
        if div == 'BULLISH':
            score += 25
        elif div == 'BEARISH':
            score -= 25
        
        # MACD
        macd_cross = self.ind.get('macd_cross', 'NONE')
        if macd_cross == 'BULLISH':
            score += 30
        elif macd_cross == 'BEARISH':
            score -= 30
        
        # MACD histogram trend
        hist = self.ind.get('macd_hist', 0)
        hist_prev = self.ind.get('macd_hist_prev', 0)
        if hist > hist_prev:
            score += 10
        else:
            score -= 10
        
        # Stochastic
        stoch_k = self.ind.get('stoch_k', 50)
        if stoch_k < 20:
            score += 15
        elif stoch_k > 80:
            score -= 15
        
        return max(-100, min(100, score))
    
    def _score_volatility(self) -> float:
        """Score de volatilidade (-100 a +100)"""
        score = 0
        
        # Posição nas Bandas de Bollinger
        bb_pos = self.ind.get('bb_position', 0.5)
        if bb_pos < 0.1:
            score += 40  # Perto da banda inferior - possível reversão de alta
        elif bb_pos < 0.3:
            score += 20
        elif bb_pos > 0.9:
            score -= 40  # Perto da banda superior - possível reversão de baixa
        elif bb_pos > 0.7:
            score -= 20
        
        # ATR ratio (volatilidade relativa)
        atr_ratio = self.ind.get('atr_ratio', 1)
        if atr_ratio < 0.5:
            # Volatilidade muito baixa - mercado parado
            score *= 0.5
        elif atr_ratio > 2:
            # Volatilidade muito alta - cuidado
            score *= 0.7
        
        return max(-100, min(100, score))
    
    def _score_volume(self) -> float:
        """Score de volume (-100 a +100)"""
        score = 0
        
        vol_ratio = self.ind.get('volume_ratio', 1)
        vol_trend = self.ind.get('volume_trend', 'STABLE')
        
        # Volume acima da média confirma movimento
        if vol_ratio > 1.5:
            score += 30
        elif vol_ratio > 1.2:
            score += 15
        elif vol_ratio < 0.5:
            score -= 20  # Volume baixo - sinal fraco
        
        # Tendência de volume
        if vol_trend == 'INCREASING':
            score += 15
        else:
            score -= 10
        
        return max(-100, min(100, score))
    
    def _get_signal(self, score: float) -> str:
        """Converte score em sinal"""
        buy_threshold = self.config.BUY_THRESHOLD if self.config else 35
        sell_threshold = self.config.SELL_THRESHOLD if self.config else -35
        
        if score >= buy_threshold:
            return 'BUY'
        elif score <= sell_threshold:
            return 'SELL'
        return 'HOLD'
    
    def check_market_conditions(self) -> dict:
        """Verifica condições de mercado para filtrar trades"""
        conditions = {
            'volume_ok': True,
            'volatility_ok': True,
            'trend_ok': True,
            'can_trade': True,
            'warnings': []
        }
        
        # Filtro de volume
        vol_ratio = self.ind.get('volume_ratio', 1)
        min_vol = self.config.MIN_VOLUME_RATIO if self.config else 0.8
        if vol_ratio < min_vol:
            conditions['volume_ok'] = False
            conditions['warnings'].append(f'Volume baixo: {vol_ratio:.2f}x média')
        
        # Filtro de volatilidade
        atr_ratio = self.ind.get('atr_ratio', 1)
        min_atr = self.config.MIN_ATR_RATIO if self.config else 0.5
        max_atr = self.config.MAX_ATR_RATIO if self.config else 3.0
        
        if atr_ratio < min_atr:
            conditions['volatility_ok'] = False
            conditions['warnings'].append(f'Volatilidade muito baixa: {atr_ratio:.2f}x média')
        elif atr_ratio > max_atr:
            conditions['volatility_ok'] = False
            conditions['warnings'].append(f'Volatilidade muito alta: {atr_ratio:.2f}x média')
        
        # Filtro de tendência
        adx = self.ind.get('adx', 20)
        if adx < 15:
            conditions['trend_ok'] = False
            conditions['warnings'].append(f'Tendência muito fraca: ADX={adx:.1f}')
        
        # Decisão final
        conditions['can_trade'] = conditions['volume_ok'] and conditions['volatility_ok']
        
        return conditions
