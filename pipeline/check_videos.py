"""Muestra el estado de los vídeos subidos (privacidad, programación, procesado). Uso: check_videos.py id1 id2 ..."""
import json
import sys
import urllib.request

import upload

token = upload._access_token()
ids = ",".join(sys.argv[1:])
req = urllib.request.Request(
    f"https://www.googleapis.com/youtube/v3/videos?part=status,snippet,processingDetails&id={ids}",
    headers={"Authorization": f"Bearer {token}"},
)
for v in json.load(urllib.request.urlopen(req)).get("items", []):
    st, sn, pr = v["status"], v["snippet"], v.get("processingDetails", {})
    print(v["id"], "|", sn["title"][:50])
    print("   privacidad:", st.get("privacyStatus"), "| programado:", st.get("publishAt", "no"),
          "| subida:", st.get("uploadStatus"), "| rechazo:", st.get("rejectionReason", "-"),
          "| sintético:", st.get("containsSyntheticMedia"), "| procesado:", pr.get("processingStatus"))
