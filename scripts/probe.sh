#!/usr/bin/env bash
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"
for u in \
 "https://codelibrary.amlegal.com/codes/san_francisco/latest/sf_planning/0-0-0-57664" \
 "https://codelibrary.amlegal.com/codes/chicago/latest/chicagozoning_il/0-0-0-48715" \
 "https://data.cityofchicago.org/resource/dj47-wfun.json?\$limit=1" \
 "https://data.sfgov.org/resource/i98e-djp9.json?\$limit=1" \
 "https://nominatim.openstreetmap.org/search?q=2121+E+95th+St+Chicago&format=json" \
 "https://api.anthropic.com/v1/models" ; do
  code=$(curl -s -A "$UA" -o /tmp/out -w '%{http_code}' -m 30 "$u"); echo "$code $(wc -c </tmp/out) $u"
done
curl -s -A "$UA" "https://codelibrary.amlegal.com/codes/san_francisco/latest/sf_planning/0-0-0-57664" | grep -o -i "drive-up[^<]\{0,80\}" | head -5
