"""Build the offline 3D viewer from the CAD export in the current directory."""
from pathlib import Path
from base64 import b64encode
from json import loads
import struct

raw=Path('lap.glb').read_bytes()
metadata=Path('groups.json').read_text(encoding='utf-8')
gltf=loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
assert {m['name'] for m in gltf['meshes']} == set(loads(metadata))
template=Path(__file__).with_name('viewer.html').read_text(encoding='utf-8')
opening=loads(Path('opening.json').read_text(encoding='utf-8'))
assert len(opening['snapshots'])==16 and not any(k['collisions'] for k in opening['snapshots'])
html=template.replace('OPEN_HERE',Path('opening.json').read_text(encoding='utf-8')).replace('SERVICE_HERE',Path('service_mesh.json').read_text(encoding='utf-8')).replace('GROUPS_HERE',metadata).replace('DATA_HERE',b64encode(raw).decode('ascii'))
Path('Xem_Orbit17.html').write_text(html,encoding='utf-8')
