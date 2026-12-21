set -eu
cd /var/ossec
cp -a data_tmp/exclusion/var/ossec/. .
chown -R wazuh:wazuh etc/lists queue
if [ "$1" != json ]; then
    extra=""
    order=""
    if [ "$1" = extended ]; then
        extra=" (\\w+)"
        order=",region"
    fi
    cat >etc/decoders/heartbeat.xml <<EOF
<decoder name="bg_heartbeat">
  <prematch>^BGHEART </prematch>
  <regex>^BGHEART (\S+) (\w+) (\d+) (\w+)$extra</regex>
  <order>bg_id,service_name,duration_ms,ready$order</order>
</decoder>
EOF
fi
bin/wazuh-db </dev/null >&2
bin/wazuh-analysisd </dev/null >&2
bin/wazuh-logtest -V 2>&1 | grep -q "Wazuh v4[.]14[.]12 "
export PYTHONPATH=framework/scripts
framework/python/bin/python3 -c '
import sys, json, time
from pathlib import Path
from wazuh_logtest import WazuhLogtest
for _ in range(200):
    if Path("queue/sockets/logtest").is_socket():
        break
    time.sleep(0.1)
else:
    raise SystemExit(1)
client = WazuhLogtest()
for line in sys.stdin:
    event = line.rstrip("\r\n")
    reply = client.process_log(event)
    out = reply["output"]
    if reply["codemsg"] != 0 or out["full_log"] != event:
        raise SystemExit(1)
    print(json.dumps([out["decoder"]["name"], out["data"]]))
'
