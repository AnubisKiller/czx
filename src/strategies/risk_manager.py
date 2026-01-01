"""
Gestão de Risco Dinâmica
Calcula stop loss, take profit e trailing stop baseados em ATR
"""
import numpy as np
from dataclasses import dataclass
from typing import Optional


@dataclass
class RiskParameters:
    """Parâmetros de risco para uma posição"""
    stop_loss_price: float
    take_profit_price: float
    stop_loss_percent: float
    take_profit_percent: float
    position_size: float
    risk_amount: float
    reward_amount: float
    risk_reward_ratio: float


class RiskManager:
    """Gerencia risco de forma dinâmica baseado em ATR"""
    
    def __init__(self, config=None):
        self.config = config
        
        # Parâmetros padrão
        self.atr_stop_mult = config.ATR_STOP_MULTIPLIER if config else 1.5
        self.atr_profit_mult = config.ATR_PROFIT_MULTIPLIER if config else 3.0
        
        self.max_stop = config.MAX_STOP_LOSS if config else 0.05
        self.min_stop = config.MIN_STOP_LOSS if config else 0.01
        self.max_profit = config.MAX_TAKE_PROFIT if config else 0.10
        self.min_profit = config.MIN_TAKE_PROFIT if config else 0.02
        
        # Trailing stop
        self.use_trailing = config.USE_TRAILING_STOP if config else True
        self.trailing_activation = config.TRAILING_STOP_ACTIVATION if config else 0.015
        self.trailing_distance = config.TRAILING_STOP_DISTANCE if config else 0.008
        
        # Estado do trailing stop
        self.trailing_stop_price = None
        self.highest_price = None
        
    def calculate_risk_params(self, entry_price: float, atr: float, 
                              balance: float, risk_percent: float = 0.02) -> RiskParameters:
        """
        Calcula parâmetros de risco baseados em ATR
        
        Args:
            entry_price: Preço de entrada
            atr: Average True Range atual
            balance: Saldo disponível
            risk_percent: Percentual do saldo a arriscar (default 2%)
        """
        # Calcula stop loss baseado em ATR
        stop_distance = atr * self.atr_stop_mult
        stop_percent = stop_distance / entry_price
        
        # Aplica limites
        stop_percent = max(self.min_stop, min(self.max_stop, stop_percent))
        stop_loss_price = entry_price * (1 - stop_percent)
        
        # Calcula take profit baseado em ATR
        profit_distance = atr * self.atr_profit_mult
        profit_percent = profit_distance / entry_price
        
        # Aplica limites
        profit_percent = max(self.min_profit, min(self.max_profit, profit_percent))
        take_profit_price = entry_price * (1 + profit_percent)
        
        # Calcula tamanho da posição baseado no risco
        risk_amount = balance * risk_percent
        position_size = risk_amount / (entry_price * stop_percent)
        
        # Limita ao saldo disponível
        max_position = balance / entry_price
        position_size = min(position_size, max_position)
        
        # Calcula valores de risco e recompensa
        actual_risk = position_size * entry_price * stop_percent
        actual_reward = position_size * entry_price * profit_percent
        
        return RiskParameters(
            stop_loss_price=stop_loss_price,
            take_profit_price=take_profit_price,
            stop_loss_percent=stop_percent,
            take_profit_percent=profit_percent,
            position_size=position_size,
            risk_amount=actual_risk,
            reward_amount=actual_reward,
            risk_reward_ratio=profit_percent / stop_percent if stop_percent > 0 else 0
        )
    
    def init_trailing_stop(self, entry_price: float):
        """Inicializa trailing stop para nova posição"""
        self.highest_price = entry_price
        self.trailing_stop_price = None
        
    def update_trailing_stop(self, current_price: float, entry_price: float) -> Optional[float]:
        """
        Atualiza trailing stop baseado no preço atual
        
        Returns:
            Preço do trailing stop se ativado, None caso contrário
        """
        if not self.use_trailing:
            return None
        
        # Calcula lucro atual
        profit_percent = (current_price / entry_price) - 1
        
        # Verifica se atingiu ativação
        if profit_percent >= self.trailing_activation:
            # Atualiza máxima
            if current_price > self.highest_price:
                self.highest_price = current_price
                # Atualiza trailing stop
                self.trailing_stop_price = self.highest_price * (1 - self.trailing_distance)
            
            return self.trailing_stop_price
        
        return None
    
    def should_exit(self, current_price: float, entry_price: float, 
                    stop_loss: float, take_profit: float) -> dict:
        """
        Verifica se deve sair da posição
        
        Returns:
            Dict com 'exit': bool, 'reason': str, 'profit_percent': float
        """
        profit_percent = (current_price / entry_price) - 1
        
        # Verifica stop loss
        if current_price <= stop_loss:
            return {
                'exit': True,
                'reason': 'STOP_LOSS',
                'profit_percent': profit_percent * 100
            }
        
        # Verifica take profit
        if current_price >= take_profit:
            return {
                'exit': True,
                'reason': 'TAKE_PROFIT',
                'profit_percent': profit_percent * 100
            }
        
        # Verifica trailing stop
        trailing = self.update_trailing_stop(current_price, entry_price)
        if trailing and current_price <= trailing:
            return {
                'exit': True,
                'reason': 'TRAILING_STOP',
                'profit_percent': profit_percent * 100
            }
        
        return {
            'exit': False,
            'reason': None,
            'profit_percent': profit_percent * 100
        }
    
    def calculate_position_size(self, balance: float, entry_price: float, 
                                stop_loss_percent: float, risk_percent: float = 0.02) -> float:
        """
        Calcula tamanho da posição baseado no risco
        
        Args:
            balance: Saldo disponível
            entry_price: Preço de entrada
            stop_loss_percent: Percentual de stop loss
            risk_percent: Percentual do saldo a arriscar
        """
        risk_amount = balance * risk_percent
        position_value = risk_amount / stop_loss_percent
        position_size = position_value / entry_price
        
        # Limita ao saldo disponível
        max_position = balance / entry_price
        return min(position_size, max_position)
    
    def adjust_for_volatility(self, base_stop: float, base_profit: float, 
                              atr_ratio: float) -> tuple:
        """
        Ajusta stop e profit baseado na volatilidade relativa
        
        Args:
            base_stop: Stop loss base
            base_profit: Take profit base
            atr_ratio: ATR atual / ATR médio
        """
        # Em alta volatilidade, aumenta stops
        if atr_ratio > 1.5:
            multiplier = min(1.5, atr_ratio)
            adjusted_stop = base_stop * multiplier
            adjusted_profit = base_profit * multiplier
        # Em baixa volatilidade, reduz stops
        elif atr_ratio < 0.7:
            multiplier = max(0.7, atr_ratio)
            adjusted_stop = base_stop * multiplier
            adjusted_profit = base_profit * multiplier
        else:
            adjusted_stop = base_stop
            adjusted_profit = base_profit
        
        # Aplica limites
        adjusted_stop = max(self.min_stop, min(self.max_stop, adjusted_stop))
        adjusted_profit = max(self.min_profit, min(self.max_profit, adjusted_profit))
        
        return adjusted_stop, adjusted_profit


class PositionTracker:
    """Rastreia posições abertas e seu estado"""
    
    def __init__(self):
        self.positions = {}
        
    def open_position(self, symbol: str, entry_price: float, quantity: float,
                      stop_loss: float, take_profit: float, risk_params: RiskParameters = None):
        """Registra nova posição"""
        self.positions[symbol] = {
            'entry_price': entry_price,
            'quantity': quantity,
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'highest_price': entry_price,
            'trailing_stop': None,
            'risk_params': risk_params,
            'unrealized_pnl': 0
        }
        
    def update_position(self, symbol: str, current_price: float):
        """Atualiza estado da posição"""
        if symbol not in self.positions:
            return None
        
        pos = self.positions[symbol]
        
        # Atualiza máxima
        if current_price > pos['highest_price']:
            pos['highest_price'] = current_price
        
        # Calcula PnL não realizado
        pos['unrealized_pnl'] = ((current_price / pos['entry_price']) - 1) * 100
        
        return pos
    
    def close_position(self, symbol: str, exit_price: float) -> dict:
        """Fecha posição e retorna resultado"""
        if symbol not in self.positions:
            return None
        
        pos = self.positions.pop(symbol)
        
        profit_percent = ((exit_price / pos['entry_price']) - 1) * 100
        profit_value = pos['quantity'] * (exit_price - pos['entry_price'])
        
        return {
            'entry_price': pos['entry_price'],
            'exit_price': exit_price,
            'quantity': pos['quantity'],
            'profit_percent': profit_percent,
            'profit_value': profit_value
        }
    
    def get_position(self, symbol: str) -> dict:
        """Retorna posição atual"""
        return self.positions.get(symbol)
    
    def has_position(self, symbol: str) -> bool:
        """Verifica se tem posição aberta"""
        return symbol in self.positions
