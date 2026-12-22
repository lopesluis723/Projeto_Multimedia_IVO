# TP2 SPM: versão final (Etapas 1 a 5)

Serviço OTT com rede overlay no emulador CORE. Esta pasta tem a versão final do código, as prints dos testes e tudo o que é preciso para escrever o relatório.

- **`codigo/`**: o nó overlay (`ott.py`), o bootstrapper, a janela do vídeo, o código do professor (sem alterações), os 3 cenários e o `movie.Mjpeg`.
- **`codigo/versoes-passo-a-passo/`**: uma versão do `ott.py` por passo (o `6-etapa5-final.py` é igual ao `codigo/ott.py`).
- **`Prints-TP2-SPM.pdf`**: as 37 prints dos testes no CORE, organizadas por secção e com legenda.
- **`prints/`**: as mesmas prints soltas (`print-01.png` a `print-37.png`, pela ordem do PDF), para pôr no relatório.

Tudo foi testado no CORE com a `topologias/underlay30-10ms.xml` (10 ms por ligação), nos **cenários 2 e 3**.

---

## Resumo

| Etapa | Estado |
|---|---|
| 1 · Overlay | ✅ bootstrapper (Estratégia 2), HELLO, ADEUS, vizinho morto aos 3 s |
| 2 · Monitorização | ✅ PROVAs por inundação controlada, métricas por servidor e vizinho, T adaptativo, ALERTA |
| 3 · Rotas | ✅ ANUNCIO, tabela de rotas, ATIVAR, Destinos, replicação, soft state, DESATIVAR, histerese da Origem |
| 4 · Vídeo | ✅ `movie.Mjpeg` pelo overlay até à janela dos clientes, com RTP |
| 5 · Testes | ✅ cenário 2 e cenário 3: escolha do servidor, replicação, degradação, troca sem cortes. ❌ falta o cenário 1 |

---

## Conteúdo

```
TP2-SPM-Final/
  README.md
  Prints-TP2-SPM.pdf
  prints/                 print-01.png ... print-37.png
  codigo/
    ott.py                o nó overlay (servidor, cliente e nó intermédio)
    bootstrapper.py       bootstrapper (TCP 5000), corre no S1
    janela.py             janela de vídeo do cliente (Tkinter + PIL)
    RtpPacket.py          ORIGINAL do professor (ProgEx/Python)
    VideoStream.py        ORIGINAL do professor (ProgEx/Python)
    movie.Mjpeg           vídeo de teste (ProgEx/Python)
    cenario1.json         cenário 1 (ainda NÃO testado)
    cenario2.json         cenário 2
    cenario3.json         cenário 3 (Figura 1)
    versoes-passo-a-passo/
      0-etapa2-apresentacao.py
      1-etapa3-passo1-anuncio.py
      2-etapa3-passo2-ativar.py
      3-etapa3-passo3-soft-state.py
      4-etapa4-passo1-pacotes-teste.py
      5-etapa4-passo2-video.py
      6-etapa5-final.py   (= codigo/ott.py)
```

---

## Etapa 3: rotas

### Passo 1: ANUNCIO e tabela de rotas
- Cada servidor envia um **ANUNCIO** a cada 2 s: `{"tipo": "ANUNCIO", "de", "servidor", "fluxo": "filme", "inicio", "seq", "ssrc", "saltos", "caminho"}`.
- Inundação controlada, como a PROVA: só se reencaminha se for novo e nunca para quem o mandou. Antes de o passar, `saltos + 1` e o nó junta-se ao `caminho`.
- Cada nó cria uma linha por (servidor, fluxo) na **tabela de rotas**, no estado **inativa**. Campos: **origem** (vizinho de onde vem o fluxo), **destinos** (vizinhos para onde vai, com a hora do último pedido), **estado**, **saltos** por vizinho e contadores de pacotes.
- Comando `r`: `{Fonte: O1, Fluxo: filme, Origem: O2, Metrica: 2, Destinos: -, Estado: inativa}`.

### Passo 2: ATIVAR
- O cliente escreve `p filme`, escolhe o servidor de menor custo e envia `ATIVAR` à sua Origem.
- Cada nó junta quem lhe pediu aos Destinos e fica ativo. Se estava inativo, passa o pedido à sua Origem. **Se já estava ativo, não passa nada: é aqui que nasce a replicação.**
- O pedido sobe pelas Origens e o vídeo desce pelos Destinos. Nenhum nó conhece o caminho todo.

### Passo 3: soft state e DESATIVAR
- O ATIVAR repete-se a cada 2 s. Um destino calado há 6 s é retirado.
- Uma rota sem destinos (e sem cliente local) fica inativa e envia logo **DESATIVAR** à Origem: o ramo apaga-se de baixo para cima.
- Comando `s` (deixar de ver). O `q` e o Ctrl+C fazem o mesmo antes de sair.

---

## Etapa 4: vídeo

### Passo 1: pacotes de teste pela árvore
- Dados: `D | tamanho do nome | nome do fluxo | pacote RTP`. Controlo: `C` + JSON. Tudo UDP 6000.
- RTP com o `RtpPacket.py` do professor: **nº de sequência** e **SSRC** = número do servidor (1 = O1, 12 = O12). O ANUNCIO leva o `ssrc`.
- O servidor envia a cada 50 ms (20/s), só com a rota ativa, uma cópia por Destino.
- Cada nó **só aceita pacotes da Origem da rota** (evita duplicados e ciclos) e faz uma cópia para cada Destino. O vizinho que enviou é reconhecido pelo **IP de origem**, aprendido com os HELLO.

### Passo 2: o vídeo
- O servidor lê o `movie.Mjpeg` com o `VideoStream.py` do professor (500 frames) e envia um frame JPEG por pacote.
- O cliente com `--cliente` abre a janela (`janela.py`). Os frames passam por uma **fila** porque o Tkinter só corre na thread principal. Cada frame é mostrado logo que chega (sem jitter buffer).
- Streaming em direto: todos os clientes do mesmo servidor veem o mesmo frame, e é isso que permite a replicação.

---

## Etapa 5: troca de servidor e testes

### Passo 1: o cliente troca sozinho de servidor
- A cada 2 s, o cliente compara o custo (atraso médio das PROVAs) de todos os servidores que têm o fluxo (`avaliar_servidor`).
- Só troca se o outro for **claramente melhor**: **menos de 80% do custo atual e pelo menos 2 ms menos**, em **3 avaliações seguidas** (6 s). Se o servidor atual deixar de responder (sem PROVAs válidas), troca logo.
- **Correção de ciclos:** a PROVA e o ANUNCIO passaram a levar o `caminho` (nós por onde passaram). Um nó ignora as que já passaram por ele. Sem isto, durante uma degradação, o O5 escolhia o O6 como Origem para o O12 e o O6 escolhia o O5 (ciclo).

### Passo 2: troca sem cortes
- **Servidores sincronizados pelo relógio:** o frame enviado é `k = hora / 50 ms` (seq = k mod 65536, imagem = k mod 500). O S1 e o S2 enviam o mesmo frame, com o mesmo número, no mesmo instante (no CORE partilham o relógio da VM; numa rede real seria preciso NTP). O vídeo avança mesmo sem ninguém a ver.
- **Make-before-break:** o cliente pede ao novo mas **não larga o antigo**. Continua a mostrar o vídeo do antigo e só envia DESATIVAR quando chega o 1.º pacote do novo (ou ao fim de 2 s). Durante a troca, a rota do antigo conta como "precisa", para o soft state não a apagar antes do tempo.

### Passo 3: histerese na escolha da Origem
- No cenário 3, o O2 tem dois caminhos empatados até ao O12 (pelo O5 e pelo O6, ambos ~30 ms), e a Origem saltava a cada ANUNCIO (24 trocas em 25 s num teste).
- Agora um nó só muda de Origem se a nova for **claramente melhor** (80% e 2 ms), ou se a atual morrer ou ficar sem medidas. As mesmas regras do cliente.

### Passo 4: ALERTA com limite adaptativo
- Com o vídeo a passar, as PROVAs têm picos normais (fila atrás das imagens, VM carregada) e a regra antiga (`> 1,5 × média e +5 ms`) disparava ALERTAs sem parar, deixando as PROVAs presas a 0,5 s.
- Regra nova: **`amostra > média + 4 × variação + 5 ms`** (como o RTO do TCP, RFC 6298), só depois de 5 PROVAs por vizinho. Num caminho estável, um aumento pequeno já conta. Num caminho que varia muito, os picos normais não contam.
- Num teste com picos de 40 ms, sem degradação: **165 → 10** ALERTAs em 25 s. Uma degradação real (+100 ms) continua a ser detetada logo.

---

## Testes no CORE (ver o PDF)

| # | Teste | Cenário | Resultado |
|---|---|---|---|
| 01–04 | ANUNCIO, ATIVAR, replicação, DESATIVAR | 2 | ✅ |
| 05–08 | pacotes e vídeo pela árvore, dois clientes | 2 | ✅ |
| 09–10 | dois servidores, cada cliente escolhe o melhor | 2 | ✅ O7 → O1, O4 → O12 |
| 13 | degradação numa ligação fora do caminho (R2–R5) | 2 | ✅ sem troca |
| 14–16 | +100 ms na R5–R6: troca para o O1, volta ao O12 ao repor | 2 | ✅ troca em ~10 s, volta em ~30 s |
| 17 | servidores sincronizados | 2 | ✅ mesmo frame (12390) nos dois |
| 18–19 | troca sem cortes | 2 | ✅ 104,3 → 31,7 ms, numeração seguida |
| 20–25 | escolha dos 6 clientes | 3 | ✅ O3, O4 → O1; O7, O8, O11, O13 → O12 |
| 26–29 | replicação no O2, O6 e O10; oscilações antes e depois da histerese | 3 | ✅ |
| 30–32, 35–37 | +100 ms na R3–R6: O6 muda a Origem para O5, O7 e O8 trocam para o O1 sem cortes | 3 | ✅ |
| 33–34 | ALERTA adaptativo: aprende no arranque e depois fica calmo | 3 | ✅ |

---

## Como correr

Copiar a pasta `codigo/` para a VM (nos testes usámos `/home/core/tp2/Etapa4/`). O `movie.Mjpeg` já vem na pasta. Antes de abrir o CORE, num terminal da VM: `xhost +local:`.

Em cada nó do CORE, primeiro `cd` para essa pasta (senão dá erro a abrir o `bootstrapper.py`).

**Cenário 3:**

| Nó | Comando |
|---|---|
| S1 (1.º) | `python3 -u bootstrapper.py --config cenario3.json` |
| S1 (2.º) | `python3 -u ott.py --id O1 --bootstrap 10.0.1.10 --servidor` |
| S2 | `python3 -u ott.py --id O12 --bootstrap 10.0.1.10 --servidor` |
| R1 / R3 / R5 / R6 / R10 | `python3 -u ott.py --id O2 / O6 / O5 / O10 / O9 --bootstrap 10.0.1.10` |
| PC1 / PC7 / PC2 / PC3 / PC5 / PC4 | `python3 -u ott.py --id O3 / O4 / O7 / O8 / O11 / O13 --bootstrap 10.0.1.10 --cliente` |

Depois, `p filme` em cada cliente. Degradação: R3–R6 com Delay 100000 µs.

**Cenário 2:** o mesmo com `cenario2.json`, sem o R6, o R10, o PC1, o PC3, o PC5 e o PC4, e com o O4 no PC7. Degradação: R5–R6.

**Cenário 1 (ainda por testar):** `cenario1.json`. S1: bootstrapper e `--id O1 --servidor`; R5: `--id O5`; PC2: `--id O7 --cliente`; PC5: `--id O11 --cliente`; S2 (servidor adicional): `--id O12 --servidor`.

**Nota sobre o cenário 3:** na Figura 1, o C4 e o S2 partilham o nó O12. Como os dois servidores estão ativos desde o início, separámos os papéis: o O12 é só o servidor S2 e o C4 passou a ser o **O13**, no PC4, ligado ao mesmo switch. (Convém confirmar com o professor.)

Teclas: `v` vizinhos, `m` métricas, `r` rotas, `p filme` pedir, `s` deixar de ver, `q` sair.

---

## Mensagens (todas UDP 6000, exceto o registo)

| Mensagem | De → para | Quando |
|---|---|---|
| REGISTO / VIZINHOS / SAIDA | nó ↔ bootstrapper (TCP 5000) | ao entrar / ao sair |
| HELLO / ADEUS | nó → vizinhos | a cada 1 s / ao sair |
| PROVA (+ `caminho`) | servidor → todos (inundação controlada) | a cada T (0,5 a 4 s) |
| ALERTA | nó → servidor (pelo melhor vizinho) | amostra > média + 4 × variação + 5 ms, ou PROVAs em falta |
| ANUNCIO (+ `ssrc`, `caminho`) | servidor → todos (inundação controlada) | a cada 2 s |
| ATIVAR | cliente → servidor (pelas Origens) | ao pedir, a cada 2 s e numa troca |
| DESATIVAR | nó → a sua Origem | ao deixar de querer e no fim de uma troca |
| Dados (`D` + RTP) | servidor → clientes (pelos Destinos) | a cada 50 ms, só com rota ativa |

## Parâmetros

| Parâmetro | Valor |
|---|---|
| HELLO / vizinho morto | 1 s / 3 s |
| PROVA (T adaptativo) | 0,5 a 4 s, começa em 1 s |
| Média móvel / variação | 20% da amostra nova |
| ALERTA | média + 4 × variação + 5 ms, depois de 5 PROVAs |
| ANUNCIO | 2 s |
| ATIVAR (refresco) / destino expira | 2 s / 6 s |
| Histerese (servidor e Origem) | < 80% do atual e ≥ 2 ms menos; servidor: 3 avaliações seguidas |
| Make-before-break | espera até 2 s pelo 1.º pacote do novo |
| Vídeo | 50 ms por frame (20/s), RTP PT 26 (JPEG) |

---

## Comparação com a versão `final/` (Trabalho-Amigo)

### As partes obrigatórias estão todas feitas

Comparando com o enunciado (requisitos mínimos e etapas), a nossa versão cumpre tudo o que é pedido, e foi testada no CORE (a versão `final/` só tinha sido testada numa simulação fora do CORE):

| O enunciado pede | Nossa versão |
|---|---|
| Nó overlay que é cliente e servidor, criado e destruído dinamicamente | ✅ |
| Construção do overlay (bootstrapper, Estratégia 2) e estratégia de abandono | ✅ (ADEUS, SAIDA, vizinho morto aos 3 s) |
| Monitorização: PROVAs com servidor, id, saltos e hora; inundação controlada | ✅ |
| Métricas por servidor (atraso médio, saltos, estabilidade) e melhor vizinho | ✅ |
| Periodicidade adaptativa das PROVAs | ✅ (ALERTA, 0,5 a 4 s) |
| Tabela de rotas por fluxo (servidor, fluxo, origem, métrica, destinos, estado) | ✅ |
| ANUNCIO do fluxo, métrica atualizada antes de reenviar, rotas inativas até serem precisas | ✅ |
| Ativação pelo percurso inverso, com base na origem | ✅ (ATIVAR / DESATIVAR, soft state) |
| Reenvio dos dados pela tabela, sem tráfego redundante | ✅ (replicação nos nós onde a árvore se divide) |
| Pelo menos dois servidores com o mesmo stream; escolha pela melhor métrica | ✅ |
| Vídeo com o código de apoio (RtpPacket, VideoStream, movie.Mjpeg) numa janela | ✅ |
| Testes nos cenários 1, 2 e 3 | ✅ 2 e 3 · ❌ **falta o 1** |
| Degradação de uma ligação: deteção, servidor alternativo, rotas adaptadas, sem interrupção percetível | ✅ (cenários 2 e 3) |

### O que a versão `final/` tem a mais (opcional)

Nada disto é pedido pelo enunciado. São melhorias que a versão `final/` tem e a nossa ainda não. Algumas soluções também estão feitas de outra maneira, mas fazem o mesmo (por exemplo, nós evitamos ciclos com o `caminho` na PROVA e no ANUNCIO, e ela usa a "subárvore" do ATIVAR).

| # | O que é | Para que serve | Vale a pena? |
|---|---|---|---|
| 1 | Make-before-break também nos **nós intermédios** | Quando um nó muda de Origem com vídeo a passar, aceita das duas Origens até 2 s (sem duplicados) e só depois larga a antiga. Na nossa, só o cliente faz isto, e nesse caso pode haver um corte muito curto | talvez |
| 2 | Cliente **"sem vídeo"** | 2 s sem frames do servidor atual → servidor suspeito durante 10 s → troca. Cobre o caso em que as PROVAs chegam mas o vídeo não (ou o servidor morre de repente) | **sim** (pequeno e fácil de mostrar) |
| 3 | Servidor que sai **avisa** | Ao sair com `q`, envia ANUNCIO com `fim: true` e emite mais 1,5 s, para os clientes trocarem sem cortes | talvez |
| 4 | **Custo com perdas** | `custo = atraso médio + 500 ms × fração de PROVAs perdidas`. Na nossa, o custo é só o atraso médio | talvez |
| 5 | Sinal **VIVO** ao bootstrapper | A cada 30 s; o bootstrapper marca "sem sinal" aos 90 s | não é preciso |
| 6 | Registos **CSV** e **gráficos** (`analise/`) | Cada nó escreve as métricas e os frames recebidos em ficheiros, e um script desenha gráficos | não é preciso (as prints mostram o mesmo) |
| 7 | Janela mais completa | Botões Ver/Parar/Sair, custos e frames/s; teclas `a`, `x`, `h` | não é preciso |
| 8 | `lancar.sh` | Abre sozinho um terminal por nó com o comando certo | conforto |
| 9 | Rascunho do relatório e guia do XubunCORE | `relatorio/relatorio.tex` e `GUIA-PASSO-A-PASSO-XUBUNCORE.md` | útil como base para o relatório |

## O que falta

1. **Testar o cenário 1** no CORE (comandos acima) e tirar 2 ou 3 prints (vizinhos, rotas, vídeo no cliente). É o único teste obrigatório que falta.
2. **Relatório** (formato LNCS, máximo 15 páginas). Estrutura pedida no enunciado: Introdução; Arquitetura da solução; Especificação do(s) protocolo(s) (formato das mensagens; interações); Implementação (detalhes, parâmetros, bibliotecas); Testes e resultados; Declaração de uso de IA e responsabilidade; Conclusões e trabalho futuro.
   - Pôr no relatório a nota do cenário 3 (O12 = S2 e C4 = O13 no PC4).
   - Referir que o atraso medido é num só sentido e só funciona porque no CORE os nós partilham o relógio da VM (numa rede real: NTP ou RTT).
   - A declaração de IA tem de indicar as ferramentas e versões, os prompts e respostas relevantes, onde foram aplicadas e que o grupo assume a responsabilidade e percebe o código.
3. **Submissão** no Blackboard até **3 jan 2027, 23h59**: `SPM-TP2-PLx-Gy.zip` com `SPM-TP2-PLx-Gy-Rel.pdf` e `SPM-TP2-PLx-Gy-Codigo.zip`. Defesa a **7 jan 2027**.
4. Opcional: o ponto 2 da tabela acima (cliente "sem vídeo").
