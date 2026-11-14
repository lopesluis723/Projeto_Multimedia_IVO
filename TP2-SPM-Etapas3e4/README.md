# TP2 SPM: Etapas 3 e 4 (ponto da situação a 14/11/2026)

Feito pelo Luís, a partir do código da Etapa 2 que apresentámos no checkpoint 1.

A ideia foi pegar no nosso código da apresentação e ir acrescentando as coisas aos poucos, passo a passo, testando cada passo no CORE antes de avançar. Assim percebemos cada parte e conseguimos explicá-la na defesa. As decisões seguem as da versão completa (pasta `final/`), mas o código foi refeito em cima do nosso.

Tudo foi testado no CORE, com a `underlay30-10ms.xml` e o **Cenário 2**. As prints estão na pasta `prints/`.

---

## Resumo

| Etapa | Estado |
|---|---|
| 1 · Overlay | ✅ já estava (checkpoint 1) |
| 2 · Monitorização | ✅ já estava (checkpoint 1) |
| 3 · Rotas | ✅ ANUNCIO, tabela de rotas, ATIVAR, Destinos, replicação, soft state e DESATIVAR |
| 4 · Vídeo | ✅ o `movie.Mjpeg` passa pelo overlay até à janela dos clientes |
| Dois servidores | ✅ cada cliente escolhe o servidor de menor custo |
| 5 · Testes | ❌ por fazer |

---

## Conteúdo do zip

```
codigo/
  ott.py              o nó overlay (versão atual: Etapas 1 a 4)
  janela.py           janela de vídeo do cliente (Tkinter + PIL)
  RtpPacket.py        ORIGINAL do professor (ProgEx/Python)
  VideoStream.py      ORIGINAL do professor (ProgEx/Python)
  bootstrapper.py     igual ao da Etapa 2
  cenario2.json       overlay do Cenário 2
  versoes-passo-a-passo/
    0-etapa2-apresentacao.py       o código do checkpoint 1
    1-etapa3-passo1-anuncio.py     + ANUNCIO e tabela de rotas
    2-etapa3-passo2-ativar.py      + ATIVAR (o cliente pede)
    3-etapa3-passo3-soft-state.py  + soft state e DESATIVAR
    4-etapa4-passo1-pacotes-teste.py + pacotes RTP de teste pela árvore
    5-etapa4-passo2-video.py       + vídeo (igual ao codigo/ott.py)
prints/               as prints dos testes no CORE
```

As versões intermédias servem para ver o que mudou em cada passo, por exemplo com `diff 1-etapa3-passo1-anuncio.py 2-etapa3-passo2-ativar.py`.

O `movie.Mjpeg` não vai no zip (são 4 MB). Está no ProgEx: copiar `ProgEx/Python/movie.Mjpeg` para a mesma pasta do `ott.py`.

---

## Etapa 3: rotas

### Passo 1: ANUNCIO e tabela de rotas

- Cada servidor envia um **ANUNCIO** a cada 2 s: `{"tipo": "ANUNCIO", "de": "O1", "servidor": "O1", "fluxo": "filme", "seq": 5, "ssrc": 1, "saltos": 0}`.
- O anúncio espalha-se com a **mesma inundação controlada da PROVA**: só se reencaminha se for novo e nunca para quem o mandou. Antes de o passar, cada nó soma 1 a `saltos` (é a atualização da métrica que o enunciado pede).
- Cada nó cria uma linha na **tabela de rotas** por (servidor, fluxo), no estado **inativa**, e guarda por que vizinho chegou e a quantos saltos.
- **Origem** = o melhor vizinho da Etapa 2 (menor atraso médio nas PROVAs). Sem PROVAs ainda, o de menos saltos.
- Comando `r`: mostra a tabela no formato do enunciado, por exemplo `{Fonte: O1, Fluxo: filme, Origem: O2, Metrica: 2, Destinos: -, Estado: inativa}`.

O nome do fluxo é `filme` por omissão (opção `--fluxo` no servidor).

![Passo 1](prints/01-etapa3-passo1-anuncio-rotas-inativas.png)

*R1 (O2), R3 (O6) e PC2 (O7): rotas inativas, com origem O1, O2 e O6 e métrica 1, 2 e 3.*

### Passo 2: ATIVAR (o cliente pede o vídeo)

- O cliente escreve `p filme`. Escolhe o servidor de menor custo que tem o fluxo, põe a sua rota ativa e envia `{"tipo": "ATIVAR", "de": "O7", "servidor": "O1", "fluxo": "filme", "caminho": ["O7"]}` à sua **Origem**.
- Cada nó que recebe um ATIVAR põe **quem lho mandou nos Destinos** e a rota **ativa**:
  - se a rota estava **inativa**, passa o ATIVAR à sua Origem (o pedido sobe até ao servidor);
  - se **já estava ativa**, não passa nada, porque já recebe o fluxo. É aqui que nasce a **replicação**.
- O campo `caminho` serve para detetar ciclos: se um nó se vir lá dentro, descarta a mensagem.
- O servidor tem uma linha para o seu próprio fluxo (`Origem: local`) para guardar os seus Destinos.

O pedido sobe pelas **Origens**. O vídeo desce pelos **Destinos**. Nenhum nó conhece o caminho todo, só a sua Origem e os seus Destinos.

![Passo 2](prints/02-etapa3-passo2-ativar-replicacao-O2.png)

*O7 e O4 pedem. No O2: `O5 juntou-se aos destinos (ja estava ativa: replico aqui)` e `Destinos: O6, O5`. É o exemplo do enunciado: o fluxo passa uma só vez em O1–O2 e o O2 replica.*

### Passo 3: soft state e DESATIVAR

- Cada nó com a rota ativa **repete o ATIVAR a cada 2 s** à sua Origem.
- Um destino sem ATIVAR há **6 s** é retirado. Uma rota sem destinos (e sem cliente local) fica **inativa** e o nó manda logo um **DESATIVAR** à Origem, por isso o ramo apaga-se de baixo para cima.
- Comando `s`: o cliente deixa de ver e manda DESATIVAR. O `q` (e o Ctrl+C) fazem o mesmo antes de sair.
- Se a Origem de uma rota ativa mudar, o nó pede logo à nova. A antiga solta-se sozinha ao fim de 6 s.

![Passo 3, cliente sai](prints/03-etapa3-passo3-desativar-cliente-sai.png)

*O O4 escreve `s`: o O5 fica sem destinos e inativo, e o O2 fica só com o O6.*

![Passo 3, poda até ao servidor](prints/04-etapa3-passo3-saida-cliente-poda-ate-servidor.png)

*O O7 sai: o DESATIVAR sobe em cadeia e o S1 escreve `sem destinos, rota inativa (paro de enviar)`.*

Não testado no CORE: a morte sem aviso (`pkill -9 -f ott.py` no cliente), em que o ramo cai pelos 6 s sem ATIVAR.

---

## Etapa 4: vídeo

### Passo 1: pacotes de teste pela árvore

- Formato dos dados: `D | tamanho do nome do fluxo (1 byte) | nome do fluxo | pacote RTP`. As mensagens de controlo continuam a ser `C` + JSON. Tudo em UDP 6000.
- O RTP usa o `RtpPacket.py` do professor. Campos que usamos: **número de sequência** (ordem e perdas) e **SSRC** = número do servidor (1 para o O1, 12 para o O12). O ANUNCIO leva o `ssrc` para os nós saberem de que servidor é cada pacote.
- O servidor (thread `emitir`) envia um pacote a cada **50 ms** (20 por segundo), só se a sua rota estiver ativa, uma cópia por Destino.
- Cada nó, ao receber um pacote (`tratar_dados`):
  1. lê o fluxo e o SSRC;
  2. **só aceita se veio da Origem da rota** (evita duplicados e ciclos);
  3. faz uma cópia para cada Destino;
  4. se for o cliente, entrega-o.
- Os dados não têm o campo `de`. O vizinho que os enviou é reconhecido pelo **IP de origem**, aprendido com os HELLO.
- O `r` mostra quantos pacotes cada rota recebeu e enviou.

![Pacotes no S1 e no R1](prints/05-etapa4-passo1-pacotes-S1-e-R1.png)

*O S1 envia uma só cópia (para o O2). O O2 recebe uma e envia quase o dobro (para o O6 e o O5).*

![Pacotes no cliente](prints/06-etapa4-passo1-pacotes-no-cliente-O7.png)

*O O7 recebe todos os pacotes por ordem, via O6.*

### Passo 2: o vídeo verdadeiro

- O servidor lê o `movie.Mjpeg` ao arrancar com o `VideoStream.py` do professor (500 frames JPEG) e envia **um frame por pacote**, a cada 50 ms, em ciclo.
- Os nós intermédios não mudam: copiam bytes sem os abrir.
- O cliente arrancado com `--cliente` abre uma janela (`janela.py`). Os frames vão para uma **fila** e a janela vai buscá-los a cada 20 ms e mostra o mais recente. A fila é necessária porque o Tkinter só pode correr na thread principal e os pacotes chegam noutra thread. Os comandos (`p filme`, `r`, `q`…) continuam a escrever-se no terminal.
- Não há jitter buffer: cada frame é mostrado logo que chega. É streaming em direto, por isso quem entra mais tarde apanha o vídeo no ponto em que vai, e todos os clientes do mesmo servidor veem o mesmo frame (é o que permite a replicação).
- A velocidade do vídeo é dada pelo ritmo do servidor (`PERIODO_PACOTE = 0.05`), não pela rede.

![Vídeo no O7](prints/07-etapa4-passo2-video-cliente-O7.png)

![Vídeo nos dois clientes](prints/08-etapa4-passo2-video-dois-clientes.png)

*O7 e O4 a ver o mesmo vídeo do O1, no mesmo frame.*

### Dois servidores

- Com o S1 (O1) e o S2 (O12) a correr, cada cliente compara o atraso médio até cada um (PROVAs da Etapa 2) e pede ao de menor custo.
- No Cenário 2, o O7 escolhe o **O1** e o O4 escolhe o **O12**.

![Rotas no R5](prints/09-dois-servidores-rotas-no-R5.png)

*O O5 conhece os dois servidores. Só a rota do O12 está ativa (para o O4).*

![Cada cliente o seu servidor](prints/10-dois-servidores-cada-cliente-o-seu.png)

*O7 recebe do O1 via O6, O4 recebe do O12 via O5.*

Os dois servidores enviam pontos diferentes do vídeo, porque arrancaram em momentos diferentes. Vai ser preciso sincronizá-los para a troca de servidor não saltar.

---

## Como correr (Cenário 2)

Pasta na VM: `/home/core/tp2/Etapa4/` (cópia da `Etapa3`). Antes de abrir o CORE, num terminal da VM: `xhost +local:` (deixa os nós abrirem janelas).

Em cada nó, primeiro `cd /home/core/tp2/Etapa4`:

| Nó | Comando |
|---|---|
| S1 (1.º terminal) | `python3 -u bootstrapper.py --config cenario2.json` |
| S1 (2.º terminal) | `python3 -u ott.py --id O1 --bootstrap 10.0.1.10 --servidor` |
| S2 | `python3 -u ott.py --id O12 --bootstrap 10.0.1.10 --servidor` |
| R1 | `python3 -u ott.py --id O2 --bootstrap 10.0.1.10` |
| R5 | `python3 -u ott.py --id O5 --bootstrap 10.0.1.10` |
| R3 | `python3 -u ott.py --id O6 --bootstrap 10.0.1.10` |
| PC2 | `python3 -u ott.py --id O7 --bootstrap 10.0.1.10 --cliente` |
| PC7 | `python3 -u ott.py --id O4 --bootstrap 10.0.1.10 --cliente` |

Depois, no terminal de cada cliente: `p filme`.

Teclas: `v` vizinhos, `m` métricas, `r` rotas, `p filme` pedir, `s` deixar de ver, `q` sair.

---

## Mensagens (todas UDP 6000, exceto o registo)

| Mensagem | De → para | Quando |
|---|---|---|
| REGISTO / VIZINHOS / SAIDA | nó ↔ bootstrapper (TCP 5000) | ao entrar / ao sair |
| HELLO / ADEUS | nó → vizinhos | a cada 1 s / ao sair |
| PROVA | servidor → todos (inundação controlada) | a cada T (0,5 a 4 s) |
| ALERTA | nó → servidor (pelo melhor vizinho) | quando a rede piora |
| **ANUNCIO** | servidor → todos (inundação controlada) | a cada 2 s |
| **ATIVAR** | cliente → servidor (pelas Origens) | ao pedir e a cada 2 s |
| **DESATIVAR** | nó → a sua Origem | ao deixar de querer |
| **Dados** (`D` + RTP) | servidor → clientes (pelos Destinos) | a cada 50 ms, só com rota ativa |

---

## O que falta

1. O cliente **reavaliar sozinho** os servidores (por exemplo a cada 2 s) e mudar se o outro for claramente melhor (com histerese, para não oscilar).
2. A troca ser **sem cortes**: servidores sincronizados (mesmo frame no mesmo instante) e *make-before-break* (pede o novo, só larga o antigo quando chega o primeiro pacote do novo).
3. **Cenário 3** (Figura 1 completa).
4. **Etapa 5**: testes nos 3 cenários e o teste de degradação (por exemplo, atraso ou perdas na ligação R5–R6) com o cliente a mudar de servidor.
5. Extras da versão `final/` que valham a pena: custo com perdas (`atraso + 500 ms × perdas`), sinal VIVO, registos CSV e gráficos.
6. Relatório (LNCS, máx. 15 páginas, com declaração de uso de IA) e slides do checkpoint 2 (26 nov: Etapas 2 e 3 e vídeo no Cenário 1).
