# Guia passo a passo: pôr o TP2 a funcionar no XubunCORE

Escrito a 9 de novembro de 2026 para a versão final do código (pasta `final/`).

Este guia explica **tudo, desde o zero**, como se nunca tivesses mexido no CORE nem num terminal. Se seguires os passos pela ordem, no fim tens:

- a rede do enunciado (Figura 1) a correr no CORE;
- o overlay a construir-se sozinho (bootstrapper, vizinhos, HELLO);
- a monitorização a medir atrasos (PROVA, ALERTA);
- as rotas a ativarem-se quando um cliente pede o vídeo (ANUNCIO, ATIVAR, DESATIVAR);
- o vídeo `movie.Mjpeg` a aparecer numa janela em cada cliente;
- o teste de degradação: estragas uma ligação e os clientes mudam de servidor **sem o vídeo parar**;
- gráficos e tabelas para o relatório.

> **Como ler este guia.** Os blocos cinzentos são comandos: escreve-os (ou copia-os) **exatamente** como estão e carrega em **Enter** no fim. As caixas «✅ Deves ver» dizem o que tem de aparecer. As caixas «❓ Se correr mal» dizem o que fazer quando não aparece.

---

## Índice

0. [Palavras que vais encontrar](#0-palavras-que-vais-encontrar)
1. [Conhecer a VM e o terminal](#1-conhecer-a-vm-e-o-terminal)
2. [Pôr o projeto dentro da VM](#2-pôr-o-projeto-dentro-da-vm)
3. [Instalar o que falta (só uma vez)](#3-instalar-o-que-falta-só-uma-vez)
4. [Pôr o vídeo no sítio certo](#4-pôr-o-vídeo-no-sítio-certo)
5. [Abrir o CORE e arrancar a rede](#5-abrir-o-core-e-arrancar-a-rede)
6. [Antes de cada teste (ritual de 1 minuto)](#6-antes-de-cada-teste-ritual-de-1-minuto)
7. [Cenário 1, passo a passo](#7-cenário-1-passo-a-passo)
8. [Teste de degradação no Cenário 1](#8-teste-de-degradação-no-cenário-1)
9. [Testes de robustez](#9-testes-de-robustez-matar-nós)
10. [Cenário 2](#10-cenário-2)
11. [Cenário 3 (a Figura 1 completa)](#11-cenário-3-a-figura-1-completa)
12. [Gráficos e tabelas para o relatório](#12-gráficos-e-tabelas-para-o-relatório)
13. [Atalho opcional: abrir todos os terminais de uma vez](#13-atalho-opcional-abrir-todos-os-terminais-de-uma-vez)
14. [Como funciona, explicado de forma simples](#14-como-funciona-explicado-de-forma-simples)
15. [O que quer dizer cada linha que aparece no terminal](#15-o-que-quer-dizer-cada-linha-que-aparece-no-terminal)
16. [Problemas comuns e soluções](#16-problemas-comuns-e-soluções)
17. [Preparar a entrega](#17-preparar-a-entrega)

---

## 0. Palavras que vais encontrar

| Palavra | O que é, em palavras simples |
|---|---|
| **VM** (máquina virtual) | Um computador «de mentira» que corre dentro do teu. O XubunCORE é uma VM com o Linux Xubuntu e o CORE já instalados. |
| **CORE** | Um programa que desenha e simula uma rede inteira (routers, PCs, ligações) dentro da VM. Cada router ou PC do desenho é um «mini-computador» a sério. |
| **Nó** | Cada caixinha do desenho do CORE (R1, PC2, S1…). |
| **Underlay** | A rede «física»: os routers, PCs e cabos do desenho do CORE. É a parte de baixo da Figura 1. |
| **Overlay** | A nossa rede «por cima»: programas `ott.py` a correr em alguns nós, que falam entre si. É a parte de cima da Figura 1. |
| **Nó overlay (O1, O5…)** | Um programa `ott.py` a correr num nó do CORE. O nome começa pela **letra O** (não é o número zero!). |
| **Terminal** | Uma janela preta onde se escrevem comandos. |
| **Comando** | Uma linha de texto que mandas o computador executar, carregando em Enter. |
| **Pasta** | O mesmo que «diretório»: um sítio onde estão ficheiros. |
| **Bootstrapper** | O programa que diz a cada nó overlay quem são os seus vizinhos. Corre no S1. |
| **Servidor** | O nó que tem o vídeo e o envia (O1 no S1 e O12 no S2). |
| **Cliente** | O nó que quer ver o vídeo e abre uma janela (O7 no PC2, por exemplo). |
| **Nó intermédio** | Um nó overlay que só passa os dados de uns para outros (O5 no router R5, por exemplo). |

---

## 1. Conhecer a VM e o terminal

### 1.1 Ligar a VM

1. Abre o programa onde tens a VM (no teu Mac é o **VMware Fusion**).
2. Escolhe a VM do XubunCORE e carrega em ▶ (Play).
3. Espera até aparecer o ambiente de trabalho do Xubuntu (o fundo com a barra em cima ou em baixo).
4. Se pedir utilizador e password: o utilizador costuma ser `core`. A password é a que a UC indicou (em muitas VMs do XubunCORE também é `core`).

### 1.2 Abrir um terminal da VM

Vais precisar de dois tipos de terminal. **Não os confundas:**

| Tipo | Como se abre | Para que serve | Como se reconhece |
|---|---|---|---|
| **Terminal da VM** | Menu do Xubuntu → *Terminal Emulator* (ou **Ctrl + Alt + T**) | instalar coisas, copiar ficheiros, fazer gráficos | a linha começa por `core@...:~$` |
| **Terminal de um nó** | No CORE, com a rede a correr, **duplo clique** num nó | correr o `ott.py` dentro desse router/PC | a linha começa por `root@PC2:...#` (com o nome do nó) |

Abre agora um **terminal da VM** (Ctrl + Alt + T).

### 1.3 Regras de ouro do terminal

- Escreve o comando e carrega em **Enter**.
- **Colar** num terminal do Xubuntu é **Ctrl + Shift + V** (não é Ctrl + V!). Também podes clicar com o botão direito e escolher *Paste*.
- Nos terminais dos nós do CORE (que são janelas `xterm`), cola-se com o **botão do meio do rato** (ou **Shift + Insert**).
- Se um programa estiver a correr e quiseres pará-lo: **Ctrl + C**.
- O símbolo `~` quer dizer «a minha pasta pessoal» (`/home/core`).
- Para saber em que pasta estás: `pwd`. Para ver o que tem a pasta: `ls`.

> 💡 **Dica:** abre este guia **dentro da VM** (por exemplo no Firefox ou no editor Mousepad). Assim podes copiar e colar os comandos sem passar texto entre o Mac e a VM.

---

## 2. Pôr o projeto dentro da VM

O objetivo deste passo é ficares com a pasta do projeto em **`/home/core/tp2`** dentro da VM, com esta estrutura:

```
/home/core/tp2/
├── final/              <- a versão final do código (é esta que vais usar)
│   ├── ott.py          <- o nó overlay (servidor, cliente e intermédio são o mesmo programa)
│   ├── bootstrapper.py
│   ├── leitor.py       <- a janela do vídeo
│   ├── RtpPacket.py, VideoStream.py
│   ├── cenario1.json, cenario2.json, cenario3.json
│   ├── lancar.sh       <- atalho opcional (secção 13)
│   ├── video/          <- aqui vai ficar o movie.Mjpeg
│   └── analise/        <- scripts dos gráficos
├── topologias/         <- as redes do CORE (underlay30.xml e underlay30-10ms.xml)
├── etapa0/, etapa1/, etapa2/   <- versões antigas (histórico, não precisas de mexer)
└── GUIA-PASSO-A-PASSO-XUBUNCORE.md   <- este guia
```

Escolhe **um** dos três métodos.

### Método A: pelo GitHub (o mais fácil se a VM tiver Internet)

1. No teu Mac, põe esta pasta do projeto no repositório GitHub do grupo (o mesmo de onde veio o `Projeto_Multimedia_IVO-main`). Se não sabes usar o `git`, no site do GitHub abre o repositório → **Add file** → **Upload files** → arrasta para lá as pastas e ficheiros → **Commit changes**.
2. Na VM, num terminal da VM, escreve (troca `CONTA` pelo nome da conta do GitHub onde está o repositório):
   ```bash
   cd ~
   git clone https://github.com/CONTA/Projeto_Multimedia_IVO.git tp2
   ```
   Se o repositório for privado, o GitHub pede utilizador e um *token* em vez da password. Se isso te complicar, usa o método B ou C.

### Método B: pasta partilhada do VMware Fusion

1. No Mac, com a VM ligada: menu **Virtual Machine → Settings… → Sharing**.
2. Liga **Enable Shared Folders** e carrega em **+** para escolher a pasta do projeto (`Projeto_Multimedia_IVO-main`).
3. Na VM, num terminal da VM:
   ```bash
   ls /mnt/hgfs/
   ```
   Se aparecer o nome da pasta, salta para o passo 4. Se não aparecer nada, monta a partilha:
   ```bash
   sudo mkdir -p /mnt/hgfs
   sudo vmhgfs-fuse .host:/ /mnt/hgfs -o allow_other
   ls /mnt/hgfs/
   ```
4. Copia a pasta para dentro da VM (é melhor trabalhar numa cópia local do que na partilha):
   ```bash
   cp -r /mnt/hgfs/Projeto_Multimedia_IVO-main ~/tp2
   ```

### Método C: pen USB ou e-mail

1. No Mac, comprime a pasta do projeto num `.zip` (botão direito → *Compress*).
2. Passa o `.zip` para a VM (pen USB ligada à VM, ou envia-o para ti por e-mail e descarrega-o no Firefox da VM).
3. Na VM, com o `.zip` na pasta `Downloads`:
   ```bash
   cd ~
   unzip ~/Downloads/Projeto_Multimedia_IVO-main.zip
   mv Projeto_Multimedia_IVO-main tp2
   ```

### Verificar (para qualquer método)

```bash
ls /home/core/tp2/final
```

✅ **Deves ver** (a ordem pode variar): `RtpPacket.py  VideoStream.py  analise  bootstrapper.py  cenario1.json  cenario2.json  cenario3.json  lancar.sh  leitor.py  ott.py  video`

❓ **Se correr mal:** se aparecer `No such file or directory`, a pasta ficou com outro nome ou noutro sítio. Escreve `ls ~` para veres o que lá está e muda o nome com `mv NOME_QUE_APARECE ~/tp2`. Se já existir uma pasta `~/tp2` antiga (do checkpoint), muda-lhe primeiro o nome: `mv ~/tp2 ~/tp2-antigo`.

Por fim, garante que o atalho pode ser executado (só é preciso uma vez):

```bash
chmod +x /home/core/tp2/final/lancar.sh
```

---

## 3. Instalar o que falta (só uma vez)

O código usa só Python 3 (já vem na VM) e três bibliotecas:

| Biblioteca | Para quê |
|---|---|
| `python3-tk` | desenhar a janela do cliente |
| `python3-pil` e `python3-pil.imagetk` | abrir as imagens JPEG do vídeo e pô-las na janela |
| `python3-matplotlib` | fazer os gráficos para o relatório |

Num **terminal da VM**:

```bash
sudo apt update
sudo apt install -y python3-tk python3-pil python3-pil.imagetk python3-matplotlib
```

O `sudo` vai pedir a password da VM. Enquanto a escreves **não aparece nada** no ecrã (nem asteriscos). É normal: escreve-a e carrega em Enter.

Confirma que ficou tudo bem:

```bash
python3 -c "import tkinter, PIL.ImageTk, matplotlib; print('tudo ok')"
```

✅ **Deves ver:** `tudo ok`

❓ **Se correr mal:** se aparecer `ModuleNotFoundError`, repete o `sudo apt install`. Se o `apt` disser que não consegue ligar-se à Internet, verifica a rede da VM (no VMware: *Virtual Machine → Network Adapter → Share with my Mac*).

---

## 4. Pôr o vídeo no sítio certo

O vídeo de teste do enunciado é o `movie.Mjpeg`, que vem no `ProgEx.zip` do professor. O servidor vai procurá-lo em `/home/core/tp2/final/video/movie.Mjpeg`.

### 4.1 Se a VM tiver Internet

Num **terminal da VM**:

```bash
cd ~
wget https://marco.uminho.pt/disciplinas/ESR/ProgEx.zip
unzip -o ProgEx.zip -d ProgEx
find ~/ProgEx -name movie.Mjpeg
```

O último comando diz onde ficou o vídeo (por exemplo `/home/core/ProgEx/ProgEx/Python/movie.Mjpeg`). Copia-o para a pasta do projeto, **trocando o caminho pelo que te apareceu**:

```bash
cp /home/core/ProgEx/ProgEx/Python/movie.Mjpeg /home/core/tp2/final/video/
```

> Se já tinhas o ProgEx na VM (o grupo usou-o na Fase 0, em `~/ProjetoFinal/ProgEx/Python`), basta: `cp ~/ProjetoFinal/ProgEx/Python/movie.Mjpeg /home/core/tp2/final/video/`

### 4.2 Verificar

```bash
ls -l /home/core/tp2/final/video/
```

✅ **Deves ver** o `movie.Mjpeg` com cerca de 4 MB (4 300 000 bytes, mais coisa menos coisa), e também o `teste.Mjpeg` e o `gerar_video.py`.

### 4.3 Plano B: vídeo de teste

O `teste.Mjpeg` (já incluído) é um vídeo com o número de cada frame em grande. Serve para ver na janela que o vídeo não salta quando o cliente muda de servidor. Se não conseguires o `movie.Mjpeg`, podes usá-lo no lugar dele:

```bash
cp /home/core/tp2/final/video/teste.Mjpeg /home/core/tp2/final/video/movie.Mjpeg
```

(Se o apagares, voltas a criá-lo com `python3 /home/core/tp2/final/video/gerar_video.py`.)

---

## 5. Abrir o CORE e arrancar a rede

### 5.1 Abrir o CORE

1. No ambiente de trabalho da VM, faz duplo clique no ícone do **CORE**. Se não houver ícone, num terminal da VM escreve `core-gui` e carrega em Enter (deixa esse terminal aberto).
2. Abre-se a janela do CORE, com uma área branca de desenho e uma barra de ferramentas à esquerda.

❓ **Se aparecer um erro a dizer que não consegue ligar ao daemon** (o «motor» do CORE): fecha o CORE e, num terminal da VM, escreve:

```bash
sudo systemctl start core-daemon
```

Depois volta a abrir o CORE. (Em VMs mais antigas o comando é `sudo service core-daemon start`.)

### 5.2 Abrir a topologia (a rede da Figura 1)

1. No CORE: menu **File → Open…**
2. Vai à pasta `/home/core/tp2/topologias/`.
3. Escolhe **`underlay30-10ms.xml`** e carrega em **Open**.

> **Qual escolher?** Usa sempre a **`underlay30-10ms.xml`** nos testes: cada ligação entre routers tem 10 ms de atraso, e assim os atrasos medidos têm significado (dá para prever 20 ms, 30 ms, 40 ms…). A `underlay30.xml` é igual, mas sem atrasos.

✅ **Deves ver** o desenho com R1 a R10, PC1 a PC8, S1, S2 e cinco switches.

### 5.3 Arrancar a rede

1. Carrega no botão verde **▶ (Start the session)**, no topo da barra da esquerda.
2. Os nós ficam com outro aspeto e aparece um botão vermelho ■ (Stop).
3. **Espera 1 minuto.** Os routers precisam de tempo para combinar os caminhos entre si (protocolo OSPF). Se testares antes, nada funciona.

### 5.4 Testar a rede (o «ping»)

1. Faz **duplo clique no PC2**. Abre-se um terminal preto: é o terminal **do nó PC2**.
2. Escreve:
   ```bash
   ping -c3 10.0.10.20
   ```
   (`10.0.10.20` é o PC5, do outro lado da rede.)

✅ **Deves ver** três linhas `64 bytes from 10.0.10.20: ... time=8x ms` e no fim `0% packet loss`. O tempo anda pelos 80 ms porque o caminho tem 4 ligações de 10 ms, para lá e para cá.

❓ **Se aparecer `Network is unreachable` ou `100% packet loss`:** espera mais um minuto e repete. Se continuar, pára a sessão (botão vermelho ■) e volta a arrancá-la (▶).

> **Coisa importante sobre os nós:** dentro de um nó és o utilizador `root`, mas os ficheiros são os mesmos da VM. Por isso a pasta `/home/core/tp2/final` existe em **todos** os nós, e qualquer alteração que faças aparece logo em todos.

---

## 6. Antes de cada teste (ritual de 1 minuto)

Faz isto **sempre** antes de começar um cenário:

1. **Deixar os nós abrirem janelas no ecrã.** Num **terminal da VM** (não de um nó):
   ```bash
   xhost +local:
   ```
   ✅ Deves ver: `non-network local connections being added to access control list`.
   (É preciso uma vez sempre que ligas a VM. Sem isto, a janela do vídeo dos clientes não abre.)

2. **Apagar os registos do teste anterior**, para os gráficos não misturarem testes:
   ```bash
   rm -f /home/core/tp2/final/logs/*.csv
   ```
   (Se disser `Permission denied`, usa `sudo rm -f /home/core/tp2/final/logs/*.csv`.)

3. **A rede do CORE tem de estar a correr** (botão ▶ carregado há mais de 1 minuto).

---

## 7. Cenário 1, passo a passo

### 7.1 O que é o Cenário 1

```
            O7 (PC2) = cliente C1
           /
O1 (S1) — O5 (R5)
servidor   intermédio
           \
            O11 (PC5) = cliente C2

e mais tarde:  O12 (S2) = servidor 2, também ligado ao O5
```

| Nó overlay | Máquina do CORE | Papel | Vizinhos |
|---|---|---|---|
| O1 | S1 | servidor 1 | O5 |
| O5 | R5 | intermédio | O1, O7, O11, O12 |
| O7 | PC2 | cliente C1 | O5 |
| O11 | PC5 | cliente C2 | O5 |
| O12 | S2 | servidor 2 (entra depois) | O5 |

### 7.2 Folha de arranque do Cenário 1

Abre os terminais **por esta ordem**. Em **cada** terminal de nó, a primeira coisa a escrever é sempre:

```bash
cd /home/core/tp2/final
```

e só depois o comando da tabela.

| Ordem | Duplo clique em | Comando (depois do `cd`) | Para quê |
|---|---|---|---|
| 1 | **S1** | `python3 -u bootstrapper.py --config cenario1.json` | o bootstrapper |
| 2 | **S1** outra vez (abre um 2.º terminal) | `python3 -u ott.py --id O1 --bootstrap 10.0.1.10 --servidor` | servidor 1 |
| 3 | **R5** | `python3 -u ott.py --id O5 --bootstrap 10.0.1.10` | nó intermédio |
| 4 | **PC2** | `python3 -u ott.py --id O7 --bootstrap 10.0.1.10 --cliente` | cliente C1 |
| 5 | **PC5** | `python3 -u ott.py --id O11 --bootstrap 10.0.1.10 --cliente` | cliente C2 |
| depois | **S2** | `python3 -u ott.py --id O12 --bootstrap 10.0.1.10 --servidor` | servidor 2 |

O que quer dizer cada pedaço do comando:

- `python3 -u ott.py` → corre o nosso programa (o `-u` faz as mensagens aparecerem logo, sem atraso);
- `--id O7` → o nome deste nó overlay (**letra O**);
- `--bootstrap 10.0.1.10` → o IP do bootstrapper (o S1). O nó pergunta-lhe quem são os vizinhos;
- `--servidor` → este nó tem o vídeo e envia-o;
- `--cliente` → este nó quer ver o vídeo (abre uma janela e começa logo a pedi-lo).

### 7.3 Arrancar, um a um

**Passo 1, o bootstrapper (S1, 1.º terminal).** Duplo clique no S1 e escreve:

```bash
cd /home/core/tp2/final
python3 -u bootstrapper.py --config cenario1.json
```

✅ Deves ver: `[*] bootstrapper na porta TCP 5000, 5 nos no cenario  (l = nos registados, q = sair)`

**Passo 2, o servidor O1 (S1, 2.º terminal).** Faz **outra vez** duplo clique no S1 (abre-se um segundo terminal do mesmo nó) e escreve:

```bash
cd /home/core/tp2/final
python3 -u ott.py --id O1 --bootstrap 10.0.1.10 --servidor
```

✅ Deves ver:
```
[*] registado no bootstrapper 10.0.1.10: vizinhos O5
[*] video movie.Mjpeg: 500 frames (25 s, repete em ciclo)
[*] O1 (SERVIDOR) na porta UDP 6000   (v = vizinhos, m = metricas, r = rotas, h = ajuda, q = sair)
```

**Passo 3, o nó intermédio O5 (R5).**

```bash
cd /home/core/tp2/final
python3 -u ott.py --id O5 --bootstrap 10.0.1.10
```

✅ Deves ver, passados 1 a 3 segundos:
```
[+] vizinho O1 ativo (10.0.1.10)
[r] nova rota: fluxo 'filme' do servidor O1 (inativa), anunciada por O1
[~] rota O1/filme: origem - -> O1 (primeira origem)
```
A rota aparece **inativa**: o O5 já sabe que o S1 tem o «filme», mas ainda ninguém o pediu.

**Passo 4, o cliente O7 (PC2).**

```bash
cd /home/core/tp2/final
python3 -u ott.py --id O7 --bootstrap 10.0.1.10 --cliente
```

✅ Deves ver, em poucos segundos:
- no terminal do PC2: `[v] servidor do video: - -> O1 (primeiro servidor)`;
- **abre-se uma janela** com o vídeo e, por baixo, `Servidor ativo: O1   frame ...   20 frames/s`;
- no terminal do R5: `[>] rota O1/filme: novo destino O7` e `[r] rota O1/filme ativa`;
- no terminal do O1: `[>] servidor: passo a emitir 'filme' (destinos: O5)`.

O pedido do cliente subiu pelo caminho inverso (PC2 → R5 → S1) e foi ativando a rota em cada nó.

❓ Se a janela não abrir e aparecer `nao consegui abrir a janela de video`: fizeste o `xhost +local:` da secção 6? O cliente continua a funcionar sem janela, só com texto. Fecha-o com `q` e volta a arrancá-lo depois do `xhost`.

**Passo 5, o cliente O11 (PC5).**

```bash
cd /home/core/tp2/final
python3 -u ott.py --id O11 --bootstrap 10.0.1.10 --cliente
```

✅ Abre-se uma segunda janela com o vídeo. As janelas podem abrir uma por cima da outra: arrasta-as pela barra do título.

### 7.4 Ver o que está a acontecer (as teclas)

Em qualquer terminal de nó overlay podes escrever uma letra e carregar em Enter:

| Tecla | Mostra |
|---|---|
| `v` | os **vizinhos** (ativos ou não, atraso do HELLO, quantas vezes caíram) |
| `m` | as **métricas** da monitorização (atraso médio, variação, perdas e custo até cada servidor) |
| `r` | a **tabela de rotas** (no formato do enunciado) e, nos clientes, o servidor escolhido |
| `a` / `p` | (só clientes) **ver** / **parar** o vídeo (o mesmo que os botões Ver e Parar da janela) |
| `x` | põe uma **marca** no registo (usa-a no instante em que estragares uma ligação) |
| `h` | ajuda |
| `q` | **sair** (avisa os vizinhos e o bootstrapper) |

No bootstrapper, `l` lista os nós registados.

**Experimenta agora:** escreve `r` no terminal do **R5**.

✅ Deves ver algo como:
```
Tabela de rotas de O5 (uma entrada por fluxo):
  {Fonte: O1, Fluxo: filme, Origem: O1, Metrica: 1 salto(s), 20.4 ms, Destinos: O11, O7, Estado: ativa}
```
Isto quer dizer: os pacotes do fluxo «filme» do servidor O1 chegam ao O5 vindos do O1, e o O5 **replica-os** para O7 e O11. O S1 envia **uma só cópia** e é o O5 que a duplica. É a ideia central do enunciado.

Escreve `m` no terminal do **PC2**.

✅ Deves ver algo como:
```
Servidor O1:  PROVA a cada 2 s,  perdas 0% (ultimas 20 PROVAs)
  por O5   media   40.31 ms (ultima   40.52)  variacao  0.30  perdas   0%  custo   40.31  2 saltos  <- melhor
```
40 ms faz sentido: S1 → R5 são 2 ligações (R1-R2-R5) e R5 → PC2 mais 2 (R5-R2-R3), 4 × 10 ms = 40 ms. O valor exato pode variar 1 a 2 ms.

### 7.5 (Opcional) Provar que o S1 envia uma só cópia

Num terminal **novo** do S1 (duplo clique outra vez no S1):

```bash
a=$(cat /sys/class/net/eth0/statistics/tx_bytes); sleep 5; b=$(cat /sys/class/net/eth0/statistics/tx_bytes); echo "S1 envia $(( (b-a)*8/5/1000 )) kbit/s"
```

✅ Deves ver cerca de **1400 kbit/s** (1,4 Mbit/s): uma cópia do vídeo. Se o S1 mandasse uma cópia a cada cliente, seriam 2800. (Com o vídeo de teste `teste.Mjpeg`, que tem frames mais pequenos, são cerca de 950 kbit/s.)

(Também podes usar o Wireshark no S1, mas este comando é mais rápido.)

### 7.6 O servidor S2 junta-se

Agora o segundo servidor entra. Duplo clique no **S2**:

```bash
cd /home/core/tp2/final
python3 -u ott.py --id O12 --bootstrap 10.0.1.10 --servidor
```

✅ Em cerca de 10 a 20 segundos, nos terminais dos clientes (PC2 e PC5) deves ver:
```
[v] servidor do video: O1 -> O12 (30.3 ms contra 40.2 ms)
[v] troca sem cortes concluida: ja chega video de O12, larguei O1
```
e na janela passa a aparecer `Servidor ativo: O12`. **O vídeo não para.**

Porquê? O S2 está mais perto: S2 → R5 é 1 ligação (10 ms) e R5 → cliente são 2 (20 ms), ou seja 30 ms, contra os 40 ms do S1. O cliente só troca porque o S2 é pelo menos 20% melhor, em 3 medições seguidas (a «histerese», que evita trocas por causa de ruído).

✅ No terminal do O1 (S1) deves ver `[>] servidor: sem destinos, deixo de emitir`: o S1 deixou de gastar rede, porque já ninguém lhe pede o vídeo.

Confirma com `r` no PC2:
```
  {Fonte: O1, Fluxo: filme, Origem: O5, Metrica: 2 salto(s), 40.2 ms, Destinos: -, Estado: inativa}
  {Fonte: O12, Fluxo: filme, Origem: O5, Metrica: 2 salto(s), 30.3 ms, Destinos: - (cliente local), Estado: ativa}
Cliente (a ver): fluxo 'filme' do servidor O12  |  alternativas: O1 40.2 ms  |  20.0 frames/s
```

**Pronto: o Cenário 1 está a funcionar.** Não feches nada: o teste seguinte usa estes mesmos terminais.

---

## 8. Teste de degradação no Cenário 1

É o «teste adicional» obrigatório do enunciado: estragamos de propósito uma ligação da underlay e mostramos que o sistema **deteta**, **reage** e **muda de servidor sem o vídeo parar**.

Vamos estragar a ligação **R6 → R5**, que só o S2 usa (no R6, essa é a interface **`eth2`**; ver `topologias/README-underlay30.txt`).

### 8.1 Situação de partida

Os dois clientes estão a ver o vídeo do **S2 (O12)** (secção 7.6). Espera pelo menos 30 segundos assim, para os gráficos terem uma referência «antes».

### 8.2 Marcar o instante

Nos terminais dos clientes (PC2 e PC5), escreve `x` e Enter. Fica registado «este é o momento da degradação», e os gráficos desenham uma linha vermelha nesse instante.

### 8.3 Estragar a ligação

1. Duplo clique no **R6** (abre o terminal do router R6).
2. Primeiro vê o que já lá está:
   ```bash
   tc qdisc show dev eth2
   ```
   **Toma nota do que aparece.** Há duas possibilidades:
   - aparece `qdisc netem ... delay 10ms` → o CORE pôs o atraso de 10 ms dentro do nó (CORE 8/9);
   - aparece outra coisa (`noqueue`, `pfifo_fast`…) → o CORE pôs o atraso fora do nó (CORE 7).
3. Agora estraga a ligação: 150 ms de atraso e 5% de pacotes perdidos no sentido R6 → R5:
   ```bash
   tc qdisc replace dev eth2 root netem delay 150ms loss 5%
   ```

### 8.4 O que deves ver (em 2 a 6 segundos)

- No **R5** (O5): `[!] rede piorou (atraso 151 ms (media 10 ms) por O12): ALERTA para O12 via O12`. O O5 notou que as PROVAs do S2 chegam muito mais tarde. (Os números exatos variam de teste para teste; o que interessa é a amostra ficar muito acima da média.)
- No **S2** (O12): `[!] ALERTA de O5 (...): PROVA a cada 0.5 s`. O servidor passa a enviar PROVAs mais depressa para acompanhar a situação (periodicidade adaptativa).
- Nos **clientes**:
  ```
  [v] servidor do video: O12 -> O1 (40.3 ms contra 128.6 ms)
  [v] troca sem cortes concluida: ja chega video de O1, larguei O12
  ```
- Na **janela**: `Servidor ativo: O1`, e o vídeo continua.
- No **S1** (O1): `[>] servidor: passo a emitir 'filme'`. O servidor alternativo foi ativado.
- No **S2**: `[>] servidor: sem destinos, deixo de emitir`.

> Pode haver um pequeno salto na imagem **no próprio instante** em que estragas a ligação: os frames que já iam a caminho levam de repente +140 ms. Isso acontece antes de qualquer deteção ser possível e explica-se no relatório. A **troca** de servidor em si não corta o vídeo (o cliente só larga o S2 depois de chegar o primeiro frame do S1: *make-before-break*).

Escreve `m` e `r` no PC2 para veres as métricas «durante» a degradação (custo até O12 muito alto).

### 8.5 Repor a ligação

Espera uns 60 segundos e depois, no terminal do **R6**:

- se no passo 8.3 apareceu `delay 10ms`:
  ```bash
  tc qdisc replace dev eth2 root netem delay 10ms
  ```
- se no passo 8.3 apareceu outra coisa:
  ```bash
  tc qdisc del dev eth2 root
  ```

Confirma com `tc qdisc show dev eth2` que ficou como no início.

✅ Em 15 a 30 segundos os clientes voltam ao S2: `[v] servidor do video: O1 -> O12 (...)`. A volta é de propósito mais lenta do que a fuga: a média do atraso precisa de várias PROVAs para descer, e isso evita andar a saltar entre servidores.

### 8.6 Alternativa sem comandos: pela janela do CORE

Em vez do `tc`, podes fazer **duplo clique na ligação entre o R5 e o R6** no desenho do CORE. Abre-se a configuração da ligação: põe **Delay** a `150000` (o CORE mede em microssegundos: 150 ms = 150000 us) e **Loss** a `5`, e carrega em **Apply**. Para repor: Delay `10000` e Loss `0`. A diferença é que assim a degradação vale para os dois sentidos.

### 8.7 Fazer o gráfico deste teste

Num **terminal da VM** (não de um nó):

```bash
cd /home/core/tp2/final
python3 analise/graficos.py O7 --ultimos 240
```

✅ Deves ver um resumo (trocas de servidor, maior pausa entre frames, custos) e `Grafico guardado em .../analise/O7.png`. Para abrir a imagem:

```bash
xdg-open analise/O7.png
```

O gráfico tem 3 partes: o custo até cada servidor ao longo do tempo (vês o custo do O12 a disparar na linha vermelha da marca), de que servidor vem o vídeo e quantos frames chegam por segundo (deve manter-se perto de 20). Mais detalhes na secção 12.

---

## 9. Testes de robustez (matar nós)

Ainda com o Cenário 1 a correr:

| Teste | Como | O que deves ver |
|---|---|---|
| **Cliente sai bem** | `q` no terminal do PC5 | No R5: `O11 deixou de querer o fluxo (DESATIVAR)` e `vizinho O11 saiu (ADEUS)`. No bootstrapper: `O11 saiu do overlay`. O ramo é podado de imediato. |
| **Cliente morre de repente** | fecha a **janela do terminal** do PC2 (no X da janela) | No R5, em 3 s: `vizinho O7 caiu (sem HELLO ha 3 s)`. O destino sai da rota. Se não sobrar nenhum cliente, o servidor deixa de emitir. |
| **Servidor sai bem** | `q` no terminal do servidor que está a emitir | O servidor diz `fim anunciado; continuo a emitir 1.5 s`. Os clientes trocam para o outro servidor **sem cortes**, porque foram avisados antes. |
| **Servidor morre de repente** | fecha a janela do terminal do servidor que está a emitir | Nos clientes: `sem video de O12 ha 2 s: procuro outro servidor` e a troca. Aqui há uma pausa de 2 a 3 s no vídeo, porque o servidor desapareceu sem avisar. |
| **Nó volta** | arranca outra vez o nó com o mesmo comando | Volta a registar-se no bootstrapper e os vizinhos mostram `[+] vizinho ... ativo`. |

> No bootstrapper, `l` mostra há quanto tempo cada nó deu sinal de vida. Um nó que morreu de repente fica marcado `SEM SINAL (caiu?)` ao fim de 90 s (cada nó manda um sinal `VIVO` a cada 30 s).

### Parar tudo

- Em cada terminal de nó: `q` e Enter (ou fecha a janela).
- No CORE: botão vermelho ■ (Stop). Isto mata tudo o que estava a correr nos nós.

---

## 10. Cenário 2

### 10.1 O desenho

```
O1 (S1) — O2 (R1) — O6 (R3) — O7 (PC2) = cliente C1
               \      |
                \     |
                 O5 (R5) — O4 (PC7) = cliente C2
                    |
                 O12 (S2)  (entra depois)
```

| Nó | Máquina | Papel | Vizinhos |
|---|---|---|---|
| O1 | S1 | servidor 1 | O2 |
| O2 | R1 | intermédio | O1, O5, O6 |
| O6 | R3 | intermédio | O2, O5, O7 |
| O5 | R5 | intermédio | O2, O6, O4, O12 |
| O7 | PC2 | cliente C1 | O6 |
| O4 | PC7 | cliente C2 | O5 |
| O12 | S2 | servidor 2 (depois) | O5 |

### 10.2 Folha de arranque

Faz primeiro o ritual da secção 6. Se ainda tens o Cenário 1 a correr, faz `q` em todos os terminais (ou pára e volta a arrancar a sessão do CORE). Em cada terminal: `cd /home/core/tp2/final` e depois:

| Ordem | Nó | Comando |
|---|---|---|
| 1 | S1 | `python3 -u bootstrapper.py --config cenario2.json` |
| 2 | S1 (2.º terminal) | `python3 -u ott.py --id O1 --bootstrap 10.0.1.10 --servidor` |
| 3 | R1 | `python3 -u ott.py --id O2 --bootstrap 10.0.1.10` |
| 4 | R3 | `python3 -u ott.py --id O6 --bootstrap 10.0.1.10` |
| 5 | R5 | `python3 -u ott.py --id O5 --bootstrap 10.0.1.10` |
| 6 | PC2 | `python3 -u ott.py --id O7 --bootstrap 10.0.1.10 --cliente` |
| 7 | PC7 | `python3 -u ott.py --id O4 --bootstrap 10.0.1.10 --cliente` |
| depois | S2 | `python3 -u ott.py --id O12 --bootstrap 10.0.1.10 --servidor` |

> ⚠️ Atenção ao bootstrapper: agora é `cenario2.json`. Se te esqueceres e usares o `cenario1.json`, os nós do Cenário 2 recebem `bootstrapper recusou: id desconhecido`.

### 10.3 O que mostrar

1. **Replicação no O2** (só com o S1, os dois clientes a ver): `r` no **R1** mostra
   `{Fonte: O1, Fluxo: filme, Origem: O1, ..., Destinos: O5, O6, Estado: ativa}`. O O2 recebe uma cópia do O1 e envia duas, como no exemplo do enunciado.
2. **Caminhos alternativos no triângulo:** `m` no **R3** mostra o S1 por dois vizinhos:
   ```
   por O2   media   20.xx ms ...  <- melhor
   por O5   media   40.xx ms ...
   ```
   (pelo O2: R1-R2-R3 = 20 ms; pelo O5: R1-R2-R5 + R5-R2-R3 = 40 ms).
3. **Arranca o S2.** O resultado esperado é diferente para cada cliente, e é isso que prova que a escolha é feita pela métrica:
   - o **C2 (O4, PC7)** troca para o S2 (20 ms contra 30 ms);
   - o **C1 (O7, PC2)** fica no S1 (20 ms contra 30 ms: o S2 não é melhor).
4. Depois disso, `r` no R1 mostra só `Destinos: O6` na rota do O1.

---

## 11. Cenário 3 (a Figura 1 completa)

### 11.1 O desenho

| Nó | Máquina | Papel | Vizinhos |
|---|---|---|---|
| O1 | S1 | **servidor 1** | O2 |
| O2 | R1 | intermédio | O1, O3, O4, O5, O6 |
| O3 | PC1 | **cliente C1** | O2 |
| O4 | PC7 | **cliente C6** | O2 |
| O5 | R5 | intermédio | O2, O6, O9, O10 |
| O6 | R3 | intermédio | O2, O5, O7, O8, O10 |
| O7 | PC2 | **cliente C2** | O6 |
| O8 | PC3 | **cliente C3** | O6 |
| O9 | R10 | intermédio | O5, O10, O11 |
| O10 | R6 | intermédio | O5, O6, O9, O12, O13 |
| O11 | PC5 | **cliente C5** | O9 |
| O12 | S2 | **servidor 2** | O10, O13 |
| O13 | PC4 | **cliente C4** | O10, O12 |

(Na Figura 1 o C4 está no Serv. S2; pusemo-lo no PC4, ao lado, para o S2 ser só servidor.)

### 11.2 Folha de arranque

São 14 terminais. Vale a pena usar o atalho da secção 13, mas manualmente também funciona. Ritual da secção 6 primeiro. Em cada terminal: `cd /home/core/tp2/final` e depois:

| Ordem | Nó | Comando |
|---|---|---|
| 1 | S1 | `python3 -u bootstrapper.py --config cenario3.json` |
| 2 | S1 (2.º terminal) | `python3 -u ott.py --id O1 --bootstrap 10.0.1.10 --servidor` |
| 3 | S2 | `python3 -u ott.py --id O12 --bootstrap 10.0.1.10 --servidor` |
| 4 | R1 | `python3 -u ott.py --id O2 --bootstrap 10.0.1.10` |
| 5 | R5 | `python3 -u ott.py --id O5 --bootstrap 10.0.1.10` |
| 6 | R3 | `python3 -u ott.py --id O6 --bootstrap 10.0.1.10` |
| 7 | R10 | `python3 -u ott.py --id O9 --bootstrap 10.0.1.10` |
| 8 | R6 | `python3 -u ott.py --id O10 --bootstrap 10.0.1.10` |
| 9 | PC1 | `python3 -u ott.py --id O3 --bootstrap 10.0.1.10 --cliente` |
| 10 | PC7 | `python3 -u ott.py --id O4 --bootstrap 10.0.1.10 --cliente` |
| 11 | PC2 | `python3 -u ott.py --id O7 --bootstrap 10.0.1.10 --cliente` |
| 12 | PC3 | `python3 -u ott.py --id O8 --bootstrap 10.0.1.10 --cliente` |
| 13 | PC5 | `python3 -u ott.py --id O11 --bootstrap 10.0.1.10 --cliente` |
| 14 | PC4 | `python3 -u ott.py --id O13 --bootstrap 10.0.1.10 --cliente` |

> O enunciado sugere começar só com o S1 e juntar o S2 depois. Para isso, deixa o passo 3 para o fim.

> 💡 Seis janelas de vídeo pesam na VM. Se ficar lenta, arranca alguns clientes sem janela, acrescentando `--sem-janela` ao comando (de 5 em 5 segundos escrevem no terminal quantos frames por segundo recebem).

### 11.3 O que deves ver (passados uns 30 s)

`l` no bootstrapper → `Nos no overlay (13 de 13)`.

A **escolha de servidor de cada cliente** tem de bater com esta previsão, feita a partir dos atrasos:

| Cliente | Nó | Atraso até S1 | Atraso até S2 | Fica no |
|---|---|---|---|---|
| C1 | O3 (PC1) | 0 ms | 30 ms | **S1** |
| C6 | O4 (PC7) | 20 ms | 50 ms | **S1** |
| C2 | O7 (PC2) | 20 ms | 10 ms | **S2** |
| C3 | O8 (PC3) | 20 ms | 10 ms | **S2** |
| C4 | O13 (PC4) | 30 ms | 0 ms | **S2** |
| C5 | O11 (PC5) | 40 ms | 30 ms | **S2** |

Confirma com `r` em cada cliente (última linha: `Cliente (a ver): fluxo 'filme' do servidor ...`) ou olhando para a janela de cada um.

A **árvore de distribuição** vê-se com `r` nos intermédios:
- **R1 (O2):** rota do O1 com `Destinos: O3, O4`;
- **R6 (O10):** rota do O12 com `Destinos: O6, O9`;
- **R3 (O6):** rota do O12 com `Destinos: O7, O8`.

### 11.4 Teste de degradação no Cenário 3

Estraga a ligação **R6 → R3**, que leva o S2 até ao O6 (no R6 é a interface **`eth1`**):

1. `x` nos terminais do PC2 e do PC3 (marca).
2. No terminal do **R6**: `tc qdisc show dev eth1` (toma nota, como na secção 8.3) e depois
   ```bash
   tc qdisc replace dev eth1 root netem delay 150ms
   ```

✅ Esperado:
- **só** o C2 (O7) e o C3 (O8) passam para o S1 (cerca de 20 ms pelo O2, contra 30 ms do S2 pelo caminho alternativo O10 → O5 → O6);
- os outros quatro clientes **não mudam**;
- no R3: `[~] rota O12/filme: origem O10 -> O5 (...)`. O O6 também encontrou o caminho alternativo para o S2.

Preenche esta tabela para o relatório (os tempos vês nos gráficos, secção 12):

| Cliente | Antes | Durante | Depois | Tempo até trocar |
|---|---|---|---|---|
| C2 (O7) | S2, ≈ 10 ms | S1, ≈ 20 ms | S2, ≈ 10 ms | |
| C3 (O8) | S2, ≈ 10 ms | S1, ≈ 20 ms | S2, ≈ 10 ms | |

3. Repor como na secção 8.5, mas com `eth1`.

### 11.5 Robustez no Cenário 3

- **Matar o O5** (fecha o terminal do R5): o O9 deixa de receber o S1 pelo O5 e passa a recebê-lo pelo O10 (`r` no R10 mostra `origem O5 -> O10`).
- **Matar o O10** (fecha o terminal do R6): o S2 fica isolado do resto da rede (só lhe chegam o O12 e o O13). O C2, o C3 e o C5 passam para o S1 depois de 2 a 4 s sem vídeo. O C4 (O13), ligado diretamente ao S2, continua a ver sem cortes.

---

## 12. Gráficos e tabelas para o relatório

Todos os nós escrevem registos na pasta `/home/core/tp2/final/logs/`:

| Ficheiro | O que tem |
|---|---|
| `O7-metricas.csv` | cada PROVA recebida: servidor, vizinho, atraso, média, variação, saltos, perdas, custo |
| `O7-rececao.csv` | (só clientes) cada frame recebido: hora, número de sequência, servidor |
| `O7-eventos.csv` | trocas de servidor, trocas de origem, alertas, marcas (`x`)… |

Os scripts correm num **terminal da VM**, dentro da pasta `final`:

```bash
cd /home/core/tp2/final
```

### 12.1 Gráfico de um cliente

```bash
python3 analise/graficos.py O7                    # todo o registo do O7
python3 analise/graficos.py O7 --ultimos 180      # só os últimos 3 minutos
python3 analise/graficos.py O7 --desde 14:06:00 --ate 14:09:00
xdg-open analise/O7.png
```

Além do PNG, escreve no terminal: as trocas de servidor (com a hora e o motivo), a **maior pausa entre frames** (a prova de que não houve corte) e os custos mínimo, médio e máximo até cada servidor.

### 12.2 Tabela «atraso esperado contra medido»

Com um cenário a correr há pelo menos 30 s, na `underlay30-10ms.xml`:

```bash
python3 analise/tabela_atrasos.py 3          # compara com o esperado do cenário 3
python3 analise/tabela_atrasos.py 3 --md     # a mesma tabela em Markdown, para copiar
```

✅ Os valores medidos devem estar a ±2 ms dos esperados. Um desvio de 10 ms ou mais aponta para um erro (por exemplo, a topologia sem atrasos aberta por engano).

### 12.3 Gravar a demo

Grava o ecrã da VM durante um teste completo (o Xubuntu não traz gravador: instala o `simplescreenrecorder` com `sudo apt install simplescreenrecorder`, ou grava no Mac com **Cmd + Shift + 5**). Se a demo ao vivo falhar no dia 7 de janeiro, a gravação salva a apresentação.

---

## 13. Atalho opcional: abrir todos os terminais de uma vez

Abrir 14 terminais à mão no Cenário 3 cansa e dá para enganos. O `lancar.sh` faz o mesmo que tu fazias: abre um terminal por nó, já dentro do nó certo e com o comando certo.

Com a sessão do CORE a correr, num **terminal da VM**:

```bash
xhost +local:
cd /home/core/tp2/final
sudo ./lancar.sh 1            # Cenário 1: bootstrapper + todos os nós exceto o S2
sudo ./lancar.sh 1 O12        # mais tarde: só o S2
sudo ./lancar.sh 3 todos      # Cenário 3: bootstrapper + os 13 nós
sudo ./lancar.sh 2 O4 O7      # só os nós O4 e O7 do Cenário 2
```

Cada terminal aberto tem no título o nó e o papel (por exemplo `O7 (PC2, cliente)`). Funcionam como os do método manual: podes escrever `v`, `m`, `r`, `q`…

❓ **Se o atalho não funcionar** (a versão do CORE da tua VM pode ser diferente), usa o método manual: dá exatamente o mesmo resultado.

---

## 14. Como funciona, explicado de forma simples

Para a defesa tens de saber explicar o código. Esta é a versão simples; os pormenores estão nos comentários do `ott.py`.

### 14.1 A ideia geral

Imagina que o vídeo é uma pizza e os clientes estão em casas espalhadas pela cidade. Sem overlay, a pizzaria (servidor) mandava um estafeta a cada casa: 6 casas, 6 estafetas na mesma estrada. Com o overlay, a pizzaria manda **um** estafeta até um ponto de encontro (O2), e aí a pizza é «copiada» para cada rua. Cada estrada só leva uma pizza.

### 14.2 As fases (e as mensagens de cada uma)

**Fase 1: conhecer os vizinhos (Etapa 1).**
- O nó arranca e pergunta ao bootstrapper «quem são os meus vizinhos?» (`REGISTO` → `VIZINHOS`, em TCP porque tem de chegar de certeza).
- Depois, a cada segundo, diz «olá, estou vivo» a cada vizinho (`HELLO`, em UDP). Um vizinho que fica 3 s calado é dado como morto. Quem sai bem diz `ADEUS`.
- A cada 30 s manda ao bootstrapper um sinal de vida (`VIVO`); quem sai com `q` avisa-o (`SAIDA`).
- No código: `tratar_hello`, `vigiar`, `pedir_vizinhos`, `bootstrapper.py`.

**Fase 2: medir a rede (Etapa 2).**
- Cada servidor manda periodicamente uma `PROVA` com a hora de envio. Cada nó passa-a a todos os vizinhos, exceto àquele de onde veio, e só a primeira vez que a vê (**inundação controlada**: assim não há ciclos).
- Quem recebe calcula o atraso (`agora − hora de envio`; dá certo porque no CORE todos os nós partilham o relógio da VM). Guarda uma **média móvel** (80% da média antiga + 20% da medida nova, como o TCP faz com o RTT), a **variação** e as **perdas** (PROVAs que faltaram nas últimas 20), **por cada servidor e por cada vizinho**.
- Junta tudo num **custo**: `custo = atraso médio + 500 ms × perdas`. Por exemplo, 20 ms com 10% de perdas dá 70 ms. As perdas pesam muito porque um frame de vídeo é partido em vários pacotes IP, e perder um deles estraga o frame inteiro.
- Se uma medida for muito pior do que a média (1,5 vezes e pelo menos mais 5 ms), ou faltarem PROVAs, o nó manda um `ALERTA` ao servidor pelo melhor caminho. O servidor passa a mandar PROVAs a cada 0,5 s; quando a rede acalma (10 s sem alertas), vai duplicando o intervalo até 4 s (**periodicidade adaptativa**).
- No código: `tratar_prova`, `custo`, `perdas_vizinho`, `enviar_alerta`, `ciclo_prova`.

**Fase 3: construir as rotas (Etapa 3).**
- Cada servidor anuncia a cada 2 s «tenho o fluxo filme» (`ANUNCIO`, também por inundação controlada, com os saltos a crescer em cada nó).
- Cada nó cria uma linha na tabela de rotas por (servidor, fluxo), **inativa**, e escolhe a **origem**: o vizinho com menor custo até esse servidor (Fase 2).
- Quando um cliente quer ver, escolhe o servidor com menor custo e manda `ATIVAR` à sua origem. Cada nó que recebe um `ATIVAR` junta quem pediu aos **destinos**, ativa a rota e manda o seu próprio `ATIVAR` à sua origem. O pedido sobe até ao servidor pelo caminho inverso.
- O `ATIVAR` repete-se a cada 2 s (**estado suave**): um destino calado há 6 s sai da rota sozinho. Quem já não quer manda `DESATIVAR` e o ramo é podado logo.
- O `ATIVAR` leva o campo `caminho`, com os nós que dependem de quem pede. Se um nó se vir lá dentro, recusa o pedido, porque seria um ciclo.
- Só se troca de origem (ou de servidor) se a alternativa for **20% melhor** (e pelo menos 2 ms) em **3 avaliações seguidas**. É a histerese, que evita trocas por causa do ruído.
- No código: `tratar_anuncio`, `tratar_ativar`, `tratar_desativar`, `reavaliar_rota`, `ciclo_controlo`, classe `Rota`.

**Fase 4: o vídeo (Etapa 4).**
- O servidor lê o `movie.Mjpeg` todo para memória e manda um frame a cada 50 ms (20 por segundo), em pacotes RTP (o `RtpPacket.py` do livro), **só se tiver destinos**.
- O frame a enviar é calculado pelo relógio (`frame = hora / 50 ms`). Assim, o S1 e o S2 mandam o mesmo frame com o mesmo número no mesmo instante, e o cliente pode trocar de servidor sem saltos no vídeo.
- Cada nó só aceita pacotes de vídeo vindos da **origem** da rota e copia cada um para todos os **destinos** (é a replicação). Pacotes repetidos são deitados fora.
- **Troca sem cortes (make-before-break):** quando um cliente (ou um nó) muda de servidor (ou de origem), primeiro pede o novo, recebe dos dois ao mesmo tempo e só larga o antigo quando chega o primeiro pacote do novo. É como só desligar a chamada antiga quando a nova já está a dar sinal.
- A janela (`leitor.py`) mostra o frame, o servidor ativo e os custos até cada servidor.
- No código: `emitir`, `tratar_dados`, `entregar_frame`, `trocar_servidor`, `leitor.py`.

### 14.3 Formato dos pacotes

Todos os pacotes entre nós overlay vão em UDP para a porta 6000. O primeiro byte diz o tipo:
- `C` + texto JSON → mensagem de controlo (HELLO, PROVA, ANUNCIO, ATIVAR…). Lê-se bem no Wireshark.
- `D` + tamanho do nome do fluxo (1 byte) + nome do fluxo + pacote RTP (12 bytes de cabeçalho + imagem JPEG) → dados de vídeo. O servidor de origem vai no campo SSRC do RTP (1 para o O1, 12 para o O12).

---

## 15. O que quer dizer cada linha que aparece no terminal

| Começa por | Quer dizer | Exemplo |
|---|---|---|
| `[*]` | informação geral | `[*] O5 (no) na porta UDP 6000` |
| `[+]` | um vizinho ficou ativo | `[+] vizinho O1 ativo (10.0.1.10)` |
| `[-]` | um vizinho saiu ou caiu | `[-] vizinho O7 caiu (sem HELLO ha 3 s)` |
| `[r]` | uma rota foi criada, ativada ou desativada | `[r] rota O1/filme ativa (origem O1)` |
| `[~]` | uma rota mudou de origem (caminho) | `[~] rota O12/filme: origem O10 -> O5 (35.8 ms contra 95.5 ms)` |
| `[>]` | alguém passou a receber o fluxo através deste nó | `[>] rota O1/filme: novo destino O7` |
| `[<]` | alguém deixou de receber o fluxo através deste nó | `[<] rota O1/filme: O7 deixou de querer o fluxo (DESATIVAR)` |
| `[v]` | (cliente) vídeo: escolha ou troca de servidor | `[v] servidor do video: O1 -> O12 (30.3 ms contra 40.2 ms)` |
| `[!]` | algo piorou: alerta, ciclo evitado, erro | `[!] rede piorou (...): ALERTA para O12 via O5` |
| `[x]` | marca registada | `[x] marca registada as 14:06:34` |

---

## 16. Problemas comuns e soluções

| Problema | Causa provável | Solução |
|---|---|---|
| `[!] o bootstrapper nao responde, nova tentativa em 2 s` (sempre) | o bootstrapper não está a correr, ou a rede ainda não convergiu | arranca o bootstrapper no S1 (passo 1); espera 1 minuto depois do ▶; testa `ping 10.0.1.10` nesse nó |
| `[!] o bootstrapper recusou: id desconhecido` | o id não existe nesse cenário, ou escreveste zero em vez da letra O | confirma o `--config cenarioN.json` do bootstrapper e o `--id` (letra **O**) |
| `nao consigo usar a porta UDP 6000 ... Ja ha outro ott.py a correr neste no?` | já há um nó overlay a correr nesse nó do CORE | cada nó do CORE só pode ter um `ott.py`; fecha o outro (`q`) |
| `nao consegui abrir a janela de video` | os nós não têm autorização para desenhar no ecrã | `xhost +local:` num terminal da VM e volta a arrancar o cliente |
| `ModuleNotFoundError: No module named 'PIL'` (ou `ImageTk`, `tkinter`) | falta uma biblioteca | secção 3 |
| `nao encontro o video .../video/movie.Mjpeg` | o vídeo não está no sítio | secção 4 |
| Nada acontece: os vizinhos nunca ficam ativos | a rede do CORE não está a correr, ou os nós estão nas máquinas erradas | confirma o ▶; confirma que o O5 corre no **R5**, o O7 no **PC2**, etc. (tabelas dos cenários) |
| O cliente nunca escolhe servidor | ainda não chegou nenhum ANUNCIO | espera 5 s; `r` no cliente deve mostrar as rotas; confirma que o servidor tem `--servidor` |
| Os atrasos medidos são todos ≈ 0 ms | abriste a `underlay30.xml` (sem atrasos) | pára a sessão e abre a `underlay30-10ms.xml` |
| `tc: RTNETLINK answers: No such file or directory` ao repor | já não havia nada para apagar | é inofensivo; confirma com `tc qdisc show dev eth2` |
| `Permission denied` a apagar os logs | os nós correm como root | `sudo rm -f /home/core/tp2/final/logs/*.csv` |
| A VM fica muito lenta no Cenário 3 | 6 janelas de vídeo ao mesmo tempo | arranca alguns clientes com `--sem-janela` |
| O vídeo dá saltos com perdas | é esperado: cada frame é partido em 4 a 10 fragmentos IP, e perder um estraga o frame | explica-o no relatório (com 5% de perdas, cerca de 1/4 dos frames perde-se) |
| Quero voltar ao início | — | `q` em todos os terminais, ■ no CORE, ▶ outra vez |

---

## 17. Preparar a entrega

### 17.1 O código

Entrega-se até **3 de janeiro de 2027, 23h59**. Troca `x` pelo turno e `y` pelo número do grupo (ex.: PL1, G01).

Num terminal da VM (ou no Mac), a partir da pasta do projeto:

```bash
cd /home/core/tp2
rm -f final/logs/*.csv final/analise/*.png
zip -r SPM-TP2-PLx-Gy-Codigo.zip final topologias README.md GUIA-PASSO-A-PASSO-XUBUNCORE.md -x '*/__pycache__/*'
```

### 17.2 O relatório

O rascunho está em `relatorio/relatorio.tex`, no formato LNCS pedido.
1. Em [overleaf.com](https://www.overleaf.com), cria um projeto novo a partir do modelo «Springer LNCS» (*New Project → Templates →* procura «LNCS»).
2. Substitui o conteúdo do ficheiro principal pelo do `relatorio.tex`.
3. Completa os sítios marcados com `% TODO` com os resultados medidos no CORE (tabela da secção 12.2, gráficos da secção 12.1, tabela da secção 11.4) e põe os nomes do grupo.
4. Exporta o PDF com o nome `SPM-TP2-PLx-Gy-Rel.pdf`.

### 17.3 O zip final

Junta os dois ficheiros num só zip:

```bash
zip SPM-TP2-PLx-Gy.zip SPM-TP2-PLx-Gy-Rel.pdf SPM-TP2-PLx-Gy-Codigo.zip
```

**Antes de entregar:** descompacta o zip do código numa pasta nova e corre o Cenário 1 a partir dela. Se funcionar, está pronto.

Submete o `SPM-TP2-PLx-Gy.zip` no Blackboard (elearning.uminho.pt).
