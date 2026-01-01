# Análise do Projeto: BOT de Trading V4

## 1. Visão Geral

O projeto `BOT_V4` consiste em um bot de trading automatizado para o mercado de criptomoedas, especificamente focado em operar no par BTC/USDT na exchange Binance. A versão 4 foi refatorada para ser independente de APIs pagas, utilizando uma abordagem multidimensional que combina diversas camadas de análise para tomar decisões de compra e venda. O bot opera exclusivamente no mercado SPOT (à vista) e inclui um modo de teste (`TEST_MODE`) para simulação sem uso de fundos reais.

O sistema centraliza-se em um mecanismo de pontuação ponderado que agrega sinais de diferentes fontes de dados. Uma ordem de compra é acionada ao atingir um limiar de pontuação positiva (+60), e uma ordem de venda ao atingir um limiar negativo (-60), conforme descrito no arquivo `LEIA_ME.md`.

## 2. Estrutura do Projeto

O código-fonte está organizado em módulos que separam as diferentes responsabilidades, desde a coleta de dados até a execução de análises e visualização. A estrutura de diretórios principal, extraída do arquivo `BOT_V4.rar`, é a seguinte:

```
BOT_V4/
├── core/               # Núcleo da análise técnica avançada
│   ├── analyzer.py       # Orquestrador da análise técnica
│   └── data_loader.py    # Carregador de dados (não utilizado no main.py)
├── formations/         # Detecção de formações gráficas
│   ├── chart_formations.py
│   ├── support_resistance.py
│   └── trendlines.py
├── layers/             # Camadas de análise de dados externos
│   ├── macro_ai.py       # Análise macroeconômica com IA
│   ├── onchain.py        # Análise de dados da blockchain
│   └── sentiment.py      # Análise de sentimento de mercado
├── patterns/           # Detecção de padrões de candlestick
│   ├── candlestick_patterns.py
│   └── pattern_definitions.py
├── visualization/      # Geração de gráficos
│   └── chart_plotter.py
├── main.py             # Ponto de entrada principal da aplicação
├── config.py           # Arquivo de configuração principal
├── indicators.py       # Cálculo de indicadores técnicos (RSI, MACD, etc.)
├── requirements.txt    # Lista de dependências Python
├── LEIA_ME.md          # Guia rápido de uso
├── GUIA_CONFIGURACAO.md # Guia detalhado de instalação e configuração
└── test_chart.html     # Arquivo de saída para visualização da análise
```

## 3. Funcionalidades e Camadas de Análise

O bot utiliza um sistema de pontuação ponderado que agrega os resultados de cinco camadas de análise distintas para formar uma decisão de trading. O score final é um valor entre -100 e 100, que é então multiplicado por um "fator de coragem" gerado pela IA.

### 3.1. Camada de Análise Técnica Avançada (Peso: 30%)

Esta camada, orquestrada pelo `core/analyzer.py`, foca na análise da geometria do gráfico.

- **Padrões de Candlestick (`patterns/candlestick_patterns.py`):** Detecta padrões de um ou múltiplos candles, como Martelo, Engolfo, Doji, etc. A detecção é baseada nas definições em `patterns/pattern_definitions.py`.
- **Linhas de Tendência (`formations/trendlines.py`):** Identifica linhas de tendência de alta e baixa, calculando o ângulo e a força da tendência atual.
- **Suporte e Resistência (`formations/support_resistance.py`):** Localiza níveis de preço onde o ativo tende a reverter sua direção.
- **Formações Gráficas (`formations/chart_formations.py`):** Busca por formações clássicas como Topo Duplo, Fundo Duplo e Triângulos.

### 3.2. Camada de Indicadores Técnicos (Peso: 20%)

O arquivo `indicators.py` é responsável por calcular um score de compra e venda com base em um conjunto de indicadores técnicos tradicionais. Cada indicador contribui com uma pontuação específica.

| Indicador | Biblioteca | Propósito | Pontuação Máxima |
| :--- | :--- | :--- | :--- |
| **RSI** | `ta` | Medir sobrecompra/sobrevenda | 20 |
| **MACD** | `ta` | Identificar cruzamentos e momentum | 20 |
| **Bandas de Bollinger** | `ta` | Detectar proximidade a níveis de suporte/resistência dinâmicos | 15 |
| **Volume** | `pandas` | Confirmar força do movimento com base no volume | 15 |
| **Médias Móveis (EMA)** | `ta` | Identificar cruzamentos de médias (curta vs. longa) | 15 |
| **Estocástico** | `ta` | Medir sobrecompra/sobrevenda e cruzamentos | 10 |
| **ATR** | `ta` | Usado para cálculo dinâmico de stop-loss | N/A |

### 3.3. Camada de Sentimento de Mercado (Peso: 25%)

O módulo `layers/sentiment.py` agrega dados de fontes públicas e gratuitas para medir o "humor" do mercado.

- **Fear & Greed Index:** Obtido da API `api.alternative.me`, indica se os investidores estão mais medrosos (oportunidade de compra) ou gananciosos (risco de venda).
- **Google Trends:** Utiliza a biblioteca `pytrends` para medir o interesse de busca pelo termo "Bitcoin", sinalizando euforia ou desinteresse do público.
- **Análise Macro (yfinance):** Monitora o Índice do Dólar (DXY), que possui uma correlação historicamente inversa com o Bitcoin.
- **APIs Legadas (CoinGecko, Alpha Vantage):** O código ainda inclui chamadas a APIs de sentimento social e notícias que eram usadas em versões anteriores.

### 3.4. Camada de Dados On-Chain (Peso: 25%)

Implementada em `layers/onchain.py`, esta camada analisa a saúde da rede Bitcoin.

- **Hashrate:** Busca dados da API pública da `Blockchain.com` para monitorar a taxa de hash da rede. Um hashrate crescente sugere que mais mineradores estão entrando na rede, o que é visto como um sinal de confiança e segurança (bullish).

### 3.5. Camada de Inteligência Artificial Macro (Multiplicador)

O módulo `layers/macro_ai.py` atua como um supervisor de risco. Ele coleta dados macroeconômicos (preço de ouro, petróleo, S&P 500) e os envia, junto com o score técnico, para um modelo de linguagem (IA).

- **IA Local (Ollama):** O bot é configurado por padrão para usar um modelo de IA local (`tinydolphin`) através do Ollama, tornando-o gratuito e privado.
- **OpenAI (Opcional):** Pode ser configurado para usar a API da OpenAI (`gpt-4o-mini`).

A IA avalia o cenário global e retorna um **"multiplicador de coragem"** (de 0.0 a 1.0) e um parecer. Se a IA detectar um risco sistêmico (um "Cisne Negro"), ela pode reduzir o multiplicador para 0, efetivamente vetando a operação, mesmo que os outros indicadores sejam positivos.

## 4. Fluxo de Execução e Lógica Principal

O ponto de entrada da aplicação é o arquivo `main.py`, que define a classe `TradingBot` e orquestra o loop principal de operação.

1.  **Inicialização (`__init__`):**
    *   Carrega as configurações do `config.py`, como o par de moedas (`SYMBOL`), chaves de API e o modo de operação (`TEST_MODE`).
    *   Inicializa o cliente da Binance, configurando-o para o ambiente de produção ou de teste (Testnet).
    *   Verifica o status do sistema para garantir a conexão com a exchange.

2.  **Loop Principal (`run` - não presente, mas implícito no `main.py`):**
    *   O bot opera em um ciclo contínuo, com um intervalo definido em `config.CYCLE_INTERVAL` (padrão de 60 segundos).
    *   **Coleta de Dados (`get_data`):** A cada ciclo, o bot busca os últimos 100 candles de 1 hora para o ativo configurado.
    *   **Análise Multidimensional (`analyze`):** Os dados coletados são passados para o método `analyze`, que invoca todas as camadas de análise (Técnica, Indicadores, Sentimento, On-Chain e IA Macro) e calcula o `final_score` ponderado.
    *   **Execução da Ordem (`execute_trade`):**
        *   O `final_score` é comparado com os limiares de compra (`BUY_THRESHOLD = 60`) e venda (`SELL_THRESHOLD = -60`).
        *   **Cálculo da Quantidade:** A quantidade a ser negociada é calculada dinamicamente com base no saldo disponível em USDT e na confiança do sinal (um score mais alto resulta em uma alocação maior), um mecanismo chamado de "Coragem Proporcional".
        *   **Envio da Ordem:** Se o limiar é atingido e há saldo disponível, o bot envia uma ordem de mercado (`order_market_buy` ou `order_market_sell`).
        *   **Gerenciamento de Posição:** O bot mantém o estado se está ou não em uma posição (`self.in_position`) para decidir entre comprar ou vender.

## 5. Configuração e Dependências

### 5.1. Configuração (`config.py`)

O arquivo `config.py` centraliza todos os parâmetros ajustáveis do bot, permitindo uma personalização sem a necessidade de alterar o código-fonte. As principais configurações incluem:

- **Credenciais de API:** `API_KEY` e `API_SECRET` para a Binance.
- **Modo de Operação:** `TEST_MODE` para alternar entre a conta demo e a real.
- **Parâmetros de Trading:** `SYMBOL`, `QUANTITY`, `BANK_PERCENT` (percentual da banca a usar).
- **Parâmetros de Risco:** `MIN_STOP_LOSS_PERCENT`, `MAX_STOP_LOSS_PERCENT`, `RISK_REWARD_RATIO`.
- **Configurações de Indicadores:** Períodos e limiares para RSI, MACD, etc.
- **Configuração da IA:** Habilitação da IA (`USE_AI_MACRO`), e a escolha entre a IA local (`USE_LOCAL_AI`) ou OpenAI.

### 5.2. Dependências (`requirements.txt`)

O projeto depende de uma série de bibliotecas Python para análise de dados, interação com a API e cálculos técnicos. As principais são:

- `python-binance`: Cliente oficial para a API da Binance.
- `pandas` e `numpy`: Manipulação e análise de dados.
- `ta`: Biblioteca para cálculo de indicadores técnicos.
- `yfinance`: Para obter dados macroeconômicos (S&P 500, DXY).
- `pytrends`: Para acessar dados do Google Trends.
- `plotly` e `mplfinance`: Para a geração do gráfico de visualização.
- `scikit-learn`: Embora listada, seu uso não é evidente no fluxo principal, podendo ser uma dependência de algum submódulo.

## 6. Visualização

Após cada ciclo de análise, o bot gera (ou atualiza) um arquivo HTML chamado `test_chart.html`. Este arquivo contém um gráfico interativo criado com a biblioteca `plotly`, que exibe:

- O gráfico de candles do ativo.
- As linhas de tendência detectadas.
- Os níveis de suporte e resistência.
- Marcadores para os padrões de candlestick identificados.

Isso permite ao usuário auditar visualmente as análises que levaram o bot a tomar uma determinada decisão.

## 7. Conclusão

O BOT_V4 é um sistema de trading algorítmico sofisticado e bem estruturado. Sua arquitetura modular e o uso de múltiplas camadas de análise demonstram um design robusto. A decisão de priorizar fontes de dados gratuitas e a integração com IA local (Ollama) o tornam acessível e privado.

A lógica de pontuação ponderada, combinada com a supervisão de risco por uma IA, representa uma abordagem híbrida interessante, equilibrando a análise quantitativa com uma avaliação qualitativa do cenário macroeconômico. A geração de um relatório visual (`test_chart.html`) é um excelente recurso para depuração e transparência.
