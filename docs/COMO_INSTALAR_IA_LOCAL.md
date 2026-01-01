# Guia: Como Rodar a IA Localmente (Grátis e Ilimitado)

Para que o seu bot tenha um "Cérebro" sem pagar nada e sem limites de API, vamos usar o **Ollama**.

### Passo 1: Instalar o Ollama
1. Baixe o Ollama em: [https://ollama.com/download](https://ollama.com/download)
2. Instale no seu Windows/Mac/Linux.

### Passo 2: Baixar o Modelo de IA
Abra o seu terminal (CMD ou PowerShell) e digite:
```bash
ollama run llama3
```
*Isso vai baixar o modelo Llama 3 da Meta (cerca de 4.7GB). Assim que terminar, você já pode fechar o terminal.*

### Passo 3: Configurar o Bot
No arquivo `config.py` do seu bot, certifique-se de que estas linhas estão assim:
```python
USE_LOCAL_AI = True
LOCAL_AI_URL = "http://localhost:11434/v1"
LOCAL_AI_MODEL = "llama3"
```

### Passo 4: Rodar o Bot
Agora, sempre que você abrir o Ollama no seu computador, o bot conseguirá "conversar" com ele localmente para decidir os trades, sem gastar 1 centavo de API!

---
**Dica**: Se o seu computador for muito potente, você pode usar modelos maiores como `ollama run gemma2`. Se for mais simples, use `ollama run phi3`. Basta mudar o nome no `config.py`.
