set -u
B=https://court.gov.ua/inshe/sudova_statystyka
mkdir -p dsa/pages
for pair in 2025:zvit_dsau_2025 2024:zvit_dsau_2024 2023:zvit_dsau_2023 2022:zvit_dsau_2022 2021:zvitnist_21 2020:rik_2020 \
  AT2025:analitychni_tablytsi_shchodo AT2024:analitychni_tablytsi_2024 AT2023:AT_2023 AT2022:AT_2022 AT2021:analit_tabl_2021_4_2021 AT2020:tabli_2020; do
  k=${pair%%:*}; s=${pair#*:}
  curl -s --max-time 60 "$B/$s" -o dsa/pages/$k.html
  mkdir -p dsa/$k
  grep -oiE 'href="[^"]+\.(xls|xlsx|zip|rar)"' dsa/pages/$k.html | sed -E 's/^href="//;s/"$//' | sort -u > dsa/$k/urls.txt
  n=0; while read -r u; do case "$u" in /*) u="https://court.gov.ua$u";; esac; f=$(python3 -I -c "import sys,urllib.parse;print(urllib.parse.unquote(sys.argv[1].rsplit('/',1)[1]))" "$u"); curl -s --max-time 180 "$u" -o "dsa/$k/$f" && n=$((n+1)); done < dsa/$k/urls.txt
  echo "$k ($s): $n files"
done
