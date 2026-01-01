# 🤖 Bot de Trading V3 - Guia Simples

Este é o seu bot original, agora com o sistema de análise técnica avançada integrado.

## 📂 Como usar no PyCharm:

1.  **Configuração**: Abra o arquivo `config.py` e coloque suas chaves da Binance.
2.  **Modo de Teste**: Por padrão, o bot vem com `TEST_MODE = True`. Ele vai simular as ordens sem usar dinheiro real.
3.  **Modo Real**: Quando quiser usar dinheiro real, mude para `TEST_MODE = False` no `config.py`.
4.  **Execução**: Clique com o botão direito no `main.py` e selecione **"Run 'main'"**.

## 📊 O que o bot analisa agora:

- **Candlesticks**: Identifica Martelos, Engolfos, Estrelas Cadentes, etc.
- **Tendência**: Calcula o ângulo exato da tendência (ex: 25 graus de alta).
- **Suporte/Resistência**: Identifica onde o preço costuma bater e voltar.
- **Pontuação**: O bot soma pontos para cada sinal. Se atingir **+60 pontos**, ele compra. Se atingir **-60 pontos**, ele vende.

## 📈 Gráfico Visual:

Sempre que o bot rodar, ele vai atualizar o arquivo **`test_chart.html`**. 
- Abra esse arquivo no seu navegador (Chrome/Edge) para ver o gráfico com todas as marcações de análise que o bot fez.

## ⚠️ Segurança:
- O bot opera apenas no mercado **SPOT**.
- Ele não faz saques.
- Comece sempre no modo `TEST_MODE = True` para ver como ele se comporta.

---
**Bons trades!** 📈🎯
