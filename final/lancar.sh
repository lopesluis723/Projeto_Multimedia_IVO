#!/bin/bash
# lancar.sh - ATALHO OPCIONAL: abre um terminal por cada no do cenario, ja dentro do no certo do
# CORE e com o comando certo a correr. Faz exatamente o mesmo que o metodo manual do guia
# (duplo clique em cada no e escrever o comando); se nao funcionar na tua VM, usa o metodo manual.
#
# Corre-se num terminal da VM, FORA do CORE, com a sessao do CORE ja a correr (botao verde):
#   xhost +local:              # uma vez por arranque da VM (deixa os nos abrirem janelas)
#   sudo ./lancar.sh 1         # cenario 1: bootstrapper + todos os nos, exceto o S2 (entra depois)
#   sudo ./lancar.sh 1 O12     # so o no O12 (o S2, quando quiseres que ele entre)
#   sudo ./lancar.sh 3 todos   # cenario 3: bootstrapper + todos os nos
#   sudo ./lancar.sh 2 O4 O7   # so os nos O4 e O7

PASTA="$(cd "$(dirname "$0")" && pwd)"
ECRA="${DISPLAY:-:0}"

if [ "$(id -u)" -ne 0 ]; then
    echo "Corre com sudo:  sudo $0 $*"
    exit 1
fi
if [ $# -lt 1 ]; then
    echo "Uso: sudo $0 <cenario 1|2|3> [todos | O1 O5 ...]"
    exit 1
fi
CENARIO="$PASTA/cenario$1.json"
shift
if [ ! -f "$CENARIO" ]; then
    echo "Nao encontro $CENARIO"
    exit 1
fi
VCMD="$(command -v vcmd)"
if [ -z "$VCMD" ]; then
    echo "Nao encontro o comando vcmd (vem com o CORE). Usa o metodo manual do guia."
    exit 1
fi
SESSAO="$(ls -dt /tmp/pycore.* 2>/dev/null | head -1)"
if [ -z "$SESSAO" ]; then
    echo "Nao ha nenhuma sessao do CORE a correr. Abre a topologia no CORE e carrega no botao verde."
    exit 1
fi
if [ ! -f "$PASTA/video/movie.Mjpeg" ]; then
    echo "Aviso: falta o video $PASTA/video/movie.Mjpeg (os servidores vao queixar-se)."
fi

# le o cenario: "id maquina papel" por cada no a arrancar (servidores, intermedios, clientes)
LISTA="$(python3 - "$CENARIO" "$@" <<'EOF'
import json, sys
cen = json.load(open(sys.argv[1]))
pedidos = sys.argv[2:]
ordem = {"servidor": 0, "intermedio": 1, "cliente": 2}
nos = sorted(cen["nos"].items(),
             key=lambda kv: (ordem.get(kv[1].get("papel"), 1), int("".join(c for c in kv[0] if c.isdigit()) or 0)))
boot = [i["maquina"] for i in cen["nos"].values() if i["ip"] == cen["bootstrapper"]]
if not pedidos or pedidos == ["todos"]:
    print("BOOT", boot[0] if boot else "S1", cen["bootstrapper"])
for nid, info in nos:
    if pedidos == ["todos"] or nid in pedidos or (not pedidos and not info.get("depois")):
        print(nid, info["maquina"], info.get("papel", "intermedio"))
EOF
)"
BOOTIP="$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['bootstrapper'])" "$CENARIO")"

abrir() {   # $1 = titulo da janela, $2 = maquina do CORE, $3 = comando a correr la dentro
    if [ ! -S "$SESSAO/$2" ]; then
        echo "  [!] o no $2 nao existe na sessao $SESSAO: saltado"
        return
    fi
    local interno="cd $(printf %q "$PASTA") && export DISPLAY=$(printf %q "$ECRA") && $3; exec bash"
    local externo="$VCMD -c $SESSAO/$2 -- bash -c $(printf %q "$interno")"
    if command -v xterm >/dev/null 2>&1; then
        xterm -T "$1" -geometry 110x24 -e bash -c "$externo" &
    else
        xfce4-terminal --disable-server --title="$1" -x bash -c "$externo" &
    fi
    echo "  aberto: $1"
    sleep 0.7
}

echo "Sessao do CORE: $SESSAO"
while read -r ID MAQ PAPEL; do
    [ -z "$ID" ] && continue
    if [ "$ID" = "BOOT" ]; then
        abrir "bootstrapper ($MAQ)" "$MAQ" "python3 -u bootstrapper.py --config $(basename "$CENARIO")"
        sleep 1
        continue
    fi
    EXTRA=""
    [ "$PAPEL" = "servidor" ] && EXTRA="--servidor"
    [ "$PAPEL" = "cliente" ] && EXTRA="--cliente"
    abrir "$ID ($MAQ, $PAPEL)" "$MAQ" "python3 -u ott.py --id $ID --bootstrap $BOOTIP $EXTRA"
done <<< "$LISTA"
