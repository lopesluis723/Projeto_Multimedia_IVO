/!\ | IMPORTANTE 
----------------------------------------------------------------------
Link Para Passo a Passo 
              
https://claude.ai/artifact/EE9g7aFeF7GXiXXS9nRWNb

----------------------------------------------------------------------

# TP2 SPM (serviço OTT com overlay no CORE): ponto da situação

Atualizado a 9 de novembro de 2026. A versão anterior deste texto (1 de novembro, feita pelo Luís) descrevia as Fases 0 e 1; esta acrescenta as Fases 2 a 5.

Este texto resume o que está feito, como está feito e o que falta. Serve para o grupo perceber o estado do trabalho e também pode ser dado a uma IA como contexto para continuar. **Para pôr tudo a correr no XubunCORE, segue o [GUIA-PASSO-A-PASSO-XUBUNCORE.md](GUIA-PASSO-A-PASSO-XUBUNCORE.md).**

---

## 1. Resumo rápido

| Fase | Estado |
|---|---|
| 0 · Preparar | ✅ Concluída |
| 1 · Overlay (Etapa 1) | ✅ Concluída e testada no CORE (cenários 1 e 2) |
| 2 · Monitorização (Etapa 2) | ✅ Concluída: PROVA, média, variação, perdas por vizinho, custo, ALERTA, T adaptativo, CSV |
| 3 · Rotas (Etapa 3) | ✅ Concluída: ANUNCIO, tabela de rotas, ATIVAR/DESATIVAR, estado suave, histerese, make-before-break |
| 4 · Vídeo (Etapa 4) | ✅ Concluída: RTP pela árvore, replicação, janela no cliente, troca de servidor sem cortes |
| 5 · Testes (Etapa 5) | ✅ Código e scripts prontos e testados numa bancada fora do CORE (secção 10). **Falta repetir no CORE** e guardar os resultados para o relatório |
| Relatório | 📝 Rascunho em `relatorio/relatorio.tex` (LNCS), com `% TODO` onde entram os resultados medidos no CORE |

- A versão final do código está toda na pasta **`final/`**. As pastas `etapa0/`, `etapa1/` e `etapa2/` ficam como histórico (versões dos checkpoints).
- **Próximos passos:** correr os 3 cenários e o teste de degradação no CORE (guia, secções 7 a 12), tirar prints e gráficos, completar o relatório e preparar os slides do checkpoint 2 (26 nov).

---

## 2. Decisões técnicas

| Decisão | Escolha | Porquê |
|---|---|---|
| Linguagem | Python 3 (compatível com 3.10, a versão da VM) | O código de apoio do vídeo (ProgEx) está em Python |
| Transporte no overlay | **UDP, porta 6000** | Tempo real: mais vale perder um pacote do que esperar por ele |
| Transporte no registo | **TCP, porta 5000** | A lista de vizinhos tem de chegar de certeza e só é pedida uma vez |
| Construção do overlay | **Estratégia 2 (bootstrapper)**, com a Estratégia 1 (manual, `--config`) também disponível | É o que o enunciado sugere (`ott <bootstrapper>`) |
| Abandono | `SAIDA` ao sair com `q`; sinal `VIVO` a cada 30 s; o bootstrapper marca «sem sinal» ao fim de 90 s. Os vizinhos detetam a falha em 3 s (HELLO) | Responde ao «definir estratégia para abandono» da Etapa 1 |
| Formato das mensagens | 1.º byte `C` + JSON (controlo) ou `D` + binário (vídeo) | Controlo legível no Wireshark; vídeo sem sobrecarga |
| Identificação do remetente | Campo `"de"` nas mensagens de controlo; nos dados, mapa IP de origem → vizinho aprendido com os HELLO | Um router tem vários IPs e o kernel usa o da interface de saída (visto nos testes: o O11 vê o O5 como `192.168.0.33`) |
| Métrica (custo) | `custo = atraso médio + 500 ms × fração de PROVAs perdidas`, por (servidor, vizinho), desempate pelos saltos | Somar (em vez de multiplicar, como no guia antigo) dá peso às perdas mesmo com atrasos perto de 0; as perdas pesam muito porque um frame perdido = vários fragmentos IP |
| Média do atraso | Média móvel exponencial, peso 0,2 na amostra nova (como o RTT do TCP, RFC 6298) | Suaviza o jitter e acompanha mudanças em poucas PROVAs |
| Construção das rotas | Iniciada pelos servidores (ANUNCIO por inundação controlada), ativada pelos clientes (ATIVAR pelo percurso inverso, salto a salto) | Segue a Etapa 3; parecido com o PIM-SM (join/prune com estado suave) |
| Estabilidade | Histerese: trocar só se a alternativa for 20% e 2 ms melhor em 3 avaliações seguidas | Evita trocas de caminho ou de servidor por ruído |
| Ciclos | Inundação controlada (só a 1.ª cópia, nunca para trás) para PROVA/ANUNCIO; campo `caminho` no ATIVAR (nós que dependem do pedido) e exclusão da subárvore na escolha da origem | Nenhuma mensagem nem fluxo fica em ciclo |
| Troca sem cortes | *Make-before-break*: pede o novo, aceita dos dois, larga o antigo no 1.º pacote do novo (máx. 2 s) | É o que o teste final pede («sem interrupção percetível») |
| Sincronização dos servidores | O frame enviado é escolhido pelo relógio (`k = hora / 50 ms`, `seq = k mod 65536`) | S1 e S2 enviam o mesmo frame com o mesmo número no mesmo instante (no CORE partilham o relógio), por isso a troca de servidor não salta |

---

## 3. Ficheiros

```
.
├── final/                    VERSÃO FINAL (Fases 1 a 5)
│   ├── ott.py                nó overlay: o mesmo executável para servidor, cliente e intermédio
│   ├── bootstrapper.py       bootstrapper (Estratégia 2), corre no S1
│   ├── leitor.py             janela de vídeo do cliente (Tkinter + PIL)
│   ├── RtpPacket.py          pacote RTP (código de apoio do livro, mesma interface)
│   ├── VideoStream.py        leitura do ficheiro MJPEG (código de apoio do livro)
│   ├── cenario1.json         overlay do Cenário 1 (4 nós + S2 depois)
│   ├── cenario2.json         overlay do Cenário 2 (6 nós + S2 depois)
│   ├── cenario3.json         overlay do Cenário 3 (Figura 1: 13 nós)
│   ├── lancar.sh             atalho opcional: abre um terminal por nó já com o comando
│   ├── video/
│   │   ├── movie.Mjpeg       (copiar do ProgEx.zip, ver guia secção 4)
│   │   ├── teste.Mjpeg       vídeo de teste com o número de cada frame
│   │   └── gerar_video.py    gera o teste.Mjpeg
│   ├── analise/
│   │   ├── graficos.py       gráficos de um cliente (custo, servidor ativo, frames/s)
│   │   └── tabela_atrasos.py atraso esperado vs medido (cenários 1, 2 e 3)
│   └── logs/                 (criada pelos nós) CSV de métricas, receção e eventos
├── relatorio/relatorio.tex   rascunho do relatório (LNCS)
├── topologias/               underlay30.xml, underlay30-10ms.xml, README-underlay30.txt
├── etapa0/ etapa1/ etapa2/   versões antigas (histórico)
├── GUIA-PASSO-A-PASSO-XUBUNCORE.md   como pôr tudo a correr, desde o zero
├── GUIA-TP2.md               plano original das fases (29/10)
└── IA-registo.md             registo de uso de IA (para a declaração do relatório)
```

Na VM, o projeto fica em `/home/core/tp2/` e o código em `/home/core/tp2/final/`. Os nós do CORE partilham o sistema de ficheiros da VM.

---

## 4. Underlay (rede física no CORE)

É a `underlay30.xml` do professor: R1 a R10, PC1 a PC8, S1, S2 e 5 switches, com OSPF. As ligações entre routers são `192.168.0.x/30`; a `underlay30-10ms.xml` é igual, com 10 ms em cada ligação entre routers. Todas as interfaces estão em `topologias/README-underlay30.txt`.

| Máquina | IP | Ligada a |
|---|---|---|
| S1 | 10.0.1.10 | R1 |
| PC1 | 10.0.1.20 | R1 |
| PC2 | 10.0.3.20 | R3 |
| PC3 | 10.0.3.21 | R3 |
| PC7 | 10.0.4.20 | R4 |
| PC8 | 10.0.4.21 | R4 |
| S2 | 10.0.6.10 | R6 |
| PC4 | 10.0.6.20 | R6 |
| PC5 | 10.0.10.20 | R10 |
| PC6 | 10.0.10.21 | R10 |

Routers usados no overlay: R1 = `10.0.1.1` (O2), R3 = `10.0.3.1` (O6), R5 = `192.168.0.14` (O5), R6 = `10.0.6.1` (O10), R10 = `10.0.10.1` (O9). Interfaces usadas nos testes de degradação: no R6, a `eth2` vai para o R5 e a `eth1` vai para o R3.

---

## 5. Overlay (cenários)

| Cenário | Nós | Clientes | Servidores |
|---|---|---|---|
| 1 | O1 (S1), O5 (R5), O7 (PC2), O11 (PC5), O12 (S2) | O7, O11 | O1, O12 (entra depois) |
| 2 | O1 (S1), O2 (R1), O5 (R5), O6 (R3), O7 (PC2), O4 (PC7), O12 (S2) | O7, O4 | O1, O12 (entra depois) |
| 3 | Figura 1: O1 a O13 (O13 = C4 no PC4) | O3, O4, O7, O8, O11, O13 | O1, O12 |

Os vizinhos de cada nó estão nos `final/cenarioN.json` e nas tabelas do guia. O formato do JSON é o mesmo das fases anteriores, com dois campos novos opcionais: `papel` (usado pelo bootstrapper e pelo `lancar.sh`) e `depois` (nó que entra mais tarde, ignorado pelo `lancar.sh` sem argumentos).

---

## 6. Como funciona o código (`final/ott.py`)

- Um socket **UDP** em `0.0.0.0:6000`. Um dicionário `tratadores` liga cada `tipo` de mensagem à sua função `tratar_<tipo>()`.
- Tabelas, protegidas por um `threading.RLock`:
  - `vizinhos`: id → ip, porta, último HELLO, ativo, atraso do HELLO, quedas;
  - `metricas[servidor][vizinho]`: média, variação, última amostra, saltos, validade, PROVAs recebidas (para as perdas);
  - `rotas[(servidor, fluxo)]`: objeto `Rota` com origem, custo, saltos, destinos (com a hora do último ATIVAR), estado, cliente local e o estado da troca *make-before-break*.
- **Threads:** `receber` (lê o socket), `ciclo_hello` (1 s), `vigiar` (vizinhos mortos, 1 s), `ciclo_controlo` (0,5 s: expira destinos, escolhe origens, ativa/inativa rotas, escolhe o servidor do cliente, repete os ATIVAR), `ciclo_vivo` (30 s); nos servidores ainda `ciclo_prova` (T adaptativo), `ciclo_anuncio` (2 s) e `emitir` (50 ms). Nos clientes com janela, o Tkinter corre na thread principal e o teclado noutra.
- **Teclas:** `v` vizinhos, `m` métricas, `r` rotas, `a`/`p` ver/parar vídeo, `x` marca no registo, `h` ajuda, `q` sair.
- **Argumentos:** `--id`, um de `--bootstrap <ip>` ou `--config <json>`, e opcionalmente `--servidor [video]`, `--cliente`, `--sem-janela`, `--fluxo`.
- **Registos:** `final/logs/<id>-metricas.csv`, `<id>-rececao.csv` (clientes) e `<id>-eventos.csv`.

---

## 7. Mensagens

Todas as mensagens entre nós vão em UDP para a porta 6000; só o registo usa TCP 5000.

| Mensagem | Transporte | De → para | Campos | Quando |
|---|---|---|---|---|
| REGISTO | TCP 5000 | nó → bootstrapper | tipo, id | ao arrancar (repete a cada 2 s se falhar) |
| VIZINHOS | TCP 5000 | bootstrapper → nó | tipo, id, vizinhos [{id, ip}] | resposta ao REGISTO |
| ERRO | TCP 5000 | bootstrapper → nó | tipo, motivo | id desconhecido |
| VIVO | TCP 5000 | nó → bootstrapper | tipo, id | a cada 30 s |
| SAIDA | TCP 5000 | nó → bootstrapper | tipo, id | ao sair |
| HELLO | UDP 6000 | nó → cada vizinho | tipo, de, t | a cada 1 s |
| ADEUS | UDP 6000 | nó → cada vizinho | tipo, de | ao sair |
| PROVA | UDP 6000 | servidor → todos (inundação controlada) | tipo, de, servidor, inicio, seq, saltos, t_envio, intervalo | a cada T (0,5 a 4 s) |
| ALERTA | UDP 6000 | nó → servidor (pelo melhor vizinho, salto a salto) | tipo, de, servidor, detetado_por, motivo, saltos | quando a métrica piora (máx. 1 a cada 2 s por servidor) |
| ANUNCIO | UDP 6000 | servidor → todos (inundação controlada) | tipo, de, servidor, inicio, seq, fluxo, ssrc, saltos [, fim] | a cada 2 s (e `fim: true` ao sair) |
| ATIVAR | UDP 6000 | cliente → servidor (pela origem, salto a salto) | tipo, de, fluxo, servidor, caminho | ao pedir e a cada 2 s (0,5 s durante uma troca) |
| DESATIVAR | UDP 6000 | nó → a sua origem | tipo, de, fluxo, servidor | ao deixar de querer ou ao mudar de caminho |
| DADOS | UDP 6000 | servidor → clientes (pela árvore) | `D` + len(fluxo) + fluxo + RTP (seq, SSRC = servidor, JPEG) | a cada 50 ms, só com destinos |

## 8. Parâmetros

| Parâmetro | Valor | Porquê |
|---|---|---|
| HELLO / vizinho morto | 1 s / 3 s sem HELLO | deteta falhas em 3 s; tolera 2 HELLO perdidos |
| VIVO / sem sinal | 30 s / 90 s | o bootstrapper só serve para entrar; não precisa de mais |
| Intervalo das PROVAs (T) | 0,5 a 4 s, começa em 1 s | adaptativo: ALERTA → 0,5 s; 10 s sem alertas → duplica |
| Validade de uma medida | 3 × T | uma medida antiga não conta para escolher caminhos |
| Degradação | amostra > 1,5 × média e ≥ +5 ms, ou PROVAs em falta | dispara o ALERTA |
| Média móvel | peso 0,2 na amostra nova | como o RTT do TCP |
| Janela das perdas | últimas 20 PROVAs | perdas por (servidor, vizinho) |
| Peso das perdas no custo | 500 ms × fração | 10% de perdas = +50 ms |
| ANUNCIO / rota sem anúncio | 2 s / 6 s | servidor novo aparece em ≤ 2 s; desaparecido em 6 s |
| ATIVAR: refrescamento / expiração | 2 s / 6 s | estado suave; tolera 2 mensagens perdidas |
| Histerese | 20% e 2 ms melhor, 3 avaliações (com PROVAs novas) | evita oscilações |
| Make-before-break | até 2 s, com ATIVAR repetido a cada 0,5 s | troca sem cortes |
| Cliente sem vídeo | 2 s sem frames → servidor suspeito durante 10 s | recupera de um servidor que morre sem avisar |
| Servidor que sai | anuncia `fim` e emite mais 1,5 s | os clientes trocam sem cortes |
| Vídeo | 50 ms por frame (20 fps), RTP PT 26 (JPEG) | cadência do `movie.Mjpeg` |

---

## 9. Como correr

Tudo explicado desde o zero no **[GUIA-PASSO-A-PASSO-XUBUNCORE.md](GUIA-PASSO-A-PASSO-XUBUNCORE.md)**. Resumo do Cenário 1 (em cada nó, primeiro `cd /home/core/tp2/final`):

| Ordem | Nó | Comando |
|---|---|---|
| 1 | S1 | `python3 -u bootstrapper.py --config cenario1.json` |
| 2 | S1 (2.º terminal) | `python3 -u ott.py --id O1 --bootstrap 10.0.1.10 --servidor` |
| 3 | R5 | `python3 -u ott.py --id O5 --bootstrap 10.0.1.10` |
| 4 | PC2 | `python3 -u ott.py --id O7 --bootstrap 10.0.1.10 --cliente` |
| 5 | PC5 | `python3 -u ott.py --id O11 --bootstrap 10.0.1.10 --cliente` |
| depois | S2 | `python3 -u ott.py --id O12 --bootstrap 10.0.1.10 --servidor` |

---

## 10. Testes feitos

### No CORE (pelo grupo, até 7 de novembro)

- Fase 0: underlay a funcionar (ping/traceroute PC2 → PC5); `teste.py` UDP; exemplo do professor a passar o vídeo num nó.
- Fase 1: cenários 1 e 2, com as Estratégias 1 e 2; saída limpa e morte súbita detetadas; S2 a entrar mais tarde.
- Fase 2: PROVA e métricas no Cenário 2 (20 ms e 40 ms no O6, como esperado); ALERTA e T adaptativo.

### Fora do CORE, numa bancada de testes (9 de novembro)

Para validar as Fases 3 a 5 antes de as levar ao CORE, a `underlay30-10ms.xml` foi recriada num contentor Ubuntu 22.04 (Python 3.10.12, Tk 8.6, PIL 9.0.1, os mesmos da VM) com *network namespaces*, *bridges* e `tc netem`, que é o que o CORE usa por baixo. Os routers usam rotas estáticas pelo caminho mais curto em vez de OSPF. Nesta bancada o netem acrescenta cerca de 3 ms a cada ligação (26 ms de RTT numa ligação de 10 ms), por isso os atrasos medidos saem ≈ 1,25 × os esperados. A ordem relativa, e portanto todas as escolhas, não muda.

| Teste | Resultado |
|---|---|
| Cenário 1, só S1 | registo dos 4 nós; rota ativa com replicação no O5 (destinos O7, O11); 20 frames/s nos 2 clientes |
| Cenário 1, S2 entra | os 2 clientes trocam para o S2 (41 contra 55 ms) sem cortes (maior pausa entre frames: 79 ms); o O5 poda o ramo do S1 e o S1 deixa de emitir |
| Degradação R6→R5 (150 ms, 5% perdas) | 1.º ALERTA em < 1 s, T do S2 → 0,5 s, troca para o S1 em ≈ 5 s com make-before-break; ao repor, volta ao S2 em ≈ 15 s |
| Só perdas (30%) em R6→R5 | custo do S2 de 37 → 237 ms; troca para o S1 em ≈ 8 s |
| Servidor sai com `q` | anuncia o fim; clientes trocam sem cortes |
| Servidor morre (`kill -9`) | clientes trocam ao fim de 2 s sem vídeo (pausa de 2,6 s) |
| Cliente morre / sai | podado em 3 s (HELLO) / de imediato (DESATIVAR em cadeia até ao servidor) |
| Cenário 2 | O2 replica para O5 e O6; O6 mede 27/52 ms pelo O2/O5 (20/40 no CORE); com o S2: o C2 (O4) troca (25 contra 44 ms) e o C1 (O7) fica no S1 |
| Cenário 3 | 13/13 nós; divisão de servidores igual à prevista (C1 e C6 no S1; C2, C3, C4 e C5 no S2) |
| Degradação R6→R3 (150 ms) | só o C2 e o C3 trocam para o S1 (24 contra 35 ms), em 4,8 s; o O6 muda a origem do S2 de O10 para O5 |
| Matar O5 / O10 | O9 muda a origem para O10 (C5 sem cortes) / C2, C3 e C5 vão para o S1 em 2 a 4 s, C4 mantém o S2 |
| Janela de vídeo | testada dentro de um namespace com ecrã virtual (Xvfb): vídeo, servidor ativo, custos, botões Ver/Parar/Sair |
| `lancar.sh` | testado com um `vcmd` simulado (abre os terminais e arranca cada nó no namespace certo) |
| Sinal VIVO | nó morto marcado «SEM SINAL» no bootstrapper ao fim de 90 s |

---

## 11. O que falta

- **Correr no CORE** os 3 cenários, o teste de degradação e os testes de robustez (guia, secções 7 a 11), com a `underlay30-10ms.xml`.
- Guardar: prints dos terminais (`r`, `m`), gráficos (`analise/graficos.py`), tabela de atrasos (`analise/tabela_atrasos.py 3 --md`) e a tabela da degradação do Cenário 3 (guia, secção 11.4).
- Completar o relatório (`% TODO` no `relatorio/relatorio.tex`) e a declaração de IA.
- Slides do checkpoint 2 (26 nov): Fases 2 e 3 e vídeo no Cenário 1.
- Gravar a demo (plano B para 7 de janeiro).

---

## 12. Uso de IA (para a declaração do relatório)

Ver `IA-registo.md`. Resumo: Claude (Opus 5.5) foi usado para gerar a underlay do CORE, o código das Fases 1 a 5, os scripts de análise, a bancada de testes, os guias e o rascunho do relatório, e para explicar os conceitos. O grupo tem de rever e testar tudo no CORE e assumir a responsabilidade pelo código (na defesa, qualquer elemento pode ter de explicar qualquer parte).

---

## 13. Notas para quem continuar o código (pessoa ou IA)

- Manter a porta UDP 6000, o byte `C`/`D` e o JSON com o campo `"tipo"`.
- Identificar o remetente sempre pelo campo `"de"` (dados: mapa `por_endereco`).
- Acrescentar mensagens novas criando `tratar_<tipo>()` e registando-a em `self.tratadores`.
- Proteger as tabelas partilhadas com `self.lock`; enviar mensagens fora do lock (as funções devolvem listas de `(vizinho, mensagem)` para enviar).
- Usar sempre `python3 -u` nos nós, para o output aparecer na hora.
- A VM tem Python 3.10: evitar sintaxe mais recente.
- Os IDs dos servidores têm de acabar num número (O1, O12): esse número vai no SSRC do RTP.
