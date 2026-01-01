#!/usr/bin/env python3
"""
Script de Backtest Rápido
Testa a estratégia otimizada com dados do Yahoo Finance
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
import numpy as np

# Importa módulos do bot
import config
from analysis.indicators import TechnicalIndicators, SignalGenerator
from strategies.risk_manager import RiskManager
from backtest.backtester import Backtester, DataLoader


def run_comparison_backtest():
    """Compara estratégia antiga vs nova"""
    print("=" * 60)
    print(" 📊 COMPARAÇÃO DE ESTRATÉGIAS ".center(60))
    print("=" * 60)
    
    # Carrega dados
    print("\n⏳ Carregando dados de 14 dias...")
    df = DataLoader.from_yfinance("BTC-USD", days=14, interval="15m")
    print(f"✅ {len(df)} candles carregados\n")
    
    # Estratégia ANTIGA (thresholds altos, risco fixo)
    print("-" * 60)
    print("🔴 ESTRATÉGIA ANTIGA (V4)")
    print("-" * 60)
    
    backtester_old = Backtester(config, initial_balance=1000, fee=0.001)
    result_old = backtester_old.run(
        df, 
        buy_threshold=40, 
        sell_threshold=-40,
        use_dynamic_risk=False
    )
    
    print(f"  Retorno: {result_old.total_return:+.2f}%")
    print(f"  Trades: {result_old.total_trades}")
    print(f"  Win Rate: {result_old.win_rate:.1f}%")
    print(f"  Max Drawdown: {result_old.max_drawdown:.2f}%")
    print(f"  Profit Factor: {result_old.profit_factor:.2f}")
    
    # Estratégia NOVA (thresholds otimizados, risco dinâmico)
    print("\n" + "-" * 60)
    print("🟢 ESTRATÉGIA NOVA (V5 Otimizada)")
    print("-" * 60)
    
    backtester_new = Backtester(config, initial_balance=1000, fee=0.001)
    result_new = backtester_new.run(
        df, 
        buy_threshold=35, 
        sell_threshold=-35,
        use_dynamic_risk=True
    )
    
    print(f"  Retorno: {result_new.total_return:+.2f}%")
    print(f"  Trades: {result_new.total_trades}")
    print(f"  Win Rate: {result_new.win_rate:.1f}%")
    print(f"  Max Drawdown: {result_new.max_drawdown:.2f}%")
    print(f"  Profit Factor: {result_new.profit_factor:.2f}")
    
    # Comparação
    print("\n" + "=" * 60)
    print(" 📈 COMPARAÇÃO ".center(60))
    print("=" * 60)
    
    diff_return = result_new.total_return - result_old.total_return
    diff_trades = result_new.total_trades - result_old.total_trades
    diff_winrate = result_new.win_rate - result_old.win_rate
    
    print(f"  Diferença de Retorno: {diff_return:+.2f}%")
    print(f"  Diferença de Trades: {diff_trades:+d}")
    print(f"  Diferença de Win Rate: {diff_winrate:+.1f}%")
    
    if diff_return > 0:
        print("\n  🚀 ESTRATÉGIA NOVA É SUPERIOR!")
    elif diff_return < 0:
        print("\n  ⚠️ Estratégia antiga teve melhor retorno neste período")
    else:
        print("\n  ⚖️ Estratégias com retorno similar")
    
    print("=" * 60)
    
    return result_old, result_new


def run_optimization():
    """Otimiza parâmetros da estratégia"""
    print("\n" + "=" * 60)
    print(" 🎯 OTIMIZAÇÃO DE PARÂMETROS ".center(60))
    print("=" * 60)
    
    print("\n⏳ Carregando dados de 14 dias...")
    df = DataLoader.from_yfinance("BTC-USD", days=14, interval="15m")
    
    print("⏳ Testando combinações de parâmetros...\n")
    
    backtester = Backtester(config, initial_balance=1000, fee=0.001)
    
    best_result = None
    best_params = {}
    all_results = []
    
    # Testa diferentes combinações
    for buy_th in range(25, 51, 5):
        for sell_th in range(-50, -24, 5):
            result = backtester.run(df, buy_threshold=buy_th, sell_threshold=sell_th)
            
            # Score combinado: retorno * win_rate / drawdown
            score = result.total_return * (result.win_rate / 100) / max(result.max_drawdown, 1)
            
            all_results.append({
                'buy': buy_th,
                'sell': sell_th,
                'return': result.total_return,
                'trades': result.total_trades,
                'win_rate': result.win_rate,
                'drawdown': result.max_drawdown,
                'score': score
            })
            
            if best_result is None or score > best_result:
                best_result = score
                best_params = {
                    'buy_threshold': buy_th,
                    'sell_threshold': sell_th,
                    'result': result
                }
    
    # Mostra top 5 resultados
    sorted_results = sorted(all_results, key=lambda x: x['score'], reverse=True)[:5]
    
    print("TOP 5 CONFIGURAÇÕES:")
    print("-" * 60)
    for i, r in enumerate(sorted_results, 1):
        print(f"  {i}. Buy={r['buy']:+d} Sell={r['sell']:+d} | "
              f"Ret={r['return']:+.2f}% | WR={r['win_rate']:.0f}% | "
              f"DD={r['drawdown']:.1f}%")
    
    print("\n" + "=" * 60)
    print(" 🏆 MELHOR CONFIGURAÇÃO ".center(60))
    print("=" * 60)
    print(f"  Buy Threshold: {best_params['buy_threshold']}")
    print(f"  Sell Threshold: {best_params['sell_threshold']}")
    print(f"  Retorno: {best_params['result'].total_return:+.2f}%")
    print(f"  Trades: {best_params['result'].total_trades}")
    print(f"  Win Rate: {best_params['result'].win_rate:.1f}%")
    print(f"  Max Drawdown: {best_params['result'].max_drawdown:.2f}%")
    print("=" * 60)
    
    return best_params


def run_detailed_backtest(days: int = 7):
    """Executa backtest detalhado"""
    print("\n" + "=" * 60)
    print(f" 📊 BACKTEST DETALHADO ({days} DIAS) ".center(60))
    print("=" * 60)
    
    print("\n⏳ Carregando dados...")
    df = DataLoader.from_yfinance("BTC-USD", days=days, interval="15m")
    print(f"✅ {len(df)} candles carregados")
    
    backtester = Backtester(config, initial_balance=1000, fee=0.001)
    result = backtester.run(df, buy_threshold=35, sell_threshold=-35, use_dynamic_risk=True)
    
    report = backtester.format_report(result, "BTCUSDT", days)
    print(report)
    
    # Análise de trades
    if result.trades:
        print("\n" + "-" * 60)
        print(" ÚLTIMOS 10 TRADES ".center(60))
        print("-" * 60)
        
        for trade in result.trades[-10:]:
            emoji = "📈" if trade.profit_percent > 0 else "📉"
            print(f"  {emoji} {trade.exit_reason:15} | "
                  f"Entry: ${trade.entry_price:,.0f} | "
                  f"Exit: ${trade.exit_price:,.0f} | "
                  f"P/L: {trade.profit_percent:+.2f}%")
    
    return result


if __name__ == "__main__":
    print("\n" + "🤖 BOT TRADING V5 - SISTEMA DE BACKTEST ".center(60, "="))
    print()
    
    # Menu
    print("Escolha uma opção:")
    print("  [1] Comparar estratégias (antiga vs nova)")
    print("  [2] Otimizar parâmetros")
    print("  [3] Backtest detalhado (7 dias)")
    print("  [4] Backtest detalhado (14 dias)")
    print("  [5] Executar todos os testes")
    print()
    
    try:
        choice = input("Opção (1-5): ").strip()
    except:
        choice = "5"  # Default para execução automática
    
    if choice == "1":
        run_comparison_backtest()
    elif choice == "2":
        run_optimization()
    elif choice == "3":
        run_detailed_backtest(7)
    elif choice == "4":
        run_detailed_backtest(14)
    else:
        # Executa todos
        run_comparison_backtest()
        run_optimization()
        run_detailed_backtest(7)
