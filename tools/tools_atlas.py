# Pack Blender renders (Documents/WorldEngine3D/v2) into parts/sprites.js
import base64, io, sys
from PIL import Image
D = sys.argv[1]
types = [('city',3),('factory',3),('bank',3),('hospital',3),('univ',3),('techhub',2),('port',3),('embassy',3),('culture',3),('post',3),('barracks',3),('airbase',3),('silo',1),('shield',2),('farm',3),('lumber',3),('mine',3),('oilwell',3),('nuclear',2)]
keys = [f'{t}_{L}' for t, n in types for L in range(1, n + 1)]
units = 'truck tank destroyer carrier heli fighter bomber'.split()
def pack(imgs, cw, ch, crop):
    at = Image.new('RGBA', (cw * len(imgs), ch), (0, 0, 0, 0))
    for i, f in enumerate(imgs):
        im = Image.open(f).convert('RGBA')
        if crop: im = im.crop(crop)
        at.alpha_composite(im.resize((cw, ch), Image.LANCZOS), (i * cw, 0))
    b = io.BytesIO(); at.save(b, 'WEBP', quality=88, method=6); return base64.b64encode(b.getvalue()).decode(), at
b1, a1 = pack([f'{D}/{k}.png' for k in keys], 112, 107, (20, 14, 236, 220))
b2, a2 = pack([f'{D}/unit_{u}_top.png' for u in units], 96, 96, None)
b3, a3 = pack([f'{D}/unit_{u}.png' for u in units], 96, 72, (16, 40, 240, 208))
a1.save('shots/atlas_b.png'); a2.save('shots/atlas_top.png'); a3.save('shots/atlas_side.png')
q = lambda l: '[' + ','.join('"%s"' % x for x in l) + ']'
open('parts/sprites.js', 'w').write('/* 3D sprites rendered in Blender (blender_v2.py): every building at each level, and military units */\n'
  f'const SPR_KEYS = {q(keys)}, SPR_W = 112, SPR_H = 107;\nconst SPR_SRC = "data:image/webp;base64,{b1}";\n'
  f'const UNIT_NAMES = {q(units)}, UNIT_TOP = "data:image/webp;base64,{b2}", UNIT_SIDE = "data:image/webp;base64,{b3}";\n'
  'const SPR_NAMES = [...new Set(SPR_KEYS.map(k => k.split("_")[0]))], sprKey = (type, lvl) => { let L = lvl; while (L > 1 && !SPR_KEYS.includes(type + "_" + L)) L--; return SPR_KEYS.indexOf(type + "_" + L); };\n')
print(len(b1), len(b2), len(b3))
