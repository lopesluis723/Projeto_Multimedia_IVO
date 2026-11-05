# TP2 SPM (serviço OTT com overlay no CORE): ponto da situação

Atualizado a 1 de novembro de 2026. Feito pelo Luís.

**5 de novembro:** as ligações entre routers passaram de `10.X.Y.0/24` para subredes **/30** em `192.168.0.0/26` (ficheiro `underlay:30.xml`). Os IPs dos nós overlay que estão em routers (O2, O5, O6) foram atualizados nos JSON. As LANs não mudaram.

Este texto resume o que já está feito, como está feito e o que falta. Serve para o grupo perceber o estado do trabalho e também pode ser dado a uma IA como contexto para continuar.

---

## 1. Resumo rápido

- **Fase 0 (preparação): concluída.**
- **Fase 1 (overlay, Etapa 1 do enunciado): concluída e testada no CORE**, nos cenários 1 e 2.
- **Falta para o checkpoint 1 (5 nov):** só os 3 a 4 slides (decisões, topologia, demo, dificuldades, próximos passos). Os prints já estão tirados.
- **Próximo passo depois do checkpoint:** Fase 2 (monitorização com mensagens de teste por inundação controlada).

Seguimos o plano do guia "Guia passo a passo do TP2", com algumas adaptações (ver secção 7).

---

## 2. Decisões técnicas tomadas

| Decisão | Escolha | Porquê |
|---|---|---|
| Linguagem | Python 3 | O código de apoio do vídeo (ProgEx) está em Python |
| Transporte no overlay | **UDP, porta 6000** | Tempo real: mais vale perder um pacote do que esperar por ele. HELLO repete-se a cada 1 s |
| Transporte no registo | **TCP, porta 5000** | A lista de vizinhos tem de chegar de certeza e só é pedida uma vez |
| Construção do overlay | **Estratégia 2 (bootstrapper)**, com a Estratégia 1 (manual) também disponível | É o que o enunciado sugere (`ott <bootstrapper>`) |
| Formato das mensagens | JSON, precedido de 1 byte `C` (controlo). O byte `D` fica reservado para os dados de vídeo (Fase 4) | Fácil de ler no Wireshark e de estender |
| Identificação do remetente | Campo `"de"` dentro da mensagem, **nunca o IP de origem** | Um router tem vários IPs e o kernel usa o da interface de saída (visto nos testes: o O5 aparecia no PC2 com o IP da interface de saída, e não com o configurado; com o novo endereçamento o configurado é 192.168.0.14) |

---

## 3. Ficheiros

```
tp2/
├── ott.py            nó overlay (o mesmo executável para todos os papéis)
├── bootstrapper.py   bootstrapper (Estratégia 2), corre no S1
├── cenario1.json     overlay do Cenário 1
├── cenario2.json     overlay do Cenário 2
├── underlay:30.xml   underlay da Figura 1 para o CORE, ligações em /30 (USAR ESTE)
└── underlay.xml      underlay antiga, ligações em 10.X.Y.0/24 (já não corresponde aos JSON)
```

Na VM, os ficheiros estão em `/home/core/tp2/`. Os nós do CORE partilham o sistema de ficheiros da VM.

---

## 4. Underlay (rede física no CORE)

É a parte de baixo da Figura 1 do enunciado: R1 a R10, PC1 a PC8, S1, S2 e 5 switches. Os routers usam OSPF (vem por defeito no CORE).

**Endereçamento**
- Ligações entre routers: subredes **/30** (máscara 255.255.255.252, wildcard 0.0.0.3) tiradas seguidas de `192.168.0.0/26`. Em cada ligação RX–RY (X<Y), RX fica com o 1.º IP útil e RY com o 2.º. Sobra `192.168.0.60/30` livre.
- LANs dos PCs: `10.0.X.0/24`, gateway `.1` no router (não mudaram).

| # | Ligação | Subrede | Lado A | Lado B |
|---|---|---|---|---|
| 1 | R1–R2 | 192.168.0.0/30 | R1 eth1 .1 | R2 eth0 .2 |
| 2 | R2–R3 | 192.168.0.4/30 | R2 eth1 .5 | R3 eth1 .6 |
| 3 | R2–R4 | 192.168.0.8/30 | R2 eth2 .9 | R4 eth1 .10 |
| 4 | R2–R5 | 192.168.0.12/30 | R2 eth3 .13 | R5 eth0 .14 |
| 5 | R3–R6 | 192.168.0.16/30 | R3 eth2 .17 | R6 eth1 .18 |
| 6 | R4–R5 | 192.168.0.20/30 | R4 eth2 .21 | R5 eth1 .22 |
| 7 | R4–R7 | 192.168.0.24/30 | R4 eth3 .25 | R7 eth0 .26 |
| 8 | R5–R6 | 192.168.0.28/30 | R5 eth2 .29 | R6 eth2 .30 |
| 9 | R5–R8 | 192.168.0.32/30 | R5 eth3 .33 | R8 eth0 .34 |
| 10 | R5–R9 | 192.168.0.36/30 | R5 eth4 .37 | R9 eth0 .38 |
| 11 | R6–R9 | 192.168.0.40/30 | R6 eth3 .41 | R9 eth1 .42 |
| 12 | R7–R8 | 192.168.0.44/30 | R7 eth1 .45 | R8 eth1 .46 |
| 13 | R7–R10 | 192.168.0.48/30 | R7 eth2 .49 | R10 eth1 .50 |
| 14 | R8–R9 | 192.168.0.52/30 | R8 eth2 .53 | R9 eth2 .54 |
| 15 | R8–R10 | 192.168.0.56/30 | R8 eth3 .57 | R10 eth2 .58 |

Em todos os routers, a `eth0` é a LAN (R1, R3, R4, R6, R10) ou a primeira ligação da tabela (R2, R5, R7, R8, R9).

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

**Atenção:** os nomes das interfaces dos routers (eth0, eth1…) **não coincidem** com os do guia. Por exemplo, no R6 a `eth0` é a LAN, a ligação ao R3 é a `eth1` e a ligação ao R5 é a `eth2`. Ver sempre a tabela acima.

---

## 5. Overlay (ficheiros dos cenários)

Formato dos JSON (o mesmo serve para a Estratégia 1 e para o bootstrapper):
```json
{
  "bootstrapper": "10.0.1.10",
  "nos": {
    "O5": {"maquina": "R5", "ip": "192.168.0.14", "vizinhos": ["O1", "O7", "O11", "O12"]}
  }
}
```

**Cenário 1** (1 servidor, 1 nó intermédio, 2 clientes, e depois o S2)

| Nó | Máquina | Papel | Vizinhos |
|---|---|---|---|
| O1 | S1 | servidor 1 | O5 |
| O5 | R5 (192.168.0.14) | intermédio | O1, O7, O11, O12 |
| O7 | PC2 | cliente C1 | O5 |
| O11 | PC5 | cliente C2 | O5 |
| O12 | S2 | servidor 2 (entra depois) | O5 |

**Cenário 2** (1 servidor, 3 intermédios em triângulo, 2 clientes, e depois o S2 ligado a um intermédio)

| Nó | Máquina | Papel | Vizinhos |
|---|---|---|---|
| O1 | S1 | servidor 1 | O2 |
| O2 | R1 (192.168.0.1) | intermédio | O1, O5, O6 |
| O6 | R3 (192.168.0.6) | intermédio | O2, O5, O7 |
| O5 | R5 (192.168.0.14) | intermédio | O2, O6, O4, O12 |
| O7 | PC2 | cliente C1 | O6 |
| O4 | PC7 | cliente C2 | O5 |
| O12 | S2 | servidor 2 (entra depois) | O5 |

---

## 6. Como funciona o código

### `ott.py`
- Um socket **UDP** em `0.0.0.0:6000` (recebe por qualquer IP da máquina, importante nos routers).
- Tabela de vizinhos: `id -> {"ip", "ultimo", "ativo", "atraso"}`, protegida por um `threading.Lock`.
- Um dicionário `tratadores` liga cada `tipo` de mensagem à sua função. Para acrescentar mensagens novas (PROVA, ANUNCIO, ATIVAR…), basta criar a função e registá-la aí.
- **3 threads:**
  - `receber`: lê o socket, verifica o byte `C` e chama o tratador do `tipo`;
  - `ciclo_hello`: envia HELLO a todos os vizinhos a cada 1 s;
  - `vigiar`: a cada 1 s, marca como inativo um vizinho sem HELLO há mais de 3 s.
- Thread principal: lê o teclado. `v` mostra os vizinhos e `q` sai.
- Ao sair: envia `ADEUS` aos vizinhos e `SAIDA` ao bootstrapper.
- Argumentos: `--id` (obrigatório) e **um** de `--config <json>` (Estratégia 1) ou `--bootstrap <ip>` (Estratégia 2).
- Se o bootstrapper não responder, tenta de novo a cada 2 s. Se recusar o id, termina.

### `bootstrapper.py`
- Socket **TCP** em `0.0.0.0:5000`, uma thread por ligação.
- Lê o JSON do cenário. Cada mensagem é uma linha de JSON terminada em `\n`.
- `REGISTO` com id conhecido → responde `VIZINHOS` com `[{id, ip}]` e guarda o nó como registado.
- `REGISTO` com id desconhecido → responde `ERRO`.
- `SAIDA` → retira o nó da lista.
- Teclado: `l` lista os nós no overlay e `q` sai.

### Mensagens implementadas

| Mensagem | Transporte | De → para | Campos | Quando |
|---|---|---|---|---|
| REGISTO | TCP 5000 | nó → bootstrapper | tipo, id | ao arrancar (repete a cada 2 s se falhar) |
| VIZINHOS | TCP 5000 | bootstrapper → nó | tipo, id, vizinhos [{id, ip}] | resposta ao REGISTO |
| ERRO | TCP 5000 | bootstrapper → nó | tipo, motivo | id desconhecido |
| SAIDA | TCP 5000 | nó → bootstrapper | tipo, id | ao sair |
| HELLO | UDP 6000 | nó → cada vizinho | tipo, de, t (hora de envio) | a cada 1 s |
| ADEUS | UDP 6000 | nó → cada vizinho | tipo, de | ao sair |

O atraso do HELLO (`agora − t`) já é medido e guardado. Funciona porque todos os nós do CORE partilham o relógio da VM. Pode ser reaproveitado na Fase 2.

---

## 7. Diferenças em relação ao guia

- O guia fala de uma pasta `topologias/` com ficheiros que não existiam. A underlay e os cenários foram criados agora (secções 4 e 5).
- Nomes das interfaces dos routers diferentes do guia (ver secção 4).
- Por agora o código está todo numa pasta `tp2/`, sem a divisão em módulos do guia.
- Comandos `r` (rotas) e `m` (métricas) ainda não existem. São das Fases 2 e 3.

---

## 8. Como correr (exemplo: Cenário 1 com bootstrapper)

Abrir `underlay:30.xml` (CORE 7 ou mais recente), carregar em ▶ e esperar 30 a 60 s pelo OSPF. Para confirmar, no PC2: `ping -c 2 10.0.10.20` (PC5) e `ping -c 2 192.168.0.14` (R5).

Em cada nó (duplo-clique), primeiro `cd /home/core/tp2`. Depois:

| Ordem | Nó | Comando |
|---|---|---|
| 1 | S1 (janela 1) | `python3 -u bootstrapper.py --config cenario1.json` |
| 2 | S1 (janela 2) | `python3 -u ott.py --id O1 --bootstrap 10.0.1.10` |
| 3 | R5 | `python3 -u ott.py --id O5 --bootstrap 10.0.1.10` |
| 4 | PC2 | `python3 -u ott.py --id O7 --bootstrap 10.0.1.10` |
| 5 | PC5 | `python3 -u ott.py --id O11 --bootstrap 10.0.1.10` |
| depois | S2 | `python3 -u ott.py --id O12 --bootstrap 10.0.1.10` |

Os ids começam pela **letra O**, não pelo número zero.

Para a Estratégia 1, trocar `--bootstrap 10.0.1.10` por `--config cenario1.json` e não arrancar o bootstrapper.

---

## 9. Testes feitos (com prints)

**Fase 0**
- Underlay a funcionar: ping e traceroute do PC2 (10.0.3.20) ao PC5 (10.0.10.20).
- Programa UDP simples (`teste.py`, Etapa 0) entre o S1 e o PC5.
- `python3-pil` e `python3-pil.imagetk` instalados. O exemplo do professor (`Cliente.py` + `Servidor.py movie.Mjpeg`) passa o vídeo num nó do CORE.
  - Nota: o `Cliente.py` do professor desiste ao fim de 0,5 s sem pacotes. Tem de se arrancar o servidor logo a seguir: `python3 Cliente.py & sleep 0.2; python3 Servidor.py movie.Mjpeg`. Na Fase 4 isto tem de ser corrigido (ver guia).

**Fase 1**
- Cenário 1 com a Estratégia 1 e com a Estratégia 2: todos os vizinhos ativos (tabela `v` no R5).
- Saída limpa: `q` no PC2 → o R5 mostra `saiu (ADEUS)` e o bootstrapper mostra `O7 saiu do overlay`.
- Morte súbita: fechar a janela do PC2 → o R5 mostra `caiu (sem HELLO ha 3 s)`.
- O S2 (O12) junta-se mais tarde → registado no bootstrapper e ativo no R5.
- Cenário 2 com bootstrapper: 6 nós registados e o O2 (R1) com O1, O5 e O6 ativos.

---

## 10. O que falta

**Para o checkpoint 1 (5 nov)**
- 3 a 4 slides: decisões (secção 2), topologia (underlay e overlay dos cenários), demo e prints, dificuldades e próximos passos.

**Depois (segundo o guia)**
- **Fase 2 (até 12 nov):** mensagem PROVA enviada pelos servidores por inundação controlada (servidor, seq, saltos, t_envio). Métricas por (servidor, vizinho): atraso médio, saltos e perdas. Periodicidade adaptativa com ALERTA. Comando `m`.
- **Fase 3 (até 19 nov):** ANUNCIO, tabela de rotas (servidor, fluxo, origem, métrica, destinos, estado), ATIVAR/DESATIVAR pelo percurso inverso. Comando `r`.
- **Fase 4 (pode começar já, em paralelo):** vídeo com o código do ProgEx a passar pelo overlay. Pacotes com o byte `D`.
- **Fase 5:** testes nos 3 cenários e teste de degradação.
- **Relatório:** LNCS, máximo 15 páginas, com a declaração de uso de IA.

---

## 11. Uso de IA (para a declaração do relatório)

- Ferramenta: Claude (Opus 5.5).
- Usado para: gerar a underlay do CORE, o `ott.py`, o `bootstrapper.py` e os JSON dos cenários, e para explicar os conceitos.
- Verificação: todo o código foi testado no CORE pelo grupo (secção 9).

---

## 12. Notas para quem continuar o código (pessoa ou IA)

- Manter a porta UDP 6000, o byte `C`/`D` e o JSON com o campo `"tipo"`.
- Identificar o remetente sempre pelo campo `"de"`.
- Acrescentar mensagens novas criando `tratar_<tipo>()` e registando-a em `self.tratadores`.
- Proteger as tabelas partilhadas com `self.lock`.
- Usar sempre `python3 -u` nos nós, para o output aparecer na hora.
- A VM tem Python 3.10. Evitar sintaxe mais recente.
