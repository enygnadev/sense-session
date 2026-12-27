#!/bin/bash
# Acompanha o Search Console ate algum sitemap sair de "Nao foi possivel".
# Checa a cada 20 min, por ate 4 horas.
LOG=/home/enyos/.seo-vigia.log
for i in $(seq 1 12); do
  echo "=== $(date '+%d/%m %H:%M') tentativa $i" >> "$LOG"
  SAIDA=$(timeout 150 python3 /home/enyos/bin/seo-status.py 2>&1)
  echo "$SAIDA" >> "$LOG"
  if echo "$SAIDA" | grep -q "sitemaps com sucesso: [1-9]"; then
    echo "PASSOU na tentativa $i"
    echo "$SAIDA"
    exit 0
  fi
  sleep 1200
done
echo "4 horas sem mudanca de status"
tail -14 "$LOG"
exit 1
