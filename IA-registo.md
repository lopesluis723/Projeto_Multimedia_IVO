# Registo de uso de IA

O enunciado exige, no relatório, uma «Declaração de uso de IA e responsabilidade» com as ferramentas e versões usadas, os prompts e respostas relevantes, onde foram aplicados e uma declaração de responsabilidade. Este ficheiro junta esse material à medida que o trabalho avança.

| Data | Ferramenta e versão | O que foi pedido | O que foi usado no trabalho | Como foi verificado |
|---|---|---|---|---|
| 29/10/2026 | Claude (Opus 5.5) | Plano do projeto por fases | `GUIA-TP2.md` (fases, mensagens, parâmetros) | Revisto pelo grupo; serviu de plano de trabalho |
| até 01/11/2026 | Claude (Opus 5.5) | Underlay do CORE, `ott.py` e `bootstrapper.py` da Fase 1, JSON dos cenários 1 e 2; explicação de conceitos | `etapa1/`, `topologias/` (depois substituída pela `underlay30.xml` do professor) | Testado no CORE pelo grupo (cenários 1 e 2, Estratégias 1 e 2) |
| até 07/11/2026 | Claude (Opus 5.5) | Fase 2: PROVA, métricas, ALERTA e T adaptativo | `etapa2/ott.py` | Testado no CORE pelo grupo (Cenário 2) |
| 09/11/2026 | Claude (Opus 5.5), no Claude Code | «Com base no que já está feito e no enunciado, faz o resto do projeto e faz um passo a passo para replicar no meu computador [...] no Xubuntu CORE» | Pasta `final/` (Fases 3 a 5 integradas com as Fases 1 e 2: rotas, vídeo, janela, CSV, gráficos, cenário 3, `lancar.sh`), `GUIA-PASSO-A-PASSO-XUBUNCORE.md`, este `README.md` atualizado e o rascunho `relatorio/relatorio.tex` | Testado numa bancada fora do CORE (contentor Ubuntu 22.04 com namespaces e `tc netem` a recriar a `underlay30-10ms.xml`): cenários 1, 2 e 3, degradação, robustez e janela de vídeo (ver `README.md`, secção 10). **Falta o grupo testar no CORE.** |

## Decisões em que a IA propôs e o grupo deve confirmar (e saber justificar na defesa)

- Fórmula do custo `atraso médio + 500 ms × perdas` (em vez de `atraso × (1 + perdas)` do plano original): soma, para as perdas contarem mesmo com atrasos perto de 0.
- Histerese de 20% e 2 ms em 3 avaliações seguidas, contadas só quando chega uma PROVA nova.
- Campo `caminho` do ATIVAR com a subárvore inteira (não só o percurso) e exclusão da subárvore na escolha da origem, para evitar ciclos.
- Frame escolhido pelo relógio (`k = hora / 50 ms`), para S1 e S2 enviarem o mesmo frame com o mesmo número de sequência.
- ANUNCIO com `fim: true` e 1,5 s de emissão extra quando um servidor sai com `q`.
- Cliente que fica 2 s sem vídeo marca o servidor como suspeito durante 10 s.
- Sinal `VIVO` a cada 30 s para o bootstrapper (estratégia de abandono).

## Texto proposto para a declaração do relatório

> **Declaração de uso de IA e responsabilidade.** Foi usado o assistente Claude (modelo Opus 5.5, da Anthropic), através da interface web e do Claude Code, para: planear as fases do trabalho; gerar a primeira versão da topologia do CORE, do código do nó overlay (`ott.py`), do bootstrapper, do leitor de vídeo e dos scripts de análise; criar uma bancada de testes fora do CORE; e redigir guias de utilização e um rascunho deste relatório. Os prompts relevantes pediam a implementação das etapas do enunciado sobre o código já existente do grupo e um guia para replicar os testes no XubunCORE. Todo o código foi revisto, testado no CORE e, quando necessário, corrigido pelo grupo; os resultados apresentados na Secção 5 foram obtidos pelo grupo no CORE. Os elementos do grupo declaram assumir total responsabilidade pelo código e pelos conteúdos entregues, e confirmam que compreendem o funcionamento da solução e as decisões de implementação tomadas.

(Ajustar ao que o grupo realmente fizer depois: o que foi alterado, o que foi testado e por quem.)
