# Guia passo a passo do TP2 (Serviço OTT)

29/10/2026

O projeto faz-se em seis fases, entre hoje e a defesa a 7 de janeiro. Cada fase diz o que fazer, porquê, como testar e quando está concluída. As escolhas técnicas são as já decididas: Python 3, CORE, UDP no overlay, TCP no bootstrapper e as topologias da pasta `topologias/`.

---

## Estado atual e adaptações (7/11/2026)

| Fase | Estado |
|---|---|
| 0 · Preparar | ✅ Concluída |
| 1 · Overlay | ✅ Concluída e testada nos cenários 1 e 2 |
| 2 · Monitorização | ✅ Concluída (PROVA, média, variação, perdas, ALERTA e periodicidade adaptativa) |
| 3 · Rotas | ⏳ Próxima |
| 4 · Vídeo | ❌ Por fazer |
| 5 · Testes | ❌ Por fazer |

O que mudou em relação ao guia original:

- **A underlay é a `underlay30.xml` do professor.** As ligações entre routers são `192.168.0.x/30` e não `10.X.Y.0/24`. Os IPs dos PCs e dos servidores não mudaram (S1 = `10.0.1.10`, PC2 = `10.0.3.20`, PC5 = `10.0.10.20`…). Há uma cópia com 10 ms em cada ligação entre routers, a `underlay30-10ms.xml`.
- **Os IPs dos routers no guia já não existem.** Exemplos do guia como `10.2.5.2` ou `10.5.8.1` são da underlay antiga. Nos cenários, o O5 (R5) passou a `192.168.0.14`, o O2 (R1) a `10.0.1.1` e o O6 (R3) a `10.0.3.1`.
- **Os nomes das interfaces dos routers são outros.** Por exemplo, no R6 a interface para o R5 é a `eth2` e para o R3 é a `eth1`. Ver sempre o `README-underlay30.txt`.
- **A pasta do projeto na VM é `/home/core/tp2/`**, com `Etapa1/` (versão do checkpoint) e `Etapa2/` (versão atual). Os comandos do guia com `ott/ott.py` e `topologias/overlay/` correspondem a `ott.py` e `cenarioN.json` dentro dessas pastas.
- **A tabela de atrasos esperados da Fase 2 é para o Cenário 3**, que ainda não existe (`cenario3.json` por fazer). No Cenário 2 medimos 20 ms e 40 ms no O6, que batem com o esperado.
- **Ainda não feito da Fase 2:** o registo em CSV (`logs/<id>-metricas.csv`) e o custo combinado `atraso_medio × (1 + perdas)`. Para já, o melhor vizinho é o de menor atraso médio.

---

## Calendário

As Fases 1 a 3 têm de estar prontas até ao checkpoint 2, a 26 de novembro.

| Até | O quê |
|---|---|
| 1 nov | Fase 0 · Preparar |
| 5 nov | Fase 1 · Overlay e Checkpoint 1 (adiado pelo professor) |
| 12 nov | Fase 2 · Monitorização |
| 19 nov | Fase 3 · Rotas |
| 26 nov | Checkpoint 2 (Fase 4 no Cenário 1) |
| 10 dez | Fase 4 · Vídeo nos três cenários |
| 23 dez | Fase 5 · Testes |
| 3 jan, 23h59 | Entrega (relatório e código) |
| 7 jan | Defesa |

A Fase 4 começa a 2 de novembro, em paralelo, porque o vídeo não depende do overlay. O relatório escreve-se ao longo de todo o projeto.

---

## Arquitetura

Todos os nós correm o mesmo `ott.py` (rede, vizinhos, monitorização, rotas); o papel vem dos argumentos.

| Componente | Onde | O que faz |
|---|---|---|
| **Bootstrapper** (TCP 5000) | S1, lê o JSON | REGISTO → lista de VIZINHOS |
| **Servidor** | O1 no S1 (o S2 é igual) | Emissor: um frame RTP a cada 50 ms, só com destinos. Origem das provas e dos anúncios |
| **Nó intermédio** | ex.: O2 no R1 | Copia cada frame para todos os destinos da rota. Reencaminha provas e anúncios, sem repetir |
| **Cliente** | ex.: O7 no PC2 | Leitor: janela Tkinter alimentada por uma fila. Escolhe o servidor de menor custo e envia ATIVAR |

- **Descem pela árvore** (do servidor para os clientes): PROVA, ANUNCIO, DADOS.
- **Sobem salto a salto** (dos clientes para o servidor): ATIVAR, DESATIVAR, ALERTA.
- Tudo em UDP 6000. Entre vizinhos circula ainda um HELLO por segundo, nos dois sentidos. O registo de cada nó no bootstrapper é feito uma vez, ao arrancar.

---

## Fase 0 — Preparar o ambiente

Até domingo, 1 de novembro, a topologia corre no CORE, o vídeo do professor abre a partir de um nó e cada elemento sabe que parte é sua. São um a dois dias de trabalho.

1. **Pôr a VM do CORE a funcionar.** Usem a VM indicada pela UC e vejam a versão no menu de ajuda do CORE. O `topologias/core/underlay.xml` abre no CORE 7 a 9; o `.imn` serve só para a interface antiga.

2. **Criar um repositório Git privado** (GitHub ou GitLab) com a pasta do projeto e cloná-lo dentro da VM. Os nós do CORE partilham o sistema de ficheiros da VM, por isso o código clonado é visível em todos os nós.

3. **Instalar as bibliotecas da janela de vídeo** na VM (fora do CORE) e confirmar que carregam:
   ```bash
   sudo apt install python3-tk python3-pil python3-pil.imagetk
   python3 -c "import tkinter, PIL.ImageTk; print('ok')"
   ```

4. **Testar a rede.** Abram a underlay, iniciem a sessão e esperem 30 a 60 s pelo OSPF. Na shell do PC2 (duplo clique no nó), `ping -c3 10.0.10.20` tem de responder e `traceroute 10.0.10.20` tem de seguir o caminho indicado no README das topologias.

5. **Testar o vídeo a partir de um nó.** O exemplo do professor envia para 127.0.0.1, por isso cliente e servidor correm no mesmo nó. Arranquem primeiro o cliente, que reserva a porta 25000; o vídeo passa uma só vez (25 s). Nas shells dos nós são root e o `~` aponta para `/root`, por isso usem o caminho completo da pasta.
   ```bash
   cd /home/<utilizador>/ProjetoFinal/ProgEx/Python
   python3 Cliente.py &
   python3 Servidor.py movie.Mjpeg
   ```
   Se aparecer «no display name», corram `xhost +local:` num terminal da VM (fora do CORE) e `export DISPLAY=:0` na shell do nó.

   > Nota: o `Cliente.py` desiste ao fim de 0,5 s sem pacotes. Na prática funcionou assim: `python3 Cliente.py & sleep 0.2; python3 Servidor.py movie.Mjpeg`.

6. **Dividir o trabalho.** Com três elementos, esta divisão deixa todos trabalhar em paralelo:
   - **A:** rede, vizinhos e bootstrapper (Fase 1); depois as folhas de arranque e os testes (Fase 5).
   - **B:** monitorização e rotas (Fases 2 e 3).
   - **C:** vídeo e cliente com janela (Fase 4), que não depende das outras fases e pode começar já.

   Revejam o código uns dos outros: na defesa, qualquer elemento pode ter de explicar qualquer parte.

7. **Abrir um registo de uso de IA** (`IA-registo.md`) com data, ferramenta e versão, o que pediram e o que usaram. O relatório exige esta declaração, e reconstruí-la em janeiro é difícil.

8. **Criar a estrutura de pastas:**
   ```
   ProjetoFinal/
     ott/          código do overlay, um módulo por responsabilidade
     topologias/   CORE, JSON dos cenários, diagramas
     logs/         CSV escritos pelos nós durante os testes
     analise/      scripts dos gráficos do relatório
   ```

**Pronto quando:**
- [x] A sessão arranca e o ping do PC2 ao PC5 responde
- [x] O vídeo do professor abre numa janela a partir de um nó do CORE
- [ ] Todos clonaram o repositório na sua VM
- [ ] Tarefas divididas e registo de IA criado

---

## Fase 1 — Construir o overlay (Etapa 1)

No checkpoint 1 mostram os nós a registar-se no bootstrapper, a trocar HELLO e a detetar quem sai. Isto cumpre os requisitos de nós criados e destruídos dinamicamente e de vizinhos mantidos ativos.

1. **Esqueleto do `ott.py`.** Cada nó overlay é um processo com um socket UDP na porta 6000, que envia e recebe ao mesmo tempo (full-duplex). Uma thread lê o socket e entrega cada mensagem ao tratador do seu tipo; o resto do programa só chama `enviar()`.
   ```python
   import json, socket, threading

   PORTA = 6000

   class No:
       def __init__(self, ident):
           self.id = ident
           self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
           self.sock.bind(("0.0.0.0", PORTA))
           self.vizinhos = {}  # id -> {"ip": str, "ultimo": float, "ativo": bool}
           self.lock = threading.Lock()
           self.tratadores = {"HELLO": self.tratar_hello, "ADEUS": self.tratar_adeus}

       def enviar(self, ip, msg):
           self.sock.sendto(b"C" + json.dumps(msg).encode(), (ip, PORTA))

       def receber(self):
           while True:
               dados, (ip, _) = self.sock.recvfrom(65535)
               if dados[:1] == b"C":
                   msg = json.loads(dados[1:])
                   self.tratadores[msg["tipo"]](msg, ip)
               elif dados[:1] == b"D":
                   self.tratar_dados(dados[1:], ip)
   ```
   O primeiro byte separa controlo (`C`, JSON legível no Wireshark) de dados (`D`, binário, Fase 4). Protejam as tabelas com `self.lock`, porque várias threads lhes mexem.

2. **Argumentos.** O mesmo executável serve todos os papéis, como o enunciado exige: `--id`, `--bootstrap <ip>` ou `--config <json>`, e ainda `--servidor <vídeo>` ou `--cliente`. Corram sempre com `python3 -u`, para o terminal mostrar as mensagens na hora.

3. **Primeiro teste com a Estratégia 1 (manual).** Com `--config`, o nó lê os vizinhos diretamente do JSON do cenário, sem bootstrapper. A cada segundo envia `{"tipo": "HELLO", "de": "O5", "t": <time.time()>}` a cada vizinho e escreve o que recebe. Testem com O1 (no S1) e O5 (no R5) do cenário 1: é o teste de HELLO que a Etapa 1 pede.

4. **Bootstrapper (Estratégia 2).** O `ott/bootstrapper.py` corre no S1, escuta TCP 5000 e lê o JSON do cenário. Como o TCP é um fluxo de bytes, cada mensagem é uma linha de JSON terminada em `\n`:
   ```
   nó → bootstrapper:  {"tipo": "REGISTO", "id": "O7"}
   bootstrapper → nó:  {"tipo": "VIZINHOS", "id": "O7", "vizinhos": [{"id": "O5", "ip": "192.168.0.14"}]}
   ```
   Um id que não está no JSON recebe `{"tipo": "ERRO", "motivo": "id desconhecido"}`. Se o bootstrapper não responder, o nó tenta de novo a cada 2 s. O bootstrapper guarda quem se registou e quando, para mostrar na demo quem está no overlay.

5. **Manter os vizinhos com HELLO periódico.** Cada nó envia HELLO a todos os vizinhos a cada 1 s. Um vizinho está ativo se chegou um HELLO nos últimos 3 s; uma thread verifica isto a cada segundo e regista as mudanças («O7 caiu», «O7 voltou»). Como as listas do JSON são simétricas, um nó que arranque tarde é reconhecido logo no primeiro HELLO.

   Guardem também o atraso de cada HELLO (agora − t). Funciona porque todos os nós do CORE partilham o relógio da VM, e serve de medida de estabilidade da vizinhança na Fase 2.

   **Atenção ao IP de origem.** Identifiquem o remetente pelo campo `de` de cada mensagem, nunca pelo IP de origem. Um router tem vários endereços e o kernel usa o da interface de saída. Para os pacotes de dados, que não têm `de`, usem um mapa IP de origem → vizinho aprendido com os HELLO.

6. **Saída limpa.** Ao receber Ctrl+C, o nó envia `{"tipo": "ADEUS", "de": "O5"}` aos vizinhos e `{"tipo": "SAIDA", "id": "O5"}` ao bootstrapper. Os vizinhos marcam-no inativo de imediato; uma morte abrupta é apanhada pelo limite de 3 s.

7. **Comandos de teclado para a demo.** Uma thread lê o teclado: `v` mostra os vizinhos, `r` as rotas, `m` as métricas e `q` sai. Mostrar as tabelas a pedido é o que permite provar cada etapa na avaliação.

8. **Testar nos cenários 1 e 2.** Na shell de cada nó, entrem na pasta do projeto e arranquem por esta ordem:
   ```
   S1:   python3 -u bootstrapper.py --config cenario1.json
   S1:   python3 -u ott.py --id O1 --bootstrap 10.0.1.10     (segunda shell do S1)
   R5:   python3 -u ott.py --id O5 --bootstrap 10.0.1.10
   PC2:  python3 -u ott.py --id O7 --bootstrap 10.0.1.10
   PC5:  python3 -u ott.py --id O11 --bootstrap 10.0.1.10
   ```
   Depois matem o O7 e vejam o O5 marcá-lo inativo em 3 s; voltem a arrancá-lo; por fim arranquem o O12 no S2, o servidor que se junta mais tarde. Cada nó do CORE tem a sua própria pilha de rede, por isso todos podem usar a porta 6000.

Para o checkpoint 1, levem 3 a 4 diapositivos: decisões (Python, UDP + TCP, Estratégia 2, formato das mensagens), topologia, demo, dificuldades e próximos passos.

**Pronto quando:**
- [x] HELLO trocado entre dois nós com a Estratégia 1
- [x] Os nós registam-se no bootstrapper e recebem os vizinhos certos
- [x] A saída de um nó é detetada em 3 s, com e sem ADEUS
- [x] Demo dos cenários 1 e 2 ensaiada para o checkpoint 1

---

## Fase 2 — Monitorizar a rede (Etapa 2)

No fim desta fase, cada nó sabe, para cada servidor, o atraso médio, os saltos, as perdas e por que vizinho chega melhor. É a base para escolher rotas e servidor na Fase 3. Alvo: 12 de novembro.

1. **Mensagem de teste (PROVA).** Cada servidor envia-a a todos os vizinhos a cada T segundos:
   ```json
   {"tipo": "PROVA", "de": "O1", "servidor": "O1", "inicio": 1793350000.0, "seq": 57, "saltos": 0, "t_envio": 1793350123.456}
   ```
   Tem os quatro campos exigidos (servidor, identificador `seq`, saltos e instante de envio). O `inicio` é o instante em que o servidor arrancou: sem ele, um servidor reiniciado volta ao `seq` 0 e os nós descartariam as provas como antigas. O `de` é reescrito em cada salto com quem reencaminha.

2. **Inundação controlada.** Quando chega uma PROVA vinda do vizinho V:
   - Registem sempre a medida do par (servidor, V): atraso agora − `t_envio` e saltos + 1.
   - Reenviem só se o `seq` for maior do que o último visto desse servidor (com o mesmo `inicio`): uma cópia para cada vizinho ativo exceto V, com saltos + 1.

   A regra 2 impede ciclos: cada prova atravessa cada ligação virtual no máximo uma vez em cada sentido. A regra 1 guarda medidas por todos os vizinhos que enviaram cópia, e são essas alternativas que permitem mudar de rota depressa.
   ```python
   def tratar_prova(self, msg, ip):
       v, s = msg["de"], msg["servidor"]
       self.metricas.registar(s, v, atraso=time.time() - msg["t_envio"],
                              saltos=msg["saltos"] + 1, seq=msg["seq"])
       if self.e_nova(s, msg["inicio"], msg["seq"]):
           msg["de"], msg["saltos"] = self.id, msg["saltos"] + 1
           for outro in self.vizinhos_ativos():
               if outro != v:
                   self.enviar(self.vizinhos[outro]["ip"], msg)
   ```

3. **Métricas por par (servidor, vizinho).** Guardem, para cada par:
   - **atraso médio**, por média móvel exponencial: `media = 0.8 * media + 0.2 * amostra` (suaviza o jitter e reage em poucas provas, como o RTT do TCP);
   - **variação (jitter):** média móvel de |amostra − média|;
   - **perdas:** fração de `seq` em falta nas últimas 20 provas desse servidor;
   - **validade:** sem provas por esse vizinho há mais de 3 × T, o par deixa de contar.

   Combinem tudo num custo único, usado na Fase 3: `custo = atraso_medio * (1 + perdas)`, com desempate pelos saltos. Justifiquem a fórmula no relatório.

4. **Melhor vizinho de retorno.** Para cada servidor, é o vizinho com menor custo válido. É a origem por omissão das rotas na Fase 3 e o caminho por onde seguem os alertas.

5. **Periodicidade adaptativa.** O intervalo T de cada servidor varia entre 0,5 s e 4 s e começa em 1 s.
   - Um nó deteta degradação quando uma amostra passa 1,5 × a média (com pelo menos +5 ms) ou quando faltam `seq`. Envia então `{"tipo": "ALERTA", "de": "O9", "servidor": "O1", "detetado_por": "O9", "motivo": "atraso"}` ao melhor vizinho de retorno, que o passa adiante até ao servidor. Cada nó envia no máximo um alerta por servidor a cada 2 s.
   - O servidor, ao receber um alerta, põe T = 0,5 s. Após 10 s sem alertas, duplica T, até 4 s.

   Assim reage depressa quando algo muda e gasta pouco quando está estável. No cenário 3, cada prova gera no máximo 32 mensagens (16 ligações virtuais × 2 sentidos).

6. **Registar em CSV.** Cada nó escreve `logs/<id>-metricas.csv` com `t, servidor, vizinho, amostra_ms, media_ms, saltos, perdas`. Os gráficos da Fase 5 saem destes ficheiros.

7. **Validar com valores esperados.** Abram a underlay com 10 ms em cada ligação entre routers e corram o cenário 3. Comecem só com o S1, como o enunciado sugere, e depois juntem o S2. Valores esperados (do guia original, a confirmar na underlay30):

   | Nó (máquina) | Atraso esperado desde S1 | Desde S2 |
   |---|---|---|
   | O1 (S1) | 0 ms | 30 ms |
   | O2 (R1) | 0 ms | 30 ms |
   | O3 (PC1) | 0 ms | 30 ms |
   | O4 (PC7) | 20 ms | 50 ms |
   | O5 (R5) | 20 ms | 10 ms |
   | O6 (R3) | 20 ms | 10 ms |
   | O7 (PC2) | 20 ms | 10 ms |
   | O8 (PC3) | 20 ms | 10 ms |
   | O9 (R10) | 40 ms | 30 ms |
   | O10 (R6) | 30 ms | 0 ms |
   | O11 (PC5) | 40 ms | 30 ms |
   | O12 (S2) | 30 ms | 0 ms |
   | O13 (PC4) | 30 ms | 0 ms |

   Desvios de 1 a 2 ms são o processamento em Python; um desvio de 10 ms ou mais aponta para um erro. Esta tabela, com os valores medidos ao lado, é um bom resultado para o relatório.

8. **Testar a periodicidade.** Com tudo a correr, ponham 100 ms na ligação R2–R5 (duplo clique na ligação, no CORE). Os nós a jusante devem enviar alertas e o S1 deve passar a T = 0,5 s; depois de retirarem o atraso, T deve voltar a subir.

**Pronto quando:**
- [x] O comando `m` mostra atraso, saltos e perdas por servidor e vizinho
- [ ] Os valores medidos batem com a tabela (±2 ms) — feito no Cenário 2, falta o Cenário 3
- [x] Nenhuma prova circula em ciclo
- [x] T desce para 0,5 s depois de uma degradação e volta a subir

---

## Fase 3 — Construir as rotas (Etapa 3)

No fim desta fase, um cliente pede o fluxo e o pedido sobe pelo melhor caminho até ao servidor, ativando a rota em cada nó. Os dados passam uma só vez em cada ligação partilhada. Alvo: 19 de novembro.

1. **Anúncio do fluxo (ANUNCIO).** Cada servidor envia-o a cada 2 s e logo ao arrancar:
   ```json
   {"tipo": "ANUNCIO", "de": "O1", "servidor": "O1", "inicio": 1793350000.0, "seq": 12, "fluxo": "filme", "saltos": 0}
   ```
   Usa a mesma inundação controlada da PROVA. Antes de reenviar, cada nó soma 1 a `saltos`: é a atualização da métrica que o enunciado pede. As provas medem a qualidade; os anúncios dizem que conteúdos existem e onde.

2. **Tabela de rotas.** Uma entrada por par (servidor, fluxo), criada inativa com o primeiro ANUNCIO:
   ```python
   from dataclasses import dataclass, field
   from typing import Dict, Optional

   @dataclass
   class Rota:
       servidor: str                  # "O1"
       fluxo: str                     # "filme"
       origem: Optional[str] = None   # vizinho a montante, a caminho do servidor
       custo: float = float("inf")    # custo da origem atual (Fase 2)
       destinos: Dict[str, float] = field(default_factory=dict)  # vizinho a jusante -> último ATIVAR
       estado: str = "inativa"
   ```
   O comando `r` mostra cada entrada no formato do enunciado: `{Fonte: S1, Fluxo: filme, Origem: O1, Métrica: 1, Destinos: O3, O4, O5, O6, Estado: ativa}`.

3. **Escolher a origem.** A origem é o melhor vizinho de retorno da Fase 2. Enquanto não houver medidas, usem o vizinho de onde chegou o ANUNCIO com menos saltos. Mudem de origem só quando a nova for pelo menos 20 % melhor em 3 avaliações seguidas, ou de imediato se a atual morreu: isto evita oscilações causadas pelo jitter.

4. **Ativar pelo percurso inverso (ATIVAR).** O cliente escolhe o servidor de menor custo para o fluxo e envia à origem dessa rota:
   ```json
   {"tipo": "ATIVAR", "de": "O7", "fluxo": "filme", "servidor": "O1", "caminho": ["O7"]}
   ```
   Um nó X que receba ATIVAR de C:
   - Junta C aos destinos, com a hora atual.
   - Se a rota estava inativa, marca-a ativa e envia o seu próprio ATIVAR à sua origem, com X acrescentado ao caminho.
   - Se X é o servidor, começa a enviar o fluxo aos destinos (Fase 4).

   Se X já estiver no caminho, há um ciclo transitório: descartem a mensagem e registem o caso.

5. **Estado suave (soft state).** Cada nó com destinos, ou com um cliente local, repete o ATIVAR a cada 2 s. Um destino sem ATIVAR há 6 s é retirado; uma rota sem destinos fica inativa e deixa de refrescar a montante. O `{"tipo": "DESATIVAR", "de": "O7", "fluxo": "filme", "servidor": "O1"}` retira de imediato, quando um cliente sai ou um nó muda de caminho. Assim, mensagens UDP perdidas e ramos mortos resolvem-se sozinhos.

6. **Regra de reencaminhamento (usada na Fase 4).** Um pacote de dados de (S, F) que chegue da origem é copiado para cada destino; pacotes vindos de outros vizinhos são descartados, o que evita duplicados e ciclos. A exceção é a mudança de caminho do passo 7, em que se aceita das duas origens e se reencaminha cada número de sequência uma só vez.

7. **Mudar de caminho ou de servidor sem cortes (make-before-break).** Quando um nó escolhe uma nova origem, ou um cliente um novo servidor:
   1. Envia ATIVAR pela nova origem.
   2. Mantém a antiga até chegar o primeiro pacote pela nova (no máximo 1 s).
   3. Só então envia DESATIVAR à antiga.

   É isto que permite a troca «sem interrupção percetível» que o teste final pede. O cliente usa o mesmo mecanismo para passar do S1 para o S2.

8. **Testar no cenário 2, só com o S1.** O C1 (O7) pede o fluxo e o `r` em O2, O6 e O5 mostra que rotas estão ativas. Depois o C2 (O4) pede também: no O2, a rota de S1 passa a ter destinos O5 e O6, a replicação do exemplo do enunciado. Antes do vídeo, testem o reencaminhamento com pacotes `D` pequenos, como um contador por segundo.

**Pronto quando:**
- [ ] As rotas aparecem inativas com o primeiro ANUNCIO
- [ ] O ATIVAR constrói a árvore e o `r` mostra os destinos certos
- [ ] No cenário 2, o O2 replica e a ligação O1–O2 leva uma só cópia
- [ ] A saída de um cliente poda o ramo em 6 s
- [ ] A morte de um nó intermédio faz os vizinhos mudarem de origem

---

## Fase 4 — Transmitir o vídeo (Etapa 4)

No fim desta fase, o `movie.Mjpeg` sai dos servidores, atravessa a árvore e aparece numa janela em cada cliente. Alvo: vídeo no cenário 1 até ao checkpoint 2, a 26/11/2026, e nos três cenários até 10 de dezembro.

O vídeo de teste tem 500 frames JPEG de 5 a 14 KB (8,5 KB em média): 25 s a 20 frames por segundo. Cada cópia ocupa cerca de 1,4 Mbit/s.

1. **Reutilizar o código de apoio.** Copiem `VideoStream.py` e `RtpPacket.py` do `ProgEx/Python` para `ott/` sem alterações e citem a origem no relatório. O `Servidor.py` e o `ClienteGUI.py` servem de modelo, mas precisam das mudanças dos passos 2 e 5.

2. **Emissor no servidor.** Substituam o ciclo do `Servidor.py` por um que:
   - carrega os 500 frames para memória ao arrancar (4 MB), o que torna trivial repetir o vídeo em ciclo;
   - calcula o frame a partir do relógio, `k = int(time.time() / 0.05)`, e usa `seq = k % 65536`;
   - só envia quando a rota (servidor, filme) tem destinos;
   - mantém a cadência somando 50 ms ao instante previsto, em vez de esperar 50 ms (o `event.wait(0.05)` original vai-se atrasando).

   Com o frame calculado pelo relógio, S1 e S2 enviam o mesmo frame no mesmo instante e com o mesmo `seq`, porque no CORE partilham o relógio. O cliente pode trocar de servidor sem saltos no vídeo; numa rede real seria preciso NTP.
   ```python
   def emitir(self, frames):
       proximo = time.time()
       while True:
           k = int(proximo / 0.05)
           rtp = RtpPacket()
           rtp.encode(2, 0, 0, 0, k % 65536, 0, 26, int(self.id[1:]), frames[k % len(frames)])
           pacote = b"D" + bytes([len(b"filme")]) + b"filme" + rtp.getPacket()
           for destino in self.rotas.destinos(self.id, "filme"):
               self.sock.sendto(pacote, (self.vizinhos[destino]["ip"], PORTA))
           proximo += 0.05
           time.sleep(max(0, proximo - time.time()))
   ```
   O `RtpPacket.encode` não aceita `seq` acima de 65535 (daí o `% 65536`) e põe no timestamp os segundos inteiros, por isso a ordem dos frames vem do `seq`. O SSRC leva o número do servidor (1 para O1, 12 para O12).

3. **Formato do pacote de dados:** `D` (1 byte), comprimento do nome do fluxo (1 byte), nome do fluxo e pacote RTP (cabeçalho de 12 bytes + JPEG). O servidor de origem é o SSRC do RTP, por isso não é preciso repeti-lo.

4. **Reencaminhar nos nós intermédios.** No `tratar_dados`, leiam o fluxo e o SSRC, encontrem a rota (servidor, fluxo) e apliquem a regra da Fase 3: aceitar só da origem e copiar para cada destino. O vizinho que enviou descobre-se pelo mapa IP de origem → vizinho da Fase 1. Se o nó também for cliente, entrega o frame ao leitor.

5. **Cliente com janela.** Adaptem o `ClienteGUI.py`, corrigindo quatro problemas do original:
   - Atualiza a janela a partir da thread de rede, e o Tkinter não suporta isso. A thread de rede deve pôr os frames numa `queue.Queue`, e a janela lê-os com `root.after(20, ...)`.
   - O socket tem um limite de 0,5 s e, quando se esgota, é fechado de vez: qualquer pausa mata a receção. No overlay, o cliente recebe pelo socket do próprio nó e não precisa de outro.
   - Descarta frames com `seq` menor ou igual ao último, o que congela a imagem quando o `seq` dá a volta aos 65535. Comparem em aritmética modular.
   - Escreve cada frame num ficheiro `cache-*.jpg`; leiam-no da memória com `io.BytesIO`. Também usa `tkMessageBox`, que em Python 3 é `tkinter.messagebox`.
   ```python
   def atualizar(self):
       try:
           while True:
               seq, servidor, jpeg = self.fila.get_nowait()
               if self.ultimo is None or 0 < (seq - self.ultimo) % 65536 < 32768:
                   self.ultimo, self.servidor = seq, servidor
                   foto = ImageTk.PhotoImage(Image.open(io.BytesIO(jpeg)))
                   self.ecra.configure(image=foto)
                   self.ecra.image = foto
       except queue.Empty:
           pass
       self.estado.configure(text=f"servidor O{self.servidor} · frame {self.ultimo}")
       self.master.after(20, self.atualizar)
   ```
   Ponham dois botões, **Ver** (envia ATIVAR) e **Parar** (envia DESATIVAR), e uma linha com o servidor ativo: na demo, a troca de servidor vê-se no ecrã.

6. **Contar com a fragmentação IP.** Cada frame é maior do que o MTU de 1500 bytes, por isso o IP parte-o em 4 a 10 fragmentos. Perder um fragmento perde o frame inteiro: com 5 % de perdas numa ligação, cerca de um quarto dos frames não chega. É esperado; expliquem-no no relatório ao mostrar o teste de degradação.

7. **Testar.** No cenário 1 só com o S1, os dois clientes veem o vídeo e o S1 envia uma só cópia, para o O5. Confirmem no Wireshark, na interface do S1: cerca de 1,4 Mbit/s, não 2,8. Depois arranquem o O12 no S2: os dois clientes devem passar para o S2 (30 ms contra 40 ms), e o S1 deixa de emitir quando a rota expira. No fim, corram o cenário 3 com os seis clientes.

**Pronto quando:**
- [ ] Vídeo contínuo, em ciclo, nos 2 clientes do cenário 1
- [ ] O servidor só emite quando tem destinos
- [ ] Uma só cópia por ligação virtual, confirmada no Wireshark
- [ ] Vídeo nos 6 clientes do cenário 3
- [ ] A janela mostra o servidor ativo

---

## Fase 5 — Testes e validação final (Etapa 5)

A avaliação final pede testes nos cenários 1, 2 e 3 e um teste extra: degradar uma ligação e mostrar o servidor alternativo a entrar sem interromper o vídeo. Alvo: testes e gráficos prontos até 23 de dezembro.

1. **Folha de arranque por cenário.** Escrevam, para cada cenário, o comando de cada nó do CORE pela ordem de arranque: bootstrapper, servidores, nós intermédios e clientes. Evita enganos na demo.

2. **Registos dos clientes.** Cada cliente escreve também `logs/<id>-rececao.csv` com `t, seq, servidor` por frame recebido. Junto com as métricas da Fase 2 e as mudanças de rota, estes ficheiros contam a história de cada teste.

3. **Gráficos para o relatório.** Um `analise/graficos.py` (matplotlib) desenha, para um cliente, o atraso medido de cada servidor ao longo do tempo, o servidor ativo e os frames recebidos por segundo. Marquem com uma linha vertical o instante da degradação.

4. **Testes por cenário**, sempre com a underlay de 10 ms, para os atrasos terem significado:

   | Cenário | O que mostrar |
   |---|---|
   | 1 (`cenario1.json`) | registo e vizinhos; métricas; árvore com replicação no O5; vídeo em 2 clientes; o S2 junta-se e os clientes passam para ele (30 ms contra 40 ms) |
   | 2 (`cenario2.json`) | replicação no O2; caminho alternativo pelo triângulo O2–O5–O6; com o S2 ligado ao O5, o C1 fica no S1 (20 ms) e o C2 passa para o S2 (20 ms contra 30 ms) |
   | 3 (`cenario3.json`) | 6 clientes e 2 servidores; escolha de servidor por cliente; teste de degradação |

   No cenário 3, os atrasos da Fase 2 preveem esta divisão: C1 (O3) e C6 (O4) ficam no S1; C2 (O7), C3 (O8), C4 (O13) e C5 (O11) ficam no S2. Mostrar essa divisão no relatório prova que a escolha é feita pela métrica.

5. **Teste de ativação do servidor alternativo (cenário 1).** É a versão mais clara do teste extra, porque um servidor parado passa a emitir. Com os dois clientes no S2 e o S1 sem destinos, esperem 30 s para terem uma referência. Depois degradem a ligação R6 → R5, que só o S2 usa, na shell do R6 (na underlay30 a `eth2` do R6 é a interface para o R5):
   ```bash
   tc qdisc replace dev eth2 root netem delay 150ms loss 5%
   ```
   Esperado: os alertas põem T = 0,5 s, o custo do S2 dispara e os clientes enviam ATIVAR para o S1, que passa a emitir; só depois enviam DESATIVAR para o S2. A imagem não deve congelar. Após 60 s, retirem a degradação com `tc qdisc del dev eth2 root` e vejam os clientes voltar ao S2. Em vez do `tc`, podem fazer duplo clique na ligação no CORE e mudar atraso e perdas.

6. **Teste de degradação no cenário 3.** Com os 6 clientes a ver, degradem a ligação R6 → R3 (na underlay30, a `eth1` do R6), que leva o S2 até ao O6. O C2 e o C3 (O7 e O8) devem passar para o S1, a 20 ms pelo O2, sem mexer nos restantes clientes. Preencham esta tabela com os valores medidos:

   | Cliente | Antes | Durante | Depois | Tempo até trocar |
   |---|---|---|---|---|
   | C2 (O7) | S2, ≈ 10 ms | S1, ≈ 20 ms | S2, ≈ 10 ms | |
   | C3 (O8) | S2, ≈ 10 ms | S1, ≈ 20 ms | S2, ≈ 10 ms | |

7. **Testes de robustez**, que valorizam a solução. Matem o O5 no cenário 3: se o O9 recebia por ele, passa a receber pelo O10. Matem o S2: os seus clientes passam para o S1, aqui com uma pausa de alguns segundos, porque o servidor desapareceu sem aviso. Reiniciem nós: voltam a entrar pelo bootstrapper.

8. **Gravar a demo.** Gravem o ecrã da VM durante um teste completo. Se a demo ao vivo falhar a 7 de janeiro, a gravação salva a apresentação.

**Pronto quando:**
- [ ] Folhas de arranque dos 3 cenários
- [ ] Teste de ativação do servidor alternativo no cenário 1, com gráficos
- [ ] Teste de degradação no cenário 3, com a tabela preenchida
- [ ] Testes de robustez (nó intermédio e servidor)
- [ ] Demo gravada

---

## Referência — Mensagens e parâmetros do protocolo

Todas as mensagens entre nós vão em datagramas UDP para a porta 6000; só o registo usa TCP 5000. O primeiro byte de cada datagrama é `C` (controlo, JSON) ou `D` (dados, binário). Estas duas tabelas são a base das secções de protocolo e de implementação do relatório.

| Mensagem | Transporte | De → para | Campos | Quando |
|---|---|---|---|---|
| REGISTO | TCP 5000 | nó → bootstrapper | id | ao arrancar; repete a cada 2 s se falhar |
| VIZINHOS | TCP 5000 | bootstrapper → nó | id, vizinhos [{id, ip}] | resposta ao REGISTO |
| ERRO | TCP 5000 | bootstrapper → nó | motivo | id desconhecido |
| SAIDA | TCP 5000 | nó → bootstrapper | id | ao terminar |
| HELLO | UDP 6000 | nó → cada vizinho | de, t | a cada 1 s |
| ADEUS | UDP 6000 | nó → cada vizinho | de | ao terminar |
| PROVA | UDP 6000 | servidor → todos, por inundação | de, servidor, inicio, seq, saltos, t_envio, intervalo | a cada T (0,5 a 4 s) |
| ALERTA | UDP 6000 | nó → servidor, pelo melhor vizinho de retorno | de, servidor, detetado_por, motivo | quando a métrica piora; no máximo 1 a cada 2 s |
| ANUNCIO | UDP 6000 | servidor → todos, por inundação | de, servidor, inicio, seq, fluxo, saltos | a cada 2 s |
| ATIVAR | UDP 6000 | cliente → servidor, salto a salto | de, fluxo, servidor, caminho | a cada 2 s enquanto houver interesse |
| DESATIVAR | UDP 6000 | nó → a sua origem | de, fluxo, servidor | ao sair ou mudar de caminho |
| DADOS | UDP 6000 | servidor → clientes, pela árvore | D, fluxo, pacote RTP (seq, SSRC = servidor, JPEG) | a cada 50 ms |

| Parâmetro | Valor | Porquê |
|---|---|---|
| Intervalo de HELLO | 1 s | deteta falhas em 3 s com pouco tráfego |
| Vizinho dado como morto | 3 s sem HELLO | tolera 2 HELLO perdidos seguidos |
| Intervalo de PROVA (T) | 0,5 a 4 s, adaptativo | reage depressa a mudanças e gasta pouco quando estável |
| Média móvel do atraso | peso 0,2 na amostra nova | suaviza o jitter e acompanha mudanças em cerca de 5 provas |
| Histerese | 20 % melhor em 3 avaliações seguidas | evita trocas de origem ou de servidor por ruído |
| Intervalo de ANUNCIO | 2 s | fluxos e servidores novos aparecem em 2 s ou menos |
| ATIVAR: refrescamento e expiração | 2 s e 6 s | tolera 2 mensagens perdidas seguidas |
| Cadência do vídeo | 50 ms (20 frames por segundo) | a do `movie.Mjpeg` |
| Portas | TCP 5000 (bootstrapper), UDP 6000 (overlay) | as dos JSON dos cenários |

---

## Relatório, apresentação e entrega

Entregam até 3/01/2027, às 23h59, um zip com o relatório e o código, e defendem a 7/01/2027 com uma demo ao vivo. A solução final vale 60 % da nota, os checkpoints 25 % e o acompanhamento semanal 15 %.

1. **Escrever o relatório à medida.** No fim de cada fase, escrevam a secção dela: decisões, mensagens e parâmetros. Em dezembro só falta juntar, rever e acrescentar os resultados.

2. **Usar o modelo LNCS** («Springer LNCS» no Overleaf), com 15 páginas no máximo e a estrutura pedida:
   - Introdução
   - Arquitetura da solução
   - Especificação dos protocolos: formato das mensagens (tabela de referência) e interações, com diagramas de sequência do registo, da ativação e da troca de servidor
   - Implementação: módulos, threads, bibliotecas e a tabela de parâmetros
   - Testes e resultados: atrasos esperados contra medidos, gráficos dos testes de degradação, figuras das topologias
   - Declaração de uso de IA e responsabilidade
   - Conclusões e trabalho futuro (por exemplo: bootstrapper que escolhe vizinhos ativos, correção de erros contra perdas, vários fluxos)

3. **Declaração de uso de IA.** É obrigatória e lista as ferramentas e versões usadas, os prompts e respostas relevantes, onde foram aplicados e uma declaração de responsabilidade total. O `IA-registo.md` da Fase 0 dá o material. Na defesa, cada elemento tem de explicar qualquer parte do código.

4. **Submeter no Blackboard** o `SPM-TP2-PLx-Gy.zip` (x = turno, y = grupo), com `SPM-TP2-PLx-Gy-Rel.pdf` e `SPM-TP2-PLx-Gy-Codigo.zip` lá dentro. Antes de entregar, descompactem o zip numa pasta limpa e corram o cenário 1 a partir dela.

5. **Preparar a demo** com um roteiro que siga as etapas, ajustado ao tempo que o docente der:
   1. Topologia no CORE, bootstrapper e nós a entrar (overlay).
   2. Tabelas de vizinhos e de métricas (`v`, `m`).
   3. Clientes a pedir o fluxo e tabelas de rotas ativas (`r`).
   4. Vídeo nos clientes, com o servidor ativo visível na janela.
   5. Degradação ao vivo e troca de servidor sem corte.

   Cada elemento apresenta uma parte. Tenham a gravação da Fase 5 pronta como plano B.

6. **Checkpoints.** No checkpoint 1 mostram as Fases 0 e 1; no checkpoint 2, as Fases 2 e 3 e o vídeo no cenário 1. Em cada um, o enunciado pede o trabalho feito, as dificuldades atuais e os próximos passos.

**Pronto quando:**
- [ ] Secções escritas à medida que as fases terminam
- [ ] Relatório com 15 páginas ou menos, no modelo LNCS
- [ ] Declaração de uso de IA completa
- [ ] Zip com os nomes certos, testado e submetido
- [ ] Demo ensaiada com todos os elementos
